package com.pyretro.app

import org.junit.Assert.*
import org.junit.Test

/** Mesmos casos de core/game_save_ids.matches: prefixo exato do serial, nada de extdata. */
class SaveIdRulesTest {
    private val id0="0".repeat(32);private val id1="1".repeat(32)
    @Test fun pspMatchesOnlyTheExactSerialPrefix() {
        assertTrue(SaveIdRules.matches("psp-saves","ULUS12345DATA00/DATA.BIN","ULUS12345"))
        assertTrue(SaveIdRules.matches("psp-states","ULUS12345_1.00_0.ppst","ULUS12345"))
        assertFalse(SaveIdRules.matches("psp-saves","ULUS12346DATA00/DATA.BIN","ULUS12345"))
        assertFalse(SaveIdRules.matches("psp-saves","ULES12345DATA00/DATA.BIN","ULUS12345"))
        assertFalse(SaveIdRules.matches("psp-saves","ULUS12345DATA00/DATA.BIN","ulus12345"))
    }
    @Test fun threeDsSaiu() {
        assertFalse(SaveIdRules.matches("3ds-saves","Nintendo 3DS/$id0/$id1/title/00040000/00123400/data/00000001/main","0004000000123400"))
        assertEquals(listOf("psp-saves","psp-states"),SaveIdRules.groups("PSP"))
        assertTrue(SaveIdRules.groups("3DS").isEmpty());assertFalse(SaveIdRules.valid("3DS","0004000000123400"))
    }
}
