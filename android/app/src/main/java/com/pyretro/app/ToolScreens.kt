package com.pyretro.app

import android.content.Intent
import android.os.SystemClock
import android.provider.DocumentsContract
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import org.json.JSONArray
import org.json.JSONObject

/**
 * A5: as telas que eram da MainActivity (Views e diálogos) agora são páginas Compose da casca. A lógica sem tela é a mesma (SpaceStore, FileSync,
 * PlaylistStore, TextureStore, CloudIndex, NotebookExtras…); aqui só há estado e botões, todos com anel de foco para o controle (N15).
 */
internal class ToolEnv(val flows: GameFlows) {
    val store get() = flows.store
    val drive get() = flows.drive
    fun <T> bg(job: () -> T, done: (Result<T>) -> Unit) = flows.workExecute { val r = runCatching(job); flows.runUi { done(r) } }
    fun toast(text: String) = flows.toastText(text)
    fun fail(error: Throwable) = toast(ToolRules.failureText(error))
    fun confirm(title: String, text: String, label: String, cancel: String = "Cancelar", action: () -> Unit) { flows.notice = NoticeState(title, text, label, cancel, onConfirm = action) }
    fun info(title: String, text: String) { flows.notice = NoticeState(title, text) }
    fun bytes(value: Long): String = android.text.format.Formatter.formatFileSize(flows.activity, value)
    fun date(ts: Long): String = java.text.SimpleDateFormat("dd/MM/yyyy HH:mm", java.util.Locale.getDefault()).format(java.util.Date(ts))
    fun needsNotebook(): Boolean { if (store.online) return true; toast("Esta função precisa do notebook online. Ligue o Tailscale e tente de novo."); return false }

    /** PSP/3DS: depois de saber o ID do título, abre os saves só desse jogo (3DS pergunta a árvore quando há mais de uma). */
    fun openTitleSaves(game: Game, title: String) {
        fun open(tree: String?) { flows.page = Page.Saves(game, "💾 ${game.name} · $title", { group, path -> SaveIdRules.matches(group, path, title) && (tree == null || path.startsWith("$tree/")) }, true) }
        if (game.code != "3DS") { open(null); return }
        toast("Conferindo árvores de saves 3DS…")
        bg({ flows.phone().getOrThrow().paths("3ds-saves").let { SaveIdRules.trees(it, title) } }) { r ->
            r.onSuccess { trees ->
                if (trees.size <= 1) open(trees.singleOrNull())
                else flows.choice = ChoiceState("Qual árvore 3DS o emulador usa?", trees) { open(trees[it]) }
            }.onFailure { flows.notice = NoticeState("Saves 3DS indisponíveis", it.message ?: "", "Escolher pasta") { flows.pickSyncFolder("3ds-saves") } }
        }
    }
    fun openEmulatorSaves(game: Game) {
        val groups = SaveIdRules.groups(game.code).toSet()
        flows.page = Page.Saves(game, "💾 Todos os jogos de ${if (game.code == "PSP") "PPSSPP" else "3DS · saves e extdata"}", { group, _ -> group in groups }, true)
    }
}

object ToolRules {
    fun failureText(error: Throwable): String {
        val offline = generateSequence(error) { it.cause }.any { it is java.net.UnknownHostException || it is java.net.ConnectException || it is java.net.SocketTimeoutException }
        return if (offline) "Sem conexão com a internet agora. Mostrando o que está salvo no celular; o app tenta de novo sozinho." else error.message ?: "Não foi possível concluir."
    }
    /** Página [page] (base 0) de [size] itens, com o total de páginas (mínimo 1). */
    fun <T> pageOf(items: List<T>, page: Int, size: Int): Pair<List<T>, Int> {
        val pages = ((items.size + size - 1) / size).coerceAtLeast(1)
        return items.drop(page.coerceIn(0, pages - 1) * size).take(size) to pages
    }
    val EMULATOR_APPS = listOf("Tailscale" to listOf("com.tailscale.ipn"), "RetroArch" to listOf("com.retroarch.aarch64", "com.retroarch"),
        "PPSSPP" to listOf("org.ppsspp.ppssppgold", "org.ppsspp.ppsspp"), "3DS · Lime3DS / Azahar" to listOf("io.github.lime3ds.android", "io.github.azahar_emu.azahar"),
        "Xbox · XBXPlay" to listOf("com.grill.xbxplay"), "PC · Moonlight" to listOf("com.limelight"))
    val SPACE_FILTERS = listOf("Todos", "Finalizados", "Não finalizados", "Fixados", "Finalizados removíveis")
}

/** Lista de botões com Anterior/Próxima (a página já rola; 12 itens por vez mantêm a composição leve). */
@Composable
internal fun PagedButtons(items: List<Pair<String, () -> Unit>>, size: Int = 12) {
    var page by remember(items.size) { mutableIntStateOf(0) }
    val (shown, pages) = ToolRules.pageOf(items, page, size)
    if (items.isEmpty()) Text("Nenhum item disponível.", color = MaterialTheme.colorScheme.onSurfaceVariant)
    shown.forEach { (label, action) -> RingButton(label, Modifier.fillMaxWidth(), onClick = action) }
    if (pages > 1) ButtonFlow() {
        if (page > 0) item { RingButton("Anterior") { page-- } }
        if (page + 1 < pages) item { RingButton("Próxima") { page++ } }
        item { Text("${page + 1}/$pages", fontSize = 13.sp) }
    }
}

@Composable
private fun Hint(text: String) = Text(text, fontSize = 13.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

/** Despachante das ferramentas: cada [Page.Tool] vira uma página; [onOpenGame] abre a ficha (e fecha a ferramenta). */
@Composable
fun ToolHost(flows: GameFlows, tool: Page.Tool, onOpenGame: (Game) -> Unit, onBack: () -> Unit, modifier: Modifier = Modifier) {
    val env = remember(flows) { ToolEnv(flows) }
    when (tool.id) {
        "adicionar" -> AdicionarTool(env, onBack, modifier)
        "apps" -> AppsTool(env, onBack, modifier)
        "trash" -> TrashTool(env, onBack, modifier)
        "pending" -> PendingTool(env, onOpenGame, onBack, modifier)
        "folders" -> FoldersTool(env, onBack, modifier)
        "sync-files" -> SyncFilesTool(env, onBack, modifier)
        "space" -> SpaceTool(env, onBack, modifier)
        "organize" -> OrganizeTool(env, onBack, modifier)
        "textures" -> TexturesTool(env, tool.game, onBack, modifier)
        "index" -> IndexTool(env, onBack, modifier)
        "playlists" -> PlaylistsTool(env, onBack, modifier)
        "title-saves" -> tool.game?.let { TitleSavesTool(env, it, onBack, modifier) }
    }
}

@Composable
private fun AppsTool(env: ToolEnv, onBack: () -> Unit, modifier: Modifier) {
    val pm = env.flows.activity.packageManager
    PageFrame("Emuladores e conexões", onBack, modifier) {
        Hint("Aplicativo encontrado significa apenas que pode ser aberto. Login, pareamento, VPN, cores e funcionamento em jogo precisam ser conferidos no próprio aplicativo.")
        ToolRules.EMULATOR_APPS.forEach { (label, packages) ->
            val installed = packages.firstOrNull { pm.getLaunchIntentForPackage(it) != null }
            RingButton("$label · ${if (installed == null) "não encontrado" else "abrir"}", Modifier.fillMaxWidth()) { if (installed != null) env.flows.openPackage(installed) }
        }
    }
}

@Composable
private fun TrashTool(env: ToolEnv, onBack: () -> Unit, modifier: Modifier) {
    var items by remember { mutableStateOf(env.store.prefs.all.filterKeys { it.startsWith("rom-trash:") }) }
    PageFrame("Lixeira de ROMs deste celular", onBack, modifier) {
        Hint("Arquivos ficam na pasta original com nome .pyretro-trash-. Saves e estados não entram nesta lixeira. No Drive, recupere pela lixeira do Google.")
        if (items.isEmpty()) Text("Nenhuma ROM nesta lixeira.", fontSize = 15.sp)
        items.forEach { (key, value) ->
            RingButton("Restaurar $value", Modifier.fillMaxWidth()) {
                env.bg({ RomRemoval(env.store).restore(key.removePrefix("rom-trash:")) }) { r ->
                    r.onSuccess { items = env.store.prefs.all.filterKeys { it.startsWith("rom-trash:") }; env.flows.notifyChanged() }.onFailure(env::fail)
                }
            }
        }
    }
}

@Composable
private fun PendingTool(env: ToolEnv, onOpenGame: (Game) -> Unit, onBack: () -> Unit, modifier: Modifier) {
    val pending = remember { StatusStore(env.store).pending().groupBy { it.key } }
    val games = remember { env.flows.allGames() }
    PageFrame("Alterações pendentes", onBack, modifier) {
        PagedButtons(pending.map { (key, items) ->
            val game = games.find { it.key == key }
            ((game?.name ?: "Jogo fora do catálogo atual") + " · ${items.count { !it.time }} progresso / ${items.count { it.time }} tempo" + if (items.any { it.conflict }) " · conferir no notebook" else "") to {
                if (game != null) onOpenGame(game)
                else env.info("Pendência preservada", "Este jogo não está no catálogo atual. Atualize o catálogo e confira o registro no notebook. Jogos exclusivamente locais não criam um cadastro no PC automaticamente.")
            }
        })
    }
}

@Composable
private fun FoldersTool(env: ToolEnv, onBack: () -> Unit, modifier: Modifier) {
    val sync = remember { FileSync(env.store) }
    val tick = env.flows.tick
    val rows = remember(tick) {
        val explicit = env.store.prefs.all.keys.filter { it.startsWith("tree:") }.map { it.removePrefix("tree:") }.toSet()
        StatusStore(env.store).folders().filter { it.code == "ROOT" || it.code == "retroarch" || it.code in explicit }
    }
    PageFrame("Pastas e permissões", onBack, modifier) {
        PagedButtons(rows.map { folder ->
            val state = when (folder.access) {
                FolderAccess.UNSELECTED -> "não escolhida"
                FolderAccess.RESELECT -> "sem leitura persistente · escolher novamente"
                FolderAccess.READ_ONLY -> "leitura salva · conceder escrita para copiar"
                FolderAccess.READ_WRITE -> "leitura e escrita salvas"
            }
            "${folder.label} · $state" to { if (folder.code == "retroarch" || folder.code in sync.groups) env.flows.pickSyncFolder(folder.code) else env.flows.pickFolder(folder.code) }
        })
    }
}

@Composable
private fun SyncFilesTool(env: ToolEnv, onBack: () -> Unit, modifier: Modifier) {
    val sync = remember { FileSync(env.store) }
    var versionsOf by remember { mutableStateOf<String?>(null) }
    var versions by remember { mutableStateOf<List<LocalVersion>?>(null) }
    BackHandler(enabled = versionsOf != null) { versionsOf = null; versions = null }
    val groups = sync.groups.filterKeys { it in CloudPhone.prefixes }
    if (versionsOf != null) {
        val group = versionsOf!!
        LaunchedEffect(group) { env.bg({ FileSync(env.store).localHistory(group) }) { r -> r.onSuccess { versions = it }.onFailure { env.fail(it); versionsOf = null } } }
        PageFrame("Versões neste celular", { versionsOf = null; versions = null }, modifier) {
            val list = versions
            if (list == null) Text("Consultando versões locais…")
            else PagedButtons(list.map { v ->
                "${env.date(v.created)} · ${v.path} · ${v.file.size} B" to {
                    env.confirm("Restaurar versão local?", "${v.path}\n${env.date(v.created)}\nFeche o emulador. O arquivo atual também será preservado no histórico. A restauração funciona offline.", "Restaurar") {
                        env.bg({ FileSync(env.store).restoreLocal(v) }) { r -> r.onSuccess { env.toast("Versão restaurada. Analise a sincronização antes de copiar ao notebook.") }.onFailure(env::fail) }
                    }
                }
            })
        }
        return
    }
    PageFrame("Saves e estados", onBack, modifier) {
        Hint("Sincroniza direto pelo Drive (pasta Jogos/PyRetro-Nuvem), sem o notebook ligado. Feche os emuladores. Conflito nunca sobrescreve: você escolhe; versões substituídas ficam no histórico.")
        Hint("Estados ficam separados por aparelho. Saves e extdata de 3DS continuam compartilhados; jogos instalados ficam fora.")
        RingButton("☁ Comparar e sincronizar tudo", Modifier.fillMaxWidth()) { env.flows.page = Page.Saves(Game("", "overview", "Saves na nuvem", ""), "☁ Saves na nuvem", null, true) }
        RingButton("Escolher pasta RetroArch", Modifier.fillMaxWidth()) { env.flows.pickSyncFolder("retroarch") }
        groups.forEach { (group, label) -> RingButton("Pasta de $label", Modifier.fillMaxWidth()) { env.flows.pickSyncFolder(group) } }
        groups.forEach { (group, label) -> RingButton("Versões deste celular · $label", Modifier.fillMaxWidth()) { versionsOf = group } }
    }
}

@Composable
private fun SpaceTool(env: ToolEnv, onBack: () -> Unit, modifier: Modifier) {
    var snapshot by remember { mutableStateOf<SpaceSnapshot?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var rescan by remember { mutableIntStateOf(0) }
    var selected by remember { mutableStateOf<SpaceRom?>(null) }
    var system by remember { mutableIntStateOf(0) }
    var filter by remember { mutableIntStateOf(0) }
    var help by remember { mutableStateOf(false) }
    var pinTick by remember { mutableIntStateOf(0) }
    BackHandler(enabled = selected != null) { selected = null }
    LaunchedEffect(rescan) {
        snapshot = null; error = null
        val catalog = env.store.cached()
        env.bg({ SpaceStore(env.store).scan(catalog) }) { r -> r.onSuccess { snapshot = it }.onFailure { error = it.message ?: "Não foi possível ler o espaço." } }
    }
    val snap = snapshot
    val item = selected
    if (item != null) {
        val pinned = remember(pinTick, item) { SpaceStore(env.store).pinned(item.game) }
        val queue = remember(pinTick, item) { runCatching { DownloadQueue.get(env.store).contains(item.game.key) }.getOrDefault(false) }
        val removable = DownloadQueueRules.removable(pinned, queue, item.stamp.name.substringAfterLast('.'))
        PageFrame(item.game.name, { selected = null }, modifier) {
            Text((item.stamp.size?.let(env::bytes) ?: "Tamanho desconhecido") + " · ${env.store.folders[item.game.code]}" + (if (item.finished) " · finalizado" else ""), fontSize = 14.sp)
            RingButton(if (pinned) "Desfixar · permitir remoção" else "Fixar · manter baixado", Modifier.fillMaxWidth()) {
                runCatching { SpaceStore(env.store).setPinned(item.game, !pinned); env.flows.notifyChanged(); pinTick++ }.onFailure { env.info("Fixação", it.message ?: "Não foi possível fixar.") }
            }
            RingButton("Remover somente esta ROM local", Modifier.fillMaxWidth()) {
                if (!removable) { env.info("Remoção", "Para remover, desfixe/retire da fila. CUE/M3U exigem conferir o conjunto no notebook."); return@RingButton }
                env.confirm("Excluir ROM local?", "${item.game.name}\n${item.stamp.name}\nApenas esta ROM será removida. Saves, estados, BIOS, texturas, progresso, histórico e origem permanecem. A ROM será conferida novamente.", "Excluir ROM") {
                    env.bg({ env.store.removeLocal(item.game, item.stamp); PlaylistStore(env.store).afterChange(item.game.code) }) { r ->
                        r.onSuccess { env.toast("ROM removida. $it"); env.flows.notifyChanged(); selected = null; rescan++ }.onFailure(env::fail)
                    }
                }
            }
            if (!removable) Hint("Para remover, desfixe/retire da fila. CUE/M3U exigem conferir o conjunto no notebook.")
        }
        return
    }
    PageFrame("Espaço e jogos fixados", onBack, modifier) {
        if (error != null) { Text(error!!); return@PageFrame }
        if (snap == null) { Text("Lendo nomes e tamanhos das ROMs locais…"); return@PageFrame }
        Text("${snap.roms.size} ROM(s) · ${env.bytes(snap.roms.sumOf { it.stamp.size ?: 0 })} medidos · ${snap.roms.count { it.stamp.size == null }} tamanho(s) desconhecido(s).\nLivre para o app/checkpoints: ${env.bytes(snap.privateFree)}.", fontSize = 14.sp)
        if (snap.errors.isNotEmpty()) Hint("Leitura parcial: ${snap.errors.joinToString()}. Atualize as permissões; os totais cobrem apenas o que pôde ser lido.")
        RingButton((if (help) "▾ " else "▸ ") + "O que esta tela inclui", Modifier.fillMaxWidth()) { help = !help }
        if (help) Hint("Somente ROMs das pastas escolhidas, uma vez por documento. Tamanho desconhecido não significa zero. Saves, estados, texturas, BIOS e históricos ficam preservados e não entram nesse total. Fixar protege a ROM; desfixar não apaga. A remoção é individual, confirmada e confere novamente a ROM. Downloads precisam de espaço para checkpoint privado e cópia final.")
        val systems = listOf("Todos os sistemas") + snap.roms.map { it.game.code }.distinct().sorted()
        ButtonFlow() { systems.forEachIndexed { i, code -> item { RingButton(env.store.folders[code] ?: code, selected = system == i) { system = i } } } }
        ButtonFlow() { ToolRules.SPACE_FILTERS.forEachIndexed { i, name -> item { RingButton(name, selected = filter == i) { filter = i } } } }
        val pinChecker = remember(pinTick, snap) { SpaceStore(env.store).pinnedChecker() }
        val queued = remember(pinTick, snap) { runCatching { DownloadQueue.get(env.store).snapshot().filter { it.state != DownloadState.DONE }.map { it.game.key }.toSet() }.getOrDefault(emptySet()) }
        val shown = snap.roms.filter { r ->
            val pinned = pinChecker(r.game)
            (system == 0 || r.game.code == systems.getOrNull(system)) && when (filter) {
                1 -> r.finished; 2 -> !r.finished; 3 -> pinned
                4 -> r.finished && DownloadQueueRules.removable(pinned, r.game.key in queued, r.stamp.name.substringAfterLast('.'))
                else -> true
            }
        }
        Hint("${shown.size} ROM(s) · ${env.bytes(shown.sumOf { it.stamp.size ?: 0 })} medidos")
        PagedButtons(shown.map { r -> ((if (pinChecker(r.game)) "📌 " else "") + r.game.name + "\n" + (r.stamp.size?.let(env::bytes) ?: "Tamanho desconhecido") + " · ${env.store.folders[r.game.code]}") to { selected = r } })
        ButtonFlow() {
            item { RingButton("Atualizar leitura de espaço") { rescan++ } }
            item { RingButton("Downloads e cópias parciais") { env.flows.page = Page.Downloads } }
        }
    }
}

@Composable
private fun OrganizeTool(env: ToolEnv, onBack: () -> Unit, modifier: Modifier) {
    var items by remember { mutableStateOf<List<JSONObject>?>(null) }
    var reload by remember { mutableIntStateOf(0) }
    var message by remember { mutableStateOf("Lendo a pasta de organizar e os Downloads do notebook…") }
    LaunchedEffect(reload) {
        if (!env.needsNotebook()) { message = "Esta função precisa do notebook online."; return@LaunchedEffect }
        items = null
        env.bg({ env.flows.extras.organizePending() }) { r -> r.onSuccess { items = it }.onFailure { message = ToolRules.failureText(it) } }
    }
    PageFrame("🗂 Organizar ROMs novas", onBack, modifier) {
        Hint("Pasta de organizar e Downloads do notebook. Escolha o sistema: o nome sai limpo, a capa e o gênero são preenchidos; se já existir, o antigo vai para a lixeira do PC.")
        val list = items
        if (list == null) { Text(message); return@PageFrame }
        if (list.isEmpty()) Text("Nada esperando organização.", fontSize = 15.sp)
        list.forEach { item ->
            val member = item.optString("member").takeIf { it.isNotBlank() && it != "null" }
            val status = item.getString("status"); val exists = item.getJSONArray("exists_in")
            Text((if (item.getString("source") == "downloads") "⬇ " else "") + (member ?: item.getString("name")) +
                (if (status != "pronto") " · $status" else " → ${item.getString("final")}") +
                (if (!item.isNull("cover_image")) " · 🖼 capa ao lado" else "") + (if (exists.length() > 0) " · substitui o que existe" else ""), fontSize = 14.sp, fontWeight = FontWeight.Bold)
            val candidates = item.getJSONArray("candidates")
            ButtonFlow() {
                if (status == "pronto") items((0 until candidates.length()).map { candidates.getJSONObject(it).getString("code") }) { code ->
                    RingButton("→ $code") {
                        env.confirm("Organizar", "Mover ${item.getString("final")} para $code?", "Confirmar", "Voltar") {
                            env.toast("Organizando ${item.getString("final")}… capa e gênero podem levar um pouco.")
                            env.bg({ env.flows.extras.organizeMove(item.getString("id"), code) }) { r ->
                                r.onSuccess { d -> env.toast("${d.optString("message")} · capa: ${d.optString("cover").takeIf { it.isNotBlank() && it != "null" } ?: "não achada"} · gênero: ${d.optString("genero").takeIf { it.isNotBlank() && it != "null" } ?: "não achado"}"); reload++ }.onFailure(env::fail)
                            }
                        }
                    }
                }
                if (status != "baixando") item {
                    RingButton("Descartar") {
                        env.confirm("Descartar", "Mandar ${item.getString("name")} para a lixeira do notebook?", "Confirmar", "Voltar") {
                            env.bg({ env.flows.extras.organizeDiscard(item.getString("id")) }) { r -> r.onSuccess { env.toast("${item.getString("name")} foi para a lixeira."); reload++ }.onFailure(env::fail) }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun TexturesTool(env: ToolEnv, game: Game?, onBack: () -> Unit, modifier: Modifier) {
    val helper = remember { TextureStore(env.store) }
    var system by remember { mutableStateOf(if (game?.code == "3DS") "3DS" else "PSP") }
    var id by remember { mutableStateOf("") }
    var status by remember { mutableStateOf("") }
    var catalogRev by remember { mutableIntStateOf(0) }
    val catalog = remember(catalogRev) { helper.cached() }
    fun run(action: ((String) -> Unit) -> Int) {
        status = "Preparando texturas…"; var last = 0L
        env.bg({ action { text -> val now = SystemClock.elapsedRealtime(); if (now - last > 500) { last = now; env.flows.runUi { status = text } } } }) { r ->
            r.onSuccess { status = "$it textura(s) adicionada(s). Arquivos existentes preservados; confira carregar texturas no emulador." }.onFailure { status = ToolRules.failureText(it) }
        }
    }
    PageFrame("Texturas HD", onBack, modifier) {
        Hint("PSP e 3DS: instalar nas pastas compartilhadas escolhidas. Feche o emulador antes. ZIP local funciona offline; fontes RAR/7z usam o notebook para preparar o pacote. Ative carregar/substituir texturas no emulador.")
        if (game?.code == "PS") Hint("DuckStation guarda texturas em Android/data. No aparelho atual, a instalação exige o gerenciador do notebook via USB; o seletor Android não libera essa pasta.")
        ButtonFlow() { listOf("PSP", "3DS").forEach { code -> item { RingButton(code, selected = system == code) { system = code } } } }
        OutlinedTextField(id, { id = it }, Modifier.fillMaxWidth().tecladoSoNoConfirmar(), singleLine = true, label = { Text("ID: ULUS10279 ou title ID de 16 hexadecimais") })
        RingButton("Escolher pacote local ZIP / 7z / RAR", Modifier.fillMaxWidth()) {
            val title = id.trim().uppercase()
            if (!(if (system == "PSP") Regex("[A-Z]{4}[0-9]{5}") else Regex("[0-9A-F]{16}")).matches(title)) { env.toast("Informe o ID exato do jogo/região antes de importar."); return@RingButton }
            val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*").addCategory(Intent.CATEGORY_OPENABLE).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            env.flows.launch(intent) { result, data ->
                val uri = data?.data
                if (result != android.app.Activity.RESULT_OK || uri == null) return@launch
                val name = env.store.displayName(uri)
                if (name.substringAfterLast('.').lowercase() !in setOf("zip", "7z", "rar")) { env.toast("Escolha ZIP, 7z ou RAR."); return@launch }
                runCatching { env.flows.activity.contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION) }
                env.confirm("Instalar pacote local?", "$name\n$system · $title\nFeche o emulador. Texturas diferentes existentes não serão substituídas.", "Instalar") { run { progress -> helper.local(uri, system, title, progress) } }
            }
        }
        RingButton("Atualizar fontes disponíveis do notebook", Modifier.fillMaxWidth()) {
            status = "Atualizando fontes…"
            env.bg({ helper.catalog() }) { r -> r.onSuccess { status = ""; catalogRev++ }.onFailure { status = ToolRules.failureText(it) } }
        }
        if (status.isNotBlank()) Text(status, fontSize = 14.sp)
        Hint("Fontes PSP: confira o ID/região do seu jogo. Nenhum pacote é instalado automaticamente.")
        PagedButtons((0 until catalog.length()).map { catalog.getJSONObject(it) }.map { pack ->
            (pack.getString("nome") + " · " + pack.getString("id_jogo") + " · ${pack.optLong("tamanho") / 1024 / 1024} MB") to {
                env.confirm("Baixar texturas?", "${pack.getString("nome")}\n${pack.getString("id_jogo")}\nO notebook baixa/confere a fonte, prepara e envia ao celular. Pode levar vários minutos.", "Baixar e instalar") {
                    run { progress ->
                        val ready = helper.prepare(JSONObject().put("id", pack.getString("id")), progress)
                        try { helper.install(ready.first, ready.second.getString("sistema"), ready.second.getString("id_jogo"), progress) } finally { ready.first.delete() }
                    }
                }
            }
        })
    }
}

@Composable
private fun IndexTool(env: ToolEnv, onBack: () -> Unit, modifier: Modifier) {
    var code by remember { mutableStateOf<String?>(null) }
    BackHandler(enabled = code != null) { code = null }
    val current = code
    if (current == null) {
        PageFrame("Catálogo da nuvem / Drive", onBack, modifier) { PagedButtons(env.store.folders.map { (c, label) -> label to { code = c } }) }
        return
    }
    fun analyze(sources: JSONArray) {
        env.toast("Lendo nomes de arquivos na nuvem…"); val snapshot = env.store.cached()
        env.bg({ CloudIndex(env.store).analyze(current, sources, snapshot) }) { r ->
            r.onSuccess { plan ->
                env.confirm("Aplicar catálogo da nuvem?", "${plan.files.size} ROM(s) no índice, ${plan.matches.size} associação(ões) única(s), ${plan.ambiguous} jogo(s) ambíguo(s). Arquivos sem associação aparecem como entradas da nuvem. Vínculos manuais prevalecem. Nenhum download será iniciado.", "Aplicar índice") {
                    runCatching { CloudIndex(env.store).apply(plan) }.onSuccess { env.flows.notifyChanged(); env.toast("Índice atualizado. Escolha um jogo para baixar sob demanda.") }.onFailure(env::fail)
                }
            }.onFailure(env::fail)
        }
    }
    fun pick(tree: Boolean) {
        val intent = if (tree) Intent(Intent.ACTION_OPEN_DOCUMENT_TREE) else Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*").addCategory(Intent.CATEGORY_OPENABLE).putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION)
        env.flows.launch(intent) { result, data ->
            if (result != android.app.Activity.RESULT_OK || data == null) return@launch
            val uris = data.clipData?.let { clip -> (0 until clip.itemCount).map { clip.getItemAt(it).uri } } ?: listOfNotNull(data.data)
            if (uris.isEmpty()) return@launch
            runCatching {
                uris.forEach { env.flows.activity.contentResolver.takePersistableUriPermission(it, Intent.FLAG_GRANT_READ_URI_PERMISSION) }
                val sources = CloudIndex(env.store).sources(current); val seen = (0 until sources.length()).map { sources.getJSONObject(it).getString("uri") }.toMutableSet()
                uris.forEach { if (seen.add(it.toString())) sources.put(JSONObject().put("uri", it.toString()).put("tree", tree)) }
                analyze(sources)
            }.onFailure(env::fail)
        }
    }
    PageFrame("Nuvem · ${env.store.folders[current]}", { code = null }, modifier) {
        Hint("Escolha arquivos em lote ou uma pasta, se o provedor oferecer essa opção. O app indexa nomes e tamanhos, sem baixar ROMs. Associações únicas são propostas; homônimos ficam para sua escolha. Não precisa do notebook/Tailscale.")
        RingButton("Adicionar arquivos em lote", Modifier.fillMaxWidth()) { pick(false) }
        RingButton("Adicionar pasta do provedor", Modifier.fillMaxWidth()) { pick(true) }
        RingButton("Atualizar índice das origens escolhidas", Modifier.fillMaxWidth()) { analyze(CloudIndex(env.store).sources(current)) }
        RingButton("Limpar somente este índice", Modifier.fillMaxWidth()) {
            env.confirm("Limpar índice de ${env.store.folders[current]}?", "Remove apenas a lista de fontes e vínculos automáticos. ROMs locais, arquivos da nuvem e vínculos manuais ficam preservados.", "Limpar índice") {
                CloudIndex(env.store).apply(CloudPlan(current, JSONArray(), emptyList(), emptyMap(), 0)); env.flows.notifyChanged()
            }
        }
    }
}

@Composable
private fun PlaylistsTool(env: ToolEnv, onBack: () -> Unit, modifier: Modifier) {
    var code by remember { mutableStateOf<String?>(null) }
    var versions by remember { mutableStateOf<List<PlaylistVersion>?>(null) }
    var plan by remember { mutableStateOf<PlaylistPlan?>(null) }
    var automatic by remember { mutableStateOf(false) }
    BackHandler(enabled = code != null) { if (versions != null) versions = null else code = null }
    val names = remember { PlaylistStore(env.store).names }
    val current = code
    if (current == null) {
        PageFrame("Playlists do RetroArch", onBack, modifier) {
            PagedButtons(names.map { (c, label) -> label to { code = c } } + listOf("Último resultado" to { env.info("Playlists", env.store.prefs.getString("playlist-last", "Nenhuma atualização aplicada.") ?: "") }))
        }
        return
    }
    val label = names[current].orEmpty()
    val list = versions
    if (list != null) {
        PageFrame("Versões da playlist", { versions = null }, modifier) {
            PagedButtons(list.map { v ->
                "${env.date(v.created)} · ${v.name}" to {
                    env.confirm("Restaurar playlist?", "Feche o RetroArch. A versão atual será preservada. A atualização automática será desativada até você analisar novamente.", "Restaurar") {
                        env.bg({ PlaylistStore(env.store).restore(v, current) }) { r -> r.onSuccess { env.toast("Playlist restaurada; histórico preservado.") }.onFailure(env::fail) }
                    }
                }
            })
        }
        return
    }
    PageFrame(label, { code = null }, modifier) {
        RingButton("Analisar atualização", Modifier.fillMaxWidth()) {
            env.toast("Analisando playlist de $label…")
            env.bg({ PlaylistStore(env.store).plan(current) }) { r -> r.onSuccess { automatic = env.store.prefs.getBoolean("playlist-auto:$current", false); plan = it }.onFailure(env::fail) }
        }
        RingButton("Recuperar versão anterior", Modifier.fillMaxWidth()) {
            env.toast("Consultando histórico da playlist…")
            env.bg({ PlaylistStore(env.store).versions(current) }) { r -> r.onSuccess { versions = it }.onFailure(env::fail) }
        }
        RingButton("Desativar atualização automática", Modifier.fillMaxWidth()) { env.store.prefs.edit().putBoolean("playlist-auto:$current", false).apply(); env.toast("Atualização automática desativada para $label.") }
    }
    plan?.let { p ->
        AlertDialog(onDismissRequest = { plan = null }, title = { Text(p.name) },
            text = { Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("${p.added} entrada(s) nova(s), ${p.removed} ausente(s) da pasta local a retirar. Campos das entradas mantidas e itens de outras pastas serão preservados. O arquivo atual fica no histórico. Feche o RetroArch antes de aplicar.", fontSize = 14.sp)
                RingButton((if (automatic) "☑ " else "☐ ") + "Atualizar também após baixar/remover uma ROM pelo PyRetro", Modifier.fillMaxWidth(), selected = automatic) { automatic = !automatic }
            } },
            confirmButton = { TextButton({ val auto = automatic; plan = null
                env.bg({ PlaylistStore(env.store).apply(p, auto) }) { r -> r.onSuccess { env.toast("Playlist atualizada. Versão anterior preservada.") }.onFailure(env::fail) } }) { Text("Aplicar") } },
            dismissButton = { TextButton({ plan = null }) { Text("Cancelar") } })
    }
}

/** Saves de PSP/3DS: o ID do título vem do notebook (ou do cabeçalho da ROM 3DS); sem ID seguro, a pessoa escolhe a região ou abre o emulador inteiro. */
@Composable
private fun TitleSavesTool(env: ToolEnv, game: Game, onBack: () -> Unit, modifier: Modifier) {
    var candidates by remember { mutableStateOf<JSONArray?>(null) }
    var source by remember { mutableStateOf("") }
    var typed by remember { mutableStateOf("") }
    LaunchedEffect(game.key) {
        env.bg({
            val store = env.store
            val src = CloudRules.sha256((store.prefs.getString("cloud:${game.key}", null) ?: game.localUri?.let { uri -> "$uri|${runCatching { SpaceStore(store).stamp(uri) }.getOrNull()}" } ?: game.romName).toByteArray())
            val extras = env.flows.extras
            val mapping = if (store.online && game.id.isNotBlank()) runCatching { extras.saveIds(game.id) }.getOrNull() else extras.cachedSaveIds(game.id)
            val local = if (game.code == "3DS") game.localUri?.let { runCatching { read3dsId(env, it) }.getOrNull() } else null
            val identified = mapping?.optJSONArray("titleIds")?.let { ids -> if (ids.length() == 1 && mapping.optString("status") == "identified") ids.optString(0) else null }
            val saved = store.prefs.getString("save-title:${game.key}", null)?.takeIf { store.prefs.getString("save-title-source:${game.key}", null) == src }
            Triple(src, local ?: saved?.takeIf { SaveIdRules.valid(game.code, it) } ?: identified, mapping?.optJSONArray("candidates") ?: JSONArray())
        }) { r ->
            r.onSuccess { (src, title, cand) ->
                source = src
                if (title != null && SaveIdRules.valid(game.code, title)) { env.openTitleSaves(game, title) } else candidates = cand
            }.onFailure { env.fail(it); onBack() }
        }
    }
    fun choose(id: String) { env.store.prefs.edit().putString("save-title:${game.key}", id).putString("save-title-source:${game.key}", source).apply(); env.openTitleSaves(game, id) }
    PageFrame("Saves de ${game.name}", onBack, modifier) {
        val cand = candidates
        if (cand == null) { Text("Procurando o ID do título…"); return@PageFrame }
        Hint("Não há ID verificado deste jogo. Escolha a região/ID ou abra explicitamente todos os jogos do emulador. Extdata de 3DS exige escolha do grupo completo.")
        (0 until cand.length()).map { cand.getJSONObject(it) }.filter { SaveIdRules.valid(game.code, it.optString("titleId")) }.forEach { c ->
            RingButton("${c.optString("name")} · ${c.optString("titleId")}", Modifier.fillMaxWidth()) { choose(c.optString("titleId")) }
        }
        OutlinedTextField(typed, { typed = it }, Modifier.fillMaxWidth().tecladoSoNoConfirmar(), singleLine = true, label = { Text(if (game.code == "PSP") "Serial da região, ex.: ULUS12345" else "Program ID: 00040000xxxxxxxx") })
        RingButton("Usar este ID", Modifier.fillMaxWidth()) {
            val id = typed.trim().let { if (game.code == "PSP") it.uppercase() else it.lowercase() }
            if (!SaveIdRules.valid(game.code, id)) env.toast("ID inválido; confira a região do jogo.") else choose(id)
        }
        RingButton("Todos os jogos de ${if (game.code == "PSP") "PPSSPP" else "3DS (inclui extdata)"}", Modifier.fillMaxWidth()) { env.openEmulatorSaves(game) }
    }
}

/** Program ID da ROM 3DS deste celular (lê só os cabeçalhos, sem copiar o arquivo). */
private fun read3dsId(env: ToolEnv, uri: android.net.Uri): String = env.flows.activity.contentResolver.openFileDescriptor(uri, "r")!!.use { fd ->
    java.io.FileInputStream(fd.fileDescriptor).channel.use { channel ->
        SaveIdRules.programId(channel.size()) { offset ->
            val buffer = java.nio.ByteBuffer.allocate(512); channel.position(offset)
            while (buffer.hasRemaining() && channel.read(buffer) > 0) { }
            require(!buffer.hasRemaining()) { "Cabeçalho truncado." }; buffer.array()
        }
    }
}

/** Adicionar jogo: nome, plataforma e situação → até 5 candidatos do IGDB → prévia do que será gravado → confirmação → criar, atualizar ou unir. */
@Composable
private fun AdicionarTool(env: ToolEnv, onBack: () -> Unit, modifier: Modifier) {
    val api = remember { AdicionarApi(env.store) }
    var nome by rememberSaveable { mutableStateOf("") }
    var plataforma by rememberSaveable { mutableStateOf(AdicionarRules.PADRAO) }
    var loja by rememberSaveable { mutableStateOf("") }
    var situacao by rememberSaveable { mutableStateOf("tenho") }
    var busy by remember { mutableStateOf("") }
    var candidatos by remember { mutableStateOf<List<Candidato>?>(null) }
    var escolhido by remember { mutableStateOf<Candidato?>(null) }
    var previa by remember { mutableStateOf<Previa?>(null) }
    var resultado by remember { mutableStateOf<Resultado?>(null) }
    val capas = remember { mutableStateMapOf<String, androidx.compose.ui.graphics.ImageBitmap>() }
    fun capa(url: String) { if (url.isNotBlank() && url !in capas) env.bg({ env.flows.extras.thumbnail(url) }) { r -> r.getOrNull()?.let { capas[url] = it.asImageBitmap() } } }
    val corpo = { AdicionarRules.corpo(nome, plataforma, loja, situacao) }
    BackHandler(enabled = previa != null || candidatos != null || resultado != null) {
        when { resultado != null -> { resultado = null; previa = null; candidatos = null }; previa != null -> previa = null; else -> candidatos = null }
    }
    fun voltar() { when { resultado != null -> { resultado = null; previa = null; candidatos = null }; previa != null -> previa = null; candidatos != null -> candidatos = null; else -> onBack() } }
    PageFrame("➕ Adicionar jogo", ::voltar, modifier) {
        if (busy.isNotBlank()) Text(busy, fontSize = 14.sp)
        val done = resultado
        val pre = previa
        val lista = candidatos
        when {
            done != null -> {
                Text(if (done.criado) "✓ ${done.nome} entrou na Biblioteca." else "✓ ${done.nome} foi atualizado.", fontWeight = FontWeight.Bold)
                if (done.unidos > 0) Text("${done.unidos} versão(ões) unida(s) ao card.", fontSize = 14.sp)
                if (done.faltando.isNotEmpty()) Hint("Ainda falta: ${AdicionarRules.faltando(done.faltando)}. A análise completa depois.")
                RingButton("Adicionar outro jogo", Modifier.fillMaxWidth(), primary = true) { resultado = null; previa = null; candidatos = null; nome = "" }
                RingButton("Voltar", Modifier.fillMaxWidth()) { onBack() }
            }
            pre != null -> {
                val c = escolhido
                capas[pre.capaUrl]?.let { androidx.compose.foundation.Image(it, pre.nome, Modifier.height(220.dp), contentScale = androidx.compose.ui.layout.ContentScale.Fit) }
                Text(pre.nome, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                Text("Plataforma: ${pre.plataforma} · ${AdicionarRules.SITUACOES.firstOrNull { it.first == pre.situacao }?.second ?: pre.situacao}", fontSize = 14.sp)
                pre.campos["genero"]?.let { Text("Gênero: $it", fontSize = 14.sp) }
                pre.campos["desenvolvedora"]?.let { Text("Desenvolvedora: $it", fontSize = 14.sp) }
                pre.campos["lancamento"]?.let { Text("Lançamento: $it", fontSize = 14.sp) }
                if (pre.onde.isNotEmpty()) Text("Onde jogar: ${pre.onde.joinToString(" · ")}", fontSize = 14.sp)
                pre.campos["sinopse"]?.let { Text(it + if (pre.sinopseLingua == "en") "\n(resumo em inglês; a tradução fica para depois)" else "", fontSize = 14.sp, color = MaterialTheme.colorScheme.onSurfaceVariant) }
                if (pre.faltando.isNotEmpty()) Hint("Não achei: ${AdicionarRules.faltando(pre.faltando)}.")
                pre.mesmo?.let { Text("Já existe: ${it.nome}${if (it.detalhe.isNotBlank()) " · ${it.detalhe}" else ""}. Só dá para atualizar o que está vazio; o que você escreveu fica.", fontWeight = FontWeight.Bold, fontSize = 14.sp) }
                if (pre.relacionados.isNotEmpty()) {
                    Text("Versões relacionadas:", fontWeight = FontWeight.Bold, fontSize = 14.sp)
                    pre.relacionados.forEach { Text("• ${it.nome}${if (it.detalhe.isNotBlank()) " · ${it.detalhe}" else ""}", fontSize = 14.sp) }
                }
                AdicionarRules.modos(pre).forEachIndexed { i, modo ->
                    RingButton(AdicionarRules.rotuloModo(modo), Modifier.fillMaxWidth(), primary = i == 0) {
                        val unidos = if (modo == "unir") "\nAs ${pre.relacionados.size} versão(ões) relacionada(s) viram edições deste card." else ""
                        env.confirm(AdicionarRules.rotuloModo(modo), "${pre.nome} · ${pre.plataforma}$unidos\nO notebook grava agora.", "Confirmar", "Voltar") {
                            busy = "Gravando…"
                            env.bg({ api.aplicar(AdicionarRules.corpoAplicar(corpo(), c?.igdbId ?: 0, modo, pre.mesmo?.id)).also { runCatching { env.store.refresh() } } }) { r ->
                                busy = ""
                                r.onSuccess { resultado = it; env.flows.notifyChanged() }.onFailure(env::fail)
                            }
                        }
                    }
                }
                RingButton("Voltar aos candidatos", Modifier.fillMaxWidth()) { previa = null }
            }
            lista != null -> {
                if (lista.isEmpty()) Text("Nenhum candidato. Confira o nome (em inglês costuma achar mais) e a plataforma.")
                else Hint("Escolha o jogo certo. A capa e o ano ajudam a conferir.")
                lista.forEach { c ->
                    LaunchedEffect(c.capa) { capa(c.capa) }
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                        val bmp = capas[c.capa]
                        if (bmp != null) androidx.compose.foundation.Image(bmp, c.nome, Modifier.height(72.dp).width(54.dp), contentScale = androidx.compose.ui.layout.ContentScale.Crop)
                        else Spacer(Modifier.height(72.dp).width(54.dp))
                        RingButton(c.nome + (if (c.ano.isNotBlank()) " (${c.ano})" else "") + (if (c.plataformas.isNotEmpty()) "\n" + c.plataformas.take(4).joinToString(" · ") else ""), Modifier.weight(1f)) {
                            escolhido = c; busy = "Preparando a prévia… nada é gravado ainda."
                            env.bg({ api.preparar(corpo(), c.igdbId) }) { r -> busy = ""; r.onSuccess { capa(it.capaUrl); previa = it }.onFailure(env::fail) }
                        }
                    }
                }
                RingButton("Mudar a busca", Modifier.fillMaxWidth()) { candidatos = null }
            }
            else -> {
                Hint("Escreva o nome, escolha a plataforma e a situação. O notebook procura no IGDB e preenche capa, gênero, desenvolvedora, lançamento e sinopse; você confere antes de gravar.")
                OutlinedTextField(nome, { nome = it }, Modifier.fillMaxWidth().tecladoSoNoConfirmar(), singleLine = true, label = { Text("Nome do jogo") })
                Text("Plataforma", fontWeight = FontWeight.Bold, fontSize = 14.sp)
                ButtonFlow() { AdicionarRules.CONSOLES.forEach { (v, l) -> item { RingButton(l, selected = plataforma == v) { plataforma = v; situacao = AdicionarRules.corrigeSituacao(v, situacao) } } } }
                ButtonFlow() { AdicionarRules.RETRO.forEach { v -> item { RingButton(v, selected = plataforma == v) { plataforma = v; situacao = AdicionarRules.corrigeSituacao(v, situacao) } } } }
                if (plataforma == "pc") { Text("Loja", fontWeight = FontWeight.Bold, fontSize = 14.sp); ButtonFlow() { AdicionarRules.LOJAS.forEach { l -> item { RingButton(l, selected = loja == l) { loja = l } } } } }
                Text("Situação", fontWeight = FontWeight.Bold, fontSize = 14.sp)
                ButtonFlow() { (if (plataforma.isBlank()) AdicionarRules.SITUACOES else AdicionarRules.situacoes(plataforma)).forEach { (v, l) -> item { RingButton(l, selected = situacao == v) { situacao = v } } } }
                RingButton("Buscar", Modifier.fillMaxWidth(), primary = true) {
                    val erro = AdicionarRules.erro(nome, plataforma, loja, situacao)
                    if (erro != null) { env.toast(erro); return@RingButton }
                    if (!env.needsNotebook()) return@RingButton
                    busy = "Buscando no IGDB…"
                    env.bg({ api.buscar(corpo()) }) { r -> busy = ""; r.onSuccess { candidatos = it }.onFailure(env::fail) }
                }
            }
        }
    }
}
