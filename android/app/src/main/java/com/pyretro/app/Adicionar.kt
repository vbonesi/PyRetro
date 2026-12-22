package com.pyretro.app

import org.json.JSONArray
import org.json.JSONObject

/** Adicionar jogo (28/11/2026): contrato das rotas `/api/adicionar/…` em docs/historico/plano-lista-unica-2026-11-27.md. Sem Android. */
data class Candidato(val igdbId: Long, val nome: String, val ano: String, val plataformas: List<String>, val capa: String)
data class Parente(val id: String, val nome: String, val detalhe: String)
data class Previa(val nome: String, val plataforma: String, val situacao: String, val campos: Map<String, String>, val sinopseLingua: String, val capaUrl: String,
    val onde: List<String>, val mesmo: Parente?, val relacionados: List<Parente>, val faltando: List<String>)
data class Resultado(val id: String, val nome: String, val criado: Boolean, val faltando: List<String>, val unidos: Int, val jogar: String)

object AdicionarRules {
    /** Ordem de sugestão do Victor: Switch primeiro, depois PS4. */
    val CONSOLES = listOf("switch" to "Switch", "ps4" to "PS4", "switch2" to "Switch 2", "xbox" to "Xbox", "pc" to "PC")
    const val PADRAO = "switch"
    val RETRO = listOf("FC", "SFC", "MD", "SMS", "GG", "GB", "GBC", "GBA", "N64", "PCE", "PCECD")
    val LOJAS = listOf("Steam", "Epic", "GOG", "Amazon")
    val SITUACOES = listOf("quero" to "Quero jogar", "tenho" to "Tenho", "joguei" to "Já joguei")

    fun retro(plataforma: String) = plataforma in RETRO
    /** Retrô só entra como posse; o resto aceita as três situações. */
    fun situacoes(plataforma: String) = if (retro(plataforma)) SITUACOES.filter { it.first != "quero" } else SITUACOES
    fun corrigeSituacao(plataforma: String, atual: String) = situacoes(plataforma).firstOrNull { it.first == atual }?.first ?: situacoes(plataforma).first().first

    /** Mensagem de erro do formulário, ou null se pode buscar. */
    fun erro(nome: String, plataforma: String, loja: String, situacao: String): String? = when {
        nome.trim().length < 2 -> "Escreva o nome do jogo."
        plataforma.isBlank() -> "Escolha a plataforma."
        plataforma == "pc" && loja !in LOJAS -> "Escolha a loja do PC (Steam, Epic, GOG ou Amazon)."
        situacao !in situacoes(plataforma).map { it.first } -> "Escolha a situação."
        else -> null
    }
    fun corpo(nome: String, plataforma: String, loja: String, situacao: String): JSONObject =
        JSONObject().put("nome", nome.trim()).put("plataforma", plataforma).put("situacao", situacao).apply { if (plataforma == "pc") put("loja", loja) }

    fun candidatos(json: JSONObject): List<Candidato> {
        val a = json.optJSONArray("candidatos") ?: return emptyList()
        return (0 until a.length()).mapNotNull { a.optJSONObject(it) }.take(5).map { c ->
            Candidato(c.optLong("igdb_id"), c.optString("nome"), c.opt("ano")?.takeUnless { c.isNull("ano") }?.toString().orEmpty(), strings(c.optJSONArray("plataformas")), imagem(c.optString("capa")))
        }
    }
    /** O IGDB às vezes devolve `//images…`; só https carrega. */
    fun imagem(url: String) = if (url.startsWith("//")) "https:$url" else url.takeIf { it.startsWith("https://") }.orEmpty()
    private fun strings(a: JSONArray?) = if (a == null) emptyList() else (0 until a.length()).map { a.optString(it) }.filter { it.isNotBlank() }
    private fun parente(o: JSONObject?, detalhe: String) = o?.let { Parente(it.optString("id"), it.optString("nome"), it.optString(detalhe)) }

    private val NOME_PLATAFORMA = mapOf("switch" to "Switch", "switch2" to "Switch 2", "ps4" to "PS4", "xbox" to "Xbox", "pc" to "PC")
    /** `onde.plataformas` é um mapa {código: {existe, gb, edicao}}: só entram as que existem, com o tamanho quando há. */
    fun onde(map: JSONObject?): List<String> = (NOME_PLATAFORMA.keys + map?.keys()?.asSequence().orEmpty()).distinct().filter { map?.optJSONObject(it)?.optBoolean("existe") == true }.map { k ->
        val gb = map!!.getJSONObject(k).takeUnless { it.isNull("gb") }?.optDouble("gb")?.takeIf { !it.isNaN() }
        (NOME_PLATAFORMA[k] ?: k) + (gb?.let { " ~" + (if (it == Math.floor(it)) it.toLong().toString() else it.toString()) + " GB" } ?: "")
    }
    fun previa(json: JSONObject): Previa {
        val campos = json.optJSONObject("campos") ?: JSONObject()
        val duplicata = json.optJSONObject("duplicata")
        val rel = duplicata?.optJSONArray("relacionados")
        return Previa(json.optString("nome"), json.optString("plataforma"), json.optString("situacao"),
            listOf("genero", "desenvolvedora", "lancamento", "sinopse").associateWith { k -> campos.opt(k)?.takeUnless { campos.isNull(k) }?.toString().orEmpty() }.filterValues { it.isNotBlank() },
            campos.optString("sinopse_lingua"), imagem(json.optString("capa_url")), onde(json.optJSONObject("onde")?.optJSONObject("plataformas")),
            parente(duplicata?.optJSONObject("mesmo"), "plataforma"),
            if (rel == null) emptyList() else (0 until rel.length()).mapNotNull { parente(rel.optJSONObject(it), "relacao") }, strings(json.optJSONArray("faltando")))
    }
    /** Modos que a prévia permite: criar só sem duplicata; atualizar só com o mesmo jogo; unir só com versões relacionadas e sem duplicata. */
    fun modos(p: Previa): List<String> = when {
        p.mesmo != null -> listOf("atualizar")
        p.relacionados.isNotEmpty() -> listOf("criar", "unir")
        else -> listOf("criar")
    }
    fun resultado(json: JSONObject) = Resultado(json.optString("id"), json.optString("nome"), json.optBoolean("criado"), strings(json.optJSONArray("faltando")), json.optInt("unidos"), json.optString("jogar"))
    fun corpoAplicar(base: JSONObject, igdbId: Long, modo: String, alvo: String?): JSONObject =
        JSONObject(base.toString()).put("igdb_id", igdbId).put("modo", modo).apply { if (modo == "atualizar" && alvo != null) put("alvo_id", alvo) }

    val ROTULO_FALTA = mapOf("capa" to "capa", "genero" to "gênero", "desenvolvedora" to "desenvolvedora", "lancamento" to "lançamento", "sinopse" to "sinopse", "sinopse_pt" to "sinopse em português")
    fun faltando(lista: List<String>) = lista.joinToString(", ") { ROTULO_FALTA[it] ?: it }
    fun rotuloModo(modo: String) = when (modo) { "atualizar" -> "Atualizar o card existente"; "unir" -> "Criar e unir as versões"; else -> "Criar o card" }
}

class AdicionarApi(private val store: LibraryStore) {
    fun buscar(corpo: JSONObject) = AdicionarRules.candidatos(JSONObject(store.request("/api/adicionar/buscar", corpo, readTimeout = 120_000)))
    fun preparar(corpo: JSONObject, igdbId: Long) = AdicionarRules.previa(JSONObject(store.request("/api/adicionar/preparar", JSONObject(corpo.toString()).put("igdb_id", igdbId), readTimeout = 180_000)))
    fun aplicar(corpo: JSONObject) = AdicionarRules.resultado(JSONObject(store.request("/api/adicionar/aplicar", corpo, readTimeout = 300_000)))
}
