package com.pyretro.app

import org.junit.Assert.*
import org.junit.Test

class LocalPathsTest {
    @Test fun `documentId da memoria interna vira caminho e volta igual`() {
        val id = "primary:Jogos/SFC/Super Mario All Stars.sfc"
        val path = LocalPaths.path(id)!!
        assertEquals("/storage/emulated/0/Jogos/SFC/Super Mario All Stars.sfc", path)
        assertEquals(id, LocalPaths.documentId(path))
    }

    @Test fun `raiz e pasta com barra final`() {
        assertEquals("/storage/emulated/0", LocalPaths.path("primary:"))
        assertEquals("primary:", LocalPaths.documentId("/storage/emulated/0/"))
        assertEquals("primary:Jogos", LocalPaths.documentId("/storage/emulated/0//Jogos/"))
    }

    @Test fun `cartao de memoria usa o volume no documentId`() {
        assertEquals("/storage/1234-ABCD/Jogos/GBA", LocalPaths.path("1234-ABCD:Jogos/GBA"))
        assertEquals("1234-ABCD:Jogos/GBA", LocalPaths.documentId("/storage/1234-ABCD/Jogos/GBA"))
    }

    @Test fun `caminho fora do armazenamento compartilhado nao imita documentId`() {
        assertEquals("path:/data/local/tmp/x", LocalPaths.documentId("/data/local/tmp/x"))
        assertEquals("path:/storage/self/primary/x", LocalPaths.documentId("/storage/self/primary/x"))
    }

    @Test fun `documentId invalido ou com subida de pasta e recusado`() {
        assertNull(LocalPaths.path("sem-dois-pontos"))
        assertNull(LocalPaths.path("primary:Jogos/../Android"))
        assertNull(LocalPaths.path(":Jogos"))
    }

    @Test fun `nome de arquivo unico`() {
        assertTrue(LocalPaths.safeName("Mario.sfc"))
        assertFalse(LocalPaths.safeName("a/b")); assertFalse(LocalPaths.safeName("..")); assertFalse(LocalPaths.safeName(""))
    }
}
