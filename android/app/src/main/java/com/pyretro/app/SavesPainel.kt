package com.pyretro.app

/**
 * Saves por jogo, em vez de por arquivo. Mesma regra de `core/saves_painel.py`: o nome vem do arquivo (RetroArch) ou do ID do título (PSP), e o jogo
 * mostra a pior situação entre os arquivos dele. Aqui não há tela nem disco, para a regra ter teste.
 */
object SavesPainel {
    /** Sem conexão: só se sabe que o save está neste celular. */
    const val OFFLINE="offline"
    /** Pior primeiro. */
    val ORDEM=listOf("conflict","pull","forget","push",OFFLINE,"same")
    private val estado=Regex("\\.state(\\d+|\\.auto)?(\\.png)?$",RegexOption.IGNORE_CASE)
    private val titulo=Regex("^[A-Z]{4}[0-9]{5}")

    private val sistemas=Plataformas.textos.values.toSet()

    data class Dono(val chave:String,val nome:String,val code:String)
    data class Arquivo(val group:String,val item:CloudItem) { val chave get()="$group/${item.path}" }
    data class Jogo(val chave:String,val nome:String,val code:String,val arquivos:List<Arquivo>) {
        val situacao get()=arquivos.first().item.action
        val outros get()=chave.startsWith("outros:")
        val pendente get()=situacao!="same" && situacao!=OFFLINE
    }

    fun donoDe(group:String,path:String):Dono {
        val partes=path.split('/');val arquivo=partes.last()
        if(group.startsWith("psp-")) { val id=titulo.find(partes.first())?.value ?: partes.first();return Dono("PSP:$id",id,"PSP") }
        val code=if(partes.size>1)partes.first() else ""
        // Pasta que não é de sistema (ex.: Backup) não vira um "jogo" por arquivo.
        if(code.isNotEmpty() && code !in sistemas)return Dono("outros:$code","Pasta $code","")
        val label=if(group=="retro-states")arquivo.replace(estado,"") else arquivo.substringBeforeLast('.')
        return Dono("$code:$label",label,code)
    }

    /** [nomes] = {chave: nome na Biblioteca}; sem ele vale o nome do arquivo. */
    fun jogos(itens:List<Arquivo>,nomes:Map<String,String> = emptyMap()):List<Jogo> =
        itens.groupBy { donoDe(it.group,it.item.path).chave }.map { (chave,arquivos) ->
            val dono=donoDe(arquivos.first().group,arquivos.first().item.path)
            Jogo(chave,nomes[chave] ?: dono.nome,dono.code,arquivos.sortedWith(compareBy({ ordem(it.item.action) },{ it.group!="retro-saves" && it.group!="psp-saves" },{ it.item.path })))
        }.sortedWith(compareBy({ ordem(it.situacao) },{ it.nome.lowercase() }))
    private fun ordem(action:String)=ORDEM.indexOf(action).let { if(it<0)0 else it }

    fun situacao(item:CloudItem):String=when(item.action) {
        "conflict" -> "Conflito: escolha uma versão"
        "pull" -> if(item.local==null)"Só na nuvem" else "Versão nova na nuvem"
        "forget" -> "Esquecido em outro aparelho"
        "push" -> "Falta enviar para a nuvem"
        OFFLINE -> "Neste celular · nuvem não consultada"
        else -> "Em dia"
    }

    fun tipo(group:String,path:String):String {
        val arquivo=path.substringAfterLast('/')
        if(group=="retro-states")estado.find(arquivo)?.let { m ->
            val n=m.groupValues[1];val imagem=if(m.groupValues[2].isEmpty())"" else " · imagem"
            return (if(n.isEmpty())"Estado 0" else if(n.equals(".auto",true))"Estado automático" else "Estado $n")+imagem
        }
        return if(group=="psp-states")"Estado · $arquivo" else if(group=="psp-saves")path else "Save · $arquivo"
    }

    fun aparelho(device:String,proprio:String)=if(device==proprio)"este celular" else if(device.startsWith("android") || device.startsWith("celular"))"outro celular" else device
}
