package com.pyretro.app

import org.json.JSONArray
import org.json.JSONObject

data class JournalRow(val localSeq:Long,val origin:String,val event:JSONObject)

/** O que a migração do banco antigo usa: dá para chamar dentro da atualização do SQLite, antes de o banco abrir. */
interface JournalStateStore {
    fun meta(key:String):Any?
    fun putMeta(key:String,value:Any)
    fun removeMeta(key:String)
    fun renameMeta(from:String,to:String)
    /** Troca versões, apagados e pendentes pelos de [state] (formato do snapshot do notebook: {versions, deleted, pending}). */
    fun replaceState(state:JSONObject)
    /** Mudanças recebidas de outros aparelhos: o app nunca as relê (o recibo de cada aparelho fica em `remote:<aparelho>`). */
    fun dropRemoteRows()
}

/**
 * Biblioteca e diário locais. O estado da junção (versão de cada campo, jogos apagados, mudanças à espera do cadastro) fica um
 * registro por linha: uma edição ou um segmento lê e grava só os jogos e campos que toca (antes, um JSON de 7 MB ou mais era lido e
 * regravado a cada edição e a cada sincronização).
 */
interface JournalDb:JournalStateStore {
    fun <T> transaction(action:()->T):T
    fun library():JSONObject
    fun saveLibrary(value:JSONObject)
    fun game(id:String):JSONObject?
    /** Grava pelo `id` do jogo; um jogo que já existe fica no mesmo lugar da lista. */
    fun putGame(game:JSONObject)
    fun deleteGame(id:String)
    fun append(event:JSONObject,origin:String):Long
    fun rows(since:Long=0,origin:String?=null):List<JournalRow>
    fun count(since:Long,origin:String):Int
    fun version(key:String):JSONArray?
    /** Todas as versões de um jogo (chave → carimbo), pelo índice do id. */
    fun versionsOf(id:String):Map<String,JSONArray>
    fun putVersion(key:String,id:String?,stamp:JSONArray)
    fun deleted(id:String):JSONObject?
    fun putDeleted(id:String,game:JSONObject)
    fun removeDeleted(id:String)
    /** Tira as mudanças locais já publicadas até [published] e as recebidas; a numeração local continua de onde estava. */
    fun compact(published:Long)
}
data class JournalMerge(val library:JSONObject,val applied:Int,val state:JSONObject)

/** Onde a junção lê e grava: tudo em memória ([JsonMergeTarget], espelho do Python) ou registro a registro no banco ([StoredMergeTarget]). */
interface MergeTarget {
    fun game(id:String):JSONObject?
    fun putGame(id:String,game:JSONObject)
    fun removeGame(id:String):JSONObject?
    fun putLibraryField(field:String,value:Any)
    fun version(key:String):JSONArray?
    fun versionsOf(id:String):Collection<JSONArray>
    fun putVersion(key:String,id:String?,stamp:JSONArray)
    fun deleted(id:String):JSONObject?
    fun putDeleted(id:String,game:JSONObject)
    fun removeDeleted(id:String)
    var pending:List<JSONObject>
}

/** Espelho de core/journal_rules.py e library_journal.diff; sem dependência Android. */
object JournalRules {
    /** Texto da tela quando o banco é de uma versão mais nova do app (APK antiga instalada por cima). */
    fun newerAppMessage(found:Int,supported:Int)=
        "A Biblioteca deste celular foi gravada por uma versão mais nova do PyRetro (banco v$found; esta versão lê até a v$supported). " +
        "Instale de novo a versão mais nova: nada foi apagado. Para ficar nesta versão é preciso limpar os dados do app, o que perde as mudanças ainda não enviadas."
    val ops=setOf("add","remove","set","unset","meta","session")
    fun copy(value:JSONObject)=JSONObject(value.toString())
    fun same(a:Any?,b:Any?):Boolean {
        if(a==null || a==JSONObject.NULL)return b==null || b==JSONObject.NULL
        if(b==null || b==JSONObject.NULL)return false
        if(a is Number && b is Number)return a.toDouble()==b.toDouble()
        if(a is JSONObject && b is JSONObject)return a.keys().asSequence().toSet()==b.keys().asSequence().toSet() && a.keys().asSequence().all { same(a.opt(it),b.opt(it)) }
        if(a is JSONArray && b is JSONArray)return a.length()==b.length() && (0 until a.length()).all { same(a.opt(it),b.opt(it)) }
        return a==b
    }
    fun games(library:JSONObject):LinkedHashMap<String,JSONObject> {
        val rows=library.optJSONArray("games") ?: JSONArray();val out=linkedMapOf<String,JSONObject>()
        for(i in 0 until rows.length()) { val g=rows.getJSONObject(i);val id=g.getString("id");require(id.isNotBlank() && id !in out) { "Biblioteca com identidade inválida/duplicada." };out[id]=g }
        return out
    }
    fun clock(now:Double,seen:Double)=maxOf(now,Math.nextUp(seen))
    fun diff(before:JSONObject,after:JSONObject):List<JSONObject> {
        val old=games(before);val new=games(after);val changes=mutableListOf<JSONObject>()
        for((id,g) in new) {
            val previous=old[id]
            if(previous==null) { changes.add(JSONObject().put("op","add").put("id",id).put("value",copy(g)));continue }
            for(field in (previous.keys().asSequence().toSet()+g.keys().asSequence().toSet()).sorted()) {
                if(field=="_play_sessions") {
                    val sessions=g.optJSONObject(field) ?: JSONObject();val known=previous.optJSONObject(field) ?: JSONObject()
                    for(event in sessions.keys())if(!known.has(event))changes.add(JSONObject().put("op","session").put("id",id).put("value",JSONObject().put("event",event).put("seconds",sessions.getLong(event))))
                } else if(previous.has(field)!=g.has(field) || !same(previous.opt(field),g.opt(field))) {
                    val c=JSONObject().put("op",if(g.has(field))"set" else "unset").put("id",id).put("field",field)
                    if(g.has(field))c.put("value",g.opt(field));changes.add(c)
                }
            }
        }
        for(id in old.keys-new.keys)changes.add(JSONObject().put("op","remove").put("id",id))
        for(field in ((before.keys().asSequence().toSet()+after.keys().asSequence().toSet())-"games").sorted())
            if(!same(before.opt(field),after.opt(field)))changes.add(JSONObject().put("op","meta").put("field",field).put("value",after.opt(field) ?: JSONObject.NULL))
        return changes
    }
    fun valid(c:JSONObject):Boolean {
        val op=c.optString("op");if(op !in ops)return false
        if(op!="meta" && (c.opt("id") !is String || c.optString("id").length !in 1..512))return false
        if(op in setOf("set","unset","meta") && (c.opt("field") !is String || c.optString("field").isBlank() || c.optString("field") in setOf("id","games","_play_sessions")))return false
        if(op=="add" && c.optJSONObject("value")?.optString("id")!=c.optString("id"))return false
        if(op=="session") {
            val v=c.optJSONObject("value") ?: return false;val seconds=v.opt("seconds") as? Number ?: return false
            return v.opt("event") is String && v.optString("event").length in 1..256 && seconds.toDouble()==seconds.toLong().toDouble() && seconds.toLong() in 1..365L*86400
        }
        return true
    }
    fun key(id:String?,field:String?)=JSONArray().put(id ?: JSONObject.NULL).put(field ?: JSONObject.NULL).toString()
    /** Jogo de uma chave de versão (null nas chaves de metadado da Biblioteca). */
    fun keyId(key:String):String? = JSONArray(key).opt(0) as? String
    private fun compare(a:JSONArray,b:JSONArray):Int = a.getDouble(0).compareTo(b.getDouble(0)).takeIf { it!=0 }
        ?: a.getString(1).compareTo(b.getString(1)).takeIf { it!=0 } ?: a.getLong(2).compareTo(b.getLong(2))
    fun merge(base:JSONObject,changes:List<JSONObject>,previous:JSONObject=JSONObject(),replayPending:Boolean=true):JournalMerge {
        val target=JsonMergeTarget(base,previous);val applied=mergeInto(target,changes,replayPending)
        return JournalMerge(target.library(),applied,target.state)
    }
    /** A junção em si; [merge] e o banco ([StoredMergeTarget]) usam a mesma regra. Devolve quantas mudanças valeram. */
    fun mergeInto(t:MergeTarget,changes:List<JSONObject>,replayPending:Boolean=true):Int {
        var batch=changes;var replay=replayPending;var total=0
        while(true) {
            val waiting=mutableListOf<JSONObject>();val incoming=mutableListOf<JSONObject>()
            for(p in t.pending)if(replay)incoming.add(p) else waiting.add(p)
            incoming.addAll(batch);var applied=0
            fun version(id:String?,field:String?)=t.version(key(id,field)) ?: JSONArray().put(-1).put("").put(0)
            for(c in incoming) {
                if(!valid(c))continue
                val at=(c.opt("at") as? Number)?.toDouble() ?: continue;val seq=(c.opt("seq") as? Number)?.toLong() ?: continue
                if(!at.isFinite() || at<0 || seq<=0)continue
                val stamp=JSONArray().put(at).put(c.getString("device")).put(seq);val op=c.getString("op")
                val id=if(c.has("id"))c.getString("id") else null;val field=if(c.has("field"))c.getString("field") else null;val broad=version(id,null)
                when(op) {
                    "meta" -> { if(compare(stamp,version(null,field))<=0)continue;t.putLibraryField(field!!,c.opt("value") ?: JSONObject.NULL);t.putVersion(key(null,field),null,stamp) }
                    "remove" -> {
                        if(t.versionsOf(id!!).any { compare(stamp,it)<=0 })continue
                        t.removeGame(id)?.let { t.putDeleted(id,it) };t.putVersion(key(id,null),id,stamp)
                    }
                    "add" -> {
                        val value=c.getJSONObject("value")
                        if(compare(stamp,broad)<=0) { if(t.deleted(id!!)==null)t.putDeleted(id,copy(value));continue }
                        val game=t.game(id!!) ?: JSONObject().put("id",id).also { t.putGame(id,it) }
                        for(name in value.keys()) {
                            if(name=="_play_sessions") { val sessions=game.optJSONObject(name) ?: JSONObject().also { game.put(name,it) };val extra=value.getJSONObject(name);for(event in extra.keys())sessions.put(event,extra.get(event)) }
                            else if(compare(stamp,broad)>0 && compare(stamp,version(id,name))>0) { game.put(name,value.get(name));t.putVersion(key(id,name),id,stamp) }
                        }
                        t.removeDeleted(id)
                    }
                    else -> {
                        if(op!="session" && (compare(stamp,broad)<=0 || compare(stamp,version(id,field))<=0))continue
                        var game=t.game(id!!)
                        if(game==null) {
                            val gone=t.deleted(id)
                            if(compare(stamp,broad)<=0 || gone==null) { if(compare(stamp,broad)>0)waiting.add(copy(c));continue }
                            game=copy(gone);t.putGame(id,game)
                        }
                        when(op) {
                            "session" -> {
                                val v=c.getJSONObject("value");val event=v.getString("event");val seconds=v.getLong("seconds")
                                val sessions=game.optJSONObject("_play_sessions") ?: JSONObject().also { game.put("_play_sessions",it) }
                                // Mesmo evento com outro tempo: parar preserva o diário dos dois lados (como no notebook); a mensagem diz qual jogo.
                                if(sessions.has(event)) { require(sessions.getLong(event)==seconds) { "Sessão de jogo com tempos diferentes em dois aparelhos (\"${game.optString("nome",id)}\", evento $event: ${sessions.getLong(event)} s × $seconds s). A sincronização da Biblioteca parou para não perder dados; corrija o tempo desse jogo no notebook." };continue }
                                sessions.put(event,seconds);t.putVersion(key(id,"_play_sessions:$event"),id,stamp)
                            }
                            "set" -> { game.put(field!!,c.opt("value") ?: JSONObject.NULL);t.putVersion(key(id,field),id,stamp) }
                            "unset" -> { game.remove(field);t.putVersion(key(id,field),id,stamp) }
                        }
                    }
                }
                applied++
            }
            total+=applied
            val unique=waiting.associateBy { it.getString("device")+":"+it.getLong("seq") }.values;require(unique.size<=10000)
            val ready=if(replay)unique.filter { val id=it.optString("id");t.game(id)!=null || t.deleted(id)!=null } else emptyList()
            t.pending=if(replay)unique.filter { it !in ready } else unique.toList()
            if(ready.isEmpty())return total
            batch=ready;replay=true
        }
    }
}

/** Biblioteca e estado inteiros em memória: o formato do snapshot e dos testes de paridade com o Python. */
class JsonMergeTarget(base:JSONObject,previous:JSONObject=JSONObject()):MergeTarget {
    private val data=JournalRules.copy(base);val state=JournalRules.copy(previous)
    private val versions=state.optJSONObject("versions") ?: JSONObject().also { state.put("versions",it) }
    private val gone=state.optJSONObject("deleted") ?: JSONObject().also { state.put("deleted",it) }
    private val games=JournalRules.games(data)
    fun library():JSONObject=data.put("games",JSONArray(games.values.toList()))
    override fun game(id:String)=games[id]
    override fun putGame(id:String,game:JSONObject) { games[id]=game }
    override fun removeGame(id:String)=games.remove(id)
    override fun putLibraryField(field:String,value:Any) { data.put(field,value) }
    override fun version(key:String):JSONArray?=versions.optJSONArray(key)
    override fun versionsOf(id:String)=versions.keys().asSequence().filter { JSONArray(it).opt(0)==id }.map { versions.getJSONArray(it) }.toList()
    override fun putVersion(key:String,id:String?,stamp:JSONArray) { versions.put(key,stamp) }
    override fun deleted(id:String):JSONObject?=gone.optJSONObject(id)
    override fun putDeleted(id:String,game:JSONObject) { gone.put(id,game) }
    override fun removeDeleted(id:String) { gone.remove(id) }
    override var pending:List<JSONObject>
        get()=state.optJSONArray("pending")?.let { a -> (0 until a.length()).map(a::getJSONObject) } ?: emptyList()
        set(value) { state.put("pending",JSONArray(value)) }
}

/**
 * Junção direto no banco: lê só os jogos, versões e apagados que as mudanças tocam e, em [flush], grava só o que mudou.
 * Roda dentro de uma transação do [JournalDb].
 */
class StoredMergeTarget(private val db:JournalDb):MergeTarget {
    private val games=LinkedHashMap<String,JSONObject?>();private val original=HashMap<String,String?>()
    private val versions=LinkedHashMap<String,Pair<String?,JSONArray>>();private val versionCache=HashMap<String,JSONArray?>()
    private val gone=HashMap<String,JSONObject?>();private val goneChanged=LinkedHashSet<String>()
    private var libraryMeta:JSONObject?=null
    private var waiting:List<JSONObject>?=null;private var waitingOriginal=""
    override fun game(id:String):JSONObject? {
        if(id !in games) { val row=db.game(id);games[id]=row;original[id]=row?.toString() }
        return games[id]
    }
    override fun putGame(id:String,game:JSONObject) { game(id);games[id]=game }
    override fun removeGame(id:String):JSONObject? { val row=game(id);games[id]=null;return row }
    override fun putLibraryField(field:String,value:Any) {
        val meta=libraryMeta ?: ((db.meta("library_meta") as? JSONObject)?.let(JournalRules::copy) ?: JSONObject()).also { libraryMeta=it }
        meta.put(field,value)
    }
    override fun version(key:String):JSONArray? = versions[key]?.second ?: versionCache.getOrPut(key) { db.version(key) }
    override fun versionsOf(id:String):Collection<JSONArray> = (db.versionsOf(id)+versions.filterValues { it.first==id }.mapValues { it.value.second }).values
    override fun putVersion(key:String,id:String?,stamp:JSONArray) { versions[key]=id to stamp }
    override fun deleted(id:String):JSONObject? = if(id in gone)gone[id] else db.deleted(id).also { gone[id]=it }
    override fun putDeleted(id:String,game:JSONObject) { gone[id]=game;goneChanged.add(id) }
    override fun removeDeleted(id:String) { if(deleted(id)!=null) { gone[id]=null;goneChanged.add(id) } }
    override var pending:List<JSONObject>
        get()=waiting ?: (db.meta("pending") as? JSONArray ?: JSONArray()).let { a -> waitingOriginal=a.toString();(0 until a.length()).map(a::getJSONObject).also { waiting=it } }
        set(value) { if(waiting==null)pending;waiting=value }
    fun flush() {
        for((id,row) in games) { val before=original[id];if(row==null) { if(before!=null)db.deleteGame(id) } else if(row.toString()!=before)db.putGame(row) }
        for((key,value) in versions)db.putVersion(key,value.first,value.second)
        for(id in goneChanged)gone[id]?.let { db.putDeleted(id,it) } ?: db.removeDeleted(id)
        libraryMeta?.let { db.putMeta("library_meta",it) }
        waiting?.let { val raw=JSONArray(it);if(raw.toString()!=waitingOriginal)db.putMeta("pending",raw) }
    }
}

/** Banco da versão 1 (estado num JSON só) → estado por registro. Roda dentro da transação da atualização do banco: se falhar, nada muda. */
object JournalMigration {
    fun toRecords(store:JournalStateStore) {
        val legacy=runCatching { store.meta("state") }
        when(val state=legacy.getOrNull()) {
            is JSONObject -> if(runCatching { store.replaceState(state) }.isSuccess)store.removeMeta("state") else { store.replaceState(JSONObject());store.renameMeta("state","state-v1-ilegivel") }
            // Estado ilegível: a Biblioteca e a fila de envio seguem intactas; o texto antigo fica guardado à parte e a junção recomeça sem versões.
            null -> if(legacy.isFailure)store.renameMeta("state","state-v1-ilegivel")
            else -> store.renameMeta("state","state-v1-ilegivel")
        }
        store.dropRemoteRows();store.putMeta("vacuum-pending",true)
    }
}

/** Uma instância por nome no processo inteiro. */
class ProcessShared<T> {
    private val items=HashMap<String,T>()
    @Synchronized fun get(name:String,create:()->T):T=items.getOrPut(name,create)
    @Synchronized fun remove(name:String):T?=items.remove(name)
}

/** Diário transacional: recibos e relógio só avançam depois da gravação local. */
class LibraryJournal(private val db:JournalDb,val device:String,private val now:()->Double={ System.currentTimeMillis()/1000.0 }) {
    init { require(Regex("[A-Za-z0-9][A-Za-z0-9_.-]{0,127}").matches(device)) }
    fun library()=db.library()
    fun pending()=db.count((db.meta("published") as? Number)?.toLong() ?: 0,"local")
    /** Biblioteca inteira depois da mudança (caminho raro: sair dos Desejados). */
    fun record(after:JSONObject):Int=db.transaction {
        val changes=JournalRules.diff(db.library(),after);if(changes.isEmpty())return@transaction 0
        stamp(changes);db.saveLibrary(after);changes.size
    }
    /** Só os jogos de [after] (id → registro; null = apagar): lê e compara apenas eles, não a Biblioteca inteira. */
    fun recordGames(after:Map<String,JSONObject?>):Int=db.transaction {
        fun library(rows:Collection<JSONObject?>)=JSONObject().put("games",JSONArray(rows.filterNotNull()))
        val changes=JournalRules.diff(library(after.keys.map(db::game)),library(after.values));if(changes.isEmpty())return@transaction 0
        stamp(changes)
        for((id,row) in after)if(row==null)db.deleteGame(id) else { require(row.optString("id")==id);db.putGame(JournalRules.copy(row)) }
        changes.size
    }
    /** Numera as mudanças, guarda-as na fila de envio e atualiza versões/apagados; a Biblioteca fica como o chamador pediu. */
    private fun stamp(changes:List<JSONObject>) {
        val at=JournalRules.clock(now(),(db.meta("last_at") as? Number)?.toDouble() ?: 0.0)
        for(c in changes) { c.put("at",at).put("device",device);val seq=db.append(c,"local");c.put("seq",seq) }
        StoredMergeTarget(db).also { JournalRules.mergeInto(it,changes,replayPending=false) }.flush()
        db.putMeta("last_at",at)
    }
    fun seed(library:JSONObject)=db.transaction { if(db.meta("seeded")!=true) { db.saveLibrary(library);db.putMeta("seeded",true) } }
    fun bootstrap(snapshot:JSONObject,checkpoint:JSONObject)=db.transaction {
        if(db.meta("cloud_loaded")==true)return@transaction
        val locals=db.rows(origin="local").map { it.event };val merged=JournalRules.merge(snapshot,locals,checkpoint.optJSONObject("state") ?: JSONObject())
        db.saveLibrary(merged.library);db.replaceState(merged.state)
        db.putMeta("last_at",maxOf((db.meta("last_at") as? Number)?.toDouble() ?: 0.0,checkpoint.optDouble("last_at",0.0)))
        checkpoint.optJSONObject("cursors")?.let { cursors -> for(who in cursors.keys())if(who!=device)db.putMeta("remote:$who",cursors.getLong(who)) }
        db.putMeta("seeded",true);db.putMeta("cloud_loaded",true)
    }
    fun publish(store:CloudStorage):Int {
        var sent=0
        while(true) {
            val done=(db.meta("published") as? Number)?.toLong() ?: 0
            val rows=db.rows(done,"local").take(2000);if(rows.isEmpty())return sent
            val first=rows.first().localSeq;val last=rows.last().localSeq
            val segment=JSONObject().put("device",device).put("from",first).put("to",last).put("changes",JSONArray(rows.map { it.event }))
            val path="journal/$device/${"%012d".format(java.util.Locale.ROOT,first)}-${"%012d".format(java.util.Locale.ROOT,last)}.json"
            try { store.put(path,segment.toString().toByteArray()) }
            catch(_:CloudExists) { require(JournalRules.same(JSONObject(String(store.get(path),Charsets.UTF_8)),segment)) { "Segmento remoto diverge; fila preservada." } }
            db.transaction { db.putMeta("published",maxOf(last,(db.meta("published") as? Number)?.toLong() ?: 0)) };sent+=rows.size
        }
    }
    /** Depois de publicar: o que já está na nuvem sai da fila local. Antes de a Biblioteca vir da nuvem nada sai (a primeira carga reaplica as mudanças locais). */
    fun compact()=db.transaction { if(db.meta("cloud_loaded")==true)db.compact((db.meta("published") as? Number)?.toLong() ?: 0) }
    /** Segmentos que o último [pull] não conseguiu ler: o recibo daquele aparelho não avança e eles são tentados de novo. */
    var unreadable:List<String> = emptyList();private set
    fun pull(store:CloudStorage):Int {
        var applied=0
        val bad=mutableListOf<String>();val stopped=mutableSetOf<String>()
        val paths=store.list("journal").map { it.path }.filter { Regex("journal/[A-Za-z0-9][A-Za-z0-9_.-]{0,127}/[0-9]+-[0-9]+\\.json").matches(it) }.sorted()
        val ranges=Regex("/([0-9]+)-([0-9]+)\\.json$")
        for(path in paths) {
            val who=path.split('/')[1];if(who==device || who in stopped)continue
            // O nome do segmento já diz até onde ele vai: o que o recibo cobre não se baixa de novo (160 segmentos a cada sincronização
            // deixavam as mudanças novas, que ficam no fim da fila, para depois do prazo da sincronização em segundo plano).
            val named=ranges.find(path)?.groupValues
            if(named!=null && named[2].toLong()<=((db.meta("remote:$who") as? Number)?.toLong() ?: 0))continue
            // Download truncado ou arquivo corrompido para só aquele aparelho (pular perderia as mudanças); o resto e o envio seguem.
            val segment:JSONObject;val first:Long;val last:Long
            try { segment=JSONObject(String(store.get(path),Charsets.UTF_8));first=segment.getLong("from");last=segment.getLong("to") }
            catch(error:Exception) {
                if(error !is CloudNotFound && error !is org.json.JSONException)throw error
                bad.add(path);stopped.add(who);continue
            }
            require(segment.getString("device")==who && first>0 && last>=first && (named==null || (named[1].toLong()==first && named[2].toLong()==last))) { "Segmento inválido; recibo preservado." }
            val rows=segment.getJSONArray("changes");require(rows.length()<=2000);val events=mutableListOf<JSONObject>();val sequences=mutableSetOf<Long>()
            for(i in 0 until rows.length()) {
                val c=JournalRules.copy(rows.getJSONObject(i));if(c.optString("op") !in JournalRules.ops)continue
                val at=(c.opt("at") as? Number)?.toDouble();val seq=(c.opt("seq") as? Number)?.toLong()
                require(JournalRules.valid(c) && at!=null && at.isFinite() && at>=0 && seq!=null && seq in first..last && sequences.add(seq)) { "Mudança inválida; recibo preservado." }
                events.add(c.put("device",who))
            }
            db.transaction {
                val seen=(db.meta("remote:$who") as? Number)?.toLong() ?: 0;if(last<=seen)return@transaction
                val fresh=events.filter { it.getLong("seq")>seen }
                val target=StoredMergeTarget(db);applied+=JournalRules.mergeInto(target,fresh);target.flush()
                db.putMeta("last_at",maxOf((db.meta("last_at") as? Number)?.toDouble() ?: 0.0,fresh.maxOfOrNull { it.getDouble("at") } ?: 0.0))
                db.putMeta("remote:$who",last)
            }
        }
        // Mudanças que esperavam o cadastro do jogo (que pode ter chegado por uma edição deste celular). Sem nenhuma, nada é lido nem gravado.
        if(((db.meta("pending") as? JSONArray)?.length() ?: 0)>0)db.transaction { val target=StoredMergeTarget(db);applied+=JournalRules.mergeInto(target,emptyList());target.flush() }
        unreadable=bad
        return applied
    }
}
