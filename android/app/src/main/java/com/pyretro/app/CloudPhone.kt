package com.pyretro.app

import android.content.ContentResolver
import org.json.JSONObject
import java.io.File

/** Pasta local de um grupo de saves do aparelho (SAF), vista pelo motor de nuvem. */
class FileSyncLocalFiles(private val sync:FileSync,private val group:String,private val resolver:ContentResolver,private val cache:File):LocalFiles {
    override fun hashes():Map<String,String> = sync.local(group).mapValues { it.value.sha256 }
    override fun read(rel:String):ByteArray {
        val file=sync.local(group)[rel] ?: error("Arquivo local sumiu: $rel")
        return resolver.openInputStream(file.uri)?.use { it.readBytes() } ?: error("Não foi possível ler $rel")
    }
    override fun readTo(rel:String,target:File) {
        val file=sync.current(group,rel) ?: error("Arquivo local sumiu: $rel")
        resolver.openInputStream(file.uri)?.use { input -> target.outputStream().use { input.copyTo(it,1024*1024) } } ?: error("Não foi possível ler $rel")
    }
    override fun writeFrom(rel:String,source:File,sha256:String)=sync.install(group,rel,source,sha256,sync.current(group,rel)?.sha256)
    override fun forget(rel:String,expected:String?)=sync.forget(group,rel,expected)
    /** Usa o mesmo caminho seguro do sync com o notebook: confere o hash e guarda a versão anterior no histórico. */
    override fun write(rel:String,data:ByteArray) {
        val temporary=File.createTempFile("cloud-get-",".tmp",cache)
        try { temporary.writeBytes(data);sync.install(group,rel,temporary,CloudRules.sha256(data),sync.local(group)[rel]?.sha256) } finally { temporary.delete() }
    }
}

/**
 * Saves na nuvem pelo celular: cada grupo de pastas do aparelho vira um prefixo do caminho comum da nuvem,
 * o mesmo que o notebook enxerga em `~/Games/PyRetro/Saves` (ver docs/nuvem.md). Os runtimes ficam de fora.
 */
class CloudPhone(private val store:LibraryStore,private val sync:FileSync,private val storage:CloudStorage,val device:String=store.cloudLibrary.journal.device) {
    companion object {
        val prefixes=linkedMapOf("retro-saves" to "saves/","retro-states" to "states/","psp-saves" to "PPSSPP/SAVEDATA/","psp-states" to "PPSSPP/PPSSPP_STATE/")
        fun baselineOf(text:String?):MutableMap<String,String> {
            val out=linkedMapOf<String,String>();val json=runCatching { JSONObject(text ?: "{}") }.getOrDefault(JSONObject())
            for(key in json.keys())out[key]=json.getString(key);return out
        }
    }
    private val prefs=store.context.getSharedPreferences(if(store.preferenceName=="pyretro")"cloud-sync" else store.preferenceName+"-cloud-sync",0)

    fun groups():List<String> = prefixes.keys.filter { runCatching { sync.tree(it)!=null }.getOrDefault(false) }
    fun paths(group:String):Set<String> { val engine=engine(group);return sync.local(group).keys+engine.heads(engine.manifests()).keys }
    private fun namespace(group:String)=if(group in setOf("retro-states","psp-states"))"states/$device" else "saves"
    private fun baselineKey(group:String)=if(namespace(group)=="saves")"baseline:$group" else "baseline:${namespace(group)}:$group"
    private fun engine(group:String)=CloudSavesEngine(storage,device,FileSyncLocalFiles(sync,group,store.context.contentResolver,store.context.cacheDir),
        baselineOf(prefs.getString(baselineKey(group),null)),namespace(group),prefixes.getValue(group),store.context.cacheDir)

    /** Prévia por grupo; um grupo ilegível vira erro de texto, não derruba os outros. */
    fun analyze(filter:((String,String)->Boolean)?=null,includeSame:Boolean=false):Map<String,Result<List<CloudItem>>> {
        val bad=sortedSetOf<String>()
        val out=groups().associateWith { group -> runCatching { val engine=engine(group);engine.plan(includeSame).filter { filter==null || filter(group,it.path) }.also { bad+=engine.unreadable } } }
        lastUnreadable=bad.toList()
        // A Situação mostra o último que se viu (revisão da rodada 1, #4); some na próxima comparação sem manifesto ilegível.
        // Só regrava quando todos os grupos foram lidos: uma falha de rede ou de pasta deixaria `bad` vazio e apagaria um aviso verdadeiro (revisão r3, B6).
        if(out.values.all { it.isSuccess })store.prefs.edit().apply { if(bad.isEmpty())remove("saves-unreadable") else putString("saves-unreadable",bad.joinToString("\n")) }.apply()
        return out
    }
    /** Aparelhos com manifesto ilegível na última [analyze]. */
    @Volatile var lastUnreadable:List<String> = emptyList();private set
    fun unreadableNotice():String? = SaveRules.unreadableNotice(lastUnreadable,device)

    fun apply(only:Set<String>?=null,filter:((String,String)->Boolean)?=null,safeOnly:Boolean=false,pushOnly:Boolean=false):Map<String,Result<List<CloudResult>>> = groups().filter { only==null || it in only }.associateWith { group ->
        runCatching {
            val engine=engine(group);val results=engine.apply(SavesConjunto.segurar(group,engine.plan()).filter { (filter==null || filter(group,it.path)) && (!safeOnly || CloudRules.automatic(it.action)) && (!pushOnly || it.action=="push") })
            val edit=prefs.edit().putString(baselineKey(group),JSONObject(engine.baseline as Map<*,*>).toString())
            if(results.all { it.ok && it.conflict==null })edit.putLong("at",System.currentTimeMillis())
            edit.apply()
            results
        }
    }

    fun resolve(group:String,path:String,choice:String,sha:String?=null):CloudResult {
        val engine=engine(group);val result=engine.resolve(path,choice,sha)
        prefs.edit().putString(baselineKey(group),JSONObject(engine.baseline as Map<*,*>).toString()).apply();return result
    }
    /** Conflito de um save de PSP: a pasta inteira de um lado só. */
    fun resolveFolder(group:String,folder:String,versoes:Map<String,String>?):CloudResult {
        val engine=engine(group)
        // Mesmo quando para no meio, o que já trocou precisa ficar registrado.
        try { return engine.resolveFolder(folder,versoes) } finally { prefs.edit().putString(baselineKey(group),JSONObject(engine.baseline as Map<*,*>).toString()).apply() }
    }
    fun lastAt():Long=prefs.getLong("at",0)
    fun forget(group:String,item:CloudItem):CloudResult {
        val engine=engine(group);val result=engine.forget(item.path,item.local,item.heads.keys)
        prefs.edit().putString(baselineKey(group),JSONObject(engine.baseline as Map<*,*>).toString()).apply();return result
    }
}
