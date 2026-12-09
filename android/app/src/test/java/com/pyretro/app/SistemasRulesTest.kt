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
        assertEquals(listOf("SFC" to 1, "N64" to 1, "PS2" to 1), grupos.getValue("Retrô").map { it.first.code to it.second })
        assertEquals(6, grupos.getValue("Modernos").size)
    }
}
