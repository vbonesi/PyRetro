# Plano — ciclo 0.9 até o 1.0 (07/12/2026)

**Encerrado em 22/12/2026:** o Victor decidiu fechar o 1.0 sem esperar a semana de uso (V1). O que sobrou segue para o 1.1.

Combinado com o Victor em 07/12: o 1.0 não depende de recurso novo, depende de o PyRetro deixar de precisar
de conserto. A partir daqui **os recursos ficam congelados**: depois da navegação por sistemas
(`docs/plano-sistemas-2026-12-07.md`), só entra o que está abaixo e o que os testes de uso levantarem.
Opus planejou e o Sonnet executa. Itens marcados **P** (pesado), **L** (leve) e **V** (Victor).

**Critério do 1.0:** uma semana de uso normal (TV do PC, PC e celular) sem nenhum atrito novo no
registro e sem o Victor abrir terminal ou chamar o Claude para jogar.
Ficam para o 1.1 o "onde parei" mais rico (estado com captura, RetroAchievements) e a instalação do zero.

## Corte para o 1.0 (22/12/2026)

O Victor vem usando sem atrito e o corte abaixo vale no lugar das fases A–C onde divergir.

| Item | No 1.0 | Fica para o 1.1 |
|---|---|---|
| A0 | registro no celular (0.50.0) e no PC (`Logs/falhas.log` e Diagnóstico): feito | publicar na nuvem |
| B1 | conferência rápida, no uso, dos sistemas que ele joga | auditoria por sistema e tempos |
| B2 | envio que insiste até conseguir (feito e visto num jogo real); conflito e restauração testados com cópias | tela única e fixar versão |
| B3 | não entra | identificação por hash, selos e Mais › Saúde |
| C1 e V1 | ficam: uma semana sem atrito a partir da 0.50.1, depois documentação, Android 1.0.0 e tag `v1.0` | |

## Fase A — teste pesado (começa já, em paralelo)

**V0 (V) — registro de atritos**
- O que fazer: o Victor usa tudo à vontade e anota cada atrito numa linha: tela, o que fez, o que esperava e o que aconteceu (foto se der).
- Onde anotar: na página PyRetro do Notion, seção "Atritos 0.9", ou mandando direto na conversa.
- O que acontece depois: cada atrito vira um item **A<n>**, corrigido nesta ordem: perda de dado > não abre o jogo > navegação > visual.

**A0 (L) — registro automático de falhas**
- O que fazer: o `pyretro-gui` e o app Android passam a gravar cada erro de lançamento, sincronização ou job (hoje só aparece na tela) num registro rotativo. Sai em `~/Games/PyRetro/Logs/` no PC e em `files/logs` no celular, publicado na nuvem.
- Onde ver: Mais › Diagnóstico mostra as últimas 50 falhas.
- Pronto quando: um erro forçado em cada caminho (abrir, sync, download) aparece no Diagnóstico das duas pontas.

## Fase B — os três pilares

**B1 (P) — abrir e jogar sem pensar**
- O que fazer: auditoria do fluxo A → jogando → Home → de volta, sistema por sistema e nas três telas (TV, PC e celular), medindo o tempo e anotando falhas. Corrigir o que aparecer, com foco em:
  - janela que fica na frente do jogo;
  - jogo que abre fora da tela cheia;
  - save que não carrega;
  - segurar o Guide para fechar o jogo;
  - retomar o último jogo pelo Início.
- Onde fica: o resultado vai numa tabela em `docs/auditoria-jogar-0.9.md`, que entra no Git sem endereço local.
- Pronto quando: todos os sistemas abrem em menos de 10 s, em tela cheia e com o save certo, nas três telas.

**B2 (P) — saves sem vigiar**
- O que fazer: uma tela única de saves (Mais › Saves) com a situação de cada jogo: último save no PC, no celular e na nuvem, qual é o mais novo, conflito e um botão para resolver. Também histórico de versões, com restaurar uma versão anterior em um toque (usa `cloud_snapshots`). Junta o que hoje está espalhado:
  - RetroArch por sistema;
  - PS2 com cartão;
  - PSP;
  - jogos de PC sem save, que ficam marcados como "fora do PyRetro".
- Pronto quando:
  - um conflito provocado (jogar no PC e no celular sem sincronizar) aparece e se resolve pela tela;
  - restaurar uma versão anterior funciona;
  - nenhum save real é tocado no teste (usar cópias).

**B3 (P) — saúde do acervo automática** (item 1 do `plano-evolucao-2026-11-08.md`)
- O que fazer:
  - identificar as ROMs por hash (DATs No-Intro e Redump, `core/serials.py` como base);
  - avisar o que está corrompido ou desconhecido, duplicado, sem card, com card sem ROM, sem capa, ou com BIOS faltando;
  - mostrar um selo verde, amarelo ou vermelho por cartão de sistema (na tela Sistemas) e uma página Mais › Saúde com a lista e as ações sugeridas, sem nada automático que apague.
- Pronto quando: a varredura roda sozinha depois de cada sincronização do catálogo, e os casos conhecidos (ROM órfã, card sem ROM) aparecem.

## Fase C — fechamento

**C1 (L) — documentação de uso**
- O que fazer: `README` com o que o PyRetro faz e o mapa das telas, e o `docs/changelog.md` com a entrada do 1.0.
- Antes do push: revisão de vazamento, porque o repositório é público.

**V1 (V) — semana sem atrito**
- O que fazer: com A0, B1, B2 e B3 feitos, o Victor usa por uma semana.
- O que acontece depois: se não houver atrito novo, o Android vira 1.0.0 e o PC ganha a tag `v1.0`.

## Ordem e paralelismo

- V0 e A0 começam já, ao fim da navegação por sistemas.
- B1 vem primeiro, porque costuma revelar problemas de saves.
- B2 e B3 podem correr em paralelo, porque B2 mexe em saves e B3 mexe em catálogo e ROMs. Só um escritor por arquivo: as telas de Ferramentas do modo TV (antes `tools-pages.js`, hoje dividido em `gui/static/tv/tools-add.js`, `tools-library.js`, `tools-saves.js` e `tools-system.js`) e `ToolScreens.kt` são comuns, então quem chegar depois rebaseia.
- Os atritos A<n> entram entre os itens, nunca acumulam mais de uma semana.

## Regras

- Nada de recurso fora desta lista: pedidos novos vão para "Depois do 1.0" no Notion.
- Commits pequenos, testes Python, JS e JVM a cada item; **push só quando o Victor pedir**.
- Não ler `library.json` nem `config.toml` (usar `load_library`, `load_config` e a API); saves reais só com cópia antes.
- Não reiniciar o `pyretro-gui` com o modo TV aberto; celular: conferir o foco a cada tecla.
- Ao fim de cada item: changelog e `CLAUDE.md`.
