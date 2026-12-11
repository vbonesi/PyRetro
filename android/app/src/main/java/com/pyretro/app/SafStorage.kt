package com.pyretro.app

import android.net.Uri
import android.provider.DocumentsContract
import java.io.File
import java.security.MessageDigest
import java.util.UUID

/**
 * Operações locais limitadas à concessão SAF, com publicação e histórico. Endereços file:// (modo "Acesso a todos os
 * arquivos", 09/12/2026) seguem as mesmas regras por caminho, sem passar pelo provedor de documentos do Android.
 */
class SafStorage(private val store:LibraryStore,private val maxBytes:Long=512L*1024*1024) {
    private val resolver=store.context.contentResolver
    private fun isPath(uri:Uri)=uri.scheme=="file"
    private fun file(uri:Uri)=File(requireNotNull(uri.path))
    fun hash(file:File):String=file.inputStream().use { input ->
        val digest=MessageDigest.getInstance("SHA-256");val buffer=ByteArray(1024*1024)
        while(true) { val n=input.read(buffer);if(n<0)break;digest.update(buffer,0,n) }
        digest.digest().joinToString("") { "%02x".format(it) }
    }
    fun read(uri:Uri,max:Long):ByteArray {
        val output=java.io.ByteArrayOutputStream();val buffer=ByteArray(65536)
        resolver.openInputStream(uri).use { input -> requireNotNull(input);while(true) { val n=input.read(buffer);if(n<0)break;require(output.size().toLong()+n<=max) { "Arquivo excede o limite de leitura." };output.write(buffer,0,n) } }
        return output.toByteArray()
    }
    fun hash(bytes:ByteArray):String=MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }
    private fun size(uri:Uri):Long = if(isPath(uri))file(uri).length()
        else resolver.query(uri,arrayOf(DocumentsContract.Document.COLUMN_SIZE),null,null,null)?.use { c -> if(c.moveToFirst())c.getLong(0) else -1L } ?: -1L
    fun fingerprint(uri:Uri):SyncFile {
        fun metadata():Pair<Long,Long> = if(isPath(uri))file(uri).let { require(it.isFile) { "Arquivo desapareceu." };it.length() to it.lastModified() }
            else resolver.query(uri,arrayOf(DocumentsContract.Document.COLUMN_SIZE,DocumentsContract.Document.COLUMN_LAST_MODIFIED),null,null,null)?.use { c -> require(c.moveToFirst()) { "Arquivo desapareceu." };c.getLong(0) to c.getLong(1) } ?: error("Sem permissão para ler o arquivo.")
        val before=metadata();require(before.first<=maxBytes) { "Arquivo excede o limite deste grupo." }
        val digest=MessageDigest.getInstance("SHA-256");var total=0L
        resolver.openInputStream(uri).use { source -> requireNotNull(source);val buffer=ByteArray(1024*1024);while(true) { val n=source.read(buffer);if(n<0)break;total+=n;require(total<=maxBytes);digest.update(buffer,0,n) } }
        require(metadata()==before && total==before.first) { "Arquivo mudou durante a leitura. Feche o emulador e analise novamente." }
        return SyncFile(uri,digest.digest().joinToString("") { "%02x".format(it) },total,before.second)
    }
    fun children(root:Uri,parent:Uri):Map<String,Uri> {
        val result=linkedMapOf<String,Uri>()
        if(isPath(parent)) {
            val list=file(parent).listFiles() ?: error("Pasta indisponível: ${parent.path}. Confira o acesso a todos os arquivos.")
            for(child in list.sortedBy { it.name })result[child.name]=Uri.fromFile(child)
            return result
        }
        val query=DocumentsContract.buildChildDocumentsUriUsingTree(root,store.documentId(parent))
        resolver.query(query,arrayOf(DocumentsContract.Document.COLUMN_DISPLAY_NAME,DocumentsContract.Document.COLUMN_DOCUMENT_ID),null,null,null)?.use { c -> while(c.moveToNext()) { val name=c.getString(0);require(name !in result) { "Dois arquivos têm o mesmo nome; análise cancelada." };result[name]=DocumentsContract.buildDocumentUriUsingTree(root,c.getString(1)) } } ?: error("Selecione novamente a pasta: permissão indisponível.")
        return result
    }
    fun isDirectory(uri:Uri):Boolean = if(isPath(uri))file(uri).isDirectory else resolver.getType(uri)==DocumentsContract.Document.MIME_TYPE_DIR
    /** Subpasta [name] de [parent]; devolve o endereço criado ou null. */
    fun mkdir(parent:Uri,name:String):Uri? {
        require(LocalPaths.safeName(name))
        if(isPath(parent)) { val dir=File(file(parent),name);return if(dir.isDirectory || dir.mkdir())Uri.fromFile(dir) else null }
        return DocumentsContract.createDocument(resolver,parent,DocumentsContract.Document.MIME_TYPE_DIR,name)
    }
    /** Renomeia na mesma pasta; devolve o novo endereço ou null. */
    fun rename(uri:Uri,name:String):Uri? {
        require(LocalPaths.safeName(name))
        if(isPath(uri)) { val from=file(uri);val to=File(from.parentFile,name);if(to.exists())return null;return if(from.renameTo(to))Uri.fromFile(to) else null }
        return DocumentsContract.renameDocument(resolver,uri,name)
    }
    /** Apaga as versões `.pyretro-previous-*` de [name] além das [PreviousVersions.KEEP] mais recentes. Falha aqui não desfaz a publicação. */
    fun pruneHistory(root:Uri,parent:Uri,name:String) {
        runCatching { val files=children(root,parent);PreviousVersions.excess(files.keys,name).forEach { label -> files[label]?.let { runCatching { delete(it) } } } }
    }
    fun delete(uri:Uri):Boolean = if(isPath(uri))file(uri).delete() else DocumentsContract.deleteDocument(resolver,uri)
    fun folder(root:Uri,create:Boolean):Uri? {
        if(isPath(root)) {
            val dir=file(root)
            if(dir.isDirectory)return root
            if(!create)return null
            require(dir.mkdirs() || dir.isDirectory) { "Não foi possível criar a pasta ${dir.path}." };return root
        }
        require(root.authority==LocalPaths.AUTHORITY) { "Escolha uma pasta local." }
        val granted=DocumentsContract.getTreeDocumentId(root);val target=store.documentId(root)
        require(target==granted || target.startsWith(granted+"/"))
        var current=DocumentsContract.buildDocumentUriUsingTree(root,granted)
        for(part in target.removePrefix(granted).trimStart('/').split('/').filter { it.isNotEmpty() }) {
            val found=children(root,current)[part]
            if(found!=null)current=found else {
                if(!create)return null
                current=DocumentsContract.createDocument(resolver,current,DocumentsContract.Document.MIME_TYPE_DIR,part) ?: error("Não foi possível criar a pasta.")
            }
        }
        return current
    }
    fun publish(root:Uri,parent:Uri,name:String,temp:File,expected:String,expectedLocal:String?,onStage:(Uri)->Unit={}) {
        require(isPath(root) || root.authority==LocalPaths.AUTHORITY)
        require(isPath(root)==isPath(parent))
        require(LocalPaths.safeName(name))
        // Sem reler o recebido aqui (A7): a cópia na pasta é conferida contra [expected] logo depois, o que cobre os dois.
        val length=temp.length()
            val existing=children(root,parent)[name]
            require(existing?.let { fingerprint(it).sha256 }==expectedLocal) { "Arquivo local mudou depois da análise." }
            val stage=(if(isPath(parent))File(file(parent),".pyretro-stage-${UUID.randomUUID()}").let { require(it.createNewFile()) { "Não foi possível preparar o arquivo." };Uri.fromFile(it) }
                else DocumentsContract.createDocument(resolver,parent,"application/octet-stream",".pyretro-stage-${UUID.randomUUID()}")) ?: error("Não foi possível preparar o arquivo.")
            var previous:Uri?=null;var published=false
            try {
                onStage(stage)
                resolver.openOutputStream(stage,"w").use { output -> requireNotNull(output);temp.inputStream().use { it.copyTo(output,1024*1024) } }
                require(fingerprint(stage).sha256==expected) { "Cópia local incompleta ou arquivo recebido corrompido." }
                val latest=children(root,parent)[name]
                require(latest?.let { fingerprint(it).sha256 }==expectedLocal) { "Arquivo mudou antes da conclusão." }
                if(latest!=null) {
                    previous=rename(latest,PreviousVersions.name(name)) ?: error("Não foi possível preservar a versão anterior.")
                    require(fingerprint(previous).sha256==expectedLocal) { "Arquivo mudou ao guardar a versão anterior." }
                }
                require(children(root,parent)[name]==null) { "Outro processo criou o arquivo; versões preservadas." }
                val ready=rename(stage,name) ?: error("Não foi possível concluir o arquivo.")
                // Renomear não toca o conteúdo já conferido: basta o nome e o tamanho (antes era a 3ª leitura do arquivo inteiro).
                require(store.displayName(ready)==name && size(ready)==length) { "Destino mudou; confira as versões preservadas na pasta." };published=true
            } finally {
                if(!published) {
                    runCatching { delete(stage) }
                    if(previous!=null && children(root,parent)[name]==null)runCatching { rename(previous,name) }
                }
            }
            // Histórico limitado: só as 10 versões anteriores mais recentes deste arquivo ficam na pasta.
            if(published && previous!=null)pruneHistory(root,parent,name)
    }
}
