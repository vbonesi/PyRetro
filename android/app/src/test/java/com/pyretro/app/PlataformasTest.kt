package com.pyretro.app

import org.junit.Assert.*
import org.junit.Test

/** Espelha tests de core/plataformas.py, core/consoles.py e core/edicoes.py (revisão r3, B8). */
class PlataformasTest {
    @Test fun `chave de loja tira acento, marca e pontuacao`() {
        assertEquals("sony playstation", Plataformas.palavras("Sony - PlayStation"))
        assertEquals("the sims 4", Plataformas.palavras("The Sims™ 4"))
        assertEquals("nintendo nintendo ds", Plataformas.palavras("Nintendo - Nintendo DS"))
    }
    @Test fun `textos curtos de PlayStation e 3DS dao o sistema`() {
        for (t in listOf("PS1", "PSX", "psone", "PlayStation 1", "PlayStation", "Sony - PlayStation")) assertEquals(t, "PS", Plataformas.codigo(t))
        assertEquals("PS2", Plataformas.codigo("PS2")); assertEquals("PS2", Plataformas.codigo("PlayStation 2"))
        assertEquals("3DS", Plataformas.codigo("3DS")); assertEquals("3DS", Plataformas.codigo("Nintendo - 3DS"))
        assertEquals("PSP", Plataformas.codigo("PlayStation Portable"))
        assertEquals("FC", Plataformas.codigo("Famicom")); assertEquals("FC", Plataformas.codigo("NES"))
        assertEquals("NSW2", Plataformas.codigo("Switch 2"))
        assertNull(Plataformas.codigo("PlayStation 4")); assertNull(Plataformas.codigo(null)); assertNull(Plataformas.codigo(""))
    }
    @Test fun `sistema da plataforma so PS1, PS2 e PSP`() {
        assertEquals("PS", OndeRoda.sistemaDaPlataforma("PS1"))
        assertEquals("PS2", OndeRoda.sistemaDaPlataforma("PS2"))
        assertEquals("PSP", OndeRoda.sistemaDaPlataforma("PSP"))
        // DS, 3DS, GameCube e Wii saíram em 22/12/2026: o texto ainda é reconhecido por Plataformas, mas não vira console
        assertNull(OndeRoda.sistemaDaPlataforma("3DS")); assertNull(OndeRoda.sistemaDaPlataforma("Game Cube")); assertNull(OndeRoda.sistemaDaPlataforma("Nintendo DS"))
        assertNull(OndeRoda.sistemaDaPlataforma("Famicom"))     // retrô não é "entre gerações"
        assertNull(OndeRoda.sistemaDaPlataforma("Switch 2"))
    }
    @Test fun `plataforma retro de entrada de colecao`() {
        assertEquals("FC", Edicoes.codigoDaPlataforma("Famicom"))
        assertEquals("GBC", Edicoes.codigoDaPlataforma("Game Boy Color"))
        assertEquals("PCE", Edicoes.codigoDaPlataforma("TurboGrafx-16"))
        assertEquals("N64", Edicoes.codigoDaPlataforma("N64"))
        assertNull(Edicoes.codigoDaPlataforma("PS1"))
        assertNull(Edicoes.codigoDaPlataforma("Switch 2"))
    }
    @Test fun `tabela igual a do Python`() {
        // 55 textos em core/plataformas.TEXTO_CODIGO
        assertEquals(55, Plataformas.textos.size)
    }
}

class OptionsFocusTest {
    private val todas = listOf("adicionar", "space", "trash", "sync-files", "pending")
    @Test fun `volta ao botao que abriu`() = assertEquals("trash", OptionsFocus.alvo(todas, todas, "trash"))
    @Test fun `lixeira some e o foco vai ao botao que ocupa o lugar`() {
        assertEquals("sync-files", OptionsFocus.alvo(todas, todas - "trash", "trash"))
    }
    @Test fun `sem seguinte cai no anterior e id desconhecido nao tem alvo`() {
        assertEquals("sync-files", OptionsFocus.alvo(todas, todas - "pending", "pending"))
        assertNull(OptionsFocus.alvo(todas, todas, "inexistente"))
    }
}
