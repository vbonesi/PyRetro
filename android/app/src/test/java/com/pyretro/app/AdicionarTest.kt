package com.pyretro.app

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test

class AdicionarTest {
    @Test fun validaOFormulario() {
        assertNotNull(AdicionarRules.erro("a", "switch", "", "tenho"))
        assertNotNull(AdicionarRules.erro("Hades", "", "", "tenho"))
        assertNotNull(AdicionarRules.erro("Hades", "pc", "", "tenho"))            // PC exige loja
        assertNull(AdicionarRules.erro("Hades", "pc", "Steam", "quero"))
        assertNotNull(AdicionarRules.erro("Zelda", "SFC", "", "quero"))            // retrô só tenho/joguei
        assertNull(AdicionarRules.erro("Zelda", "SFC", "", "joguei"))
        assertEquals("tenho", AdicionarRules.corrigeSituacao("GBA", "quero"))
        assertEquals("quero", AdicionarRules.corrigeSituacao("ps4", "quero"))
    }
    @Test fun corpoDasRotas() {
        val b = AdicionarRules.corpo("  Hades ", "pc", "GOG", "tenho")
        assertEquals("Hades", b.getString("nome")); assertEquals("GOG", b.getString("loja"))
        assertFalse(AdicionarRules.corpo("Hades", "switch", "Steam", "quero").has("loja"))
        val a = AdicionarRules.corpoAplicar(b, 42, "atualizar", "id1")
        assertEquals(42L, a.getLong("igdb_id")); assertEquals("id1", a.getString("alvo_id")); assertFalse(b.has("modo"))
        assertFalse(AdicionarRules.corpoAplicar(b, 42, "criar", "id1").has("alvo_id"))
    }
    @Test fun leCandidatosEPrevia() {
        val c = AdicionarRules.candidatos(JSONObject("""{"ok":true,"candidatos":[{"igdb_id":7,"nome":"Hades","ano":2020,"plataformas":["Switch","PC"],"capa":"//images.igdb.com/a.jpg"},{"igdb_id":8,"nome":"X","ano":null,"plataformas":[],"capa":"http://x"}]}"""))
        assertEquals(2, c.size); assertEquals("2020", c[0].ano); assertEquals("https://images.igdb.com/a.jpg", c[0].capa); assertEquals("", c[1].ano); assertEquals("", c[1].capa)
        val p = AdicionarRules.previa(JSONObject("""{"nome":"Hades","plataforma":"Switch","situacao":"tenho","campos":{"genero":"Ação","desenvolvedora":null,"sinopse":"texto","sinopse_lingua":"en"},
            "capa_url":"https://c/x.jpg","onde":{"plataformas":{"switch":{"existe":true,"gb":25,"edicao":"x"},"ps4":{"existe":false,"gb":null},"pc":{"existe":true,"gb":8.5}}},"duplicata":{"mesmo":null,"relacionados":[{"id":"r1","nome":"Hades II","relacao":"sequência"}]},"faltando":["lancamento","sinopse_pt"]}"""))
        assertEquals(mapOf("genero" to "Ação", "sinopse" to "texto"), p.campos); assertEquals("en", p.sinopseLingua)
        assertEquals(listOf("Switch ~25 GB", "PC ~8.5 GB"), p.onde); assertNull(p.mesmo); assertEquals("r1", p.relacionados.single().id)
        assertEquals("lançamento, sinopse em português", AdicionarRules.faltando(p.faltando))
        assertEquals(listOf("criar", "unir"), AdicionarRules.modos(p))
        assertEquals(listOf("atualizar"), AdicionarRules.modos(p.copy(mesmo = Parente("m", "Hades", "Switch"))))
        assertEquals(listOf("criar"), AdicionarRules.modos(p.copy(relacionados = emptyList())))
    }
    @Test fun leOResultado() {
        val r = AdicionarRules.resultado(JSONObject("""{"id":"i","nome":"Hades","criado":true,"faltando":["capa"],"unidos":2,"jogar":"tenho"}"""))
        assertTrue(r.criado); assertEquals(2, r.unidos); assertEquals(listOf("capa"), r.faltando)
    }
}
