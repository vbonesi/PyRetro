package com.pyretro.app

import org.junit.Assert.*
import org.junit.Test

class FiltroTest {
    private val zelda = LibEntry("z", "Zelda", "Nintendo Switch", genre = "Aventura", consoles = setOf("switch", "pc"), tenhoEm = setOf("switch"), nota = 9.0, gb = 15.0, started = true)
    private val mario = LibEntry("m", "Super Mario World", "Super Nintendo", genre = "Plataforma", consoles = setOf("SFC"), aqui = true, retroRom = true)
    private val hades = LibEntry("h", "Hades", "PC", genre = "Ação", consoles = setOf("pc", "switch"), queroEm = setOf("switch", "pc"), tenhoEm = setOf("pc"), finished = true)
    private val fim = LibEntry("f", "Final Fantasy", "Switch", genre = "RPG", consoles = setOf("switch", "SFC"), queroEm = setOf("ps4"))
    private val todos = listOf(zelda, mario, hades, fim)

    @Test fun secoesCombinamPorEEOpcoesPorOu() {
        assertEquals(listOf("z", "h", "f"), FiltroRules.aplicar(todos, Filtro(onde = setOf("switch"))).map { it.key })
        assertEquals(listOf("z", "m", "h", "f"), FiltroRules.aplicar(todos, Filtro(onde = setOf("switch", "retro:SFC"))).map { it.key })
        assertEquals(listOf("z"), FiltroRules.aplicar(todos, Filtro(onde = setOf("switch"), situacao = setOf("jogando"))).map { it.key })
        assertEquals(listOf("m"), FiltroRules.aplicar(todos, Filtro(onde = setOf("aqui"))).map { it.key })
    }
    @Test fun tenhoEQueroValemNaPlataformaEscolhida() {
        assertEquals(listOf("z"), FiltroRules.aplicar(todos, Filtro(onde = setOf("switch"), situacao = setOf("tenho"))).map { it.key })   // Hades tem no PC, não no Switch
        assertEquals(listOf("h"), FiltroRules.aplicar(todos, Filtro(onde = setOf("switch"), situacao = setOf("quero"))).map { it.key })
        assertEquals(listOf("z", "m", "h"), FiltroRules.aplicar(todos, Filtro(situacao = setOf("tenho"))).map { it.key })               // sem plataforma: qualquer posse ou retrô com ROM
        assertEquals(listOf("h", "f"), FiltroRules.aplicar(todos, Filtro(situacao = setOf("quero"))).map { it.key })
    }
    @Test fun naoComeceiEFinalizado() {
        assertEquals(listOf("m", "f"), FiltroRules.aplicar(todos, Filtro(situacao = setOf("nao_comecei"))).map { it.key })
        assertEquals(listOf("h"), FiltroRules.aplicar(todos, Filtro(situacao = setOf("finalizado"))).map { it.key })
    }
    @Test fun generoETextoSemAcento() {
        assertEquals(listOf("h"), FiltroRules.aplicar(todos, Filtro(genero = setOf("Ação"))).map { it.key })
        assertEquals(listOf("m"), FiltroRules.aplicar(todos, Filtro(q = "MARIO")).map { it.key })
        assertEquals(listOf("h"), FiltroRules.aplicar(todos, Filtro(q = "hades", genero = setOf("Ação"))).map { it.key })
    }
    @Test fun contagemSoltaASecaoDaPropriaOpcao() {
        val c = FiltroRules.contagens(todos, Filtro(onde = setOf("switch"), situacao = setOf("jogando")))
        assertEquals(1, c.total)
        assertEquals(1, c.onde["switch"])            // a seção "onde" não restringe a si mesma; a situação (só Zelda joga) sim
        assertEquals(1, c.onde["pc"])                // Zelda é o único jogando que roda no PC
        assertFalse("retro:SFC" in c.onde)
        assertEquals(1, c.situacao["jogando"]); assertEquals(1, c.situacao["tenho"])     // Switch + tenho: Zelda
        assertEquals(mapOf("Aventura" to 1), c.genero)
    }
    @Test fun ordens() {
        assertEquals(listOf("f", "h", "m", "z"), FiltroRules.ordenar(todos, "nome"))
        assertEquals(listOf("z", "f", "h", "m"), FiltroRules.ordenar(todos, "nota"))
        assertEquals("z", FiltroRules.ordenar(todos, "tamanho").first())
    }
    @Test fun sortearFicaNoFiltroEPulaColecao() {
        val f = Filtro(onde = setOf("switch"))
        repeat(30) { assertTrue(FiltroRules.sortear(todos, f, rnd = java.util.Random(it.toLong())) in setOf("z", "h", "f")) }
        assertEquals("h", FiltroRules.sortear(todos, f, fora = setOf("z", "f")))
        assertNull(FiltroRules.sortear(todos, Filtro(onde = setOf("ps4"))))
    }
    @Test fun guardaERestauraEFichas() {
        val f = Filtro(onde = setOf("switch", "retro:GB"), situacao = setOf("tenho"), genero = setOf("RPG", "Ação"), q = "x", ordem = "nota", favoritos = true)
        assertEquals(f, Filtro.decodifica(f.codifica())); assertEquals(Filtro(), Filtro.decodifica("lixo"))
        assertEquals(listOf("onde" to "switch", "onde" to "retro:GB", "situacao" to "tenho", "genero" to "RPG", "genero" to "Ação", "favoritos" to "favoritos"), FiltroRules.fichas(f))
        assertEquals("Neste aparelho", FiltroRules.rotulo("onde", "aqui")); assertEquals("Game Boy", FiltroRules.rotulo("onde", "retro:GB"))
    }
    @Test fun atalhosEPassoDeSituacao() {
        assertEquals(setOf("aqui"), FiltroRules.ATALHOS.first { it.id == "aqui" }.filtro.onde)
        assertEquals(12, FiltroRules.ATALHOS.first { it.id == "retro" }.filtro.onde.size)
        assertTrue(FiltroRules.ATALHOS.first { it.id == "desejos" }.desejados)
        assertEquals(setOf("jogando"), FiltroRules.passoSituacao(emptySet(), 1)); assertEquals(setOf("finalizado"), FiltroRules.passoSituacao(emptySet(), -1))
    }
    @Test fun tenhoEQueroDoRegistro() {
        val t = org.json.JSONObject("""{"fontes":["steam","wishlist:switch","rom:SFC","heroic:gog"],"jogar":{"estado":"tenho","plataforma":"ps4"}}""")
        assertEquals(setOf("pc", "ps4"), OndeRoda.tenhoEm(t))
        val q = org.json.JSONObject("""{"jogar":{"estado":"quero","plataforma":"xbox"},"onde_roda":{"switch":{"existe":true,"gb":3}}}""")
        assertEquals(setOf("switch"), OndeRoda.queroEm(q)); assertEquals(3.0, OndeRoda.maiorGb(q), 0.0)
        assertEquals(setOf("xbox"), OndeRoda.queroEm(org.json.JSONObject("""{"jogar":{"estado":"quero","plataforma":"xbox"}}""")))
    }
}
