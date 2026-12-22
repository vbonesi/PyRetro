package com.pyretro.app

import org.junit.Assert.*
import org.junit.Test

class GameRulesTest {
    private fun facts(
        code: String = "FC", key: String = "k", id: String = "i", onPhone: Boolean = false, queued: Boolean = false, linked: Boolean = false,
        downloadable: Boolean = false, pcLocal: Boolean = false, drive: Boolean = false, online: Boolean = true, driveConnected: Boolean = false,
        stream: String? = null, platform: String = "NES", posse: String = "", tenho: List<String> = emptyList(), onde: List<String> = emptyList(),
    ) = GameFacts(key, id, code, platform, code.isNotEmpty() && code in setOf("FC", "PS", "NDS", "3DS", "PSP"), onPhone, queued, linked, downloadable, pcLocal, drive,
        online, driveConnected, stream, posse = posse, tenhoLabels = tenho, ondeLabels = onde)

    @Test fun `a acao principal segue o contexto do jogo`() {
        assertEquals(GameAction.PLAY, GameRules.primary(facts(onPhone = true))!!.first)
        assertEquals(GameAction.QUEUE, GameRules.primary(facts(queued = true, downloadable = true))!!.first)
        assertEquals(GameAction.DOWNLOAD, GameRules.primary(facts(downloadable = true))!!.first)
        assertEquals(GameAction.DOWNLOAD, GameRules.primary(facts(linked = true))!!.first)
        assertEquals("Transmitir do Xbox · XBXPlay", GameRules.primary(facts(code = "", stream = GameRules.XBOX))!!.second)
        assertEquals(GameAction.STREAM, GameRules.primary(facts(code = "", stream = GameRules.XBOX))!!.first)
        assertEquals(GameAction.MOONLIGHT, GameRules.primary(facts(code = "", platform = "PC (Windows)"))!!.first)
        assertEquals(GameAction.MOONLIGHT, GameRules.primary(facts(code = "", platform = "Steam", pcLocal = true))!!.first)
        assertEquals(GameAction.DRIVE_SEARCH, GameRules.primary(facts())!!.first)
        assertNull(GameRules.primary(facts(code = "", key = "local:x")))
    }
    @Test fun `card de console nao oferece Moonlight`() {
        val switchTenho = facts(code = "", platform = "Nintendo Switch", posse = "tenho", tenho = listOf("Switch"), onde = listOf("Switch"))
        assertNull(GameRules.primary(switchTenho))
        assertEquals("Jogue no Switch", GameRules.hint(switchTenho))
        assertEquals("Tenho no Switch", GameRules.state(switchTenho))
        val quero = facts(code = "", platform = "Nintendo Switch", posse = "quero", onde = listOf("Switch", "PS4"))
        assertNull(GameRules.primary(quero))
        assertEquals("Onde comprar ou baixar: Switch · PS4", GameRules.hint(quero))
        assertEquals("Quero jogar", GameRules.state(quero))
        assertNull(GameRules.hint(facts(code = "", platform = "PC", pcLocal = true, posse = "tenho")))
    }
    @Test fun `no celular vence a fila e o download`() {
        assertEquals(GameAction.PLAY, GameRules.primary(facts(onPhone = true, queued = true, downloadable = true))!!.first)
    }
    @Test fun `estado em texto`() {
        assertEquals("Neste celular", GameRules.state(facts(onPhone = true)))
        assertEquals("Na fila de downloads", GameRules.state(facts(queued = true)))
        assertEquals("Pronto para baixar do notebook", GameRules.state(facts(downloadable = true, pcLocal = true)))
        assertEquals("Pronto para baixar do Drive", GameRules.state(facts(downloadable = true, drive = true)))
        assertEquals("Pronto para baixar do Drive (conta Google)", GameRules.state(facts(downloadable = true, online = false, driveConnected = true)))
        assertEquals("Pronto para baixar do arquivo vinculado", GameRules.state(facts(linked = true)))
        assertEquals("Console · transmita do aparelho", GameRules.state(facts(code = "", stream = GameRules.XBOX)))
        assertEquals("Instalado no notebook", GameRules.state(facts(code = "", pcLocal = true)))
        assertEquals("Só no catálogo", GameRules.state(facts(code = "")))
    }
    @Test fun `fileira secundaria e menu mais`() {
        assertEquals(listOf(GameAction.SAVES, GameAction.EDIT), GameRules.secondary(facts()))
        assertEquals(listOf(GameAction.SAVES, GameAction.TEXTURES, GameAction.ADD_LIBRARY), GameRules.secondary(facts(code = "PSP", id = "")))
        assertEquals(emptyList<GameAction>(), GameRules.more(facts(code = "")))
        assertEquals(listOf(GameAction.OTHER_ROM, GameAction.DRIVE_PICK), GameRules.more(facts()))
        assertEquals(listOf(GameAction.MOONLIGHT, GameAction.OTHER_ROM, GameAction.DRIVE_PICK, GameAction.REMOVE), GameRules.more(facts(pcLocal = true, drive = true)))
        assertFalse(GameAction.MOONLIGHT in GameRules.more(facts(code = "NDS", pcLocal = true)))
    }
    @Test fun `avisos e ids das acoes`() {
        assertEquals(1, GameRules.notes(facts(code = "", stream = GameRules.XBOX)).size)
        assertEquals(1, GameRules.notes(facts()).size)           // ROM que o notebook não tem
        assertTrue(GameRules.notes(facts(downloadable = true)).isEmpty())
        assertEquals(GameAction.TEXTURES, GameAction.of("textures")); assertNull(GameAction.of("nada"))
        assertEquals(GameAction.values().size, GameAction.values().map { it.id }.toSet().size)
        assertEquals("1h05 no celular", GameRules.playedLabel(65)); assertEquals("20 min no celular", GameRules.playedLabel(20)); assertNull(GameRules.playedLabel(0))
    }
    @Test fun `PS1 baixa e abre como o retro`() {
        assertEquals(GameAction.DOWNLOAD, GameRules.primary(facts(code = "PS", downloadable = true, drive = true))!!.first)
        assertEquals("Pronto para baixar do Drive", GameRules.state(facts(code = "PS", downloadable = true, drive = true)))
        assertEquals(GameAction.DRIVE_SEARCH, GameRules.primary(facts(code = "PS"))!!.first)
        assertTrue(Game("i", "k", "RayStorm", "PlayStation", "PS", drive = true).downloadable)
    }
    @Test fun `PSP e DS nao oferecem download nem procura de ROM`() {
        assertNull(GameRules.primary(facts(code = "PSP", downloadable = true, linked = true)))
        assertFalse(facts(code = "NDS", linked = true).canDownload)
        assertEquals(GameAction.PLAY, GameRules.primary(facts(code = "PSP", onPhone = true))!!.first)
        assertEquals("Não baixa neste celular · veja onde jogar", GameRules.state(facts(code = "PSP")))
        assertTrue(GameRules.notes(facts(code = "PSP")).isEmpty())
        assertEquals(emptyList<GameAction>(), GameRules.more(facts(code = "PSP")))
    }
}
