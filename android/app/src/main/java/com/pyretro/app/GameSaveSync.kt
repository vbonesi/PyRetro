package com.pyretro.app

import android.provider.DocumentsContract

/**
 * Saves de um jogo do RetroArch pela nuvem sem perguntar: ao terminar o download da ROM, antes de abrir o jogo (22/12/2026,
 * pedido do Victor: tudo sincronizado na hora de jogar) e ao voltar dele.
 * Só aplica o que é seguro (enviar versão nova, baixar quando o celular não mudou nada); conflito nunca é
 * sobrescrito e fica para a tela "Saves na nuvem". Falha de rede ou pasta não configurada não atrapalha nada.
 */
object GameSaveSync {
    data class Outcome(val sent:Int,val received:Int,val conflicts:Int,val failed:Int) {
        val any get()=sent+received+conflicts+failed>0
        fun text():String=listOfNotNull(sent.takeIf { it>0 }?.let { "↑ $it save(s) enviado(s)" },received.takeIf { it>0 }?.let { "↓ $it save(s) baixado(s)" },
            conflicts.takeIf { it>0 }?.let { "$it conflito(s): abra Saves do jogo" },failed.takeIf { it>0 }?.let { "$it falha(s) ao sincronizar saves" }).joinToString(" · ")
    }
    enum class Depois { ABRIR, CONFLITO, SAIU }
    /**
     * Fim da busca antes de jogar. Conflito pede a escolha do Victor. Com o PyRetro fora da frente o jogo não abre: o Android
     * bloqueia a abertura em segundo plano e a sessão ficaria ativa sem partida. Sem rede ou sem nada a trazer, abre.
     */
    fun depoisDaBusca(outcome:Outcome?,naFrente:Boolean)=when {
        (outcome?.conflicts ?: 0)>0 -> Depois.CONFLITO
        !naFrente -> Depois.SAIU
        else -> Depois.ABRIR
    }
    /** `null` quando não se aplica (PSP usa o ID do título; sem conta Google; pasta RetroArch não escolhida). */
    fun run(store:LibraryStore,drive:GoogleDrive,game:Game,storage:CloudStorage=DriveCloudStorage(drive)):Outcome? =
        describe(store,game)?.let { run(store,drive,it,storage) }
    /** Como o RetroArch nomeia os saves do jogo; `null` quando os saves dele não são por nome de arquivo. */
    fun describe(store:LibraryStore,game:Game):PendingSave? {
        if(game.code.isEmpty() || game.code=="PSP")return null
        val name=game.localUri?.let { runCatching { store.displayName(it) }.getOrNull() } ?: game.romName.substringAfterLast('/').ifBlank { game.name }
        return PendingSave(game.key,game.code,SaveRules.label(name,store.extensionsFor(game.code)))
    }
    /** Um envio por vez: a volta do jogo e a tarefa em segundo plano gravam o mesmo manifesto deste aparelho. */
    private val lock=Any()
    fun run(store:LibraryStore,drive:GoogleDrive,game:PendingSave,storage:CloudStorage=DriveCloudStorage(drive),pushOnly:Boolean=false):Outcome? = synchronized(lock) {
        if(!drive.connected)return null
        val sync=FileSync(store)
        if(sync.tree("retro-saves")==null || sync.retroarchTree()?.let { SaveRules.retroarchFolderProblem(DocumentsContract.getTreeDocumentId(it)) }!=null)return null
        val mine:(String,String)->Boolean={ group,path -> group in setOf("retro-saves","retro-states") && SaveRules.belongs(path,game.code,game.label) }
        val phone=CloudPhone(store,sync,storage)
        var sent=0;var received=0;var failed=0
        for(result in phone.apply(only=setOf("retro-saves","retro-states"),filter=mine,safeOnly=true,pushOnly=pushOnly).values) {
            val rows=result.registrandoFalha(store.context,"saves",game.label).getOrNull();if(rows==null) { failed++;continue }
            for(row in rows) if(!row.ok) { failed++;Falhas.registrar(store.context,"saves","${row.path}: ${row.error ?: "não sincronizou"}") } else if(row.action=="push")sent++ else if(row.action=="pull")received++
        }
        val conflicts=phone.analyze(mine).values.sumOf { it.getOrNull()?.count { item -> item.action=="conflict" } ?: 0 }
        return Outcome(sent,received,conflicts,failed)
    }
    /** Tenta todos os pendentes; `true` quando não sobrou nenhum para tentar de novo já. */
    fun pending(store:LibraryStore,drive:GoogleDrive):Boolean {
        val session=PrefsSessionStore(store.prefs);var ok=true
        for(item in PendingSaves.all(session)) {
            if(!drive.connected)return true
            val open=PendingSaves.pushOnly(PlaySession.active(session),PlaySession.startedAt(session),item.key,System.currentTimeMillis())
            val outcome=runCatching { run(store,drive,item,pushOnly=open) }.registrandoFalha(store.context,"saves",item.label).getOrElse { ok=false;null } ?: continue
            if(PendingSaves.finished(outcome,open))PendingSaves.remove(session,item.key) else if(outcome.failed>0)ok=false
        }
        return ok
    }
}
