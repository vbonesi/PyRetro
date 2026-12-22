package com.pyretro.app

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** Saves pela nuvem e versões guardadas neste celular. Nada é sobrescrito sem escolha, e o que sai de uso vai para o histórico. */
class SavesModel(private val flows: GameFlows, val game: Game, private val custom: ((String, String) -> Boolean)? = null, private val useCustom: Boolean = false) {
    var info by mutableStateOf("Comparando com a nuvem…")
    var jogos by mutableStateOf<List<SavesPainel.Jogo>>(emptyList())
    /** O save em uso dos arquivos pendentes (data e tamanho ajudam a escolher num conflito). */
    var emUso by mutableStateOf<Map<String, SyncFile>>(emptyMap())
    /** Versões dos arquivos abertos na ficha: {chave do arquivo: lista}. */
    val versoes = mutableStateMapOf<String, List<LocalVersion>>()
    /** Pastas de PSP abertas na ficha: {grupo/pasta: pontos}. */
    val pastas = mutableStateMapOf<String, FolderVersions>()
    var busy by mutableStateOf(false)
    var loaded by mutableStateOf(false)
    var confirm by mutableStateOf<NoticeState?>(null)
    var device = ""; private set
    private var phone: Result<CloudPhone>? = null
    private var filter: ((String, String) -> Boolean)? = null

    /** [message]: resultado da ação que pediu a releitura; fica no lugar do resumo quando está tudo em dia. */
    fun load(message: String? = null) {
        busy = true
        flows.workExecute {
            val r = runCatching { read() }
            flows.runUi {
                busy = false; loaded = true
                r.onSuccess { done -> phone = done.phone; filter = done.filter; device = done.device; jogos = done.jogos; emUso = done.emUso; info = listOfNotNull(message, done.info).joinToString("\n") }
                    .onFailure { info = "Não foi possível comparar: ${it.message}" }
            }
        }
    }
    private class Leitura(val phone: Result<CloudPhone>, val filter: ((String, String) -> Boolean)?, val device: String, val jogos: List<SavesPainel.Jogo>, val emUso: Map<String, SyncFile>, val info: String)
    private fun read(): Leitura {
        val store = flows.store; val sync = FileSync(store)
        val label = SaveRules.label(game.localUri?.let { runCatching { store.displayName(it) }.getOrNull() } ?: game.romName.substringAfterLast('/').ifBlank { game.name }, store.extensionsFor(game.code))
        val mine: ((String, String) -> Boolean)? = if (useCustom) custom else { g, path -> g in setOf("retro-saves", "retro-states") && SaveRules.belongs(path, game.code, label) }
        val p = flows.phone(); val cloud = p.getOrThrow()
        val res = cloud.analyze(mine, includeSame = true)
        if (res.isEmpty()) return Leitura(p, mine, cloud.device, emptyList(), emptyMap(), "Escolha as pastas de saves em Situação (pasta RetroArch e PPSSPP).")
        val failed = res.filterValues { it.isFailure }.toMutableMap()
        // Sem internet (ou com a nuvem fora do ar) os saves do aparelho continuam aqui, para restaurar e fixar.
        val itens = res.flatMap { (group, r) ->
            r.getOrElse { runCatching { sync.local(group) }.getOrDefault(emptyMap()).filter { mine == null || mine(group, it.key) }.map { (path, f) -> CloudItem(path, SavesPainel.OFFLINE, f.sha256, null, emptyMap()) } }
                .map { SavesPainel.Arquivo(group, it) }
        }
        val uso = itens.filter { it.item.local != null && it.item.action != "same" && it.item.action != SavesPainel.OFFLINE }
            .mapNotNull { a -> runCatching { sync.current(a.group, a.item.path) }.getOrNull()?.let { a.chave to it } }.toMap()
        val counts = itens.groupingBy { it.item.action }.eachCount()
        val resumo = when {
            failed.isNotEmpty() -> "Nuvem não consultada em ${failed.keys.joinToString { sync.groups[it] ?: it }}: ${failed.values.first().exceptionOrNull()?.let { ToolRules.failureText(it) }}"
            itens.isEmpty() -> "Nenhum save encontrado neste celular nem na nuvem."
            itens.all { it.item.action == "same" } -> "Tudo em dia com a nuvem."
            else -> listOf("Enviar" to "push", "Baixar" to "pull", "Guardar no histórico" to "forget", "Conflitos" to "conflict").filter { (counts[it.second] ?: 0) > 0 }.joinToString(" · ") { "${it.first}: ${counts[it.second]}" }
        }
        return Leitura(p, mine, cloud.device, SavesPainel.jogos(itens, nomes(store)), uso, listOfNotNull(resumo, cloud.unreadableNotice()).joinToString("\n"))
    }
    /** Nome do cartão para cada ROM (o arquivo do Arcade se chama `kof97`) e para cada ID de PSP já escolhido. */
    private fun nomes(store: LibraryStore): Map<String, String> = runCatching {
        store.cached().filter { it.code.isNotEmpty() }.mapNotNull { g ->
            if (g.code == "PSP") store.prefs.getString("save-title:${g.key}", null)?.let { "PSP:$it" to g.name }
            else g.romName.substringAfterLast('/').takeIf { it.isNotBlank() }?.let { "${g.code}:${SaveRules.label(it, store.extensionsFor(g.code))}" to g.name }
        }.toMap()
    }.getOrDefault(emptyMap())

    val arquivos get() = jogos.flatMap { it.arquivos }
    /** Sem os arquivos de PSP que esperam a escolha da pasta: sincronizar não mexe neles. */
    val pending get() = arquivos.groupBy { it.group }.values.sumOf { lista -> SavesConjunto.segurar(lista.first().group, lista.map { it.item }).count { it.action in setOf("push", "pull", "forget") } }

    private fun perform(action: () -> CloudFeedback) {
        if (busy) return
        busy = true; info = "Conferindo e aplicando…"
        flows.workExecute {
            val feedback = action()
            flows.runUi { busy = false; info = feedback.message; flows.toastText(feedback.message); flows.notifyChanged(); reopen()
                // Mesmo com erro em um arquivo, os outros já foram: a lista precisa mostrar isso, com o erro no alto.
                load(feedback.message.takeUnless { feedback.complete }) }
        }
    }
    fun syncAll() { val p = phone?.getOrNull() ?: return; perform { CloudFeedback.batch { p.apply(filter = filter) } } }
    fun keepLocal(group: String, item: CloudItem) { val p = phone?.getOrNull() ?: return; perform { CloudFeedback.resolve("Mantido o do celular: ${item.path}") { p.resolve(group, item.path, "local") } } }
    fun keepFolder(group: String, folder: String) {
        val p = phone?.getOrNull() ?: return
        confirm = NoticeState("Manter a pasta deste celular?", "$folder\n\nEla passa a valer para todos os aparelhos. A versão da nuvem fica no histórico de quem a tinha.", "Manter a do celular", "Voltar") {
            perform { CloudFeedback.resolve("Mantida a pasta do celular: $folder") { p.resolveFolder(group, folder, null) } }
        }
    }
    fun useFolder(group: String, folder: String, lado: SavesConjunto.Lado, nome: String) {
        val p = phone?.getOrNull() ?: return
        confirm = NoticeState("Usar a pasta da nuvem?", "$folder\n$nome\n\nFeche o emulador antes. A pasta deste celular vai para o histórico e dá para restaurar.", "Usar a da nuvem", "Voltar") {
            perform { CloudFeedback.resolve("Pasta da nuvem em uso: $folder") { p.resolveFolder(group, folder, lado.versoes) } }
        }
    }
    fun useRemote(group: String, item: CloudItem, sha: String) {
        val p = phone?.getOrNull() ?: return
        val deleted = sha in item.deletedHeads
        confirm = NoticeState(item.path, if (deleted) "Guardar a cópia local no histórico e aceitar a exclusão explícita deste save?" else "Usar esta versão da nuvem? A versão local fica no histórico.", "Confirmar", "Manter") {
            perform { CloudFeedback.resolve("Versão escolhida: ${item.path}") { p.resolve(group, item.path, "remote", sha) } }
        }
    }
    fun forget(group: String, item: CloudItem) {
        val p = phone?.getOrNull() ?: return
        confirm = NoticeState("Esquecer este save: ${item.path}", "Retirar somente este save do uso e impedir que os outros aparelhos restaurem a versão antiga? Cópias locais vão para o histórico na próxima sincronização; blobs antigos permanecem. Saves de outros jogos ficam.", "Esquecer este save", "Manter") {
            perform { CloudFeedback.resolve("Save esquecido com histórico: ${item.path}") { p.forget(group, item) } }
        }
    }

    // --- Versões guardadas neste celular (funcionam sem internet) ------------------------------------------------------------------
    fun toggleVersions(a: SavesPainel.Arquivo) { if (versoes.remove(a.chave) == null) readVersions(a) }
    private fun readVersions(a: SavesPainel.Arquivo) = flows.workExecute {
        val r = runCatching { FileSync(flows.store).versions(a.group, a.item.path) }
        flows.runUi { r.onSuccess { versoes[a.chave] = it }.onFailure { flows.toastText(it.message ?: "Não foi possível ler as versões.") } }
    }
    private fun reopen() {
        pastas.values.toList().forEach { readFolder(it.group, it.folder) }
        arquivos.filter { it.chave in versoes }.forEach { readVersions(it) }
    }
    private fun local(a: SavesPainel.Arquivo, reload: Boolean, action: (FileSync) -> String) = local(reload, { if (a.chave in versoes || it) readVersions(a) }, action)
    private fun local(reload: Boolean, reread: (Boolean) -> Unit, action: (FileSync) -> String) {
        if (busy) return
        busy = true
        flows.workExecute {
            val r = runCatching { action(FileSync(flows.store)) }
            flows.runUi {
                busy = false; flows.toastText(r.getOrElse { it.message ?: "Não foi possível concluir." })
                reread(r.isSuccess)
                if (r.isSuccess && reload) { flows.notifyChanged(); load(r.getOrNull()) }
            }
        }
    }
    fun pinCurrent(a: SavesPainel.Arquivo) = local(a, false) { if (it.pinCurrent(a.group, a.item.path)) "★ Save atual fixado." else "O save atual já estava fixado." }
    fun pin(a: SavesPainel.Arquivo, v: LocalVersion) = local(a, false) { it.pin(v, !v.pinned); if (v.pinned) "Versão solta: volta a contar nas 10 do histórico." else "★ Versão fixada." }

    // --- Save de PSP: a pasta inteira ---------------------------------------------------------------------------------------------
    fun toggleFolder(group: String, folder: String) { if (pastas.remove("$group/$folder") == null) readFolder(group, folder) }
    private fun readFolder(group: String, folder: String) = flows.workExecute {
        val r = runCatching { FileSync(flows.store).folderVersions(group, folder) }
        flows.runUi { r.onSuccess { pastas["$group/$folder"] = it }.onFailure { flows.toastText(it.message ?: "Não foi possível ler as versões.") } }
    }
    private fun folder(group: String, folder: String, reload: Boolean, action: (FileSync) -> String) = local(reload, { readFolder(group, folder) }, action)
    fun pinFolder(group: String, folder: String) = folder(group, folder, false) { if (it.pinFolder(group, folder)) "★ Pasta atual fixada." else "A pasta atual já estava fixada." }
    fun pinPoint(f: FolderVersions, p: SavesConjunto.Ponto) = folder(f.group, f.folder, false) { it.pinPoint(f, p, !p.fixada); if (p.fixada) "Versão solta: volta a contar nas 10 do histórico." else "★ Pasta fixada." }
    fun restorePoint(f: FolderVersions, p: SavesConjunto.Ponto, date: String) {
        confirm = NoticeState("Restaurar a pasta inteira?", "${f.folder}\nComo estava até $date · ${f.changes(p).size} arquivo(s) mudam\n\nFeche o emulador antes. O que está em uso vai para o histórico, e a pasta restaurada segue para a nuvem na próxima sincronização.", "Restaurar", "Manter o atual") {
            folder(f.group, f.folder, true) { it.restoreFolder(f, p); "Pasta de $date restaurada." }
        }
    }
    fun restore(a: SavesPainel.Arquivo, v: LocalVersion, date: String) {
        confirm = NoticeState("Restaurar esta versão?", "${SavesPainel.tipo(a.group, a.item.path)}\nGuardada em $date\n\nFeche o emulador antes. O save em uso vai para o histórico, e a versão restaurada segue para a nuvem na próxima sincronização.", "Restaurar", "Manter o atual") {
            local(a, true) { it.restoreLocal(v); "Versão de $date restaurada." }
        }
    }
}

/** Mais › Saves: lista de jogos e, ao escolher um, a ficha dele. Aberta pela ficha do jogo, mostra direto os arquivos daquele jogo. */
@Composable
fun SavesScreen(flows: GameFlows, page: Page.Saves, onBack: () -> Unit, modifier: Modifier = Modifier) {
    val model = remember(page) { flows.savesModel(page) }
    val env = remember(flows) { ToolEnv(flows) }
    var aberto by remember(page) { mutableStateOf<String?>(null) }
    var ultimo by remember(page) { mutableStateOf<String?>(null) }
    LaunchedEffect(page) { model.load() }
    val jogo = if (page.list) model.jogos.firstOrNull { it.chave == aberto } else null
    fun fechar() { aberto = null; model.versoes.clear(); model.pastas.clear() }
    BackHandler(enabled = jogo != null) { fechar() }
    when {
        jogo != null -> key(jogo.chave) {
            PageFrame(jogo.nome, ::fechar, modifier) {
                Text(listOfNotNull(sistema(env, jogo.code).takeUnless { jogo.outros }, model.info).joinToString("\n"), fontSize = 14.sp)
                SavesDoJogo(env, model, jogo.arquivos)
            }
        }
        page.list -> SavesLista(env, page, model, ultimo, onBack, modifier) { ultimo = it; aberto = it }
        else -> PageFrame(page.title ?: page.game.name, onBack, modifier) {
            Text(model.info, fontSize = 14.sp)
            SavesAcoes(model)
            SavesDoJogo(env, model, model.arquivos)
        }
    }
    model.confirm?.let { n ->
        AlertDialog(onDismissRequest = { model.confirm = null }, title = { Text(n.title) }, text = { Text(n.text, fontSize = 14.sp) },
            confirmButton = { TextButton({ model.confirm = null; n.onConfirm?.invoke() }) { Text(n.confirm ?: "Confirmar") } },
            dismissButton = { TextButton({ model.confirm = null }) { Text(n.dismiss) } })
    }
}

private fun sistema(env: ToolEnv, code: String) = env.store.folders[code] ?: code.ifBlank { "Fora das pastas por sistema" }

@Composable
private fun SavesAcoes(model: SavesModel) = ButtonFlow {
    item { RingButton("Comparar novamente") { if (!model.busy) model.load() } }
    if (model.pending > 0) item { RingButton("Sincronizar agora (${model.pending})") { model.syncAll() } }
}

@Composable
private fun SavesLista(env: ToolEnv, page: Page.Saves, model: SavesModel, ultimo: String?, onBack: () -> Unit, modifier: Modifier, onOpen: (String) -> Unit) {
    // Voltar da ficha devolve o foco ao jogo dela; se ele sumiu da lista, vale o "‹ Voltar".
    val volta = remember { ultimo?.takeIf { u -> model.jogos.any { it.chave == u } } }
    val fr = remember { FocusRequester() }
    if (volta != null) LaunchedEffect(Unit) { kotlinx.coroutines.delay(100); runCatching { fr.requestFocus() } }
    PageFrame(page.title ?: page.game.name, onBack, modifier, focus = volta == null) {
        Text(model.info, fontSize = 14.sp)
        SavesAcoes(model)
        val (pendentes, demais) = model.jogos.filter { !it.outros }.partition { it.pendente }
        listOf("Pendentes" to pendentes, (if (demais.any { it.situacao == SavesPainel.OFFLINE }) "Neste celular" else "Em dia") to demais, "Outros arquivos" to model.jogos.filter { it.outros }).forEach { (titulo, lista) ->
            if (lista.isEmpty()) return@forEach
            Text("$titulo (${lista.size})", fontWeight = FontWeight.Bold, fontSize = 17.sp)
            lista.forEach { j ->
                key(j.chave) {
                    val texto = listOfNotNull(j.nome, sistema(env, j.code).takeUnless { j.outros }, j.arquivos.first().item.takeIf { j.pendente }?.let { SavesPainel.situacao(it) }).joinToString(" · ")
                    RingButton(texto, Modifier.fillMaxWidth().then(if (j.chave == volta) Modifier.focusRequester(fr) else Modifier)) { onOpen(j.chave) }
                }
            }
        }
    }
}

@Composable
private fun SavesDoJogo(env: ToolEnv, model: SavesModel, arquivos: List<SavesPainel.Arquivo>) {
    val fraca = MaterialTheme.colorScheme.onSurfaceVariant
    if (arquivos.isEmpty()) { if (model.loaded) Text("Nenhum save deste jogo por aqui.", color = fraca); return }
    // PSP: a pasta é um save só. Versões e fixar ficam nela; nos arquivos sobra o que é de cada um (conflito, esquecer).
    val porPasta = arquivos.groupBy { SavesConjunto.pasta(it.group, it.item.path) }
    porPasta[null]?.let { Arquivos(env, model, it) }
    porPasta.forEach { (pasta, dela) -> if (pasta != null) key(pasta) { PastaDoSave(env, model, dela.first().group, pasta, dela); Arquivos(env, model, dela, dela.any { it.item.action == "conflict" }) } }
}

@Composable
private fun PastaDoSave(env: ToolEnv, model: SavesModel, group: String, pasta: String, arquivos: List<SavesPainel.Arquivo>) {
    val fraca = MaterialTheme.colorScheme.onSurfaceVariant
    val aberta = model.pastas["$group/$pasta"]
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        HorizontalDivider()
        Text("Pasta $pasta", fontWeight = FontWeight.Bold, fontSize = 17.sp)
        Text("Um save só, com ${arquivos.size} arquivo(s): volta e é fixado inteiro.", fontSize = 13.sp, color = fraca)
        val conflito = arquivos.any { it.item.action == "conflict" }
        // Resolver tira os botões da escolha: o foco passa para "Versões anteriores da pasta".
        val versoesFr = remember { FocusRequester() }
        var antes by remember { mutableStateOf(conflito) }
        LaunchedEffect(conflito) { if (antes && !conflito) runCatching { versoesFr.requestFocus() }; antes = conflito }
        if (conflito) {
            val aqui = arquivos.mapNotNull { model.emUso[it.chave]?.modified }.maxOrNull()
            Text("Conflito: escolha de quem fica a pasta inteira. Até lá, nenhum arquivo dela sincroniza." + (aqui?.let { "\nNeste celular: gravada em ${env.date(it)}" } ?: ""), fontSize = 14.sp)
            ButtonFlow {
                if (arquivos.any { it.item.local != null }) item { RingButton("Manter a do celular") { model.keepFolder(group, pasta) } }
                items(SavesConjunto.lados(arquivos.map { it.item })) { lado ->
                    val nome = lado.devices.joinToString { SavesPainel.aparelho(it, model.device) } + (if (lado.at > 0) " · enviada em ${env.date(lado.at * 1000)}" else "")
                    RingButton("Usar a da nuvem · $nome") { model.useFolder(group, pasta, lado, nome) }
                }
            }
        }
        if (arquivos.any { it.item.local != null }) ButtonFlow {
            item { RingButton((if (aberta != null) "▾ " else "▸ ") + "Versões anteriores da pasta", Modifier.focusRequester(versoesFr)) { model.toggleFolder(group, pasta) } }
            item { RingButton("Fixar a pasta atual") { model.pinFolder(group, pasta) } }
        }
        if (aberta != null && aberta.points.isEmpty()) Text("Nenhuma versão guardada neste celular.", fontSize = 13.sp, color = fraca)
        aberta?.points?.forEach { p -> key(p.id) {
            val data = env.date(p.saiu); val emUso = aberta.changes(p).isEmpty(); val incertos = p.linhas.filter { it.incerto }.map { it.nome }
            Column(Modifier.padding(start = 16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text((if (p.fixada) "★ Fixada · " else "") + "em uso até $data · ${p.linhas.size} arquivo(s) · ${env.bytes(aberta.size(p))}", fontSize = 14.sp)
                if (incertos.isNotEmpty()) Text("Sem cópia dessa data, vai a mais próxima: ${incertos.joinToString()}", fontSize = 13.sp, color = fraca)
                ButtonFlow {
                    item { RingButton(if (p.fixada) "Soltar" else "★ Fixar") { model.pinPoint(aberta, p) } }
                    item { RingButton(if (emUso) "Já em uso" else "Restaurar a pasta") { if (emUso) env.toast("Esta versão já é a que está em uso.") else model.restorePoint(aberta, p, data) } }
                }
            }
        } }
    }
}

@Composable
private fun Arquivos(env: ToolEnv, model: SavesModel, arquivos: List<SavesPainel.Arquivo>, presa: Boolean = false) {
    val fraca = MaterialTheme.colorScheme.onSurfaceVariant
    arquivos.forEach { a -> key(a.chave) {
        val daPasta = SavesConjunto.pasta(a.group, a.item.path) != null
        val item = a.item
        // Resolver o conflito tira os botões da escolha: o foco passa para "Versões anteriores" do mesmo save.
        val versoesFr = remember { FocusRequester() }
        var antes by remember { mutableStateOf(item.action) }
        LaunchedEffect(item.action) { if (antes == "conflict" && item.action != "conflict") runCatching { versoesFr.requestFocus() }; antes = item.action }
        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            HorizontalDivider()
            Text(SavesPainel.tipo(a.group, item.path), fontWeight = FontWeight.Bold)
            Text((if (presa && item.action != "same") "Espera a escolha da pasta" else SavesPainel.situacao(item)) + (model.emUso[a.chave]?.let { "\nNeste celular: ${env.date(it.modified)} · ${env.bytes(it.size)}" } ?: ""), fontSize = 13.sp, color = fraca)
            ButtonFlow {
                if (item.action == "conflict" && !daPasta) {
                    if (item.local != null) item { RingButton("Manter o do celular") { model.keepLocal(a.group, item) } }
                    items(item.heads.entries.toList()) { (sha, devices) ->
                        val quando = item.sentAt[sha]?.takeIf { it > 0 }?.let { " · enviado em ${env.date(it * 1000)}" }.orEmpty()
                        RingButton((if (sha in item.deletedHeads) "Aceitar a exclusão" else "Usar o da nuvem") + " · ${devices.joinToString { SavesPainel.aparelho(it, model.device) }}$quando") { model.useRemote(a.group, item, sha) }
                    }
                }
                if (!daPasta) item { RingButton((if (a.chave in model.versoes) "▾ " else "▸ ") + "Versões anteriores", Modifier.focusRequester(versoesFr)) { model.toggleVersions(a) } }
                if (item.local != null && !daPasta) item { RingButton("Fixar o save atual") { model.pinCurrent(a) } }
                if (item.action != "forget" && item.action != SavesPainel.OFFLINE) item { RingButton("Esquecer este save…") { model.forget(a.group, item) } }
            }
            model.versoes[a.chave]?.let { lista ->
                if (lista.isEmpty()) Text("Nenhuma versão guardada neste celular.", fontSize = 13.sp, color = fraca)
                lista.forEach { v -> key(v.id) {
                    val data = env.date(v.created); val emUso = v.file.sha256 == v.current
                    Column(Modifier.padding(start = 16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text((if (v.pinned) "★ Fixada · " else "") + "$data · ${env.bytes(v.file.size)}", fontSize = 14.sp)
                        ButtonFlow {
                            item { RingButton(if (v.pinned) "Soltar" else "★ Fixar") { model.pin(a, v) } }
                            // O botão não some ao restaurar: sumir com o foco nele jogaria o controle para "‹ Voltar".
                            item { RingButton(if (emUso) "Já em uso" else "Restaurar") { if (emUso) env.toast("Esta versão já é a que está em uso.") else model.restore(a, v, data) } }
                        }
                    }
                } }
            }
        }
    } }
}
