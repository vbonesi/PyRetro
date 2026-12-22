package com.pyretro.app

import java.util.UUID

/**
 * Versões anteriores guardadas na mesma pasta como `.pyretro-previous-<ms>-<uuid>-<nome>` (saves, estados e playlists).
 * Ficam só as [KEEP] mais recentes de cada arquivo; as mais antigas são apagadas depois de cada nova versão.
 * A versão fixada pelo usuário chama-se `.pyretro-fixada-<ms>-<uuid>-<nome>`: não conta nas [KEEP] e nunca é apagada pela poda.
 */
object PreviousVersions {
    const val KEEP=10
    private const val PREVIOUS="previous"
    private const val PINNED="fixada"
    private val pattern=Regex("\\.pyretro-($PREVIOUS|$PINNED)-([0-9]+)-([0-9a-f-]{36})-(.+)")
    /** [id] não muda ao fixar e soltar. */
    data class Version(val original:String,val created:Long,val uuid:String,val pinned:Boolean) {
        val id get()="$created-$uuid"
        val label get()=".pyretro-${if(pinned)PINNED else PREVIOUS}-$created-$uuid-$original"
    }
    fun name(original:String)=Version(original,System.currentTimeMillis(),UUID.randomUUID().toString(),false).label
    fun pinnedName(original:String,created:Long=System.currentTimeMillis())=Version(original,created,UUID.randomUUID().toString(),true).label
    fun parse(label:String):Version? = pattern.matchEntire(label)?.let { m -> m.groupValues[2].toLongOrNull()?.let { Version(m.groupValues[4],it,m.groupValues[3],m.groupValues[1]==PINNED) } }
    /** Dos nomes de uma pasta, as versões soltas de [original] além das [keep] mais recentes (as mais antigas primeiro). */
    fun excess(names:Collection<String>,original:String,keep:Int=KEEP):List<String> =
        names.mapNotNull { label -> parse(label)?.takeIf { it.original==original && !it.pinned }?.let { label to it.created } }
            .sortedWith(compareByDescending<Pair<String,Long>> { it.second }.thenByDescending { it.first })
            .drop(keep).map { it.first }.reversed()
}
