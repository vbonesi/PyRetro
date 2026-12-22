# PyRetro

Manutenção do meu acervo de jogos no PC e no Android, com uma CLI, o modo TV (a interface única do PC: controle, mouse e
teclado) para navegar, abrir jogos e acessar transmissões dos consoles, e um app Android.

O acervo do PC mora em `~/Games/PyRetro` (ver [`docs/armazenamento.md`](docs/armazenamento.md)); Biblioteca, saves, capas e
backups viajam pela nuvem própria do PyRetro, via rclone ([`docs/nuvem.md`](docs/nuvem.md)). Os comandos de manutenção não
precisam que RetroArch, PCSX2 etc. estejam instalados na máquina onde rodam. Para jogar pelo modo TV, o notebook usa os
emuladores, lojas e clientes remotos instalados pelo setup.

Estado e próximos passos: [`docs/roadmap.md`](docs/roadmap.md). Histórico: [`docs/changelog.md`](docs/changelog.md).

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
hardware medido e como desfazer: [`docs/emuladores-graficos.md`](docs/emuladores-graficos.md).

## Testes

Para conferir componentes do notebook e baixar um relatório sem dados privados,
abra `http://127.0.0.1:8000/diagnostics`. A verificação é explícita e não testa rede,
login, emuladores ou controle; não lê o conteúdo de ROMs/saves nem inclui logs.

```bash
python3 -m unittest discover -s tests -v
```

Sem dependência Python externa (`unittest` da stdlib), igual ao resto do
projeto. Os testes que abrem compactados de verdade precisam do `7z` e
são pulados, com o motivo, onde ele não estiver instalado. A CI do
GitHub Actions (`.github/workflows/testes.yml`) instala o `7z`, roda a
suíte inteira no Python 3.11 e 3.13 a cada push e pull request (inclusive
a guarda de privacidade, `tests/test_public_docs.py`) e passa o
`ruff check .` com as regras F (import e variável sem uso, nome
indefinido).

Formatação: só nos arquivos que você mexer, nunca o projeto inteiro de uma vez.
`tools/formatar-mexidos.sh` passa o `ruff format` (Python, 120 colunas,
configuração no `pyproject.toml`) e o ktlint (Kotlin, 160 colunas, no
`.editorconfig`) no que mudou desde o `main`; `--check` só confere. A CI
cobra os arquivos Python que um pull request cria.

Os testes cobrem as regras que **quebram em silêncio** - as que não
levantam erro, só corrompem o acervo devagar e só aparecem dias depois
olhando a tela:

- **Identidade de jogo** (`tests/test_library.py`): cruzar ROM com
  Biblioteca exige nome E plataforma compatíveis; merge por nome exato
  nunca mescla "Pikmin 2" com "Pikmin"; renomear preserva o vínculo com
  a loja de origem, sem deixar o nome novo virar apelido (o que faria um
  jogo homônimo de verdade cair no registro errado); validação de nota/
  data/campo obrigatório; gravação atômica do `library.json`.
- **Servidor** (`tests/test_server.py`): nome de arquivo vindo da
  requisição não pode escapar da pasta de capas (nem por `../`, nem por
  caminho absoluto, nem por symlink), sem barrar nome de jogo legítimo
  ("Tony Hawk's Pro Skater", "Final Fantasy VI (USA)"); versão da capa
  na URL muda quando o arquivo muda.

- **Integração HTTP** (`tests/test_api.py`): sobe o servidor de verdade
  contra um acervo temporário e conversa por HTTP - pega rota que sumiu,
  contrato de resposta que mudou, escrita que não persiste, validação
  que deixou passar, CSRF, cabeçalhos de segurança e travessia de caminho
  pelos endpoints reais (inclusive barras percent-encoded).
  Nenhum teste fala com Steam/SteamGridDB/adb nem usa o config ou o acervo reais (`tests/isolamento.py`).
- **Concorrência** (`tests/test_concurrency.py`): reproduz o lost update
  de dois jobs gravando a Biblioteca ao mesmo tempo e confere a gravação
  atômica do registry de capas.
- **Interface** (`tests/test_app.html`): além da lógica pura, abre o modo TV
  real num iframe com as APIs substituídas por respostas fictícias, sem executar
  nenhuma escrita no acervo.

Cada teste cita o problema real que o originou.

### Testes do JavaScript

```
http://localhost:8000/tests/test_app.html
```

Não há runtime JS nesta máquina (sem node/deno), então o navegador é o
executor: abra a página pelo próprio servidor da GUI e ela mostra o
placar. A lógica pura da interface (cor da nota, agrupamento de abas,
filtros) mora em `gui/static/logic.js`, usada pelo modo TV e testada sem DOM
montado; a mesma suíte também carrega o modo TV (`/tv`) num iframe.
O resultado fica em `window.RESULTADO`, pra checagem automatizada.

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

### `fetch-covers` — busca capas no libretro-thumbnails

```bash
python3 retrosync.py fetch-covers PS              # simula, mostra o que faria
python3 retrosync.py fetch-covers PS --apply       # baixa de verdade
python3 retrosync.py fetch-covers all --apply      # todos os sistemas do config.toml
```

Casamento de nome em duas etapas: exato (normalizando tags de região/rev/beta)
e, se não achar, aproximado - mas aproximado só entra no relatório final,
nunca é baixado sozinho. Pra sistemas como Arcade, onde o nome do arquivo é
um código curto de ROM (`dariusg`, `karnovr`...), o script primeiro resolve
o nome de verdade via o `.dat` oficial do FBNeo antes de tentar casar contra
o repositório de capas - resolve a maioria dos casos que fuzzy match sozinho
erraria. Esse mesmo `.dat` também alimenta a exibição no modo TV, que mostra
o nome completo do jogo em vez do código curto (`core/covers.py`
`arcade_display_name`) - só cosmético, renomear/apagar continuam operando no
nome curto de verdade.

### `fetch-covers-cloud` — busca capas a partir do catálogo completo no Drive

```bash
python3 retrosync.py fetch-covers-cloud SS              # simula
python3 retrosync.py fetch-covers-cloud SS --apply       # baixa de verdade
python3 retrosync.py fetch-covers-cloud all --apply      # todos os sistemas (exceto COVERS_EXCLUDED)
```

Mesmo casamento exato/fuzzy do `fetch-covers` acima, mas a lista de jogos
vem do catálogo completo no Google Drive (via `rclone`,
`core/heavy_roms.list_drive_items`) em vez de escanear `roms_root` local -
pra sistema onde a nuvem tem muito mais jogo do que o que já foi baixado
pro PC. `fetch-covers` sozinho não serve pra isso porque só REVISA capas
que já existem em `capas_root` - nunca descobre um sistema novo do zero
(achado em 24/08 com Saturn/Dreamcast: as pastas de capas nem existiam
ainda). Não baixa ROM nenhuma, só a capa - mesmo princípio de "capa sem
ROM correspondente não é lixo" (ver Princípios acima), estendido pro lado
cloud-only. Sistema que dá `no_match` nas duas fontes (aqui +
`fetch-covers-fallback`) fica listado sem capa mesmo - revisão manual
depois, igual todo `no_match` do projeto.

Achado no mesmo dia: o `cache/covers_registry.json` já tinha 62 entradas
de Saturn marcadas `replaced_exact` de antes do sistema entrar em
`COVERS_EXCLUDED`, mas a pasta de capas nem existia mais no disco -
`process_system_cloud` (`core/covers.py`) só confia num cache
"replaced_exact"/"replaced_fuzzy" se o `.png` ainda existir de verdade;
`no_match` continua confiável sempre.

Também funciona pra **sistema pesado** (PS2/GameCube/Wii/PSP/3DS -
PS1 fica de fora, `COVERS_EXCLUDED`), desde que o código seja passado
explícito (`"all"` continua só leve, de propósito - `list_drive_items`
pode levar ~90s por sistema pesado, não vale rodar à toa em todo "all"):

```bash
python3 retrosync.py fetch-covers-cloud PS2 --apply
```

Capa de pesado é só pra **exibição** (Biblioteca/galeria) - não afeta
`heavy-roms --send`/`--download`, que continua sob demanda igual
sempre foi.

### `fetch-covers-fallback` — segunda fonte pros que sobraram (LaunchBox Games DB)

```bash
python3 retrosync.py fetch-covers-fallback SFC              # simula
python3 retrosync.py fetch-covers-fallback all --apply       # baixa de verdade
```

Só olha os itens que o `fetch-covers` já marcou como `sem_match` no
registro - não reprocessa tudo. Usa o [LaunchBox Games
Database](https://gamesdb.launchbox-app.com/) (não precisa de conta/API
key - baixa o `Metadata.zip` público deles, ~500MB descompactado, faz um
índice filtrado e cacheia em `cache/launchbox_index.json`; só reprocessa o
XML de novo com `--rebuild-index`). Tem cobertura melhor pra hack/tradução
de fã que o libretro-thumbnails não cataloga.

Casamento exato primeiro; se não achar, tenta por PREFIXO de palavras (o
arquivo local geralmente não tem o subtítulo que o LaunchBox guarda por
extenso, ex: local "Zool" vs LaunchBox "Zool: Ninja of the 'Nth'
Dimension") - com trava de segurança pra não deixar "Contra" casar com
"Contra III" (a palavra logo após o prefixo não pode ser um número/numeral
romano sozinho).

### `convert-covers` — converte capas `.jpg` pra `.png`

```bash
python3 retrosync.py convert-covers all --apply
```

**RetroArch só exibe thumbnail em `.png`** (confirmado em 01/08/2026) -
um `.jpg` na pasta `Named_Boxarts` fica invisível no menu mesmo com o
nome certo. Usa o `convert` do ImageMagick (dependência externa aceita,
igual o `curl`). Também corrigido na fonte: `fetch-covers-fallback` e a
busca manual do modo TV agora convertem automaticamente se o arquivo de
origem (LaunchBox) vier em `.jpg`, então isso não deveria voltar a
acontecer sozinho - esse comando é só pra limpar o que já existia.

### `validate-covers` — confere se os `.png` são PNG de verdade

```bash
python3 retrosync.py validate-covers all --apply
```

Achado em 02/08/2026: 5 capas reais da coleção tinham **bytes JPEG
salvos com nome `.png`** (vieram de curadoria manual antiga, ou de
algum ponto que confiava na extensão declarada em vez do conteúdo real
- ver correção em `download_cover`/`download_selected_cover`/upload pelo
servidor, que agora sempre passam pelo `convert`, não importa a extensão).
O RetroArch não mostra erro nenhum nesse caso - só fica com o ícone
genérico de "sem capa" pra sempre, mesmo com o arquivo no lugar certo e
o nome batendo. Esse comando lê os primeiros bytes de cada `.png` (não
a extensão) e corrige no lugar via `convert` se o conteúdo real for
outra coisa. Vale rodar de vez em quando, principalmente depois de
subir capa manualmente.

### `sanitize-names` — remove caracteres que o RetroArch não aceita

```bash
python3 retrosync.py sanitize-names all --apply
```

RetroArch não aceita `&`, `:`, `*` (nem `/`, mas isso não apareceria
literalmente num nome de arquivo) - troca `&`→`and`, `:`→`-`, `*`→
(removido). Roda em capas **e** ROMs juntos (senão o nome para de
bater entre os dois lados). Nunca sobrescreve um arquivo que já existe
com o nome novo (marca como conflito e não mexe).

### `sync` — sincroniza capas PC ↔ Android

```bash
python3 retrosync.py sync covers          # simulação
python3 retrosync.py sync covers --apply  # copia de verdade
```

Só `covers` está implementado (saves/states/métricas ficam pra depois,
mesma arquitetura). Compara o mtime de cada capa dos dois lados (via
`adb shell find`) contra o manifesto do último sync
(`cache/sync_state.json`) e decide: sem mudança, copiar pra PC, copiar
pro Android, ou **conflito** (mudou dos dois lados desde a última sync -
nunca decide sozinho, lista pra revisão manual). Nunca deleta. Requer
`adb devices -l` mostrando o celular como `device` (não `offline`/
`unauthorized`); se houver mais de um device, preencha `device_serial`
em `config.toml` `[android]`.

**Testado contra o aparelho real** (S24 Ultra) em 01/08. Achado no
teste: o USB reconectou sozinho no meio da sincronização (comum,
segundo o próprio `adb.py`) e o `adb` passou a devolver "device not
found" em vez de "device offline" - frase que o retry não reconhecia.
Corrigido. Depois do fix, sync completo funcionou ponta a ponta. Numa
primeira sincronização (sem manifesto anterior) espere vários
"conflitos" só porque não há baseline pra saber quem mudou primeiro -
isso é esperado, não é bug.

### `fix-cues` — corrige referências `.cue` → `.bin`

**Ainda não implementado como comando de CLI** (o scan/auditoria de
todos os `.cue` da coleção, `parse_cue`/`scan_folder`/`fix_all`,
continua no esqueleto). O que já existe e está testado é
`core/cues.py` `rename_disc_set()` - renomeia um `.cue`/`.gdi` + os
`.bin` sidecars (inclusive multi-track) e corrige a referência `FILE
"..."` dentro do texto, usado pelo rename com cascata (a ficha do jogo no modo TV).
Nunca mexe em `.ccd`/`.img` (formato diferente, sem referência de texto
pra corrigir) nem em `.chd` (arquivo único).

### `heavy-roms` — lista/envia ROMs de consoles pesados

```bash
python3 retrosync.py heavy-roms PS2                              # lista (PC + Drive)
python3 retrosync.py heavy-roms PS2 --send "Gradius V.iso"       # envia pro celular
python3 retrosync.py heavy-roms PS2 --download "Baroque.iso"     # baixa do Drive pro PC
```

Sistemas configurados em `config.toml` `[heavy_systems]` (PS,
PS2, GameCube, Wii, PSP, 3DS - Switch fica de fora de propósito, gestão
feita por fora do PyRetro). Diferente dos sistemas em `[systems]`
(sincronizados sozinhos via Google Drive), esses ficam só no PC até
serem enviados/baixados sob demanda - `retrosync heavy-roms <CODIGO>`
mostra o que existe em `roms_root/<CODIGO>/`, no Google Drive (via
`rclone`, config `[rclone]`) e no celular (via adb, se conectado). Um
"item" é um arquivo ou uma pasta inteira; PS soma o tamanho dos
`.bin` sidecars automaticamente. Nunca sobrescreve no celular sem
`--overwrite`. Download do Drive vai primeiro pra `staging_dir`
(`~/Downloads` por padrão) e só depois é movido pra
`roms_root/<CODIGO>/` - nunca escreve direto na pasta sincronizada pelo
Google Drive Desktop.

### `heavy-catalog` — cacheia o catálogo de pesados pro `sortear`

```bash
python3 retrosync.py heavy-catalog --apply
```

Consulta o Google Drive (via `rclone`) pra cada sistema de
`[heavy_systems]` e salva a lista completa (nome, tamanho, se é pasta)
em `cache/heavy_catalog.json`. Existe porque listar isso ao vivo pode
levar até ~90s por sistema (ver `heavy-roms` acima) - inviável fazer
isso toda vez que o `sortear` roda, ainda mais sorteando "de tudo" (6
sistemas pesados = minutos de espera). Rode de novo depois que a nuvem
mudar (jogo novo baixado no Drive) pra manter o catálogo em dia; sem
rodar nunca, `sortear` funciona só com sistemas leves.

O servidor lê o mesmo arquivo em vez de consultar o Drive ao vivo; sem cache de um sistema, consulta uma vez e já o
guarda.

### `sortear` — sorteia um jogo aleatório da coleção

```bash
python3 retrosync.py sortear        # de tudo (leve local + pesado cacheado)
python3 retrosync.py sortear SFC    # só Super Nintendo
python3 retrosync.py sortear PS2    # só PlayStation 2 (a partir do catálogo)
```

Junta sistemas leves (lidos ao vivo de `roms_root/<CODE>/`) e pesados
(lidos do cache gerado por `heavy-catalog`) num pool só, cada JOGO com
peso igual - um sistema com mais jogos tem mais chance de propósito
(reflete o tamanho real da coleção). Se o sorteado for de um sistema
pesado que ainda não está no PC, avisa e sugere o `heavy-roms
<CODIGO> --download` certo pra baixar antes de jogar.

### `library-import-sheet` / `library-refresh` — biblioteca de jogos "de fora"

```bash
python3 retrosync.py library-import-sheet "Games do Bonis.csv" --apply   # planilha -> library.json
python3 retrosync.py library-refresh heroic --apply                      # cruza com Epic/GOG/Amazon
python3 retrosync.py library-refresh steam --apply                       # cruza com a Steam
python3 retrosync.py library-refresh switch --apply                      # cruza com roms_root/NSW/
python3 retrosync.py library-refresh psn --apply                         # cruza com a PSN
python3 retrosync.py library-refresh xbox --apply                        # cruza com a Xbox
```

Registro dos jogos que não são ROM - possuídos em lojas digitais
(Steam, PSN, Xbox e, via Heroic, GOG/Epic/Amazon) e o acompanhamento pessoal
(iniciado/finalizado/platinado/nota/tempo/observações) que antes vivia
numa planilha do Google Sheets. Fica em `library_root/library.json`
(`~/Games/PyRetro/Biblioteca/`). O celular mantém a própria cópia e as mudanças dos dois lados se juntam pelo diário na
nuvem ([`docs/nuvem.md`](docs/nuvem.md)).

`library-import-sheet` faz upsert por nome+plataforma a partir do CSV
exportado da planilha (Arquivo > Fazer download > CSV) - roda de novo
com um export mais recente sem duplicar. `library-refresh <fonte>` lê
os jogos possuídos e cruza pelo nome: bateu exato, só anota a fonte no
jogo que já existe; não bateu, vira registro novo (possuído, ainda sem
acompanhamento). Possíveis duplicatas por nome parecido entram só num
relatório - nunca são mescladas sozinhas, mesmo cuidado que o
`fetch-covers` já tem com fuzzy match de capa. Fontes de jogo possuído hoje:

- **`heroic`** - lê os 3 caches que o Heroic Games Launcher já mantém
  sozinho (`store_cache/{legendary,gog,nile}_library.json` -
  Epic/GOG/Amazon), zero login feito pelo PyRetro, zero rede. Caminho
  configurável em `[heroic] config_dir` no `config.toml`.
- **`steam`** - API Web oficial (`IPlayerService/GetOwnedGames`), via
  `[steam] api_key`/`steamid64` no `config.toml` (chave grátis em
  steamcommunity.com/dev/apikey). Só funciona com "Detalhes do jogo"
  público no perfil Steam - senão a API devolve biblioteca vazia sem
  erro nenhum.
- ~~Shop do Switch (Tinfoil)~~ **aposentado em 27/11/2026**: saíram o comando `switch-shop`, o `tinfoil-auth` e o botão do modo TV
  (o jogo de Switch passou a ser um card "onde jogar"; o PyRetro não distribui mais dump).
- **`switch`** (27/08) - lê `roms_root/NSW/` (cada jogo é uma pasta,
  ex: `Nine Sols [NSZ]`), removendo qualquer tag entre colchetes do
  nome (formato do dump, não é parte do nome do jogo). Na organização
  manual, cada título ou volume instalável fica diretamente em `NSW/`,
  com sua base, updates e DLCs juntos. Lotes de download com vários
  títulos/volumes devem ser separados nesse nível, sem uma pasta geral
  intermediária. Uma coletânea distribuída como um único título mantém
  sua própria pasta; seus jogos internos podem ser decompostos somente
  na Biblioteca, preservando o vínculo por `nomes_alt`. Ao reorganizar,
  conferir esses aliases e atualizar o mapa privado `cache/switch_pastas.json`,
  preservando as entradas dos jogos que estão somente na nuvem. Sem gestão de
  arquivo (send/download/rename/apagar não fazem sentido pra Switch -
  não roda via RetroArch) - só confirma posse e cruza pelo nome com o
  que a planilha já tem (nota/comentário preservados). Jogo que faz
  parte de uma coletânea sem nome exato igual ao da planilha não é
  forçado a casar - vira possível duplicata (relatório) ou registro
  novo separado, nunca mesclado às cegas.
- **`psn`/`xbox`** - implementados em `core/library.py`
  (`read_psn_library`, `read_psn_trophy_titles`, `read_xbox_library`) e
  funcionais, mas **não usados via `library-refresh`** por decisão do
  usuário (27/08) - PSN via API é impreciso (troféu mistura
  físico+digital) e Xbox não tem como separar Game Pass de comprado com
  confiança (ver `docs/changelog.md`). Essas duas entram por
  **`library-add`** (cadastro manual) em vez disso.

### `library-add` — cadastro manual (PSN/Xbox e qualquer lista avulsa)

```bash
python3 retrosync.py library-add jogos.txt --plataforma "Xbox" --fonte "xbox" --apply
```

Arquivo texto, um nome de jogo por linha (linha vazia ou `#` é
ignorada) - mesmo merge seguro de `library-refresh` (nome exato entra
como fonte a mais; parecido demais só é reportado). Existe porque PSN e
Xbox não têm fonte automatizada confiável (ver acima) - o usuário
levanta a lista real (ex: olhando a própria conta) e cadastra assim, e
repete conforme for comprando jogo novo.

### `library-fetch-covers` — capa dos jogos digitais (SteamGridDB)

```bash
python3 retrosync.py library-fetch-covers --apply
```

Busca capa (grid 600x900, estilo "alternate" - mesmo formato retrato
que Steam/Heroic usam) via [SteamGridDB](https://www.steamgriddb.com)
pra todo jogo da Biblioteca que ainda não tem `capa` - chave grátis em
`[steamgriddb] api_key` no `config.toml` (steamgriddb.com > Preferences
> API). Match exato só (nome normalizado igual ao 1º resultado da
busca) - sem match não trava nem é listado (potencialmente centenas),
só entra num contador. Salva em `library_root/capas/<id>.png` e grava
o caminho relativo em `capa`; salva o `library.json` a cada 20 jogos
processados (não só no final) - um lote de centenas demora minutos (2
chamadas de rede por jogo), sem isso um erro no meio perderia a
marcação de tudo já baixado até ali.

### `organize` — lista ROMs esperando organização

```bash
python3 retrosync.py organize
```

O "upload" de ROM nova virou a própria pasta `roms_root/0-Organizar/`
(nome configurável em `config.toml` `[pc]` `organizar_dir`, editável
nas Configurações do modo TV): joga o arquivo ali e o PyRetro identifica o sistema pela extensão.
Esse comando só **lista** o que está esperando e os sistemas candidatos
- mover é feito pelo modo TV (Mais › Organizar), porque muitas extensões são
ambíguas entre sistemas (`.iso`, `.cue`, `.chd`...) e decidir isso
direito pede uma tela com escolha manual, não um comando de linha.

### `rebuild-playlist` — monta playlist `.lpl` do RetroArch

```bash
python3 retrosync.py rebuild-playlist SS              # simula PC + Android
python3 retrosync.py rebuild-playlist SS pc --apply    # so PC
python3 retrosync.py rebuild-playlist SS android --apply # so Android
```

Lê o que existe DE VERDADE em `roms_root/<CODE>/` (PC) e/ou no celular
(via `adb find`) e monta a playlist a partir disso - não depende de
abrir o RetroArch e rodar o scan manual pela UI. Usa `[systems.<CODE>]`
do `config.toml` pro nome de exibição (`db_name`) e as extensões
reconhecidas. Cada item usa `core_path`/`core_name` `"DETECT"` (mesmo
padrão de toda playlist de sistema em disco gerada pelo próprio
RetroArch) - o núcleo certo é resolvido sozinho assim que estiver
instalado, não precisa reescrever a playlist depois de baixar o core.

Sistemas pesados (`PS2`, `GameCube`...) não sincronizam PC↔Android
sozinhos - achado em 24/08, quando Saturn e Dreamcast ainda eram
`heavy_systems` (voltaram a ser sistema leve normal logo em seguida, a
pedido do usuário - ver `docs/changelog.md`): o PC tinha "Daytona USA"
+ "Rabbit" de Saturn, o celular tinha "NiGHTS into Dreams" + "Virtua
Fighter 2" + "Virtua Racing", nenhum jogo em comum. A playlist de cada
lado reflete só o que aquele lado tem local - normal em qualquer
sistema pesado, não é bug. Rode de novo depois de mandar/tirar jogo de
um lado (`heavy-roms --send`) pra manter a playlist em dia.

### `backup-config` — snapshot datado das configs do RetroArch

```bash
python3 retrosync.py backup-config              # simula PC + Android
python3 retrosync.py backup-config pc --apply    # so PC
python3 retrosync.py backup-config --apply       # os dois
```

Copia `retroarch.cfg` + `config/` (shaders/opções/remaps por core) +
`playlists/` (incluindo `builtin/` e `logs/`) pro PC e/ou celular (via
`adb pull`) pra dentro de `Backups/retroarch_<pc|android>_<data>/` -
mesma pasta/convenção que já vinha sendo feita na mão. Cada rodada cria
uma pasta **nova** com a data de hoje, nunca sobrescreve um snapshot
anterior. Não inclui `cores/` (redownloadável, ver `docs/roadmap.md`)
nem saves/states/thumbnails (já têm sync próprio - `core/pc_backup.py`,
`core/sync.py`). No Android, `retroarch.cfg` mora numa pasta privada do
app diferente de `config/`/`playlists/` (que ficam em
`/storage/emulated/0/RetroArch/`, pública) - só é acessível via `adb`
porque o arquivo em si é `0666` (confirmado com `adb shell stat` em
24/08).

### `emu-sync`, `wishlist-sync` e `fill-generos`

```bash
python3 retrosync.py emu-sync [fonte|all] [--apply]                      # saves de emulador PC <-> Drive <-> celular
python3 retrosync.py wishlist-sync steam [--apply]                       # lista de desejos da Steam (API pública)
python3 retrosync.py wishlist-sync psn --arquivo lista.txt [--apply]     # PSN/Xbox: um nome por linha, só acrescenta
python3 retrosync.py fill-generos [roms|biblioteca|all] [--apply]        # completa o gênero que falta
```

Como os outros, sem `--apply` só mostram o que fariam. `emu-sync` leva o
arquivo mais recente para os outros lados (memory cards e estados do
PS2; as fontes estão em `core/emu_sync.py`).
`wishlist-sync steam` faz o mesmo que o 🔄 Steam do modo TV, mas cria o
card cru: o 🔄 seguinte o completa pelo IGDB. `fill-generos`
só preenche gênero vazio, nunca troca o que já existe.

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
├── core/                 # regras, sem interface (cada módulo explica a si mesmo no topo)
├── gui/
│   ├── server.py         # servidor HTTP local (stdlib)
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
| Biblioteca e regras | `library`, `onde_roda`, `onde_igdb`, `mesmo_jogo`, `edicoes`, `colecao`, `fusao`, `filtro`, `sistemas`, `consoles`, `sortear`, `adicionar`, `igdb`, `generos`, `estatisticas`, `library_activity`, `playtime`, `recent` |
| Nuvem e diário | `cloud`, `cloud_sync`, `cloud_saves`, `cloud_snapshots`, `cloud_covers`, `cloud_catalog`, `library_journal`, `journal_rules`, `file_lock` |
| ROMs e armazenamento | `heavy_roms`, `organize`, `rom_bundles`, `rom_rename`, `rename_links`, `removal`, `sanitize`, `cues`, `arcade`, `playlist`, `storage`, `switch_upload`, `mobile_roms` |
| Saves | `save_paths`, `save_layout`, `emu_saves`, `emu_sync`, `memcard`, `serials`, `game_save_ids`, `tv_saves`, `saves_painel` |
| Capas e mídia | `covers`, `launchbox`, `screenscraper`, `logos`, `capas_emuladores`, `texturas`, `mobile_textures`, `tv_media` |
| Modo TV e jogar | `tv`, `tv_home`, `tv_apps`, `catalog_cache`, `play`, `pc_games`, `game_actions`, `recomp`, `desktop_env`, `firstrun`, `diagnostics` |
| Celular | `adb`, `sync` (só capas), `config_backup` |

Documentos ativos: [roadmap](docs/roadmap.md), [changelog](docs/changelog.md), [modo TV](docs/modo-tv.md),
[nuvem](docs/nuvem.md), [armazenamento](docs/armazenamento.md), [gráficos dos emuladores](docs/emuladores-graficos.md),
[fontes de capas](docs/fontes_de_capas.md) e [editor de memory card](docs/memory_card_editor.md). Planos encerrados,
roadmap antigo e o changelog até outubro: [`docs/historico/`](docs/historico/README.md).

O mapa do acervo de Nintendo Switch por título-base e o plano de
reorganização daquela pasta **não ficam no repositório**: são inventário
de acervo pessoal, e vivem só na máquina.
