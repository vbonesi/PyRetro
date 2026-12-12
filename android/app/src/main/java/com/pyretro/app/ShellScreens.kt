package com.pyretro.app

import android.graphics.BitmapFactory
import android.os.Build
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.rememberLazyGridState
import androidx.compose.ui.focus.focusRequester
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.focus.FocusDirection
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusProperties
import androidx.compose.foundation.focusGroup
import kotlinx.coroutines.launch
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.blur
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.focusRestorer
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.input.key.*
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext

/** Tudo o que as telas em Compose leem; os jogos vêm do `LibraryStore` da casca. */
class ShellData(val store: LibraryStore, val games: List<Game>, val entries: List<LibEntry>, val loaded: Boolean, val status: String = "",
    val wish: List<Game> = emptyList(), val wishItems: Map<String, WishItem> = emptyMap(), val info: StatusInfo = StatusInfo(), val quero: List<Game> = emptyList(),
    /** Pacotes de ports instalados neste celular (relido a cada volta ao app). */
    val portsInstalados: Set<String> = emptySet()) {
    val statusLabel get() = SituationRules.buttonLabel(info)
    /** Montado uma vez: o card não procura o jogo na lista a cada recomposição. */
    val entryByKey: Map<String, LibEntry> by lazy { entries.associateBy { it.key } }
    /** Entrada solta de ROM -> (card de coleção/versão que a contém, é coleção). */
    val pais: Map<String, Pair<Game, Boolean>> by lazy { Edicoes.pais(games, wish) }
}

@Composable
internal fun focusRing(focused: Boolean) = if (focused) MaterialTheme.colorScheme.primary else Color.Transparent

/** Capa da lista: baixa do cache/Drive fora da thread principal e tenta de novo duas vezes. */
@Composable
internal fun rememberCover(store: LibraryStore, game: Game): ImageBitmap? {
    val bitmap by produceState<ImageBitmap?>(null, game.key, game.cover) {
        for (attempt in 0..2) {
            value = withContext(Dispatchers.IO) {
                runCatching { store.cover(game)?.let { BitmapFactory.decodeFile(it.path, BitmapFactory.Options().apply { inSampleSize = 2 })?.asImageBitmap() } }.getOrNull()
            }
            if (value != null || attempt == 2) break
            delay(4000L * (attempt + 1))
        }
    }
    return bitmap
}

/** Moldura 3:4. Capa perto da proporção preenche (corte ancorado no topo); as demais ficam inteiras sobre a própria capa desfocada. */
@Composable
fun CoverBox(bitmap: ImageBitmap?, description: String, modifier: Modifier = Modifier) {
    Box(modifier.fillMaxWidth().aspectRatio(3f / 4f).background(Color(0xFF101D30)), contentAlignment = Alignment.Center) {
        if (bitmap == null) {
            Image(painterResource(R.drawable.ic_pyretro), description, Modifier.fillMaxSize(0.5f))
        } else if (CoverRules.fit(bitmap.width, bitmap.height) == CoverFit.CROP) {
            Image(bitmap, description, Modifier.fillMaxSize(), contentScale = ContentScale.Crop, alignment = Alignment.TopCenter)
        } else {
            // Abaixo do Android 12 não há blur: o fundo fica só escurecido.
            val backdrop = if (Build.VERSION.SDK_INT >= 31) Modifier.blur(16.dp) else Modifier.alpha(0.35f)
            Image(bitmap, null, Modifier.fillMaxSize().then(backdrop), contentScale = ContentScale.Crop)
            Box(Modifier.fillMaxSize().background(Color.Black.copy(alpha = 0.35f)))
            Image(bitmap, description, Modifier.fillMaxSize(), contentScale = ContentScale.Fit)
        }
    }
}

private fun whereLabel(game: Game) = when {
    game.key.startsWith("wish:") -> ""
    game.localUri != null -> "▶ Neste celular"
    game.downloadable -> "⬇ Baixar"
    game.pcLocal -> "No notebook"
    else -> "Catálogo"
}

/** Largura do card: em paisagem (tela baixa) um pouco menor, para caber mais de uma fileira inteira. */
@Composable
internal fun cardWidth() = if (androidx.compose.ui.platform.LocalConfiguration.current.screenHeightDp < 500) 108.dp else 132.dp

@Composable
fun GameCard(data: ShellData, game: Game, onOpen: (Game) -> Unit, modifier: Modifier = Modifier, screen: String = "", selo: String? = null) {
    var focused by remember { mutableStateOf(false) }
    val shape = RoundedCornerShape(12.dp)
    val favorite = data.entryByKey[game.key]?.favorite == true
    // Jogo de dentro de uma coleção: capa e nome do card pai ("em <coleção>"); abrir leva à ficha da coleção.
    val pai = data.pais[game.key]?.takeIf { it.second }?.first
    Column(
        modifier.focusMargin(12.dp).clip(shape).background(MaterialTheme.colorScheme.surface)
            .border(3.dp, focusRing(focused), shape)
            .onFocusChanged { focused = it.hasFocus; if (it.hasFocus && screen.isNotEmpty()) FocusMemory.set(screen, game.key) }
            .clickable { if (screen.isNotEmpty()) FocusMemory.set(screen, game.key); onOpen(game) },
    ) {
        CoverBox(rememberCover(data.store, pai ?: game), game.name)
        Column(Modifier.padding(horizontal = 8.dp, vertical = 6.dp)) {
            Text((if (favorite) "★ " else "") + game.name, fontWeight = FontWeight.Bold, fontSize = 13.sp, minLines = 2, maxLines = 2, overflow = TextOverflow.Ellipsis)
            Text(if (pai != null) "em ${pai.name}" else listOf(game.platform, whereLabel(game)).filter { it.isNotBlank() }.joinToString(" · "), fontSize = 11.sp, maxLines = 1, overflow = TextOverflow.Ellipsis, color = MaterialTheme.colorScheme.onSurfaceVariant)
            val posse = OndeRoda.seloPosse(OndeRoda.posse(game.tracking, rom = data.entryByKey[game.key]?.retroRom == true || game.localUri != null || game.downloadable))
            val selos = remember(game.key, game.tracking, posse, selo) { listOfNotNull(selo, posse) + OndeRoda.selos(game.tracking).filter { posse == null || it != "♡ Quero jogar" } }
            Text(selos.joinToString(" · ").ifEmpty { " " }, fontSize = 11.sp, maxLines = 1, overflow = TextOverflow.Ellipsis, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.primary)
        }
    }
}

/**
 * Cabeçalho da tela. Em tela larga (paisagem) é uma linha só: título e contagem à esquerda, [actions] (Filtro, Sortear, Ações, busca…) e Situação à direita;
 * em tela estreita o título fica em cima e as ações em uma segunda faixa.
 */
@Composable
internal fun ScreenHeader(title: String, subtitle: String, onOptions: () -> Unit, optionsLabel: String = "Situação", actions: @Composable RowScope.() -> Unit = {}) {
    // Voltar da Situação devolve o foco ao botão que a abriu, não ao 1º card: a tela pede o foco do card antes (150–200 ms) e este pedido vem depois.
    val situacao = remember { FocusRequester() }
    // Vale só na volta seguinte: outra tela que abrir antes esquece a marca.
    val voltando = remember { FocusMemory.get("cabecalho").let { if (it != null && it != title) FocusMemory.take("cabecalho"); it == title } }
    if (voltando) LaunchedEffect(Unit) { kotlinx.coroutines.delay(300); FocusMemory.take("cabecalho"); runCatching { situacao.requestFocus() } }
    val abre: () -> Unit = { FocusMemory.set("cabecalho", title); onOptions() }
    BoxWithConstraints(Modifier.fillMaxWidth()) {
        val wide = maxWidth >= 560.dp
        @Composable fun Titulo(m: Modifier) = Column(m) {
            Text(title, style = if (wide) MaterialTheme.typography.titleLarge else MaterialTheme.typography.headlineSmall, maxLines = 1)
            Text(subtitle, fontSize = 12.sp, maxLines = 1, overflow = TextOverflow.Ellipsis, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        if (wide) Row(Modifier.fillMaxWidth().padding(start = 16.dp, end = 8.dp, top = 6.dp, bottom = 6.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Titulo(Modifier.weight(1f)); actions(); TextButton(abre, Modifier.focusRequester(situacao)) { Text(optionsLabel) }
        } else Column {
            Row(Modifier.fillMaxWidth().padding(start = 16.dp, end = 8.dp, top = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                Titulo(Modifier.weight(1f)); TextButton(abre, Modifier.focusRequester(situacao)) { Text(optionsLabel) }
            }
            Row(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) { actions() }
        }
    }
}

@OptIn(ExperimentalComposeUiApi::class)
@Composable
fun HomeScreen(data: ShellData, onOpen: (Game) -> Unit, onStatus: () -> Unit, onPackage: (String) -> Unit, onSeeAll: () -> Unit = {}, modifier: Modifier = Modifier) {
    val byKey = remember(data.games) { data.games.associateBy { it.key } }
    val homeEntries = remember(data.games, data.entries) {
        val prefs = data.store.prefs
        data.entries.map { HomeEntry(it.key, it.name, it.onPhone, it.started, it.finished, it.favorite, prefs.getLong("played:${it.key}", 0), prefs.getLong("time:${it.key}", 0)) }
    }
    val rows = remember(homeEntries) { HomeRules.rows(homeEntries) }
    val firstShelf = remember { FocusRequester() }
    // Uma memória só do Início (C5): volta à fileira usada por último; cada fileira pedindo o foco fazia vencer a última composta.
    val ativa = remember(rows.isEmpty()) { HomeRules.activeShelf(FocusMemory.get("inicio"), rows.map { "inicio:${it.first}" }) { FocusMemory.get(it) } }
    // O pedido de foco vale uma vez por abertura: a fileira recomposta ao rolar de volta não puxa o foco de novo.
    val focoPedido = remember { java.util.concurrent.atomic.AtomicBoolean(false) }
    val lista = remember(rows.isEmpty()) { androidx.compose.foundation.lazy.LazyListState(maxOf(rows.indexOfFirst { "inicio:${it.first}" == ativa }, 0)) }
    // Quem entra pelo controle cai na 1ª fileira; o pedido que devolve o foco à fileira usada não pode ser desviado para ela.
    val devolvendo = remember { java.util.concurrent.atomic.AtomicBoolean(false) }
    val devolverFoco: (FocusRequester) -> Unit = { alvo ->
        if (focoPedido.compareAndSet(false, true)) { devolvendo.set(true); runCatching { alvo.requestFocus() }; devolvendo.set(false) }
    }
    Column(modifier.fillMaxSize().focusProperties { enter = { if (!devolvendo.get() && lista.firstVisibleItemIndex == 0 && rows.firstOrNull()?.second?.any { byKey[it] != null } == true) firstShelf else FocusRequester.Default } }.focusGroup()) {
        ScreenHeader("Início", listOf("${data.games.size} jogos", data.status).filter { it.isNotBlank() }.joinToString(" · "), onStatus, data.statusLabel)
        LazyColumn(Modifier.fillMaxSize().focusRestorer(), state = lista, contentPadding = PaddingValues(top = 6.dp, bottom = 48.dp)) {
            if (rows.isEmpty()) item {
                Text(if (data.loaded) "Escolha a pasta Jogos em Situação e opções ou carregue o catálogo. Jogos iniciados, abertos por aqui e favoritos aparecem em fileiras."
                    else "Carregando…", Modifier.padding(16.dp), color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            itemsIndexed(rows, key = { _, r -> r.first }) { rowIndex, (title, keys) ->
                Text(title, Modifier.padding(start = 16.dp, top = 14.dp, bottom = 4.dp), style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                Shelf(data, "inicio:$title", keys, byKey, onOpen, onSeeAll, if (rowIndex == 0) firstShelf else null, focusOnOpen = "inicio:$title" == ativa, restore = devolverFoco)
            }
            item {
                // Stream deixou de ser um destino: são três atalhos para os clientes de transmissão.
                Text("Stream", Modifier.padding(start = 16.dp, top = 20.dp, bottom = 4.dp), style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                LazyRow(Modifier.focusRestorer(), contentPadding = PaddingValues(horizontal = 12.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    items(StreamRules.clients) { c -> RingButton(c.label) { onPackage(c.pkg) } }
                }
                Text("Login e escolha do console ficam nos clientes. Abrir um deles não liga o console nem inicia transmissão.", Modifier.padding(horizontal = 16.dp, vertical = 6.dp), fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

@OptIn(ExperimentalComposeUiApi::class)
@Composable
fun LibraryScreen(data: ShellData, onOpen: (Game) -> Unit, onStatus: () -> Unit, onDraw: (List<String>) -> Unit, onStats: () -> Unit, modifier: Modifier = Modifier, onAdd: () -> Unit = {}) {
    // S3: um filtro só (onde jogar, situação, gênero e ordem), com fichas e "Sortear desta lista"; o último fica guardado nesta tela.
    var filtroTexto by rememberSaveable { mutableStateOf(FiltroMemory.get("biblioteca")) }
    // Biblioteca = tenho + joguei (sem "Quero"): o que é quero mora só nos Desejados; um filtro guardado com "quero" perde essa opção.
    val filtro = remember(filtroTexto) { Filtro.decodifica(filtroTexto).let { it.copy(situacao = it.situacao - "quero") } }
    val entradas = remember(data.entries) { FiltroRules.biblioteca(data.entries) }
    fun muda(f: Filtro) { filtroTexto = f.codifica(); FiltroMemory.set("biblioteca", filtroTexto) }
    var panel by rememberSaveable { mutableStateOf("") } // "", "filtro" ou "acoes"
    val contagens = remember(entradas, filtro) { FiltroRules.contagens(entradas, filtro) }
    val byKey = remember(data.games) { data.games.associateBy { it.key } }
    val keys = remember(entradas, filtro) { FiltroRules.chaves(entradas, filtro) }
    val fora = remember(data.pais) { data.pais.filterValues { it.second }.keys }
    val gridState = rememberLazyGridState()
    val botaoFiltro = remember { FocusRequester() }
    val restore = rememberRestore("biblioteca", keys, gridState, botaoFiltro)
    val (focusKey, focusRequester) = restore
    val sorteia = { onDraw(listOfNotNull(FiltroRules.sortear(entradas, filtro, fora))) }
    Column(modifier.fillMaxSize().onPreviewKeyEvent { event ->
        // LB/RB passam pela situação (tudo, jogando, não comecei, finalizado); X abre o filtro e Start as ações (N11), como no modo TV.
        if (event.type != KeyEventType.KeyDown || panel.isNotEmpty()) false
        else when (event.key) {
            Key.ButtonL1 -> { muda(filtro.copy(situacao = FiltroRules.passoSituacao(filtro.situacao, -1))); true }
            Key.ButtonR1 -> { muda(filtro.copy(situacao = FiltroRules.passoSituacao(filtro.situacao, 1))); true }
            Key.ButtonX -> { panel = "filtro"; true }
            Key.ButtonStart -> { panel = "acoes"; true }
            else -> false
        }
    }) {
        val posses = keys.mapNotNull { k -> byKey[k]?.let { g -> OndeRoda.posse(g.tracking, rom = data.entryByKey[k]?.retroRom == true || g.localUri != null || g.downloadable) } }
        val tenhoN = posses.count { it == "tenho" }; val joguei = posses.count { it == "joguei" }
        ScreenHeader("Biblioteca", "Tenho $tenhoN · Joguei $joguei · ${keys.size} jogos", onStatus, data.statusLabel) {
            RingButton("Filtro (${keys.size}) ▾", Modifier.weight(1f, fill = false).focusRequester(botaoFiltro), compact = true) { panel = "filtro" }
            RingButton("Sortear", compact = true) { sorteia() }
            RingButton("⋯ Ações", compact = true) { panel = "acoes" }
        }
        val fichas = FiltroRules.fichas(filtro)
        if (fichas.isNotEmpty()) LazyRow(Modifier.fillMaxWidth().padding(bottom = 6.dp), contentPadding = PaddingValues(horizontal = 12.dp), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            items(fichas) { (secao, valor) -> RingButton(FiltroRules.rotulo(secao, valor) + " ✕", selected = true) { muda(when (secao) { "favoritos" -> filtro.copy(favoritos = false); "sem_outra" -> filtro.copy(semOutra = false); else -> filtro.alterna(secao, valor) }) } }
            item { RingButton("Limpar") { muda(filtro.copy(onde = emptySet(), situacao = emptySet(), genero = emptySet(), q = "", favoritos = false, semOutra = false)) } }
        }
        if (keys.isEmpty()) Text(if (data.loaded) "Nenhum jogo neste filtro." else "Carregando…", Modifier.padding(16.dp), color = MaterialTheme.colorScheme.onSurfaceVariant)
        LazyVerticalGrid(GridCells.Adaptive(cardWidth()), Modifier.fillMaxSize().then(restore.grid).focusRestorer(), gridState, contentPadding = PaddingValues(start = 12.dp, end = 12.dp, top = 12.dp, bottom = 40.dp),
            horizontalArrangement = Arrangement.spacedBy(10.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            items(keys, key = { it }) { key -> byKey[key]?.let { GameCard(data, it, onOpen, if (key == focusKey) Modifier.focusRequester(focusRequester) else Modifier, "biblioteca") } }
        }
    }
    if (panel == "filtro") SidePanel("Filtro (${contagens.total})", { panel = "" }) {
        item { Text("Onde jogar", fontWeight = FontWeight.Bold) }
        items(FiltroRules.OPCOES_ONDE.filter { it.first in contagens.onde }) { (id, label) -> PanelItem("$label (${contagens.onde[id]})", id in filtro.onde, id == "aqui") { muda(filtro.alterna("onde", id)) } }
        item { Text("Situação", fontWeight = FontWeight.Bold, modifier = Modifier.padding(top = 8.dp)) }
        items(Filtro.SITUACOES_BIBLIOTECA) { (id, label) -> PanelItem("$label (${contagens.situacao[id] ?: 0})", id in filtro.situacao) { muda(filtro.alterna("situacao", id)) } }
        item { PanelItem("Favoritos", filtro.favoritos) { muda(filtro.copy(favoritos = !filtro.favoritos)) } }
        item { Text("Gênero", fontWeight = FontWeight.Bold, modifier = Modifier.padding(top = 8.dp)) }
        items(contagens.genero.entries.toList()) { (nome, n) -> PanelItem("$nome ($n)", nome in filtro.genero) { muda(filtro.alterna("genero", nome)) } }
        item { Text("Ordem", fontWeight = FontWeight.Bold, modifier = Modifier.padding(top = 8.dp)) }
        items(Filtro.ORDENS) { (id, label) -> PanelItem(label, id == filtro.ordem) { muda(filtro.copy(ordem = id)) } }
        item { PanelItem("Limpar filtro") { muda(Filtro(ordem = filtro.ordem)) } }
        item { PanelItem("Fechar") { panel = "" } }
    }
    if (panel == "acoes") SidePanel("Ações", { panel = "" }) {
        items(FiltroRules.ATALHOS) { a ->
            PanelItem("${a.rotulo}", initial = a.id == "aqui") {
                panel = ""
                muda(a.filtro.copy(ordem = filtro.ordem))
                if (a.desejados) onDraw(listOfNotNull(FiltroRules.sortear((data.wish + data.quero).map { wishEntry(it) }, a.filtro)))
                else onDraw(listOfNotNull(FiltroRules.sortear(entradas, a.filtro, fora)))
            }
        }
        item { PanelItem("Adicionar jogo") { panel = ""; onAdd() } }
        item { PanelItem("Estatísticas") { panel = ""; onStats() } }
    }
}

/** Último filtro de cada tela (guardado só na sessão do processo). */
object FiltroMemory {
    private val map = HashMap<String, String>()
    fun get(screen: String): String = map[screen] ?: ""
    fun set(screen: String, value: String) { map[screen] = value }
}

/** Card de Desejados no mesmo modelo de filtro (core/filtro.desejados): sem ROM, só onde existe e onde o desejo vale. */
fun wishEntry(g: Game): LibEntry {
    val t = g.tracking
    return LibEntry(g.key, g.name, g.platform, genre = g.genre, consoles = OndeRoda.consoles(g.code, t, g.platform), tenhoEm = OndeRoda.tenhoEm(t), queroEm = OndeRoda.queroEm(t).ifEmpty { OndeRoda.existe(t).map { it.first }.toSet() },
        started = t.optBoolean("iniciado"), finished = t.optBoolean("finalizado"), gb = OndeRoda.maiorGb(t), posse = "quero",
        fontes = OndeRoda.fontes(t).toSet(), lojasPc = OndeRoda.lojasPc(t), jogueiEm = OndeRoda.jogueiPlataformas(t))
}

/**
 * Prateleira do Início com foco fixo (N12): o card focado vai para a 1ª coluna e a fileira desliza por baixo; o fim tem "Ver tudo →".
 * LB/RB pulam uma tela; o último card focado da fileira volta a ter o foco (e a posição) ao retornar.
 */
@OptIn(ExperimentalComposeUiApi::class)
@Composable
fun Shelf(data: ShellData, screen: String, keys: List<String>, byKey: Map<String, Game>, onOpen: (Game) -> Unit, onSeeAll: () -> Unit, entry: FocusRequester?, focusOnOpen: Boolean = entry != null, restore: (FocusRequester) -> Unit = { runCatching { it.requestFocus() } }) {
    val memory = remember { FocusMemory.get(screen)?.let { keys.indexOf(it) } ?: -1 }
    val state = rememberLazyListState(initialFirstVisibleItemIndex = maxOf(memory, 0))
    val scope = rememberCoroutineScope()
    val focusManager = LocalFocusManager.current
    val start = remember { FocusRequester() }
    if (focusOnOpen) LaunchedEffect(Unit) { kotlinx.coroutines.delay(250); restore(start) }
    LazyRow(Modifier.then(if (entry != null) Modifier.focusRequester(entry) else Modifier).focusRestorer().onPreviewKeyEvent { e ->
        if (e.type != KeyEventType.KeyDown) false
        else when (e.key) {
            Key.ButtonR1, Key.ButtonL1 -> { val dir = if (e.key == Key.ButtonR1) FocusDirection.Right else FocusDirection.Left; repeat(maxOf(state.layoutInfo.visibleItemsInfo.size - 1, 1)) { focusManager.moveFocus(dir) }; true }
            else -> false
        }
    }, state = state, contentPadding = PaddingValues(horizontal = 12.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        itemsIndexed(keys, key = { _, k -> k }) { index, key ->
            byKey[key]?.let { g ->
                val mine = if (memory >= 0) index == memory else index == 0
                GameCard(data, g, onOpen, Modifier.width(cardWidth()).then(if (mine) Modifier.focusRequester(start) else Modifier)
                    .onFocusChanged { if (it.hasFocus) { FocusMemory.set(screen, key); FocusMemory.set("inicio", screen); scope.launch { state.animateScrollToItem(index) } } }, screen = "")
            }
        }
        item(key = "ver-tudo") { RingButton("Ver tudo →", Modifier.width(cardWidth()).padding(vertical = 40.dp)) { onSeeAll() } }
    }
}
