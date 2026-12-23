# CLI (`retrosync.py`)

Comandos de manutenção do acervo. Todos simulam por padrão e só escrevem com `--apply`; nenhum apaga arquivo; casamento
aproximado de nome nunca é aplicado, só vai para o relatório (ver Princípios no [README](../README.md)). Lista completa:
`python3 retrosync.py --help`. O histórico de cada comando está no [changelog antigo](historico/changelog-2026-07-a-10.md).

## Nuvem

| Comando | O que faz |
|---|---|
| `ensaio-restauracao [--amostra N]` | Ensaio de restauração: baixa o snapshot mais recente da Biblioteca e N saves sorteados (padrão 10; em conflito, todas as versões) para uma pasta temporária, apagada no fim, e confere os hashes. Da nuvem só lê; não toca na Biblioteca nem nos saves em uso. Sem `--apply`, só lê o ponteiro e os manifestos e diz o que baixaria. Com `--apply`, se tudo passar, grava a data em `ensaio-restauracao.json` ao lado do `library.json`; se falhar, sai com erro e mantém o registro anterior. Estados e Backups não entram. |

O [Diagnóstico](nuvem.md#conferir) avisa quando o último ensaio tem mais de 30 dias (ou nunca passou) e quando há envio
parado há mais de 24 h.

## Capas

| Comando | O que faz |
|---|---|
| `fetch-covers <SISTEMA\|all>` | Baixa capas do libretro-thumbnails para as ROMs de `roms_root`. Casa por nome exato (ignorando região, rev e beta); o aproximado só entra no relatório. No Arcade, o nome curto (`dariusg`) é traduzido antes pelo DAT do FBNeo, que também dá o nome completo no modo TV (`core/covers.py` `arcade_display_name`). |
| `fetch-covers-cloud <SISTEMA\|all>` | Igual, mas a lista de jogos vem do catálogo do Drive (`rclone`, `core/heavy_roms.list_drive_items`): capa para jogo que ainda não foi baixado. Sistemas pesados (PS2, PSP) só com o código explícito: `all` fica nos leves, porque listar um pesado leva até ~90 s. PS1 e Switch 2 ficam fora (`COVERS_EXCLUDED`). |
| `fetch-covers-fallback <SISTEMA\|all>` | Segunda fonte, o LaunchBox Games DB, só para os `sem_match` do registro. Índice em `cache/launchbox_index.json` (`--rebuild-index` refaz). Casa exato e depois por prefixo de palavras, sem deixar "Contra" casar com "Contra III". |
| `convert-covers <SISTEMA\|all>` | Converte `.jpg` para `.png` com o ImageMagick: o RetroArch só mostra thumbnail em PNG. |
| `validate-covers <SISTEMA\|all>` | Confere pelo conteúdo (não pela extensão) se cada `.png` é PNG e converte no lugar o que não for. Rode depois de subir capa à mão. |
| `library-fetch-covers` | Capa 600x900 do SteamGridDB para jogo da Biblioteca sem capa (`[steamgriddb] api_key`). Só nome exato; salva em `library_root/capas/<id>.png` e grava o `library.json` a cada 20 jogos. |

O registro `cache/covers_registry.json` só vale para capa achada se o `.png` ainda existir; `no_match` vale sempre. Capa
de sistema pesado é só para exibição, não mexe em ROM.

## ROMs e RetroArch

| Comando | O que faz |
|---|---|
| `sanitize-names [capas\|roms\|all]` | Troca `&`→`and`, `:`→`-` e tira `*`, que o RetroArch não aceita, em capas e ROMs juntas para os nomes continuarem batendo. Nunca sobrescreve: nome já existente vira conflito. |
| `organize` | Só lista o que está em `roms_root/0-Organizar/` (`[pc] organizar_dir`) e os sistemas candidatos pela extensão. Mover é no modo TV (Mais › Organizar), porque `.iso`, `.cue` e `.chd` servem a mais de um sistema. |
| `heavy-roms <SISTEMA> [--send NOME \| --download NOME] [--overwrite]` | Sistemas pesados (`[heavy_systems]`: PS, PS2 e PSP; o Switch 2 vem do código): lista o que há no PC, no Drive e no celular; `--send` manda ao celular por `adb` (nunca sobrescreve sem `--overwrite`); `--download` baixa do Drive para `staging_dir` e só depois move para `roms_root/<SISTEMA>/`. Os dois só copiam com `--apply` (desde 22/12/2026, PR #4). |
| `heavy-catalog` | Guarda o catálogo dos pesados no Drive em `cache/heavy_catalog.json`, usado pelo `sortear` e pelo servidor. Rode de novo quando o Drive mudar. |
| `sortear [SISTEMA]` | Sorteia um jogo de `roms_root` (leves) e do catálogo dos pesados, com peso igual por jogo. Se o sorteado não estiver no PC, sugere o `heavy-roms --download`. |
| `rebuild-playlist <SISTEMA> [pc\|android\|all]` | Monta a playlist `.lpl` com o que existe de fato no PC e/ou no celular, com núcleo `DETECT`. Rode de novo depois de mandar ou tirar jogo de um lado. |
| `backup-config [pc\|android\|all]` | Copia `retroarch.cfg`, `config/` e `playlists/` para `Backups/retroarch_<pc\|android>_<data>/`, sempre numa pasta nova. Sem `cores/`, saves e thumbnails. |
| `sync covers` | Capas PC ↔ celular por `adb`, comparando com o manifesto `cache/sync_state.json`; mudança dos dois lados vira conflito para revisão. Só `covers` existe; saves vão pela [nuvem](nuvem.md). Na primeira vez, sem manifesto, aparecem conflitos esperados. Com mais de um aparelho, preencha `[android] device_serial`. |
| `fix-cues` | Registrado, mas ainda não faz nada. O que existe é `core/cues.rename_disc_set()`, usado ao renomear um jogo no modo TV: renomeia `.cue`/`.gdi` e os `.bin` e corrige o `FILE "..."`. |

## Biblioteca

| Comando | O que faz |
|---|---|
| `library-import-sheet <CSV>` | Importa a planilha antiga de acompanhamento (CSV) para o `library.json`, por nome e plataforma, sem duplicar ao repetir. |
| `library-refresh <heroic\|steam\|switch>` | Cruza a Biblioteca com os jogos possuídos: nome exato só acrescenta a fonte; nome novo vira registro; parecido só vai para o relatório. `heroic` lê os caches do Heroic (Epic, GOG, Amazon), sem rede; `steam` usa a API Web (`[steam] api_key`, `steamid64`, perfil com "Detalhes do jogo" público); `switch` lê as pastas de `roms_root/NSW/` sem as tags entre colchetes. `psn` e `xbox` existem no código mas não são usados: a fonte não separa físico, digital e Game Pass com confiança. |
| `library-add <ARQUIVO> --plataforma P --fonte F` | Cadastro manual, um nome por linha, com o mesmo merge seguro. É o caminho da PSN e do Xbox. |
| `wishlist-sync steam` / `wishlist-sync <psn\|xbox> --arquivo lista.txt` | Desejados: a Steam pela API pública (o 🔄 do modo TV faz o mesmo e completa o card pelo IGDB); PSN e Xbox só acrescentam. |
| `fill-generos [roms\|biblioteca\|all]` | Completa gênero vazio, sem trocar o que existe. |

**Switch (`NSW/`):** cada título ou volume instalável fica direto em `NSW/`, com base, updates e DLCs juntos; lotes com
vários títulos são separados nesse nível. Uma coletânea vendida como um título mantém a pasta, e seus jogos podem ser
decompostos só na Biblioteca, com o vínculo em `nomes_alt`. Ao reorganizar, confira esses nomes e o mapa privado
`cache/switch_pastas.json`.
