package com.pyretro.app

/** Saves/estados do RetroArch que pertencem a um jogo, com a pasta por sistema
 *  (`saves/<sistema>/<rom>.srm`, inclusive subpasta do core, como `ARCADE/fbneo/`).
 *  Só sufixo de extensão vale: "Super Mario Bros" não leva "Super Mario Bros. 3.srm".
 *  Arquivos soltos na raiz ficam de fora: o mesmo nome pode ser de outro sistema. */
object SaveRules {
    /** Aviso da prévia de saves quando um manifesto da nuvem não pôde ser lido (revisão da rodada 1, #4); nulo quando todos leram. */
    fun unreadableNotice(bad:Collection<String>,device:String):String? = when {
        bad.isEmpty() -> null
        device in bad -> "Atenção: o manifesto de saves deste celular está na nuvem mas não pôde ser lido: nada será aplicado até ele voltar a ser lido."
        else -> "Atenção: manifesto de saves ilegível de ${bad.sorted().joinToString()}: baixar e esquecer ficam bloqueados; só sobe o que mudou neste celular."
    }
    private val suffix=Regex("[A-Za-z0-9]+(\\.[A-Za-z0-9]+){0,2}")
    fun belongs(path:String,code:String,label:String):Boolean {
        val parts=path.split('/');if(parts.size<2 || parts.first()!=code || label.isBlank())return false
        val name=parts.last();if(!name.startsWith("$label."))return false
        return suffix.matches(name.removePrefix("$label."))
    }
    /** A pasta RetroArch é a raiz (com `saves/` e `states/` dentro). Escolher `saves` ou
     *  `states` levaria a `saves/saves/` e o save do notebook pareceria faltar no celular. */
    fun retroarchFolderProblem(documentId:String):String? {
        val last=documentId.substringAfterLast(':').trimEnd('/').substringAfterLast('/').lowercase()
        return if(last in setOf("saves","states"))"Essa é a pasta \"$last\". Volte um nível e escolha a pasta RetroArch, que contém saves e states." else null
    }
    /** Nome do conteúdo como o RetroArch usa: arquivo sem extensão conhecida. */
    fun label(fileName:String,extensions:Set<String>):String {
        val extension=fileName.substringAfterLast('.',"").lowercase()
        return if(extension in extensions)fileName.substringBeforeLast('.') else fileName
    }
}

/** Saves de PSP por jogo, pelo ID do título (contrato `docs/mobile-save-ids.md`, espelho de
 *  `core/game_save_ids.matches`). O 3DS saiu em 07/12/2026, com o Azahar/Lime3DS. */
object SaveIdRules {
    fun groups(code:String)=if(code=="PSP") listOf("psp-saves","psp-states") else emptyList()
    fun valid(code:String,titleId:String)=code=="PSP" && Regex("[A-Z]{4}[0-9]{5}").matches(titleId)
    fun matches(group:String,path:String,titleId:String):Boolean {
        if(!SyncRules.accepted(group,path))return false
        if(group=="psp-saves" || group=="psp-states")return Regex("[A-Z]{4}[0-9]{5}").matches(titleId) && path.take(9).uppercase()==titleId
        return false
    }
}
