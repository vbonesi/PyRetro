package com.pyretro.app

import org.junit.Assert.*
import org.junit.Test

/** Espelha core/filtro.casa_sem_outra e os atalhos de console do contrato S3 (29/11/2026). */
class SemOutraTest {
    private val zelda = LibEntry("z", "Zelda", "Nintendo Switch", consoles = setOf("switch"), tenhoEm = setOf("switch"))
    private val hades = LibEntry("h", "Hades", "PC", consoles = setOf("pc", "switch", "ps4"), tenhoEm = setOf("pc"), queroEm = emptySet())
    private val quero = LibEntry("q", "Bayonetta", "Switch", consoles = setOf("switch", "ps4"), queroEm = setOf("switch", "ps4"))
    private val todos = listOf(zelda, hades, quero)

    @Test fun `sem outra tira o que ja tenho em outra plataforma moderna`() {
        assertEquals(listOf("z", "q"), FiltroRules.aplicar(todos, Filtro(onde = setOf("switch"), semOutra = true)).map { it.key })
        assertEquals(listOf("q"), FiltroRules.aplicar(todos, Filtro(onde = setOf("ps4"), semOutra = true)).map { it.key })
        assertEquals(listOf("h", "q"), FiltroRules.aplicar(todos, Filtro(onde = setOf("ps4"))).map { it.key })
    }
    @Test fun `sem plataforma moderna em onde nao filtra`() {
        assertEquals(3, FiltroRules.aplicar(todos, Filtro(semOutra = true)).size)
        assertEquals(3, FiltroRules.aplicar(todos, Filtro(onde = setOf("retro:SFC"), semOutra = true).copy(onde = emptySet())).size)
    }
    @Test fun `atalhos de console`() {
        fun a(id: String) = FiltroRules.ATALHOS.first { it.id == id }.filtro
        assertEquals(listOf("aqui", "switch", "ps4", "xbox", "pc", "desejos", "retro", "continuar"), FiltroRules.ATALHOS.map { it.id })
        assertEquals(Filtro(onde = setOf("switch"), semOutra = true), a("switch"))
        assertEquals(Filtro(onde = setOf("ps4"), semOutra = true), a("ps4"))
        assertEquals(Filtro(onde = setOf("xbox"), situacao = setOf("tenho")), a("xbox"))
        assertEquals(Filtro(onde = setOf("pc"), situacao = setOf("tenho")), a("pc"))
    }
    @Test fun `filtro guardado continua valendo com e sem o campo novo`() {
        val f = Filtro(onde = setOf("ps4"), semOutra = true)
        assertEquals(f, Filtro.decodifica(f.codifica()))
        val antigo = Filtro(onde = setOf("ps4")).codifica().split("\u0001").take(6).joinToString("\u0001")
        assertEquals(Filtro(onde = setOf("ps4")), Filtro.decodifica(antigo))
    }
}
