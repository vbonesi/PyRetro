package com.pyretro.app

/** Destinos da casca (R7, iguais ao modo TV): Sistemas, Buscar, Sortear, Adicionar e Mais; [icon] é o traço desenhado em StrokeIcon. */
enum class Destination(val label: String, val icon: String) {
    SISTEMAS("Sistemas", "sistemas"),
    BUSCAR("Buscar", "buscar"),
    SORTEAR("Sortear", "sortear"),
    ADICIONAR("Adicionar", "adicionar"),
    MAIS("Mais", "mais");
    companion object { val INICIO = SISTEMAS }
}

enum class NavLayout { BOTTOM_BAR, RAIL }

/** Retrato: barra embaixo; paisagem: coluna ao lado (R7, mesmo com controle ligado). */
@Suppress("UNUSED_PARAMETER")
fun navLayout(landscape: Boolean, gamepad: Boolean = false) = if (landscape) NavLayout.RAIL else NavLayout.BOTTOM_BAR

/** Pilha de navegação: o início fica sempre na base; escolher outro destino empilha sobre ele e voltar chega ao início. */
class NavStack(private val start: Destination = Destination.INICIO) {
    private val stack = mutableListOf(start)
    val current get() = stack.last()
    val canGoBack get() = stack.size > 1
    fun select(destination: Destination) {
        stack.clear(); stack.add(start); if (destination != start) stack.add(destination)
    }
    fun back(): Boolean { if (!canGoBack) return false; stack.removeAt(stack.lastIndex); return true }
}

/** Páginas sobrepostas ao destino atual (Situação, opções, ficha, desejo e Ferramentas). */
data class Overlays(val page: Boolean = false, val options: Boolean = false, val wish: Boolean = false, val status: Boolean = false, val open: Boolean = false) {
    val any get() = page || options || wish || status || open
    /** Tocar num destino (barra inferior, lateral ou controle) fecha tudo o que está por cima e vai ao destino. */
    fun afterSelect() = Overlays()
    /** Voltar fecha só a camada de cima, na ordem em que a casca as empilha. */
    fun afterBack() = when { page -> copy(page = false); options -> copy(options = false); wish -> copy(wish = false); status -> copy(status = false); open -> copy(open = false); else -> this }
}
