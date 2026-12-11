package com.pyretro.app

import java.text.Normalizer
import java.security.MessageDigest

object GameLogic {
    // Compiladas uma vez: normalized roda em toda ordenação e busca da lista (~2.800 jogos).
    private val marks = Regex("\\p{M}+")
    private val nonAlnum = Regex("[^a-z0-9]")
    fun normalized(value: String): String = Normalizer.normalize(value, Normalizer.Form.NFD)
        .replace(marks, "").lowercase().replace(nonAlnum, "")
    fun fileLabel(name: String): String = name.substringBeforeLast('.', name)
    fun localKey(code:String,uri:String):String = "local:$code:"+MessageDigest.getInstance("SHA-256").digest(uri.toByteArray()).joinToString("") { "%02x".format(it) }
    fun exactFile(title: String, aliases: List<String>, names: List<String>): String? {
        val wanted = (aliases + title).map(::normalized).toSet()
        return names.filter { normalized(fileLabel(it)) in wanted }.singleOrNull()
    }
    fun progress(field: String, value: Boolean): Map<String, Boolean> {
        val fields = listOf("iniciado", "finalizado", "platinado")
        require(field in fields)
        val index = fields.indexOf(field)
        return fields.filterIndexed { i, _ -> if (value) i <= index else i >= index }.associateWith { value }
    }
    fun offerRemoval(wasFinished:Boolean, isFinished:Boolean, hasLocalRom:Boolean):Boolean = !wasFinished && isFinished && hasLocalRom
    fun remotePackage(platform: String): String? = when(platform) {
        "Xbox", "Xbox One", "Xbox Series S", "Xbox Series X" -> "com.grill.xbxplay"
        else -> null
    }
}
