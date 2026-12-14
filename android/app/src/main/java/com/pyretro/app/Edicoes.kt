package com.pyretro.app

import org.json.JSONObject

/**
 * Cards unificados (F2b, 28/11/2026), espelho de core/edicoes.py. O card que fica traz `tipo_card` ("versao" ou "colecao"),
 * `edicoes` (cada entrada: id, nome, plataforma, tipo, fontes, rom, progresso) e `ids_antigos`. Sem Android.
 */
data class Edicao(val nome: String, val plataforma: String, val tipo: String, val rom: String?, val progresso: String, val id: String? = null, val temRegistro: Boolean = false) {
    /** Jogo de dentro de uma coleção que veio de um card: pode voltar a ser card próprio (Edicoes.separar). */
    val separavel: Boolean get() = tipo == "item" && id != null && temRegistro
    /** Sistema retrô da entrada: o `rom:` dela ou, quando o servidor o zerou (ROM saiu do Drive), o sistema que a plataforma original indica. */
    val codigoRetro: String? get() = rom?.removePrefix("rom:")?.takeIf { OndeRoda.retro(it) } ?: Edicoes.codigoDaPlataforma(plataforma)
}

object Edicoes {
    /** Rótulos curtos que o servidor manda no lugar do texto da loja ("gb", "n64"…); o resto vem de [Plataformas]. */
    private val PLATAFORMA_CURTA = mapOf("gb" to "GB", "gbc" to "GBC", "gba" to "GBA", "n64" to "N64")
    /** Sistema retrô do texto de plataforma (mesma tabela do Python), ou null. */
    fun codigoDaPlataforma(plataforma: String): String? = (Plataformas.codigo(plataforma) ?: PLATAFORMA_CURTA[plataforma.trim().lowercase()])?.takeIf { OndeRoda.retro(it) }
    fun colecao(tracking: JSONObject) = tracking.optString("tipo_card") == "colecao"
    fun versao(tracking: JSONObject) = tracking.optString("tipo_card") == "versao"

    fun lista(tracking: JSONObject): List<Edicao> {
        val a = tracking.optJSONArray("edicoes") ?: return emptyList()
        return (0 until a.length()).mapNotNull { a.optJSONObject(it) }.map { e ->
            Edicao(e.optString("nome"), e.optString("plataforma").takeUnless { e.isNull("plataforma") }.orEmpty(), e.optString("tipo"),
                e.optString("rom").takeIf { !e.isNull("rom") && it.startsWith("rom:") }, progresso(e.optJSONObject("progresso")),
                e.optString("id").takeUnless { e.isNull("id") || it.isBlank() }, e.optJSONObject("registro") != null)
        }
    }

    private val CAMPOS = listOf("nota", "iniciado", "finalizado", "platinado", "tempo", "observacoes", "data_final")
    private val BOOL = setOf("iniciado", "finalizado", "platinado")
    /** Mesmo critério do Python (`not in (None, "", False, 0)`). */
    private fun vazio(v: Any?) = v == null || v == JSONObject.NULL || v == false || v == "" || (v is Number && v.toDouble() == 0.0)

    /**
     * Espelho de core/edicoes.py:separar (12/12/2026): tira da coleção [col] a entrada [entradaId] e devolve (coleção nova, card recriado).
     * O card volta do `registro` com o progresso que a entrada ganhou depois; o ID sai dos `ids_antigos` e as sessões dele saem da coleção.
     * Não muda [col]; quem chama grava os dois juntos.
     */
    fun separar(col: JSONObject, entradaId: String): Pair<JSONObject, JSONObject> {
        require(colecao(col)) { "O card não é uma coleção." }
        val novo = JSONObject(col.toString())
        val ed = novo.optJSONArray("edicoes") ?: org.json.JSONArray()
        val i = (0 until ed.length()).firstOrNull { ed.optJSONObject(it)?.let { e -> e.optString("tipo") == "item" && !e.isNull("id") && e.optString("id") == entradaId } == true }
            ?: throw IllegalArgumentException("A coleção não tem esse jogo.")
        val e = ed.getJSONObject(i)
        val card = e.optJSONObject("registro")?.let { JSONObject(it.toString()) } ?: throw IllegalArgumentException("${e.optString("nome")} não tem card guardado para voltar.")
        card.put("id", entradaId)
        val prog = e.optJSONObject("progresso") ?: JSONObject()
        for (c in CAMPOS) {
            if (prog.has(c)) card.put(c, prog.get(c))
            else if (!vazio(card.opt(c))) card.put(c, if (c in BOOL) false else JSONObject.NULL)
        }
        ed.remove(i)
        val sair = buildSet { add(entradaId); card.optJSONArray("ids_antigos")?.let { a -> for (k in 0 until a.length()) add(a.optString(k)) } }
        novo.optJSONArray("ids_antigos")?.let { a ->
            val ficam = org.json.JSONArray(); for (k in 0 until a.length()) a.optString(k).takeIf { it !in sair }?.let(ficam::put)
            if (ficam.length() == 0) novo.remove("ids_antigos") else novo.put("ids_antigos", ficam)
        }
        val sessoes = novo.optJSONObject("_play_sessions"); val dele = card.optJSONObject("_play_sessions")
        if (sessoes != null && dele != null) { for (k in dele.keys()) sessoes.remove(k); if (sessoes.length() == 0) novo.remove("_play_sessions") }
        val ficamNomes = (0 until ed.length()).mapNotNull { ed.optJSONObject(it) }.filter { it.optString("tipo") == "item" }.map { it.optString("nome") }.toSet()
        val nomes = buildSet { add(card.optString("nome")); card.optJSONArray("nomes_alt")?.let { a -> for (k in 0 until a.length()) add(a.optString(k)) } } - ficamNomes
        novo.optJSONArray("nomes_alt")?.let { a -> val ficam = org.json.JSONArray(); for (k in 0 until a.length()) a.optString(k).takeIf { it !in nomes }?.let(ficam::put); novo.put("nomes_alt", ficam) }
        return novo to card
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
