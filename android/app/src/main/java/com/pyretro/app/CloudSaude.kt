package com.pyretro.app
import org.json.JSONObject
import java.io.File

/**
 * Saúde do acervo no celular: o PC confere as ROMs e publica `PyRetro-Nuvem/saude/resumo.json` (core/saude.py:publicar); aqui só se mostra.
 * A cópia local deixa o selo aparecer sem internet.
 */
data class SaudeItem(val nome:String,val detalhe:String)
data class SaudeSecao(val titulo:String,val fazer:String,val itens:List<SaudeItem>)
data class SaudeSelo(val estado:String,val texto:String,val secoes:List<SaudeSecao>) {
    val pendente get()=secoes.isNotEmpty()
    val marca get()=when(estado) { "ok" -> "✓"; "problema" -> "✗"; else -> "!" }
}
data class Saude(val quando:Long=0,val selos:Map<String,SaudeSelo> = emptyMap())

object CloudSaude {
    const val CAMINHO="saude/resumo.json"
    const val MAX_BYTES=512*1024
    private const val VERSAO=1

    /** Null para o que não dá para entender, inclusive um formato mais novo que este app. */
    fun ler(texto:String):Saude? = runCatching {
        val raiz=JSONObject(texto);if(raiz.getInt("versao")!=VERSAO)return null
        val selos=raiz.getJSONObject("selos")
        Saude((raiz.optDouble("quando",0.0).takeIf { !it.isNaN() } ?: 0.0).times(1000).toLong(),selos.keys().asSequence().associateWith { code ->
            val s=selos.getJSONObject(code);val secoes=s.getJSONArray("secoes")
            SaudeSelo(s.getString("estado"),s.getString("texto"),(0 until secoes.length()).map { i ->
                val sec=secoes.getJSONObject(i);val itens=sec.getJSONArray("itens")
                SaudeSecao(sec.getString("titulo"),sec.getString("fazer"),(0 until itens.length()).map { k -> itens.getJSONObject(k).let { SaudeItem(it.getString("nome"),it.optString("detalhe")) } })
            })
        })
    }.getOrNull()

    fun guardada(arquivo:File):Saude = runCatching { ler(arquivo.readText()) }.getOrNull() ?: Saude()

    /** Copia o resumo da nuvem; devolve se mudou. Sem o arquivo lá, os selos somem; um resumo ilegível não troca o que já se tem. */
    fun sincronizar(store:CloudStorage,arquivo:File):Boolean {
        val dados=try { store.get(CAMINHO) } catch(_:CloudNotFound) { return arquivo.delete() }
        if(dados.size>MAX_BYTES || ler(String(dados))==null)return false
        if(arquivo.isFile && arquivo.readBytes().contentEquals(dados))return false
        val tmp=File(arquivo.path+".tmp");tmp.writeBytes(dados);check(tmp.renameTo(arquivo))
        return true
    }

    /** O jogo de um item da lista. O PC manda o nome do cartão ou o do arquivo, e nas repetidas os dois arquivos ("A.gba = B.gba"). */
    fun jogo(games:List<Game>,code:String,item:SaudeItem):Game? {
        val nomes=item.nome.split(" = ").flatMap { listOf(it,it.substringBeforeLast('.')) }.map { it.lowercase() }.toSet()
        val daqui=games.filter { it.code==code }
        return daqui.firstOrNull { it.name.lowercase() in nomes } ?: daqui.firstOrNull { it.romName.isNotBlank() && (it.romName.lowercase() in nomes || it.romName.substringBeforeLast('.').lowercase() in nomes) }
    }
}
