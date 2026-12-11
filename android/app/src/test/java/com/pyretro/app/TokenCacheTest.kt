package com.pyretro.app

import org.junit.Assert.*
import org.junit.Test

class TokenCacheTest {
    @Test fun tokenIsReusedForAFewMinutesOnly() {
        TokenCache.clear()
        assertNull(TokenCache.valid(1000))
        TokenCache.keep("abc", 1000)
        assertEquals("abc", TokenCache.valid(1000 + TokenCache.TTL_MS - 1))
        assertNull(TokenCache.valid(1000 + TokenCache.TTL_MS))
        assertNull("relógio voltou", TokenCache.valid(999))
        TokenCache.clear(); assertNull(TokenCache.valid(1001))
    }

    @Test fun authorizingAnotherAccountReplacesTheTokenAndBumpsTheGeneration() {
        TokenCache.clear(); TokenCache.keep("conta-antiga", 1000)
        val antes = TokenCache.generation
        TokenCache.adopt("conta-nova", 2000)
        assertEquals("conta-nova", TokenCache.valid(2001))
        assertEquals(antes + 1, TokenCache.generation)
        TokenCache.adopt(null, 3000)
        assertNull("autorização sem token não reaproveita o antigo", TokenCache.valid(3001))
        assertEquals(antes + 2, TokenCache.generation)
    }
}
