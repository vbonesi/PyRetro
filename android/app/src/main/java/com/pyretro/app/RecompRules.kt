package com.pyretro.app

import org.json.JSONObject

/** Port de fã confirmado no PC (campo `port_recomp` do cartão, RL2): chega pelo diário da Biblioteca. */
data class PortRecomp(val id: String, val nome: String, val linux: Boolean, val android: Boolean, val pacote: String?)

/**
 * RecompLauncher no celular (RL5/RL6, plano de 08/12/2026). O app dele não tem link para dentro nem dados legíveis,
 * então tudo vem do PC; cada port Android é um APK próprio, aberto pelo nome do pacote (catálogo do PC).
 */
object RecompRules {
    const val LAUNCHER = "com.recomplauncher.app"
    private val PACOTE = Regex("^[A-Za-z][A-Za-z0-9_]*(\\.[A-Za-z][A-Za-z0-9_]*)+$")

    fun port(tracking: JSONObject?): PortRecomp? {
        val o = tracking?.optJSONObject("port_recomp") ?: return null
        val id = o.optString("id").takeIf { it.isNotBlank() && !o.isNull("id") } ?: return null
        val pacote = o.optString("pacote").takeIf { !o.isNull("pacote") && PACOTE.matches(it) && it.length <= 255 }
        val nome = o.optString("nome").takeIf { it.isNotBlank() && !o.isNull("nome") } ?: id
        return PortRecomp(id, nome, o.optBoolean("linux"), o.optBoolean("android") && pacote != null, pacote)
    }

    fun selos(p: PortRecomp): List<String> = listOfNotNull("Port PC", if (p.android) "Port no celular" else null)

    fun linha(p: PortRecomp): String = "Port de fã: ${p.nome}" + if (p.android) " · tem versão para o celular" else " · só no PC"

    /** Cartões com port para o celular, por nome (lista de Mais). */
    fun noCelular(games: List<Game>): List<Game> = games.filter { port(it.tracking)?.android == true }.sortedBy { it.name.lowercase() }

    enum class Passo { JOGAR, INSTALAR, BAIXAR_ROM }

    /** Instalar não depende da ROM; jogar um port de ROM retrô exige o arquivo no celular (o port o pede pelo seletor). */
    fun passo(instalado: Boolean, rom: Boolean, noCelular: Boolean): Passo = when {
        !instalado -> Passo.INSTALAR
        rom && !noCelular -> Passo.BAIXAR_ROM
        else -> Passo.JOGAR
    }

    /** Onde está a ROM que o port vai pedir (último trecho do endereço SAF) ou o aviso de baixar antes. */
    fun rom(noCelular: Boolean, trecho: String?): String =
        if (noCelular && !trecho.isNullOrBlank()) "ROM para o port: ${trecho.substringAfterLast(':')}" else "Baixe a ROM antes de abrir o port: ele pede o arquivo."
}
