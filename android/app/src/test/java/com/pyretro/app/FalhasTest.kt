package com.pyretro.app

import org.junit.Assert.*
import org.junit.Test
import java.util.TimeZone

/** A0 do plano 0.9 (parecer técnico de 21/12/2026): o celular registra as falhas em vez de descartá-las. */
class FalhasTest {
    private val utc = TimeZone.getTimeZone("UTC")

    @Test fun `linha tem data, area, o que e o erro, sem quebra de linha`() {
        val erro = IllegalStateException("pasta\nsem permissão")
        assertEquals("1970-01-01 00:00:01 · download · Super Mario 64 · IllegalStateException: pasta sem permissão",
            FalhasRules.linha(1000, "download", "Super Mario 64", erro, utc))
    }

    @Test fun `campo vazio e erro sem mensagem nao deixam separador sobrando`() {
        assertEquals("1970-01-01 00:00:00 · ação · RuntimeException", FalhasRules.linha(0, "ação", " ", RuntimeException(), utc))
        assertEquals("1970-01-01 00:00:00 · sincronização · Biblioteca", FalhasRules.linha(0, "sincronização", "Biblioteca", null, utc))
    }

    @Test fun `texto longo e cortado`() {
        assertEquals(300, FalhasRules.limpo("x".repeat(1000)).length)
    }

    @Test fun `gira so antes de passar do limite e nunca com o arquivo vazio`() {
        assertFalse(FalhasRules.precisaGirar(0, 10_000_000))
        assertFalse(FalhasRules.precisaGirar(FalhasRules.LIMITE - 11, 10))
        assertTrue(FalhasRules.precisaGirar(FalhasRules.LIMITE - 10, 10))
    }

    @Test fun `ultimas vem da mais nova para a mais antiga e respeitam o limite`() {
        val linhas = listOf("a", "", "b", "c", "d")
        assertEquals(listOf("d", "c", "b"), FalhasRules.ultimas(linhas, 3))
        assertEquals(listOf("d", "c", "b", "a"), FalhasRules.ultimas(linhas, 50))
        assertEquals(emptyList<String>(), FalhasRules.ultimas(emptyList(), 50))
    }

    @Test fun `situacao mostra as falhas ou diz que nao ha nenhuma`() {
        assertEquals("Nenhuma falha registrada neste celular.", SituationRules.falhas(StatusInfo()))
        assertEquals("2 mais recentes, da mais nova para a mais antiga:\nb\na", SituationRules.falhas(StatusInfo(falhas = listOf("b", "a"))))
        assertEquals("1 mais recente:\na", SituationRules.falhas(StatusInfo(falhas = listOf("a"))))
    }
}
