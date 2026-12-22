package com.pyretro.app

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import java.io.File

/** Mesmos casos de tests/test_saves_conjunto.py. */
class SavesConjuntoTest {
    @Test fun casosCompartilhadosComOPc() {
        val casos=JSONArray(File("../../tests/fixtures/saves_conjunto_casos.json").readText())
        for(i in 0 until casos.length()) {
            val caso=casos.getJSONObject(i);val entrada=caso.getJSONObject("arquivos")
            val saida=SavesConjunto.pontos(entrada.keys().asSequence().associateWith { nome ->
                val a=entrada.getJSONObject(nome);val v=a.getJSONArray("versoes")
                SavesConjunto.Historico(if(a.isNull("atual"))null else a.getLong("atual")*1000,(0 until v.length()).map { n -> v.getJSONArray(n).let { SavesConjunto.Versao(it.getString(0),it.getLong(1)*1000,it.getLong(2)*1000,it.getBoolean(3)) } })
            })
            val esperado=caso.getJSONArray("pontos");assertEquals(caso.getString("nome"),esperado.length(),saida.size)
            saida.forEachIndexed { n,p ->
                val e=esperado.getJSONObject(n);val arquivos=e.getJSONObject("arquivos");val incertos=e.getJSONArray("incertos")
                assertEquals(caso.getString("nome"),listOf(e.getString("id"),e.getLong("gravado")*1000,e.getBoolean("fixada")),listOf(p.id,p.gravado,p.fixada))
                assertEquals(caso.getString("nome"),arquivos.keys().asSequence().associateWith { if(arquivos.isNull(it))null else arquivos.getString(it) },p.linhas.associate { it.nome to it.versao })
                assertEquals(caso.getString("nome"),(0 until incertos.length()).map { incertos.getString(it) },p.linhas.filter { it.incerto }.map { it.nome })
            }
        }
    }

    @Test fun soSaveDePspEPasta() {
        assertEquals("ULUS12345SAVE",SavesConjunto.pasta("psp-saves","ULUS12345SAVE/DATA.BIN"))
        assertNull(SavesConjunto.pasta("psp-saves","ULUS12345SAVE/sub/x"));assertNull(SavesConjunto.pasta("psp-states","ULUS12345.ppst"));assertNull(SavesConjunto.pasta("retro-saves","SFC/A.srm"))
    }
}
