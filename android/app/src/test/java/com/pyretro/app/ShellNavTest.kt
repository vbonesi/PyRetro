package com.pyretro.app

import org.junit.Assert.*
import org.junit.Test

class ShellNavTest {
    @Test fun `voltar de qualquer destino chega ao inicio e so depois sai`() {
        val nav = NavStack()
        assertEquals(Destination.INICIO, nav.current); assertFalse(nav.back())
        nav.select(Destination.BUSCAR); nav.select(Destination.SORTEAR)
        assertEquals(Destination.SORTEAR, nav.current)
        assertTrue(nav.back()); assertEquals(Destination.INICIO, nav.current); assertFalse(nav.back())
    }
    @Test fun `escolher o inicio limpa a pilha`() {
        val nav = NavStack(); nav.select(Destination.MAIS); nav.select(Destination.INICIO)
        assertFalse(nav.canGoBack); assertEquals(Destination.INICIO, nav.current)
    }
    @Test fun `barra embaixo em retrato e coluna em paisagem`() {
        assertEquals(NavLayout.BOTTOM_BAR, navLayout(landscape = false, gamepad = false))
        assertEquals(NavLayout.RAIL, navLayout(landscape = true, gamepad = false))
        assertEquals(NavLayout.BOTTOM_BAR, navLayout(landscape = false, gamepad = true))
    }
    @Test fun `cinco destinos iguais ao modo TV`() {
        assertEquals(listOf("Sistemas", "Buscar", "Sortear", "Adicionar", "Mais"), Destination.values().map { it.label })
    }
    @Test fun `chips da grade do sistema`() {
        val e = LibEntry("k", "Jogo", posse = "quero", started = true)
        assertTrue(SistemaChips.casa(e, "quero")); assertTrue(SistemaChips.casa(e, "jogando")); assertFalse(SistemaChips.casa(e, "tenho"))
        assertEquals("todos", SistemaChips.passo("finalizado", 1)); assertEquals("finalizado", SistemaChips.passo("todos", -1))
    }
}

class OverlaysTest {
    @Test fun `tocar num destino com pagina aberta fecha tudo`() {
        val tudo = Overlays(page = true, options = true, wish = true, status = true, open = true)
        assertTrue(tudo.any)
        assertEquals(Overlays(), tudo.afterSelect())
        assertFalse(Overlays(status = true).afterSelect().any)
    }
    @Test fun `voltar fecha so a camada de cima`() {
        val o = Overlays(page = true, options = true, status = true)
        assertEquals(Overlays(options = true, status = true), o.afterBack())
        assertEquals(Overlays(status = true), o.afterBack().afterBack())
        assertEquals(Overlays(), o.afterBack().afterBack().afterBack())
    }
}
