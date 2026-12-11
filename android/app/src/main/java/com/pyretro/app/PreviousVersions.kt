package com.pyretro.app

import java.util.UUID

/**
 * Versões anteriores guardadas na mesma pasta como `.pyretro-previous-<ms>-<uuid>-<nome>` (saves, estados e playlists).
 * Ficam só as [KEEP] mais recentes de cada arquivo; as mais antigas são apagadas depois de cada nova versão.
 */
object PreviousVersions {
    const val KEEP=10
    private val pattern=Regex("\\.pyretro-previous-([0-9]+)-[0-9a-f-]{36}-(.+)")
    fun name(original:String)=".pyretro-previous-${System.currentTimeMillis()}-${UUID.randomUUID()}-$original"
    /** Dos nomes de uma pasta, as versões de [original] além das [keep] mais recentes (as mais antigas primeiro). */
    fun excess(names:Collection<String>,original:String,keep:Int=KEEP):List<String> =
        names.mapNotNull { label -> pattern.matchEntire(label)?.takeIf { it.groupValues[2]==original }?.let { m -> m.groupValues[1].toLongOrNull()?.let { label to it } } }
            .sortedWith(compareByDescending<Pair<String,Long>> { it.second }.thenByDescending { it.first })
            .drop(keep).map { it.first }.reversed()
}
