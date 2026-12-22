package com.pyretro.app

/** Jogos do catálogo em cache ligados às ROMs das pastas do celular; [problems] são as pastas que não deu para ler. */
class LoadedGames(val games: List<Game>, val problems: List<String>)

/** Catálogo ligado às ROMs das pastas do celular; fora da thread principal. */
fun LibraryStore.loadGames(catalog: List<Game> = cached()): LoadedGames {
    val problems = mutableListOf<String>()
    val roms = folders.keys.flatMap { code -> runCatching { files(code) }.getOrElse { problems.add(folders.getValue(code)); emptyList() } }
    return LoadedGames(bind(catalog, roms), problems)
}

/** Entrada da Biblioteca/Início a partir do jogo e do progresso guardado no celular. */
fun LibraryStore.entryOf(game: Game): LibEntry = entryOf(game, cloudLibrary.game(game.id))

/** Entradas de uma lista inteira com a Biblioteca já lida ([rows] por id), não duas consultas por jogo. */
fun LibraryStore.entriesOf(games: List<Game>, rows: Map<String, org.json.JSONObject> = cloudLibrary.rows()): List<LibEntry> =
    games.map { entryOf(it, rows[it.id]) }

private fun LibraryStore.entryOf(game: Game, row: org.json.JSONObject?): LibEntry {
    // favorite antes: tracking() pode acrescentar pendências ao próprio registro.
    val favorito = favorite(game, row)
    val t = tracking(game, row)
    return LibEntry(game.key, game.name, game.platform, game.localUri != null, t.optBoolean("iniciado"), t.optBoolean("finalizado"), favorito,
        TrackingRules.value(t, "nota") as Double?, game.genre, Edicoes.lista(t).joinToString(" ") { it.nome }, OndeRoda.consoles(game.code, t, game.platform),
        OndeRoda.tenhoEm(t), OndeRoda.queroEm(t), romAqui(game) || OndeRoda.androidNativo(game.platform, t), retroRom(game), OndeRoda.maiorGb(t),
        OndeRoda.posse(t, rom = retroRom(game) || game.localUri != null || game.downloadable),
        OndeRoda.fontes(t).toSet(), OndeRoda.lojasPc(t), OndeRoda.jogueiPlataformas(t))
}
/** ROM que o celular abre, no aparelho ou pronta para baixar: o que "Neste aparelho" conta. */
private fun romAqui(game: Game) = OndeRoda.baixa(game.code) && (game.downloadable || game.localUri != null)
/** O mesmo só no retrô, onde ter a ROM vale como "tenho". */
private fun retroRom(game: Game) = OndeRoda.retro(game.code) && (game.downloadable || game.localUri != null)
