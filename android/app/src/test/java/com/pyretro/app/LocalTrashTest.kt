package com.pyretro.app

import org.junit.Assert.*
import org.junit.Test
import java.io.File
import java.nio.file.Files

class LocalTrashTest {
    private fun folder():File = Files.createTempDirectory("lixeira").toFile()

    @Test fun apagaSoOQueEstaNaLixeira() {
        val dir=folder()
        val trash=File(dir,".pyretro-trash-1-jogo.sfc").apply { writeText("x") }
        val rom=File(dir,"jogo.sfc").apply { writeText("y") }
        assertTrue(LocalTrash.delete(trash));assertFalse(trash.exists())
        try { LocalTrash.delete(rom);fail() } catch(_:IllegalArgumentException) {}
        assertTrue(rom.exists())
        dir.deleteRecursively()
    }
    @Test fun registroDeArquivoJaAusenteSaiSoComAPastaLegivel() {
        val dir=folder()
        assertTrue(LocalTrash.delete(File(dir,".pyretro-trash-2-a.sfc")))
        dir.deleteRecursively()
        assertFalse(LocalTrash.delete(File(dir,".pyretro-trash-2-a.sfc")))
    }
    @Test fun pastaComNomeDeLixeiraNaoEApagada() {
        val dir=folder()
        val sub=File(dir,".pyretro-trash-3-d").apply { mkdirs() }
        try { LocalTrash.delete(sub);fail() } catch(_:IllegalArgumentException) {}
        assertTrue(sub.exists())
        dir.deleteRecursively()
    }
    @Test fun playlistContinuaValendoDepoisDeMudarOModoDeAcesso() {
        val key={ uri:String -> uri.replace("content://x/document/","").replace("file:///storage/emulated/0/","primary:") }
        val stored="content://x/document/primary:RetroArch/playlists|content://x/document/primary:Jogos/SFC"
        assertTrue(PlaylistRules.sameRoots(stored,"content://x/document/primary:RetroArch/playlists","file:///storage/emulated/0/Jogos/SFC",key))
        assertFalse(PlaylistRules.sameRoots(stored,"content://x/document/primary:RetroArch/playlists","file:///storage/emulated/0/Jogos/FC",key))
        assertFalse(PlaylistRules.sameRoots(null,"a","b",key))
    }
}
