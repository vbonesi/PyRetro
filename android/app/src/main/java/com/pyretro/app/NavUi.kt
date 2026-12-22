package com.pyretro.app

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.material3.TextButton
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.composed
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.layout.onSizeChanged
import kotlinx.coroutines.launch
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.focusRestorer
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.key.*
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.grid.LazyGridState
import kotlinx.coroutines.delay
import androidx.compose.foundation.lazy.items
import androidx.compose.ui.text.font.FontWeight

/** N15: nenhuma faixa de botões rola para o lado; os botões quebram em linhas (mesma DSL item/items da antiga LazyRow). */
class FlowScope { val parts = mutableListOf<@Composable () -> Unit>()
    fun item(content: @Composable () -> Unit) { parts += content }
    fun <T> items(list: List<T>, content: @Composable (T) -> Unit) { list.forEach { x -> parts += { content(x) } } } }

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun ButtonFlow(modifier: Modifier = Modifier, content: FlowScope.() -> Unit) {
    val scope = FlowScope().apply(content)
    FlowRow(modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) { scope.parts.forEach { it() } }
}

/** Último card focado por tela: voltar da ficha devolve o foco a ele (N14). */
object FocusMemory { private val last = mutableMapOf<String, String>()
    fun set(screen: String, key: String) { last[screen] = key }
    fun get(screen: String): String? = last[screen]
    /** Lê e esquece: para memórias que só valem na volta seguinte (ex.: ferramenta aberta de Opções). */
    fun take(screen: String): String? = last.remove(screen) }

/** Painel lateral com lista vertical (N11): ↑/↓ move, A escolhe, B ou Voltar fecham sem mudar nada. */
@OptIn(ExperimentalComposeUiApi::class)
@Composable
fun SidePanel(title: String, onDismiss: () -> Unit, content: LazyListScope.() -> Unit) {
    Dialog(onDismiss, DialogProperties(usePlatformDefaultWidth = false)) {
        Box(Modifier.fillMaxSize().background(Color.Black.copy(alpha = 0.45f)).clickable { onDismiss() }
            .onPreviewKeyEvent { e -> if (e.type == KeyEventType.KeyDown && (e.key == Key.ButtonB || e.key == Key.Escape)) { onDismiss(); true } else false },
            contentAlignment = Alignment.CenterEnd) {
            Surface(Modifier.fillMaxHeight().width(340.dp).clickable(enabled = false) {}, color = MaterialTheme.colorScheme.surface) {
                Column(Modifier.padding(16.dp).statusBarsPadding().navigationBarsPadding()) {
                    Text(title, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold, modifier = Modifier.padding(bottom = 8.dp))
                    LazyColumn(Modifier.fillMaxSize().focusRestorer(), verticalArrangement = Arrangement.spacedBy(6.dp), contentPadding = PaddingValues(start = 4.dp, end = 4.dp, top = 8.dp, bottom = 40.dp), content = content)
                }
            }
        }
    }
}

/** Ao focar, pede para rolar a área que contém o item com uma folga em volta, para a borda de foco não ficar cortada no limite da lista. */
@OptIn(androidx.compose.foundation.ExperimentalFoundationApi::class)
fun Modifier.focusMargin(margin: androidx.compose.ui.unit.Dp = 16.dp): Modifier = composed {
    val requester = remember { androidx.compose.foundation.relocation.BringIntoViewRequester() }
    var size by remember { mutableStateOf(androidx.compose.ui.unit.IntSize.Zero) }
    val px = with(androidx.compose.ui.platform.LocalDensity.current) { margin.toPx() }
    val scope = rememberCoroutineScope()
    this.androidx_bringIntoView(requester).onSizeChanged { size = it }.onFocusChanged { st ->
        if (st.hasFocus) scope.launch { requester.bringIntoView(androidx.compose.ui.geometry.Rect(-px, -px, size.width + px, size.height + px)) }
    }
}
private fun Modifier.androidx_bringIntoView(r: androidx.compose.foundation.relocation.BringIntoViewRequester) = this.bringIntoViewRequester(r)

/** Item do painel; o marcado como [initial] recebe o foco ao abrir. */
@Composable
fun PanelItem(label: String, selected: Boolean = false, initial: Boolean = false, onClick: () -> Unit) {
    val fr = remember { FocusRequester() }
    if (initial) LaunchedEffect(Unit) { runCatching { fr.requestFocus() } }
    RingButton((if (selected) "✓ " else "") + label, Modifier.fillMaxWidth().focusRequester(fr), selected = selected, onClick = onClick)
}

/** [key] é o card que recebe [requester]; [grid] vai no modificador da grade (diz se o foco está nela). */
class GridRestore(val key: String?, val requester: FocusRequester, val grid: Modifier) {
    operator fun component1() = key
    operator fun component2() = requester
}

object GridFocusRules {
    /** Card que deve ficar com o foco: o último focado, se ainda está na lista; senão o primeiro. */
    fun target(remembered: String?, keys: List<String>): String? = remembered?.takeIf { it in keys } ?: keys.firstOrNull()
    /** A lista mudou: o foco estava na grade e o card focado saiu dela (sem isto o controle ia parar em "Sistemas"). */
    fun lost(hadFocus: Boolean, remembered: String?, keys: List<String>) = hadFocus && (remembered == null || remembered !in keys)
}

/**
 * Foco inicial e memória (N14): devolve o card da última visita (ou o primeiro) e foca nele ao abrir a tela. Quando um filtro tira o card focado,
 * o foco vai ao primeiro da grade, ou a [fallback] se ela esvaziar. Com [onlyReturn] (busca), só foca ao voltar de um card, nunca ao digitar.
 */
@Composable
fun rememberRestore(screen: String, keys: List<String>, state: LazyGridState, fallback: FocusRequester? = null, onlyReturn: Boolean = false): GridRestore {
    val target = remember { FocusMemory.get(screen) }
    val fr = remember { FocusRequester() }
    val hasFocus = remember { booleanArrayOf(false) }
    val grid = remember { Modifier.onFocusChanged { hasFocus[0] = it.hasFocus } }
    val first = remember { booleanArrayOf(true) }
    val key = remember(keys) { GridFocusRules.target(FocusMemory.get(screen), keys) }
    LaunchedEffect(key != null) {
        val i = key?.let { keys.indexOf(it) } ?: -1
        // Busca aberta com o campo vazio: a primeira composição já é "a abertura". Sem isto, o primeiro resultado digitado que fosse o card
        // da visita anterior puxava o foco do campo no meio da digitação (revisão da rodada 1, #9).
        if (onlyReturn && first[0] && i < 0) { first[0] = false; return@LaunchedEffect }
        if (i < 0 || !first[0]) return@LaunchedEffect
        first[0] = false
        if (onlyReturn && key != target) return@LaunchedEffect
        // Rolagem restaurada (volta da ficha) já mostra o card: só rola se ele estiver fora da tela, senão a lista pulava para o topo.
        androidx.compose.runtime.withFrameNanos { } // espera a primeira medição, com a rolagem já restaurada
        if (key == target && state.layoutInfo.visibleItemsInfo.none { it.index == i }) state.scrollToItem(i)
        delay(200); runCatching { fr.requestFocus() }
        // O focusRestorer da grade desvia a entrada para o último card que teve o foco, que não é o lembrado quando o jogo foi aberto por um
        // painel. Com o foco já dentro da grade, o segundo pedido chega ao card certo.
        androidx.compose.runtime.withFrameNanos { }
        runCatching { fr.requestFocus() }
    }
    // Lido na composição, antes de o card sair da grade.
    val had = remember(keys) { hasFocus[0] }
    LaunchedEffect(keys) {
        if (!GridFocusRules.lost(had, FocusMemory.get(screen), keys)) return@LaunchedEffect
        if (keys.isEmpty()) { delay(100); runCatching { fallback?.requestFocus() } }
        else { state.scrollToItem(maxOf(keys.indexOf(key), 0)); delay(100); runCatching { fr.requestFocus() } }
    }
    return GridRestore(key, fr, grid)
}

/** Faixa "‹ Voltar" das páginas. Com [focus], pega o foco ao abrir: sem isso o controle fica preso na barra lateral e não alcança o conteúdo. */
@Composable
fun BackBar(onBack: () -> Unit, focus: Boolean = true) {
    val fr = remember { FocusRequester() }
    if (focus) LaunchedEffect(Unit) { runCatching { fr.requestFocus() } }
    Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 4.dp)) { TextButton(onBack, Modifier.focusRequester(fr).focusMargin()) { Text("‹ Voltar") } }
}

/**
 * Campo de texto no controle: o foco por D-pad/teclado não abre o teclado na tela sozinho (ele escondia a página); A/OK/Enter abrem. Toque abre como sempre.
 */
@OptIn(androidx.compose.ui.ExperimentalComposeUiApi::class)
fun Modifier.tecladoSoNoConfirmar(vertical: Boolean = true): Modifier = composed {
    val fm = androidx.compose.ui.platform.LocalFocusManager.current
    val kb = androidx.compose.ui.platform.LocalSoftwareKeyboardController.current
    val modo = androidx.compose.ui.platform.LocalInputModeManager.current
    this.onFocusChanged { if (it.isFocused && modo.inputMode == androidx.compose.ui.input.InputMode.Keyboard) kb?.hide() }
        .onPreviewKeyEvent { e ->
        if (vertical && e.type == KeyEventType.KeyDown && (e.key == Key.DirectionDown || e.key == Key.DirectionUp)) {
            fm.moveFocus(if (e.key == Key.DirectionDown) androidx.compose.ui.focus.FocusDirection.Down else androidx.compose.ui.focus.FocusDirection.Up); true
        } else if (e.type == KeyEventType.KeyUp && (e.key == Key.ButtonA || e.key == Key.DirectionCenter || e.key == Key.Enter)) { kb?.show(); false } else false }
}
