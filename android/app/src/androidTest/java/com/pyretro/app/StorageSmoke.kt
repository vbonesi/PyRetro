package com.pyretro.app

import android.app.Activity
import android.app.Instrumentation
import android.os.Bundle
import android.provider.DocumentsContract
import java.io.File
import java.security.MessageDigest
import java.util.UUID

/** Usa somente uma pasta própria de teste, criada dentro da concessão Jogos. */
class StorageSmoke:Instrumentation() {
    private var statusSuite=false
    private var connectionTest=false
    private var interfaceSuite=false
    private var journalSuite=false
    private var removalSuite=false
    private var iconsSuite=false
    override fun onCreate(arguments:Bundle?) { AppSync.enabled=false;super.onCreate(arguments);iconsSuite=arguments?.getString("suite")=="icons";removalSuite=arguments?.getString("suite")=="removal";journalSuite=arguments?.getString("suite")=="journal";statusSuite=arguments?.getString("suite")=="status";interfaceSuite=arguments?.getString("suite")=="interface";connectionTest=arguments?.getString("connection")=="true";start() }
    override fun onStart() {
        if(iconsSuite) { IconSmoke(this).run();return }
        if(removalSuite) { RemovalSmoke(this).run();return }
        if(journalSuite) { JournalSmoke(this).run();return }
        val result=Bundle();var testRoot:android.net.Uri?=null;var temp:File?=null
        val resolver=targetContext.contentResolver
        try {
            val store=LibraryStore(targetContext);val tree=store.prefs.getString("tree:ROOT",null)?.let(android.net.Uri::parse) ?: error("Conceda Pasta Jogos no app antes do teste.")
            val parent=DocumentsContract.buildDocumentUriUsingTree(tree,store.documentId(tree))
            val name=".pyretro-storage-test-"+UUID.randomUUID()
            testRoot=DocumentsContract.createDocument(resolver,parent,DocumentsContract.Document.MIME_TYPE_DIR,name) ?: error("Não foi possível criar a pasta de teste.")
            val sync=FileSync(store,"file-sync-smoke");sync.setTree("retro-saves",testRoot)
            temp=File.createTempFile("sync-smoke-",".tmp",targetContext.cacheDir)
            fun hash(value:String)=MessageDigest.getInstance("SHA-256").digest(value.toByteArray()).joinToString("") { "%02x".format(it) }
            temp.writeText("first");sync.install("retro-saves","Synthetic.srm",temp,hash("first"),null)
            check(sync.local("retro-saves").getValue("Synthetic.srm").sha256==hash("first"))
            temp.writeText("second");sync.install("retro-saves","Synthetic.srm",temp,hash("second"),hash("first"))
            check(sync.local("retro-saves").size==1)
            check(sync.local("retro-saves").getValue("Synthetic.srm").sha256==hash("second"))
            val children=DocumentsContract.buildChildDocumentsUriUsingTree(testRoot,store.documentId(testRoot));var history=0
            resolver.query(children,arrayOf(DocumentsContract.Document.COLUMN_DISPLAY_NAME,DocumentsContract.Document.COLUMN_DOCUMENT_ID),null,null,null)!!.use { c ->
                while(c.moveToNext())if(c.getString(0).startsWith(".pyretro-previous-")) {
                    val uri=DocumentsContract.buildDocumentUriUsingTree(testRoot,c.getString(1))
                    check(resolver.openInputStream(uri)!!.bufferedReader().use { it.readText() }=="first");history++
                }
            }
            check(history==1)
            temp.writeText("third")
            var refused=false;try { sync.install("retro-saves","Synthetic.srm",temp,hash("third"),hash("first")) } catch(_:IllegalArgumentException) { refused=true };check(refused)
            check(sync.local("retro-saves").getValue("Synthetic.srm").sha256==hash("second"))
            refused=false;try { sync.install("retro-saves","Synthetic.srm",temp,hash("wrong"),hash("second")) } catch(_:IllegalArgumentException) { refused=true };check(refused)
            val savedVersion=sync.localHistory("retro-saves").single()
            sync.restoreLocal(savedVersion)
            check(sync.local("retro-saves").getValue("Synthetic.srm").sha256==hash("first"))
            refused=false;try { sync.restoreLocal(savedVersion) } catch(_:IllegalArgumentException) { refused=true };check(refused)
            check(sync.localHistory("retro-saves").any { it.file.sha256==hash("second") })
            // Fixada: fora da poda e da sincronização; restaurar uma versão antiga não a perde.
            val oldest=sync.versions("retro-saves","Synthetic.srm").last();sync.pin(oldest,true)
            check(oldest.file.sha256==hash("first") && !sync.pinCurrent("retro-saves","Synthetic.srm"))
            for(i in 1..12) { val now=sync.current("retro-saves","Synthetic.srm")!!.sha256;temp.writeText("v$i");sync.install("retro-saves","Synthetic.srm",temp,hash("v$i"),now) }
            val kept=sync.versions("retro-saves","Synthetic.srm");check(kept.count { !it.pinned }==PreviousVersions.KEEP);check(kept.any { it.id==oldest.id && it.pinned })
            check(sync.local("retro-saves").size==1)
            sync.restoreLocal(kept.single { it.id==oldest.id });check(sync.current("retro-saves","Synthetic.srm")!!.sha256==oldest.file.sha256)
            sync.pin(sync.versions("retro-saves","Synthetic.srm").single { it.id==oldest.id },false);check(sync.versions("retro-saves","Synthetic.srm").none { it.id==oldest.id && it.pinned })
            // Save de PSP: a pasta volta, e é fixada, inteira.
            val pspRoot=DocumentsContract.createDocument(resolver,testRoot,DocumentsContract.Document.MIME_TYPE_DIR,"psp")!!;sync.setTree("psp-saves",pspRoot)
            val pasta="ULUS12345SAVE"
            fun grava(nome:String,texto:String) { temp!!.writeText(texto);sync.install("psp-saves","$pasta/$nome",temp!!,hash(texto),sync.current("psp-saves","$pasta/$nome")?.sha256) }
            fun emUso()=sync.folderVersions("psp-saves",pasta).current.mapValues { it.value.sha256 }
            grava("DATA.BIN","d1");grava("PARAM.SFO","s1");grava("ICON0.PNG","i1");val inicio=emUso()
            check(sync.pinFolder("psp-saves",pasta));check(!sync.pinFolder("psp-saves",pasta))
            grava("DATA.BIN","d2");grava("PARAM.SFO","s2");val depois=emUso()
            var lida=sync.folderVersions("psp-saves",pasta);val fixado=lida.points.single { it.fixada }
            sync.restoreFolder(lida,fixado);check(emUso()==inicio)
            lida=sync.folderVersions("psp-saves",pasta);sync.restoreFolder(lida,lida.points.first());check(emUso()==depois)
            // Se um arquivo mudou no meio do caminho, nada muda.
            lida=sync.folderVersions("psp-saves",pasta);grava("PARAM.SFO","s3");val antes=emUso()
            check(runCatching { sync.restoreFolder(lida,lida.points.single { it.fixada }) }.isFailure);check(emUso()==antes)
            lida=sync.folderVersions("psp-saves",pasta);val solto=lida.points.first();sync.pinPoint(lida,solto,true)
            lida=sync.folderVersions("psp-saves",pasta);check(lida.points.single { it.id==solto.id }.fixada);sync.pinPoint(lida,lida.points.single { it.id==solto.id },false)
            check(sync.folderVersions("psp-saves",pasta).points.count { it.fixada }==1)
            // Conflito da pasta com uma nuvem de mentira: o outro aparelho enviou enquanto este mudava.
            val nuvem=MemoryCloudStorage();val outro=object:LocalFiles {
                val files=linkedMapOf<String,ByteArray>()
                override fun hashes()=files.mapValues { CloudRules.sha256(it.value) };override fun read(rel:String)=files.getValue(rel);override fun write(rel:String,data:ByteArray) { files[rel]=data }
            }
            val aqui=CloudSavesEngine(nuvem,"smoke",FileSyncLocalFiles(sync,"psp-saves",resolver,targetContext.cacheDir),temp=targetContext.cacheDir);val la=CloudSavesEngine(nuvem,"outro",outro)
            check(aqui.apply().all { it.ok });check(la.apply().all { it.ok })
            outro.files["$pasta/DATA.BIN"]="d9".toByteArray();outro.files["$pasta/PARAM.SFO"]="s9".toByteArray();check(la.apply().all { it.ok })
            grava("DATA.BIN","d8");val minha=emUso();check(aqui.plan().any { it.action=="conflict" })
            aqui.resolveFolder(pasta,SavesConjunto.lados(aqui.plan(true)).single().versoes)
            check(emUso()==minha+mapOf("DATA.BIN" to hash("d9"),"PARAM.SFO" to hash("s9")));check(aqui.plan().isEmpty())
            lida=sync.folderVersions("psp-saves",pasta);sync.restoreFolder(lida,lida.points.first());check(emUso()==minha)
            val derived=FileSync(store,"file-sync-smoke-derived");derived.setTree("retroarch",testRoot)
            check(derived.local("retro-saves").isEmpty())
            // A análise da pasta derivada não cria saves/; só aplicar cria o destino.
            resolver.query(children,arrayOf(DocumentsContract.Document.COLUMN_DISPLAY_NAME),null,null,null)!!.use { c ->
                while(c.moveToNext())check(c.getString(0)!="saves")
            }
            temp.writeText("derived");derived.install("retro-saves","core/First.srm",temp,hash("derived"),null)
            check(derived.local("retro-saves").getValue("core/First.srm").sha256==hash("derived"))
            // Fixture isolada para nuvem, download e playlist; nenhum pref real é alterado.
            val fixture=LibraryStore(targetContext,"storage-smoke-catalog")
            fixture.saveTree("ROOT",testRoot)
            check(fixture.documentId(fixture.tree("FC")!!)==store.documentId(testRoot)+"/FC")
            FileSync(fixture).setTree("retroarch",DocumentsContract.buildDocumentUriUsingTree(testRoot,store.documentId(testRoot)+"/RetroArch"))
            val sourceFolder=DocumentsContract.createDocument(resolver,testRoot,DocumentsContract.Document.MIME_TYPE_DIR,"sources")!!
            val sourceName="CloudSynthetic-"+UUID.randomUUID()
            val source=DocumentsContract.createDocument(resolver,sourceFolder,"application/octet-stream",sourceName+".nes")!!
            val payload=ByteArray(700000) { (it%251).toByte() }
            resolver.openOutputStream(source,"w")!!.use { it.write(payload) }
            val game=Game("fixture","fixture:FC:synthetic",sourceName,"NES","FC",sourceName+".nes")
            val index=CloudIndex(fixture)
            val indexPlan=index.analyze("FC",org.json.JSONArray().put(org.json.JSONObject().put("uri",source.toString()).put("tree",false)),listOf(game))
            check(indexPlan.matches[game.key]==source.toString());index.apply(indexPlan)
            check(index.extra(listOf(game)).isEmpty())
            var paused=false
            var stop=false;try { DownloadStore(fixture).download(game,cancelled={ stop }) { if(it>0)stop=true } } catch(_:ResumableCopy.Paused) { paused=true };check(paused)
            check(DownloadStore(fixture).jobs().single().getLong("bytes") in 1 until payload.size.toLong())
            val downloaded=DownloadStore(fixture).download(game) {};game.localUri=downloaded
            check(DownloadStore(fixture).jobs().isEmpty())
            check(SafStorage(fixture).read(downloaded,800000).contentEquals(payload))
            val playlists=PlaylistStore(fixture);val initial=playlists.plan("FC");check(initial.added==1)
            playlists.apply(initial,true)
            val playlistParent=SafStorage(fixture).folder(initial.root,false)!!
            val playlistFile=SafStorage(fixture).children(initial.root,playlistParent).getValue(initial.name)
            val json=org.json.JSONObject(SafStorage(fixture).read(playlistFile,800000).toString(Charsets.UTF_8))
            json.getJSONArray("items").getJSONObject(0).put("core_path","my-custom-core").put("label","My label")
            json.getJSONArray("items").put(org.json.JSONObject().put("path","/another/root/preserve.nes").put("label","Keep outside"))
            json.getJSONArray("items").put(org.json.JSONObject().put("path",PlaylistRules.path(fixture.documentId(fixture.tree("FC")!!))+"/missing.nes").put("label","Missing"))
            temp.writeText(json.toString())
            SafStorage(fixture).publish(initial.root,playlistParent,initial.name,temp,SafStorage(fixture).hash(temp),SafStorage(fixture).fingerprint(playlistFile).sha256)
            val update=playlists.plan("FC");check(update.added==0 && update.removed==1)
            val resultJson=org.json.JSONObject(update.json);check(resultJson.getJSONArray("items").length()==2)
            check(resultJson.getJSONArray("items").getJSONObject(0).getString("core_path")=="my-custom-core")
            playlists.apply(update,true)
            val playlistVersion=playlists.versions("FC").first();playlists.restore(playlistVersion,"FC")
            check(!fixture.prefs.getBoolean("playlist-auto:FC",true))
            fixture.removeLocal(game);check(fixture.files("FC",true).isEmpty())
            QueueSpaceSmoke.run(fixture,sourceFolder)
            val memory=MemoryCloudStorage();val engine=CloudSavesEngine(memory,"smoke",FileSyncLocalFiles(sync,"retro-saves",resolver,targetContext.cacheDir))
            check(engine.apply().all { it.ok });val item=engine.plan(true).single { it.path=="Synthetic.srm" }
            check(engine.forget(item.path,item.local,item.heads.keys).ok);check("Synthetic.srm" !in sync.local("retro-saves"))
            val preserved=sync.localHistory("retro-saves").first { it.path=="Synthetic.srm" && it.file.sha256==hash("first") };sync.restoreLocal(preserved)
            check(sync.local("retro-saves").getValue("Synthetic.srm").sha256==hash("first"));check(engine.apply().all { it.ok })
            fixture.closeJournal();targetContext.deleteDatabase("storage-smoke-catalog-library.db")
            result.putString("stream","PASS: SAF/histórico/conflitos/checksum/playlists, fila sequencial com pausa/retomada/reordenação, deduplicação, espaço e fixação/revalidação de remoção; somente fixtures próprias.")
        } catch(error:Throwable) { result.putString("stream","FAIL: "+error.stackTraceToString()) }
        finally {
            temp?.delete();targetContext.getSharedPreferences("file-sync-smoke",0).edit().clear().commit()
            targetContext.getSharedPreferences("file-sync-smoke-derived",0).edit().clear().commit()
            targetContext.getSharedPreferences("storage-smoke-catalog",0).edit().clear().commit()
            targetContext.getSharedPreferences("storage-smoke-catalog-file-sync",0).edit().clear().commit()
            File(targetContext.filesDir,"storage-smoke-catalog-downloads").deleteRecursively()
            if(testRoot!=null)runCatching { check(DocumentsContract.deleteDocument(resolver,testRoot)) }.onFailure { result.putString("stream","FAIL limpeza: "+it.message) }
        }
        finish(if(result.getString("stream","").startsWith("PASS"))Activity.RESULT_OK else Activity.RESULT_CANCELED,result)
    }
}
