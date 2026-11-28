package com.pyretro.app

import org.json.JSONObject

/**
 * "Onde jogar" (plano de 27/11/2026), espelho de core/onde_roda.py e de tv/state.js: fora do retrô o card não carrega ROM,
 * só diz em que plataformas o jogo existe. Ordem e rótulos iguais aos do modo TV. Sem Android.
 */
object OndeRoda {
    val PLATAFORMAS = listOf("switch" to "Switch", "ps4" to "PS4", "xbox" to "Xbox", "pc" to "PC", "switch2" to "Switch 2")

    /** Sistemas que continuam no Drive e que o celular baixa (core/onde_roda.py: SISTEMAS_RETRO). */
    val RETRO = setOf("FC", "SFC", "MD", "SMS", "GG", "GB", "GBC", "GBA", "N64", "PCE", "PCECD", "ARCADE")
    fun retro(code: String) = code in RETRO

    /** Plataformas em que o jogo existe, na ordem do modo TV. */
    fun existe(tracking: JSONObject): List<Pair<String, String>> {
        val mapa = tracking.optJSONObject("onde_roda") ?: return emptyList()
        return PLATAFORMAS.filter { (id, _) -> mapa.optJSONObject(id)?.let { it.has("existe") && it.optBoolean("existe", false) } == true }
    }

    /** Selos: "✓ " marca onde o Victor tem o jogo; sem plataforma conhecida, "♡ Quero jogar". */
    fun selos(tracking: JSONObject): List<String> {
        val jogar = tracking.optJSONObject("jogar")
        val tenho = jogar?.optString("estado") == "tenho"
        val plataforma = jogar?.optString("plataforma").orEmpty()
        val lista = existe(tracking).map { (id, label) -> (if (tenho && plataforma == id) "✓ " else "") + label }
        return if (lista.isEmpty() && jogar?.optString("estado") == "quero") listOf("♡ Quero jogar") else lista
    }

    /** Os quatro grupos do Sortear, iguais aos do PC (core/sortear.py): retrô; quero jogar no Switch/PS4; já tenho no PS4/Xbox/PC; todos. */
    enum class Grupo(val label: String) { RETRO("Jogos retrô"), CELULAR("Dá para jogar no celular"), ENTRE("Entre gerações"), QUERO("Quero jogar (Switch/PS4)"), TENHO("Já tenho (PS4/Xbox/PC)"), TODOS("Todos") }
    /** Sistemas entre o retrô e os modernos (mesma lista do PC). */
    val ENTRE_GERACOES = setOf("PS", "PS2", "PSP", "NDS", "3DS", "NGC", "WII")
    /** O código do catálogo do app só conhece alguns sistemas; PS2/GameCube/Wii vêm só das fontes `rom:<sistema>` do registro. */
    fun entreGeracoes(code: String, tracking: JSONObject): Boolean {
        if (code in ENTRE_GERACOES) return true
        val fontes = tracking.optJSONArray("fontes") ?: return false
        return (0 until fontes.length()).any { fontes.optString(it).removePrefix("rom:").takeIf { s -> fontes.optString(it).startsWith("rom:") } in ENTRE_GERACOES }
    }
    /** S2: consoles do filtro, na ordem do modo TV: os em que o jogo existe (`onde_roda`) e cada sistema retrô. */
    val CONSOLES = listOf("switch" to "Switch", "switch2" to "Switch 2", "ps4" to "PS4", "xbox" to "Xbox Series S", "pc" to "PC",
        "ARCADE" to "Arcade", "FC" to "NES", "SFC" to "SNES", "MD" to "Mega Drive", "SMS" to "Master System", "GG" to "Game Gear", "GB" to "Game Boy",
        "GBC" to "Game Boy Color", "GBA" to "Game Boy Advance", "N64" to "Nintendo 64", "PCE" to "PC Engine", "PCECD" to "PC Engine CD")
    /** Consoles de um card: onde ele existe, o próprio sistema retrô e o de cada jogo de dentro de uma coleção ou versão. */
    fun consoles(code: String, tracking: JSONObject): Set<String> {
        val out = existe(tracking).map { it.first }.toMutableSet()
        if (retro(code)) out += code
        Edicoes.lista(tracking).forEach { e -> e.codigoRetro?.let { out += it } }
        return out
    }
    /**
     * [jogavel]: tem ROM retrô para baixar ou já no aparelho. O grupo "Dá para jogar no celular" só sorteia o que abre de fato:
     * retrô com ROM, ou card de coleção/versão que tem um retrô de dentro com ROM.
     */
    fun noGrupo(grupo: Grupo, code: String, tracking: JSONObject, jogavel: Boolean = false): Boolean {
        val jogar = tracking.optJSONObject("jogar")
        return when (grupo) {
            Grupo.RETRO -> retro(code)
            Grupo.CELULAR -> jogavel
            Grupo.ENTRE -> entreGeracoes(code, tracking)
            Grupo.QUERO -> !retro(code) && jogar?.optString("estado") == "quero" && existe(tracking).any { it.first in setOf("switch", "ps4") }
            Grupo.TENHO -> !retro(code) && jogar?.optString("estado") == "tenho" && jogar.optString("plataforma") in setOf("ps4", "xbox", "pc")
            Grupo.TODOS -> true
        }
    }

    /** Tamanhos aproximados (GB) por plataforma, para a ficha. */
    fun detalhe(tracking: JSONObject): String {
        val mapa = tracking.optJSONObject("onde_roda") ?: return ""
        return existe(tracking).joinToString(" · ") { (id, label) ->
            val gb = mapa.optJSONObject(id)?.takeIf { it.has("gb") && !it.isNull("gb") }?.optDouble("gb")
            label + (gb?.let { " ~" + (if (it % 1.0 == 0.0) it.toInt().toString() else it.toString().replace('.', ',')) + " GB" } ?: "")
        }
    }
}
