package com.pyretro.app

/**
 * Save de PSP como conjunto: cada save é uma pasta, e misturar datas pode estragá-lo. Mesma regra de `core/saves_conjunto.py`
 * (casos em tests/fixtures/saves_conjunto_casos.json): um *ponto* junta as trocas feitas de uma vez e traz a pasta como estava logo antes delas.
 */
object SavesConjunto {
    /** Entre duas trocas da mesma sincronização. */
    private const val JUNTAS=300_000L
    /** A data de gravação pode vir arredondada. */
    private const val FOLGA=2_000L

    /** Datas em milissegundos; [saiu] = quando deixou de ser a em uso (ou foi fixada). */
    data class Versao(val id:String,val saiu:Long,val gravado:Long,val fixada:Boolean)
    data class Historico(val atual:Long?,val versoes:List<Versao>)
    /** [versao] nula = a em uso. [incerto]: não há cópia daquela data, e vai a mais próxima. [naTroca]: mudou neste ponto. */
    data class Linha(val nome:String,val versao:String?,val gravado:Long,val incerto:Boolean,val naTroca:Boolean)
    data class Ponto(val id:String,val saiu:Long,val gravado:Long,val fixada:Boolean,val linhas:List<Linha>)

    /** A pasta do conjunto a que o arquivo pertence; nula quando o save é um arquivo só. */
    fun pasta(group:String,path:String):String? = if(group=="psp-saves" && path.count { it=='/' }==1)path.substringBefore('/') else null

    /** O mais recente primeiro. */
    fun pontos(arquivos:Map<String,Historico>):List<Ponto> {
        class Grupo(val id:String,val desde:Long) { var ate=desde;val versoes=hashMapOf<String,Versao>() }
        val grupos=mutableListOf<Grupo>()
        arquivos.flatMap { (nome,h) -> h.versoes.map { nome to it } }.sortedWith(compareBy({ it.second.saiu },{ it.first },{ it.second.id })).forEach { (nome,v) ->
            if(grupos.isEmpty() || v.saiu-grupos.last().ate>JUNTAS || nome in grupos.last().versoes)grupos.add(Grupo(v.id,v.saiu))
            grupos.last().let { it.ate=v.saiu;it.versoes[nome]=v }
        }
        return grupos.map { g ->
            val linhas=arquivos.toSortedMap().mapNotNull { (nome,h) ->
                val certa=g.versoes[nome]
                val v=certa ?: h.versoes.filter { it.saiu>g.ate }.minByOrNull { it.saiu }
                val gravado=v?.gravado ?: h.atual ?: return@mapNotNull null
                Linha(nome,v?.id,gravado,certa==null && gravado>g.ate+FOLGA,certa!=null)
            }
            Ponto(g.id,g.desde,linhas.filter { !it.incerto }.maxOf { it.gravado },linhas.all { g.versoes[it.nome]?.fixada==true },linhas)
        }.reversed()
    }

    // --- Conflito: a escolha também é da pasta inteira ---------------------------------------------------------------------------
    /** Uma versão da pasta na nuvem: de quem é, quando foi enviada (segundos) e o conteúdo de cada arquivo. */
    data class Lado(val devices:List<String>,val at:Long,val versoes:Map<String,String>)

    /** Uma por aparelho, a mais recente primeiro. Arquivo que o aparelho não tem entre as versões atuais entra com a mais recente. */
    fun lados(itens:List<CloudItem>):List<Lado> {
        val achados=mutableListOf<Lado>()
        for(aparelho in itens.filter { it.action=="conflict" }.flatMap { it.heads.values.flatten() }.toSortedSet()) {
            val versoes=linkedMapOf<String,String>();var at=0L
            for(i in itens) {
                if(i.heads.isEmpty())continue
                val dele=i.heads.filterValues { aparelho in it }.keys
                versoes[i.path]=recente(i,dele.ifEmpty { i.heads.keys });at=maxOf(at,dele.maxOfOrNull { i.sentAt[it] ?: 0L } ?: 0L)
            }
            if(itens.all { (versoes[it.path] ?: it.local)==it.local })continue
            val igual=achados.indexOfFirst { it.versoes==versoes }
            if(igual>=0)achados[igual]=achados[igual].let { it.copy(devices=it.devices+aparelho,at=maxOf(it.at,at)) } else achados.add(Lado(listOf(aparelho),at,versoes))
        }
        return achados.sortedByDescending { it.at }
    }
    fun recente(item:CloudItem,shas:Collection<String> = item.heads.keys):String = shas.maxWith(compareBy({ item.sentAt[it] ?: 0L },{ it }))

    /** O que pode andar sozinho: numa pasta com conflito, os outros arquivos esperam a escolha, senão o save ficaria com metade de cada aparelho. */
    fun segurar(group:String,itens:List<CloudItem>):List<CloudItem> {
        val presas=itens.filter { it.action=="conflict" }.mapNotNull { pasta(group,it.path) }.toSet()
        return itens.filter { it.action=="conflict" || it.action=="same" || pasta(group,it.path) !in presas }
    }
}
