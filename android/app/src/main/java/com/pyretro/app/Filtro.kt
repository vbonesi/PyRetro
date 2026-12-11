package com.pyretro.app

/**
 * Filtro único da Biblioteca (S3, plano de 27/11/2026), espelho de core/filtro.py: quatro seções combinadas por E; dentro de cada uma, as opções marcadas por OU.
 * `onde`: "aqui" (neste aparelho), moderno (switch ps4 xbox pc switch2) ou "retro:CODE". `situacao`: tenho quero joguei jogando nao_comecei finalizado.
 * `favoritos` é só do app (sem equivalente no servidor).
 */
data class Filtro(val onde: Set<String> = emptySet(), val situacao: Set<String> = emptySet(), val genero: Set<String> = emptySet(), val q: String = "",
    val ordem: String = "nome", val favoritos: Boolean = false, val semOutra: Boolean = false) {
    val vazio get() = onde.isEmpty() && situacao.isEmpty() && genero.isEmpty() && q.isBlank() && !favoritos
    fun alterna(secao: String, valor: String): Filtro = when (secao) {
        "onde" -> copy(onde = onde.toggle(valor)); "situacao" -> copy(situacao = situacao.toggle(valor)); "genero" -> copy(genero = genero.toggle(valor)); else -> this
    }
    private fun Set<String>.toggle(v: String) = if (v in this) this - v else this + v
    /** Texto para guardar (rememberSaveable e preferências). */
    fun codifica(): String = listOf(onde.joinToString(","), situacao.joinToString(","), genero.joinToString("|"), q, ordem, if (favoritos) "1" else "0", if (semOutra) "1" else "0").joinToString("\u0001")
    companion object {
        fun decodifica(texto: String?): Filtro {
            val p = (texto ?: return Filtro()).split("\u0001"); if (p.size != 6 && p.size != 7) return Filtro()
            fun set(s: String, sep: String) = s.split(sep).filter { it.isNotEmpty() }.toSet()
            return Filtro(set(p[0], ","), set(p[1], ","), set(p[2], "|"), p[3], p[4].takeIf { it in ORDENS.map { o -> o.first } } ?: "nome", p[5] == "1", p.getOrNull(6) == "1")
        }
        val ORDENS = listOf("nome" to "A–Z", "nota" to "Nota", "tamanho" to "Tamanho", "plataforma" to "Plataforma")
        /** A Biblioteca não tem "Quero": o que é quero mora só nos Desejados (contrato S3, 29/11/2026). */
        val SITUACOES_BIBLIOTECA = listOf("tenho" to "Tenho", "joguei" to "Joguei", "jogando" to "Jogando", "nao_comecei" to "Não comecei", "finalizado" to "Finalizado")
        val SITUACOES = listOf("tenho" to "Tenho", "quero" to "Quero", "joguei" to "Joguei", "jogando" to "Jogando", "nao_comecei" to "Não comecei", "finalizado" to "Finalizado")
        val MODERNAS = OndeRoda.PLATAFORMAS.map { it.first }.toSet()
    }
}

/** Contagens do painel: total e quantos cards entrariam em cada opção, com as outras seções aplicadas. */
data class Contagens(val total: Int, val onde: Map<String, Int>, val situacao: Map<String, Int>, val genero: Map<String, Int>)

object FiltroRules {
    private fun norm(s: String) = GameLogic.normalized(s)
    /** Opções de "onde" na ordem do painel: neste aparelho, os modernos e cada retrô. */
    val OPCOES_ONDE: List<Pair<String, String>> = listOf("aqui" to "Neste aparelho") + OndeRoda.CONSOLES.map { (id, label) -> (if (id in Filtro.MODERNAS) id else "retro:$id") to label }

    fun casaOnde(e: LibEntry, onde: Set<String>): Boolean = onde.isEmpty() || onde.any { o ->
        when { o == "aqui" -> e.aqui; o in Filtro.MODERNAS -> o in e.consoles; o.startsWith("retro:") -> o.removePrefix("retro:") in e.consoles; else -> false }
    }
    fun casaSituacao(e: LibEntry, f: Filtro, situacao: Set<String> = f.situacao): Boolean {
        if (situacao.isEmpty()) return true
        val modernas = f.onde.filter { it in Filtro.MODERNAS }.toSet()
        return situacao.any { s ->
            when (s) {
                "tenho" -> if (modernas.isNotEmpty()) e.tenhoEm.any { it in modernas } else e.tenhoEm.isNotEmpty() || e.retroRom
                "quero" -> if (modernas.isNotEmpty()) e.queroEm.any { it in modernas } else e.queroEm.isNotEmpty()
                // core/filtro._joguei: com plataforma moderna em `onde`, jogou nela sem ter; sem, qualquer "joguei em…" ou a situação "joguei".
                "joguei" -> if (modernas.isNotEmpty()) e.jogueiEm.any { it in modernas } else e.jogueiEm.isNotEmpty() || e.posse == "joguei"
                "jogando" -> e.started && !e.finished
                "nao_comecei" -> !e.started && !e.finished
                "finalizado" -> e.finished
                else -> false
            }
        }
    }
    /** core/filtro.casa_sem_outra: com plataforma moderna em `onde`, tira o card que já tenho em outra plataforma moderna ("Algo no PS4" não traz o que já tenho na Steam). */
    fun casaSemOutra(e: LibEntry, f: Filtro): Boolean {
        val modernas = f.onde.filter { it in Filtro.MODERNAS }.toSet()
        return !(f.semOutra && modernas.isNotEmpty() && (e.tenhoEm - modernas).isNotEmpty())
    }
    /** Biblioteca = tenho + joguei: card "quero" fica só nos Desejados (contrato S3, listas por situação). */
    fun biblioteca(entries: List<LibEntry>) = entries.filter { it.posse != "quero" }
    fun casaGenero(e: LibEntry, genero: Set<String>) = genero.isEmpty() || e.genre in genero
    fun casaQ(e: LibEntry, q: String) = q.isBlank() || norm(e.name).contains(norm(q))

    /** [ignorar] solta uma seção ("onde", "situacao" ou "genero"): é como cada seção conta as suas opções. */
    fun aplicar(entries: List<LibEntry>, f: Filtro, ignorar: String? = null): List<LibEntry> = entries.filter { e ->
        (ignorar == "onde" || casaOnde(e, f.onde)) && (ignorar == "situacao" || casaSituacao(e, f)) && (ignorar == "genero" || casaGenero(e, f.genero)) && casaSemOutra(e, f) &&
            casaQ(e, f.q) && (!f.favoritos || e.favorite)
    }

    fun contagens(entries: List<LibEntry>, f: Filtro): Contagens {
        val baseOnde = aplicar(entries, f, "onde")
        val onde = OPCOES_ONDE.associate { (id, _) -> id to baseOnde.count { casaOnde(it, setOf(id)) } }.filter { (id, n) -> n > 0 || id in f.onde }
        val baseSit = aplicar(entries, f, "situacao")
        val situacao = Filtro.SITUACOES.associate { (id, _) -> id to baseSit.count { casaSituacao(it, f, setOf(id)) } }
        val genero = aplicar(entries, f, "genero").filter { it.genre.isNotBlank() }.groupingBy { it.genre }.eachCount().toSortedMap(compareBy { norm(it) })
        return Contagens(aplicar(entries, f).size, onde, situacao, genero)
    }

    /** Chaves na ordem do filtro; a ordem só ordena (nota e tamanho: maior primeiro, sem dado por último). */
    fun ordenar(lista: List<LibEntry>, ordem: String): List<String> {
        val c = java.text.Collator.getInstance(java.util.Locale.forLanguageTag("pt-BR")).apply { strength = java.text.Collator.PRIMARY }
        val porNome = Comparator<LibEntry> { a, b -> c.compare(a.name, b.name).takeIf { it != 0 } ?: c.compare(a.platform, b.platform) }
        val cmp = when (ordem) {
            "nota" -> compareByDescending<LibEntry> { it.nota ?: -1.0 }.then(porNome)
            "tamanho" -> compareByDescending<LibEntry> { it.gb }.then(porNome)
            "plataforma" -> Comparator<LibEntry> { a, b -> c.compare(a.platform, b.platform) }.then(porNome)
            else -> porNome
        }
        return lista.sortedWith(cmp).map { it.key }
    }
    fun chaves(entries: List<LibEntry>, f: Filtro) = ordenar(aplicar(entries, f), f.ordem)

    /** Um card da seleção; entradas de coleção ([fora]) nunca saem, só cards. */
    fun sortear(entries: List<LibEntry>, f: Filtro, fora: Set<String> = emptySet(), rnd: java.util.Random = java.util.Random()): String? =
        aplicar(entries, f).filter { it.key !in fora }.let { if (it.isEmpty()) null else it[rnd.nextInt(it.size)].key }

    private val PASSOS = listOf(emptySet(), setOf("jogando"), setOf("nao_comecei"), setOf("finalizado"))
    /** LB/RB: gira pela situação (tudo, jogando, não comecei, finalizado); outra combinação volta ao início da volta. */
    fun passoSituacao(atual: Set<String>, delta: Int): Set<String> {
        val i = PASSOS.indexOf(atual).takeIf { it >= 0 } ?: 0
        return PASSOS[(i + delta + PASSOS.size) % PASSOS.size]
    }

    /** Rótulo de uma opção para as fichas do topo. */
    fun rotulo(secao: String, valor: String): String = when (secao) {
        "onde" -> OPCOES_ONDE.firstOrNull { it.first == valor }?.second ?: valor
        "situacao" -> Filtro.SITUACOES.firstOrNull { it.first == valor }?.second ?: valor
        "sem_outra" -> "Sem o que já tenho em outro"
        else -> valor
    }
    fun fichas(f: Filtro): List<Pair<String, String>> =
        f.onde.map { "onde" to it } + f.situacao.map { "situacao" to it } + f.genero.map { "genero" to it } + (if (f.favoritos) listOf("favoritos" to "favoritos") else emptyList()) + (if (f.semOutra) listOf("sem_outra" to "sem_outra") else emptyList())

    class Atalho(val id: String, val rotulo: String, val filtro: Filtro, val desejados: Boolean = false)
    /** Iguais a core/filtro.ATALHOS. */
    val ATALHOS = listOf(
        Atalho("aqui", "Jogar agora aqui", Filtro(onde = setOf("aqui"), situacao = setOf("jogando", "nao_comecei"))),
        Atalho("switch", "Algo no Switch hoje", Filtro(onde = setOf("switch"), semOutra = true)),
        Atalho("ps4", "Algo no PS4", Filtro(onde = setOf("ps4"), semOutra = true)),
        Atalho("xbox", "Algo no Xbox", Filtro(onde = setOf("xbox"), situacao = setOf("tenho"))),
        Atalho("pc", "Algo no PC", Filtro(onde = setOf("pc"), situacao = setOf("tenho"))),
        Atalho("desejos", "Da lista de desejos", Filtro(situacao = setOf("quero")), desejados = true),
        Atalho("retro", "Retrô aleatório", Filtro(onde = OndeRoda.CONSOLES.map { it.first }.filter { it !in Filtro.MODERNAS && it !in OndeRoda.ENTRE_GERACOES }.map { "retro:$it" }.toSet())),
        Atalho("continuar", "Continuar", Filtro(situacao = setOf("jogando"))))
}
