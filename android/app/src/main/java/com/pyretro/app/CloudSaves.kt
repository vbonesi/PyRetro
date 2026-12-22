package com.pyretro.app

import org.json.JSONArray
import org.json.JSONException
import org.json.JSONObject
import java.io.File
import java.security.MessageDigest

/** Os arquivos locais de um grupo de saves (no Android, uma pasta SAF; nos testes, memória). */
interface LocalFiles {
    /** {caminho relativo: sha256}. */
    fun hashes():Map<String,String>
    fun read(rel:String):ByteArray
    /** Grava o arquivo; se já existia, guarda a versão anterior no histórico antes de substituir. */
    fun write(rel:String,data:ByteArray)
    /** Como [read] e [write], passando por arquivo (ver [CloudStorage.getTo]). [sha256] já conferido por quem chama. */
    fun readTo(rel:String,target:File) = target.writeBytes(read(rel))
    fun writeFrom(rel:String,source:File,sha256:String) = write(rel,source.readBytes())
    fun forget(rel:String,expected:String?) { error("Este adaptador não oferece histórico para exclusão.") }
}

data class CloudItem(val path:String,val action:String,val local:String?,val baseline:String?,val heads:Map<String,List<String>>,val deletedHeads:Set<String> = emptySet(),
    /** {sha da nuvem: quando foi enviado, em segundos}. */
    val sentAt:Map<String,Long> = emptyMap())
data class CloudResult(val path:String,val action:String,val ok:Boolean,val error:String?=null,val conflict:Map<String,List<String>>?=null)

object CloudRules {
    private val skipDirs=setOf(".pyretro-pending",".pyretro-history",".pyretro-cloud",".pyretro-conflicts")
    const val PART=".pyretro-part"

    fun sha256(data:ByteArray):String=MessageDigest.getInstance("SHA-256").digest(data).joinToString("") { "%02x".format(it) }

    fun sha256(file:File):String {
        val digest=MessageDigest.getInstance("SHA-256");val buffer=ByteArray(1024*1024)
        file.inputStream().use { input -> while(true) { val n=input.read(buffer);if(n<0)break;digest.update(buffer,0,n) } }
        return digest.digest().joinToString("") { "%02x".format(it) }
    }

    /** Caminho relativo aceito, principalmente os que vêm de um manifesto remoto (nunca confiáveis). */
    fun safeRelative(rel:String?):Boolean {
        if(rel.isNullOrEmpty() || rel.startsWith("/") || '\\' in rel || '\u0000' in rel)return false
        return rel.split('/').none { it.isEmpty() || it=="." || it==".." || it in skipDirs || it.endsWith(PART) }
    }

    /** Ações que o app pode aplicar sozinho (sem perguntar): nunca sobrescrevem versão diferente nem apagam arquivo. */
    fun automatic(action:String)=action=="push" || action=="pull" || action=="same"

    /** 'none' | 'same' | 'push' | 'pull' | 'conflict'. Mesma tabela do notebook (`decide` em core/cloud_saves.py). */
    fun decide(local:String?,baseline:String?,heads:Set<String>):String {
        if(local==null)return if(heads.isEmpty())"none" else if(heads.size==1)"pull" else "conflict"
        if(heads.isEmpty())return "push"
        if(heads==setOf(local))return "same"
        if(local==baseline)return if(heads.size==1)"pull" else "conflict"
        if(baseline!=null && heads==setOf(baseline))return "push"
        return "conflict"
    }
}

/**
 * Saves na nuvem por manifestos por dispositivo (protocolo de docs/nuvem.md, igual ao do notebook):
 *   <grupo>/blobs/<sha256>              conteúdo imutável
 *   <grupo>/devices/<dispositivo>.json  manifesto que SÓ este dispositivo escreve
 * `prefix` liga a pasta local do aparelho ao caminho comum da nuvem (ex.: pasta de saves do RetroArch
 * = "saves/", PPSSPP = "PPSSPP/SAVEDATA/"), para o notebook e o celular enxergarem os mesmos arquivos.
 * `baseline` é a última sincronização de cada arquivo; o chamador a persiste depois de `apply`.
 */
class CloudSavesEngine(private val storage:CloudStorage,private val device:String,private val local:LocalFiles,
                       val baseline:MutableMap<String,String> = mutableMapOf(),private val group:String="saves",
                       private val prefix:String="",private val temp:File?=null,private val now:()->Long={ System.currentTimeMillis()/1000 }) {
    init { require(device.isNotEmpty() && '/' !in device && !device.startsWith(".")) { "nome de dispositivo inválido" } }

    private fun manifestPath(who:String)="$group/devices/$who.json"
    /** Aparelhos cujo manifesto está na nuvem e não deu para ler na última leitura. Não é o mesmo que não existir. */
    var unreadable:Set<String> = emptySet();private set
    private var planUnreadable:Set<String> = emptySet()
    fun manifests():Map<String,JSONObject> {
        val out=linkedMapOf<String,JSONObject>();val bad=linkedSetOf<String>()
        for(item in storage.list("$group/devices")) {
            val name=item.path.substringAfterLast('/')
            if(!name.endsWith(".json"))continue
            // Apagado entre a listagem e a leitura (aparelho esquecido): não existe mais, não é ilegível (revisão da rodada 2, #4).
            val data=try { JSONObject(String(storage.get(item.path),Charsets.UTF_8)) } catch(_:CloudNotFound) { continue } catch(_:JSONException) { null }
            if(data?.optJSONObject("files")!=null)out[name.removeSuffix(".json")]=data else bad.add(name.removeSuffix(".json"))
        }
        unreadable=bad
        return out
    }
    /** O manifesto deste aparelho nunca é recriado por cima de um que não deu para ler (mesma regra do notebook). */
    private fun requireOwn(bad:Set<String>) { check(device !in bad) { "O manifesto de saves deste aparelho está na nuvem mas não pôde ser lido; nada foi alterado, tente de novo." } }
    private fun unreadableText(bad:Set<String>)="Manifesto de saves ilegível de "+bad.sorted().joinToString()

    /** {caminho local: {sha: [dispositivos]}}: só as cabeças. Uma entrada só substitui outra MAIS ANTIGA:
     *  duas que citam uma à outra não podem se anular (mesma regra do notebook). */
    fun heads(manifests:Map<String,JSONObject>):Map<String,Map<String,List<String>>> {
        data class Row(val device:String,val sha:String,val base:List<String>,val at:Double)
        val rows=linkedMapOf<String,MutableList<Row>>();val written=hashMapOf<Pair<String,String>,Double>()
        for((device,manifest) in manifests) {
            val files=manifest.getJSONObject("files")
            for(key in files.keys()) {
                if(!key.startsWith(prefix))continue
                val rel=key.removePrefix(prefix);val entry=files.optJSONObject(key) ?: continue
                val sha=entry.optString("sha256");val at=entry.optDouble("at",0.0).let { if(it.isNaN())0.0 else it }
                if(!CloudRules.safeRelative(rel) || sha.length!=64)continue
                val base=mutableListOf<String>();entry.optJSONArray("base")?.let { arr -> for(i in 0 until arr.length())arr.optString(i).takeIf { it.isNotEmpty() }?.let(base::add) }
                rows.getOrPut(rel) { mutableListOf() }.add(Row(device,sha,base,at))
                written[rel to sha]=maxOf(written[rel to sha] ?: 0.0,at)
            }
        }
        val superseded=hashSetOf<Pair<String,String>>()
        for((rel,list) in rows)for(r in list)for(b in r.base)if((written[rel to b] ?: 0.0)<=r.at)superseded.add(rel to b)
        val out=linkedMapOf<String,Map<String,List<String>>>()
        for((rel,list) in rows) {
            val heads=linkedMapOf<String,MutableList<String>>()
            for(r in list)if((rel to r.sha) !in superseded)heads.getOrPut(r.sha) { mutableListOf() }.add(r.device)
            if(heads.isNotEmpty())out[rel]=heads
        }
        return out
    }

    fun deletedHeads(manifests:Map<String,JSONObject>):Set<String> = manifests.values.flatMap { m -> val files=m.getJSONObject("files");files.keys().asSequence().mapNotNull { files.optJSONObject(it)?.takeIf { e -> e.optBoolean("deleted") && e.optLong("size",-1)==0L }?.optString("sha256") }.toList() }.toSet()
    private fun nextAt(manifests:Map<String,JSONObject>):Double {
        val seen=manifests.values.flatMap { m -> val files=m.getJSONObject("files");files.keys().asSequence().map { files.getJSONObject(it).optDouble("at",0.0) }.filter { it.isFinite() }.toList() }.maxOrNull() ?: 0.0
        return maxOf(now().toDouble(),Math.nextUp(seen))
    }
    private fun sentAt(manifests:Map<String,JSONObject>,rel:String,heads:Map<String,List<String>>)=heads.mapValues { (_,devices) ->
        devices.maxOf { manifests[it]?.getJSONObject("files")?.optJSONObject(prefix+rel)?.optDouble("at",0.0)?.takeIf(Double::isFinite)?.toLong() ?: 0L } }
    fun plan(includeSame:Boolean=false):List<CloudItem> {
        val manifests=manifests();planUnreadable=unreadable;val files=local.hashes();val heads=heads(manifests);val deleted=deletedHeads(manifests);val items=mutableListOf<CloudItem>()
        for(rel in (files.keys+heads.keys).toSortedSet()) {
            val h=heads[rel].orEmpty();var action=CloudRules.decide(files[rel],baseline[rel],h.keys)
            if(h.isNotEmpty() && h.keys.all { it in deleted } && files[rel]==null && baseline[rel] in h)continue
            if(h.isNotEmpty() && h.keys.all { it in deleted } && (files[rel]==null || files[rel]==baseline[rel]))action="forget"
            if(action=="none" || (!includeSame && action=="same" && baseline[rel]==files[rel]))continue
            items.add(CloudItem(rel,action,files[rel],baseline[rel],h.mapValues { it.value.sorted() },h.keys intersect deleted,sentAt(manifests,rel,h)))
        }
        return items
    }

    /** Com o manifesto de outro aparelho ilegível só sobe o que mudou aqui: baixar ou esquecer com a nuvem pela metade poderia voltar um save
     *  no tempo, e reenviar o que não mudou (parece novo porque a versão do outro sumiu) viraria conflito falso depois. */
    fun apply(items:List<CloudItem> = plan()):List<CloudResult> {
        val manifests=manifests();val bad=planUnreadable+unreadable;requireOwn(bad);val stamp=nextAt(manifests)
        val own=manifests[device] ?: JSONObject().put("version",1).put("device",device).put("generation",0).put("files",JSONObject())
        val results=mutableListOf<CloudResult>();var wrote=false
        for(item in items) {
            try {
                require(CloudRules.safeRelative(item.path)) { "caminho de save inválido: ${item.path}" }
                check(bad.isEmpty() || (item.action!="pull" && item.action!="forget" && !(item.action=="push" && item.local==item.baseline))) { unreadableText(bad)+"; tente de novo." }
                when(item.action) {
                    "push" -> { push(item,own,stamp);wrote=true }
                    "pull" -> pull(item.path,item.heads.keys.first())
                    "forget" -> { local.forget(item.path,item.local);baseline[item.path]=item.heads.keys.sorted().first() }
                    "same" -> baseline[item.path]=item.local!!
                }
                results.add(CloudResult(item.path,item.action,item.action!="conflict",conflict=item.heads.takeIf { item.action=="conflict" }))
            } catch(e:Exception) { results.add(CloudResult(item.path,item.action,false,e.message ?: e.javaClass.simpleName)) }
        }
        if(wrote) {
            own.put("generation",own.optInt("generation",0)+1).put("updated",now())
            storage.put(manifestPath(device),own.toString().toByteArray(Charsets.UTF_8),overwrite=true)
        }
        return results
    }

    private fun push(item:CloudItem,own:JSONObject,stamp:Double) {
        val (sha,size)=upload(item.path,item.local)
        val base=JSONArray();(item.heads.keys-sha).sorted().forEach(base::put) // citar a si mesma a anularia
        own.getJSONObject("files").put(prefix+item.path,JSONObject().put("sha256",sha).put("size",size).put("base",base).put("at",stamp))
        baseline[item.path]=sha
    }

    private fun <T> temporary(use:(File)->T):T { val file=File.createTempFile("cloud-save-",".tmp",temp);try { return use(file) } finally { file.delete() } }
    /** Publica o conteúdo local [expected]; devolve o hash e o tamanho. */
    private fun upload(rel:String,expected:String?):Pair<String,Long> = temporary { file ->
        local.readTo(rel,file);val sha=CloudRules.sha256(file)
        if(sha!=expected)error("$rel: o arquivo mudou durante a sincronização; tente de novo")
        try { storage.putFile("$group/blobs/$sha",file) } catch(_:CloudExists) {}
        sha to file.length()
    }

    /** Conteúdo já baixado e conferido por [resolveFolder]. */
    private val ready=hashMapOf<String,File>()
    private fun fetch(rel:String,sha:String,file:File) {
        storage.getTo("$group/blobs/$sha",file)
        if(CloudRules.sha256(file)!=sha)error("$rel: o conteúdo baixado não confere com o hash; nada foi alterado")
    }
    private fun pull(rel:String,sha:String) {
        ready[sha]?.let { local.writeFrom(rel,it,sha) } ?: temporary { file -> fetch(rel,sha,file);local.writeFrom(rel,file,sha) }
        baseline[rel]=sha
    }

    /** Save de PSP: resolve o conflito da pasta de uma vez, na mesma regra de `resolver` em core/saves_conjunto.py. [versoes] nula = fica a deste
     *  aparelho, e o que só existe na nuvem vem junto; senão, o lado escolhido, como veio de [SavesConjunto.lados]. */
    fun resolveFolder(folder:String,versoes:Map<String,String>?):CloudResult {
        val items=plan(true).filter { it.path.substringBeforeLast('/',"")==folder }
        check(unreadable.isEmpty()) { unreadableText(unreadable)+"; tente de novo." }
        check(items.any { it.action=="conflict" }) { "esta pasta não está mais em conflito; compare novamente" }
        if(versoes==null)check(items.any { it.local!=null }) { "não há versão local para manter" }
        else check(SavesConjunto.lados(items).any { it.versoes==versoes }) { "a nuvem mudou; compare novamente e escolha de novo" }
        val down=mutableListOf<CloudItem>();val gone=mutableListOf<CloudItem>();val up=mutableListOf<CloudItem>()
        for(i in items) {
            // Só existe aqui: segue para a nuvem na próxima sincronização.
            val sha=(if(versoes==null)i.local ?: SavesConjunto.recente(i) else versoes[i.path]) ?: continue
            if(sha in i.deletedHeads) { gone.add(i);continue }
            if(sha!=i.local)down.add(i.copy(action="pull",heads=mapOf(sha to i.heads.getValue(sha)))) else if(i.heads.keys==setOf(sha))down.add(i.copy(action="same"))
            if(i.heads.keys!=setOf(sha))up.add(i.copy(action="push",local=sha,baseline=null))
        }
        val done=mutableListOf<CloudResult>()
        fun run(list:List<CloudItem>) {
            if(list.isEmpty())return
            val results=apply(list);done.addAll(results);val bad=results.filter { !it.ok }
            check(bad.isEmpty()) { "a pasta ficou pela metade, escolha de novo o mesmo lado: "+bad.joinToString("; ") { "${it.path.substringAfterLast('/')} (${it.error})" } }
        }
        try {
            // Tudo o que depende da rede vem antes da primeira troca.
            for(i in down)if(i.action=="pull") { val sha=i.heads.keys.first();val file=File.createTempFile("cloud-set-",".tmp",temp);ready[sha]?.delete();ready[sha]=file;fetch(i.path,sha,file) }
            val coming=down.filter { it.action=="pull" }.map { it.path }.toSet()
            for(i in up)if(i.path !in coming)upload(i.path,i.local)
            run(down)
            for(i in gone)if(i.heads.size>1)done.add(forget(i.path,i.local,i.heads.keys)) else run(listOf(i.copy(action="forget")))
            run(up)
        } finally { ready.values.forEach { it.delete() };ready.clear() }
        return CloudResult(folder,"resolve",true)
    }

    /** `choice` = "local": esta versão passa a substituir todas as cabeças. "remote": baixa a cabeça `sha`. Nada é apagado. */
    fun resolve(rel:String,choice:String,sha:String?=null):CloudResult {
        require(CloudRules.safeRelative(rel)) { "caminho de save inválido: $rel" }
        val manifests=manifests();val heads=heads(manifests)[rel].orEmpty();val file=local.hashes()[rel]
        return when(choice) {
            "local" -> { requireNotNull(file) { "não há versão local para manter" };apply(listOf(CloudItem(rel,"push",file,null,heads.mapValues { it.value }))).first() }
            "remote" -> {
                val pick=sha ?: heads.keys.singleOrNull(); require(pick!=null && pick in heads) { "escolha uma das versões da nuvem" }
                val deleted=pick in deletedHeads(manifests)
                val result=apply(listOf(CloudItem(rel,if(deleted)"forget" else "pull",file,null,mapOf(pick to heads.getValue(pick))))).first()
                // Com duas versões na nuvem, só baixar não resolve: a escolhida precisa substituir a outra.
                if(result.ok && !deleted && heads.size>1)apply(listOf(CloudItem(rel,"push",pick,null,heads))).first() else result
            }
            else -> throw IllegalArgumentException("escolha desconhecida: $choice")
        }
    }
    fun forget(rel:String,expectedLocal:String?,expectedHeads:Set<String>):CloudResult {
        require(CloudRules.safeRelative(rel));val manifests=manifests();requireOwn(unreadable);check(unreadable.isEmpty()) { unreadableText(unreadable)+"; nada foi esquecido, tente de novo." };val heads=heads(manifests)[rel].orEmpty();val current=local.hashes()[rel]
        require(current==expectedLocal && heads.keys==expectedHeads) { "Save ou nuvem mudou; confira a prévia novamente." };require(current!=null || heads.isNotEmpty())
        if(current!=null)upload(rel,current)
        val marker=CloudRules.sha256(("deleted:"+java.util.UUID.randomUUID()).toByteArray())
        val own=manifests[device] ?: JSONObject().put("device",device).put("generation",0).put("files",JSONObject())
        own.put("version",2);own.getJSONObject("files").put(prefix+rel,JSONObject().put("sha256",marker).put("size",0).put("deleted",true).put("at",nextAt(manifests)).put("base",JSONArray((heads.keys+listOfNotNull(current)).sorted())))
        own.put("generation",own.optInt("generation")+1);storage.put(manifestPath(device),own.toString().toByteArray(),overwrite=true)
        local.forget(rel,current);baseline[rel]=marker;return CloudResult(rel,"forget",true)
    }
}
