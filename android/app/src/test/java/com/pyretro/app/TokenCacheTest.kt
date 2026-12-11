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
}
