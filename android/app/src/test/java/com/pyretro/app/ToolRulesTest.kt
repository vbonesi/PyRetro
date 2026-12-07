package com.pyretro.app

import org.junit.Assert.*
import org.junit.Test

class ToolRulesTest {
    @Test fun paginaOsItensSemPassarDoFim() {
        val itens = (1..30).toList()
        assertEquals((1..12).toList() to 3, ToolRules.pageOf(itens, 0, 12))
        assertEquals((25..30).toList() to 3, ToolRules.pageOf(itens, 2, 12))
        assertEquals((25..30).toList() to 3, ToolRules.pageOf(itens, 9, 12))   // página além do fim cai na última
        assertEquals(emptyList<Int>() to 1, ToolRules.pageOf(emptyList<Int>(), 0, 12))
    }
    @Test fun falhaDeRedeVirameAvisoDeOffline() {
        assertTrue(ToolRules.failureText(RuntimeException("x", java.net.UnknownHostException("h"))).startsWith("Sem conexão"))
        assertEquals("erro claro", ToolRules.failureText(IllegalStateException("erro claro")))
        assertEquals("Não foi possível concluir.", ToolRules.failureText(RuntimeException()))
    }
    @Test fun aplicativosEFiltrosDasFerramentas() {
        assertEquals(5, ToolRules.EMULATOR_APPS.size)
        assertTrue(ToolRules.EMULATOR_APPS.all { it.second.isNotEmpty() })
        assertEquals("Finalizados removíveis", ToolRules.SPACE_FILTERS.last())
    }
}
