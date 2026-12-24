package com.pyretro.app

import androidx.compose.foundation.lazy.LazyRow

import androidx.compose.foundation.border
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.grid.rememberLazyGridState
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusProperties
import androidx.compose.foundation.focusGroup
import androidx.compose.ui.input.key.*
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.focusRestorer
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** Busca (A4a): procura pelo nome entre os jogos carregados; o campo tem anel de foco para o controle. */
@OptIn(ExperimentalComposeUiApi::class)
@Composable
fun SearchScreen(data: ShellData, onOpen: (Game) -> Unit, onStatus: () -> Unit, modifier: Modifier = Modifier) {
    var query by rememberSaveable { mutableStateOf("") }
    val byKey = remember(data.games) { data.games.associateBy { it.key } }
    val keys = remember(data.entries, query) { LibraryRules.search(data.entries, query) }
    var focused by remember { mutableStateOf(false) }
    val focus = LocalFocusManager.current
    // Voltar da ficha devolve o foco ao resultado; na primeira abertura pelo controle, ao campo (sem foco nenhum o D-pad ia à barra).
    val campo = remember { FocusRequester() }
    val gridState = rememberLazyGridState()
    val voltando = remember { FocusMemory.get("busca")?.let { it in keys } == true }
    val restore = rememberRestore("busca", keys, gridState, campo, onlyReturn = true)
    val modo = androidx.compose.ui.platform.LocalInputModeManager.current
    LaunchedEffect(Unit) { if (!voltando && modo.inputMode == androidx.compose.ui.input.InputMode.Keyboard) { kotlinx.coroutines.delay(200); runCatching { campo.requestFocus() } } }
    Column(modifier.fillMaxSize()) {
        ScreenHeader("Busca", if (query.isBlank()) "Nome, plataforma, gênero ou coletânea" else "${keys.size} resultado(s)", onStatus, data.statusLabel) {
            OutlinedTextField(
                query, { query = it }, Modifier.weight(1.6f).fillMaxWidth().focusRequester(campo).tecladoSoNoConfirmar()
                    .onPreviewKeyEvent { e -> if (query.isEmpty() && e.type == KeyEventType.KeyDown && (e.key == Key.DirectionRight || e.key == Key.DirectionLeft)) { focus.moveFocus(if (e.key == Key.DirectionRight) androidx.compose.ui.focus.FocusDirection.Right else androidx.compose.ui.focus.FocusDirection.Left); true } else false }
                    .border(3.dp, focusRing(focused), RoundedCornerShape(8.dp)).onFocusChanged { focused = it.hasFocus },
                singleLine = true, label = { Text("Buscar jogo") },
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search), keyboardActions = KeyboardActions(onSearch = { focus.clearFocus() }),
            )
        }
        if (query.isNotBlank() && keys.isEmpty()) Text("Nenhum jogo encontrado.", Modifier.padding(16.dp), color = MaterialTheme.colorScheme.onSurfaceVariant)
        LazyVerticalGrid(GridCells.Adaptive(cardWidth()), Modifier.fillMaxSize().then(restore.grid).focusRestorer(), gridState, contentPadding = PaddingValues(start = 12.dp, end = 12.dp, top = 12.dp, bottom = 40.dp),
            horizontalArrangement = Arrangement.spacedBy(10.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            items(keys, key = { it }) { key -> byKey[key]?.let { GameCard(data, it, onOpen, if (key == restore.key) Modifier.focusRequester(restore.requester) else Modifier, "busca") } }
        }
    }
}

/** RL5 (08/12/2026): jogos com port de fã para o celular (confirmados no PC, Ferramentas › Ports do RecompLauncher). */
@OptIn(ExperimentalComposeUiApi::class)
@Composable
fun PortsScreen(data: ShellData, onOpen: (Game) -> Unit, onStatus: () -> Unit, modifier: Modifier = Modifier) {
    val todos = remember(data.games) { RecompRules.noCelular(data.games) }
    val inst = data.portsInstalados
    val nInst = remember(todos, inst) { todos.count { RecompRules.instalado(it, inst) } }
    var soInstalados by rememberSaveable { mutableStateOf(false) }
    val jogos = remember(todos, inst, soInstalados) { if (soInstalados) todos.filter { RecompRules.instalado(it, inst) } else todos }
    // Foco no 1º card ao abrir e no card de onde veio ao voltar da ficha (sem isso caía em "Sistemas" na barra).
    val gridState = rememberLazyGridState()
    val botaoInstalados = remember { FocusRequester() }
    val restore = rememberRestore("ports", jogos.map { it.key }, gridState, botaoInstalados)
    val (focusKey, focusRequester) = restore
    Column(modifier.fillMaxSize()) {
        ScreenHeader("Tem port no celular", "${todos.size} jogo(s) · $nInst instalado(s) · o port abre pela ficha", onStatus, data.statusLabel) {
            // Botão compacto não muda de cor quando ligado: o ✓ no rótulo mostra o filtro ativo.
            RingButton((if (soInstalados) "✓ " else "") + "Só instalados ($nInst)", Modifier.focusRequester(botaoInstalados), compact = true) { soInstalados = !soInstalados }
        }
        if (jogos.isEmpty()) Text(if (!data.loaded) "Carregando…" else if (soInstalados) "Nenhum port instalado neste celular. Instale pelo RecompLauncher (ficha › Instalar no RecompLauncher)." else "Nenhum port confirmado no PC tem versão para o celular.", Modifier.padding(16.dp), color = MaterialTheme.colorScheme.onSurfaceVariant)
        LazyVerticalGrid(GridCells.Adaptive(cardWidth()), Modifier.fillMaxSize().then(restore.grid).focusRestorer(), state = gridState, contentPadding = PaddingValues(start = 12.dp, end = 12.dp, top = 12.dp, bottom = 40.dp),
            horizontalArrangement = Arrangement.spacedBy(10.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            items(jogos, key = { it.key }) { g -> GameCard(data, g, onOpen, if (g.key == focusKey) Modifier.focusRequester(focusRequester) else Modifier, "ports", if (RecompRules.instalado(g, inst)) "✓ Instalado" else null) }
        }
    }
}

/** Desejados (A4a): a lista do notebook, com filtro por loja; abrir um item mostra a ficha da lista. */
@OptIn(ExperimentalComposeUiApi::class)
@Composable
fun WishlistScreen(data: ShellData, onOpen: (Game) -> Unit, onStatus: () -> Unit, modifier: Modifier = Modifier) {
    var store by rememberSaveable { mutableStateOf("") }
    var panel by rememberSaveable { mutableStateOf(false) }
    val items = remember(data.wishItems) { data.wishItems.values.toList() }
    val stores = remember(items, data.quero) { WishRules.lojas(items, data.quero) }
    var query by rememberSaveable { mutableStateOf("") }
    val focusMgr = LocalFocusManager.current
    // Mesmo filtro da Biblioteca (onde jogar, situação, gênero, ordem) sobre a loja escolhida (06/12/2026).
    var filtroTexto by rememberSaveable { mutableStateOf(FiltroMemory.get("desejados")) }
    val filtro = remember(filtroTexto) { Filtro.decodifica(filtroTexto).let { it.copy(situacao = it.situacao - "tenho" - "quero", favoritos = false) } }
    fun muda(f: Filtro) { filtroTexto = f.codifica(); FiltroMemory.set("desejados", filtroTexto) }
    val daLoja = remember(items, store, data.wish, data.quero, query) { WishRules.busca(WishRules.desejados(data.wish, data.quero, items, store), query) }
    val entradas = remember(daLoja) { daLoja.map { wishEntry(it) } }
    val contagens = remember(entradas, filtro) { FiltroRules.contagens(entradas, filtro) }
    val visible = remember(daLoja, entradas, filtro) { val porChave = daLoja.associateBy { it.key }; FiltroRules.chaves(entradas, filtro).mapNotNull { porChave[it] } }
    val gridState = rememberLazyGridState()
    val botaoFiltro = remember { FocusRequester() }
    val restore = rememberRestore("desejados", visible.map { it.key }, gridState, botaoFiltro)
    val (focusKey, focusRequester) = restore
    Column(modifier.fillMaxSize().onPreviewKeyEvent { e -> if (e.type == KeyEventType.KeyDown && e.key == Key.ButtonX && !panel) { panel = true; true } else false }) {
        ScreenHeader("Desejados", "${visible.size} jogo(s) na lista", onStatus, data.statusLabel) {
            RingButton("Filtro (${visible.size}) ▾", Modifier.focusRequester(botaoFiltro), compact = true) { panel = true }
            OutlinedTextField(query, { query = it }, Modifier.weight(1f, fill = false).widthIn(min = 160.dp).tecladoSoNoConfirmar(), singleLine = true, label = { Text("Buscar nos Desejados") },
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search), keyboardActions = KeyboardActions(onSearch = { focusMgr.clearFocus() }))
        }
        val fichas = (if (store.isNotBlank()) listOf("loja" to store) else emptyList()) + FiltroRules.fichas(filtro)
        if (fichas.isNotEmpty()) LazyRow(Modifier.fillMaxWidth().padding(bottom = 6.dp), contentPadding = PaddingValues(horizontal = 12.dp), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            items(fichas) { (secao, valor) -> RingButton((if (secao == "loja") "Loja: " + WishRules.lojaLabel(valor) else FiltroRules.rotulo(secao, valor)) + " ✕", selected = true) {
                if (secao == "loja") store = "" else muda(if (secao == "sem_outra") filtro.copy(semOutra = false) else filtro.alterna(secao, valor)) } }
            item { RingButton("Limpar") { store = ""; muda(Filtro(ordem = filtro.ordem)) } }
        }
        if (visible.isEmpty()) Text(if (data.loaded && daLoja.isNotEmpty()) "Nenhum jogo neste filtro." else if (data.loaded) "Nenhum jogo na lista de desejos. Para adicionar, use o modo TV ou a interface do notebook." else "Carregando…",
            Modifier.padding(16.dp), color = MaterialTheme.colorScheme.onSurfaceVariant)
        LazyVerticalGrid(GridCells.Adaptive(cardWidth()), Modifier.fillMaxSize().then(restore.grid).focusRestorer(), gridState, contentPadding = PaddingValues(start = 12.dp, end = 12.dp, top = 12.dp, bottom = 40.dp),
            horizontalArrangement = Arrangement.spacedBy(10.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            items(visible, key = { it.key }) { g -> GameCard(data, g, onOpen, if (g.key == focusKey) Modifier.focusRequester(focusRequester) else Modifier, "desejados") }
        }
    }
    if (panel) SidePanel("Filtro (${visible.size})", { panel = false }) {
        if (stores.size > 1) {
            item { Text("Loja", fontWeight = FontWeight.Bold) }
            items(listOf("") + stores) { s -> PanelItem(if (s.isBlank()) "Todas" else WishRules.lojaLabel(s), s == store, s == store) { store = s } }
        }
        item { Text("Onde jogar", fontWeight = FontWeight.Bold, modifier = Modifier.padding(top = 8.dp)) }
        items(FiltroRules.OPCOES_ONDE.filter { it.first != "aqui" && it.first in contagens.onde }) { (id, label) -> PanelItem("$label (${contagens.onde[id]})", id in filtro.onde) { muda(filtro.alterna("onde", id)) } }
        item { Text("Situação", fontWeight = FontWeight.Bold, modifier = Modifier.padding(top = 8.dp)) }
        items(Filtro.SITUACOES_BIBLIOTECA.filter { it.first != "tenho" }) { (id, label) -> PanelItem("$label (${contagens.situacao[id] ?: 0})", id in filtro.situacao) { muda(filtro.alterna("situacao", id)) } }
        item { Text("Gênero", fontWeight = FontWeight.Bold, modifier = Modifier.padding(top = 8.dp)) }
        items(contagens.genero.entries.toList()) { (nome, n) -> PanelItem("$nome ($n)", nome in filtro.genero) { muda(filtro.alterna("genero", nome)) } }
        item { Text("Ordem", fontWeight = FontWeight.Bold, modifier = Modifier.padding(top = 8.dp)) }
        items(Filtro.ORDENS) { (id, label) -> PanelItem(label, id == filtro.ordem) { muda(filtro.copy(ordem = id)) } }
        item { PanelItem("Limpar filtro") { store = ""; muda(Filtro(ordem = filtro.ordem)) } }
        item { PanelItem("Fechar") { panel = false } }
    }
}

/** Ficha de um desejo: Comprado (vai para a Biblioteca) ou Tirar da lista, sempre com confirmação. */
@Composable
fun WishDetailScreen(data: ShellData, game: Game, onLeave: (WishItem, Boolean) -> Unit, onBack: () -> Unit, modifier: Modifier = Modifier, onChanged: () -> Unit = {}) {
    // Um jogo em várias lojas é um card só; Comprado/Tirar valem por loja.
    val group = remember(data.wishItems, game.id) { WishRules.groups(data.wishItems.values.filter { it.id == game.id }).firstOrNull().orEmpty() }
    var confirm by remember { mutableStateOf<Pair<WishItem, Boolean>?>(null) }
    val comprado = remember { FocusRequester() }
    LaunchedEffect(group.isNotEmpty()) { if (group.isNotEmpty()) runCatching { comprado.requestFocus() } }
    FichaFrame(rememberCover(data.store, game), game.name, onBack, modifier) {
        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(game.name, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
            Text("Quero ♡", fontSize = 15.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.primary)
            if (group.isNotEmpty()) {
                Text(WishRules.subtitle(group), fontSize = 14.sp)
                OndeRoda.existe(game.tracking).takeIf { it.isNotEmpty() }?.let { Text("Onde comprar ou baixar: " + OndeRoda.detalhe(game.tracking), fontSize = 15.sp, fontWeight = FontWeight.Bold) }
                game.tracking.optString("observacoes").takeIf { it.isNotBlank() && !game.tracking.isNull("observacoes") }?.let { Text(it, fontSize = 14.sp, color = MaterialTheme.colorScheme.onSurfaceVariant) }
                PlataformaPreferida(data.store, game, game.tracking, onChanged)
                group.forEachIndexed { i, item ->
                    val loja = if (group.size > 1) " · " + ExtrasRules.STORES.getValue(item.source) else ""
                    RingButton("Comprado$loja", Modifier.padding(top = 4.dp).then(if (i == 0) Modifier.focusRequester(comprado) else Modifier), primary = true) { confirm = item to true }
                    RingButton(if (group.size > 1) "Tirar da lista · ${ExtrasRules.STORES.getValue(item.source)}" else "Tirar da lista") { confirm = item to false }
                }
            } else Text("Este desejo já saiu da lista.", color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
    confirm?.let { (item, bought) -> AlertDialog(
        onDismissRequest = { confirm = null },
        text = { Text(if (bought) "Marcar \"${item.name}\" como comprado (${ExtrasRules.STORES.getValue(item.source)})? Sai dos Desejados e entra na Biblioteca." else "Tirar \"${item.name}\" da lista de desejos (${ExtrasRules.STORES.getValue(item.source)})?") },
        confirmButton = { TextButton({ confirm = null; onLeave(item, bought) }) { Text(if (bought) "Comprado" else "Tirar") } },
        dismissButton = { TextButton({ confirm = null }) { Text("Voltar") } },
    ) }
}

/** Situação e opções (A4a): estado do notebook, do Drive, das pastas, da fila e a versão. Seletores de pasta e conta Google ficam em `GameFlows`. */
@Composable
fun StatusScreen(data: ShellData, note: String, date: (Long) -> String, onTest: () -> Unit, onSync: () -> Unit, onTool: (String) -> Unit, onBack: () -> Unit, modifier: Modifier = Modifier) {
    val i = data.info
    // Como em Opções: voltar de uma página aberta daqui devolve o foco ao botão que a abriu, não ao "‹ Voltar".
    val volta = remember { FocusMemory.take("situacao") }
    val voltaFr = remember { FocusRequester() }
    fun go(label: String, id: String): Pair<String, () -> Unit> = label to { FocusMemory.set("situacao", label); onTool(id) }
    @Composable fun Section(title: String, text: String, vararg buttons: Pair<String, () -> Unit>) {
        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(title, fontWeight = FontWeight.Bold, fontSize = 17.sp)
            Text(text, fontSize = 14.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
            if (buttons.isNotEmpty()) ButtonFlow() { items(buttons.toList()) { (l, a) ->
                RingButton(l, if (l == volta) Modifier.focusRequester(voltaFr) else Modifier) { a() } } }
        }
    }
    if (volta != null) LaunchedEffect(Unit) { kotlinx.coroutines.delay(100); runCatching { voltaFr.requestFocus() } }
    Column(modifier.fillMaxSize()) {
        BackBar(onBack, focus = volta == null)
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 16.dp).padding(bottom = 24.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
            Text("Situação e opções", style = MaterialTheme.typography.headlineSmall)
            if (note.isNotBlank()) Text(note, color = MaterialTheme.colorScheme.primary, fontSize = 14.sp)
            Section("Neste celular", SituationRules.local(i, date))
            Section("Notebook", SituationRules.notebook(i), *(if (i.serverBlank) arrayOf(go("Configurar endereço", "options")) else arrayOf("Testar conexão" to onTest)))
            Section("Conta Google (Drive)", SituationRules.drive(i), go(if (i.driveConnected) "Gerenciar conta" else "Conectar conta Google", "options"))
            Section("⏳ Biblioteca, progresso e tempo", SituationRules.tracking(i, date), "Sincronizar agora" to onSync)
            Section("⬇ Downloads", SituationRules.downloads(i), go("Abrir downloads", "downloads"))
            Section("Pastas", "Jogos: ${SituationRules.folder(i.rootFolder)}\nRetroArch (saves): ${SituationRules.folder(i.retroarchFolder)}",
                go("Escolher pastas", "options"), go("Saves por jogo", "cloud-saves"))
            Section("Mais opções", "Pastas, endereço do notebook, conta Google, notificações e ferramentas.", go("Abrir opções", "options"))
            Section("Falhas registradas", SituationRules.falhas(i))
            SituationRules.falhasOutros(i).forEach { (titulo, texto) -> Section(titulo, texto) }
            Section("ℹ Versão", "PyRetro ${i.version}")
        }
    }
}

/** Opções (A4c): pastas, endereço do notebook, conta Google e notificações na casca; o resto ainda abre telas da versão anterior (A5). */
@Composable
fun OptionsScreen(data: ShellData, flows: GameFlows, onTool: (String) -> Unit, onBack: () -> Unit, modifier: Modifier = Modifier) {
    val i = data.info
    var address by remember { mutableStateOf(flows.store.base()) }
    @Composable fun Block(title: String, text: String? = null, content: @Composable ColumnScope.() -> Unit) {
        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(title, fontWeight = FontWeight.Bold, fontSize = 17.sp)
            if (text != null) Text(text, fontSize = 14.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
            content()
        }
    }
    // A11: a remoção "Só deste celular" apaga direto; a Lixeira só aparece enquanto sobrar algo das versões antigas.
    val lixeira = LocalTrash.any(flows.store.prefs)
    val todas = listOf("Adicionar jogo" to "adicionar", "Espaço e jogos fixados" to "space", "Lixeira de ROMs deste celular" to "trash", "Saves e estados · todos os jogos" to "sync-files", "Saves por jogo" to "cloud-saves",
        "Organizar ROMs novas (notebook)" to "organize", "Texturas HD" to "textures", "Índice manual do Drive" to "index", "Playlists do RetroArch" to "playlists", "Pastas e permissões" to "folders",
        "Apps instalados" to "apps", "Alterações pendentes" to "pending")
    val ferramentas = todas.filter { it.second != "trash" || lixeira }
    // Voltar de uma ferramenta devolve o foco ao botão dela (antes caía em "‹ Voltar"). Se ele sumiu (lixeira esvaziada ou restaurada por inteiro),
    // o foco vai ao botão que ocupa o lugar dele, não ao "‹ Voltar" (revisão r3).
    val volta = remember { FocusMemory.take("opcoes")?.let { id -> OptionsFocus.alvo(todas.map { it.second }, ferramentas.map { it.second }, id) } }
    val voltaFr = remember { FocusRequester() }
    if (volta != null) LaunchedEffect(Unit) { kotlinx.coroutines.delay(100); runCatching { voltaFr.requestFocus() } }
    fun abre(id: String) { FocusMemory.set("opcoes", id); onTool(id) }
    Column(modifier.fillMaxSize()) {
        BackBar(onBack, focus = volta == null)
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 16.dp).padding(bottom = 24.dp), verticalArrangement = Arrangement.spacedBy(18.dp)) {
            Text("Opções", style = MaterialTheme.typography.headlineSmall)
            val direto = flows.store.pathMode()
            Block("Pastas", "Jogos: ${SituationRules.folder(i.rootFolder)}\nRetroArch (saves e estados): ${SituationRules.folder(i.retroarchFolder)}\nROMs ficam em Jogos/<sistema>; saves e estados, por sistema na pasta RetroArch.\n" +
                SituationRules.acessoDireto(direto, flows.store.pathRoot().path)) {
                ButtonFlow() {
                    item { RingButton(if (direto) "Acesso a todos os arquivos ✓" else "Permitir acesso a todos os arquivos") { flows.allFilesSettings() } }
                    item { RingButton("Escolher pasta Jogos") { flows.pickFolder("ROOT") } }
                    item { RingButton("Escolher pasta RetroArch") { flows.pickSyncFolder("retroarch") } }
                }
            }
            Block("Notebook", SituationRules.notebook(i)) {
                OutlinedTextField(address, { address = it }, Modifier.fillMaxWidth().tecladoSoNoConfirmar(), singleLine = true, label = { Text("https://endereço-do-pyretro") })
                ButtonFlow() {
                    item { RingButton("Salvar endereço") { flows.saveServer(address) } }
                    item { RingButton("Atualizar Biblioteca e catálogo") { flows.refreshCatalog() } }
                }
            }
            Block("Conta Google", SituationRules.drive(i)) {
                if (i.driveConnected) RingButton("Desconectar conta Google") { flows.disconnectGoogle() } else RingButton("Conectar conta Google") { flows.connectGoogle() }
            }
            if (!flows.notificationsAllowed()) Block("Notificações", "Sem permissão, o download em segundo plano não mostra o progresso.") { RingButton("Permitir notificações de download") { flows.notificationSettings() } }
            Block("Ferramentas", "Espaço, ${if (lixeira) "lixeira, " else ""}saves, organizar, texturas, índice do Drive, playlists, pastas e pendências.") {
                ferramentas.chunked(2).forEach { pair ->
                    ButtonFlow() { items(pair) { (l, id) -> RingButton(l, if (id == volta) Modifier.focusRequester(voltaFr) else Modifier) { abre(id) } } }
                }
            }
            Text("PyRetro ${i.version}", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

/** Para onde vai o foco ao voltar de uma ferramenta de Opções (testável sem Compose). */
object OptionsFocus {
    /** O próprio botão se ele existe; senão o próximo da ordem completa que ainda existe, ou o anterior; null se não sobrou nenhum. */
    fun alvo(todas: List<String>, existentes: List<String>, id: String): String? {
        if (id in existentes) return id
        val i = todas.indexOf(id).takeIf { it >= 0 } ?: return null
        return todas.drop(i + 1).firstOrNull { it in existentes } ?: todas.take(i).lastOrNull { it in existentes }
    }
}
