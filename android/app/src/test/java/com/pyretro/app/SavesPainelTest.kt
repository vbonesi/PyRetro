package com.pyretro.app

import org.junit.Assert.*
import org.junit.Test

class SavesPainelTest {
    private fun arq(group:String,path:String,action:String,local:String?="x")=SavesPainel.Arquivo(group,CloudItem(path,action,local,null,emptyMap()))

    @Test fun saveEEstadosDoMesmoJogoFicamJuntosComAPiorSituacao() {
        val jogos=SavesPainel.jogos(listOf(arq("retro-saves","SFC/Super Mario Bros. 3.srm","same"),arq("retro-states","SFC/Super Mario Bros. 3.state.auto","push"),
            arq("retro-states","SFC/Super Mario Bros. 3.state2.png","same"),arq("retro-saves","ARCADE/fbneo/kof97.fs","same"),arq("retro-saves","GB/Super Mario Bros. 3.srm","conflict")),mapOf("ARCADE:kof97" to "The King of Fighters '97"))
        assertEquals(listOf("GB:Super Mario Bros. 3","SFC:Super Mario Bros. 3","ARCADE:kof97"),jogos.map { it.chave })
        assertEquals(listOf("conflict","push","same"),jogos.map { it.situacao });assertEquals(3,jogos[1].arquivos.size)
        assertEquals("The King of Fighters '97",jogos[2].nome);assertFalse(jogos[2].pendente);assertTrue(jogos[1].pendente)
    }

    @Test fun pspJuntaPeloIdDoTitulo() {
        val jogos=SavesPainel.jogos(listOf(arq("psp-saves","ULUS10041DATA00/PARAM.SFO","same"),arq("psp-states","ULUS10041_1.00_0.ppst","same")))
        assertEquals("PSP:ULUS10041",jogos.single().chave);assertEquals("PSP",jogos.single().code)
    }

    @Test fun saveSoltoNaRaizNaoEntraNoJogoDeUmSistema() {
        val jogos=SavesPainel.jogos(listOf(arq("retro-saves","Jogo.srm","same"),arq("retro-saves","MD/Jogo.srm","same")))
        assertEquals(setOf("",  "MD"),jogos.map { it.code }.toSet())
    }

    @Test fun pastaQueNaoEDeSistemaFicaNumGrupoSo() {
        val jogos=SavesPainel.jogos(listOf(arq("retro-saves","Backup/A.srm","same"),arq("retro-states","Backup/B.state","push"),arq("retro-saves","SFC/A.srm","same")))
        assertEquals(listOf("outros:Backup","SFC:A"),jogos.map { it.chave });assertTrue(jogos[0].outros);assertFalse(jogos[1].outros)
    }

    @Test fun textos() {
        assertEquals("Estado automático",SavesPainel.tipo("retro-states","SFC/A.state.auto"));assertEquals("Estado 0",SavesPainel.tipo("retro-states","SFC/A.state"))
        assertEquals("Estado 3 · imagem",SavesPainel.tipo("retro-states","SFC/A.state3.png"));assertEquals("Save · A.srm",SavesPainel.tipo("retro-saves","SFC/A.srm"))
        assertEquals("Só na nuvem",SavesPainel.situacao(arq("retro-saves","a.srm","pull",null).item));assertEquals("Versão nova na nuvem",SavesPainel.situacao(arq("retro-saves","a.srm","pull").item))
        assertEquals("este celular",SavesPainel.aparelho("android-1","android-1"));assertEquals("outro celular",SavesPainel.aparelho("android-2","android-1"))
    }
}
