package com.pyretro.app

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Test
import java.io.File

/** Mesmos casos de tests/test_sistemas.py e do teste JS (tests/fixtures/sistemas_casos.json). */
class SistemasRulesTest {
    private val casos = JSONObject(File("../../tests/fixtures/sistemas_casos.json").readText())
    private fun set(o: JSONObject, k: String) = o.optJSONArray(k)?.let { a -> (0 until a.length()).map { a.getString(it) }.toSet() } ?: emptySet()
    private val itens = casos.getJSONArray("itens").let { a -> (0 until a.length()).map { i ->
        val c = a.getJSONObject(i)
        LibEntry(c.getString("id"), c.getString("id"), consoles = set(c, "consoles"), fontes = set(c, "fontes"), lojasPc = set(c, "lojas_pc"),
            started = c.optBoolean("iniciado"), finished = c.optBoolean("finalizado"), posse = if (c.optBoolean("desejo")) "quero" else "tenho")
    } }

    @Test fun casosCompartilhados() {
        val esperado = casos.getJSONObject("esperado")
        for (code in esperado.keys()) {
            val ids = esperado.getJSONArray(code).let { a -> (0 until a.length()).map { a.getString(it) } }
            assertEquals(code, ids, SistemasRules.doSistema(itens, code).map { it.key })
        }
    }
    @Test fun retroSemJogoSome() {
        val grupos = SistemasRules.cartoes(itens).toMap()
        assertEquals(listOf("SFC" to 1, "SMS" to 1, "N64" to 1, "PS2" to 1, "xbox360" to 1), grupos.getValue("Retrô").map { it.first.code to it.second })
        assertEquals(listOf("switch", "ps4", "xbox", "steam", "pc", "switch2", "celular"), grupos.getValue("Modernos").map { it.first.code })
    }
    private fun lista(a: org.json.JSONArray) = (0 until a.length()).map { a.getString(it) }
    /** 11/12/2026: "joguei em" e a compra no celular entram nos consoles do card como em core/consoles.de_card. */
    @Test fun consolesCompartilhados() {
        val casosC = casos.getJSONArray("consoles")
        for (i in 0 until casosC.length()) {
            val c = casosC.getJSONObject(i)
            assertEquals(c.getString("caso"), lista(c.getJSONArray("esperado")), OndeRoda.consoles(c.optString("code"), c.getJSONObject("tracking"), c.optString("plataforma")).toList())
        }
    }
    @Test fun rotulosEViasDoJogueiEm() {
        assertEquals(lista(casos.getJSONArray("vias")), OndeRoda.VIAS.keys.toList())
        val j = casos.getJSONArray("joguei")
        for (i in 0 until j.length()) assertEquals(j.getJSONObject(i).getString("rotulo"), OndeRoda.rotuloJoguei(j.getJSONObject(i).getJSONObject("entrada")))
    }
    @Test fun posseCompartilhada() {
        val p = casos.getJSONArray("posse")
        for (i in 0 until p.length()) {
            val c = p.getJSONObject(i); val t = c.getJSONObject("tracking")
            assertEquals(c.getString("caso"), c.getString("estado"), OndeRoda.estadoRegra(t))
            assertEquals(c.getString("caso"), lista(c.getJSONArray("tenho_em")).toSet(), OndeRoda.tenhoEm(t))
        }
        assertEquals(listOf("Celular"), OndeRoda.rotulos(setOf("celular")))
    }
    @Test fun chipEFiltroJoguei() {
        val fifa = LibEntry("a", "FIFA 14", consoles = setOf("xbox360"), finished = true, posse = "joguei", jogueiEm = setOf("xbox360"))
        val plague = LibEntry("b", "Plague", consoles = setOf("xbox", "pc"), posse = "tenho", tenhoEm = setOf("pc"), jogueiEm = setOf("xbox"))
        val antigo = LibEntry("c", "Antigo", finished = true, posse = "joguei")
        val zelda = LibEntry("d", "Zelda", consoles = setOf("switch"), posse = "tenho", tenhoEm = setOf("switch"))
        val todos = listOf(fifa, plague, antigo, zelda)
        assertEquals(listOf("a", "b", "c"), FiltroRules.aplicar(todos, Filtro(situacao = setOf("joguei"))).map { it.key })
        assertEquals(listOf("b"), FiltroRules.aplicar(todos, Filtro(onde = setOf("xbox"), situacao = setOf("joguei"))).map { it.key })
        assertEquals(listOf("b", "d"), FiltroRules.aplicar(todos, Filtro(situacao = setOf("tenho"))).map { it.key })
        assertEquals(listOf("a", "b", "c"), todos.filter { SistemaChips.casa(it, "joguei") }.map { it.key })
        assertEquals(listOf("b", "d"), todos.filter { SistemaChips.casa(it, "tenho") }.map { it.key })
    }
    @Test fun valorDesconhecidoNaoQuebra() {
        val t = JSONObject("""{"fontes":["celular","loja:futura"],"jogar":{"estado":"tenho","plataforma":"marte"},"joguei_em":[{"plataforma":"dreamcast","via":"futura"},{"via":null},"x"]}""")
        assertEquals("tenho", OndeRoda.estadoRegra(t))
        assertEquals(setOf("celular"), OndeRoda.tenhoEm(t))
        assertEquals(listOf("dreamcast"), OndeRoda.jogueiLabels(t))
        assertEquals(listOf("celular"), OndeRoda.consoles("", t).toList())
    }
}
