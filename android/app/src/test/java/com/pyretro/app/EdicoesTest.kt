package com.pyretro.app

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test

class EdicoesTest {
    private val colecao = JSONObject("""{"tipo_card":"colecao","ids_antigos":["old1","old2"],"edicoes":[
        {"id":"old1","nome":"Castlevania: Rondo of Blood","plataforma":"PC Engine CD","tipo":"item","rom":"rom:PCECD","progresso":{"finalizado":true,"nota":8.5}},
        {"id":null,"nome":"Castlevania: Symphony of the Night","plataforma":"PS1","tipo":"item","rom":null,"progresso":{}},
        {"id":"old2","nome":"Dracula X","plataforma":"PS4","tipo":"item","rom":"rom:PS","progresso":{"iniciado":true}}]}""")
    private val versao = JSONObject("""{"tipo_card":"versao","edicoes":[{"id":null,"nome":"Remaster","plataforma":"PS4","tipo":"atual","rom":null,"progresso":{}},
        {"id":"v","nome":"Original","plataforma":"PS2","tipo":"edicao","rom":"rom:PS2","progresso":{"platinado":true}}]}""")

    @Test fun `lista as entradas com plataforma e progresso`() {
        val l = Edicoes.lista(colecao)
        assertEquals(3, l.size)
        assertEquals("finalizado · nota 8,5", l[0].progresso); assertEquals("", l[1].progresso); assertEquals("iniciado", l[2].progresso)
        assertEquals("PC Engine CD", l[0].plataforma); assertNull(l[1].rom)
        assertEquals("platinado", Edicoes.lista(versao)[1].progresso)
    }
    @Test fun `colecao com ROM retro baixa pelo sistema retro`() {
        assertEquals("PCECD", Edicoes.codigoRetro(colecao))
        assertNull(Edicoes.codigoRetro(versao))                 // versão não vira retrô
        assertNull(Edicoes.codigoRetro(JSONObject("""{"tipo_card":"colecao","edicoes":[{"nome":"x","rom":"rom:PS"}]}""")))
        assertTrue(OndeRoda.noGrupo(OndeRoda.Grupo.RETRO, Edicoes.codigoRetro(colecao).orEmpty(), colecao))
    }
    @Test fun `ids antigos viram alias de chave`() {
        val g = Game("novo", "pc:novo", "Coleção", "PS4", tracking = colecao)
        assertEquals(mapOf("pc:old1" to "pc:novo", "pc:old2" to "pc:novo"), Edicoes.aliases(listOf(g, Game("", "x", "Sem id", "PS"))))
    }

    @Test fun colecaoAbreOJogoRetroDeDentro() {
        val card = Game("c", "pc:c", "Advance Wars 1+2 Re-Boot Camp", "Nintendo Switch")
        val aw = Game("", "drive:GBA:1", "Advance Wars", "Nintendo - Game Boy Advance", "GBA", "Advance Wars.gba", drive = true)
        val aw2 = Game("", "drive:GBA:2", "Advance Wars 2 - Black Hole Rising", "Nintendo - Game Boy Advance", "GBA", "x.gba", drive = true)
        val e = Edicao("Advance Wars 2 - Black Hole Rising", "Nintendo - Game Boy Advance", "colecao", "rom:GBA", "")
        assertEquals(aw2, Edicoes.jogoDaEdicao(listOf(card, aw, aw2), card, e))
        assertNull(Edicoes.jogoDaEdicao(listOf(card, aw, aw2), card, e.copy(rom = "rom:PS", plataforma = "PS1")))   // não retrô: nada a abrir (a plataforma da entrada é a do PS1)
        assertNull(Edicoes.jogoDaEdicao(listOf(card, aw), card, e))
    }

    private fun cartao(tipo: String, vararg e: Pair<String, String>): JSONObject = JSONObject().put("tipo_card", tipo).put("edicoes", org.json.JSONArray(e.map { (n, r) -> JSONObject().put("nome", n).put("rom", r) }))
    @Test fun jogoSoltoSabeQualCardOContem() {
        val colecao = Game("c", "pc:c", "Advance Wars 1+2 Re-Boot Camp", "Nintendo Switch", tracking = cartao("colecao", "Advance Wars" to "rom:GBA", "Advance Wars 2 - Black Hole Rising" to "rom:GBA"))
        val versao = Game("v", "pc:v", "Final Fantasy VI", "Nintendo Switch", tracking = cartao("versao", "Final Fantasy VI" to "rom:SFC"))
        val desejo = Game("w", "wish:w", "Castlevania Requiem", "PS4", tracking = cartao("colecao", "Castlevania: Rondo of Blood" to "rom:PCECD", "Castlevania: Symphony of the Night" to "psn"))
        val aw = Game("", "drive:GBA:1", "Advance Wars", "Game Boy Advance", "GBA", drive = true)
        val ff = Game("", "drive:SFC:2", "Final Fantasy VI", "Super Nintendo", "SFC", drive = true)
        val rondo = Game("", "drive:PCECD:3", "Castlevania - Rondo of Blood", "PC Engine CD", "PCECD", drive = true)
        val solto = Game("", "drive:GBA:4", "Outro Jogo", "Game Boy Advance", "GBA", drive = true)
        val pais = Edicoes.pais(listOf(colecao, versao, aw, ff, rondo, solto), listOf(desejo))
        assertEquals(colecao to true, pais["drive:GBA:1"]); assertEquals(versao to false, pais["drive:SFC:2"]); assertEquals(desejo to true, pais["drive:PCECD:3"])
        assertNull(pais["drive:GBA:4"]); assertEquals(3, pais.size)
        // ROM saiu do Drive (rom zerado) mas a plataforma original diz o sistema: continua dentro da versão.
        val moderno = Game("m", "pc:m", "Final Fantasy III", "Nintendo Switch", tracking = JSONObject().put("tipo_card", "versao").put("edicoes", org.json.JSONArray().put(JSONObject().put("nome", "Final Fantasy III").put("plataforma", "SNES").put("rom", JSONObject.NULL))))
        val ff3 = Game("", "drive:SFC:9", "Final Fantasy III", "Super Nintendo", "SFC", drive = true)
        assertEquals(moderno to false, Edicoes.pais(listOf(moderno, ff3), emptyList())["drive:SFC:9"])
    }

    @Test fun separarDevolveOCardComOProgressoDaEntrada() {
        val col = JSONObject("""{"id":"c","tipo_card":"colecao","nome":"Disney","ids_antigos":["a1","x"],"nomes_alt":["Aladdin","Outro"],"_play_sessions":{"pc:1":600,"pc:2":60},
            "edicoes":[{"id":"a1","nome":"Aladdin","plataforma":"NES","tipo":"item","rom":"rom:FC","progresso":{"finalizado":true,"iniciado":true},
              "registro":{"id":"a1","nome":"Aladdin","plataforma":"Nintendo - Nintendo Entertainment System","fontes":["rom:FC"],"nota":5,"finalizado":false,"_play_sessions":{"pc:1":600}}},
              {"id":null,"nome":"Final Cut","plataforma":"Mega Drive","tipo":"item","rom":null,"progresso":{},"registro":null}]}""")
        val l = Edicoes.lista(col)
        assertTrue(l[0].separavel); assertFalse(l[1].separavel)
        val (novo, card) = Edicoes.separar(col, "a1")
        assertEquals("a1", card.getString("id"))
        assertTrue(card.getBoolean("finalizado")); assertTrue(card.isNull("nota"))  // nota apagada na entrada não volta do registro
        assertEquals(1, novo.getJSONArray("edicoes").length())
        assertEquals("x", novo.getJSONArray("ids_antigos").getString(0)); assertEquals(1, novo.getJSONArray("ids_antigos").length())
        assertFalse(novo.getJSONObject("_play_sessions").has("pc:1")); assertTrue(novo.getJSONObject("_play_sessions").has("pc:2"))
        assertEquals(listOf("Outro"), (0 until novo.getJSONArray("nomes_alt").length()).map { novo.getJSONArray("nomes_alt").getString(it) })
        assertEquals(2, col.getJSONArray("edicoes").length())  // não mexe no original
        assertThrows(IllegalArgumentException::class.java) { Edicoes.separar(col, "nao-existe") }
        assertThrows(IllegalArgumentException::class.java) { Edicoes.separar(JSONObject().put("tipo_card", "versao"), "a1") }
    }
}
