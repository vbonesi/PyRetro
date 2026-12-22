# Plano — integração com o RecompLauncher (08/12/2026)

Origem: o Victor instalou o RecompLauncher (0.95.0-beta.1, AppImage, Tauri) no PC e no celular e pediu uma integração
com o PyRetro. Opus planejou; o Sonnet executa. Itens marcados **P** (pesado), **L** (leve) e **V** (Victor).

**Quando:** o ciclo 0.9 congelou recursos (`docs/historico/plano-0.9-2026-12-07.md`), então este plano entra em
"Depois do 1.0". Só o RL0 (investigação, sem código de produto) e o V0 podem correr antes, se o Victor quiser.

## O que o RecompLauncher é

Catálogo e instalador de ports nativos de PC feitos por fãs (recompilações e decompilações de N64, PS1, PS2, Xbox,
Switch, GBA, SNES…). Baixa as releases do GitHub com SHA-256 conferido, instala, atualiza e abre; os jogos de
Windows rodam pelo Proton. Os ports **precisam da cópia do jogo** (ROM/ISO) do próprio usuário.

Achados na máquina (08/12):

- Dados em `~/.local/share/com.recomplauncher.app/`. `library.json` (formato 4) tem `installed` (vazio hoje),
  `settings.library_dir` (`~/Games/Recomp Library`) e `settings.rom_dirs`, que **já apontam para as ROMs do PyRetro**
  (`~/Games/PyRetro/ROMs` e subpastas). Ele só enxerga as ROMs baixadas no PC, não as que estão só no Drive.
- `cache/pc-catalog.json`: 2.472 ports (`apps`), cada um com `id`, `name`, `origin` (sistema de origem), `systems`
  (windows/linux/macos/android), `repo`, `stars`, `needs` e `about.igdb` (2.248 com ID do IGDB).
- Esquema de link `recomplauncher://` registrado no `.desktop`; os comandos que ele aceita **ainda não são conhecidos**.
- Cruzamento com a biblioteca: 269 cartões têm port no catálogo, 146 pelo ID do IGDB (certos) e 123 só pelo nome
  (há erros). 174 têm port com Linux. O catálogo repete jogos (o Bloodborne tem 10 entradas).

## Regras

- **Uma marca só.** O PyRetro já tem a marca `port` (booleano em `tracking`, commit `9505371`): selo "Port" no
  card, botão "Marcar port"/"Tem port" na ficha do modo TV e do Android (0.42.0), lida por `core/sistemas.eh_port`.
  Este plano **reaproveita** essa marca, o selo e o botão; não cria outro selo.
- O detalhe do port de fã fica num campo à parte, `port_recomp` (`{id, nome, linux, android}`), gravado só quando o
  Victor confirma o casamento. Por ser campo do cartão, chega ao celular pelo diário da Biblioteca.
- **A marca não tira a ROM** (regra que já vale para `port`), e aqui a ROM é o que faz o port rodar. Nada deste
  plano leva ROM, save ou cartão à lixeira.
- O PyRetro **lê** os arquivos do RecompLauncher; nunca escreve neles. Sem rede extra: usa o catálogo que o
  RecompLauncher já baixou. Sem o app instalado, tudo some sem erro.
- Nada grava no banco sozinho: sugestões passam pelo Victor.
- Casamento confiável só pelo ID do IGDB; por nome vira "dúvida".

## Itens

**V0 (V) — usar o RecompLauncher**
- O que fazer: instalar pelo app dois ports com Linux de jogos que você tem (sugestão: Star Fox 64 Recompiled e
  Dino Crisis Recompiled), jogar um pouco e decidir se mantém o envio de estatísticas e o Discord ligados.
- No celular: instalar pelo RecompLauncher um port retrô com Android (sugestão: Golden Sun ou Minish Cap).
- Pronto quando: os três abrem com o controle.

**RL0 (L) — investigação, sem código de produto**
- O que fazer: depois do V0, descobrir os comandos do `recomplauncher://` (abrir jogo, abrir a página de um port),
  o formato de `installed` com jogos instalados (caminho do executável, versão), como cada port acha a ROM e onde
  grava saves. Conferir o modo TV dele (`start_in_tv`) e se aceita argumento de linha de comando. No celular, o
  nome do pacote do port instalado no V0 (`adb shell pm list packages`, antes e depois) e como ele pede a ROM.
- Pronto quando: seção "Achados do RL0" neste documento, com exemplos sem dado pessoal.

**RL1 (L) — catálogo de ports no PyRetro**
- O que fazer: `core/recomp.py` lê `pc-catalog.json` e `library.json` do RecompLauncher (só leitura), casa por
  `about.igdb` com o `igdb_id` dos cartões e escolhe um port por jogo (Android primeiro desde 08/12, depois Linux e estrelas).
  Devolve a lista de propostas (cartão, port, se o cartão já tem `port`/`port_recomp`) para o RL2 e, nos cartões já
  confirmados, se o port está instalado. Não grava nada. Testes com catálogo sintético.
- Pronto quando: os testes passam e as propostas batem com os casamentos certos, sem rede e sem o app instalado.

**RL2 (L) — revisar as marcas de port**
- O que fazer: página em Mais › Ferramentas, "Ports do RecompLauncher": propostas pelo IGDB (um a um ou em lote) e
  as por nome numa seção "dúvidas". Confirmar liga `port: true` e grava `port_recomp` pelas rotas que já existem
  (`/api/library/edit`/`track`); recusar guarda a recusa para não propor de novo. O selo e o botão continuam os de
  hoje; a ficha só ganha uma linha com o nome do port de fã. Não muda o cartão em que o jogo cai.
- Pronto quando: marcar e desmarcar funciona pelo controle e a lista bate com o RL1.

**RL3 (P) — jogar o port pela ficha**
- O que fazer: com o port instalado, a ficha mostra "Jogar o port" ao lado de "Jogar". Antes de abrir, o PyRetro
  garante que a ROM está no PC (baixa do Drive como já faz), abre pelo jeito descoberto no RL0 (executável ou link),
  com tela cheia, foco do controle e tempo de jogo registrado. Sem o port instalado, o botão vira
  "Instalar no RecompLauncher" e abre a página do port no app.
- Pronto quando: Star Fox 64 abre pelo modo TV com o Nova 2 Lite, volta ao PyRetro ao fechar e o tempo aparece.

**RL4 (L) — RecompLauncher nos apps**
- O que fazer: entrada em `APPIMAGES` de `core/tv_apps.py` (`AppImages/recomplauncher*.appimage`), com o argumento de
  modo TV se o RL0 achar um. No setup-linux-bonesi, linha em `docs/PENDENTE-CONSOLIDAR.md` para o AppImage e os
  `.desktop` instalados à mão.
- Pronto quando: aparece em Mais › Apps e abre pelo controle.

### Celular (Android)

Dá certo, mas de forma mais simples que no PC. Achados de 08/12 (adb, app 0.95.0-beta.1, pacote
`com.recomplauncher.app`):

- **Sem link para dentro do app.** No Android ele só declara a tela inicial (`MAIN`), sem `recomplauncher://`.
  O PyRetro consegue abrir o RecompLauncher, mas não direto na página de um port.
- **Dados privados.** O catálogo e a lista de instalados ficam na área privada do app; o PyRetro do celular não lê.
  A informação vem do PC: `port` e `port_recomp` (RL2) chegam ao celular pelo diário da Biblioteca, com o sinal
  `android` de cada port.
- **Cada port vira um APK próprio** (ex.: `Dusklight-*-android-arm64.apk`). Instalado, o PyRetro pode abri-lo pelo
  nome do pacote, que o catálogo não traz: o RL0 descobre instalando um port.
- **Poucos casamentos úteis.** 383 ports têm Android; nos cartões do Victor, 31 casam pelo IGDB, quase todos de
  Switch, PS2 ou PSP, cujas ROMs saíram do Drive e não chegam ao celular. Os retrô que interessam (Golden Sun, Minish
  Cap, Mother 3, Mario Kart Super Circuit, Super Mario All-Stars, Secret of Evermore, Harvest Moon…) casam só pelo
  nome: cerca de 18, a revisar no RL2.
- **A ROM** o próprio port pede pelo seletor de arquivos do Android. O PyRetro garante que ela está baixada e mostra
  onde fica.

**RL5 (L) — selo e lista no Android**
- O que fazer: o selo e o botão de port já existem no Android (`GameScreen.kt`, `LibraryStore.setPort`). A ficha
  ganha a linha do `port_recomp` e, quando ele tem `android`, o aviso "Tem versão para o celular". Filtro ou lista
  "Tem port no celular" em Mais.
- Pronto quando: selos visíveis na ficha e APK compilado e instalado.

**RL6 (L) — abrir pelo celular**
- O que fazer: "Jogar o port" abre o APK do port pelo pacote (descoberto no RL0) quando instalado; senão,
  "Instalar no RecompLauncher" abre o app dele (pacote `com.recomplauncher.app`), e o PyRetro avisa o nome do port a
  procurar. Antes, baixa a ROM retrô se faltar e mostra a pasta. Declarar os pacotes em `<queries>` no manifesto
  (visibilidade de pacotes do Android 11+), sem pedir `QUERY_ALL_PACKAGES`.
- Pronto quando: um port retrô (sugestão: Golden Sun ou Minish Cap) abre pelo PyRetro com o G8 e volta ao app ao
  fechar; varredura com controle por adb conferindo o foco a cada tecla.
- V antes: o Victor instala um port Android pelo RecompLauncher do celular (parte do V0).

**L1 (L) — docs**
- README, changelog e roadmap.

## Achados do RL0 (08/12/2026, sem ports instalados)

O V0 ainda não foi feito (nenhum port instalado no PC nem no celular). O Victor liberou o código antes do 1.0 mesmo
assim; o que depende de port instalado ficou marcado como "a conferir no V0". Investigação feita só lendo o AppImage
extraído (strings do binário Tauri) e os arquivos de dados, sem abrir o app.

- **Linha de comando:** o app aceita `--play <id do port>` (é o que o atalho "Add to Steam" grava:
  `exec <appimage> --play "$@"`). É instância única (`tauri-plugin-single-instance`): com o app aberto, o argumento
  vai para a janela que já existe. `--bigpicture` aparece junto do nome do executável e deve ser o modo TV
  (a conferir no V0). O RL3 abre o port por `recomplauncher.appimage --play <id>`: o próprio RecompLauncher acha o
  executável, a ROM (pelas `rom_dirs`) e o Proton, e conta o tempo.
- **Link `recomplauncher://`:** registrado (`tauri-plugin-deep-link`), mas as rotas ficam no front-end compactado e não
  apareceram. Sem rota conhecida para a página de um port, o "Instalar no RecompLauncher" abre o app e o PyRetro mostra
  o nome do port a procurar (igual ao celular).
- **`installed` em `library.json`:** dicionário (vazio hoje), chaveado pelo id do port. Campos vistos no binário:
  `exe`, `phase`, `installed_at`, `updated_at`, `played_secs`, `last_played`, `pinned`, `files_in_place`,
  `setup_inputs`, `auto_update`. O PyRetro só considera "instalado" quem tem a chave em `installed`; o formato exato
  dos valores fica a conferir no V0.
- **ROM:** o port acha a ROM pelas `rom_dirs` (já apontam para `~/Games/PyRetro/ROMs/<sistema>`) e guarda a escolha em
  `roms` (`path`, `system`, `title`, `size`). Por isso o PyRetro só precisa garantir que a ROM está baixada no PC.
- **Saves:** há `save_place`/`save_override` e nuvem própria (`cloud_all`); os ports gravam na pasta deles. O PyRetro
  não mexe nesses saves.
- **Modo TV:** `settings.start_in_tv` (falso hoje), `tv_size`, `tv_monitor`.
- **Celular:** o catálogo do PC já traz `android_package` (382 ports; ex.: Minish Cap Recomp =
  `com.mstan.minishcaprecomp`), além de `android_version` e `android_abis`. Não é preciso descobrir o pacote no
  aparelho: o PC manda o pacote pelo campo `recomp` do cartão.
- **Repetidos:** `replaced` mapeia ids antigos para o atual (ex.: `mariokart64recomp-2` → `mariokart64recomp`); o RL1
  ignora os ids substituídos.
