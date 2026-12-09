package com.pyretro.app

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test

class RecompRulesTest {
    private fun t(json: String) = JSONObject(json)

    @Test fun `le o port confirmado com pacote android`() {
        val p = RecompRules.port(t("""{"port_recomp":{"id":"minish","nome":"Minish Cap Recomp","linux":false,"android":true,"pacote":"com.mstan.minishcaprecomp"}}"""))!!
        assertEquals("Minish Cap Recomp", p.nome); assertTrue(p.android); assertEquals("com.mstan.minishcaprecomp", p.pacote)
        assertEquals(listOf("Port PC", "Port no celular"), RecompRules.selos(p))
    }

    @Test fun `sem pacote valido nao tem versao para o celular`() {
        val p = RecompRules.port(t("""{"port_recomp":{"id":"x","nome":"X","android":true,"pacote":"rm -rf"}}"""))!!
        assertFalse(p.android); assertNull(p.pacote); assertEquals(listOf("Port PC"), RecompRules.selos(p))
        assertTrue(RecompRules.linha(p).endsWith("só no PC"))
    }

    @Test fun `sem campo ou sem id nao ha port`() {
        assertNull(RecompRules.port(t("""{"port":true}""")))
        assertNull(RecompRules.port(t("""{"port_recomp":{"nome":"sem id"}}""")))
        assertNull(RecompRules.port(null))
    }

    @Test fun `lista do celular so com versao android`() {
        val a = Game("a", "a", "Zelda", "GBA", tracking = t("""{"port_recomp":{"id":"z","android":true,"pacote":"a.b"}}"""))
        val b = Game("b", "b", "Alundra", "PS", tracking = t("""{"port_recomp":{"id":"al","android":false}}"""))
        val c = Game("c", "c", "Golden Sun", "GBA", tracking = t("""{"port_recomp":{"id":"gs","android":true,"pacote":"io.github.x"}}"""))
        assertEquals(listOf("Golden Sun", "Zelda"), RecompRules.noCelular(listOf(a, b, c)).map { it.name })
    }

    @Test fun `passo do botao do port`() {
        assertEquals(RecompRules.Passo.INSTALAR, RecompRules.passo(false, true, false))
        assertEquals(RecompRules.Passo.BAIXAR_ROM, RecompRules.passo(true, true, false))
        assertEquals(RecompRules.Passo.JOGAR, RecompRules.passo(true, true, true))
        assertEquals(RecompRules.Passo.JOGAR, RecompRules.passo(true, false, false))
    }

    @Test fun `pasta da rom`() {
        assertEquals("ROM para o port: ROMs/GBA/Golden Sun.gba", RecompRules.rom(true, "primary:ROMs/GBA/Golden Sun.gba"))
        assertTrue(RecompRules.rom(false, null).startsWith("Baixe a ROM"))
    }
}
