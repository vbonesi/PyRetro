package com.pyretro.app
import org.junit.Assert.*
import org.junit.Test
import java.io.File
import java.nio.file.Files

class CloudSaudeTest {
    private fun resumo(texto:String="1 cartão sem a ROM",versao:Int=1)="""{"versao":$versao,"quando":1798000000.5,"selos":{"FC":{"estado":"ok","texto":"ROMs sem problema","secoes":[]},
        "GBA":{"estado":"atencao","texto":"$texto","secoes":[{"id":"sem_rom","titulo":"Cartões sem a ROM no Drive","fazer":"Reponha a ROM.","itens":[{"code":"GBA","nome":"Aladdin","detalhe":""}]}]}}}"""
    private fun arquivo()=File(Files.createTempDirectory("saude").toFile(),"saude.json")

    @Test fun leSelosEData() {
        val s=CloudSaude.ler(resumo())!!
        assertEquals(1798000000500L,s.quando)
        assertFalse(s.selos.getValue("FC").pendente);assertEquals("✓",s.selos.getValue("FC").marca)
        val g=s.selos.getValue("GBA");assertTrue(g.pendente);assertEquals("!",g.marca)
        assertEquals("Aladdin",g.secoes.single().itens.single().nome)
        assertEquals(0L,CloudSaude.ler("""{"versao":1,"quando":null,"selos":{}}""")!!.quando)
    }
    @Test fun ilegivelOuMaisNovoNaoTrocaOQueJaTem() {
        val nuvem=MemoryCloudStorage();val f=arquivo()
        nuvem.put(CloudSaude.CAMINHO,resumo().toByteArray())
        assertTrue(CloudSaude.sincronizar(nuvem,f));assertFalse(CloudSaude.sincronizar(nuvem,f))
        for(ruim in listOf("{",resumo(versao=2))) { nuvem.put(CloudSaude.CAMINHO,ruim.toByteArray(),true);assertFalse(CloudSaude.sincronizar(nuvem,f)) }
        assertEquals("1 cartão sem a ROM",CloudSaude.guardada(f).selos.getValue("GBA").texto)
        nuvem.trash(CloudSaude.CAMINHO)
        assertTrue(CloudSaude.sincronizar(nuvem,f));assertTrue(CloudSaude.guardada(f).selos.isEmpty())
    }
    @Test fun achaOJogoPeloCartaoPeloArquivoENasRepetidas() {
        val games=listOf(Game("a","ka","Aladdin","",code="SFC"),Game("b","kb","Aladdin","",code="GBA"),Game("","kc","KOF '97","",code="ARCADE",romName="kof97.zip"))
        fun acha(code:String,nome:String)=CloudSaude.jogo(games,code,SaudeItem(nome,""))?.key
        assertEquals("kb",acha("GBA","Aladdin"));assertEquals("kb",acha("GBA","Outro.gba = Aladdin.gba"))
        assertEquals("kc",acha("ARCADE","kof97.zip"));assertNull(acha("GBA","Sumido"))
    }
}
