package com.pyretro.app

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test

class MemoryLocal:LocalFiles {
    val files=linkedMapOf<String,ByteArray>();val history=mutableListOf<Pair<String,ByteArray>>()
    override fun hashes()=files.mapValues { CloudRules.sha256(it.value) }
    override fun read(rel:String)=files.getValue(rel)
    override fun write(rel:String,data:ByteArray) { files[rel]?.let { history.add(rel to it) };files[rel]=data }
    override fun forget(rel:String,expected:String?) { require(hashes()[rel]==expected);files.remove(rel)?.let { history.add(rel to it) } }
    fun put(rel:String,text:String) { files[rel]=text.toByteArray() }
}

class CloudSavesTest {
    private val store=MemoryCloudStorage()
    private val pc=MemoryLocal();private val phone=MemoryLocal()
    private var clock=1000L
    private val a=CloudSavesEngine(store,"pc",pc,now={ clock++ })
    private val b=CloudSavesEngine(store,"celular",phone,now={ clock++ })
    private fun actions(e:CloudSavesEngine)=e.plan().associate { it.path to it.action }

    @Test fun automaticApplyNeverTouchesConflicts() {
        pc.put("x","1");a.apply();b.apply()
        pc.put("x","2");phone.put("x","3");a.apply()
        val items=b.plan();assertEquals("conflict",items.single { it.path=="x" }.action)
        phone.put("y","novo")
        val results=b.apply(b.plan().filter { CloudRules.automatic(it.action) })
        assertEquals(listOf("y" to "push"),results.map { it.path to it.action })
        assertEquals("3",String(phone.files.getValue("x")))
        assertEquals("conflict",b.plan().single { it.path=="x" }.action)
        assertTrue(CloudRules.automatic("pull") && !CloudRules.automatic("conflict") && !CloudRules.automatic("forget"))
    }

    @Test fun unreadableOwnManifestIsNeverRewritten() {
        pc.put("x","1");a.apply();b.apply()
        val path="saves/devices/celular.json";phone.put("x","2");b.apply()
        val broken="{\"files\":".toByteArray();store.files[path]=broken
        phone.put("y","novo")
        assertThrows(IllegalStateException::class.java) { b.apply() }
        assertThrows(IllegalStateException::class.java) { b.forget("y",phone.hashes()["y"],emptySet()) }
        assertArrayEquals(broken,store.files[path])
        assertEquals("2",String(phone.files.getValue("x")))
    }

    @Test fun manifestDeletedBetweenListAndGetIsNotUnreadable() {
        pc.put("x","1");a.apply();b.apply()
        val listed=store.list("saves/devices")
        val gone=object:CloudStorage by store { override fun list(prefix:String)=if(prefix=="saves/devices")listed else store.list(prefix)
            override fun get(path:String)=if(path=="saves/devices/pc.json")throw CloudNotFound(path) else store.get(path) }
        val e=CloudSavesEngine(gone,"celular",phone,now={ clock++ })
        e.manifests();assertTrue(e.unreadable.isEmpty())
        store.files["saves/devices/pc.json"]=ByteArray(0)
        b.manifests();assertEquals(setOf("pc"),b.unreadable)
    }

    @Test fun unreadableOtherManifestBlocksPullAndForgetButNotPush() {
        pc.put("x","1");a.apply();b.apply()
        pc.put("x","2");a.apply()
        val whole=store.files.getValue("saves/devices/pc.json")
        store.files["saves/devices/pc.json"]=ByteArray(0)
        phone.put("y","novo")
        // Sem o manifesto do PC, x (que o celular não mudou) parece nunca enviado: não sobe; o save novo sobe.
        val results=b.apply().associate { it.path to it.ok };assertEquals(mapOf("x" to false,"y" to true),results)
        assertEquals("1",String(phone.files.getValue("x")))
        assertThrows(IllegalStateException::class.java) { b.forget("y",phone.hashes()["y"],HashSet(listOf(CloudRules.sha256("novo".toByteArray())))) }
        store.files["saves/devices/pc.json"]=whole
        assertTrue(b.apply().all { it.ok });assertEquals("2",String(phone.files.getValue("x")))
    }

    @Test fun planWithUnreadableManifestDoesNotAllowPullLater() {
        pc.put("x","1");a.apply();b.apply();pc.put("x","2");a.apply()
        val third=CloudSavesEngine(store,"tablet",MemoryLocal(),now={ clock++ })
        third.apply();val path="saves/devices/tablet.json";store.files[path]="lixo".toByteArray()
        val items=b.plan();store.files.remove(path)
        val pull=b.apply(items).single { it.path=="x" }
        assertFalse(pull.ok);assertTrue(pull.error!!.contains("tablet"));assertEquals("1",String(phone.files.getValue("x")))
    }

    @Test fun decideTableMatchesTheNotebook() {
        val cases=listOf(
            listOf(null,null,setOf<String>(),"none"),listOf("a",null,setOf<String>(),"push"),listOf("a","a",setOf("a"),"same"),
            listOf(null,"a",setOf("a"),"pull"),listOf(null,null,setOf("a","b"),"conflict"),listOf("a","a",setOf("b"),"pull"),
            listOf("a","a",setOf("b","c"),"conflict"),listOf("b","a",setOf("a"),"push"),listOf("b","a",setOf("c"),"conflict"),
            listOf("b",null,setOf("c"),"conflict"),listOf("b","a",setOf("b"),"same"),listOf("b","a",setOf("b","c"),"conflict"))
        for(c in cases)assertEquals(c.toString(),c[3],CloudRules.decide(c[0] as String?,c[1] as String?,c[2] as Set<String>))
    }

    @Test fun firstPushThenOtherDevicePullsAndBothAreInSync() {
        pc.put("SFC/Jogo.srm","v1")
        assertEquals(mapOf("SFC/Jogo.srm" to "push"),actions(a));assertTrue(a.apply().all { it.ok })
        assertEquals(mapOf("SFC/Jogo.srm" to "pull"),actions(b));b.apply()
        assertEquals("v1",String(phone.files.getValue("SFC/Jogo.srm")))
        assertTrue(actions(a).isEmpty());assertTrue(actions(b).isEmpty())
    }

    @Test fun fastForwardKeepsReplacedFileInHistory() {
        pc.put("Jogo.srm","v1");a.apply();b.apply()
        phone.put("Jogo.srm","v2");assertEquals(mapOf("Jogo.srm" to "push"),actions(b));b.apply()
        assertEquals(mapOf("Jogo.srm" to "pull"),actions(a));a.apply()
        assertEquals("v2",String(pc.files.getValue("Jogo.srm")));assertEquals(listOf("v1"),pc.history.map { String(it.second) })
    }

    @Test fun divergenceIsAConflictAndResolveWorksBothWays() {
        pc.put("Jogo.srm","v1");a.apply();b.apply()
        pc.put("Jogo.srm","do-pc");phone.put("Jogo.srm","do-celular");b.apply()
        assertEquals(mapOf("Jogo.srm" to "conflict"),actions(a))
        assertFalse(a.apply().first().ok.not().not() && a.plan().first().action!="conflict")
        assertEquals("do-pc",String(pc.files.getValue("Jogo.srm")))
        assertTrue(a.resolve("Jogo.srm","local").ok);assertEquals(mapOf("Jogo.srm" to "pull"),actions(b));b.apply()
        assertEquals("do-pc",String(phone.files.getValue("Jogo.srm")))
        pc.put("Jogo.srm","a2");phone.put("Jogo.srm","b2");b.apply()
        assertTrue(a.resolve("Jogo.srm","remote").ok);assertEquals("b2",String(pc.files.getValue("Jogo.srm")))
        assertTrue(pc.history.any { String(it.second)=="a2" })
    }

    @Test fun rerunIsIdempotentAndDeletedFileIsRestoredNotPropagated() {
        pc.put("Jogo.srm","v1");a.apply();val before=store.files.keys.toSet()
        a.apply();assertEquals(before,store.files.keys.toSet())
        pc.files.remove("Jogo.srm");assertEquals(mapOf("Jogo.srm" to "pull"),actions(a));a.apply()
        assertEquals("v1",String(pc.files.getValue("Jogo.srm")))
    }

    @Test fun hostileManifestPathsAndTamperedBlobsAreNotTrusted() {
        pc.put("Jogo.srm","v1");a.apply()
        val manifest=JSONObject(String(store.files.getValue("saves/devices/pc.json")))
        val entry=manifest.getJSONObject("files").getJSONObject("Jogo.srm")
        manifest.getJSONObject("files").put("../../fora",entry).put(".pyretro-history/x",entry)
        store.files["saves/devices/pc.json"]=manifest.toString().toByteArray()
        assertEquals(mapOf("Jogo.srm" to "pull"),actions(b))
        store.files["saves/blobs/${entry.getString("sha256")}"]="adulterado".toByteArray()
        val r=b.apply().first();assertFalse(r.ok);assertTrue(r.error!!.contains("não confere"));assertTrue(phone.files.isEmpty())
    }

    @Test fun prefixMapsALocalFolderToTheCommonCloudPath() {
        // o notebook enxerga "saves/SFC/Jogo.srm"; o celular tem a pasta de saves do RetroArch com "SFC/Jogo.srm"
        val notebook=MemoryLocal();notebook.put("saves/SFC/Jogo.srm","v1")
        CloudSavesEngine(store,"pc",notebook,now={ clock++ }).apply()
        val retro=CloudSavesEngine(store,"celular",phone,prefix="saves/",now={ clock++ })
        assertEquals(mapOf("SFC/Jogo.srm" to "pull"),retro.plan().associate { it.path to it.action });retro.apply()
        phone.put("SFC/Outro.srm","novo");retro.apply()
        assertTrue(JSONObject(String(store.files.getValue("saves/devices/celular.json"))).getJSONObject("files").has("saves/SFC/Outro.srm"))
    }

    @Test fun manifestFromTheNotebookFormatIsUnderstood() {
        // formato escrito por core/cloud_saves.py (sha256, size, base, at + cabeçalho)
        val sha="a".repeat(64);val blob="conteudo".toByteArray();val real=CloudRules.sha256(blob)
        store.put("saves/blobs/$real",blob)
        store.put("saves/devices/pc.json","""{"version":1,"device":"pc","generation":3,"updated":5,"files":{"X/Y.srm":{"sha256":"$real","size":8,"base":[],"at":4},"ruim":{"sha256":"$sha"}}}""".toByteArray())
        val engine=CloudSavesEngine(store,"celular",phone)
        assertEquals(mapOf("X/Y.srm" to "pull"),engine.plan().associate { it.path to it.action }.filterKeys { it=="X/Y.srm" })
    }

    @Test fun twoEntriesThatCiteEachOtherKeepTheNewerOneAsTheOnlyHead() {
        val a="a".repeat(64);val b="b".repeat(64)
        store.put("saves/devices/pc.json","{\"files\":{\"Jogo.srm\":{\"sha256\":\"$b\",\"base\":[\"$a\"],\"at\":100}}}".toByteArray())
        store.put("saves/devices/celular.json","{\"files\":{\"Jogo.srm\":{\"sha256\":\"$a\",\"base\":[\"$b\"],\"at\":200}}}".toByteArray())
        val engine=CloudSavesEngine(store,"x",phone)
        assertEquals(mapOf("Jogo.srm" to mapOf(a to listOf("celular"))),engine.heads(engine.manifests()))
    }

    @Test fun storageContractAndPathValidation() {
        store.put("a/b","1".toByteArray());assertThrows(CloudExists::class.java) { store.put("a/b","2".toByteArray()) }
        store.put("a/b","3".toByteArray(),overwrite=true);assertEquals("3",String(store.get("a/b")))
        assertThrows(CloudNotFound::class.java) { store.get("nao/existe") }
        for(bad in listOf("../x","/abs","a//b","a/./b",""))assertThrows(bad,IllegalArgumentException::class.java) { store.put(bad,ByteArray(0)) }
        store.trash("a/b");assertFalse(store.exists("a/b"));assertEquals(listOf("a/b"),store.trashed)
    }

    @Test fun planTellsWhenEachCloudVersionWasSent() {
        pc.put("x","1");a.apply();b.apply()
        pc.put("x","2");phone.put("x","3");a.apply()
        val item=b.plan().single { it.path=="x" }
        assertEquals("conflict",item.action);assertEquals(item.heads.keys,item.sentAt.keys);assertTrue(item.sentAt.values.single()>=1000L)
    }

    /** O conteúdo de um save só passa por arquivo: 388 MB na memória derrubavam o grupo inteiro (22/12/2026). */
    @Test fun contentNeverGoesThroughMemory() {
        val cloud=object:CloudStorage by store {
            override fun get(path:String):ByteArray { check("/blobs/" !in path);return store.get(path) }
            override fun put(path:String,data:ByteArray,overwrite:Boolean) { check("/blobs/" !in path);store.put(path,data,overwrite) }
            override fun getTo(path:String,target:java.io.File)=target.writeBytes(store.get(path))
            override fun putFile(path:String,source:java.io.File)=store.put(path,source.readBytes()) }
        class Disk(val inner:MemoryLocal):LocalFiles by inner {
            override fun read(rel:String):ByteArray=error("leu para a memória");override fun write(rel:String,data:ByteArray)=error("gravou da memória")
            override fun readTo(rel:String,target:java.io.File)=target.writeBytes(inner.read(rel))
            override fun writeFrom(rel:String,source:java.io.File,sha256:String)=inner.write(rel,source.readBytes()) }
        val one=CloudSavesEngine(cloud,"pc",Disk(pc),now={ clock++ });val two=CloudSavesEngine(cloud,"celular",Disk(phone),now={ clock++ })
        pc.put("x","1");assertTrue(one.apply().all { it.ok });assertTrue(two.apply().all { it.ok });assertEquals("1",String(phone.files.getValue("x")))
        val item=two.plan(true).single();assertTrue(two.forget(item.path,item.local,item.heads.keys).ok)
    }
}
