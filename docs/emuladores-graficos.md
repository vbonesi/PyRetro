# Configuração gráfica dos emuladores (PC × celular)

Só os emuladores em uso ([`sistemas.md`](sistemas.md)). Os testes de outubro e novembro, com os emuladores que saíram, estão em
[`historico/emuladores-graficos-2026-10-16.md`](historico/emuladores-graficos-2026-10-16.md). Valores do PC conferidos nos
arquivos em 22/12/2026; os do celular são de 16/10 a 08/11/2026.

## Hardware do PC

- Acer Nitro V 15 ANV15-52, i7-13620H, 16 GB, tela 1920×1080 fixa em **60 Hz**, sem VRR.
- Intel UHD (área de trabalho) + **RTX 4060 Laptop**, 60 W de padrão e 75 W de máximo.
- O `bonisarch-emulator` (setup) exporta as variáveis de PRIME offload, para os emuladores usarem a RTX.

Critério: render interno entre 1080p e 1440p, que cabe na potência e fica nítido na TV.

## O que está em cada um

| Sistema | PC | Celular |
|---|---|---|
| PS1 | SwanStation, **5x**, PGXP, true color, 16:9 com hack de widescreen, fast boot | SwanStation, **5x** desde 22/12/2026, sem PGXP, 16:9 com hack de widescreen, fast boot |
| PS2 | PCSX2, Vulkan **fixado na RTX**, **3x**, anisotrópico 16x, VSync, patches de widescreen e de remover entrelaçamento | não abre |
| PSP | PPSSPP, Vulkan, **5x**, anisotrópico 16x, VSync | PPSSPP, Vulkan, 5x, upscale de textura xBRZ 2x |
| N64 | Mupen64Plus-Next (GLideN64), 1920×1440, MSAA 4x, filtro bilinear no lugar do CRT, **sem rewind** | igual, com o CRT royale global por cima, sem rewind |
| DS | melonDS | melonDS |
| 2D (8 e 16 bits, portáteis, arcade) | CRT royale, Mega Bezel, guest NTSC ou LCD grid, conforme o núcleo | os mesmos presets |
| Switch 2 | Fritchii, em tela cheia | não abre |

Nos 2D a imagem fica em 4:3 e ocupa a altura inteira (`video_scale_integer = "false"` nos dois lados).

## Onde cada config mora no PC

| Emulador | Arquivo |
|---|---|
| RetroArch | `~/.var/app/org.libretro.RetroArch/config/retroarch/` (`retroarch.cfg`, `config/<núcleo>/`) |
| PCSX2 | `~/.var/app/net.pcsx2.PCSX2/config/PCSX2/inis/PCSX2.ini` |
| PPSSPP | `~/.var/app/org.ppsspp.PPSSPP/config/ppsspp/PSP/SYSTEM/ppsspp.ini` |

PC e celular não compartilham configuração. Não copie os `.ini` de um para o outro: caminhos e desempenho são diferentes.

Saves e estados do RetroArch ficam numa pasta por sistema (`saves/<código>/`, `states/<código>/`) nos dois aparelhos, por
`sort_save*_by_content_enable = "true"`.

## Cuidados

- **Feche o emulador antes de editar a config.** O RetroArch grava a dele ao sair, inclusive o que veio por `--appendconfig`.
- **Rewind** ligado deixava o N64 a 40 fps: por isso há override desligando-o no Mupen64Plus-Next, no PC e no celular.
- **PCSX2 com `Adapter` vazio** usa a Intel e cai para 30–37 fps. No PPSSPP o adaptador está vazio (`VulkanDevice`) e não foi medido.
- **PPSSPP com a tela bloqueada** não mostra o primeiro quadro e marca o Vulkan como falho em `FailedGraphicsBackends.txt`;
  esvazie o arquivo para voltar.
- **melonDS no PC:** o núcleo do buildbot precisa de `patchelf --clear-execstack`; o lançador refaz isso sozinho.
- **Testar um jogo no celular** pode regravar o estado automático (`savestate_auto_save`, `savestate_automatic_interval`).
- **PS1:** cartão em `saves/PS/<jogo>.srm`. Estados do antigo DuckStation não abrem no SwanStation; os cartões dele seguem
  guardados em `Saves/PS1-DuckStation`.
- Jogo pesado demais: baixe a resolução só daquele jogo, não o padrão. Se um patch de widescreen quebrar a tela, desligue-o só nele.
