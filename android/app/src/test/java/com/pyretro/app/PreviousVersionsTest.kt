package com.pyretro.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class PreviousVersionsTest {
    private fun version(ms:Long,name:String)=".pyretro-previous-$ms-00000000-0000-0000-0000-${"%012d".format(ms)}-$name"

    @Test fun ficamAsDezMaisRecentesDeCadaArquivo() {
        val saves=(1L..13L).map { version(it*1000,"Jogo.srm") }
        val others=(1L..12L).map { version(it*1000,"Outro.srm") }
        val names=saves+others+listOf("Jogo.srm",".pyretro-trash-x-Jogo.srm")
        assertEquals(saves.take(3),PreviousVersions.excess(names.shuffled(),"Jogo.srm"))
        assertEquals(others.take(2),PreviousVersions.excess(names,"Outro.srm"))
    }

    @Test fun ateDezNadaSai() {
        val names=(1L..10L).map { version(it,"a.lpl") }
        assertTrue(PreviousVersions.excess(names,"a.lpl").isEmpty())
    }

    @Test fun nomeParecidoNaoConta() {
        val names=(1L..12L).map { version(it,"Jogo.srm.bak") }+(1L..12L).map { version(it,"Meu Jogo.srm") }
        assertTrue(PreviousVersions.excess(names,"Jogo.srm").isEmpty())
    }

    @Test fun nomeGeradoEReconhecido() {
        val names=(1..11).map { PreviousVersions.name("x.state") }
        assertEquals(1,PreviousVersions.excess(names,"x.state").size)
    }

    @Test fun fixadaNaoContaNemSaiNaPoda() {
        val names=(1L..11L).map { version(it,"Jogo.srm") };val old=PreviousVersions.parse(names.first())!!
        val pinned=old.copy(pinned=true)
        assertEquals(old.id,pinned.id);assertEquals(pinned,PreviousVersions.parse(pinned.label))
        assertTrue(PreviousVersions.excess(names.drop(1)+pinned.label,"Jogo.srm").isEmpty())
        assertEquals(names.first(),PreviousVersions.parse(pinned.label)!!.copy(pinned=false).label)
        assertTrue(PreviousVersions.parse(PreviousVersions.pinnedName("a.state"))!!.pinned)
    }

    @Test fun fixadaNuncaESincronizada() {
        assertFalse(SyncRules.accepted("retro-saves","SFC/"+PreviousVersions.pinnedName("Jogo.srm")))
        assertFalse(SyncRules.accepted("retro-states","SFC/"+PreviousVersions.pinnedName("Jogo.state")))
        assertNull(PreviousVersions.parse("Jogo.srm"));assertNull(PreviousVersions.parse(".pyretro-trash-x-Jogo.srm"))
    }
}
