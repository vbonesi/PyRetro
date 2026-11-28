package com.pyretro.app

import org.json.JSONObject

/** Chaves das preferências que guardam as estatísticas de um jogo neste celular. Sem Android. */
object StatsReset {
    /** Tempo, último jogado (Recentes) e os eventos de tempo ainda na fila offline cujo `key` é o do jogo. */
    fun prefKeys(all: Set<String>, gameKey: String, queuedEvents: Map<String, String?>): Set<String> {
        val own = setOf("time:$gameKey", "played:$gameKey").filter { it in all }.toMutableSet()
        for ((key, raw) in queuedEvents) if (runCatching { JSONObject(raw ?: "").optString("key") }.getOrDefault("") == gameKey) own.add(key)
        return own
    }
}
