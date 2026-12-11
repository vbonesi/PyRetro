package com.pyretro.app
import android.app.Activity
import android.app.Instrumentation
import android.os.Bundle
import org.json.JSONArray
import org.json.JSONObject
import java.util.UUID

/** SQLite real em bases descartáveis; nenhum dado do usuário é alterado. */
class JournalSmoke(private val test:Instrumentation) {
    fun run() {
        val context=test.targetContext;val name="journal-smoke-"+UUID.randomUUID();val result=Bundle()
        val first=AndroidJournalDb.open(context,"$name-a.db");val second=AndroidJournalDb.open(context,"$name-b.db")
        val local=LibraryStore(context,"$name-library")
        var ok=false
        try {
            val cloud=MemoryCloudStorage();val a=LibraryJournal(first,"pc");val b=LibraryJournal(second,"phone")
            val base=JSONObject().put("games",JSONArray().put(JSONObject().put("id","fixture").put("nome","Sintético").put("nota",0)))
            a.seed(base);b.seed(base)
            first.transaction { val changed=a.library();changed.getJSONArray("games").getJSONObject(0).put("nota",9);a.record(changed) }
            check(a.publish(cloud)==1);check(b.pull(cloud)==1);check(b.pull(cloud)==0);check(second.game("fixture")!!.getInt("nota")==9)
            val changed=b.library();changed.getJSONArray("games").getJSONObject(0).put("favorite",true).put("_play_sessions",JSONObject().put("phone:session",60));b.record(changed)
            check(b.publish(cloud)==2);check(a.pull(cloud)==2);check(first.game("fixture")!!.getJSONObject("_play_sessions").getInt("phone:session")==60)
            val before=first.library().toString();runCatching { first.transaction { first.saveLibrary(base);error("rollback") } };check(first.library().toString()==before)
            AndroidJournalDb.release("$name-a.db");val reopened=AndroidJournalDb.open(context,"$name-a.db")
            check(AndroidJournalDb.open(context,"$name-a.db")===reopened) { "uma instância por arquivo" }
            try { check(reopened.game("fixture")!!.getBoolean("favorite"));check(LibraryJournal(reopened,"pc").pending()==0) } finally { AndroidJournalDb.release("$name-a.db") }
            migrateFromVersion1(context,"$name-v1.db")
            val game=Game("","fixture-local","Local","NES","FC","Local.nes")
            local.prefs.edit().putString("pending:${game.key}",JSONObject().put("key",game.key).put("campos",JSONObject().put("iniciado",true)).toString())
                .putBoolean("favorite:${game.key}",true).putString("time-event:fixture",JSONObject().put("key",game.key).put("minutes",2).put("event","fixture").toString()).commit()
            val registered=local.cloudLibrary.register(game,"Local");val row=local.cloudLibrary.game(registered.getString("id"))!!
            check(row.getBoolean("iniciado") && row.getBoolean("favorite"));check(row.getJSONObject("_play_sessions").getLong(local.cloudLibrary.journal.device+":fixture")==120L)
            check(local.cached().single().id==registered.getString("id"));check(local.prefs.getString("pending:${game.key}",null)==null)
            val extras=NotebookExtras(local,context.cacheDir);extras.edit(row.getString("id"),mapOf("observacoes" to "Offline"));check(extras.record(row.getString("id"))!!.getString("observacoes")=="Offline")
            result.putString("stream","PASS: SQLite persistente, transação aninhada/rollback, dois dispositivos, replay idempotente, sessões e migração da versão 1.\n");ok=true
        } catch(error:Throwable) { result.putString("stream","FAIL: ${error.stackTraceToString()}\n") }
        finally { AndroidJournalDb.release("$name-a.db");AndroidJournalDb.release("$name-b.db");AndroidJournalDb.release("$name-v1.db");local.closeJournal();context.deleteDatabase("$name-a.db");context.deleteDatabase("$name-b.db");context.deleteDatabase("$name-v1.db");context.deleteDatabase("$name-library-library.db");context.deleteSharedPreferences("$name-library") }
        test.finish(if(ok)Activity.RESULT_OK else Activity.RESULT_CANCELED,result)
    }
    /** Banco no formato antigo (estado num JSON só, mudanças recebidas guardadas) abre já migrado, sem perder jogo, versão, apagado ou fila de envio. */
    private fun migrateFromVersion1(context:android.content.Context,file:String) {
        val base=JSONObject().put("games",JSONArray().put(JSONObject().put("id","fixture").put("nome","Sintético").put("nota",1)).put(JSONObject().put("id","x").put("nome","Apagado")))
        val removed=JSONObject("""{"op":"remove","id":"x","at":10,"device":"pc","seq":1}""");val note=JSONObject("""{"op":"set","id":"fixture","field":"nota","value":7,"at":11,"device":"pc","seq":2}""")
        val legacy=JournalRules.merge(base,listOf(removed,note))
        context.openOrCreateDatabase(file,0,null).use { db ->
            db.execSQL("CREATE TABLE games(id TEXT PRIMARY KEY,data TEXT NOT NULL)");db.execSQL("CREATE TABLE meta(key TEXT PRIMARY KEY,data TEXT NOT NULL)")
            db.execSQL("CREATE TABLE changes(seq INTEGER PRIMARY KEY AUTOINCREMENT,origin TEXT NOT NULL,event TEXT NOT NULL)")
            for(game in JournalRules.games(legacy.library).values)db.execSQL("INSERT INTO games(id,data) VALUES(?,?)",arrayOf(game.getString("id"),game.toString()))
            db.execSQL("INSERT INTO meta(key,data) VALUES('state',?)",arrayOf(JSONArray().put(legacy.state).toString()))
            db.execSQL("INSERT INTO meta(key,data) VALUES('library_meta',?)",arrayOf(JSONArray().put(JSONObject()).toString()))
            db.execSQL("INSERT INTO changes(origin,event) VALUES('remote',?)",arrayOf(removed.toString()))
            db.execSQL("INSERT INTO changes(origin,event) VALUES('local',?)",arrayOf(JSONObject("""{"op":"set","id":"fixture","field":"favorite","value":true,"seq":2}""").toString()))
            db.version=1
        }
        val migrated=AndroidJournalDb.open(context,file)
        try {
            check(migrated.meta("state")==null) { "estado antigo continuou" }
            check(migrated.game("fixture")!!.getInt("nota")==7 && migrated.game("x")==null)
            check(migrated.version(JournalRules.key("fixture","nota"))!!.getLong(2)==2L && migrated.versionsOf("x").isNotEmpty())
            check(migrated.deleted("x")!!.getString("nome")=="Apagado")
            check(migrated.rows(origin="remote").isEmpty() && migrated.rows(origin="local").single().localSeq==2L)
            // A junção continua igual: a mudança mais velha não volta o jogo apagado.
            val old=JSONObject("""{"op":"set","id":"x","field":"nota","value":3,"at":5,"device":"tablet","seq":1}""")
            migrated.transaction { StoredMergeTarget(migrated).also { JournalRules.mergeInto(it,listOf(old)) }.flush() };check(migrated.game("x")==null)
            migrated.vacuumIfPending();check(migrated.meta("vacuum-pending")==null)
        } finally { AndroidJournalDb.release(file) }
    }
}
