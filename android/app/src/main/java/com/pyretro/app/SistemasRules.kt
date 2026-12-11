package com.pyretro.app

/**
 * Cartões da tela Sistemas (R1 do plano de 07/12/2026), espelho de core/sistemas.py e de gui/static/tv/sistemas.js.
 * PC = Epic + GOG + Amazon e o que roda no PC sem loja; a Steam tem cartão próprio. Celular e Xbox 360 (11/12/2026) pelos `consoles`: "joguei em" e a compra no celular. Listas: Jogando e Desejados (o cartão Port saiu em 08/12/2026: o jogo com port fica no console, com a marca `port`).
 */
data class Cartao(val code: String, val nome: String, val cor: Long, val silhueta: String, val grupo: String) { val logo get() = code.lowercase() }

object SistemasRules {
    val MODERNOS = listOf(Cartao("switch", "Switch", 0xFFC4262E, "hybrid", "modernos"), Cartao("ps4", "PS4", 0xFF1F4FA8, "pad", "modernos"),
        Cartao("xbox", "Xbox", 0xFF1D7A33, "box", "modernos"), Cartao("steam", "Steam", 0xFF1B2838, "pc", "modernos"),
        Cartao("pc", "PC", 0xFF3A3F4B, "pc", "modernos"), Cartao("switch2", "Switch 2", 0xFF8A1F26, "hybrid", "modernos"),
        Cartao("celular", "Celular", 0xFF2A5D7A, "handheld", "modernos"))
    val RETRO = listOf("SFC" to "SNES" to 0xFF5B4B8A to "cart", "FC" to "NES" to 0xFF8B2C2C to "cart", "GBA" to "GBA" to 0xFF3D3A8F to "handheld",
        "MD" to "Mega Drive" to 0xFF222222 to "cart", "SMS" to "Master System" to 0xFF1F3D7A to "cart", "GBC" to "GBC" to 0xFF6B2A8A to "handheld",
        "GB" to "GB" to 0xFF4F6B3A to "handheld", "GG" to "Game Gear" to 0xFF333333 to "handheld", "N64" to "N64" to 0xFF2F6B3A to "cart",
        "PS" to "PS1" to 0xFF555B66 to "disc", "PS2" to "PS2" to 0xFF1C2B55 to "disc", "PSP" to "PSP" to 0xFF2A2A2A to "handheld",
        "NDS" to "DS" to 0xFF6B6F78 to "handheld", "xbox360" to "Xbox 360" to 0xFF4F7A1D to "box", "PCE" to "PC Engine" to 0xFF6B5A2A to "cart",
        "PCECD" to "PC Engine CD" to 0xFF5A4A22 to "disc", "ARCADE" to "Arcade" to 0xFF7A3A10 to "arcade")
        .map { (a, sil) -> val (b, cor) = a; val (code, nome) = b; Cartao(code, nome, cor, sil, "retro") }
    val LISTAS = listOf(Cartao("jogando", "Jogando", 0xFF0F6B5A, "play", "listas"), Cartao("desejados", "Desejados", 0xFF7A2A55, "star", "listas"))
    val GRUPOS = listOf("modernos" to "Modernos", "retro" to "Retrô", "listas" to "Listas")
    val TODOS = MODERNOS + RETRO + LISTAS

    fun ehSteam(e: LibEntry) = "steam" in e.fontes || "wishlist:steam" in e.fontes || "Steam" in e.lojasPc
    private fun pcForaDaSteam(e: LibEntry) = e.fontes.any { it.startsWith("heroic:") } || e.lojasPc.any { it.isNotEmpty() && it != "Steam" }

    fun pertence(e: LibEntry, code: String): Boolean = when (code) {
        "switch", "ps4", "xbox", "switch2" -> code in e.consoles
        "steam" -> ehSteam(e)
        "pc" -> pcForaDaSteam(e) || ("pc" in e.consoles && !ehSteam(e))
        "jogando" -> e.started && !e.finished
        "desejados" -> e.posse == "quero"
        else -> code in e.consoles
    }
    fun doSistema(entries: List<LibEntry>, code: String) = entries.filter { pertence(it, code) }
    /** Cartões de cada grupo com a contagem; retrô sem jogo some. */
    fun cartoes(entries: List<LibEntry>): List<Pair<String, List<Pair<Cartao, Int>>>> = GRUPOS.map { (id, nome) ->
        nome to TODOS.filter { it.grupo == id }.map { it to entries.count { e -> pertence(e, it.code) } }.filter { id != "retro" || it.second > 0 }
    }
}
