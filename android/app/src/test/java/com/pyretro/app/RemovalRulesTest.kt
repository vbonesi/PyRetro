package com.pyretro.app
import org.junit.Assert.*
import org.junit.Test
class RemovalRulesTest {
    private val a=RemovalFile("Game.cue","local-id",123,"hash-a");private val b=RemovalFile("Game.cue","drive-id",123,"hash-a")
    @Test fun scopesAndRevalidationProtectEveryMutation() {
        val plan=RemovalRules.plan("both",listOf(a),listOf(b));val done=mutableListOf<String>()
        assertThrows(IllegalArgumentException::class.java) { RemovalRules.apply(plan,"stale",plan.confirmation,{done.add(it.id)},{done.add(it.id)}) };assertTrue(done.isEmpty())
        val changed=RemovalRules.plan("both",listOf(a.copy(fingerprint="new")),listOf(b));assertNotEquals(plan.token,changed.token)
        assertTrue(RemovalRules.apply(plan,plan.token,plan.confirmation,{done.add(it.id)},{done.add(it.id)}).all { it.second.isSuccess });assertEquals(listOf("local-id","drive-id"),done)
        assertTrue(RemovalRules.plan("local",listOf(a),listOf(b)).drive.isEmpty());assertTrue(RemovalRules.plan("drive",listOf(a),listOf(b)).local.isEmpty())
    }
    @Test fun startedPinnedQueuedUnknownDriveAndPartialFailuresStayVisible() {
        val blocked=RemovalRules.plan("both",listOf(a),null,protected=listOf("Iniciado","Fixado","Transferindo"),complete=false);assertEquals(5,blocked.blocked.size)
        assertThrows(IllegalArgumentException::class.java) { RemovalRules.apply(blocked,blocked.token,blocked.confirmation,{},{}) }
        val plan=RemovalRules.plan("both",listOf(a),listOf(b));val result=RemovalRules.apply(plan,plan.token,plan.confirmation,{}, {error("Offline")})
        assertTrue(result[0].second.isSuccess);assertTrue(result[1].second.isFailure)
    }
    @Test fun textosDizemQueOCelularApagaDeVez() {
        assertFalse(RemovalRules.outcome("local").contains("lixeira"));assertTrue(RemovalRules.outcome("local").contains("apagados de vez"))
        assertFalse(RemovalRules.outcome("drive").contains("Celular"));assertTrue(RemovalRules.outcome("both").contains("lixeira do Google"))
        val rows=listOf("Celular: a.cue" to Result.success(Unit),"Celular: a.bin" to Result.failure<Unit>(IllegalStateException("x")),"Drive: a.cue" to Result.success(Unit))
        assertEquals("1 arquivo(s) apagado(s) do celular; 1 arquivo(s) do Drive na lixeira do Google.",RemovalRules.summary(rows))
        assertEquals("1 arquivo(s) apagado(s) do celular.",RemovalRules.summary(rows.take(1)))
    }
}
