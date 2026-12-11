package com.pyretro.app

import org.junit.Assert.*
import org.junit.Test

class DownloadSpaceTest {
    private val gb = 1024L * 1024 * 1024

    @Test fun internalMemoryNeedsTheRestPlusTheFinalCopy() {
        // 3,5 GB com 5 GB livres passava na conta antiga e falhava na publicação.
        val msg = DownloadSpace.problem(3 * gb + gb / 2, 0, 5 * gb, sameVolume = true, destinationFree = null)
        assertNotNull(msg); assertTrue(msg!!.startsWith("Sem espaço no celular")); assertTrue(msg.contains("7,0 GB"))
        assertNull(DownloadSpace.problem(3 * gb + gb / 2, 0, 7 * gb, sameVolume = true, destinationFree = null))
        // Retomada: o parcial já ocupa espaço, falta o resto mais a cópia final.
        assertNull(DownloadSpace.problem(4 * gb, 3 * gb, 5 * gb, sameVolume = true, destinationFree = null))
    }

    @Test fun cardChecksEachVolume() {
        assertNull(DownloadSpace.problem(4 * gb, 0, 4 * gb, sameVolume = false, destinationFree = 4 * gb))
        assertTrue(DownloadSpace.problem(4 * gb, 0, 4 * gb, sameVolume = false, destinationFree = gb)!!.startsWith("Sem espaço no cartão"))
        assertNull(DownloadSpace.problem(4 * gb, 0, 4 * gb, sameVolume = false, destinationFree = null))
    }

    @Test fun volumeOfTheDestination() {
        assertTrue(DownloadSpace.sameVolume("/storage/emulated/0/Jogos/PSP", null))
        assertTrue(DownloadSpace.sameVolume(null, "primary:Jogos/PSP"))
        assertFalse(DownloadSpace.sameVolume(null, "1A2B-3C4D:Jogos/PSP"))
        assertFalse(DownloadSpace.sameVolume("/storage/1A2B-3C4D/Jogos", null))
    }
}
