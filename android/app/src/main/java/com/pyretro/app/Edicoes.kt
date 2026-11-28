package com.pyretro.app

import org.json.JSONObject

/**
 * Cards unificados (F2b, 28/11/2026), espelho de core/edicoes.py. O card que fica traz `tipo_card` ("versao" ou "colecao"),
 * `edicoes` (cada entrada: id, nome, plataforma, tipo, fontes, rom, progresso) e `ids_antigos`. Sem Android.
 */
data class Edicao(val nome: String, val plataforma: String, val tipo: String, val rom: String?, val progresso: String) {
    /** Sistema retrô da entrada: o `rom:` dela ou, quando o servidor o zerou (ROM saiu do Drive), o sistema que a plataforma original indica. */
    val codigoRetro: String? get() = rom?.removePrefix("rom:")?.takeIf { OndeRoda.retro(it) } ?: Edicoes.PLATAFORMA_RETRO[plataforma.trim().lowercase()]
}

object Edicoes {
    val PLATAFORMA_RETRO = mapOf("nes" to "FC", "famicom" to "FC", "snes" to "SFC", "super nintendo" to "SFC", "gb" to "GB", "game boy" to "GB", "gbc" to "GBC", "game boy color" to "GBC",
        "gba" to "GBA", "game boy advance" to "GBA", "n64" to "N64", "nintendo 64" to "N64", "mega drive" to "MD", "genesis" to "MD", "master system" to "SMS", "game gear" to "GG",
        "pc engine" to "PCE", "turbografx-16" to "PCE", "pc engine cd" to "PCECD")
    fun colecao(tracking: JSONObject) = tracking.optString("tipo_card") == "colecao"
    fun versao(tracking: JSONObject) = tracking.optString("tipo_card") == "versao"

    fun lista(tracking: JSONObject): List<Edicao> {
        val a = tracking.optJSONArray("edicoes") ?: return emptyList()
        return (0 until a.length()).mapNotNull { a.optJSONObject(it) }.map { e ->
            Edicao(e.optString("nome"), e.optString("plataforma").takeUnless { e.isNull("plataforma") }.orEmpty(), e.optString("tipo"),
                e.optString("rom").takeIf { !e.isNull("rom") && it.startsWith("rom:") }, progresso(e.optJSONObject("progresso")))
        }
    }

    /** "finalizado · nota 8,5 · 3h": só o que o card absorvido tinha. */
    fun progresso(p: JSONObject?): String {
        if (p == null) return ""
        val partes = mutableListOf<String>()
        if (p.optBoolean("platinado")) partes += "platinado" else if (p.optBoolean("finalizado")) partes += "finalizado" else if (p.optBoolean("iniciado")) partes += "iniciado"
        if (p.has("nota") && !p.isNull("nota")) partes += "nota " + TrackingRules.label(p.optDouble("nota"))
        if (p.has("observacoes") && p.optString("observacoes").isNotBlank()) partes += "com observações"
        return partes.joinToString(" · ")
    }

    /** Código de sistema retrô de uma entrada de coleção com ROM (Rondo of Blood PCECD): o card da coleção passa a baixar essa ROM. */
    fun codigoRetro(tracking: JSONObject): String? =
        if (!colecao(tracking)) null else lista(tracking).firstNotNullOfOrNull { it.rom?.removePrefix("rom:")?.takeIf { c -> OndeRoda.retro(c) } }

    /** O jogo jogável de uma entrada de coleção com ROM retrô (ex.: Advance Wars dentro de Advance Wars 1+2): casa código e título entre os jogos carregados, menos o próprio card. */
    fun jogoDaEdicao(games: List<Game>, card: Game, e: Edicao): Game? {
        val code = e.codigoRetro ?: return null
        val alvo = CloudCatalog.titleKey(e.nome)
        return games.filter { it.key != card.key && it.code == code && (it.drive || it.localUri != null) }
            .firstOrNull { CloudCatalog.titleKey(it.name) == alvo || it.aliases.any { a -> CloudCatalog.titleKey(a) == alvo } }
    }

    /**
     * Entradas soltas de ROM retrô (cards sem cadastro, vindos do índice do Drive) que são jogos de dentro de um card de coleção ou versão: chave da entrada ->
     * (card pai, pai é coleção). Os pais vêm da Biblioteca e dos Desejados (Rondo of Blood é do Castlevania Requiem, ainda desejado). Casa por sistema e título.
     */
    fun pais(games: List<Game>, wish: List<Game>): Map<String, Pair<Game, Boolean>> {
        val index = HashMap<Pair<String, String>, Pair<Game, Boolean>>()
        for (card in games.filter { it.id.isNotBlank() } + wish) {
            val t = card.tracking; val col = colecao(t)
            if (!col && !versao(t)) continue
            for (e in lista(t)) {
                val code = e.codigoRetro ?: continue
                index.putIfAbsent(code to CloudCatalog.titleKey(e.nome), card to col)
            }
        }
        if (index.isEmpty()) return emptyMap()
        return games.filter { it.id.isBlank() && OndeRoda.retro(it.code) }.mapNotNull { g -> index[g.code to CloudCatalog.titleKey(g.name)]?.let { g.key to it } }.toMap()
    }

    /** Chaves antigas (`pc:<id>`) -> chave do card que ficou, para favoritos, recentes e tempo seguirem a unificação. */
    fun aliases(games: List<Game>): Map<String, String> = games.filter { it.id.isNotBlank() }.flatMap { g ->
        val ids = g.tracking.optJSONArray("ids_antigos") ?: return@flatMap emptyList()
        (0 until ids.length()).map { ids.optString(it) }.filter { it.isNotBlank() && it != g.id }.map { "pc:$it" to g.key }
    }.toMap()
}
