package com.pyretro.app

import org.junit.Assert.assertEquals
import org.junit.Test

class WishGroupTest {
    private fun item(id: String, source: String, genre: String = "Ação") = WishItem(id, source, "Jogo $id", "", genre)
    private val duas = listOf(item("a", "xbox"), item("b", "steam"), item("a", "steam"))

    @Test fun `jogo em duas lojas vira um card so com as lojas juntas`() {
        val groups = WishRules.groups(duas)
        assertEquals(2, groups.size)
        val a = groups.first { it.first().id == "a" }
        assertEquals(listOf("steam", "xbox"), a.map { it.source })
        assertEquals("Steam · Xbox", WishRules.storesLabel(a))
        assertEquals("Steam · Xbox · Ação · na sua lista de desejos", WishRules.subtitle(a))
    }
    @Test fun `filtro de loja acha o card pela fonte e devolve um id so`() {
        val items = duas + item("c", "psn")
        assertEquals(setOf("a"), WishRules.idsOf(items, "xbox"))
        assertEquals(setOf("a", "b"), WishRules.idsOf(items, "steam"))
        assertEquals(setOf("a", "b", "c"), WishRules.idsOf(items, ""))
    }
    @Test fun `jogo de uma loja so fica como estava`() {
        assertEquals("Xbox · Ação · na sua lista de desejos", WishRules.subtitle(item("z", "xbox")))
    }
}
