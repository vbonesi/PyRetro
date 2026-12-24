package com.pyretro.app

import android.content.Intent
import android.content.res.Configuration
import android.hardware.input.InputManager
import android.os.Bundle
import android.view.InputDevice
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/**
 * Casca nova (A1): barra inferior em retrato, lateral em paisagem ou com controle, navegação com pilha e o tema do modo TV.
 * Início, Biblioteca, Desejados, Busca, ficha, Situação/Opções e todas as ferramentas (A5) são telas daqui; a MainActivity antiga foi apagada.
 */
class ShellActivity : ComponentActivity(), InputManager.InputDeviceListener {
    private lateinit var store: LibraryStore
    private var data by mutableStateOf<ShellData?>(null)
    private var gamepad by mutableStateOf(false)
    private var status by mutableStateOf("")
    private var openKey by mutableStateOf<String?>(null)
    private var rev by mutableIntStateOf(0)
    private var showStatus by mutableStateOf(false)
    private var showOptions by mutableStateOf(false)
    private var statusNote by mutableStateOf("")
    private var wishKey by mutableStateOf<String?>(null)
    /** Banco da Biblioteca de uma versão mais nova do app: a casca só mostra o aviso (item A da revisão da rodada 2). */
    private var newerDb by mutableStateOf<String?>(null)
    // Lidos também pelas threads de recarga, que montam o ShellData fora da tela.
    @Volatile private var wishItems = emptyList<WishItem>()
    @Volatile private var entries = emptyList<LibEntry>()
    @Volatile private var info = StatusInfo()
    private val extras by lazy { NotebookExtras(store, filesDir) }
    private var onPicked: ((Int, Intent?) -> Unit)? = null
    private val picker = registerForActivityResult(androidx.activity.result.contract.ActivityResultContracts.StartActivityForResult()) { r -> val cb = onPicked; onPicked = null; cb?.invoke(r.resultCode, r.data) }
    private val senderPicker = registerForActivityResult(androidx.activity.result.contract.ActivityResultContracts.StartIntentSenderForResult()) { r -> val cb = onPicked; onPicked = null; cb?.invoke(r.resultCode, r.data) }
    private val flows by lazy {
        GameFlows(this, store, drive, extras, actions, { games }, { data != null }, ::changed, { syncNow(force = true) },
            { intent, done -> onPicked = done; picker.launch(intent) },
            { sender, done -> onPicked = done; senderPicker.launch(androidx.activity.result.IntentSenderRequest.Builder(sender).build()) }).also { it.onRemovedLocally = ::removedLocally }
    }
    private val drive by lazy { GoogleDrive(this, store.prefs) }
    /** Logos dos cartões (R6/R7): cópia dos PNG de PyRetro-Nuvem/logos; vazio = silhuetas. */
    private val logosDir by lazy { java.io.File(filesDir, "logos") }
    private val saudeFile by lazy { java.io.File(filesDir, "saude.json") }
    private var saude by mutableStateOf(Saude())
    private val handler = android.os.Handler(android.os.Looper.getMainLooper())
    @Volatile private var games = emptyList<Game>()
    /** Ports instalados na última leitura; null até a primeira lista carregada (sem aviso de "novo" na abertura). */
    @Volatile private var portsInstalados: Set<String>? = null
    /** Trabalho de fundo (recarregar a lista, sincronizar, Desejados): pode demorar na rede. */
    private val work = java.util.concurrent.Executors.newSingleThreadExecutor()
    /** Ações do usuário (remover, baixar, saves, capa, editar, testar conexão…): nunca esperam a sincronização de fundo. */
    private val actions = java.util.concurrent.Executors.newFixedThreadPool(3)
    /** Recarga da lista: executor próprio (nunca atrás da sincronização do `work`); a leitura mais nova prevalece. */
    private val reader = java.util.concurrent.Executors.newFixedThreadPool(2)
    private val gate = ReloadGate()

    /** Mesmo critério da tela antiga: controle físico (não virtual) com gamepad ou joystick. */
    private fun gamepadPresent() = InputDevice.getDeviceIds().asSequence().mapNotNull { InputDevice.getDevice(it) }
        .any { !it.isVirtual && (it.supportsSource(InputDevice.SOURCE_GAMEPAD) || it.supportsSource(InputDevice.SOURCE_JOYSTICK)) }
    override fun onInputDeviceAdded(deviceId: Int) { gamepad = gamepadPresent() }
    override fun onInputDeviceRemoved(deviceId: Int) { gamepad = gamepadPresent() }
    override fun onInputDeviceChanged(deviceId: Int) { gamepad = gamepadPresent() }

    /** Um card por jogo (mesmo id), mesmo em várias lojas; a chave é a do primeiro item e as lojas vão juntas na plataforma. */
    /** Finalizado sem posse nem ROM não é mais desejo (regra de 29/11/2026): sai dos Desejados e fica só em Finalizados. */
    private fun queroItens(items: List<WishItem>) = items.filter { OndeRoda.estadoRegra(it.tracking) == "quero" }
    private fun wishGames(items: List<WishItem>) = WishRules.groups(items).map { g -> val it = g.first()
        Game(it.id, ExtrasRules.wishKey(it), it.name, WishRules.storesLabel(g), cover = it.cover, genre = it.genre, tracking = it.tracking) }
    /**
     * Jogo retrô solto que pertence a uma versão unificada (FF VI de SNES dentro do card do Switch) não aparece duas vezes: sai das listas e o progresso dele
     * (iniciado, finalizado, favorito, nota) passa ao card pai; "Neste celular" não passa: card de console moderno só fica pronto com ROM local de verdade. Dentro de coleção ele fica, com a capa e o nome da coleção.
     */
    private fun buildData(games: List<Game>, entries: List<LibEntry>, wishItems: List<WishItem>, info: StatusInfo, ports: Set<String>?): ShellData {
        val wish = wishGames(wishItems); val pais = Edicoes.pais(games, wish)
        val hidden = pais.filterValues { !it.second }.keys
        val merged = HashMap<String, LibEntry>()
        pais.filterKeys { it in hidden }.forEach { (childKey, p) ->
            val child = entries.firstOrNull { it.key == childKey } ?: return@forEach
            val parent = merged[p.first.key] ?: entries.firstOrNull { it.key == p.first.key } ?: return@forEach
            merged[p.first.key] = parent.copy(started = parent.started || child.started, finished = parent.finished || child.finished,
                favorite = parent.favorite || child.favorite, nota = parent.nota ?: child.nota)
        }
        val shown = entries.filter { it.key !in hidden }.map { merged[it.key] ?: it }
        // Desejados = todo quero: os de wishlist (cards "wish:") e os quero do catálogo sem wishlist ("Sem loja").
        val wishIds = wish.map { it.id }.toSet(); val queroKeys = shown.filter { it.posse == "quero" }.map { it.key }.toSet()
        val semLoja = games.filter { it.key in queroKeys && (it.id.isBlank() || it.id !in wishIds) }.sortedBy { it.name.lowercase() }
        return ShellData(store, games, shown, true, statusLine(games.isEmpty()), wish, wishItems.associateBy(ExtrasRules::wishKey), info, semLoja, ports.orEmpty())
    }
    private fun date(t: Long) = java.text.SimpleDateFormat("dd/MM/yyyy HH:mm", java.util.Locale.getDefault()).format(java.util.Date(t))

    /** Tudo o que Situação e opções mostra, lido fora da thread principal. */
    private fun lines(key: String) = store.prefs.getString(key, null)?.split('\n')?.filter { it.isNotBlank() }.orEmpty()
    private fun readInfo(problems: List<String>, list: List<Game>): StatusInfo {
        val folders = runCatching { StatusStore(store).folders() }.getOrDefault(emptyList())
        val rows = runCatching { DownloadQueue.get(store).snapshot().filter { it.state != DownloadState.DONE } }.getOrDefault(emptyList())
        val version = runCatching { packageManager.getPackageInfo(packageName, 0).let { "${it.versionName} (${(if (android.os.Build.VERSION.SDK_INT >= 28) it.longVersionCode else @Suppress("DEPRECATION") it.versionCode.toLong())})" } }.getOrDefault("")
        return StatusInfo(list.count { it.localUri != null }, list.size, store.prefs.getLong("updated", 0), problems, store.base().isBlank(), store.online, drive.connected, drive.email,
            folders.firstOrNull { it.code == "ROOT" }?.access ?: FolderAccess.UNSELECTED, folders.firstOrNull { it.code == "retroarch" }?.access ?: FolderAccess.UNSELECTED,
            store.pending(), store.prefs.getLong("library-sync-at", 0), rows.size, rows.count { it.state == DownloadState.FAILED }, rows.count { it.state == DownloadState.PAUSED }, version,
            lines("library-unreadable"), lines("saves-unreadable"), store.prefs.getString("library-sync-error", null)?.let { "Última sincronização em segundo plano falhou: $it" }.orEmpty(),
            falhas = Falhas.ultimas(applicationContext), falhasOutros = Falhas.dosOutros(applicationContext))
    }

    /** Carrega os jogos (catálogo em cache + pastas do celular) e os Desejados em cache; com o notebook online, atualiza os Desejados. */
    private fun reload() {
        // Ação longa que termina depois de a tela ser destruída: os executores já foram desligados e agendar neles derrubava o app.
        if (isDestroyed || reader.isShutdown) return
        val generation = gate.next()
        reader.execute {
            // Abre (e, numa versão nova, migra) o banco aqui fora da tela; um banco de versão mais nova vira aviso em vez de queda.
            (runCatching { store.cloudLibrary.db.readableDatabase }.exceptionOrNull() as? JournalFromNewerApp)?.let { e ->
                runOnUiThread { if (!isDestroyed) newerDb = e.message }; return@execute
            }
            // Uma leitura da Biblioteca por recarga: catálogo, entradas e Desejados saem dela (antes eram três leituras inteiras).
            val library = runCatching { store.cloudLibrary.takeIf { it.available() }?.journal?.library() }.getOrNull()
            val loaded = runCatching { store.loadGames(library?.let(store.cloudLibrary::catalog) ?: store.cached()) }.getOrNull()
            val list = loaded?.games ?: emptyList()
            // F2b: favoritos, recentes e tempo dos cards absorvidos passam ao card que ficou.
            runCatching { store.migrateKeys(Edicoes.aliases(list)) }
            val ent = runCatching { store.entriesOf(list, library?.let(JournalRules::games) ?: store.cloudLibrary.rows()) }.getOrDefault(emptyList())
            val wishes = queroItens(runCatching { extras.wishlist(false, library) }.getOrDefault(emptyList()))
            val inf = runCatching { readInfo(loaded?.problems ?: emptyList(), list) }.getOrDefault(StatusInfo())
            // Volta do RecompLauncher: relê quais APKs de port existem e avisa os que chegaram.
            val inst = runCatching { RecompRules.instalados(list) { pkg -> packageManager.getLaunchIntentForPackage(pkg) != null } }.getOrNull()
            val before = portsInstalados; val ports = if (inst != null && list.isNotEmpty()) inst else before
            val built = buildData(list, ent, wishes, inf, ports); val line = statusLine(list.isEmpty())
            runOnUiThread { if (!isDestroyed && gate.isCurrent(generation)) {
                if (inst != null && list.isNotEmpty()) {
                    RecompRules.avisoNovos(RecompRules.novos(list, before, inst))?.let { android.widget.Toast.makeText(this, it, android.widget.Toast.LENGTH_LONG).show() }
                    portsInstalados = inst
                }
                games = list; entries = ent; wishItems = wishes; info = inf; status = line; data = built; flows.deliverSession() } }
        }
        if (store.online) work.execute {
            runCatching { queroItens(extras.wishlist(true)) }.onSuccess { fresh ->
                if (fresh == wishItems) return@onSuccess
                val built = buildData(games, entries, fresh, info, portsInstalados)
                runOnUiThread { if (!isDestroyed) { wishItems = fresh; data = built } }
            }
        }
    }

    /** Remoção local concluída: o jogo sai de "Neste celular" na hora, antes da recarga completa. */
    private fun removedLocally(key: String) {
        if (isDestroyed || reader.isShutdown) return
        val current = games; val currentEntries = entries; val currentInfo = info; val wishes = wishItems; val ports = portsInstalados
        // Só o jogo removido muda, e fora da thread da tela (a recarga completa vem logo depois e prevalece).
        reader.execute {
            val list = RemovalView.afterLocalRemoval(current, key); val restantes = list.associateBy { it.key }
            val ent = currentEntries.mapNotNull { e -> if (e.key == key) restantes[key]?.let { runCatching { store.entryOf(it) }.getOrNull() } else e }
            val inf = currentInfo.copy(readyGames = list.count { it.localUri != null }, catalogSize = list.size)
            val built = buildData(list, ent, wishes, inf, ports)
            runOnUiThread { if (!isDestroyed) { games = list; entries = ent; info = inf; data = built; rev++ } }
        }
    }
    private fun statusLine(catalogEmpty: Boolean) = AppSync.statusLine(store.online, store.prefs.getLong("updated", 0), catalogEmpty) {
        java.text.SimpleDateFormat("dd/MM/yyyy HH:mm", java.util.Locale.getDefault()).format(java.util.Date(it))
    }

    /** Rotina de abertura e retomada (AppSync): sonda o notebook, sincroniza progresso/catálogo e pré-busca capas. */
    private fun syncNow(force: Boolean) {
        fun update() = AppSync.automaticUpdate(this, store, drive, work, force, games.isEmpty()) { _, _ -> runOnUiThread { if (!isDestroyed) reload() } }
        AppSync.probe(store, force) { ok -> runOnUiThread { if (!isDestroyed) { if (ok) update(); reload() } } }
        update()
        handler.postDelayed({ if (!isFinishing && !isDestroyed) work.execute { AppSync.prefetchCovers(this, store, drive, games) } }, 8000)
        if (drive.connected) work.execute { runCatching { CloudLogos.sincronizar(DriveCloudStorage(drive, maxBytes = CloudLogos.MAX_BYTES), logosDir) }
            .onSuccess { r -> if (r.baixados.isNotEmpty() || r.removidos.isNotEmpty()) runOnUiThread { logosVersao.intValue++ } } }
        // Saúde do acervo: o PC confere e publica; aqui só o resumo. Sem rede vale a cópia guardada.
        if (drive.connected) work.execute { if (runCatching { CloudSaude.sincronizar(DriveCloudStorage(drive, maxBytes = CloudSaude.MAX_BYTES), saudeFile) }.getOrDefault(false)) {
            val nova = CloudSaude.guardada(saudeFile); runOnUiThread { if (!isDestroyed) saude = nova } } }
        // Falhas (A0): as deste celular vão para a nuvem e as dos outros aparelhos aparecem na Situação.
        if (drive.connected) work.execute { if (Falhas.sincronizar(store, drive)) runOnUiThread { reload() } }
    }
    override fun onResume() { super.onResume(); rev++; reload(); syncNow(force = false); flows.onResume() }
    override fun onPause() { flows.onPause(); super.onPause() }
    override fun onStart() { super.onStart(); AppSync.visible = true }
    override fun onStop() { AppSync.visible = false; super.onStop() }
    override fun onDestroy() { handler.removeCallbacksAndMessages(null); (getSystemService(INPUT_SERVICE) as InputManager).unregisterInputDeviceListener(this); work.shutdown(); actions.shutdown(); reader.shutdown(); super.onDestroy() }

    private val nav = NavStack()
    /** Recriação que não passa pelo configChanges (fonte, tema, processo morto): a tela aberta volta do estado salvo. */
    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState); outState.putString(DESTINO, nav.current.name)
        outState.putString("shell-ficha", openKey); outState.putString("shell-desejo", wishKey)
        outState.putBoolean("shell-situacao", showStatus); outState.putBoolean("shell-opcoes", showOptions)
        // Capa e editar seguram o jogo em memória e não voltam; a página de ferramenta e a fila voltam.
        val page = flows.page
        outState.putString("shell-pagina", when { page is Page.Downloads -> "downloads"; page is Page.Tool && page.game == null -> page.id
            page is Page.Saves && page.custom && page.game.key == "overview" -> "cloud-saves"; else -> null })
    }
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        store = LibraryStore(this)
        reader.execute { val s = CloudSaude.guardada(saudeFile); runOnUiThread { if (!isDestroyed && saude.selos.isEmpty()) saude = s } }
        if (AppSync.enabled && drive.connected) LibraryWorker.schedule(this)
        gamepad = gamepadPresent(); (getSystemService(INPUT_SERVICE) as InputManager).registerInputDeviceListener(this, null)
        // Girar recria a Activity: o destino volta do estado salvo (antes a barra marcava Sistemas com a tela de Mais aberta).
        savedInstanceState?.getString(DESTINO)?.let { n -> Destination.values().firstOrNull { it.name == n }?.let(nav::select) }
        savedInstanceState?.let { s ->
            openKey = s.getString("shell-ficha"); wishKey = s.getString("shell-desejo")
            showStatus = s.getBoolean("shell-situacao"); showOptions = s.getBoolean("shell-opcoes")
            s.getString("shell-pagina")?.let(::openTool)
        }
        setContent {
            PyRetroTheme {
                newerDb?.let { NewerDbScreen(it); return@PyRetroTheme }
                var current by remember { mutableStateOf(nav.current) }
                var sub by rememberSaveable { mutableStateOf("") }
                val landscape = LocalConfiguration.current.orientation == Configuration.ORIENTATION_LANDSCAPE
                val layout = navLayout(landscape, gamepad)
                fun select(d: Destination) {
                    // Com uma página aberta, tocar num destino fecha a página e vai ao destino (antes só trocava o destino por baixo dela).
                    val o = Overlays(flows.page != null, showOptions, wishKey != null, showStatus, openKey != null).afterSelect()
                    if (!o.page) flows.page = null; if (!o.options) showOptions = false; if (!o.wish) wishKey = null; if (!o.status) showStatus = false; if (!o.open) openKey = null
                    sub = ""
                    // Adicionar é uma página de ferramenta: abre por cima e a barra marca o destino enquanto ela está aberta.
                    if (d == Destination.ADICIONAR) { nav.select(d); current = nav.current; openTool("adicionar"); return }
                    nav.select(d); current = nav.current
                }
                BackHandler(enabled = flows.page != null || showOptions || wishKey != null || showStatus || openKey != null || sub.isNotEmpty() || current != Destination.INICIO) {
                    when { flows.page != null -> { flows.page = null; if (current == Destination.ADICIONAR) { nav.back(); current = nav.current } }; showOptions -> showOptions = false; wishKey != null -> wishKey = null; showStatus -> showStatus = false; openKey != null -> openKey = null; sub.isNotEmpty() -> sub = ""; else -> { nav.back(); current = nav.current } }
                }
                FlowDialogs(flows)
                // A fila anda fora da tela: ao concluir (ou falhar) um download a lista é relida e a ficha troca "Na fila" por "Jogar" sozinha.
                androidx.compose.runtime.LaunchedEffect(Unit) {
                    val queue = runCatching { DownloadQueue.get(store) }.getOrNull() ?: return@LaunchedEffect
                    var seen = queue.settled
                    while (true) { kotlinx.coroutines.delay(1000); if (queue.settled != seen) { seen = queue.settled; reload() } }
                }
                val screens = androidx.compose.runtime.saveable.rememberSaveableStateHolder()
                Scaffold(
                    containerColor = MaterialTheme.colorScheme.background,
                    bottomBar = {
                        if (layout == NavLayout.BOTTOM_BAR) NavigationBar {
                            Destination.values().forEach { d ->
                                NavigationBarItem(selected = d == current, onClick = { select(d) }, icon = { StrokeIcon(d.icon, LocalContentColor.current) }, label = { Text(d.label) })
                            }
                        }
                    },
                ) { padding ->
                    Row(Modifier.padding(padding).fillMaxSize()) {
                        if (layout == NavLayout.RAIL) NavigationRail(containerColor = MaterialTheme.colorScheme.surface) {
                            Spacer(Modifier.weight(1f))
                            Destination.values().forEach { d ->
                                NavigationRailItem(selected = d == current, onClick = { select(d) }, icon = { StrokeIcon(d.icon, LocalContentColor.current) }, label = { Text(d.label) })
                            }
                            Spacer(Modifier.weight(1f))
                        }
                        val shell = data ?: ShellData(store, emptyList(), emptyList(), false, status)
                        val wish = wishKey?.let { k -> shell.wish.firstOrNull { it.key == k } }
                        val open = openKey?.let { k -> shell.games.firstOrNull { it.key == k } }
                        val mod = Modifier.weight(1f)
                        val page = flows.page
                        when {
                            page != null -> when (page) {
                                is Page.Downloads -> DownloadsScreen(flows, { flows.page = null }, mod)
                                is Page.Saves -> SavesScreen(flows, page, { flows.page = null }, mod)
                                is Page.Tool -> ToolHost(flows, page, { g -> flows.page = null; openGame(g) }, { flows.page = null }, mod)
                                is Page.Cover -> CoverScreen(flows, page.game, page.target, { flows.page = null }, mod)
                                is Page.Edit -> EditScreen(flows, page.game, { flows.page = null }, mod)
                            }
                            showOptions -> OptionsScreen(shell, flows, ::openTool, { showOptions = false }, mod)
                            showStatus -> StatusScreen(shell, statusNote, ::date, ::testConnection, ::syncProgress, ::statusNavigate, { showStatus = false }, mod)
                            wish != null -> WishDetailScreen(shell, wish, ::leaveWish, { wishKey = null }, mod, ::changed)
                            open != null -> GameScreen(store, open, remember(open.key, rev, shell) { factsOf(open) }, rev, { runAction(open, it) }, ::changed, { openKey = null }, mod, { e -> Edicoes.jogoDaEdicao(shell.games, open, e) }, { g -> openKey = g.key }, { resetStats(open) })
                            // Abrir um card tira a lista da tela; o holder guarda rolagem, filtro e busca de cada destino para a volta (antes voltava ao começo e sem filtro).
                            else -> screens.SaveableStateProvider(current.name + sub) { when {
                                sub.startsWith("sys:") -> SistemasRules.TODOS.firstOrNull { it.code == sub.removePrefix("sys:") }?.let { SystemGridScreen(shell, it, saude, { g -> if (g.key.startsWith("wish:")) wishKey = g.key else openGame(g) }, mod) }
                                sub == "home" -> HomeScreen(shell, ::openGame, ::openStatus, ::openPackage, { sub = ""; select(Destination.BUSCAR) }, mod)
                                sub == "wishlist" -> WishlistScreen(shell, { g -> if (g.key.startsWith("wish:")) wishKey = g.key else openKey = g.key }, ::openStatus, mod)
                                sub == "search" -> SearchScreen(shell, ::openGame, ::openStatus, mod)
                                sub == "ports" -> PortsScreen(shell, ::openGame, ::openStatus, mod)
                                current == Destination.SISTEMAS || current == Destination.ADICIONAR -> SystemsScreen(shell, logosDir, saude, { c -> sub = if (c.code == "desejados") "wishlist" else "sys:${c.code}" }, ::openStatus, mod)
                                current == Destination.BUSCAR -> LibraryScreen(shell, ::openGame, ::openStatus, ::drawGame, flows::showStats, mod) { openTool("adicionar") }
                                current == Destination.SORTEAR -> DrawScreen(shell, ::drawGame, mod)
                                else -> MoreScreen({ id -> when (id) { "stats" -> flows.showStats(); "status" -> openStatus(); "options" -> showOptions = true; "downloads" -> openTool("downloads"); else -> sub = id } }, mod)
                            } }
                        }
                    }
                }
            }
        }
    }

    /** Ferramentas (A5): cada id vira uma página Compose; "cloud-saves" e "downloads" são páginas próprias. */
    private fun openTool(id: String) {
        flows.page = when (id) {
            "downloads" -> Page.Downloads
            "cloud-saves" -> Page.Saves(Game("", "overview", "Saves na nuvem", ""), "Saves", null, true, true)
            else -> Page.Tool(id)
        }
    }
    private fun statusNavigate(screen: String) = if (screen == "options") showOptions = true else openTool(screen)
    /** Sorteia do grupo escolhido (jogos da Biblioteca ou desejados); grupo vazio avisa em vez de sortear outra coisa. */
    private fun drawGame(keys: List<String>) {
        val key = keys.randomOrNull()
        when {
            key == null -> android.widget.Toast.makeText(this, "Nenhum jogo neste grupo. Carregue o catálogo ou escolha outro grupo.", android.widget.Toast.LENGTH_LONG).show()
            key.startsWith("wish:") -> wishKey = key
            else -> openKey = key
        }
    }
    private fun openStatus() { statusNote = ""; showStatus = true; reload() }
    private fun openPackage(pkg: String) {
        val intent = packageManager.getLaunchIntentForPackage(pkg) ?: packageManager.getLeanbackLaunchIntentForPackage(pkg)  // chiaki-up só tem a entrada de TV
        if (intent == null) android.widget.Toast.makeText(this, "Aplicativo não instalado: $pkg", android.widget.Toast.LENGTH_SHORT).show() else startActivity(intent)
    }
    private fun testConnection() {
        statusNote = "Testando conexão…"
        actions.execute {
            val result = runCatching { store.checkConnection() }
            if (result.isSuccess) store.online = true
            runOnUiThread { statusNote = if (result.isSuccess) "Online. PyRetro respondeu em ${date(System.currentTimeMillis())}." else "Sem resposta. Confira o Tailscale e o notebook; o modo offline continua."; reload() }
        }
    }
    private fun syncProgress() {
        statusNote = "Enviando progresso e tempo…"
        actions.execute {
            val result = runCatching { store.synchronize() }
            runOnUiThread { statusNote = result.getOrElse { it.message ?: "Não foi possível sincronizar." }; reload() }
        }
    }
    private fun leaveWish(item: WishItem, bought: Boolean) {
        if (!store.cloudLibrary.ready() && !store.online) { android.widget.Toast.makeText(this, "Esta função precisa do notebook online. Ligue o Tailscale e tente de novo.", android.widget.Toast.LENGTH_LONG).show(); return }
        actions.execute {
            val result = runCatching { extras.leaveWishlist(item, bought) }
            if (result.isSuccess && bought) runCatching { store.refresh() }
            runOnUiThread {
                android.widget.Toast.makeText(this, result.fold({ if (bought) "${item.name} entrou na Biblioteca." else "${item.name} saiu dos Desejados." }, { it.message ?: "Não foi possível concluir." }), android.widget.Toast.LENGTH_LONG).show()
                if (result.isSuccess) wishKey = null
                reload()
            }
        }
    }
    /**
     * Das listas: jogo solto de coleção ou versão abre o card pai. Se o pai é só um desejado (Castlevania Requiem), a ficha dele não tem como baixar a ROM de dentro
     * (Rondo of Blood), então abre a própria entrada, que joga.
     */
    private fun openGame(game: Game) {
        val parent = data?.pais?.get(game.key)?.first?.takeUnless { it.key.startsWith("wish:") } ?: game
        openKey = parent.key
    }
    /** Jogar, baixar, saves, capa, editar, remover, texturas e saves de PSP rodam aqui (GameFlows e ToolHost). */
    private fun runAction(game: Game, action: GameAction) = flows.run(game, action)
    private fun changed() { rev++; reload() }
    private fun resetStats(game: Game) {
        flows.notice = NoticeState("Zerar estatísticas?", "${game.name}\nO tempo, as sessões, o último jogado e os Recentes deste jogo, neste celular, voltam a zero (inclusive o que ainda não foi enviado). Saves, estados, nota e progresso ficam. O que já foi enviado ao notebook precisa ser limpo lá.", "Zerar", "Cancelar") {
            actions.execute { val n = runCatching { store.resetStats(game) }; runOnUiThread { android.widget.Toast.makeText(this, n.fold({ "Estatísticas de ${game.name} zeradas." }, { it.message ?: "Não foi possível zerar." }), android.widget.Toast.LENGTH_LONG).show(); changed() } }
        }
    }

    private fun shellRom(game: Game) = game.localUri != null || game.downloadable
    private fun factsOf(game: Game): GameFacts {
        val rom = game.code in store.folders
        val queued = runCatching { DownloadQueue.get(store).contains(game.key) }.getOrDefault(false)
        val row = runCatching { store.cloudLibrary.game(game.id) }.getOrNull()
        val t = store.tracking(game, row)
        val posse = OndeRoda.posse(t, rom = shellRom(game))
        return GameFacts(game.key, game.id, game.code, game.platform, rom, game.localUri != null, queued, store.prefs.contains("cloud:${game.key}"),
            game.downloadable, game.pcLocal, game.drive, store.online, drive.connected, GameLogic.remotePackage(game.platform),
            ExtrasRules.coverTarget(game.id, game.cover) != null, rom && SpaceStore(store).pinned(game), store.favorite(game, row),
            posse, OndeRoda.rotulos(OndeRoda.tenhoEm(t)), OndeRoda.existe(t).map { it.second }, OndeRoda.jogueiLabels(t))
    }

    override fun onKeyDown(keyCode: Int, event: android.view.KeyEvent): Boolean {
        // B do controle volta, como na tela antiga.
        if (keyCode == android.view.KeyEvent.KEYCODE_BUTTON_B) { onBackPressedDispatcher.onBackPressed(); return true }
        return super.onKeyDown(keyCode, event)
    }
}

private const val DESTINO = "shell-destino"

/** Aviso de banco gravado por versão mais nova do app: nada abre por cima dele, para não ler nem gravar o diário. */
@Composable
private fun NewerDbScreen(message: String) {
    Column(Modifier.fillMaxSize().padding(24.dp).statusBarsPadding(), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("Versão do app mais antiga que a Biblioteca", style = MaterialTheme.typography.headlineSmall)
        Text(message, fontSize = 16.sp)
    }
}
