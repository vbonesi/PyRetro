package com.pyretro.app

/** O que a ficha precisa saber do jogo e do aparelho para escolher ações; sem Android. */
data class GameFacts(
    val key: String, val id: String, val code: String, val platform: String, val rom: Boolean,
    val onPhone: Boolean, val queued: Boolean, val linked: Boolean, val downloadable: Boolean, val pcLocal: Boolean, val drive: Boolean,
    val online: Boolean, val driveConnected: Boolean, val streamPackage: String?,
    val duckStation: Boolean = false, val coverTarget: Boolean = false, val pinned: Boolean = false, val favorite: Boolean = false,
    /** "tenho", "quero" ou "" (contrato S3); [tenhoLabels] = consoles onde tem; [ondeLabels] = plataformas onde o jogo existe (`onde_roda`). */
    val posse: String = "", val tenhoLabels: List<String> = emptyList(), val ondeLabels: List<String> = emptyList(),
    /** Onde jogou sem ter ("Xbox 360 (pirata)", "Celular (grátis)"…), de `joguei_em`. */
    val jogueiLabels: List<String> = emptyList(),
) {
    /** Jogo de PC: o único que o Moonlight abre (instalado no notebook ou plataforma PC). */
    val pc get() = pcLocal || Regex("\\b(pc|windows|steam|epic|gog)\\b", RegexOption.IGNORE_CASE).containsMatchIn(platform)
    val semRom get() = code.isEmpty() && !key.startsWith("local:")
    val waiting get() = rom && !onPhone && queued
    val retro get() = OndeRoda.retro(code)
    /** Fora do retrô o card não oferece download: mostra onde o jogo existe. */
    val canDownload get() = rom && retro && (linked || downloadable)
}

/** Ações da ficha; o [id] é o nome estável da ação. */
enum class GameAction(val id: String) {
    PLAY("play"), QUEUE("queue"), DOWNLOAD("download"), STREAM("stream"), MOONLIGHT("moonlight"), DRIVE_SEARCH("drive-search"),
    SAVES("saves"), ADD_LIBRARY("add-library"), DUCKSTATION("duckstation"), OTHER_ROM("other-rom"), DRIVE_PICK("drive-pick"),
    TEXTURES("textures"), EDIT("edit"), COVER("cover"), REMOVE("remove"), DRAW("draw");
    companion object { fun of(id: String?) = values().firstOrNull { it.id == id } }
}

object GameRules {
    const val XBOX = "com.grill.xbxplay"

    /** A próxima coisa que faz sentido para o jogo: uma só ação principal, com o texto do PC. */
    fun primary(f: GameFacts): Pair<GameAction, String>? = when {
        f.onPhone -> GameAction.PLAY to "▶ Jogar neste celular"
        f.waiting -> GameAction.QUEUE to "⬇ Na fila · ver downloads"
        f.canDownload -> GameAction.DOWNLOAD to "⬇ Baixar para este celular"
        f.streamPackage != null -> GameAction.STREAM to "Transmitir do Xbox · XBXPlay"
        f.semRom && f.pc -> GameAction.MOONLIGHT to "Jogar no notebook · Moonlight"
        f.semRom -> null // console: sem stream, só [hint]
        f.rom && f.retro -> GameAction.DRIVE_SEARCH to "Procurar a ROM no Drive"
        else -> null
    }

    /** Texto no lugar da ação principal em card de console (sem ROM, sem Moonlight): onde jogar (tenho) ou onde comprar/baixar (quero). */
    fun hint(f: GameFacts): String? {
        if (primary(f) != null || !f.semRom) return null
        return when {
            f.posse == "quero" -> "Onde comprar ou baixar: " + f.ondeLabels.joinToString(" · ").ifBlank { "plataforma ainda não definida" }
            f.posse == "tenho" -> "Jogue no " + (f.tenhoLabels.firstOrNull() ?: f.platform.ifBlank { "console" })
            else -> null
        }
    }

    fun state(f: GameFacts): String = when {
        f.onPhone -> "Neste celular"
        f.waiting -> "Na fila de downloads"
        f.canDownload -> "Pronto para baixar" + when {
            !f.online && f.driveConnected -> " do Drive (conta Google)"
            f.pcLocal -> " do notebook"
            f.drive -> " do Drive"
            else -> " do arquivo vinculado"
        }
        f.streamPackage != null -> "Console · transmita do aparelho"
        f.pcLocal -> "Instalado no notebook"
        f.rom && !f.retro -> "Sem ROM no Drive · veja onde jogar"
        f.posse == "quero" -> "Quero jogar"
        f.posse == "joguei" -> "Já joguei" + if (f.jogueiLabels.isNotEmpty()) " no " + f.jogueiLabels.joinToString(" · ") else ""
        f.posse == "tenho" -> "Tenho" + if (f.tenhoLabels.isNotEmpty()) " no " + f.tenhoLabels.joinToString(" · ") else ""
        else -> "Só no catálogo"
    }

    /** Frases de apoio sob a ação principal. */
    fun notes(f: GameFacts): List<String> = listOfNotNull(
        "Abrir o jogo direto não é possível: escolha-o no console depois de conectar.".takeIf { f.streamPackage != null },
        "O notebook não tem esta ROM. Escolha o arquivo no Drive uma vez; depois o download é direto.".takeIf { f.rom && f.retro && !f.onPhone && !f.waiting && !f.linked && !f.downloadable },
        ("Joguei também no " + f.jogueiLabels.joinToString(" · ")).takeIf { f.posse != "joguei" && f.jogueiLabels.isNotEmpty() },
    )

    /** Fileira secundária (visível): saves, capa, editar, texturas… O que é raro vai para [more]. */
    fun secondary(f: GameFacts): List<GameAction> = listOfNotNull(
        GameAction.SAVES.takeIf { f.rom },
        GameAction.COVER.takeIf { f.coverTarget },
        GameAction.EDIT.takeIf { f.id.isNotBlank() },
        GameAction.TEXTURES.takeIf { f.code in setOf("PS", "PSP") },
        GameAction.ADD_LIBRARY.takeIf { f.id.isBlank() && f.rom },
    )

    /** Menu "⋯ Mais". */
    fun more(f: GameFacts): List<GameAction> = listOfNotNull(
        GameAction.MOONLIGHT.takeIf { f.rom && f.pcLocal && f.code != "NDS" },
        GameAction.DUCKSTATION.takeIf { f.code == "PS" && f.duckStation },
        GameAction.OTHER_ROM.takeIf { f.rom && f.retro },
        GameAction.DRIVE_PICK.takeIf { f.rom && f.retro },
        GameAction.REMOVE.takeIf { f.onPhone || f.drive },
    )

    fun label(action: GameAction) = when (action) {
        GameAction.SAVES -> "Saves"
        GameAction.COVER -> "Trocar capa"
        GameAction.EDIT -> "✎ Editar dados"
        GameAction.TEXTURES -> "Texturas HD"
        GameAction.ADD_LIBRARY -> "Adicionar à Biblioteca"
        GameAction.MOONLIGHT -> "Jogar no notebook · Moonlight"
        GameAction.DUCKSTATION -> "Abrir DuckStation · escolher jogo"
        GameAction.OTHER_ROM -> "Usar outra ROM deste celular"
        GameAction.DRIVE_PICK -> "Escolher o arquivo no Drive"
        GameAction.REMOVE -> "Remover…"
        GameAction.DRAW -> "Sortear novamente"
        else -> action.id
    }

    fun playedLabel(minutes: Long) = if (minutes <= 0) null else if (minutes >= 60) "${minutes / 60}h${"%02d".format(minutes % 60)} no celular" else "$minutes min no celular"
}
