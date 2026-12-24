package com.pyretro.app
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Falhas na nuvem (A0): cada aparelho publica as suas mais recentes em `PyRetro-Nuvem/falhas/<aparelho>.json` e mostra as dos outros
 * (core/falhas.py no PC). A cópia local das dos outros deixa a Situação mostrá-las sem internet.
 */
data class FalhasDe(val nome:String,val falhas:List<String>)

object CloudFalhas {
    const val PASTA="falhas"
    const val MAX_BYTES=512*1024
    private const val VERSAO=1
    private val lock=Any()

    private fun json(de:FalhasDe)=JSONObject().put("versao",VERSAO).put("nome",de.nome).put("falhas",JSONArray(de.falhas)).toString()

    /** Null para o que não dá para entender, inclusive um formato mais novo que este app. */
    fun ler(texto:String):FalhasDe? = runCatching {
        val raiz=JSONObject(texto);if(raiz.getInt("versao")!=VERSAO)return null
        val linhas=raiz.getJSONArray("falhas")
        FalhasDe(raiz.getString("nome"),(0 until linhas.length()).map { linhas.getString(it) }.take(FalhasRules.MOSTRAR))
    }.getOrNull()

    /** Só envia quando mudou desde o último envio ([marca]); sem falha nenhuma até hoje, nada vai para a nuvem. Devolve se enviou. */
    fun publicar(store:CloudStorage,aparelho:String,minhas:FalhasDe,marca:File):Boolean = synchronized(lock) {
        if(minhas.falhas.isEmpty() && !marca.isFile)return false
        val conteudo=json(minhas)
        if(marca.isFile && marca.readText()==conteudo)return false
        store.put("$PASTA/$aparelho.json",conteudo.toByteArray(),true)
        gravar(marca,conteudo);true
    }

    /** Copia as dos outros aparelhos para [copia]; devolve se mudou. Arquivo ilegível fica de fora, sem esconder os demais. */
    fun buscar(store:CloudStorage,aparelho:String,copia:File):Boolean = synchronized(lock) {
        val outros=store.list(PASTA).map { it.path }.filter { it.endsWith(".json") && it!="$PASTA/$aparelho.json" }.sorted()
            .mapNotNull { caminho -> try { ler(String(store.get(caminho))) } catch(_:CloudNotFound) { null } }
        val texto=outros.joinToString("\n") { json(it) }
        if(texto==(if(copia.isFile)copia.readText() else ""))return false
        gravar(copia,texto);true
    }

    fun guardadas(copia:File):List<FalhasDe> = runCatching { copia.readLines().mapNotNull(::ler) }.getOrDefault(emptyList())

    private fun gravar(arquivo:File,texto:String) {
        val tmp=File(arquivo.path+".tmp");tmp.writeText(texto);check(tmp.renameTo(arquivo))
    }
}
