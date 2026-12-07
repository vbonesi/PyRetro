package com.pyretro.app
import java.io.File

/**
 * Logos dos cartões da tela Sistemas (R6): `PyRetro-Nuvem/logos/<chave>.png` no Drive, fora do Git (o repositório é público).
 * O PC usa os `.svg` da mesma pasta (core/logos.py); o celular usa os `.png` (o Compose não desenha SVG sem biblioteca).
 * Sem a pasta, o cache esvazia e a tela volta às silhuetas.
 */
object CloudLogos {
    const val PASTA="logos"
    const val MAX_BYTES=512*1024
    val CHAVE=Regex("^[a-z0-9]{1,16}$")
    private val PNG=byteArrayOf(0x89.toByte(),0x50,0x4E,0x47,0x0D,0x0A,0x1A,0x0A)
    data class Resultado(val baixados:List<String>,val removidos:List<String>,val recusados:List<String>)

    fun valido(chave:String,dados:ByteArray)=CHAVE.matches(chave) && dados.size in 1..MAX_BYTES && dados.size>=8 && dados.copyOfRange(0,8).contentEquals(PNG)
    fun disponiveis(cache:File):Set<String> = cache.listFiles()?.filter { it.isFile && it.name.endsWith(".png") }?.map { it.name.removeSuffix(".png") }?.filter { CHAVE.matches(it) }?.toSet() ?: emptySet()
    fun arquivo(cache:File,chave:String):File? = if(!CHAVE.matches(chave)) null else File(cache,"$chave.png").takeIf { it.isFile }

    fun sincronizar(store:CloudStorage,cache:File):Resultado {
        val remotos=store.list("$PASTA/").mapNotNull { e ->
            val nome=e.path.substringAfterLast('/');val chave=nome.removeSuffix(".png")
            if(e.path=="$PASTA/$nome" && nome.endsWith(".png") && CHAVE.matches(chave) && e.size in 1..MAX_BYTES.toLong()) chave to e else null
        }.toMap()
        cache.mkdirs()
        val baixados=mutableListOf<String>();val recusados=mutableListOf<String>()
        for((chave,e) in remotos.toSortedMap()) {
            val destino=File(cache,"$chave.png")
            if(destino.isFile && destino.length()==e.size)continue
            val dados=store.get(e.path)
            if(!valido(chave,dados)) { recusados+=chave;continue }
            val tmp=File(cache,"$chave.tmp");tmp.writeBytes(dados);check(tmp.renameTo(destino))
            baixados+=chave
        }
        val removidos=((disponiveis(cache)-remotos.keys)+recusados).filter { File(cache,"$it.png").delete() }.sorted()
        return Resultado(baixados,removidos,recusados)
    }
}
