package com.pyretro.app

/**
 * Regras da lixeira antiga de ROMs deste celular. Até a 0.47.1 a remoção "Só deste celular" só renomeava o arquivo; desde a
 * 0.47.2 ela apaga direto, e a lixeira serve para restaurar ou esvaziar o que ficou das versões antigas.
 * Só se apaga o que a própria remoção renomeou: o nome tem de começar com [PREFIX].
 */
object LocalTrash {
    const val PREFIX=".pyretro-trash-"
    fun eligible(name:String)=name.startsWith(PREFIX)
    /** Há registro na lixeira antiga? Só lê as preferências (a tela Lixeira só aparece enquanto houver). */
    fun any(prefs:android.content.SharedPreferences)=prefs.all.keys.any { it.startsWith("rom-trash:") }
    /** Modo caminho: apaga um arquivo da lixeira. true = não está mais lá (apagado agora ou já ausente, com a pasta legível). */
    fun delete(file:java.io.File):Boolean {
        require(eligible(file.name)) { "Arquivo fora da lixeira do PyRetro." }
        if(!file.exists())return file.parentFile?.isDirectory==true
        require(file.isFile) { "A lixeira só apaga arquivos." }
        return file.delete()
    }
}
data class TrashEntry(val record:String,val original:String,val size:Long?)
