package com.pyretro.app

import android.graphics.BitmapFactory
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.grid.rememberLazyGridState
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusProperties
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.focusRestorer
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.key.*
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.io.File

/** Jogos da tela Sistemas: Biblioteca + Desejados, um por chave (como core/sistemas.itens). */
fun sistemasEntradas(data: ShellData): List<LibEntry> {
    val vistos = HashSet<String>()
    return (data.entries + (data.wish + data.quero).map { wishEntry(it) }).filter { vistos.add(it.key) }
}

/** Ícone de traço desenhado (sem emoji): destinos da barra e silhuetas dos cartões sem logo. */
@Composable
fun StrokeIcon(kind: String, color: Color, modifier: Modifier = Modifier.size(24.dp)) {
    Canvas(modifier) { desenha(kind, color) }
}

private fun DrawScope.desenha(kind: String, c: Color) {
    val w = size.width; val h = size.height; val s = Stroke(width = w * 0.08f)
    fun rect(x: Float, y: Float, rw: Float, rh: Float) = drawRoundRect(c, Offset(w * x, h * y), Size(w * rw, h * rh), androidx.compose.ui.geometry.CornerRadius(w * 0.08f), style = s)
    fun line(x1: Float, y1: Float, x2: Float, y2: Float) = drawLine(c, Offset(w * x1, h * y1), Offset(w * x2, h * y2), w * 0.08f)
    fun circle(x: Float, y: Float, r: Float) = drawCircle(c, w * r, Offset(w * x, h * y), style = s)
    when (kind) {
        "sistemas" -> { rect(.1f, .1f, .35f, .35f); rect(.55f, .1f, .35f, .35f); rect(.1f, .55f, .35f, .35f); rect(.55f, .55f, .35f, .35f) }
        "buscar" -> { circle(.42f, .42f, .26f); line(.62f, .62f, .9f, .9f) }
        "sortear" -> { rect(.15f, .15f, .7f, .7f); drawCircle(c, w * .06f, Offset(w * .35f, h * .35f)); drawCircle(c, w * .06f, Offset(w * .5f, h * .5f)); drawCircle(c, w * .06f, Offset(w * .65f, h * .65f)) }
        "adicionar" -> { circle(.5f, .5f, .4f); line(.5f, .3f, .5f, .7f); line(.3f, .5f, .7f, .5f) }
        "mais" -> { drawCircle(c, w * .07f, Offset(w * .2f, h * .5f)); drawCircle(c, w * .07f, Offset(w * .5f, h * .5f)); drawCircle(c, w * .07f, Offset(w * .8f, h * .5f)) }
        "hybrid" -> { rect(.05f, .25f, .9f, .5f); line(.25f, .25f, .25f, .75f); line(.75f, .25f, .75f, .75f) }
        "pad" -> { rect(.08f, .3f, .84f, .42f); line(.22f, .51f, .38f, .51f); line(.3f, .43f, .3f, .59f); circle(.7f, .51f, .06f) }
        "box" -> { rect(.25f, .1f, .5f, .8f); circle(.5f, .3f, .08f) }
        "pc" -> { rect(.1f, .15f, .8f, .5f); line(.5f, .65f, .5f, .8f); line(.3f, .82f, .7f, .82f) }
        "cart" -> { rect(.2f, .15f, .6f, .7f); line(.3f, .3f, .7f, .3f) }
        "handheld" -> { rect(.25f, .08f, .5f, .84f); rect(.33f, .16f, .34f, .3f); circle(.5f, .7f, .07f) }
        "disc" -> { circle(.5f, .5f, .4f); circle(.5f, .5f, .1f) }
        "arcade" -> { rect(.25f, .1f, .5f, .8f); rect(.32f, .18f, .36f, .26f); line(.4f, .6f, .4f, .7f) }
        "play" -> { val p = Path().apply { moveTo(w * .3f, h * .2f); lineTo(w * .8f, h * .5f); lineTo(w * .3f, h * .8f); close() }; drawPath(p, c, style = s) }
        "star" -> { val p = Path(); for (i in 0 until 10) { val r = if (i % 2 == 0) .42f else .18f; val a = Math.PI / 5 * i - Math.PI / 2
            val x = w * (.5f + r * Math.cos(a).toFloat()); val y = h * (.52f + r * Math.sin(a).toFloat()); if (i == 0) p.moveTo(x, y) else p.lineTo(x, y) }; p.close(); drawPath(p, c, style = s) }
        "wrench" -> { line(.25f, .75f, .65f, .35f); circle(.7f, .3f, .15f) }
        else -> rect(.15f, .15f, .7f, .7f)
    }
}

/** Logo do cartão vindo do Drive (CloudLogos); sem ele, null e o cartão mostra a silhueta. */
@Composable
private fun rememberLogo(dir: File, chave: String): ImageBitmap? = remember(dir, chave, logosVersao.intValue) {
    CloudLogos.arquivo(dir, chave)?.let { runCatching { BitmapFactory.decodeFile(it.path)?.asImageBitmap() }.getOrNull() }
}

/** Sobe quando a cópia dos logos termina, para os cartões relerem o cache. */
val logosVersao = mutableIntStateOf(0)

/** Cor do selo da Saúde: verde conferido, amarelo pendência de cadastro, vermelho arquivo com defeito (as mesmas do modo TV). */
private fun corSelo(s: SaudeSelo) = when (s.estado) { "ok" -> Color(0xFF2E9E5B); "problema" -> Color(0xFFC73A3A); else -> Color(0xFFE0A21B) }

@Composable
private fun SystemCard(cartao: Cartao, contagem: Int, logos: File, selo: SaudeSelo?, modifier: Modifier, onOpen: () -> Unit) {
    var focused by remember { mutableStateOf(false) }
    val shape = RoundedCornerShape(14.dp)
    val logo = rememberLogo(logos, cartao.logo)
    // Tela baixa (paisagem): cartão menor para caberem as três fileiras.
    val baixa = androidx.compose.ui.platform.LocalConfiguration.current.screenHeightDp < 500
    Column(modifier.width(if (baixa) 112.dp else 132.dp).focusMargin(12.dp).clip(shape).background(Color(cartao.cor)).border(3.dp, focusRing(focused), shape)
        .onFocusChanged { focused = it.hasFocus; if (it.hasFocus) FocusMemory.set("sistemas", cartao.code) }
        .clickable { FocusMemory.set("sistemas", cartao.code); onOpen() }.padding(if (baixa) 8.dp else 12.dp)) {
        Box(Modifier.fillMaxWidth().height(if (baixa) 32.dp else 64.dp), contentAlignment = Alignment.Center) {
            if (logo != null) Image(logo, cartao.nome, Modifier.fillMaxSize(), contentScale = ContentScale.Fit)
            else StrokeIcon(cartao.silhueta, Color.White.copy(alpha = .85f), Modifier.size(if (baixa) 30.dp else 56.dp))
        }
        Text(cartao.nome, color = Color.White, fontWeight = FontWeight.Bold, fontSize = 15.sp, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(top = if (baixa) 2.dp else 8.dp))
        // O selo fica na linha da contagem: no canto do logo ele cobria o nome do console.
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Text(if (contagem == 1) "1 jogo" else "$contagem jogos", Modifier.weight(1f), color = Color.White.copy(alpha = .8f), fontSize = 12.sp, maxLines = 1)
            if (selo != null) Box(Modifier.size(18.dp).clip(RoundedCornerShape(50)).background(corSelo(selo)).semantics { contentDescription = selo.texto }, contentAlignment = Alignment.Center) {
                Text(selo.marca, Modifier.clearAndSetSemantics { }, color = if (selo.estado == "atencao") Color.Black else Color.White, fontSize = 11.sp, lineHeight = 11.sp, fontWeight = FontWeight.Bold)
            }
        }
    }
}

/** Tela Sistemas (R7): três carrosséis (Modernos, Retrô, Listas); o foco volta ao último cartão aberto. */
@OptIn(ExperimentalComposeUiApi::class)
@Composable
fun SystemsScreen(data: ShellData, logos: File, saude: Saude, onOpen: (Cartao) -> Unit, onStatus: () -> Unit, modifier: Modifier = Modifier) {
    val entradas = remember(data.entries, data.wish, data.quero) { sistemasEntradas(data) }
    val grupos = remember(entradas) { SistemasRules.cartoes(entradas) }
    val memoria = remember { FocusMemory.get("sistemas") }
    // Sem memória (ou com o cartão lembrado fora da lista), o foco começa no 1º cartão (C6): antes ficava na barra.
    val lembrado = remember(grupos) {
        val codigos = grupos.flatMap { g -> g.second.map { it.first.code } }
        memoria?.takeIf { it in codigos } ?: codigos.firstOrNull()
    }
    val alvo = remember { FocusRequester() }
    val paisagem = androidx.compose.ui.platform.LocalConfiguration.current.let { it.screenWidthDp > it.screenHeightDp }
    // Pede o foco depois do restaurador da fileira (que devolvia o card focado antes do último movimento).
    LaunchedEffect(lembrado, grupos.isNotEmpty()) { if (lembrado != null && grupos.isNotEmpty()) { kotlinx.coroutines.delay(150); runCatching { alvo.requestFocus() } } }
    Column(modifier.fillMaxSize()) {
        ScreenHeader("Sistemas", listOf("${entradas.size} jogos", data.status).filter { it.isNotBlank() }.joinToString(" · "), onStatus, data.statusLabel)
        LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 40.dp)) {
            items(grupos, key = { it.first }) { (nome, cartoes) ->
                Text(nome, Modifier.padding(start = 16.dp, top = 6.dp, bottom = 2.dp), style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                LazyRow(Modifier.focusRestorer(), contentPadding = PaddingValues(horizontal = 12.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    itemsIndexed(cartoes, key = { _, it -> it.first.code }) { i, (c, n) ->
                        // Pontas do carrossel: → no último fica onde está (fugia para a barra de baixo ou outra fileira); ← no
                        // primeiro só sai em paisagem, para a barra lateral. No meio, a busca de foco padrão anda um cartão.
                        val pontas = Modifier.focusProperties {
                            if (i == cartoes.lastIndex) right = FocusRequester.Cancel
                            if (i == 0 && !paisagem) left = FocusRequester.Cancel
                        }
                        SystemCard(c, n, logos, saude.selos[c.code], pontas.then(if (c.code == lembrado) Modifier.focusRequester(alvo) else Modifier)) { onOpen(c) }
                    }
                }
            }
        }
    }
}

/** Chips da grade do sistema (iguais aos do modo TV): Todos, Tenho, Quero, Joguei, Jogando, Finalizado. Joguei = jogou sem ter ("joguei em…"). */
object SistemaChips {
    val CHIPS = listOf("todos" to "Todos", "tenho" to "Tenho", "quero" to "Quero", "joguei" to "Joguei", "jogando" to "Jogando", "finalizado" to "Finalizado")
    fun casa(e: LibEntry, chip: String) = when (chip) {
        "tenho" -> e.posse == "tenho"
        "joguei" -> e.posse == "joguei" || e.jogueiEm.isNotEmpty()
        "quero" -> e.posse == "quero"
        "jogando" -> e.started && !e.finished
        "finalizado" -> e.finished
        else -> true
    }
    fun passo(chip: String, d: Int): String { val i = CHIPS.indexOfFirst { it.first == chip }; return CHIPS[((i + d) % CHIPS.size + CHIPS.size) % CHIPS.size].first }
}

/** Grade de um cartão: chips de situação (LB/RB passam), ordem por nome, ficha abre e volta ao mesmo jogo. */
@OptIn(ExperimentalComposeUiApi::class)
@Composable
fun SystemGridScreen(data: ShellData, cartao: Cartao, saude: Saude, onOpen: (Game) -> Unit, modifier: Modifier = Modifier) {
    val selo = saude.selos[cartao.code]?.takeIf { it.pendente }
    var pendencias by remember { mutableStateOf(false) }
    var chip by rememberSaveable(cartao.code) { mutableStateOf("todos") }
    val entradas = remember(data.entries, data.wish, data.quero, cartao.code) { SistemasRules.doSistema(sistemasEntradas(data), cartao.code) }
    val byKey = remember(data.games, data.wish, data.quero) { (data.games + data.wish + data.quero).associateBy { it.key } }
    val c = remember { java.text.Collator.getInstance(java.util.Locale.forLanguageTag("pt-BR")).apply { strength = java.text.Collator.PRIMARY } }
    val keys = remember(entradas, chip) { entradas.filter { SistemaChips.casa(it, chip) }.sortedWith { a, b -> c.compare(a.name, b.name) }.map { it.key } }
    val screen = "sistema:${cartao.code}"
    val gridState = rememberLazyGridState()
    val chipAtual = remember { FocusRequester() }
    // Jogo aberto pelo painel da Saúde: ao fechar o painel, um card da grade ganha o foco e troca a memória; a volta usa esta, à parte.
    remember(screen) { FocusMemory.take("$screen:volta")?.also { FocusMemory.set(screen, it) } }
    val restore = rememberRestore(screen, keys, gridState, chipAtual)
    val (focusKey, focusRequester) = restore
    if (pendencias && selo != null) PendenciasPanel(cartao, selo, saude.quando, data.games, { pendencias = false }) { g -> pendencias = false; FocusMemory.set("$screen:volta", g.key); onOpen(g) }
    Column(modifier.fillMaxSize().onPreviewKeyEvent { e ->
        if (e.type != KeyEventType.KeyDown) false else when (e.key) {
            Key.ButtonL1 -> { chip = SistemaChips.passo(chip, -1); true }
            Key.ButtonR1 -> { chip = SistemaChips.passo(chip, 1); true }
            else -> false
        }
    }) {
        Text(cartao.nome, Modifier.padding(start = 16.dp, top = 12.dp), style = MaterialTheme.typography.headlineSmall)
        Text("${keys.size} de ${entradas.size} jogos · LB/RB trocam a situação", Modifier.padding(start = 16.dp), fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
        LazyRow(Modifier.fillMaxWidth().padding(vertical = 6.dp), contentPadding = PaddingValues(horizontal = 12.dp), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            if (selo != null) item { RingButton("${selo.marca} ${selo.texto}", compact = true) { pendencias = true } }
            items(SistemaChips.CHIPS) { (id, rotulo) -> RingButton("$rotulo (${entradas.count { SistemaChips.casa(it, id) }})", if (id == chip) Modifier.focusRequester(chipAtual) else Modifier, selected = id == chip, compact = true) { chip = id } }
        }
        if (keys.isEmpty()) Text(if (data.loaded) "Nenhum jogo aqui." else "Carregando…", Modifier.padding(16.dp), color = MaterialTheme.colorScheme.onSurfaceVariant)
        LazyVerticalGrid(GridCells.Adaptive(cardWidth()), Modifier.fillMaxSize().then(restore.grid).focusRestorer(), gridState, contentPadding = PaddingValues(start = 12.dp, end = 12.dp, top = 6.dp, bottom = 40.dp),
            horizontalArrangement = Arrangement.spacedBy(10.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            items(keys, key = { it }) { key -> byKey[key]?.let { GameCard(data, it, onOpen, if (key == focusKey) Modifier.focusRequester(focusRequester) else Modifier, screen) } }
        }
    }
}

/** O que o selo do sistema aponta: cada caso com o que fazer e os jogos. Abrir um jogo daqui faz a volta da ficha cair nele na grade. */
@Composable
private fun PendenciasPanel(cartao: Cartao, selo: SaudeSelo, quando: Long, games: List<Game>, onDismiss: () -> Unit, onOpen: (Game) -> Unit) {
    val linhas = remember(selo, games) { selo.secoes.map { s -> s to s.itens.map { it to CloudSaude.jogo(games, cartao.code, it) } } }
    val primeiro = linhas.flatMap { it.second }.firstOrNull { it.second != null }?.first
    val fraco = MaterialTheme.colorScheme.onSurfaceVariant
    SidePanel("Saúde · ${cartao.nome}", onDismiss) {
        linhas.forEach { (secao, itens) ->
            item { Text(secao.titulo, Modifier.padding(top = 8.dp), fontWeight = FontWeight.Bold); Text(secao.fazer, fontSize = 13.sp, color = fraco) }
            items(itens) { (item, jogo) ->
                if (jogo != null) PanelItem(item.nome, initial = item === primeiro) { onOpen(jogo) } else Text(item.nome, Modifier.padding(vertical = 4.dp))
                if (item.detalhe.isNotBlank()) Text(item.detalhe, fontSize = 12.sp, color = fraco)
            }
        }
        item { PanelItem("Fechar", initial = primeiro == null, onClick = onDismiss) }
        if (quando > 0) item { Text("Conferido no PC em " + java.text.SimpleDateFormat("dd/MM/yyyy HH:mm", java.util.Locale.getDefault()).format(java.util.Date(quando)), fontSize = 12.sp, color = fraco) }
    }
}

/** Sortear (R7): os escopos do filtro em botões grandes; sorteia e abre a ficha. */
@Composable
fun DrawScreen(data: ShellData, onDraw: (List<String>) -> Unit, modifier: Modifier = Modifier) {
    val entradas = remember(data.entries) { FiltroRules.biblioteca(data.entries) }
    val fora = remember(data.pais) { data.pais.filterValues { it.second }.keys }
    // Voltar da ficha sorteada devolve o foco ao botão usado (sem isto caía na barra).
    val lembrado = remember { FocusMemory.get("sortear") ?: FiltroRules.ATALHOS.first().id }
    val alvo = remember { FocusRequester() }
    LaunchedEffect(Unit) { kotlinx.coroutines.delay(150); runCatching { alvo.requestFocus() } }
    Column(modifier.fillMaxSize()) {
        Text("Sortear", Modifier.padding(start = 16.dp, top = 12.dp), style = MaterialTheme.typography.headlineSmall)
        Text("Escolha de onde sai o jogo.", Modifier.padding(start = 16.dp, bottom = 8.dp), fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
        LazyVerticalGrid(GridCells.Adaptive(200.dp), Modifier.fillMaxSize().focusRestorer(), contentPadding = PaddingValues(12.dp),
            horizontalArrangement = Arrangement.spacedBy(10.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            items(FiltroRules.ATALHOS, key = { it.id }) { a ->
                RingButton(a.rotulo, Modifier.fillMaxWidth().then(if (a.id == lembrado) Modifier.focusRequester(alvo) else Modifier), primary = a.id == FiltroRules.ATALHOS.first().id) {
                    FocusMemory.set("sortear", a.id)
                    if (a.desejados) onDraw(listOfNotNull(FiltroRules.sortear((data.wish + data.quero).map { wishEntry(it) }, a.filtro)))
                    else onDraw(listOfNotNull(FiltroRules.sortear(entradas, a.filtro, fora)))
                }
            }
        }
    }
}

/** Mais (R7): telas que saíram da barra (Destaques, Desejados, Busca por nome, Estatísticas) e Situação/opções/ferramentas. */
@Composable
fun MoreScreen(onOpen: (String) -> Unit, modifier: Modifier = Modifier) {
    val itens = listOf("home" to "Destaques", "wishlist" to "Desejados", "search" to "Busca por nome", "stats" to "Estatísticas",
        "status" to "Situação", "options" to "Opções e ferramentas", "downloads" to "Downloads", "ports" to "Tem port no celular")
    // Voltar de uma página aberta daqui devolve o foco ao mesmo item (antes caía na barra).
    val lembrado = remember { FocusMemory.get("mais") }
    val alvo = remember { FocusRequester() }
    LaunchedEffect(lembrado) { if (lembrado != null) { kotlinx.coroutines.delay(150); runCatching { alvo.requestFocus() } } }
    Column(modifier.fillMaxSize()) {
        Text("Mais", Modifier.padding(start = 16.dp, top = 12.dp, bottom = 8.dp), style = MaterialTheme.typography.headlineSmall)
        LazyVerticalGrid(GridCells.Adaptive(200.dp), Modifier.fillMaxSize().focusRestorer(), contentPadding = PaddingValues(12.dp),
            horizontalArrangement = Arrangement.spacedBy(10.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            items(itens, key = { it.first }) { (id, rotulo) -> RingButton(rotulo, Modifier.fillMaxWidth().then(if (id == lembrado) Modifier.focusRequester(alvo) else Modifier)) { FocusMemory.set("mais", id); onOpen(id) } }
        }
    }
}
