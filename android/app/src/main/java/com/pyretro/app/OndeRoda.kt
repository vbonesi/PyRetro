package com.pyretro.app

import org.json.JSONObject

/**
 * "Onde jogar" (plano de 27/11/2026), espelho de core/onde_roda.py e de tv/state.js: fora do retrô o card não carrega ROM,
 * só diz em que plataformas o jogo existe. Ordem e rótulos iguais aos do modo TV. Sem Android.
 */
object OndeRoda {
    val PLATAFORMAS = listOf("switch" to "Switch", "ps4" to "PS4", "xbox" to "Xbox", "pc" to "PC", "switch2" to "Switch 2")

    /** Valor do campo `plataforma` do card ao escolher a plataforma preferida (igual ao que o servidor grava em cada uma). */
    val NOME_PLATAFORMA = mapOf("switch" to "Nintendo Switch", "switch2" to "Nintendo Switch 2", "ps4" to "PlayStation 4", "xbox" to "Xbox Series S", "pc" to "PC")
    /** Plataforma preferida atual do card, ou null se o campo não bate com nenhuma. */
    fun preferida(plataforma: String): String? = NOME_PLATAFORMA.entries.firstOrNull { it.value.equals(plataforma.trim(), ignoreCase = true) }?.key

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

    fun fontes(t: JSONObject): List<String> = t.optJSONArray("fontes")?.let { f -> (0 until f.length()).map { f.optString(it) } } ?: emptyList()
    /** core/onde_roda.eh_retro: alguma fonte `rom:X` de sistema retrô. */
    fun ehRetro(t: JSONObject) = fontes(t).any { it.startsWith("rom:") && it.removePrefix("rom:") in RETRO }
    /** core/onde_roda.estado_regra (29/11/2026): "tenho", "quero" ou "joguei" (finalizado sem posse nem ROM). tenho = fonte de posse oficial (nem `wishlist:*` nem `rom:*`), ROM (`rom:*`) ou iniciado e não finalizado; o resto é quero. Sem exceção manual. */
    fun estadoRegra(t: JSONObject): String {
        val f = fontes(t)
        return when {
            f.any { !it.startsWith("wishlist:") && !it.startsWith("rom:") } -> "tenho"
            f.any { it.startsWith("rom:") } -> "tenho"
            t.optBoolean("iniciado") && !t.optBoolean("finalizado") -> "tenho"
            // Regra de 29/11/2026 (tarde): finalizado sem posse e sem ROM deixa de ser "quero"; fica só em Finalizados.
            t.optBoolean("finalizado") -> "joguei"
            else -> "quero"
        }
    }
    /** core/onde_roda.estado_efetivo: a regra; retrô não carrega `jogar` e fica com o gravado (vazio). */
    fun estadoEfetivo(t: JSONObject): String = if (ehRetro(t)) t.optJSONObject("jogar")?.optString("estado").orEmpty() else estadoRegra(t)
    /** Posse do card (contrato S3, `situacao`): "tenho", "quero" ou "" (retrô sem ROM). Retrô com ROM no Drive, baixada ou local é tenho. */
    fun posse(tracking: JSONObject, rom: Boolean = false): String = if (ehRetro(tracking)) (if (rom) "tenho" else "") else estadoRegra(tracking)
    fun seloPosse(posse: String): String? = when (posse) { "tenho" -> "Tenho"; "quero" -> "Quero ♡"; "joguei" -> "Joguei ✓"; else -> null }
    /** Rótulos de onde tem, na ordem das plataformas e o celular por último (comprado na loja do celular). */
    fun rotulos(ids: Collection<String>): List<String> = PLATAFORMAS.filter { it.first in ids }.map { it.second } + listOfNotNull("Celular".takeIf { CELULAR in ids })

    /**
     * "Joguei em…" (core/onde_roda.joguei_em, 11/12/2026): onde o Victor jogou sem ter o jogo. Vias e rótulos iguais aos do Python e do modo TV
     * (casos em tests/fixtures/sistemas_casos.json). Valor desconhecido (de um PC mais novo) mostra o código e não quebra.
     */
    const val CELULAR = "celular"
    val VIAS = linkedMapOf("emprestimo" to "empréstimo", "assinatura" to "assinatura", "demo" to "demo", "pirata" to "pirata", "gratis" to "grátis", "emulacao" to "emulação")
    /** Xbox 360 e celular só existem no "joguei em" (o celular também como posse, pela fonte `celular`); nunca em `onde_roda`. */
    val EXTRAS_JOGUEI = listOf("xbox360" to "Xbox 360", CELULAR to "Celular")
    private val ROTULO_PLATAFORMA: Map<String, String> by lazy { mapOf("switch" to "Switch", "ps4" to "PS4", "xbox" to "Xbox Series S", "pc" to "PC", "switch2" to "Switch 2") +
        EXTRAS_JOGUEI + CONSOLES.filter { it.first !in PLATAFORMAS.map { p -> p.first } } }
    fun jogueiEm(t: JSONObject): List<JSONObject> = t.optJSONArray("joguei_em")?.let { a -> (0 until a.length()).mapNotNull { a.optJSONObject(it) } } ?: emptyList()
    fun jogueiPlataformas(t: JSONObject): Set<String> = jogueiEm(t).map { it.optString("plataforma") }.filter { it.isNotEmpty() }.toSet()
    private fun texto(o: JSONObject, k: String) = if (o.isNull(k)) "" else o.optString(k)
    fun rotuloJoguei(e: JSONObject): String {
        val plat = texto(e, "plataforma")
        val base = if (plat == "pc" && texto(e, "loja").isNotEmpty()) texto(e, "loja") else ROTULO_PLATAFORMA[plat] ?: plat
        val detalhe = texto(e, "servico").ifEmpty { VIAS[texto(e, "via")].orEmpty() }
        return if (detalhe.isNotEmpty()) "$base ($detalhe)" else base
    }
    fun jogueiLabels(t: JSONObject): List<String> = jogueiEm(t).map(::rotuloJoguei).filter { it.isNotEmpty() }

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
        "PS" to "PS1", "PS2" to "PS2", "PSP" to "PSP", "NDS" to "DS", "3DS" to "3DS",
        "ARCADE" to "Arcade", "FC" to "NES", "SFC" to "SNES", "MD" to "Mega Drive", "SMS" to "Master System", "GG" to "Game Gear", "GB" to "Game Boy",
        "GBC" to "Game Boy Color", "GBA" to "Game Boy Advance", "N64" to "Nintendo 64", "PCE" to "PC Engine", "PCECD" to "PC Engine CD")
    /**
     * Consoles de um card, igual a core/consoles.py: onde ele existe (`onde_roda`, tenho ou quero), o código da ROM, a fonte `rom:X` e as entradas de coleção
     * (`edicoes` de tipo "item" com `rom: rom:X`). Entrada de versão e sistema fora do retrô (PS1, PS2…) não contam.
     */
    /** PS1…Wii pelo nome da plataforma do card (os Desejados vêm sem código), igual a core/consoles.sistema_da_plataforma. */
    private val PLATAFORMA_SISTEMA = mapOf("sony - playstation" to "PS", "playstation" to "PS", "playstation 1" to "PS", "sony - playstation 2" to "PS2",
        "playstation 2" to "PS2", "sony - psp" to "PSP", "psp" to "PSP", "nintendo - nintendo ds" to "NDS", "nintendo ds" to "NDS", "nintendo - 3ds" to "3DS",
        "nintendo 3ds" to "3DS", "nintendo - gamecube" to "NGC", "gamecube" to "NGC", "nintendo - wii" to "WII", "wii" to "WII")
    fun sistemaDaPlataforma(p: String?): String? = PLATAFORMA_SISTEMA[p.orEmpty().trim().lowercase()]
    private fun noFiltro(c: String) = retro(c) || c in ENTRE_GERACOES
    fun consoles(code: String, tracking: JSONObject, plataforma: String = ""): Set<String> {
        val modernas = existe(tracking).map { it.first }.toMutableSet()
        val out = mutableSetOf<String>()
        if (noFiltro(code)) out += code
        listOf(plataforma, tracking.optString("plataforma")).mapNotNull(::sistemaDaPlataforma).forEach { out += it }
        tracking.optJSONArray("fontes")?.let { f -> for (i in 0 until f.length()) f.optString(i).takeIf { it.startsWith("rom:") }?.removePrefix("rom:")?.takeIf(::noFiltro)?.let { out += it } }
        Edicoes.lista(tracking).filter { it.tipo == "item" }.forEach { e -> e.rom?.removePrefix("rom:")?.takeIf(::retro)?.let { out += it } }
        // 11/12/2026: onde jogou sem ter (Xbox 360, celular, retrô emulado…) e a compra na loja do celular (fonte `celular`), como core/consoles.de_card.
        val extras = mutableSetOf<String>()
        for (p in jogueiPlataformas(tracking)) when {
            p in PLATAFORMAS.map { it.first } -> modernas += p
            noFiltro(p) && p !in setOf("3DS", "NGC", "WII") -> out += p
            EXTRAS_JOGUEI.any { it.first == p } -> extras += p
        }
        if (CELULAR in fontes(tracking)) extras += CELULAR
        return (PLATAFORMAS.map { it.first }.filter { it in modernas } + out.filter { it !in modernas } + EXTRAS_JOGUEI.map { it.first }.filter { it in extras }).toCollection(LinkedHashSet())
    }
    /** Card Android nativo com posse (core/sortear._pool_celular): plataforma Android, não oculto, fora do que é só desejo. */
    fun androidNativo(plataforma: String, tracking: JSONObject): Boolean {
        if (plataforma.trim().lowercase() !in setOf("mobile", "android") || tracking.optBoolean("oculto")) return false
        val fontes = tracking.optJSONArray("fontes") ?: return false
        val lista = (0 until fontes.length()).map { fontes.optString(it) }
        return lista.isNotEmpty() && !lista.all { it.startsWith("wishlist:") }
    }
    /**
     * [jogavel]: tem ROM retrô para baixar ou já no aparelho. O grupo "Dá para jogar no celular" (S1, igual a core/sortear._pool_celular) só sorteia o que abre de fato:
     * ROM retrô no Drive ou no aparelho (nunca PS1…Wii nem console moderno) e jogo Android nativo com posse.
     */
    fun noGrupo(grupo: Grupo, code: String, tracking: JSONObject, jogavel: Boolean = false, plataforma: String = ""): Boolean {
        val jogar = tracking.optJSONObject("jogar")
        return when (grupo) {
            Grupo.RETRO -> retro(code)
            Grupo.CELULAR -> (jogavel && retro(code)) || androidNativo(plataforma, tracking)
            Grupo.ENTRE -> entreGeracoes(code, tracking)
            Grupo.QUERO -> !retro(code) && jogar?.optString("estado") == "quero" && existe(tracking).any { it.first in setOf("switch", "ps4") }
            Grupo.TENHO -> !retro(code) && jogar?.optString("estado") == "tenho" && jogar.optString("plataforma") in setOf("ps4", "xbox", "pc")
            Grupo.TODOS -> true
        }
    }

    private val FONTE_PLATAFORMA = mapOf("wishlist:switch" to "switch", "switch" to "switch", "wishlist:psn" to "ps4", "psn" to "ps4", "wishlist:xbox" to "xbox", "xbox" to "xbox",
        "wishlist:steam" to "pc", "steam" to "pc", "wishlist:switch2" to "switch2", "switch2" to "switch2")
    /** Lojas de PC do "tenho em" (Steam, Epic…), para os cartões Steam e PC da tela Sistemas. */
    fun lojasPc(t: JSONObject): Set<String> = t.optJSONArray("tenho_em")?.let { a -> (0 until a.length()).mapNotNull { a.optJSONObject(it) }
        .filter { it.optString("plataforma") == "pc" }.map { it.optString("loja").ifEmpty { it.optString("rotulo") } }.toSet() } ?: emptySet()
    fun plataformaDaFonte(fonte: String): String? = FONTE_PLATAFORMA[fonte] ?: if (fonte.startsWith("heroic:")) "pc" else null
    /** Onde o Victor tem o jogo (core/onde_roda.tenhos): fontes de posse e o "tenho em…" marcado; `celular` = comprado na loja do celular. */
    fun tenhoEm(tracking: JSONObject): Set<String> {
        val out = mutableSetOf<String>()
        tracking.optJSONArray("fontes")?.let { f -> for (i in 0 until f.length()) f.optString(i).takeUnless { it.startsWith("wishlist:") || it.startsWith("rom:") }?.let { (if (it == CELULAR) CELULAR else plataformaDaFonte(it))?.let(out::add) } }
        val j = tracking.optJSONObject("jogar")
        if (j?.optString("estado") == "tenho" && (j.optString("plataforma") in PLATAFORMAS.map { it.first } || j.optString("plataforma") == CELULAR)) out += j.optString("plataforma")
        return out
    }
    /** Onde o desejo vale (core/filtro._quero_plataformas): onde o jogo existe, ou a plataforma escolhida. */
    fun queroEm(tracking: JSONObject): Set<String> {
        val j = tracking.optJSONObject("jogar")
        val efetivo = if (tracking.has("fontes")) estadoEfetivo(tracking) else j?.optString("estado").orEmpty()
        if (efetivo != "quero") return emptySet()
        val onde = existe(tracking).map { it.first }.toSet()
        return onde.ifEmpty { j?.optString("plataforma")?.takeIf { it.isNotEmpty() }?.let { setOf(it) } ?: emptySet() }
    }
    /** Maior tamanho (GB) entre as plataformas, para a ordem "tamanho". */
    fun maiorGb(tracking: JSONObject): Double {
        val m = tracking.optJSONObject("onde_roda") ?: return 0.0
        return m.keys().asSequence().maxOfOrNull { m.optJSONObject(it)?.takeIf { e -> e.has("gb") && !e.isNull("gb") }?.optDouble("gb") ?: 0.0 } ?: 0.0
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
