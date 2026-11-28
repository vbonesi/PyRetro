package com.pyretro.app

import org.junit.Assert.*
import org.junit.Test

class StatsResetTest {
    @Test fun zeraSoOsDadosDoJogo() {
        val all = setOf("time:rom:GB:zool", "played:rom:GB:zool", "time:rom:GB:outro", "played:rom:GB:outro", "time-event:e1", "time-event:e2", "favorite:rom:GB:zool")
        val fila = mapOf("time-event:e1" to """{"key":"rom:GB:zool","minutes":4,"event":"e1"}""", "time-event:e2" to """{"key":"rom:GB:outro","minutes":9,"event":"e2"}""")
        assertEquals(setOf("time:rom:GB:zool", "played:rom:GB:zool", "time-event:e1"), StatsReset.prefKeys(all, "rom:GB:zool", fila))
    }
    @Test fun semNadaParaZerarDevolveVazio() {
        assertTrue(StatsReset.prefKeys(setOf("favorite:x"), "x", mapOf("time-event:z" to "não é json")).isEmpty())
    }
}
