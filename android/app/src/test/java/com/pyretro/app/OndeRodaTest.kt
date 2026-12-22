package com.pyretro.app

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test

class OndeRodaTest {
    private val tracking = JSONObject("""{"onde_roda":{"xbox":{"existe":true,"gb":60.0},"switch":{"existe":true,"gb":6},"ps4":{"existe":false},"switch2":{"existe":null}},
        "jogar":{"estado":"tenho","plataforma":"xbox","loja":null}}""")

    @Test fun `selos na ordem do modo TV com marca de posse`() {
        assertEquals(listOf("Switch", "✓ Xbox"), OndeRoda.selos(tracking))
        assertEquals("Switch ~6 GB · Xbox ~60 GB", OndeRoda.detalhe(tracking))
    }
    @Test fun `quero jogar sem plataforma e card sem dados`() {
        assertEquals(listOf("♡ Quero jogar"), OndeRoda.selos(JSONObject("""{"jogar":{"estado":"quero"}}""")))
        assertEquals(emptyList<String>(), OndeRoda.selos(JSONObject()))
    }
    @Test fun `baixam o retro e o PS1`() {
        assertEquals(OndeRoda.RETRO + "PS", OndeRoda.BAIXA)
        assertFalse(listOf("PSP", "PS2", "NSW", "").any(OndeRoda::baixa))
        assertTrue(listOf("FC", "SFC", "MD", "SMS", "GG", "GB", "GBC", "GBA", "N64", "PCE", "PCECD", "ARCADE").all(OndeRoda::retro))
        assertFalse(listOf("PS", "PSP", "PS2", "NSW", "").any(OndeRoda::retro))
    }
    @Test fun `grupos do Sortear`() {
        val g = OndeRoda.Grupo.values().associateBy { it.name }
        assertTrue(OndeRoda.noGrupo(g.getValue("RETRO"), "SFC", JSONObject()))
        assertFalse(OndeRoda.noGrupo(g.getValue("RETRO"), "PS", JSONObject()))
        val quero = JSONObject("""{"onde_roda":{"ps4":{"existe":true}},"jogar":{"estado":"quero"}}""")
        assertTrue(OndeRoda.noGrupo(g.getValue("QUERO"), "", quero)); assertFalse(OndeRoda.noGrupo(g.getValue("TENHO"), "", quero))
        assertTrue(OndeRoda.noGrupo(g.getValue("TENHO"), "", JSONObject("""{"jogar":{"estado":"tenho","plataforma":"pc"}}""")))
        assertFalse(OndeRoda.noGrupo(g.getValue("QUERO"), "", JSONObject("""{"onde_roda":{"xbox":{"existe":true}},"jogar":{"estado":"quero"}}""")))
    }
    @Test fun `grupo Entre geracoes pega PS1, PS2 e PSP pelo codigo ou pela fonte`() {
        val e = OndeRoda.Grupo.ENTRE
        for (c in listOf("PS", "PSP")) assertTrue(OndeRoda.noGrupo(e, c, JSONObject()))
        assertTrue(OndeRoda.noGrupo(e, "", JSONObject("""{"fontes":["rom:PS2"]}""")))
        // DS, 3DS, GameCube e Wii saíram do acervo em 22/12/2026
        for (c in listOf("NDS", "3DS", "NGC", "WII")) assertFalse(OndeRoda.noGrupo(e, "", JSONObject("""{"fontes":["rom:$c"]}""")))
        assertFalse(OndeRoda.noGrupo(e, "SFC", JSONObject("""{"fontes":["rom:SFC"]}""")))
        assertFalse(OndeRoda.noGrupo(e, "", JSONObject("""{"fontes":["wishlist:switch"]}""")))
        assertEquals(listOf("RETRO", "CELULAR", "ENTRE", "QUERO", "TENHO", "TODOS"), OndeRoda.Grupo.values().map { it.name })
    }

    @Test fun consolesDoCardSeguemOContratoDoServidor() {
        val ondeRoda = org.json.JSONObject("""{"switch":{"existe":true},"ps4":{"existe":true},"xbox":{"existe":false}}""")
        fun ed(nome: String, tipo: String, rom: Any?) = org.json.JSONObject().put("nome", nome).put("tipo", tipo).put("plataforma", "x").put("rom", rom ?: org.json.JSONObject.NULL)
        val colecao = org.json.JSONObject().put("onde_roda", ondeRoda).put("tipo_card", "colecao").put("fontes", org.json.JSONArray().put("rom:SFC").put("psn"))
            .put("edicoes", org.json.JSONArray().put(ed("Advance Wars", "item", "rom:GBA")).put(ed("FF VI", "versao", "rom:N64")).put(ed("Lunar", "item", "rom:PS")).put(ed("Sem rom", "item", null)))
        // GBA (item com rom), SFC (fonte rom:), switch e ps4 (onde_roda); a versão (N64) e o PS1 não contam
        assertEquals(setOf("switch", "ps4", "GBA", "SFC"), OndeRoda.consoles("", colecao))
        assertEquals(setOf("N64"), OndeRoda.consoles("N64", org.json.JSONObject()))
        val ds = org.json.JSONObject("""{"onde_roda":{"pc":{"existe":true},"switch":{"existe":true}}}""")
        assertEquals(setOf("pc", "switch", "PSP"), OndeRoda.consoles("PSP", ds))   // PS1, PS2 e PSP voltaram ao filtro em 06/12/2026
        assertEquals(setOf("pc", "switch"), OndeRoda.consoles("NDS", ds))   // o DS saiu em 22/12/2026
        assertEquals(setOf("pc", "switch"), OndeRoda.consoles("", ds))
        assertEquals(setOf("PS"), OndeRoda.consoles("PS", org.json.JSONObject()))
        assertEquals(setOf("PS2"), OndeRoda.consoles("", org.json.JSONObject(), "Sony - PlayStation 2"))   // Desejados sem código
    }
    @Test fun grupoCelularSoSorteiaOQueAbre() {
        val vazio = org.json.JSONObject()
        assertTrue(OndeRoda.noGrupo(OndeRoda.Grupo.CELULAR, "GBA", vazio, true))
        assertFalse(OndeRoda.noGrupo(OndeRoda.Grupo.CELULAR, "GBA", vazio, false))
        assertFalse(OndeRoda.noGrupo(OndeRoda.Grupo.CELULAR, "", vazio))
        assertFalse(OndeRoda.noGrupo(OndeRoda.Grupo.CELULAR, "PS", vazio, true))                    // PS1 nunca, mesmo com arquivo
        val posse = org.json.JSONObject().put("fontes", org.json.JSONArray().put("android"))
        assertTrue(OndeRoda.noGrupo(OndeRoda.Grupo.CELULAR, "", posse, false, "Android"))             // Android nativo com posse
        assertFalse(OndeRoda.noGrupo(OndeRoda.Grupo.CELULAR, "", org.json.JSONObject().put("fontes", org.json.JSONArray().put("wishlist:android")), false, "Android"))
        assertFalse(OndeRoda.noGrupo(OndeRoda.Grupo.CELULAR, "", posse.put("oculto", true), false, "Android"))
    }
    @Test fun filtroPorConsoleCombinaComOFiltroRapido() {
        val a = LibEntry("a", "Hades", consoles = setOf("switch", "pc"), started = true)
        val b = LibEntry("b", "Zelda", consoles = setOf("switch"))
        val c = LibEntry("c", "Tetris", consoles = setOf("GB"))
        val todos = listOf(a, b, c)
        assertEquals(listOf("a", "b"), LibraryRules.apply(todos, QuickFilter.TUDO, "switch"))
        assertEquals(listOf("a"), LibraryRules.apply(todos, QuickFilter.JOGANDO, "switch"))
        assertEquals(3, LibraryRules.apply(todos, QuickFilter.TUDO).size)
        assertEquals(mapOf("switch" to 2, "pc" to 1, "GB" to 1), LibraryRules.consoleCounts(todos, QuickFilter.TUDO))
        assertEquals(mapOf("switch" to 1, "pc" to 1), LibraryRules.consoleCounts(todos, QuickFilter.JOGANDO))
    }
    private fun t(json: String) = org.json.JSONObject(json)
    @Test fun `regra tenho x quero espelha o servidor`() {
        assertEquals("tenho", OndeRoda.posse(t("""{"fontes":["steam"]}""")))                       // loja oficial
        assertEquals("tenho", OndeRoda.posse(t("""{"fontes":["psn:fisico"]}""")))
        assertEquals("tenho", OndeRoda.posse(t("""{"fontes":["wishlist:switch","heroic:gog"]}""")))
        assertEquals("tenho", OndeRoda.posse(t("""{"fontes":["wishlist:psn","rom:PS2"]}""")))      // ROM
        assertEquals("tenho", OndeRoda.posse(t("""{"fontes":["wishlist:xbox"],"iniciado":true}""")))  // Jogando
        assertEquals("joguei", OndeRoda.posse(t("""{"fontes":["wishlist:xbox"],"iniciado":true,"finalizado":true}""")))
        assertEquals("quero", OndeRoda.posse(t("""{"fontes":["wishlist:switch"]}""")))
        assertEquals("quero", OndeRoda.posse(t("""{"fontes":[]}""")))                              // unificação sem fonte
        assertEquals("quero", OndeRoda.posse(t("""{"fontes":["wishlist:switch"],"jogar":{"estado":"tenho","plataforma":"switch"}}"""))) // sem exceção manual
        assertEquals("tenho", OndeRoda.posse(t("""{"fontes":["rom:SFC"]}"""), rom = true))          // retrô com ROM
        assertEquals("", OndeRoda.posse(t("""{"fontes":["rom:SFC"]}"""), rom = false))
    }
    @Test fun `quero segue o estado efetivo`() {
        assertEquals(setOf("switch"), OndeRoda.queroEm(t("""{"fontes":["wishlist:switch"],"jogar":{"estado":"tenho","plataforma":"switch"},"onde_roda":{"switch":{"existe":true}}}""")))
        assertEquals(emptySet<String>(), OndeRoda.queroEm(t("""{"fontes":["switch"],"jogar":{"estado":"quero"},"onde_roda":{"switch":{"existe":true}}}""")))
    }
    @Test fun `posse tenho vence quero e desejo e quero`() {
        assertEquals("Quero ♡", OndeRoda.seloPosse("quero"))
        assertEquals("Tenho", OndeRoda.seloPosse("tenho"))
    }
    @Test fun `finalizado sem posse nem ROM deixa de ser quero e vira joguei`() {
        fun t(j: String) = org.json.JSONObject(j)
        assertEquals("joguei", OndeRoda.posse(t("""{"fontes":["wishlist:xbox"],"finalizado":true}""")))
        assertEquals("joguei", OndeRoda.posse(t("""{"fontes":[],"iniciado":true,"finalizado":true}""")))
        assertEquals("Joguei ✓", OndeRoda.seloPosse("joguei"))
        // com posse em loja ou ROM continua tenho, mesmo finalizado
        assertEquals("tenho", OndeRoda.posse(t("""{"fontes":["steam"],"finalizado":true}""")))
        assertEquals("tenho", OndeRoda.posse(t("""{"fontes":["rom:PS2"],"finalizado":true}""")))
        // e não entra em Quero (filtro nem atalho "Da lista de desejos")
        assertEquals(emptySet<String>(), OndeRoda.queroEm(t("""{"fontes":["wishlist:xbox"],"finalizado":true,"jogar":{"estado":"quero"},"onde_roda":{"xbox":{"existe":true}}}""")))
        assertEquals("quero", OndeRoda.posse(t("""{"fontes":["wishlist:xbox"]}""")))
    }
}
