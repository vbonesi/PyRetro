package com.pyretro.app

enum class DownloadState { WAITING, RUNNING, PAUSED, FAILED, DONE }
data class QueuePosition(val key:String,val state:DownloadState)

object DownloadQueueRules {
    fun recover(state:DownloadState)=if(state==DownloadState.RUNNING)DownloadState.PAUSED else state
    fun next(rows:List<QueuePosition>)=rows.firstOrNull { it.state==DownloadState.WAITING }?.key
    /** Estado do item que falhou. Só pausa quando a fila está parando (ou a cópia parou por isso); senão o item falha e o próximo segue. */
    fun afterError(stopping:Boolean,pausedCopy:Boolean)=if(stopping || pausedCopy)DownloadState.PAUSED else DownloadState.FAILED
    fun move(rows:List<QueuePosition>,key:String,step:Int):List<QueuePosition> {
        require(step in listOf(-1,1))
        val index=rows.indexOfFirst { it.key==key };require(index>=0)
        require(rows[index].state!=DownloadState.RUNNING) { "Pause a fila antes de mover o download ativo." }
        val target=(index+step).coerceIn(0,rows.lastIndex)
        return rows.toMutableList().apply { add(target,removeAt(index)) }
    }
    fun removable(pinned:Boolean,queued:Boolean,extension:String)=!pinned && !queued && extension.lowercase() !in setOf("cue","m3u")
}

/** Liga/desliga do trabalhador da fila, sem Android. Quem usa chama tudo dentro da trava da fila. */
class RunGate {
    var running=false;private set
    @Volatile var stopping=false;private set
    private var again=false
    /** true: quem chamou deve lançar o trabalhador agora. Pedido feito durante uma pausa fica guardado para quando ela terminar. */
    fun request():Boolean {
        if(!running) { running=true;stopping=false;again=false;return true }
        if(stopping)again=true
        return false
    }
    fun pause() { if(running)stopping=true;again=false }
    /** O trabalhador saiu (sem item ou parado): true se há um pedido guardado para religar. */
    fun exit():Boolean = again.also { running=false;stopping=false;again=false }
}
