package com.pyretro.app

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import java.util.Collections
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import kotlin.random.Random

/** Estado do diário por registro (0.47.0): mesma junção do formato antigo, migração sem perda, uma conexão por processo e compactação. */
class JournalStorageTest {
    private fun base()=JSONObject().put("games",JSONArray((1..6).map { JSONObject().put("id","g$it").put("nome","Jogo $it").put("nota",it) }))

    /** Mudanças variadas de três aparelhos, com remoção, recadastro, jogo que só chega depois (fica pendente), sessões e metadado. */
    private fun events(seed:Int):List<JSONObject> {
        val r=Random(seed);val out=mutableListOf<JSONObject>();val seqs=HashMap<String,Long>()
        repeat(160) {
            val device=listOf("pc","tablet","celular2")[r.nextInt(3)];val seq=seqs.merge(device,1L,Long::plus)!!
            val id="g${r.nextInt(1,9)}";val at=1000.0+r.nextInt(400)
            val c=when(r.nextInt(8)) {
                0 -> JSONObject().put("op","remove").put("id",id)
                1 -> JSONObject().put("op","add").put("id",id).put("value",JSONObject().put("id",id).put("nome","Novo $id").put("genero","Ação"))
                2 -> JSONObject().put("op","unset").put("id",id).put("field","genero")
                3 -> JSONObject().put("op","session").put("id",id).put("value",JSONObject().put("event","$device:$seq").put("seconds",60*(1+r.nextInt(30))))
                4 -> JSONObject().put("op","meta").put("field","versao").put("value",r.nextInt(100))
                else -> JSONObject().put("op","set").put("id",id).put("field",listOf("nota","favorite","genero")[r.nextInt(3)]).put("value",r.nextInt(12))
            }
            out.add(c.put("at",at).put("device",device).put("seq",seq))
        }
        return out
    }
    private fun library(db:MemoryJournalDb)=JournalRules.games(db.library())
    private fun assertSameLibrary(expected:JSONObject,db:MemoryJournalDb) {
        val want=JournalRules.games(expected);val got=library(db)
        assertEquals(want.keys,got.keys)
        for((id,g) in want)assertTrue("jogo $id",JournalRules.same(g,got.getValue(id)))
        for(field in expected.keys().asSequence().filter { it!="games" })assertTrue("metadado $field",JournalRules.same(expected.opt(field),db.library().opt(field)))
    }
    private fun assertSameState(expected:JSONObject,db:MemoryJournalDb) {
        val got=db.state()
        assertTrue("versões",JournalRules.same(expected.optJSONObject("versions") ?: JSONObject(),got.getJSONObject("versions")))
        assertTrue("apagados",JournalRules.same(expected.optJSONObject("deleted") ?: JSONObject(),got.getJSONObject("deleted")))
        assertTrue("pendentes",JournalRules.same(expected.optJSONArray("pending") ?: JSONArray(),got.getJSONArray("pending")))
    }
    private fun stored(db:MemoryJournalDb,batch:List<JSONObject>)=db.transaction { StoredMergeTarget(db).let { t -> JournalRules.mergeInto(t,batch).also { t.flush() } } }

    @Test fun storedMergeMatchesTheInMemoryMergeInEveryOrder() {
        for(seed in 1..12) {
            val all=events(seed)
            for(order in listOf(all,all.reversed(),all.shuffled(Random(seed)))) {
                var data=base();var state=JSONObject();var appliedJson=0
                val db=MemoryJournalDb();db.saveLibrary(base());var appliedDb=0
                for(batch in order.chunked(7)) {
                    val r=JournalRules.merge(data,batch,state);data=r.library;state=r.state;appliedJson+=r.applied
                    appliedDb+=stored(db,batch)
                }
                assertEquals(appliedJson,appliedDb);assertSameLibrary(data,db);assertSameState(state,db)
            }
        }
    }

    @Test fun migrationFromTheSingleJsonStateLosesNothing() {
        val all=events(7);val (before,after)=all.partition { all.indexOf(it)<100 }
        val legacy=JournalRules.merge(base(),before)
        val db=MemoryJournalDb();db.saveLibrary(legacy.library);db.putMeta("state",legacy.state);db.putMeta("remote:pc",40L)
        db.append(JSONObject().put("op","set"),"remote");db.append(JSONObject().put("op","set").put("id","g1"),"local")
        assertTrue("o caso de teste precisa de versões e apagados",legacy.state.getJSONObject("versions").length()>10 && legacy.state.getJSONObject("deleted").length()>0)

        db.transaction { JournalMigration.toRecords(db) }
        assertNull(db.meta("state"));assertEquals(true,db.meta("vacuum-pending"));assertEquals(40L,(db.meta("remote:pc") as Number).toLong())
        assertEquals(listOf("local"),db.events.map { it.origin })
        assertSameLibrary(legacy.library,db);assertSameState(legacy.state,db)
        // O que chega depois da migração tem o mesmo resultado que teria no formato antigo.
        val next=JournalRules.merge(legacy.library,after,legacy.state);val applied=stored(db,after)
        assertEquals(next.applied,applied);assertSameLibrary(next.library,db);assertSameState(next.state,db)
    }

    @Test fun unreadableLegacyStateIsKeptAsideAndTheLibraryStays() {
        val db=MemoryJournalDb();db.saveLibrary(base());db.values["state"]="{quebrado"
        db.transaction { JournalMigration.toRecords(db) }
        assertNull(db.values["state"]);assertEquals("{quebrado",db.values["state-v1-ilegivel"])
        assertEquals(6,library(db).size);assertEquals(0,db.state().getJSONObject("versions").length())
    }

    @Test fun recordingOneGameDoesNotReadTheWholeLibrary() {
        val db=MemoryJournalDb();val journal=LibraryJournal(db,"celular",now={ 2000.0 });journal.seed(base())
        val reads=db.libraryReads
        val row=db.game("g3")!!.put("favorite",true)
        assertEquals(1,journal.recordGames(mapOf("g3" to row)))
        assertEquals("só o jogo tocado é lido",reads,db.libraryReads)
        assertTrue(library(db).getValue("g3").getBoolean("favorite"));assertEquals(1,journal.pending())
        assertNotNull(db.version(JournalRules.key("g3","favorite")))
        assertEquals("nada mudou, nada é gravado",0,journal.recordGames(mapOf("g3" to db.game("g3"))))
        // Jogo novo pelo mesmo caminho vira "add" com o registro inteiro.
        assertEquals(1,journal.recordGames(mapOf("novo" to JSONObject().put("id","novo").put("nome","Novo"))))
        assertEquals("add",db.events.last().event.getString("op"));assertEquals(7,library(db).size)
    }

    @Test fun pullWithoutNewsReadsAndWritesNothing() {
        val store=MemoryCloudStorage();val db=MemoryJournalDb();val journal=LibraryJournal(db,"celular");journal.seed(base())
        store.put("journal/pc/000000000001-000000000001.json",JSONObject().put("device","pc").put("from",1).put("to",1).put("changes",JSONArray().put(JSONObject("""{"seq":1,"at":1000,"op":"set","id":"g1","field":"nota","value":9}"""))).toString().toByteArray())
        assertEquals(1,journal.pull(store))
        val writes=db.writes;val reads=db.libraryReads
        assertEquals(0,journal.pull(store));assertEquals(writes,db.writes);assertEquals(reads,db.libraryReads)
    }

    @Test fun compactionDropsPublishedChangesAndKeepsNumbering() {
        val store=MemoryCloudStorage();val db=MemoryJournalDb();var now=1000.0;val journal=LibraryJournal(db,"celular",now={ now++ })
        journal.seed(base())
        for(n in 11..13)journal.recordGames(mapOf("g1" to db.game("g1")!!.put("nota",n)))
        db.append(JSONObject().put("op","set"),"remote")
        journal.compact();assertEquals("antes da carga da nuvem nada sai",4,db.events.size)
        db.putMeta("cloud_loaded",true);assertEquals(3,journal.publish(store));journal.compact()
        assertTrue(db.events.isEmpty());assertEquals(0,journal.pending())
        journal.recordGames(mapOf("g1" to db.game("g1")!!.put("nota",10)))
        assertEquals(1,journal.pending());assertEquals(5L,db.events.single().localSeq)
        assertEquals(1,journal.publish(store));assertTrue(store.exists("journal/celular/000000000005-000000000005.json"))
    }

    @Test fun editsAndSyncFromSeveralThreadsLoseNothing() {
        val db=MemoryJournalDb();val store=MemoryCloudStorage();val journal=LibraryJournal(db,"celular");journal.seed(base())
        for(n in 1..20)store.put("journal/pc/%012d-%012d.json".format(n,n),JSONObject().put("device","pc").put("from",n).put("to",n)
            .put("changes",JSONArray().put(JSONObject().put("seq",n).put("at",500.0+n).put("op","set").put("id","g${1+n%6}").put("field","vezes").put("value",n))).toString().toByteArray())
        val pool=Executors.newFixedThreadPool(5);val start=CountDownLatch(1);val errors=Collections.synchronizedList(mutableListOf<Throwable>())
        // Quatro "telas" editando ao mesmo tempo (leitura e gravação na mesma transação, como CloudLibrary.edit) e uma sincronização no meio.
        repeat(4) { t -> pool.execute { runCatching { start.await()
            repeat(25) { i -> db.transaction { val id="g${1+(t+i)%6}";val row=db.game(id)!!.put("campo$t",i);journal.recordGames(mapOf(id to row)) } }
        }.onFailure(errors::add) } }
        pool.execute { runCatching { start.await();repeat(3) { journal.pull(store) } }.onFailure(errors::add) }
        start.countDown();pool.shutdown();assertTrue(pool.awaitTermination(30,TimeUnit.SECONDS))
        assertTrue(errors.toString(),errors.isEmpty())
        assertEquals("cada edição virou uma mudança na fila de envio",100,journal.pending())
        val games=library(db)
        for(t in 0 until 4)assertEquals("última edição da thread $t",24,games.getValue("g${1+(t+24)%6}").getInt("campo$t"))
        for(k in 1..6)assertEquals("mudança mais nova do PC no jogo g$k",(1..20).filter { 1+it%6==k }.max(),games.getValue("g$k").getInt("vezes"))
        assertEquals(20L,(db.meta("remote:pc") as Number).toLong())
    }

    @Test fun oneInstancePerNameEvenWithConcurrentOpens() {
        val shared=ProcessShared<Any>();val pool=Executors.newFixedThreadPool(8);val start=CountDownLatch(1)
        val made=java.util.concurrent.atomic.AtomicInteger();val seen=Collections.synchronizedSet(HashSet<Any>())
        repeat(64) { pool.execute { start.await();seen.add(shared.get("pyretro-library.db") { made.incrementAndGet();Any() }) } }
        start.countDown();pool.shutdown();assertTrue(pool.awaitTermination(10,TimeUnit.SECONDS))
        assertEquals(1,made.get());assertEquals(1,seen.size)
        assertNotNull(shared.remove("pyretro-library.db"));assertNotSame(seen.single(),shared.get("pyretro-library.db") { Any() })
    }

    @Test fun divergentSessionStopsWithTheGameName() {
        val db=MemoryJournalDb();db.saveLibrary(base())
        val first=JSONObject("""{"op":"session","id":"g2","value":{"event":"pc:x","seconds":60},"at":1,"device":"pc","seq":1}""")
        val other=JSONObject("""{"op":"session","id":"g2","value":{"event":"pc:x","seconds":120},"at":2,"device":"pc","seq":2}""")
        stored(db,listOf(first))
        val error=runCatching { stored(db,listOf(other)) }.exceptionOrNull()
        assertTrue(error?.message.orEmpty(),error is IllegalArgumentException && "Jogo 2" in error.message.orEmpty() && "60 s × 120 s" in error.message.orEmpty())
        assertEquals("transação desfeita",60,library(db).getValue("g2").getJSONObject("_play_sessions").getInt("pc:x"))
    }
}
