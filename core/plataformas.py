"""Texto de plataforma → código de sistema, numa tabela só (4.5 da auditoria de 10/12/2026).

Antes eram quatro: `library.PLATAFORMA_ROM_CODES`, `consoles._PLATAFORMA_SISTEMA`, `edicoes._CARD_ROT` e
`edicoes._ROM_ROTULO`. Agora:

- `TEXTO_CODIGO` (chave de loja do texto, `core/nomes.palavras`) → código ("Sony - PlayStation" → "PS"). É o que
  decide se um card cruza com uma ROM: texto que não está aqui nunca cruza (o erro seguro é NÃO unir).
- `ROTULO` código → rótulo curto ("PS" → "PS1"), e `ROTULO_MODERNO` para plataformas sem código de ROM.

A troca foi conferida sobre todos os cards da Biblioteca em 11/12/2026 (filtro de console e rótulo de item de
coleção): nenhum resultado mudou. `onde_roda._FONTE_PLATAFORMA` não entrou: mapeia fonte (`psn`, `wishlist:xbox`),
não texto de plataforma. A cópia Kotlin (`OndeRoda.PLATAFORMA_SISTEMA`) continua à parte.
"""
from __future__ import annotations

from core import nomes

TEXTO_CODIGO = {
    "nintendo nintendo entertainment system": "FC", "nes": "FC", "famicom": "FC",
    "nintendo super nintendo entertainment system": "SFC", "snes": "SFC", "super nintendo": "SFC",
    "nintendo game boy": "GB", "game boy": "GB",
    "nintendo game boy color": "GBC", "game boy color": "GBC",
    "nintendo game boy advance": "GBA", "game boy advance": "GBA", "game boy advanced": "GBA",
    "nintendo nintendo 64": "N64", "nintendo 64": "N64",
    "nintendo nintendo ds": "NDS", "nintendo ds": "NDS",
    "sega mega drive genesis": "MD", "mega drive": "MD", "genesis": "MD", "sega genesis": "MD",
    "sega master system mark iii": "SMS", "master system": "SMS",
    "sega game gear": "GG", "game gear": "GG",
    "nec pc engine turbografx 16": "PCE", "pc engine": "PCE", "turbografx 16": "PCE", "turbografx": "PCE",
    "nec pc engine cd turbografx cd": "PCECD", "pc engine cd": "PCECD", "turbografx cd": "PCECD",
    "fbneo arcade games": "ARCADE", "arcade": "ARCADE",
    "sony playstation": "PS", "playstation": "PS", "ps1": "PS", "psx": "PS", "psone": "PS",
    "sony playstation 2": "PS2", "playstation 2": "PS2", "ps2": "PS2",
    "nintendo gamecube": "NGC", "gamecube": "NGC", "game cube": "NGC",
    "nintendo wii": "WII", "wii": "WII",
    "sony psp": "PSP", "psp": "PSP", "playstation portable": "PSP",
    "nintendo 3ds": "3DS", "3ds": "3DS",
    "nintendo switch 2": "NSW2", "switch 2": "NSW2",
    "playstation 1": "PS",  # só consoles.sistema_da_plataforma usava (conferido em 11/12/2026: nenhum card com esse texto)
}


# Código → rótulo curto (o de ROM e de card antigo).
ROTULO = {"PS": "PS1", "PS2": "PS2", "PSP": "PSP", "NDS": "DS", "3DS": "3DS", "NGC": "GameCube", "WII": "Wii",
          "FC": "NES", "SFC": "SNES", "MD": "Mega Drive", "SMS": "Master System", "GG": "Game Gear", "GB": "Game Boy",
          "GBC": "Game Boy Color", "GBA": "GBA", "N64": "N64", "PCE": "PC Engine", "PCECD": "PC Engine CD", "ARCADE": "Arcade"}
# Plataforma moderna de card (texto exato) → rótulo curto.
ROTULO_MODERNO = {"Nintendo Switch": "Switch", "Nintendo Switch 2": "Switch 2", "PlayStation 4": "PS4", "Xbox One": "Xbox One",
                  "Xbox Series S": "Xbox Series", "Xbox 360": "Xbox 360", "Xbox": "Xbox", "Steam": "PC", "GOG": "PC",
                  "Epic Games Store": "PC", "Android": "Android", "iOS": "iOS"}


def codigo(plataforma: str | None) -> str | None:
    """Código de sistema do texto de plataforma, ou None se o texto não é de nenhum sistema conhecido."""
    return TEXTO_CODIGO.get(nomes.palavras(plataforma or ""))
