package com.pyretro.app

import java.text.Normalizer

/**
 * Texto de plataforma → código de sistema, cópia de `core/plataformas.py` (TEXTO_CODIGO) e da chave `core/nomes.palavras`.
 * Texto que não está aqui não é de nenhum sistema conhecido (o erro seguro é NÃO unir). Ao mudar o Python, mude aqui e em PlataformasTest.
 */
object Plataformas {
    private val MARCAS = Regex("[™®©℠]")
    private val NAO_ALNUM = Regex("[^a-z0-9]+")

    /** Chave de loja: minúsculo, sem acento, palavras separadas por um espaço (`nomes.palavras`). */
    fun palavras(nome: String?): String {
        val limpo = Normalizer.normalize(MARCAS.replace(nome.orEmpty(), " "), Normalizer.Form.NFKD).filter { it.code < 128 }.lowercase()
        return NAO_ALNUM.replace(limpo, " ").trim()
    }

    private val TEXTO_CODIGO = mapOf(
        "nintendo nintendo entertainment system" to "FC", "nes" to "FC", "famicom" to "FC",
        "nintendo super nintendo entertainment system" to "SFC", "snes" to "SFC", "super nintendo" to "SFC",
        "nintendo game boy" to "GB", "game boy" to "GB", "nintendo game boy color" to "GBC",
        "game boy color" to "GBC", "nintendo game boy advance" to "GBA", "game boy advance" to "GBA",
        "game boy advanced" to "GBA", "nintendo nintendo 64" to "N64", "nintendo 64" to "N64",
        "nintendo nintendo ds" to "NDS", "nintendo ds" to "NDS", "sega mega drive genesis" to "MD",
        "mega drive" to "MD", "genesis" to "MD", "sega genesis" to "MD",
        "sega master system mark iii" to "SMS", "master system" to "SMS", "sega game gear" to "GG",
        "game gear" to "GG", "nec pc engine turbografx 16" to "PCE", "pc engine" to "PCE",
        "turbografx 16" to "PCE", "turbografx" to "PCE", "nec pc engine cd turbografx cd" to "PCECD",
        "pc engine cd" to "PCECD", "turbografx cd" to "PCECD", "fbneo arcade games" to "ARCADE",
        "arcade" to "ARCADE", "sony playstation" to "PS", "playstation" to "PS",
        "ps1" to "PS", "psx" to "PS", "psone" to "PS",
        "sony playstation 2" to "PS2", "playstation 2" to "PS2", "ps2" to "PS2",
        "nintendo gamecube" to "NGC", "gamecube" to "NGC", "game cube" to "NGC",
        "nintendo wii" to "WII", "wii" to "WII", "sony psp" to "PSP",
        "psp" to "PSP", "playstation portable" to "PSP", "nintendo 3ds" to "3DS",
        "3ds" to "3DS", "nintendo switch 2" to "NSW2", "switch 2" to "NSW2",
        "playstation 1" to "PS")

    /** Código de sistema do texto de plataforma, ou null (`plataformas.codigo`). */
    fun codigo(plataforma: String?): String? = TEXTO_CODIGO[palavras(plataforma)]
    internal val textos: Map<String, String> get() = TEXTO_CODIGO
}
