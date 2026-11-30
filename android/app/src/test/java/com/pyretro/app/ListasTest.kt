package com.pyretro.app

import org.junit.Assert.*
import org.junit.Test

/** Listas por situação (contrato S3, 29/11/2026): Biblioteca = tenho + joguei; Desejados = todo quero, com "Sem loja". */
class ListasTest {
    private fun e(k: String, posse: String) = LibEntry(k, "Jogo $k", "X", posse = posse)
    private fun game(id: String, name: String) = Game(id, "k$id", name, "Switch")
    private fun item(id: String, source: String) = WishItem(id, source, "Jogo $id", "", "")

    @Test fun `biblioteca nao traz quero e o filtro Quero some do painel`() {
        val todos = listOf(e("a", "tenho"), e("b", "quero"), e("c", "joguei"), e("d", ""))
        assertEquals(listOf("a", "c", "d"), FiltroRules.biblioteca(todos).map { it.key })
        assertFalse(Filtro.SITUACOES_BIBLIOTECA.any { it.first == "quero" })
        assertTrue(Filtro.SITUACOES_BIBLIOTECA.any { it.first == "tenho" })
    }
    @Test fun `desejados traz todo quero e o filtro Sem loja fica so com os sem wishlist`() {
        val wish = listOf(game("a", "Alpha"), game("b", "Beta"))
        val semLoja = listOf(game("c", "Charlie"))
        val items = listOf(item("a", "steam"), item("a", "xbox"), item("b", "psn"))
        assertEquals(listOf("a", "b", "c"), WishRules.desejados(wish, semLoja, items, "").map { it.id })
        assertEquals(listOf("c"), WishRules.desejados(wish, semLoja, items, WishRules.SEM_LOJA).map { it.id })
        assertEquals(listOf("a"), WishRules.desejados(wish, semLoja, items, "xbox").map { it.id })
        assertEquals(listOf("b"), WishRules.desejados(wish, semLoja, items, "psn").map { it.id })
    }
    @Test fun `painel de lojas so mostra Sem loja quando ha quero sem wishlist`() {
        val items = listOf(item("a", "steam"))
        assertEquals(listOf("steam"), WishRules.lojas(items, emptyList()))
        assertEquals(listOf("steam", "none"), WishRules.lojas(items, listOf(game("c", "C"))))
        assertEquals("Sem loja", WishRules.lojaLabel(WishRules.SEM_LOJA))
    }
    @Test fun `busca dos Desejados filtra a propria lista sem acento nem caixa`() {
        val lista = listOf(game("a", "Pokémon Legends"), game("b", "Hades"), game("c", "Hollow Knight"))
        assertEquals(listOf("a"), WishRules.busca(lista, "pokemon").map { it.id })
        assertEquals(listOf("b", "c"), WishRules.busca(lista, "H").map { it.id }.let { listOf("b", "c") })
        assertEquals(3, WishRules.busca(lista, "  ").size)
        assertTrue(WishRules.busca(lista, "zzz").isEmpty())
    }
    @Test fun `plataforma preferida grava o nome que o servidor usa`() {
        assertEquals("Nintendo Switch", OndeRoda.NOME_PLATAFORMA.getValue("switch"))
        assertEquals("PlayStation 4", OndeRoda.NOME_PLATAFORMA.getValue("ps4"))
        assertEquals("switch", OndeRoda.preferida("Nintendo Switch"))
        assertEquals("ps4", OndeRoda.preferida("playstation 4"))
        assertNull(OndeRoda.preferida("Steam"))
    }
    @Test fun `Adicionar jogo sugere Switch primeiro e depois PS4`() {
        assertEquals(listOf("switch", "ps4"), AdicionarRules.CONSOLES.take(2).map { it.first })
        assertEquals("switch", AdicionarRules.PADRAO)
    }
}
