package com.pyretro.app

import org.junit.Assert.*
import org.junit.Test
import java.util.concurrent.Executor

class FilaDeGravacaoTest {
    private val agendado = mutableListOf<Runnable>()
    private val fila = FilaDeGravacao(Executor { agendado.add(it) }) { it() }
    private fun roda() { while (agendado.isNotEmpty()) agendado.removeAt(0).run() }

    @Test fun soAUltimaDeCadaEtiquetaGravaEDoneRodaUmaVez() {
        val feitos = mutableListOf<String>(); var done = 0
        fila.grava("fav", { feitos.add("1") }, {}) { done++ }
        fila.grava("fav", { feitos.add("2") }, {}) { done++ }
        roda()
        assertEquals(listOf("2"), feitos); assertEquals(1, done)
    }
    @Test fun falhaEAvisadaEATelaRele() {
        var erro = ""; var done = 0
        fila.grava("nota", { error("banco ocupado") }, { erro = it.message.orEmpty() }) { done++ }
        roda()
        assertEquals("banco ocupado", erro); assertEquals(1, done)
    }
    @Test fun preBuscaOrdenaConsultandoCadaJogoUmaVez() {
        var consultas = 0
        val ordem = AppSync.prefetchOrder((1..6).toList(), false) { consultas++; it % 2 == 0 }
        assertEquals(listOf(2, 4, 6, 1, 3, 5), ordem); assertEquals(6, consultas)
        assertEquals(listOf(2, 4, 6), AppSync.prefetchOrder((1..6).toList(), true) { it % 2 == 0 })
    }
}
