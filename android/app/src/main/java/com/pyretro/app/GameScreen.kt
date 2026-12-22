package com.pyretro.app

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.focusRestorer
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/**
 * Último botão focado da ficha, pelo rótulo ("" = "‹ Voltar"). Girar troca a moldura entre uma e duas colunas e recria os botões:
 * o foco volta ao mesmo botão, não ao principal (revisão da rodada 1, #10).
 */
class FichaFocus { var last: String? = null; val requesters = mutableMapOf<String, FocusRequester>() }
val LocalFichaFocus = staticCompositionLocalOf<FichaFocus?> { null }

/** Botão com anel de foco visível (controle e teclado). */
@Composable
internal fun RingButton(label: String, modifier: Modifier = Modifier, primary: Boolean = false, selected: Boolean = false, compact: Boolean = false, onClick: () -> Unit) {
    var focused by remember { mutableStateOf(false) }
    val ficha = LocalFichaFocus.current
    val fr = remember { FocusRequester() }
    if (ficha != null) {
        DisposableEffect(ficha, label) { ficha.requesters[label] = fr; onDispose { if (ficha.requesters[label] === fr) ficha.requesters.remove(label) } }
        SideEffect { if (focused) ficha.last = label }
    }
    val m = modifier.then(if (ficha != null) Modifier.focusRequester(fr) else Modifier).focusMargin().border(3.dp, focusRing(focused), RoundedCornerShape(50)).onFocusChanged { focused = it.hasFocus }
    when {
        primary -> Button(onClick, m.fillMaxWidth().heightIn(min = 56.dp)) { Text(label, fontSize = 17.sp, fontWeight = FontWeight.Bold) }
        compact -> OutlinedButton(onClick, m.heightIn(min = 40.dp), contentPadding = PaddingValues(horizontal = 12.dp, vertical = 4.dp)) { Text(label, fontSize = 14.sp, maxLines = 1) }
        // Um botão só para marcado e desmarcado: trocar de componente ao marcar destruía o focado e o controle caía em "‹ Voltar".
        else -> OutlinedButton(onClick, m,
            colors = if (selected) ButtonDefaults.filledTonalButtonColors() else ButtonDefaults.outlinedButtonColors(),
            border = if (selected) null else ButtonDefaults.outlinedButtonBorder(true)) { Text(label, textAlign = androidx.compose.ui.text.style.TextAlign.Center) }
    }
}

/**
 * Ficha do jogo (A3): uma ação principal conforme o contexto, fileira secundária, progresso e nota direto aqui e o resto em "⋯ Mais".
 * Os fluxos pesados (baixar, jogar, saves, ROMs, Drive, editar, capa, remover) ficam em `GameFlows`: [onAction] os abre.
 */
@OptIn(ExperimentalComposeUiApi::class)
@Composable
fun GameScreen(store: LibraryStore, game: Game, facts: GameFacts, rev: Int, onAction: (GameAction) -> Unit, onChanged: () -> Unit, onBack: () -> Unit, modifier: Modifier = Modifier, openEdition: (Edicao) -> Game? = { null }, onOpenGame: (Game) -> Unit = {}, onResetStats: () -> Unit = {}) {
    val tracking = remember(game.key, rev) { store.tracking(game) }
    // Nota otimista: a tela muda na hora e a gravação (que reescreve a Biblioteca inteira) corre em segundo plano; só no fim recarrega.
    var nota by remember(game.key, rev) { mutableStateOf(TrackingRules.value(tracking, "nota") as Double?) }
    var prog by remember(game.key, rev) { mutableStateOf(listOf("iniciado", "finalizado", "platinado").associateWith { tracking.optBoolean(it) }) }
    val falhou = avisaFalha()
    fun gravaNota(novo: Double?) { nota = novo; Gravador.grava("nota:${game.key}", { store.setNota(game, novo) }, falhou, onChanged) }
    // Favorito e port também são otimistas: a gravação reescreve a Biblioteca inteira e travava a tela.
    var favorito by remember(game.key, rev, facts.favorite) { mutableStateOf(facts.favorite) }
    var temPort by remember(game.key, rev) { mutableStateOf(tracking.optBoolean("port")) }
    val minutes = remember(game.key, rev) { store.prefs.getLong("time:${game.key}", 0) / 60 }
    val sinopse = tracking.optString("sinopse").takeUnless { tracking.isNull("sinopse") }.orEmpty()
    val primary = GameRules.primary(facts)
    var progressOpen by rememberSaveable(game.key) { mutableStateOf(false) }
    var moreOpen by rememberSaveable(game.key) { mutableStateOf(false) }
    var separarAberto by rememberSaveable(game.key) { mutableStateOf(false) }
    var tirando by remember(game.key, rev) { mutableStateOf<String?>(null) }
    val firstFocus = remember { FocusRequester() }
    // Girar troca a ficha entre uma e duas colunas e o foco se perde: volta ao botão que estava focado (ou fica no "‹ Voltar").
    val orientacao = androidx.compose.ui.platform.LocalConfiguration.current.orientation
    val fichaFocus = remember(game.key) { FichaFocus() }
    // Lido na composição do giro: logo depois o botão some, o foco passa sozinho ao "‹ Voltar" e a memória viraria "".
    val focoAntes = remember(game.key, orientacao) { fichaFocus.last }
    LaunchedEffect(game.key, orientacao) {
        if (focoAntes == "") return@LaunchedEffect
        if (focoAntes != null) kotlinx.coroutines.delay(150) // espera a moldura nova compor os botões
        runCatching { (focoAntes?.let { fichaFocus.requesters[it] } ?: firstFocus).requestFocus() }
    }
    val cover = rememberCover(store, game)
    // Coleção com jogos retrô de dentro: cada um abre a própria ficha; o botão principal ("Procurar a ROM no Drive") só confundiria.
    val edicoes = Edicoes.lista(tracking)
    val abrem = edicoes.map { openEdition(it) }
    val colecaoRetro = Edicoes.colecao(tracking) && abrem.any { it != null }
    // Sem ação principal (ex.: card só "joguei"), o foco inicial vai para a fileira de ações, não para "‹ Voltar".
    val semPrincipal = primary == null && !colecaoRetro

    @Composable fun Info() {
        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(game.name, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
            Text(listOfNotNull(game.platform, GameRules.state(facts), GameRules.playedLabel(minutes)).joinToString(" · "), fontSize = 14.sp)
            nota?.let { Text(NotaRules.symbol(it) + " " + TrackingRules.label(it) + if (NotaRules.special(it)) " · jogo muito especial" else "",
                color = NotaRules.color(it)?.let { c -> Color(c) } ?: MaterialTheme.colorScheme.onBackground, fontSize = 16.sp) }
            OndeRoda.seloPosse(facts.posse)?.let { Text(it, fontSize = 15.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.primary) }
            OndeRoda.selos(tracking).takeIf { it.isNotEmpty() }?.let { Text("Onde jogar: " + OndeRoda.detalhe(tracking).ifBlank { it.joinToString(" · ") }, fontSize = 15.sp, fontWeight = FontWeight.Bold) }
            // RL5 (08/12/2026): port de fã confirmado no PC (RecompLauncher); o jogo continua no console.
            RecompRules.port(tracking)?.let { p ->
                // O selo é o botão "Tem port" de sempre; aqui só o nome do port de fã.
                Text(RecompRules.linha(p), fontSize = 15.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.primary)
                if (p.android && facts.rom) Text(RecompRules.rom(facts.onPhone, game.localUri?.let { runCatching { store.documentId(it) }.getOrNull() }), fontSize = 13.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            if (edicoes.isNotEmpty() && (Edicoes.colecao(tracking) || Edicoes.versao(tracking))) {
                Text(if (Edicoes.colecao(tracking)) "Jogos da coleção" else "Edições", fontWeight = FontWeight.Bold, fontSize = 15.sp)
                edicoes.forEachIndexed { i, e ->
                    val jogo = abrem[i]
                    val texto = "• " + e.nome + (if (e.plataforma.isNotBlank()) " · ${e.plataforma}" else "") + (if (e.progresso.isNotBlank()) " · ${e.progresso}" else "")
                    // Sem botão principal, o foco inicial vai para o primeiro jogo que abre.
                    val primeiro = colecaoRetro && i == abrem.indexOfFirst { it != null }
                    if (jogo != null) RingButton("$texto · abrir", Modifier.fillMaxWidth().then(if (primeiro) Modifier.focusRequester(firstFocus) else Modifier)) { onOpenGame(jogo) }
                    else Text(texto, fontSize = 13.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                // 12/12/2026: jogo que entrou na coleção por engano volta a ser card próprio (Edicoes.separar); o segundo toque confirma.
                val separaveis = if (Edicoes.colecao(tracking)) edicoes.filter { it.separavel } else emptyList()
                if (separaveis.isNotEmpty()) {
                    RingButton((if (separarAberto) "▾ " else "▸ ") + "Tirar jogo da coleção") { separarAberto = !separarAberto; tirando = null }
                    if (separarAberto) separaveis.forEach { e ->
                        val rotulo = e.nome + (if (e.plataforma.isNotBlank()) " · ${e.plataforma}" else "")
                        RingButton(if (tirando == e.id) "Confirmar: $rotulo vira card próprio" else "Tirar $rotulo", Modifier.fillMaxWidth(), selected = tirando == e.id) {
                            if (tirando != e.id) tirando = e.id
                            else { tirando = null; val id = e.id ?: return@RingButton; Gravador.grava("separar:${game.key}:$id", { store.separarDaColecao(game, id) }, falhou, onChanged) }
                        }
                    }
                }
            }
            if (sinopse.isNotBlank()) Text(sinopse, fontSize = 14.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
            primary?.takeUnless { colecaoRetro }?.let { (action, label) -> RingButton(label, Modifier.focusRequester(firstFocus), primary = true) { onAction(action) } }
            if (!colecaoRetro) GameRules.hint(facts)?.let { Text(it, fontSize = 17.sp, fontWeight = FontWeight.Bold) }
            if (facts.posse == "quero" && !colecaoRetro) PlataformaPreferida(store, game, tracking, onChanged)
            if (!colecaoRetro) GameRules.notes(facts).forEach { Text(it, fontSize = 13.sp, color = MaterialTheme.colorScheme.onSurfaceVariant) }
            // Fileira secundária: favorito, fixar e as ações de uso comum.
            ButtonFlow() {
                // RL6 (08/12/2026): abre o APK do port pelo pacote (primeiro da fileira: o celular é onde o Victor mais joga); sem ele, o RecompLauncher para instalar.
                RecompRules.port(tracking)?.takeIf { it.android }?.let { p -> item { PortButton(facts, p, rev, onAction) } }
                item { RingButton(if (favorito) "★ Favorito" else "☆ Favoritar", if (semPrincipal) Modifier.focusRequester(firstFocus) else Modifier, selected = favorito) {
                    val novo = !favorito; favorito = novo; Gravador.grava("fav:${game.key}", { store.setFavorite(game, novo) }, falhou, onChanged) } }
                // Marca "tem port" (08/12/2026): só informa; o jogo fica no console e o port se acha no Recomp Launcher.
                if (game.id.isNotBlank() && facts.posse != "quero") item {
                    RingButton(if (temPort) "Tem port" else "Marcar port", selected = temPort) {
                        val novo = !temPort; temPort = novo; Gravador.grava("port:${game.key}", { store.setPort(game, novo) }, falhou, onChanged) } }
                if (facts.rom) item { RingButton(if (facts.pinned) "Fixado" else "Fixar", selected = facts.pinned) {
                    runCatching { SpaceStore(store).setPinned(game, !facts.pinned) }; onChanged() } }
                items(GameRules.secondary(facts)) { a -> RingButton(GameRules.label(a)) { onAction(a) } }
            }
            // Progresso e tempo.
            RingButton((if (progressOpen) "▾ " else "▸ ") + "Progresso e tempo") { progressOpen = !progressOpen }
            if (progressOpen) Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                ButtonFlow() {
                    items(listOf("iniciado" to "Iniciado", "finalizado" to "Finalizado", "platinado" to "Platinado")) { (field, label) ->
                        val on = prog[field] == true
                        RingButton((if (on) "✓ " else "○ ") + label, selected = on) {
                            val antes = prog["finalizado"] == true
                            val novo = prog.toMutableMap().also { m -> GameLogic.progress(field, !on).forEach { (n, st) -> m[n] = st } }
                            prog = novo
                            val oferta = GameLogic.offerRemoval(antes, novo["finalizado"] == true, game.localUri != null) && !facts.pinned
                            // Só oferece remover a ROM se o "finalizado" foi gravado de verdade.
                            var gravou = false
                            Gravador.grava("prog:${game.key}:$field", { store.setProgress(game, field, !on); gravou = true }, falhou) { if (oferta && gravou) onAction(GameAction.REMOVE) else onChanged() }
                        }
                    }
                }
                if (game.id.isNotBlank()) { // nota só vale para jogo da Biblioteca; ROM solta não cria cadastro
                    Text("Nota (0–11): ${if (NotaRules.special(nota)) "✦ " else ""}${TrackingRules.label(nota)}", fontWeight = FontWeight.Bold)
                    ButtonFlow() {
                        items(listOf("−1" to -1.0, "−0,1" to -0.1, "+0,1" to 0.1, "+1" to 1.0)) { (label, delta) ->
                            RingButton(label) { gravaNota(TrackingRules.adjust(nota, delta)) }
                        }
                        if (nota != null) item { RingButton("Limpar") { gravaNota(null) } }
                    }
                }
                val sessions = tracking.optJSONObject("_play_sessions")?.let { v -> v.keys().asSequence().sumOf { v.optLong(it) } } ?: 0L
                Text("$minutes min neste celular · ${sessions / 60} min em sessões compartilhadas na Biblioteca.", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            // O raro fica no menu ⋯.
            val more = GameRules.more(facts)
            RingButton("⋯ Mais" + if (moreOpen) " ▾" else "") { moreOpen = !moreOpen }
            if (moreOpen) {
                more.forEach { a -> RingButton(GameRules.label(a), Modifier.fillMaxWidth()) { onAction(a) } }
                RingButton("Zerar estatísticas", Modifier.fillMaxWidth()) { onResetStats() }
            }
        }
    }

    CompositionLocalProvider(LocalFichaFocus provides fichaFocus) { FichaFrame(cover, game.name, onBack, modifier) { Info() } }
}

/** Aviso quando o Gravador não consegue guardar; usa o contexto do app, que vale mesmo com a tela já fechada. */
@Composable
private fun avisaFalha(): (Throwable) -> Unit {
    val app = androidx.compose.ui.platform.LocalContext.current.applicationContext
    return { erro -> android.widget.Toast.makeText(app, "Não foi possível gravar: ${erro.message ?: "tente de novo."}", android.widget.Toast.LENGTH_LONG).show() }
}

/** Moldura da ficha (Biblioteca, Sortear e Desejados): capa ao lado em tela larga, em cima em tela estreita; sem capa, um placeholder pequeno. */
@Composable
fun FichaFrame(cover: androidx.compose.ui.graphics.ImageBitmap?, name: String, onBack: () -> Unit, modifier: Modifier = Modifier, focusBack: Boolean = false, content: @Composable () -> Unit) {
    val ficha = LocalFichaFocus.current
    Column(modifier.fillMaxSize()) {
        Box(Modifier.onFocusChanged { if (it.hasFocus) ficha?.last = "" }) { BackBar(onBack, focus = focusBack) }
        BoxWithConstraints(Modifier.fillMaxSize()) {
            if (maxWidth >= 600.dp) Row(Modifier.fillMaxSize().padding(horizontal = 16.dp), horizontalArrangement = Arrangement.spacedBy(20.dp)) {
                FichaCover(cover, name, Modifier.width(if (cover == null) 110.dp else 220.dp).padding(top = 6.dp))
                Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(top = 6.dp, bottom = 96.dp)) { content() }
            } else Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 16.dp).padding(top = 6.dp, bottom = 96.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                FichaCover(cover, name, Modifier.fillMaxWidth(if (cover == null) 0.3f else 0.6f).align(androidx.compose.ui.Alignment.CenterHorizontally))
                content()
            }
        }
    }
}

@Composable
private fun FichaCover(cover: androidx.compose.ui.graphics.ImageBitmap?, name: String, modifier: Modifier) {
    if (cover != null) CoverBox(cover, name, modifier.clipToBounds())
    else Box(modifier.aspectRatio(3f / 4f).background(MaterialTheme.colorScheme.surface, RoundedCornerShape(12.dp)), contentAlignment = androidx.compose.ui.Alignment.Center) {
        Text(name.trim().take(1).uppercase(), fontSize = 28.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

/**
 * Plataforma preferida de um card "quero" (ex.: Switch em vez de PS4): um botão por plataforma onde o jogo existe. Grava o campo `plataforma` pelo diário (mesma via da nota)
 * em segundo plano; a tela marca na hora.
 */
@Composable
fun PlataformaPreferida(store: LibraryStore, game: Game, tracking: org.json.JSONObject, onChanged: () -> Unit) {
    val existe = remember(tracking) { OndeRoda.existe(tracking) }
    if (existe.size < 2 || game.id.isBlank()) return
    val falhou = avisaFalha()
    var escolhida by remember(game.key, tracking) { mutableStateOf(OndeRoda.preferida(tracking.optString("plataforma").ifBlank { game.platform })) }
    Text("Plataforma preferida", fontWeight = FontWeight.Bold, fontSize = 15.sp)
    ButtonFlow() {
        items(existe) { (id, label) ->
            RingButton(label, selected = escolhida == id) {
                escolhida = id
                val nome = OndeRoda.NOME_PLATAFORMA.getValue(id)
                Gravador.grava("plat:${game.id}", { store.cloudLibrary.edit(game, org.json.JSONObject().put("plataforma", nome)) }, falhou, onChanged)
            }
        }
    }
}

/** RL6: "Jogar o port" (APK do port instalado) ou "Instalar no RecompLauncher"; antes, a ROM retrô tem de estar no celular. */
@Composable
private fun PortButton(facts: GameFacts, p: PortRecomp, rev: Int, onAction: (GameAction) -> Unit) {
    val ctx = androidx.compose.ui.platform.LocalContext.current
    val pm = ctx.packageManager
    // rev muda a cada volta ao app: depois de instalar no RecompLauncher o botão já vira "Jogar o port".
    val instalado = remember(p.pacote, rev) { p.pacote?.let { pm.getLaunchIntentForPackage(it) } != null }
    fun aviso(t: String) = android.widget.Toast.makeText(ctx, t, android.widget.Toast.LENGTH_LONG).show()
    RingButton(if (instalado) "Jogar o port" else "Instalar no RecompLauncher") {
        when (val passo = RecompRules.passo(instalado, facts.rom, facts.onPhone)) {
            RecompRules.Passo.BAIXAR_ROM -> { aviso("Baixe a ROM primeiro: o port pede o arquivo pelo seletor."); onAction(GameAction.DOWNLOAD) }
            else -> {
                val intent = pm.getLaunchIntentForPackage(if (passo == RecompRules.Passo.JOGAR) p.pacote!! else RecompRules.LAUNCHER)
                if (intent == null) aviso("RecompLauncher não está instalado neste celular.")
                else { if (passo == RecompRules.Passo.INSTALAR) aviso("No RecompLauncher, procure \"${p.nome}\" e instale."); ctx.startActivity(intent) }
            }
        }
    }
}
