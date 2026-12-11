package com.pyretro.app

import org.json.JSONArray
import org.json.JSONObject
import java.util.concurrent.locks.ReentrantLock

/**
 * [JournalDb] em memória com a mesma forma do SQLite: valores guardados como texto (cada leitura devolve uma cópia), transação com
 * desfazer e uma trava só, como a conexão única do app (uma transação de outra thread espera a vez).
 */
class MemoryJournalDb:JournalDb {
    private val lock=ReentrantLock()
    val games=LinkedHashMap<String,String>()
    val values=LinkedHashMap<String,String>()
    val versions=LinkedHashMap<String,Pair<String?,String>>()
    val gone=LinkedHashMap<String,String>()
    var events=mutableListOf<JournalRow>();var seq=0L
    /** Quantas vezes a Biblioteca inteira foi lida e quantas gravações houve (para provar que uma operação não toca no resto). */
    @Volatile var libraryReads=0;@Volatile var writes=0
    private fun <T> locked(block:()->T):T { lock.lock();try { return block() } finally { lock.unlock() } }
    private fun wrote() { writes++ }
    override fun <T> transaction(action:()->T):T = locked {
        val g=LinkedHashMap(games);val v=LinkedHashMap(values);val ver=LinkedHashMap(versions);val d=LinkedHashMap(gone);val e=events.toMutableList();val s=seq
        try { action() } catch(error:Throwable) {
            games.clear();games.putAll(g);values.clear();values.putAll(v);versions.clear();versions.putAll(ver);gone.clear();gone.putAll(d);events=e;seq=s;throw error
        }
    }
    override fun library():JSONObject = locked {
        libraryReads++
        val out=(meta("library_meta") as? JSONObject) ?: JSONObject()
        out.put("games",JSONArray(games.values.map(::JSONObject)))
    }
    override fun saveLibrary(value:JSONObject) = locked {
        val wanted=JournalRules.games(value)
        for(id in games.keys-wanted.keys)games.remove(id)
        for((id,g) in wanted)games[id]=g.toString()
        putMeta("library_meta",JournalRules.copy(value).apply { remove("games") });wrote()
    }
    override fun game(id:String):JSONObject?=locked { games[id]?.let(::JSONObject) }
    override fun putGame(game:JSONObject)=locked { games[game.getString("id")]=game.toString();wrote() }
    override fun deleteGame(id:String)=locked { games.remove(id);wrote() }
    override fun meta(key:String):Any?=locked { values[key]?.let { JSONArray(it).opt(0).takeUnless { v -> v==JSONObject.NULL } } }
    override fun putMeta(key:String,value:Any)=locked { values[key]=JSONArray().put(value).toString();wrote() }
    override fun removeMeta(key:String)=locked { values.remove(key);wrote() }
    override fun renameMeta(from:String,to:String)=locked { values.remove(from)?.let { values[to]=it };wrote() }
    override fun replaceState(state:JSONObject)=locked {
        versions.clear();gone.clear()
        val v=state.optJSONObject("versions") ?: JSONObject();for(key in v.keys())versions[key]=JournalRules.keyId(key) to v.getJSONArray(key).toString()
        val d=state.optJSONObject("deleted") ?: JSONObject();for(id in d.keys())gone[id]=d.getJSONObject(id).toString()
        putMeta("pending",state.optJSONArray("pending") ?: JSONArray())
    }
    override fun dropRemoteRows()=locked { events.removeAll { it.origin=="remote" };wrote() }
    override fun append(event:JSONObject,origin:String):Long=locked { seq++;events.add(JournalRow(seq,origin,JournalRules.copy(event).apply { if(origin=="local")put("seq",seq) }));wrote();seq }
    override fun rows(since:Long,origin:String?)=locked { events.filter { it.localSeq>since && (origin==null || origin==it.origin) } }
    override fun count(since:Long,origin:String)=rows(since,origin).size
    override fun version(key:String):JSONArray?=locked { versions[key]?.second?.let(::JSONArray) }
    override fun versionsOf(id:String)=locked { versions.filterValues { it.first==id }.mapValues { JSONArray(it.value.second) } }
    override fun putVersion(key:String,id:String?,stamp:JSONArray)=locked { versions[key]=id to stamp.toString();wrote() }
    override fun deleted(id:String):JSONObject?=locked { gone[id]?.let(::JSONObject) }
    override fun putDeleted(id:String,game:JSONObject)=locked { gone[id]=game.toString();wrote() }
    override fun removeDeleted(id:String)=locked { gone.remove(id);wrote() }
    override fun compact(published:Long)=locked { events.removeAll { it.origin=="remote" || it.localSeq<=published };wrote() }
    /** Estado no formato do snapshot, para comparar com a junção em memória. */
    fun state():JSONObject = locked {
        val v=JSONObject();for((key,value) in versions)v.put(key,JSONArray(value.second))
        val d=JSONObject();for((id,raw) in gone)d.put(id,JSONObject(raw))
        JSONObject().put("versions",v).put("deleted",d).put("pending",meta("pending") as? JSONArray ?: JSONArray())
    }
}
