package com.pyretro.app

/**
 * Regras da lixeira de ROMs deste celular. A remoção "Só deste celular" apenas renomeia o arquivo; o espaço só volta ao esvaziar.
 * Só se apaga o que a própria remoção renomeou: o nome tem de começar com [PREFIX].
 */
object LocalTrash {
    const val PREFIX=".pyretro-trash-"
    fun eligible(name:String)=name.startsWith(PREFIX)
    /** Modo caminho: apaga um arquivo da lixeira. true = não está mais lá (apagado agora ou já ausente, com a pasta legível). */
    fun delete(file:java.io.File):Boolean {
        require(eligible(file.name)) { "Arquivo fora da lixeira do PyRetro." }
        if(!file.exists())return file.parentFile?.isDirectory==true
        require(file.isFile) { "A lixeira só apaga arquivos." }
        return file.delete()
    }
}
data class TrashEntry(val record:String,val original:String,val size:Long?)
