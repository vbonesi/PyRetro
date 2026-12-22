package com.pyretro.app

import android.net.Uri
import android.provider.DocumentsContract
import org.json.JSONObject
import java.io.File
import java.io.InputStream
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import java.util.UUID

data class SyncFile(val uri:Uri,val sha256:String,val size:Long,val modified:Long)
data class SyncRow(val path:String,val local:SyncFile?,val remote:JSONObject?,val kind:String,var choice:String=kind)
/** [partial]: só os arquivos de um jogo; não substitui o registro da última comparação do grupo. */
data class SyncPlan(val group:String,val rootTag:String,val identity:String,val rows:List<SyncRow>,val partial:Boolean=false)

data class LocalVersion(val group:String,val path:String,val tree:String,val file:SyncFile,val current:String?,val created:Long,val id:String,val pinned:Boolean)

/** Uma pasta de save de PSP: o que está em uso, as versões de cada arquivo e os pontos para onde ela inteira pode voltar. */
class FolderVersions(val group:String,val folder:String,val tree:String,val current:Map<String,SyncFile>,val versions:Map<String,List<LocalVersion>>) {
    val points=SavesConjunto.pontos((current.keys+versions.keys).associateWith { name -> SavesConjunto.Historico(current[name]?.modified,versions[name].orEmpty().map { SavesConjunto.Versao(it.id,it.created,it.file.modified,it.pinned) }) })
    fun file(line:SavesConjunto.Linha):SyncFile = if(line.versao==null)current.getValue(line.nome) else versions.getValue(line.nome).first { it.id==line.versao }.file
    fun size(point:SavesConjunto.Ponto)=point.linhas.sumOf { file(it).size }
    fun changes(point:SavesConjunto.Ponto)=point.linhas.filter { file(it).sha256!=current[it.nome]?.sha256 }
}

class FileSync(private val store:LibraryStore,preferenceName:String=if(store.preferenceName=="pyretro")"file-sync" else store.preferenceName+"-file-sync") {
    private val resolver=store.context.contentResolver
    private val prefs=store.context.getSharedPreferences(preferenceName,0)
    private val limit=512L*1024*1024
    val groups=linkedMapOf("retro-saves" to "RetroArch · saves","retro-states" to "RetroArch · estados","retro-runtime" to "RetroArch · runtime","psp-saves" to "PPSSPP · saves","psp-states" to "PPSSPP · estados")
    fun tree(group:String):Uri? {
        prefs.getString("tree:$group",null)?.let { return Uri.parse(it) }
        val root=when {
            group.startsWith("retro-") -> prefs.getString("retroarch-tree",null)?.let(Uri::parse)
            group.startsWith("psp-") -> store.safTree("PSP")
            else -> null
        } ?: return null
        val suffix=when(group) { "retro-saves" -> "saves";"retro-states" -> "states";"retro-runtime" -> "playlists/logs";"psp-saves" -> "PSP/SAVEDATA";else -> "PSP/PPSSPP_STATE" }
        return DocumentsContract.buildDocumentUriUsingTree(root,store.documentId(root)+"/"+suffix)
    }
    fun setTree(group:String,uri:Uri) {
        require(group=="retroarch" || group in groups)
        require(uri.authority=="com.android.externalstorage.documents") { "Escolha uma pasta local; o notebook é a outra ponta da sincronização." }
        if(group=="retroarch")SaveRules.retroarchFolderProblem(DocumentsContract.getTreeDocumentId(uri))?.let { error(it) }
        prefs.edit().putString(if(group=="retroarch")"retroarch-tree" else "tree:$group",uri.toString()).apply()
    }
    fun retroarchTree():Uri?=prefs.getString("retroarch-tree",null)?.let(Uri::parse)
    fun forget(group:String,path:String,expected:String?) {
        require(SyncRules.accepted(group,path));val file=local(group)[path]
        require(file?.sha256==expected) { "Save mudou depois da prévia; histórico preservado." }
        if(file==null)return
        val name=store.displayName(file.uri)
        require(DocumentsContract.renameDocument(resolver,file.uri,PreviousVersions.name(name))!=null) { "Não foi possível guardar o save no histórico." }
        runCatching { val (root,parent)=parent(group,path);SafStorage(store).pruneHistory(root,parent,name) }
    }
    fun localHistory(group:String):List<LocalVersion> {
        val root=tree(group) ?: error("Escolha a pasta do grupo.");val result=mutableListOf<LocalVersion>()
        fun scan(parent:Uri,prefix:String,depth:Int) {
            require(depth<=16)
            val query=DocumentsContract.buildChildDocumentsUriUsingTree(root,store.documentId(parent))
            resolver.query(query,arrayOf(DocumentsContract.Document.COLUMN_DISPLAY_NAME,DocumentsContract.Document.COLUMN_DOCUMENT_ID,DocumentsContract.Document.COLUMN_MIME_TYPE),null,null,null)?.use { c ->
                while(c.moveToNext()) {
                    val name=c.getString(0);val uri=DocumentsContract.buildDocumentUriUsingTree(root,c.getString(1));val old=PreviousVersions.parse(name)
                    if(old!=null && SyncRules.accepted(group,prefix+old.original)) {
                        val current=children(root,parent)[old.original]?.let(::fingerprint)
                        require(result.size<20000);result.add(LocalVersion(group,prefix+old.original,root.toString(),fingerprint(uri),current?.sha256,old.created,old.id,old.pinned))
                    } else if(!name.startsWith(".pyretro-") && c.getString(2)==DocumentsContract.Document.MIME_TYPE_DIR)scan(uri,prefix+name+"/",depth+1)
                }
            } ?: error("Histórico indisponível: confira a permissão da pasta.")
        }
        folder(group,false)?.let { scan(it,"",0) };return result.sortedByDescending { it.created }
    }
    /** Pasta de um save que já existe; nunca cria nada. */
    private fun existing(group:String,path:String):Pair<Uri,Uri>? {
        require(SyncRules.accepted(group,path)) { "Arquivo não pertence ao grupo." }
        val root=tree(group) ?: error("Escolha a pasta do grupo.");var current=folder(group,false) ?: return null
        for(part in path.split('/').dropLast(1))current=children(root,current)[part] ?: return null
        return root to current
    }
    /** O save em uso, sem ler o resto do grupo. */
    fun current(group:String,path:String):SyncFile? = existing(group,path)?.let { (root,parent) -> children(root,parent)[path.substringAfterLast('/')]?.let(::fingerprint) }
    /** Versões guardadas de um arquivo só, a que saiu de uso por último primeiro. */
    fun versions(group:String,path:String):List<LocalVersion> {
        val (root,parent)=existing(group,path) ?: return emptyList();val files=children(root,parent);val name=path.substringAfterLast('/')
        val current=files[name]?.let(::fingerprint)?.sha256
        return files.mapNotNull { (label,uri) -> PreviousVersions.parse(label)?.takeIf { it.original==name }?.let { LocalVersion(group,path,root.toString(),fingerprint(uri),current,it.created,it.id,it.pinned) } }
            .sortedWith(compareByDescending<LocalVersion> { it.created }.thenByDescending { it.id })
    }
    /** Fixada fica fora da conta das [PreviousVersions.KEEP] e não é apagada pela poda; solta, volta a contar. */
    fun pin(version:LocalVersion,pinned:Boolean) {
        val (root,parent)=existing(version.group,version.path) ?: error("Pasta do save não encontrada.")
        require(root.toString()==version.tree) { "Pasta mudou; abra as versões novamente." }
        val (label,uri)=children(root,parent).entries.firstOrNull { PreviousVersions.parse(it.key)?.let { v -> v.original==version.path.substringAfterLast('/') && v.id==version.id }==true } ?: error("Esta versão não existe mais.")
        val wanted=PreviousVersions.parse(label)!!.copy(pinned=pinned).label
        if(label!=wanted)require(DocumentsContract.renameDocument(resolver,uri,wanted)!=null) { "Não foi possível ${if(pinned)"fixar" else "soltar"} a versão." }
    }
    /** Fixa uma cópia do save em uso. `false` = este conteúdo já estava fixado. */
    fun pinCurrent(group:String,path:String):Boolean {
        val (root,parent)=existing(group,path) ?: error("Não há save em uso para fixar.")
        val file=current(group,path) ?: error("Não há save em uso para fixar.")
        if(versions(group,path).any { it.pinned && it.file.sha256==file.sha256 })return false
        val temp=File.createTempFile("pin-",".tmp",store.context.cacheDir)
        try {
            resolver.openInputStream(file.uri).use { input -> requireNotNull(input);temp.outputStream().use { copyBounded(input,it) } }
            SafStorage(store).publish(root,parent,PreviousVersions.pinnedName(path.substringAfterLast('/')),temp,file.sha256,null)
        } finally { temp.delete() }
        return true
    }
    /** A versão é copiada antes de o save em uso ir para o histórico: a poda pode levar justo ela. */
    fun restoreLocal(version:LocalVersion) {
        require(tree(version.group).toString()==version.tree) { "Pasta mudou; abra o histórico novamente." }
        require(version.current!=version.file.sha256) { "Esta versão já é a que está em uso." }
        val temp=File.createTempFile("restore-",".tmp",store.context.cacheDir)
        try {
            resolver.openInputStream(version.file.uri).use { input -> requireNotNull(input);temp.outputStream().use { copyBounded(input,it) } }
            install(version.group,version.path,temp,version.file.sha256,version.current)
        } finally { temp.delete() }
    }
    // --- Save de PSP: a pasta volta, e é fixada, inteira ([SavesConjunto]) ---------------------------------------------------------
    fun folderVersions(group:String,folder:String):FolderVersions {
        val (root,parent)=existing(group,"$folder/x") ?: error("Pasta do save não encontrada.")
        val current=linkedMapOf<String,SyncFile>();val versions=linkedMapOf<String,MutableList<LocalVersion>>()
        val old=mutableListOf<Pair<PreviousVersions.Version,SyncFile>>()
        for((label,uri) in children(root,parent)) {
            val version=PreviousVersions.parse(label);val name=version?.original ?: label
            if(!SyncRules.accepted(group,"$folder/$name") || SafStorage(store).isDirectory(uri))continue
            if(version==null)current[name]=fingerprint(uri) else old.add(version to fingerprint(uri))
        }
        for((v,file) in old)versions.getOrPut(v.original) { mutableListOf() }.add(LocalVersion(group,"$folder/${v.original}",root.toString(),file,current[v.original]?.sha256,v.created,v.id,v.pinned))
        return FolderVersions(group,folder,root.toString(),current,versions)
    }
    private fun copyOf(file:SyncFile):File = File.createTempFile("set-",".tmp",store.context.cacheDir).also { temp ->
        try { resolver.openInputStream(file.uri).use { input -> requireNotNull(input);temp.outputStream().use { copyBounded(input,it) } } } catch(e:Exception) { temp.delete();throw e }
    }
    private fun pinCopy(group:String,path:String,file:SyncFile,created:Long) {
        val (root,parent)=existing(group,path) ?: error("Pasta do save não encontrada.");val temp=copyOf(file)
        try { SafStorage(store).publish(root,parent,PreviousVersions.pinnedName(path.substringAfterLast('/'),created),temp,file.sha256,null) } finally { temp.delete() }
    }
    /** Fixa uma cópia da pasta em uso; a mesma hora em todos os arquivos é o que os mantém juntos. `false` = já estava fixada. */
    fun pinFolder(group:String,folder:String):Boolean {
        val now=folderVersions(group,folder);require(now.current.isNotEmpty()) { "Não há save em uso para fixar." }
        if(now.points.any { p -> p.fixada && p.linhas.map { it.nome }.toSet()==now.current.keys && now.changes(p).isEmpty() })return false
        val created=System.currentTimeMillis();now.current.forEach { (name,file) -> pinCopy(group,"$folder/$name",file,created) };return true
    }
    /** Fixa ou solta um ponto. O arquivo que não mudou naquela troca ganha cópia própria, para a poda não levar. */
    fun pinPoint(folder:FolderVersions,point:SavesConjunto.Ponto,pinned:Boolean) {
        for(line in point.linhas) {
            if(line.naTroca)pin(folder.versions.getValue(line.nome).first { it.id==line.versao },pinned)
            else if(pinned)pinCopy(folder.group,"${folder.folder}/${line.nome}",folder.file(line),point.saiu+1) // +1: o ponto continua com o mesmo primeiro arquivo, e o mesmo id
        }
    }
    /** Todas as cópias são feitas antes da primeira troca; se um arquivo falhar, os já trocados voltam. Arquivo criado depois continua lá. */
    fun restoreFolder(folder:FolderVersions,point:SavesConjunto.Ponto) {
        require(tree(folder.group).toString()==folder.tree) { "Pasta mudou; abra o histórico novamente." }
        val lines=folder.changes(point);require(lines.isNotEmpty()) { "Esta versão já é a que está em uso." }
        val temps=linkedMapOf<SavesConjunto.Linha,File>();val done=mutableListOf<SavesConjunto.Linha>()
        try {
            for(line in lines)temps[line]=copyOf(folder.file(line))
            for((line,temp) in temps) { install(folder.group,"${folder.folder}/${line.nome}",temp,folder.file(line).sha256,folder.current[line.nome]?.sha256);done.add(line) }
        } catch(e:Exception) {
            val stuck=done.reversed().filter { line -> runCatching { undo(folder,line) }.isFailure }.map { it.nome }
            if(stuck.isNotEmpty())throw IllegalStateException("A pasta ficou incompleta (${stuck.joinToString()}): restaure de novo. Causa: ${e.message}",e)
            throw e
        } finally { temps.values.forEach { it.delete() } }
    }
    private fun undo(folder:FolderVersions,line:SavesConjunto.Linha) {
        val path="${folder.folder}/${line.nome}";val before=folder.current[line.nome]?.sha256
        if(before==null)forget(folder.group,path,folder.file(line).sha256) else restoreLocal(versions(folder.group,path).first { it.file.sha256==before })
    }
    private fun hex(bytes:ByteArray)=bytes.joinToString("") { "%02x".format(it) }
    private fun sha(value:String)=hex(MessageDigest.getInstance("SHA-256").digest(value.toByteArray()))
    private fun fingerprint(uri:Uri):SyncFile {
        fun metadata():Pair<Long,Long> = resolver.query(uri,arrayOf(DocumentsContract.Document.COLUMN_SIZE,DocumentsContract.Document.COLUMN_LAST_MODIFIED),null,null,null)?.use { c -> require(c.moveToFirst()) { "Arquivo desapareceu." };c.getLong(0) to c.getLong(1) } ?: error("Sem permissão para ler o arquivo.")
        val before=metadata();require(before.first<=limit) { "Arquivo maior que 512 MB." }
        val digest=MessageDigest.getInstance("SHA-256");var total=0L
        resolver.openInputStream(uri).use { source -> requireNotNull(source);val buffer=ByteArray(1024*1024);while(true) { val n=source.read(buffer);if(n<0)break;total+=n;require(total<=limit);digest.update(buffer,0,n) } }
        require(metadata()==before && total==before.first) { "Arquivo mudou durante a leitura. Feche o emulador e analise novamente." }
        return SyncFile(uri,hex(digest.digest()),total,before.second)
    }
    private fun children(root:Uri,parent:Uri):Map<String,Uri> {
        val result=linkedMapOf<String,Uri>();val query=DocumentsContract.buildChildDocumentsUriUsingTree(root,store.documentId(parent))
        resolver.query(query,arrayOf(DocumentsContract.Document.COLUMN_DISPLAY_NAME,DocumentsContract.Document.COLUMN_DOCUMENT_ID),null,null,null)?.use { c -> while(c.moveToNext()) { val name=c.getString(0);require(name !in result) { "Dois arquivos têm o mesmo nome; análise cancelada." };result[name]=DocumentsContract.buildDocumentUriUsingTree(root,c.getString(1)) } } ?: error("Selecione novamente a pasta: permissão indisponível.")
        return result
    }
    /** Pastas padrão podem ainda não existir; a análise nunca as cria. */
    private fun folder(group:String,create:Boolean):Uri? {
        val root=tree(group) ?: error("Escolha a pasta de ${groups[group]}.")
        require(root.authority=="com.android.externalstorage.documents") { "Escolha uma pasta local no celular." }
        val granted=DocumentsContract.getTreeDocumentId(root);val target=store.documentId(root)
        require(target==granted || target.startsWith(granted+"/")) { "Destino fora da pasta concedida." }
        var current=DocumentsContract.buildDocumentUriUsingTree(root,granted)
        val parts=target.removePrefix(granted).trimStart('/').split('/').filter { it.isNotEmpty() }
        for(part in parts) {
            val found=children(root,current)[part]
            if(found!=null)current=found
            else {
                if(!create)return null
                current=DocumentsContract.createDocument(resolver,current,DocumentsContract.Document.MIME_TYPE_DIR,part) ?: error("Não foi possível criar a pasta do grupo.")
            }
        }
        return current
    }
    fun local(group:String):Map<String,SyncFile> {
        require(group in groups);val tree=tree(group) ?: error("Escolha a pasta de ${groups[group]}.");val result=linkedMapOf<String,SyncFile>()
        require(tree.authority=="com.android.externalstorage.documents") { "Escolha uma pasta local no celular." }
        fun scan(parent:Uri,prefix:String,depth:Int) {
            require(depth<=16) { "Pasta com níveis demais." }
            val query=DocumentsContract.buildChildDocumentsUriUsingTree(tree,store.documentId(parent))
            resolver.query(query,arrayOf(DocumentsContract.Document.COLUMN_DOCUMENT_ID,DocumentsContract.Document.COLUMN_DISPLAY_NAME,DocumentsContract.Document.COLUMN_MIME_TYPE),null,null,null)?.use { c ->
                while(c.moveToNext()) {
                    val name=c.getString(1);if(name.startsWith(".pyretro-"))continue
                    val path=prefix+name;val uri=DocumentsContract.buildDocumentUriUsingTree(tree,c.getString(0))
                    if(c.getString(2)==DocumentsContract.Document.MIME_TYPE_DIR) {
                        scan(uri,path+"/",depth+1)
                    } else if(SyncRules.accepted(group,path)) { require(result.size<20000);require(path !in result);result[path]=fingerprint(uri) }
                }
            } ?: error("Pasta indisponível: selecione-a novamente.")
        }
        folder(group,false)?.let { scan(it,"",0) };return result
    }
    private fun hash(file:File)=MessageDigest.getInstance("SHA-256").let { digest -> file.inputStream().use { input -> val buffer=ByteArray(1024*1024);while(true) { val n=input.read(buffer);if(n<0)break;digest.update(buffer,0,n) } };hex(digest.digest()) }
    private fun copyBounded(input:InputStream,output:java.io.OutputStream):Long {
        var total=0L;val buffer=ByteArray(1024*1024)
        while(true) { val n=input.read(buffer);if(n<0)break;total+=n;require(total<=limit);output.write(buffer,0,n) };return total
    }
    private fun parent(group:String,path:String):Pair<Uri,Uri> {
        val root=tree(group) ?: error("Pasta local indisponível.")
        require(root.authority=="com.android.externalstorage.documents") { "Escolha uma pasta local no celular." }
        var current=folder(group,true) ?: error("Pasta local indisponível.")
        for(part in path.split('/').dropLast(1))current=children(root,current)[part] ?: DocumentsContract.createDocument(resolver,current,DocumentsContract.Document.MIME_TYPE_DIR,part) ?: error("Não foi possível criar a pasta do save.")
        return root to current
    }
    internal fun install(group:String,path:String,temp:File,expected:String,expectedLocal:String?) {
        require(SyncRules.accepted(group,path)) { "Arquivo não pertence ao grupo." }
        require(temp.length()<=limit && hash(temp)==expected) { "Checksum do arquivo recebido não confere." }
        val (root,parent)=parent(group,path)
        SafStorage(store).publish(root,parent,path.substringAfterLast('/'),temp,expected,expectedLocal)
    }
}
