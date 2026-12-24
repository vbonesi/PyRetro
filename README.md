# PyRetro

Manutenção do meu acervo de jogos no PC e no Android, com uma CLI, o modo TV (a interface única do PC: controle, mouse e
teclado) para navegar, abrir jogos e acessar transmissões dos consoles, e um app Android.

O acervo do PC mora em `~/Games/PyRetro` (ver [`docs/armazenamento.md`](docs/armazenamento.md)); Biblioteca, saves, capas e
backups viajam pela nuvem própria do PyRetro, via rclone ([`docs/nuvem.md`](docs/nuvem.md)). Os comandos de manutenção não
precisam que RetroArch, PCSX2 etc. estejam instalados na máquina onde rodam. Para jogar pelo modo TV, o notebook usa os
emuladores, lojas e clientes remotos instalados pelo setup.

Sistemas em uso e os que saíram: [`docs/sistemas.md`](docs/sistemas.md). Estado e próximos passos: [`docs/roadmap.md`](docs/roadmap.md). Histórico: [`docs/changelog.md`](docs/changelog.md).

## O que ele faz

- Reúne em uma única Biblioteca os jogos retrô, de console e de PC, com capa, sinopse, progresso, nota, tempo e **onde jogar**.
- Abre o jogo no emulador, na loja ou na transmissão do console; no celular, baixa a ROM do Drive quando você pede.
- Leva saves e progresso entre PC e celular pela nuvem. O envio insiste até conseguir, e conflito nunca é sobrescrito.
- Guarda os desejos, sorteia o que jogar e organiza ROMs, capas, texturas e memory cards.

### Mapa das telas

| Onde | No PC (modo TV) | No Android |
|---|---|---|
| **Sistemas** | início: um cartão por console, mais Jogando e Desejados | igual |
| **Buscar** | Biblioteca inteira, com filtros e ordem | igual |
| **Sortear** | um jogo ao acaso, dentro do filtro | igual |
| **Adicionar** | busca no IGDB e cria o cartão | igual |
| **Ficha do jogo** | jogar, baixar, favoritar, progresso e tempo, saves, capa, edição | igual, mais fixar e remover do celular |
| **Mais** | Destaques, Apps e stream, Estatísticas e as ferramentas: organizar ROMs, memory cards, saves na nuvem, texturas, ports, capas, manutenção, configurações, Saúde do acervo, Diagnóstico | Destaques, Desejados, Estatísticas, Situação, Downloads, ports e Opções (pastas, conta Google, espaço, saves, texturas) |

Se algo falhar, o registro está em **Mais › Diagnóstico** no PC e em **Situação › Falhas registradas** no Android.

## Princípios (não mudar sem revisitar o motivo)

Essas regras existem por causa de incidentes reais durante o desenvolvimento,
não são só estilo:

- **Nunca apaga nada sozinho.** Toda operação é aditiva (copia o que falta,
  atualiza o que mudou). Remoção exige decisão manual e confirmação explícita;
  no APK, a confirmação de finalizado remove somente a cópia local da ROM.
- **Não escolhe jogos para transferir.** A manutenção corrige/organiza o que
  já existe. Downloads no frontend dependem da escolha explícita do usuário.
- **Fuzzy match nunca é aplicado sozinho.** Correspondência aproximada de
  nome (capas, principalmente) só entra num relatório pra revisão humana -
  mesmo com corte de similaridade alto (90%+), sequências como "Dragon Quest"
  vs "Dragon Quest II" já geraram capa errada aplicada sem querer.
- **Tudo roda em modo simulação por padrão.** Todo comando só escreve/copia
  de verdade com `--apply` explícito.
- **`.cue` sem `.bin` não é lixo.** É uma ROM que ainda vai ser baixada sob
  demanda (o acervo de PS1 é maior que o espaço que vale a pena manter
  local o tempo todo). Nunca deletar `.cue` órfão.
- **Capa sem ROM correspondente não é lixo.** O acervo de capas é
  intencionalmente maior que o de ROMs, pelo mesmo motivo acima.

## Modo TV

Acesse `http://127.0.0.1:8000/tv` (a raiz `/` leva para lá). Cinco destinos: **Sistemas** (o início, um cartão por
console), **Buscar**, **Sortear**, **Adicionar** e **Mais** (ferramentas, apps e stream, saves, estatísticas e
configurações). No controle, Y pesquisa e X favorita; com mouse e teclado, digite para buscar e use o botão direito nos
jogos. A ficha do jogo oferece a próxima ação disponível (jogar no PC, abrir a loja, transmitir do console ou baixar do
Drive) e nunca inicia nada sozinha. O modo TV registra o tempo dos emuladores que abre, aceita tempo manual para lojas e
transmissões e permite trocar logo e prévia em vídeo de cada jogo. Instalação do atalho, controles e limitações:
[`docs/modo-tv.md`](docs/modo-tv.md).

**Ports de fã (RecompLauncher):** com o RecompLauncher no PC, o PyRetro lê o catálogo dele (só leitura, sem rede), casa
os ports com os cartões pelo ID do IGDB, dando preferência ao port que também roda no celular. Em Ferramentas › **Ports do RecompLauncher** você
confirma os casamentos (liga a marca "Tem port", o mesmo selo **Port** de sempre); a ficha ganha **Jogar o port** ou **Instalar no RecompLauncher**. O
port precisa da ROM: nada disso apaga ROM, save ou cartão. Detalhes em
[`docs/plano-recomplauncher-2026-12-08.md`](docs/plano-recomplauncher-2026-12-08.md).

## App Android

App nativo em Kotlin em [`android/`](android/README.md), para toque e controle. Mantém a Biblioteca em SQLite no próprio
aparelho e conversa direto com o Google Drive: progresso, favoritos, desejos, sessões, saves e download de ROMs funcionam
sem o notebook ligado ([`docs/nuvem.md`](docs/nuvem.md)). Os jogos abrem nos emuladores instalados no celular.

Compilação: `python3 tools/build_android.py`, com JDK/SDK configurados (no notebook, os do cache em
`~/.cache/pyretro/android-toolchain`). Instalação, uso e limites no [README Android](android/README.md).

## Gráficos dos emuladores

Resolução interna, shaders e diferenças PC × celular de cada emulador, com o
hardware medido e os cuidados: [`docs/emuladores-graficos.md`](docs/emuladores-graficos.md).

## Testes

```bash
python3 -m unittest discover -s tests -v
```

Só stdlib. Os testes que abrem compactados precisam do `7z` e são pulados, com o motivo, onde ele falta. A CI
(`.github/workflows/testes.yml`) roda a suíte no Python 3.11 e 3.13 a cada push e pull request, inclusive a guarda de
privacidade (`tests/test_public_docs.py`: nada de endereço real do tailnet, e-mail pessoal, atalho do Insync, pacote em
`docs/` ou `/home/<nome>` real), e passa o `ruff check .` (regras F). Nenhum teste fala com Steam, SteamGridDB ou `adb` nem
usa o config ou o acervo reais (`tests/isolamento.py`). Cada teste cita o problema real que o originou; os que mais
importam guardam regras que quebram em silêncio: identidade de jogo (`test_library.py`), caminho que escapa da pasta
(`test_server.py`), contrato HTTP de ponta a ponta (`test_api.py`) e gravação concorrente (`test_concurrency.py`).

Testes do JavaScript: com o servidor no ar, abra `http://localhost:8000/tests/test_app.html` (não há node nesta máquina; o
navegador executa e deixa o placar em `window.RESULTADO`). A lógica pura do modo TV fica em `gui/static/logic.js`. Os
testes do Android rodam no build (abaixo).

Formatação só nos arquivos mexidos, nunca no projeto inteiro: `tools/formatar-mexidos.sh` (`--check` só confere) passa o
`ruff format` no Python (120 colunas, `pyproject.toml`) e o ktlint no Kotlin (160 colunas, `.editorconfig`). A CI cobra os
arquivos Python que um pull request cria.

Diagnóstico do notebook sem dados privados: `http://127.0.0.1:8000/diagnostics` (não testa rede, login, emuladores nem
controle).

## Requisitos

- Python 3.11+ (usa `tomllib` da stdlib, sem dependência externa)
- `adb` no PATH, com o celular autorizado (`adb devices` deve listar o
  aparelho como `device`, não `unauthorized`/`offline`) - só necessário
  pros comandos que falam com o celular (`sync`, `heavy-roms --send`)
- `curl` no PATH (usado pro download de capas)
- `rclone` no PATH, com um remote `drive` configurado
  (`sudo pacman -S rclone` + `rclone config`) - usado pela nuvem do PyRetro
  e pra ver/baixar ROMs pesadas direto do Google Drive
- `ps1vmc-tool`/`ps2vmc-tool` no PATH (baixe o release "ubuntu" em
  https://github.com/bucanero/ps2vmc-tool/releases e coloque em
  `~/.local/bin`) - só necessário para a ferramenta de memory card
  PS1/PS2
- `7z` no PATH (pacote `p7zip` no Arch, `p7zip-full` no Debian/Ubuntu) -
  abre os `.zip`/`.7z`/`.rar` em Organizar e nas Texturas. Sem ele, o
  compactado aparece como "precisa do 7z" e nada é movido; o Diagnóstico
  avisa
- `ffprobe` no PATH (pacote `ffmpeg`) - valida os vídeos da mídia do
  modo TV
- `convert` do ImageMagick no PATH - converte e confere capas
  (`convert-covers`, `validate-covers`, LaunchBox e ScreenScraper)

Sem `pip install` nenhum - CLI e servidor são só stdlib, de propósito, e rodam
direto do checkout (o `pyproject.toml` guarda só os dados do projeto e a
configuração do ruff). A janela
nativa do modo TV (`gui/app.py`) usa o PyQt6/QtWebEngine do sistema.

## Setup

```bash
cp config.example.toml config.toml
```

Edite `config.toml`: a seção `[pc]` tem os caminhos do acervo
(`roms_root`, `capas_root`, `saves_root`...), a `[android]` os caminhos
equivalentes no celular. As seções `[systems.*]` mapeiam cada pasta de
sistema pro repositório de capas certo em `github.com/libretro-thumbnails/`
- normalmente não precisa mexer nelas.

`config.toml` está no `.gitignore` (é específico da sua máquina/celular).

## Comandos

`python3 retrosync.py <comando>`: capas, nomes, ROMs pesadas, playlists, backup das configs e cadastro da Biblioteca. Todos
simulam sem `--apply`. Referência de cada comando em [`docs/cli.md`](docs/cli.md).

## Regras da Biblioteca

Valem para o modo TV, a CLI e o servidor (o histórico de cada uma está no [changelog](docs/changelog.md)):

- **Nome sozinho nunca decide que é o mesmo jogo.** Cruzar ROM com Biblioteca exige nome **e** plataforma compatíveis
  (`core/library.find_for_rom` e `PLATAFORMA_ROM_CODES`): "Celeste" da Steam e `Celeste.gba` são jogos diferentes.
- **Progresso é um só.** `library.json` é a fonte única; ROM sem cadastro ganha o registro na primeira marcação.
- **Desejados (PSN e Xbox) só acrescentam.** Tirar da lista ou marcar "Comprado" é ação de um jogo por vez. Tratar o texto
  colado como a lista inteira já apagou registros duas vezes.
- **A sincronização da Steam nunca apaga card.** Traz só jogos (sem DLC, demo ou software) e, se um appid não puder ser
  resolvido, cancela a rodada inteira. Consultas já feitas ficam em `cache/steam_appdetails.json`.
- **`™` e `®` não diferenciam títulos** entre lojas; números, subtítulos e edições diferenciam.
- **Decompor uma coletânea preserva o vínculo:** o nome antigo vira `nomes_alt`, senão a próxima atualização a recria.

## Servidor (a interface é o modo TV)

```bash
python3 gui/server.py              # serve http://localhost:8000 (abre no modo TV)
python3 gui/server.py --port 8080  # outra porta
python3 gui/server.py --host 0.0.0.0  # LAN direta (não recomendado)
```

Servidor local, stdlib só (`http.server`), sem dependência nova - mesma
filosofia do resto do projeto. Por padrão escuta **somente em localhost**.
Nesta instalação, o acesso remoto seguro é feito pela identidade do tailnet
e HTTPS do Tailscale Serve:

```
https://maquina.tailnet.ts.net:8443/
```

O backend continua em `127.0.0.1:8000`; não há senha própria duplicada no
PyRetro. O Tailscale autentica o dispositivo/usuário e o servidor acrescenta
proteção CSRF e cabeçalhos CSP/HSTS/clickjacking. Acesso direto pela LAN só
deve ser habilitado conscientemente com `--host 0.0.0.0`, pois volta a expor
os endpoints administrativos a todos os aparelhos daquela rede.

Operações sensíveis têm defesas adicionais: caminhos de arquivo são
confinados à raiz esperada; downloads manuais de capa só aceitam candidatos
emitidos pelo SteamGridDB e têm limite de tamanho/tempo; `library.json`,
registry e `config.toml` são gravados atomicamente e serializados entre GUI e
CLI; sincronização revalida origem e destino imediatamente antes da cópia.

Os JSON grandes saem com gzip, o catálogo é reaproveitado enquanto os arquivos não mudam e as capas com `?v=` ficam no
navegador por um dia.

Saves e estados não são copiados à mão: vão pela nuvem, antes e depois do jogo ([`docs/nuvem.md`](docs/nuvem.md)). Não use
`adb push`/`pull` de pasta para pasta com saves: se o destino já existe, o conteúdo é aninhado (`saves/saves/`).

## Estrutura do projeto

```
PyRetro/
├── retrosync.py          # CLI (python3 retrosync.py --help)
├── config.example.toml   # modelo; o config.toml real fica fora do Git
├── core/                 # regras, sem interface (cada módulo explica a si mesmo no topo; core/biblioteca/ é o pacote do registro)
├── gui/
│   ├── server.py         # servidor HTTP local (stdlib); as rotas por assunto ficam em gui/rotas/
│   ├── app.py            # janela nativa (PyQt6) do modo TV
│   └── static/           # modo TV (tv.html, tv/*.js) e diagnóstico
├── android/              # app Kotlin
├── tools/                # build do APK, controles e utilitários
├── tests/                # unittest (Python) e test_app.html (JavaScript)
├── docs/                 # documentação (o que já foi superado fica em docs/historico/)
└── cache/                # regenerável, fora do Git
```

Os módulos de `core/` por assunto:

| Assunto | Módulos |
|---|---|
| Biblioteca e regras | `library`, `nomes`, `plataformas`, `onde_roda`, `onde_igdb`, `mesmo_jogo`, `edicoes`, `colecao`, `fusao`, `filtro`, `sistemas`, `consoles`, `sortear`, `adicionar`, `igdb`, `generos`, `estatisticas`, `library_activity`, `playtime`, `recent` |
| Nuvem e diário | `arquivos`, `cloud`, `cloud_sync`, `cloud_saves`, `cloud_snapshots`, `cloud_covers`, `cloud_catalog`, `library_journal`, `journal_rules`, `file_lock` |
| ROMs e armazenamento | `heavy_roms`, `saude`, `bios`, `chd`, `organize`, `rom_bundles`, `rom_rename`, `rename_links`, `removal`, `sanitize`, `cues`, `arcade`, `playlist`, `storage`, `switch_upload`, `mobile_roms` |
| Saves | `save_paths`, `saves_conjunto`, `save_layout`, `emu_saves`, `memcard`, `serials`, `game_save_ids`, `tv_saves`, `saves_painel` |
| Capas e mídia | `covers`, `launchbox`, `screenscraper`, `logos`, `capas_emuladores`, `texturas`, `mobile_textures`, `tv_media` |
| Modo TV e jogar | `tv`, `tv_home`, `tv_apps`, `catalog_cache`, `play`, `pc_games`, `game_actions`, `recomp`, `desktop_env`, `firstrun`, `diagnostics`, `falhas`, `erros` |
| Celular | `adb`, `sync` (só capas), `config_backup` |

Documentos ativos: [sistemas](docs/sistemas.md), [roadmap](docs/roadmap.md), [changelog](docs/changelog.md), [CLI](docs/cli.md), [modo TV](docs/modo-tv.md),
[nuvem](docs/nuvem.md), [armazenamento](docs/armazenamento.md), [gráficos dos emuladores](docs/emuladores-graficos.md),
[fontes de capas](docs/fontes_de_capas.md) e [editor de memory card](docs/memory_card_editor.md). Planos encerrados,
roadmap antigo e o changelog até 15/12: [`docs/historico/`](docs/historico/README.md).

O mapa do acervo de Nintendo Switch por título-base e o plano de
reorganização daquela pasta **não ficam no repositório**: são inventário
de acervo pessoal, e vivem só na máquina.
