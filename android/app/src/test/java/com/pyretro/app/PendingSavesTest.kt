package com.pyretro.app

import org.junit.Assert.*
import org.junit.Test

class PendingSavesTest {
    private class MemoryStore : SessionStore {
        val data = mutableMapOf<String, Any?>()
        override fun getString(key: String) = data[key] as? String
        override fun getLong(key: String) = data[key] as? Long ?: 0L
        override fun getBoolean(key: String) = data[key] as? Boolean ?: false
        override fun put(values: Map<String, Any?>) { values.forEach { (k, v) -> if (v == null) data.remove(k) else data[k] = v } }
    }
    private val dkc = PendingSave("rom:SFC:dkc2", "SFC", "Donkey Kong Country 2 - Diddy's Kong Quest")

    @Test fun `a pendencia fica no disco ate ser tirada e nao duplica`() {
        val s = MemoryStore(); PendingSaves.add(s, dkc); PendingSaves.add(s, dkc); PendingSaves.add(s, PendingSave("k", "MD", "Zool"))
        assertEquals(setOf(dkc, PendingSave("k", "MD", "Zool")), PendingSaves.all(s).toSet())
        PendingSaves.remove(s, "k"); assertEquals(listOf(dkc), PendingSaves.all(s))
        PendingSaves.remove(s, dkc.key); assertTrue(s.data.isEmpty())
    }
    @Test fun `sem nome de save nao vira pendencia e texto quebrado nao derruba`() {
        val s = MemoryStore(); PendingSaves.add(s, PendingSave("k", "SFC", " ")); assertTrue(PendingSaves.all(s).isEmpty())
        s.data["saves:pendentes"] = "{quebrado"; assertTrue(PendingSaves.all(s).isEmpty())
    }
    @Test fun `falha mantem a pendencia e conflito nao`() {
        assertFalse(PendingSaves.finished(GameSaveSync.Outcome(1, 0, 0, 1), false))
        assertTrue(PendingSaves.finished(GameSaveSync.Outcome(0, 0, 1, 0), false))
        assertTrue(PendingSaves.finished(GameSaveSync.Outcome(2, 0, 0, 0), false))
        assertFalse(PendingSaves.finished(GameSaveSync.Outcome(2, 0, 0, 0), true))
    }
    @Test fun `jogo talvez aberto so envia, ate a sessao envelhecer`() {
        assertTrue(PendingSaves.pushOnly("k", 1_000, "k", 2_000))
        assertFalse(PendingSaves.pushOnly("outro", 1_000, "k", 2_000)); assertFalse(PendingSaves.pushOnly(null, 0, "k", 2_000))
        assertFalse(PendingSaves.pushOnly("k", 0, "k", PendingSaves.SESSAO_MAX_MS))
    }
    @Test fun `antes de jogar so um conflito pede escolha`() {
        assertFalse(GameSaveSync.conflitoAntesDeJogar(null))                              // sem conta, sem rede ou PSP: abre direto
        assertFalse(GameSaveSync.conflitoAntesDeJogar(GameSaveSync.Outcome(0, 2, 0, 0)))  // trouxe o save novo: abre
        assertFalse(GameSaveSync.conflitoAntesDeJogar(GameSaveSync.Outcome(0, 0, 0, 1)))  // falha fica no registro, o jogo abre
        assertTrue(GameSaveSync.conflitoAntesDeJogar(GameSaveSync.Outcome(0, 0, 1, 0)))
    }
}
