package com.pyretro.app

/**
 * Acesso direto por caminho ("Acesso a todos os arquivos", 09/12/2026). Converte entre o documentId do provedor
 * de armazenamento do Android ("primary:Jogos/SFC/x.sfc") e o caminho real ("/storage/emulated/0/Jogos/SFC/x.sfc"),
 * para que fixações, fila, playlists e lixeira reconheçam o mesmo arquivo nos dois modos.
 */
object LocalPaths {
    const val AUTHORITY = "com.android.externalstorage.documents"
    const val PRIMARY = "/storage/emulated/0"

    /** documentId → caminho; null se não for um documentId local válido. */
    fun path(documentId: String): String? = runCatching { PlaylistRules.path(documentId).trimEnd('/') }.getOrNull()

    /** Caminho → documentId no formato do provedor (memória interna ou cartão); fora disso, "path:<caminho>". */
    fun documentId(path: String): String {
        val clean = path.replace(Regex("/+"), "/").trimEnd('/')
        if (clean == PRIMARY || clean.startsWith("$PRIMARY/")) return "primary:" + clean.removePrefix(PRIMARY).trimStart('/')
        Regex("^/storage/([^/]+)(/.*)?$").matchEntire(clean)?.let { m ->
            val volume = m.groupValues[1]
            if (volume != "emulated" && volume != "self") return volume + ":" + m.groupValues[2].trimStart('/')
        }
        return "path:$clean"
    }

    /** Nome válido para um único arquivo ou pasta (sem separador nem "."/".."). */
    fun safeName(name: String) = name.isNotEmpty() && name !in listOf(".", "..") && !name.contains('/') && !name.contains('\\')
}
