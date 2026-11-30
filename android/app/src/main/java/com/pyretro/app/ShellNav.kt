package com.pyretro.app

/** Destinos da casca em Compose. */
enum class Destination(val label: String, val symbol: String) {
    INICIO("Início", "🏠"),
    BIBLIOTECA("Biblioteca", "📚"),
    DESEJADOS("Desejados", "♡"),
    BUSCA("Busca", "🔍");
}

enum class NavLayout { BOTTOM_BAR, RAIL }

/** Barra lateral em paisagem ou com controle ligado; barra inferior em retrato com toque. */
fun navLayout(landscape: Boolean, gamepad: Boolean) = if (landscape || gamepad) NavLayout.RAIL else NavLayout.BOTTOM_BAR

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
