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

    private val prefixo="PPSSPP/SAVEDATA/"
    @Test fun ladosCompartilhadosComOPc() {
        val casos=JSONArray(File("../../tests/fixtures/saves_lados_casos.json").readText())
        fun mapa(o:JSONObject)=o.keys().asSequence().associateWith { o.getString(it) }
        fun lista(a:JSONArray)=(0 until a.length()).map { a.getString(it) }
        for(n in 0 until casos.length()) {
            val caso=casos.getJSONObject(n);val linhas=caso.getJSONArray("itens")
            val itens=(0 until linhas.length()).map { k -> linhas.getJSONObject(k).let { i ->
                val heads=i.getJSONObject("heads");val at=i.getJSONObject("at")
                CloudItem(i.getString("path"),i.getString("action"),if(i.isNull("local"))null else i.getString("local"),null,heads.keys().asSequence().associateWith { lista(heads.getJSONArray(it)) },emptySet(),at.keys().asSequence().associateWith { at.getLong(it) }) } }
            val lados=caso.getJSONArray("lados")
            assertEquals(caso.getString("nome"),(0 until lados.length()).map { k -> lados.getJSONObject(k).let { SavesConjunto.Lado(lista(it.getJSONArray("devices")),it.getLong("at"),mapa(it.getJSONObject("versoes"))) } },SavesConjunto.lados(itens))
            val curtos=itens.map { it.copy(path=it.path.removePrefix(prefixo)) }
            assertEquals(caso.getString("nome"),lista(caso.getJSONArray("andam")).map { it.removePrefix(prefixo) },SavesConjunto.segurar("psp-saves",curtos).map { it.path })
        }
    }

    private val nuvem=MemoryCloudStorage();private var hora=1000L
    private val pc=MemoryLocal();private val cel=MemoryLocal()
    private val a=CloudSavesEngine(nuvem,"pc",pc,now={ hora++ });private val b=CloudSavesEngine(nuvem,"celular",cel,now={ hora++ })
    private val p="ULUS12345SAVE"
    private fun grava(onde:MemoryLocal,vararg arquivos:Pair<String,String>)=arquivos.forEach { (nome,texto) -> onde.put("$p/$nome",texto) }
    private fun textos(onde:MemoryLocal)=onde.files.mapKeys { it.key.substringAfter('/') }.mapValues { String(it.value) }.toSortedMap()
    private fun emDia() {
        listOf(b,a,b).forEach { e -> assertEquals(true,e.apply().all { it.ok }) }
        assertEquals(emptyList<CloudItem>(),a.plan()+b.plan());assertEquals(textos(pc),textos(cel))
    }
    /** O PC mudou três arquivos e enviou; o celular mudou dois. */
    private fun conflito() {
        grava(pc,"DATA" to "d1","SFO" to "s1","PIC" to "p1","ICON" to "i");a.apply();b.apply()
        grava(pc,"DATA" to "dp","SFO" to "sp","PIC" to "pp");a.apply();grava(cel,"DATA" to "dc","SFO" to "sc")
    }

    @Test fun conflitoFicaComAPastaDesteAparelho() {
        conflito();b.resolveFolder(p,null);emDia();assertEquals(mapOf("DATA" to "dc","ICON" to "i","PIC" to "p1","SFO" to "sc"),textos(cel).toMap())
    }
    @Test fun conflitoUsaAPastaDaNuvemEGuardaADaqui() {
        conflito();b.resolveFolder(p,SavesConjunto.lados(b.plan(true)).single().versoes);emDia()
        assertEquals(mapOf("DATA" to "dp","ICON" to "i","PIC" to "pp","SFO" to "sp"),textos(cel).toMap())
        assertEquals(setOf("dc","sc","p1"),cel.history.map { String(it.second) }.toSet())
    }
    @Test fun duasVersoesNaNuvemPastaEArquivo() {
        for(modo in listOf("pasta-local","pasta-nuvem","arquivo-local","arquivo-nuvem")) {
            nuvem.files.clear();pc.files.clear();cel.files.clear();a.baseline.clear();b.baseline.clear()
            grava(pc,"DATA" to "d1");a.apply();b.apply();grava(pc,"DATA" to "dp");grava(cel,"DATA" to "dc")
            val doPc=a.plan();val doCel=b.plan();a.apply(doPc);b.apply(doCel) // os dois compararam antes de qualquer um enviar
            assertEquals(modo,"conflict",b.plan().single().action)
            val doOutro=CloudRules.sha256("dp".toByteArray())
            when(modo) {
                "pasta-local" -> b.resolveFolder(p,null)
                "pasta-nuvem" -> b.resolveFolder(p,SavesConjunto.lados(b.plan(true)).single().versoes)
                "arquivo-local" -> b.resolve("$p/DATA","local")
                else -> b.resolve("$p/DATA","remote",doOutro)
            }
            emDia();assertEquals(modo,if(modo.endsWith("local"))"dc" else "dp",textos(cel)["DATA"])
        }
    }
    @Test fun quedaDeRedeNaoMudaNada() {
        conflito();val lado=SavesConjunto.lados(b.plan(true)).single();val antes=textos(cel);val sfo=lado.versoes.getValue("$p/SFO")
        val caindo=object:CloudStorage by nuvem { override fun getTo(path:String,target:File) { if(path.endsWith(sfo))error("sem rede");nuvem.getTo(path,target) } }
        val motor=CloudSavesEngine(caindo,"celular",cel,b.baseline,now={ hora++ })
        assertEquals(true,runCatching { motor.resolveFolder(p,lado.versoes) }.isFailure);assertEquals(antes,textos(cel))
        assertEquals(true,runCatching { b.resolveFolder(p,lado.versoes-"$p/SFO") }.isFailure);assertEquals(antes,textos(cel))
    }
}
