package com.pyretro.app

import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.Executor
import java.util.concurrent.atomic.AtomicInteger

/**
 * Grava fora da thread principal, em ordem, só a última por etiqueta; quando a fila esvazia chama "done" na tela (que já mostrou o valor novo).
 * Falha não é engolida: vai para "erro", e o "done" faz a tela reler o que ficou guardado de verdade.
 */
class FilaDeGravacao(private val exec: Executor, private val naTela: (() -> Unit) -> Unit) {
    private val ultimo = ConcurrentHashMap<String, Any>()
    private val pendentes = AtomicInteger()
    fun grava(tag: String, tarefa: () -> Unit, erro: (Throwable) -> Unit, done: () -> Unit) {
        val marca = Any(); ultimo[tag] = marca; pendentes.incrementAndGet()
        exec.execute {
            var falha: Throwable? = null
            try { if (ultimo[tag] === marca) falha = runCatching(tarefa).exceptionOrNull() }
            finally {
                val vazia = pendentes.decrementAndGet() == 0
                falha?.let { f -> naTela { erro(f) } }
                if (vazia) naTela(done)
            }
        }
    }
}

/** A fila do app, na thread de gravação própria. */
object Gravador {
    private val fila by lazy {
        val tela = android.os.Handler(android.os.Looper.getMainLooper())
        FilaDeGravacao(java.util.concurrent.Executors.newSingleThreadExecutor()) { tela.post(it) }
    }
    fun grava(tag: String, tarefa: () -> Unit, erro: (Throwable) -> Unit, done: () -> Unit) = fila.grava(tag, tarefa, erro, done)
}
