# Plano — integração com o RecompLauncher (08/12/2026)

Origem: o Victor instalou o RecompLauncher (0.95.0-beta.1, AppImage, Tauri) no PC e no celular e pediu uma integração
com o PyRetro. Opus planejou; o Sonnet executa. Itens marcados **P** (pesado), **L** (leve) e **V** (Victor).

**Quando:** o ciclo 0.9 congelou recursos (`docs/plano-0.9-2026-12-07.md`), então este plano entra em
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

- **Port de recompilação não substitui a ROM.** Diferente dos ports de Switch/PS4 (`port` = "tem versão moderna"),
  aqui a ROM é o que faz o port rodar. Nada deste plano leva ROM, save ou cartão à lixeira.
- O PyRetro **lê** os arquivos do RecompLauncher; nunca escreve neles. Sem rede extra: usa o catálogo que o
  RecompLauncher já baixou. Sem o app instalado, tudo some sem erro.
- Nada grava no banco sozinho: sugestões passam pelo Victor.
- Casamento confiável só pelo ID do IGDB; por nome vira "dúvida".

## Itens

**V0 (V) — usar o RecompLauncher**
- O que fazer: instalar pelo app dois ports com Linux de jogos que você tem (sugestão: Star Fox 64 Recompiled e
  Dino Crisis Recompiled), jogar um pouco e decidir se mantém o envio de estatísticas e o Discord ligados.
- Pronto quando: os dois abrem com o controle.

**RL0 (L) — investigação, sem código de produto**
- O que fazer: depois do V0, descobrir os comandos do `recomplauncher://` (abrir jogo, abrir a página de um port),
  o formato de `installed` com jogos instalados (caminho do executável, versão), como cada port acha a ROM e onde
  grava saves. Conferir o modo TV dele (`start_in_tv`) e se aceita argumento de linha de comando.
- Pronto quando: seção "Achados do RL0" neste documento, com exemplos sem dado pessoal.

**RL1 (L) — catálogo de ports no PyRetro**
- O que fazer: `core/recomp.py` lê `pc-catalog.json` e `library.json` do RecompLauncher (só leitura), casa por
  `about.igdb` com o `igdb_id` dos cartões e escolhe um port por jogo (Linux primeiro, depois mais estrelas).
  Expõe por cartão `recomp: {id, nome, linux, instalado}` na API do modo TV. Testes com catálogo sintético.
- Pronto quando: os testes passam e a API mostra os casamentos certos, sem rede e sem o app instalado.

**RL2 (L) — revisar as marcas de port**
- O que fazer: página em Mais › Ferramentas, "Ports do RecompLauncher": casamentos pelo IGDB para marcar `port`
  (um a um ou em lote) e os por nome numa seção "dúvidas". A ficha ganha o selo "Port PC" quando há casamento.
  Não muda o cartão em que o jogo cai.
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

**RL5 (L) — celular**
- O que fazer: o selo "Port PC" chega ao Android pelo campo do cartão (sem abrir nada no celular). Integração com o
  RecompLauncher do Android fica para depois de o Victor usar.
- Pronto quando: selo visível na ficha do Android e APK compilado.

**L1 (L) — docs**
- README, changelog e roadmap.
