package com.pyretro.app

import android.content.Context
import android.util.Log
import java.io.File

/**
 * Registro de falhas do celular (A0 do plano 0.9, primeira parte; parecer técnico de 21/12/2026).
 *
 * Antes, o app não registrava erro nenhum: a falha aparecia num aviso que some ou era descartada por um `runCatching`.
 * Agora cada falha de abrir jogo, download, saves, remoção e sincronização vai ao logcat (tag "PyRetro") e a um arquivo
 * rotativo em `files/logs` (`falhas.log` e o anterior `falhas.1.log`, até [FalhasRules.LIMITE] cada). A Situação mostra
 * as [FalhasRules.MOSTRAR] mais recentes. O arquivo fica só no aparelho: publicar na nuvem é o passo seguinte do A0.
 * Registrar nunca derruba quem chamou: qualquer erro ao gravar é engolido aqui.
 */
object Falhas {
    const val TAG = "PyRetro"
    private val lock = Any()

    fun registrar(context: Context, area: String, oque: String, erro: Throwable? = null) {
        runCatching { Log.w(TAG, "falha em $area: $oque", erro) }
        runCatching {
            val linha = FalhasRules.linha(System.currentTimeMillis(), area, oque, erro)
            synchronized(lock) {
                val pasta = File(context.filesDir, FalhasRules.PASTA).apply { mkdirs() }
                val atual = File(pasta, FalhasRules.ARQUIVO)
                if (FalhasRules.precisaGirar(atual.length(), linha.length)) {
                    val anterior = File(pasta, FalhasRules.ANTERIOR)
                    anterior.delete()
                    atual.renameTo(anterior)
                }
                atual.appendText(linha + "\n")
            }
        }
    }

    /** As [n] falhas mais recentes, da mais nova para a mais antiga (lista vazia se não houver ou não der para ler). */
    fun ultimas(context: Context, n: Int = FalhasRules.MOSTRAR): List<String> = runCatching {
        synchronized(lock) {
            val pasta = File(context.filesDir, FalhasRules.PASTA)
            val linhas = listOf(FalhasRules.ANTERIOR, FalhasRules.ARQUIVO).map { File(pasta, it) }.filter { it.isFile }.flatMap { it.readLines() }
            FalhasRules.ultimas(linhas, n)
        }
    }.getOrDefault(emptyList())
}

/** `runCatching { … }.registrandoFalha(context, "saves", "…")`: o erro segue tratado como antes, mas fica registrado. */
fun <T> Result<T>.registrandoFalha(context: Context, area: String, oque: String): Result<T> =
    onFailure { Falhas.registrar(context, area, oque, it) }

/** Regras puras do registro de falhas (testadas na JVM, sem Android). */
object FalhasRules {
    const val PASTA = "logs"
    const val ARQUIVO = "falhas.log"
    const val ANTERIOR = "falhas.1.log"
    /** Tamanho máximo de cada arquivo; com o anterior, o registro ocupa no máximo o dobro. */
    const val LIMITE = 256 * 1024L
    const val MOSTRAR = 50
    private const val MAX_TEXTO = 300

    /** Uma linha por falha: "aaaa-mm-dd hh:mm:ss · área · o quê · Tipo: mensagem", sem quebra de linha. */
    fun linha(instante: Long, area: String, oque: String, erro: Throwable?, zona: java.util.TimeZone = java.util.TimeZone.getDefault()): String {
        val formato = java.text.SimpleDateFormat("yyyy-MM-dd HH:mm:ss", java.util.Locale.ROOT).apply { timeZone = zona }
        val detalhe = erro?.let { e -> e.javaClass.simpleName + (e.message?.let { m -> ": $m" } ?: "") }.orEmpty()
        return listOf(formato.format(java.util.Date(instante)), limpo(area), limpo(oque), limpo(detalhe)).filter { it.isNotBlank() }.joinToString(" · ")
    }

    fun limpo(texto: String): String = texto.replace(Regex("\\s+"), " ").trim().take(MAX_TEXTO)

    /** Gira antes de passar do limite; um arquivo vazio nunca gira, nem com uma linha enorme. */
    fun precisaGirar(tamanhoAtual: Long, novaLinha: Int): Boolean = tamanhoAtual > 0 && tamanhoAtual + novaLinha + 1 > LIMITE

    /** As [n] mais recentes, da mais nova para a mais antiga; linhas em branco ficam de fora. */
    fun ultimas(linhas: List<String>, n: Int): List<String> = linhas.filter { it.isNotBlank() }.takeLast(n).reversed()
}
