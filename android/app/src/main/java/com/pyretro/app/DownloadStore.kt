package com.pyretro.app

import android.net.Uri
import android.provider.DocumentsContract
import android.provider.OpenableColumns
import org.json.JSONObject
import java.io.File
import java.security.MessageDigest
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.locks.ReentrantLock

/**
 * Espaço do download (A6): o `.part` fica na memória privada e a publicação copia o arquivo inteiro para a pasta do sistema.
 * Na memória interna os dois dividem o mesmo volume, então o pico é o que falta baixar mais o arquivo inteiro.
 */
object DownloadSpace {
    private const val GB=1024.0*1024*1024
    /** Destino na memória interna (caminho em /storage/emulated/0 ou documento "primary:"), o mesmo volume da memória privada. */
    fun sameVolume(path:String?,documentId:String?):Boolean =
        (path!=null && (path==LocalPaths.PRIMARY || path.startsWith(LocalPaths.PRIMARY+"/"))) || documentId?.startsWith("primary:")==true
    /** Mensagem quando falta espaço; nulo se cabe. [destinationFree] nulo = volume do destino não pôde ser medido. */
    fun problem(size:Long,partial:Long,privateFree:Long,sameVolume:Boolean,destinationFree:Long?):String? {
        val rest=maxOf(0,size-partial)
        val needPrivate=if(sameVolume)rest+size else rest
        fun gb(v:Long)="%.1f GB".format(java.util.Locale.ROOT,v/GB).replace('.',',')
        if(privateFree<needPrivate)return "Sem espaço no celular: este download precisa de ${gb(needPrivate)} livres (a cópia parcial e a cópia final na pasta), há ${gb(privateFree)}. Libere espaço e continue a fila."
        if(!sameVolume && destinationFree!=null && destinationFree<size)return "Sem espaço no cartão: o arquivo precisa de ${gb(size)} livres na pasta do sistema, há ${gb(destinationFree)}. Libere espaço e continue a fila."
        return null
    }
}

class DownloadStore(private val store:LibraryStore) {
    private val resolver=store.context.contentResolver
    private val directory=File(store.context.filesDir,if(store.preferenceName=="pyretro")"downloads" else store.preferenceName+"-downloads").apply { mkdirs() }
    private val storage=SafStorage(store,12L*1024*1024*1024)
    companion object { private val locks=ConcurrentHashMap<String,ReentrantLock>() }
    private fun sameVolume(tree:Uri):Boolean = DownloadSpace.sameVolume(if(tree.scheme=="file")tree.path else null,
        runCatching { DocumentsContract.getTreeDocumentId(tree) }.getOrNull())
    /** Espaço livre do volume do destino quando fica fora da memória interna (cartão); nulo se não der para medir. */
    private fun destinationFree(tree:Uri):Long? = runCatching {
        val path=if(tree.scheme=="file")tree.path else DocumentsContract.getTreeDocumentId(tree).substringBefore(':').let { "/storage/$it" }
        android.os.StatFs(requireNotNull(path)).availableBytes
    }.getOrNull()
    private fun <T> exclusive(action:()->T):T {
        val lock=locks.getOrPut(store.preferenceName) { ReentrantLock() }
        require(lock.tryLock()) { "Há uma transferência em andamento. Pause e aguarde antes de descartar ou iniciar outra cópia." }
        try { return action() } finally { lock.unlock() }
    }
    private fun id(key:String)=MessageDigest.getInstance("SHA-256").digest(key.toByteArray()).joinToString("") { "%02x".format(it) }
    private fun record(key:String)=File(directory,id(key)+".json")
    private fun part(key:String)=File(directory,id(key)+".part")
    private fun save(job:JSONObject) {
        val dest=record(job.getString("key"));val temp=File(directory,dest.name+".tmp")
        temp.writeText(job.toString());require(temp.renameTo(dest)) { "Não foi possível guardar o download." }
    }
    private fun metadata(uri:Uri):JSONObject = resolver.query(uri,arrayOf(OpenableColumns.DISPLAY_NAME,OpenableColumns.SIZE,DocumentsContract.Document.COLUMN_LAST_MODIFIED),null,null,null)?.use { c ->
        require(c.moveToFirst()) { "Origem indisponível." }
        JSONObject().put("name",c.getString(0)).put("size",if(c.isNull(1))-1 else c.getLong(1)).put("modified",if(c.isNull(2))0 else c.getLong(2))
    } ?: error("Permissão da origem indisponível; selecione novamente o arquivo.")
    fun jobs():List<JSONObject> = directory.listFiles().orEmpty().filter { it.extension=="json" }.map { file ->
        val job=JSONObject(file.readText());require(file.name==id(job.getString("key"))+".json")
        job.put("bytes",part(job.getString("key")).length())
    }
    private fun cleanStage(job:JSONObject) {
        val value=job.optString("stage");if(value.isBlank())return
        val tree=store.direct(Uri.parse(job.getString("tree")));val parent=storage.folder(tree,false) ?: error("Pasta do download indisponível.")
        val stageId=runCatching { store.documentId(Uri.parse(value)) }.getOrNull()
        val candidate=storage.children(tree,parent).entries.find { it.value.toString()==value || runCatching { store.documentId(it.value) }.getOrNull()==stageId }
        if(candidate!=null) {
            require(candidate.key.matches(Regex("\\.pyretro-stage-[0-9a-f-]{36}"))) { "Arquivo temporário mudou; confira a pasta." }
            require(storage.delete(candidate.value))
        }
        job.remove("stage");save(job)
    }
    fun discard(key:String)=exclusive {
        BundleStore(store,storage).discard(key)
        val file=record(key);if(file.exists())cleanStage(JSONObject(file.readText()))
        require(!part(key).exists() || part(key).delete());require(!file.exists() || file.delete())
    }
    /** Continua do checkpoint com Range; o etag faz o notebook recusar (409) uma ROM que mudou. */
    private fun fetch(remote:RomRef,file:File,stop:()->Boolean,progress:(Long)->Unit):String {
        val offset=file.length()
        if(offset==remote.size)return ResumableCopy.copy(java.io.ByteArrayInputStream(ByteArray(0)),file,remote.size,cancelled=stop,progress=progress,resumed=true)
        require(store.base().isNotBlank()) { "Configure o endereço do notebook em Opções." }
        val connection=java.net.URL(store.base()+"/api/mobile/rom/file?"+remote.query()).openConnection() as java.net.HttpURLConnection
        connection.connectTimeout=15000;connection.readTimeout=120000;connection.instanceFollowRedirects=false
        if(offset>0)connection.setRequestProperty("Range","bytes=$offset-")
        try {
            val status=try { connection.responseCode } catch(error:java.io.IOException) { throw java.io.IOException("Notebook indisponível. Ligue o Tailscale e continue a fila; a cópia parcial está preservada.",error) }
            if(status==409)error("A ROM mudou no notebook/Drive. Descarte a cópia parcial em Downloads e baixe de novo.")
            require(status==200 || status==206) { runCatching { JSONObject(connection.errorStream.bufferedReader().readText()).optString("error") }.getOrNull()?.takeIf { it.isNotBlank() } ?: "Notebook recusou o download (HTTP $status)." }
            if(status==206)require(connection.getHeaderField("Content-Range")?.startsWith("bytes $offset-")==true) { "Resposta parcial inesperada; cópia preservada." }
            return connection.inputStream.use { input -> ResumableCopy.copy(input,file,remote.size,cancelled=stop,progress=progress,resumed=status==206) }
        } finally { connection.disconnect() }
    }
    /** Drive da conta Google do celular: confere tamanho e md5 antes e retoma com Range. */
    private fun fetchDrive(ref:DriveRef,file:File,stop:()->Boolean,progress:(Long)->Unit):String {
        val drive=GoogleDrive(store.context,store.prefs)
        val now=try { drive.metadata(ref.id) } catch(error:java.io.IOException) { throw java.io.IOException("Sem internet para o Drive. A cópia parcial está preservada; continue a fila depois.",error) }
        require(now.size==ref.size && (ref.md5.isEmpty() || now.md5==ref.md5)) { "A ROM mudou no Drive. Descarte a cópia parcial em Downloads e baixe de novo." }
        val offset=file.length()
        if(offset==ref.size)return ResumableCopy.copy(java.io.ByteArrayInputStream(ByteArray(0)),file,ref.size,cancelled=stop,progress=progress,resumed=true)
        val connection=drive.media(ref.id,offset)
        try {
            val status=connection.responseCode
            require(status==200 || status==206) { "O Drive recusou o download (HTTP $status)." }
            require(offset==0L || status==206) { "O Drive não continuou do ponto salvo; cópia preservada." }
            return connection.inputStream.use { input -> ResumableCopy.copy(input,file,ref.size,cancelled=stop,progress=progress,resumed=status==206) }
        } finally { connection.disconnect() }
    }
    fun download(game:Game,sourceOverride:Uri?=null,treeOverride:Uri?=null,cancelled:()->Boolean={false},onSize:(Long?)->Unit={},progress:(Long)->Unit):Uri=exclusive {
        copy(game,sourceOverride,treeOverride,cancelled,onSize,progress)
    }
    private fun copy(game:Game,sourceOverride:Uri?,treeOverride:Uri?,cancelled:()->Boolean,onSize:(Long?)->Unit,progress:(Long)->Unit):Uri {
        val sourceText=sourceOverride?.toString() ?: store.prefs.getString("cloud:${game.key}",null) ?: error("Vincule a ROM ou indexe a nuvem primeiro.")
        BundleRules.parse(sourceText)?.let { bundle -> // conjunto de discos (CUE/M3U): vários arquivos, entry por último
            require(bundle.code==game.code) { "Origem pertence a outro sistema." }
            val tree=treeOverride?.let(store::direct) ?: store.tree(game.code) ?: error("Escolha uma pasta local de ${game.code}.")
            require(tree.scheme=="file" || tree.authority==LocalPaths.AUTHORITY)
            require(store.accepts(game.code,bundle.entry.substringAfterLast('/'))) { "Este sistema não abre ${bundle.entry.substringAfterLast('.')} no celular." }
            onSize(bundle.size)
            val entry=BundleStore(store,storage).download(game.key,bundle,tree,cancelled,progress)
            require(store.prefs.edit().putString("rom:${game.key}",entry.toString()).commit());return entry
        }
        val remote=RomSource.parse(sourceText);val drive=DriveSource.parse(sourceText);val source=Uri.parse(sourceText)
        require(remote!=null || drive!=null || source.scheme=="content") { "Escolha um arquivo pelo seletor Android." }
        require(remote==null || remote.code==game.code) { "Origem pertence a outro sistema." }
        val tree=treeOverride?.let(store::direct) ?: store.tree(game.code) ?: error("Escolha uma pasta local de ${game.code}.")
        require(tree.scheme=="file" || tree.authority==LocalPaths.AUTHORITY)
        // Notebook: nome/tamanho/etag vêm da origem guardada e são conferidos pelo servidor a cada pedido.
        val meta=when { remote!=null -> JSONObject().put("name",remote.name).put("size",remote.size).put("modified",remote.etag)
            drive!=null -> JSONObject().put("name",drive.name).put("size",drive.size).put("modified",drive.md5)
            else -> metadata(source) };val name=meta.getString("name")
        require(store.accepts(game.code,name) && name.substringAfterLast('.').lowercase() !in setOf("cue","m3u")) { "Escolha um formato independente; PS1 sob demanda usa CHD/PBP." }
        require(name !in listOf(".","..") && !name.contains('/') && !name.contains('\\'))
        val saved=record(game.key)
        val job=if(saved.exists())JSONObject(saved.readText()) else JSONObject().put("key",game.key).put("code",game.code).put("title",game.name).put("source",sourceText).put("tree",tree.toString()).put("metadata",meta)
        // Mesma pasta pelo seletor ou por caminho (acesso a todos os arquivos ligado no meio do download) não é destino novo.
        val sameTree=job.getString("tree")==tree.toString() || runCatching { SpaceStore(store).documentKey(Uri.parse(job.getString("tree")))==SpaceStore(store).documentKey(tree) }.getOrDefault(false)
        require(job.getString("source")==sourceText && sameTree && job.getString("code")==game.code) { "Origem ou destino mudou. Descarte o download anterior em Downloads antes de reiniciar." }
        job.put("tree",tree.toString())
        val before=job.getJSONObject("metadata")
        require(listOf("name","size","modified").all { before.get(it).toString()==meta.get(it).toString() }) { "Origem mudou. A cópia parcial está preservada; descarte-a para reiniciar." }
        save(job);cleanStage(job)
        val size=meta.getLong("size").takeIf { it>=0 }
        require(size==null || size<=12L*1024*1024*1024) { "ROM acima do limite de 12 GB." }
        if(size!=null)DownloadSpace.problem(size,part(game.key).length(),android.os.StatFs(store.context.filesDir.path).availableBytes,
            sameVolume(tree),destinationFree(tree))?.let { throw IllegalArgumentException(it) }
        onSize(size)
        val stop=cancelled
        val checksum=if(remote!=null)fetch(remote,part(game.key),stop,progress)
            else if(drive!=null)fetchDrive(drive,part(game.key),stop,progress)
            else resolver.openInputStream(source).use { input -> requireNotNull(input);ResumableCopy.copy(input,part(game.key),size,cancelled=stop,progress=progress) }
        if(stop())throw ResumableCopy.Paused()
        val after=if(remote!=null || drive!=null)meta else metadata(source)
        require(listOf("name","size","modified").all { before.get(it).toString()==after.get(it).toString() }) { "Origem mudou durante a cópia; parcial preservado." }
        job.put("sha256",checksum);save(job)
        val parent=storage.folder(tree,true)!!;val existing=storage.children(tree,parent)[name]
        val finished=if(existing!=null) {
            require(storage.fingerprint(existing).sha256==checksum) { "Já existe $name diferente no celular. Nenhum arquivo foi substituído." };existing
        } else {
            storage.publish(tree,parent,name,part(game.key),checksum,null) { stage -> job.put("stage",stage.toString());save(job) }
            storage.children(tree,parent)[name] ?: error("Arquivo concluído não encontrado; checkpoint preservado.")
        }
        require(store.prefs.edit().putString("rom:${game.key}",finished.toString()).commit())
        part(game.key).delete();saved.delete();return finished
    }
}
