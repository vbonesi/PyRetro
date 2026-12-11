package com.pyretro.app

import android.content.ContentValues
import android.content.Context
import android.database.DatabaseUtils
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper
import org.json.JSONArray
import org.json.JSONObject

/** O banco do diário é de uma versão do app mais nova que esta; nada é lido nem gravado nele. */
class JournalFromNewerApp(val found:Int,val supported:Int):IllegalStateException(JournalRules.newerAppMessage(found,supported))

/**
 * Jogos, eventos e estado da junção em tabelas distintas; cada edição regrava apenas as linhas alteradas.
 * Uma instância por arquivo no processo ([open]): a tela, a fila de downloads e a sincronização em segundo plano usam a mesma conexão,
 * e as transações esperam a vez em vez de esbarrar na trava do SQLite ("database is locked") como faziam com uma conexão cada.
 */
class AndroidJournalDb private constructor(context:Context,name:String):SQLiteOpenHelper(context,name,null,2),JournalDb {
    companion object {
        private const val CHUNK=400_000
        private val shared=ProcessShared<AndroidJournalDb>()
        fun open(context:Context,name:String):AndroidJournalDb=shared.get(name) { AndroidJournalDb(context.applicationContext,name) }
        /** Só para testes: fecha e esquece a instância. */
        fun release(name:String) { shared.remove(name)?.close() }
    }
    init { setWriteAheadLoggingEnabled(true) }
    override fun onCreate(db:SQLiteDatabase) {
        db.execSQL("CREATE TABLE games(id TEXT PRIMARY KEY,data TEXT NOT NULL)");db.execSQL("CREATE TABLE meta(key TEXT PRIMARY KEY,data TEXT NOT NULL)")
        db.execSQL("CREATE TABLE changes(seq INTEGER PRIMARY KEY AUTOINCREMENT,origin TEXT NOT NULL,event TEXT NOT NULL)");createState(db)
    }
    private fun createState(db:SQLiteDatabase) {
        db.execSQL("CREATE TABLE IF NOT EXISTS versions(key TEXT PRIMARY KEY,id TEXT,stamp TEXT NOT NULL)");db.execSQL("CREATE INDEX IF NOT EXISTS versions_id ON versions(id)")
        db.execSQL("CREATE TABLE IF NOT EXISTS deleted(id TEXT PRIMARY KEY,data TEXT NOT NULL)")
    }
    /** Versão 1 → 2 (0.47.0): o estado de 7 MB num JSON só vira linhas (versões e apagados); as mudanças recebidas, que nunca eram relidas, saem. */
    override fun onUpgrade(db:SQLiteDatabase,oldVersion:Int,newVersion:Int) { if(oldVersion<2) { createState(db);JournalMigration.toRecords(Sql(db)) } }
    /**
     * Banco gravado por uma versão mais nova do app (APK antiga instalada por cima): o SQLiteOpenHelper derrubava o app com
     * "Can't downgrade database". Agora a casca mostra [JournalFromNewerApp] e não toca no banco (revisão da rodada 2, item A).
     */
    override fun onDowngrade(db:SQLiteDatabase,oldVersion:Int,newVersion:Int) { throw JournalFromNewerApp(oldVersion,newVersion) }
    /** Libera o espaço das linhas apagadas pela migração e pela compactação; tenta de novo na próxima sincronização se o banco estiver ocupado. */
    fun vacuumIfPending() { if(meta("vacuum-pending")==true && runCatching { writableDatabase.execSQL("VACUUM") }.isSuccess)transaction { removeMeta("vacuum-pending") } }

    /** Operações sobre uma conexão dada: a da atualização do banco (que ainda não terminou de abrir) ou a de sempre. */
    private class Sql(val db:SQLiteDatabase):JournalStateStore {
        override fun meta(key:String):Any? {
            // Valor grande (o estado antigo passava de 7 MB) não cabe na janela do cursor (2 MB): lê em pedaços (substr é por caractere).
            val text=StringBuilder();var start=1
            while(true) {
                val part=db.rawQuery("SELECT substr(data,?,?) FROM meta WHERE key=?",arrayOf(start.toString(),CHUNK.toString(),key)).use { if(it.moveToFirst())it.getString(0).orEmpty() else null } ?: return null
                if(part.isEmpty())break
                text.append(part);start+=part.length
                if(part.length<CHUNK)break
            }
            return if(text.isEmpty())null else JSONArray(text.toString()).opt(0).takeUnless { v -> v==JSONObject.NULL }
        }
        override fun putMeta(key:String,value:Any) { check(db.insertWithOnConflict("meta",null,ContentValues().apply { put("key",key);put("data",JSONArray().put(value).toString()) },SQLiteDatabase.CONFLICT_REPLACE)!=-1L) { "Falha ao gravar recibo; transação cancelada." } }
        override fun removeMeta(key:String) { db.delete("meta","key=?",arrayOf(key)) }
        override fun renameMeta(from:String,to:String) { db.delete("meta","key=?",arrayOf(to));db.execSQL("UPDATE meta SET key=? WHERE key=?",arrayOf(to,from)) }
        override fun replaceState(state:JSONObject) {
            db.delete("versions",null,null);db.delete("deleted",null,null)
            val versions=state.optJSONObject("versions") ?: JSONObject();val gone=state.optJSONObject("deleted") ?: JSONObject()
            db.compileStatement("INSERT INTO versions(key,id,stamp) VALUES(?,?,?)").use { insert ->
                for(key in versions.keys()) {
                    insert.clearBindings();insert.bindString(1,key);JournalRules.keyId(key)?.let { insert.bindString(2,it) } ?: insert.bindNull(2)
                    insert.bindString(3,versions.getJSONArray(key).toString());insert.executeInsert()
                }
            }
            db.compileStatement("INSERT INTO deleted(id,data) VALUES(?,?)").use { insert ->
                for(id in gone.keys()) { insert.clearBindings();insert.bindString(1,id);insert.bindString(2,gone.getJSONObject(id).toString());insert.executeInsert() }
            }
            check(DatabaseUtils.queryNumEntries(db,"versions")==versions.length().toLong() && DatabaseUtils.queryNumEntries(db,"deleted")==gone.length().toLong()) { "Estado do diário incompleto; transação cancelada." }
            putMeta("pending",state.optJSONArray("pending") ?: JSONArray())
        }
        override fun dropRemoteRows() { db.delete("changes","origin=?",arrayOf("remote")) }
        fun game(id:String):JSONObject?=db.rawQuery("SELECT data FROM games WHERE id=?",arrayOf(id)).use { if(it.moveToFirst())JSONObject(it.getString(0)) else null }
        fun putGame(id:String,raw:String) {
            if(db.update("games",ContentValues().apply { put("data",raw) },"id=?",arrayOf(id))==0)
                check(db.insert("games",null,ContentValues().apply { put("id",id);put("data",raw) })!=-1L) { "Falha ao gravar jogo; transação cancelada." }
        }
    }
    private val sql get()=Sql(writableDatabase)

    override fun <T> transaction(action:()->T):T {
        val db=writableDatabase;db.beginTransaction()
        return try { action().also { db.setTransactionSuccessful() } } finally { db.endTransaction() }
    }
    override fun library():JSONObject {
        val out=(meta("library_meta") as? JSONObject)?.let(JournalRules::copy) ?: JSONObject();val games=JSONArray()
        readableDatabase.rawQuery("SELECT data FROM games ORDER BY rowid",null).use { c -> while(c.moveToNext())games.put(JSONObject(c.getString(0))) }
        return out.put("games",games)
    }
    override fun game(id:String):JSONObject?=sql.game(id)
    /** Todos os registros por id, numa consulta só (listas com milhares de jogos). */
    fun games():Map<String,JSONObject> = HashMap<String,JSONObject>().also { out ->
        readableDatabase.rawQuery("SELECT id,data FROM games",null).use { c -> while(c.moveToNext())out[c.getString(0)]=JSONObject(c.getString(1)) }
    }
    override fun putGame(game:JSONObject)=sql.putGame(game.getString("id"),game.toString())
    override fun deleteGame(id:String) { writableDatabase.delete("games","id=?",arrayOf(id)) }
    override fun saveLibrary(value:JSONObject) {
        val db=writableDatabase;val wanted=JournalRules.games(value);val old=HashMap<String,String>();val write=sql
        db.rawQuery("SELECT id,data FROM games",null).use { c -> while(c.moveToNext())old[c.getString(0)]=c.getString(1) }
        for(id in old.keys-wanted.keys)db.delete("games","id=?",arrayOf(id))
        for((id,game) in wanted) { val raw=game.toString();if(old[id]!=raw)write.putGame(id,raw) }
        val metadata=JournalRules.copy(value).apply { remove("games") };putMeta("library_meta",metadata)
    }
    override fun meta(key:String):Any?=sql.meta(key)
    override fun putMeta(key:String,value:Any)=sql.putMeta(key,value)
    override fun removeMeta(key:String)=sql.removeMeta(key)
    override fun renameMeta(from:String,to:String)=sql.renameMeta(from,to)
    override fun replaceState(state:JSONObject)=sql.replaceState(state)
    override fun dropRemoteRows()=sql.dropRemoteRows()
    override fun append(event:JSONObject,origin:String):Long {
        val db=writableDatabase;val seq=db.insertOrThrow("changes",null,ContentValues().apply { put("origin",origin);put("event",event.toString()) })
        if(origin=="local")db.update("changes",ContentValues().apply { put("event",JournalRules.copy(event).put("seq",seq).toString()) },"seq=?",arrayOf(seq.toString()))
        return seq
    }
    override fun rows(since:Long,origin:String?):List<JournalRow> {
        val out=mutableListOf<JournalRow>();val where=if(origin==null)"seq>?" else "seq>? AND origin=?";val args=if(origin==null)arrayOf(since.toString()) else arrayOf(since.toString(),origin)
        readableDatabase.rawQuery("SELECT seq,origin,event FROM changes WHERE $where ORDER BY seq",args).use { c -> while(c.moveToNext())out.add(JournalRow(c.getLong(0),c.getString(1),JSONObject(c.getString(2)))) };return out
    }
    override fun count(since:Long,origin:String):Int=DatabaseUtils.queryNumEntries(readableDatabase,"changes","seq>? AND origin=?",arrayOf(since.toString(),origin)).toInt()
    override fun version(key:String):JSONArray?=readableDatabase.rawQuery("SELECT stamp FROM versions WHERE key=?",arrayOf(key)).use { if(it.moveToFirst())JSONArray(it.getString(0)) else null }
    override fun versionsOf(id:String):Map<String,JSONArray> = HashMap<String,JSONArray>().also { out ->
        readableDatabase.rawQuery("SELECT key,stamp FROM versions WHERE id=?",arrayOf(id)).use { c -> while(c.moveToNext())out[c.getString(0)]=JSONArray(c.getString(1)) }
    }
    override fun putVersion(key:String,id:String?,stamp:JSONArray) {
        check(writableDatabase.insertWithOnConflict("versions",null,ContentValues().apply { put("key",key);if(id==null)putNull("id") else put("id",id);put("stamp",stamp.toString()) },SQLiteDatabase.CONFLICT_REPLACE)!=-1L) { "Falha ao gravar versão; transação cancelada." }
    }
    override fun deleted(id:String):JSONObject?=readableDatabase.rawQuery("SELECT data FROM deleted WHERE id=?",arrayOf(id)).use { if(it.moveToFirst())JSONObject(it.getString(0)) else null }
    override fun putDeleted(id:String,game:JSONObject) {
        check(writableDatabase.insertWithOnConflict("deleted",null,ContentValues().apply { put("id",id);put("data",game.toString()) },SQLiteDatabase.CONFLICT_REPLACE)!=-1L) { "Falha ao gravar jogo apagado; transação cancelada." }
    }
    override fun removeDeleted(id:String) { writableDatabase.delete("deleted","id=?",arrayOf(id)) }
    override fun compact(published:Long) { writableDatabase.delete("changes","origin=? OR (origin=? AND seq<=?)",arrayOf("remote","local",published.toString())) }
}
