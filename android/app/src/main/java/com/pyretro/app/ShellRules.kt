package com.pyretro.app

/** Desejados: filtro por loja (Todos + as lojas que existem na lista). */
object WishRules {
    fun stores(items: List<WishItem>) = ExtrasRules.STORES.keys.filter { s -> items.any { it.source == s } }
    fun filter(items: List<WishItem>, source: String) = if (source.isBlank()) items else items.filter { it.source == source }
    fun subtitle(item: WishItem) = subtitle(listOf(item))
    /** Um jogo em mais de uma loja (Steam e Xbox) é um card só: as lojas vão juntas, na ordem fixa das lojas. */
    fun subtitle(group: List<WishItem>) = (listOf(storesLabel(group), group.firstOrNull()?.genre.orEmpty()).filter { it.isNotBlank() }.joinToString(" · ")) + " · na sua lista de desejos"
    fun storesLabel(group: List<WishItem>) = group.sortedBy { ExtrasRules.STORES.keys.indexOf(it.source) }.joinToString(" · ") { ExtrasRules.STORES.getValue(it.source) }
    /** Itens por jogo (mesmo id), na ordem em que os jogos aparecem; dentro do grupo, na ordem das lojas. */
    fun groups(items: List<WishItem>): List<List<WishItem>> = items.groupBy { it.id }.values.map { g -> g.sortedBy { ExtrasRules.STORES.keys.indexOf(it.source) } }
    /** A busca dos Desejados filtra a própria lista (nome sem acento nem caixa). */
    fun busca(lista: List<Game>, q: String): List<Game> = if (q.isBlank()) lista else lista.filter { GameLogic.normalized(it.name).contains(GameLogic.normalized(q)) }
    /** "Sem loja": card quero sem nenhuma fonte `wishlist:*` (Jamboree, Wylde Flowers…). */
    const val SEM_LOJA = "none"
    fun lojaLabel(s: String) = if (s == SEM_LOJA) "Sem loja" else ExtrasRules.STORES.getValue(s)
    /** Lojas do painel: as que têm jogo, mais "Sem loja" quando há quero sem wishlist. */
    fun lojas(items: List<WishItem>, semLoja: List<Game>): List<String> = stores(items) + (if (semLoja.isNotEmpty()) listOf(SEM_LOJA) else emptyList())
    /** Cards dos Desejados (todo quero): jogos com wishlist (um por jogo) e quero sem wishlist, por nome; o filtro "Sem loja" fica só com estes. */
    fun desejados(wish: List<Game>, semLoja: List<Game>, items: List<WishItem>, store: String): List<Game> = when (store) {
        "" -> (wish + semLoja).sortedBy { it.name.lowercase() }
        SEM_LOJA -> semLoja
        else -> { val ids = idsOf(items, store); wish.filter { it.id in ids } }
    }
    /** Ids dos jogos que passam no filtro de loja ("" = todas). */
    fun idsOf(items: List<WishItem>, source: String): Set<String> = filter(items, source).map { it.id }.toSet()
}

/** Tudo o que a tela Situação e opções mostra, já lido (fora da thread principal). */
data class StatusInfo(
    val readyGames: Int = 0, val catalogSize: Int = 0, val catalogAt: Long = 0, val folderProblems: List<String> = emptyList(),
    val serverBlank: Boolean = true, val online: Boolean = false, val driveConnected: Boolean = false, val driveEmail: String = "",
    val rootFolder: FolderAccess = FolderAccess.UNSELECTED, val retroarchFolder: FolderAccess = FolderAccess.UNSELECTED,
    val pending: Int = 0, val lastSyncAt: Long = 0, val downloads: Int = 0, val failedDownloads: Int = 0, val pausedDownloads: Int = 0,
    val version: String = "",
    /** Aparelhos cujo diário (segmento) não deu para ler na última sincronização: o recebimento deles está parado. */
    val journalUnreadable: List<String> = emptyList(),
    /** Aparelhos com manifesto de saves ilegível na última comparação de saves. */
    val savesUnreadable: List<String> = emptyList(),
    /** Última sincronização da Biblioteca em segundo plano que falhou (texto do erro); vazio quando a última deu certo. */
    val syncProblem: String = "",
    /** Falhas registradas neste celular ([Falhas]), da mais nova para a mais antiga (A0 do plano 0.9). */
    val falhas: List<String> = emptyList(),
    /** As dos outros aparelhos (o PC), vindas da nuvem ([CloudFalhas]). */
    val falhasOutros: List<FalhasDe> = emptyList(),
)

object SituationRules {
    fun attention(i: StatusInfo) = GridRules.attention(i.pending, i.failedDownloads, i.folderProblems.size, 0) + i.journalUnreadable.size + i.savesUnreadable.size
    fun buttonLabel(i: StatusInfo) = GridRules.statusLabel(attention(i))

    fun notebook(i: StatusInfo) = when {
        i.serverBlank -> "Endereço não configurado."
        i.online -> "Online para transmissões e manutenção do PC."
        else -> "Offline. Biblioteca local, jogos do celular e acesso direto ao Drive continuam disponíveis."
    }
    /** Histórico, não pendência: não entra na contagem do botão Situação. */
    fun falhas(i: StatusInfo) = lista(i.falhas, "Nenhuma falha registrada neste celular.")
    /** (título, texto) por aparelho; sem nada publicado, nenhuma seção. */
    fun falhasOutros(i: StatusInfo) = i.falhasOutros.map { "Falhas registradas · ${it.nome}" to lista(it.falhas, "Nenhuma.") }
    private fun lista(falhas: List<String>, nenhuma: String) = when (falhas.size) {
        0 -> nenhuma
        1 -> "1 mais recente:\n" + falhas.single()
        else -> "${falhas.size} mais recentes, da mais nova para a mais antiga:\n" + falhas.joinToString("\n")
    }
    fun drive(i: StatusInfo) = if (i.driveConnected) "Conectada: ${i.driveEmail.ifBlank { "conta Google" }}. ROMs do Drive baixam direto, sem o notebook." else "Conta Google não conectada."
    /** Linha das Opções sobre o acesso por caminho (09/12/2026); sem ele, tudo segue pelo seletor de pasta. */
    fun acessoDireto(ligado: Boolean, pasta: String) =
        if (ligado) "Acesso a todos os arquivos: ligado. ROMs lidas e gravadas direto em $pasta (o seletor fica de reserva)."
        else "Acesso a todos os arquivos: desligado. As ROMs passam pelo seletor de pasta do Android."
    fun folder(access: FolderAccess) = when (access) {
        FolderAccess.READ_WRITE -> "✓ pronta"; FolderAccess.READ_ONLY -> "somente leitura"; FolderAccess.RESELECT -> "permissão expirada"; FolderAccess.UNSELECTED -> "não escolhida"
    }
    fun local(i: StatusInfo, date: (Long) -> String) = "${i.readyGames} jogo(s) prontos para jogar · ${i.catalogSize} no catálogo (${if (i.catalogAt > 0) date(i.catalogAt) else "ainda não"})." +
        if (i.folderProblems.isEmpty()) "" else "\nNão foi possível ler: ${i.folderProblems.joinToString()}."
    fun tracking(i: StatusInfo, date: (Long) -> String) =
        (if (i.pending == 0) "Tudo enviado. Última sincronização: ${if (i.lastSyncAt > 0) date(i.lastSyncAt) else "ainda não"}." else "${i.pending} alteração(ões) guardada(s) neste celular para enviar pela nuvem.") +
            (if (i.syncProblem.isBlank()) "" else "\nAtenção: ${i.syncProblem}") + unreadable(i)
    /**
     * Revisão da rodada 1, #3 e #4: diário ou manifesto de saves ilegível na nuvem parava o aparelho sem nada na tela.
     * O diário de um aparelho ilegível segura só as mudanças dele (o resto e o envio seguem); o manifesto bloqueia baixar e esquecer saves.
     */
    fun unreadable(i: StatusInfo) =
        (if (i.journalUnreadable.isEmpty()) "" else "\nAtenção: diário ilegível na nuvem (${i.journalUnreadable.joinToString()}): as mudanças desse aparelho não chegam aqui até o arquivo ser refeito; o resto sincroniza.") +
            (if (i.savesUnreadable.isEmpty()) "" else "\nAtenção: manifesto de saves ilegível (${i.savesUnreadable.joinToString()}): baixar e esquecer saves ficam bloqueados; só sobe o que mudou neste celular.")
    fun downloads(i: StatusInfo) = if (i.downloads == 0) "Fila vazia." else "${i.downloads} na fila · ${i.failedDownloads} com falha · ${i.pausedDownloads} pausado(s)."
}

/** Clientes de transmissão que o Início oferece (antes a aba Stream). */
data class StreamClient(val label: String, val pkg: String)
object StreamRules {
    val clients = listOf(StreamClient("Xbox · XBXPlay", "com.grill.xbxplay"), StreamClient("PC · Moonlight", "com.limelight"), StreamClient("PS4 · Chiaki", "com.gameblabla.chiaki"))
}
