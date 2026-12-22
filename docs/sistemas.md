# Sistemas: o que está em uso e o que saiu

Referência única do que o PyRetro atende hoje. Se outro documento disser diferente, vale este. Conferido em 22/12/2026.

## Em uso

| Sistema | Código | Abre no PC | Abre no Android |
|---|---|---|---|
| NES, SNES, GB, GBC, GBA, N64, Mega Drive, Master System, Game Gear, PC Engine, PC Engine CD, Arcade | `FC` `SFC` `GB` `GBC` `GBA` `N64` `MD` `SMS` `GG` `PCE` `PCECD` `ARCADE` | RetroArch | RetroArch |
| PS1 | `PS` | RetroArch (SwanStation) | RetroArch (SwanStation) |
| PSP | `PSP` | PPSSPP | PPSSPP |
| PS2 | `PS2` | PCSX2 | não abre |
| Switch 2 | `NSW2` | Fritchii (ou Lichii) | não abre |
| Switch, PS4, Xbox, Steam, PC, Celular, Xbox 360 | — | cartão "onde jogar"; loja ou transmissão quando houver | cartão "onde jogar" |

O PSP continua com cartão, saves e emulador, mas hoje não tem ROM no Drive.

## Saíram

| Sistema ou programa | Quando |
|---|---|
| Saturn, Dreamcast, Atari 2600 | antes de 27/11/2026: ficaram fora da lista de sistemas do Drive |
| GameCube e Wii, com o Dolphin | 06/12/2026 |
| DS, com o melonDS | 22/12/2026: saiu do acervo, como 3DS, GameCube e Wii |
| 3DS, com o Azahar/Lime3DS | 07/12/2026 |
| DuckStation (PC e celular) | 08/11/2026: o PS1 abre no SwanStation |
| PS2 no celular (AetherSX2/NetherSX2) e o comando `emu-sync` | 22/12/2026: o emulador não está instalado |
| Interface web, ES-DE, Plasma Bigscreen | 28/11, 22/10 e 29/10/2026 |
| PyRetro no Termux | descontinuado em 22/09/2026; código retirado em 22/12/2026 |
| FolderSync e saves pelo Insync | outubro de 2026: os saves vão pela [nuvem](nuvem.md) |
| PyRetro Shop (Tinfoil) | 27/11/2026 |

**Os nomes dos sistemas que saíram continuam em algumas tabelas do código de propósito** (`core/plataformas.py`,
`core/edicoes.py`, `core/launchbox.py`, `core/screenscraper.py`, `PlatformData.kt`): servem para reconhecer a plataforma de um
jogo de coletânea ou de um "joguei em", não para abrir ou baixar nada.

Ao tirar um sistema, atualize esta página, o `config.example.toml` e o `README.md` no mesmo commit.
