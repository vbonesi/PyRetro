package com.pyretro.app

object PlaylistRules {
    fun path(documentId:String):String {
        val parts=documentId.split(':',limit=2)
        require(parts.size==2 && parts[0].isNotEmpty() && parts[1].split('/').none { it in listOf(".","..") } && !parts[1].contains('\\'))
        return (if(parts[0]=="primary")"/storage/emulated/0/" else "/storage/${parts[0]}/")+parts[1]
    }
    /** As pastas guardadas ("RetroArch|ROMs") são as mesmas de agora? [key] iguala o endereço do seletor e o por caminho. */
    fun sameRoots(stored:String?,root:String,roms:String,key:(String)->String):Boolean {
        val parts=stored?.split('|') ?: return false
        return parts.size==2 && key(parts[0])==key(root) && key(parts[1])==key(roms)
    }
    /** Só remove entradas da raiz e do sistema escolhidos; outras ficam intactas. */
    fun removed(existing:List<String>,local:Set<String>,root:String,extensions:Set<String>):Set<String> = existing.filter { path ->
        path.startsWith(root.trimEnd('/')+"/") && path.substringAfterLast('.').lowercase() in extensions && path !in local
    }.toSet()
}
