package com.pyretro.app

import org.json.JSONObject

/** Jogo cujos saves ainda precisam ser conferidos com a nuvem: o bastante para a tarefa em segundo plano, sem a lista de jogos. */
data class PendingSave(val key: String, val code: String, val label: String)

/**
 * Saves a enviar depois de jogar. A pendência entra ao abrir o jogo e só sai quando o envio dá certo: antes havia uma
 * tentativa só, na volta ao PyRetro, e uma falha de rede, o emulador ainda gravando ou o app encerrado pelo Android
 * deixavam o save só no celular (DKC2 em 09/12 e 20/12/2026).
 */
object PendingSaves {
    private const val KEY = "saves:pendentes"
    /** Depois disto, uma sessão que nunca voltou ao PyRetro não conta mais como jogo aberto. */
    const val SESSAO_MAX_MS = 12 * 60 * 60_000L
    private val lock = Any()

    fun all(store: SessionStore): List<PendingSave> = synchronized(lock) { read(store) }
    fun add(store: SessionStore, item: PendingSave) = synchronized(lock) {
        if (item.code.isNotEmpty() && item.label.isNotBlank()) save(store, read(store).filter { it.key != item.key } + item)
    }
    fun remove(store: SessionStore, key: String) = synchronized(lock) { save(store, read(store).filter { it.key != key }) }

    /** Jogo talvez ainda aberto: só envia (baixar trocaria o save por baixo do emulador). */
    fun pushOnly(activeKey: String?, startedAt: Long, key: String, now: Long) = activeKey == key && now - startedAt < SESSAO_MAX_MS
    /** Sai da lista só com tudo enviado e o jogo encerrado; conflito fica para a tela de saves, que já o mostra. */
    fun finished(outcome: GameSaveSync.Outcome, pushOnly: Boolean) = outcome.failed == 0 && !pushOnly

    private fun read(store: SessionStore): List<PendingSave> = runCatching {
        val json = JSONObject(store.getString(KEY) ?: "{}")
        json.keys().asSequence().map { key -> json.getJSONObject(key).let { PendingSave(key, it.getString("code"), it.getString("label")) } }.toList()
    }.getOrDefault(emptyList())
    private fun save(store: SessionStore, items: List<PendingSave>) = store.put(mapOf(KEY to if (items.isEmpty()) null else
        JSONObject().apply { items.forEach { put(it.key, JSONObject().put("code", it.code).put("label", it.label)) } }.toString()))
}
