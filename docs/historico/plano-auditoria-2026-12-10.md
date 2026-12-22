# Plano de correções da auditoria geral — 10/12/2026

Auditoria geral de 09–10/12 (9 sessões só leitura: base de dados, Python, Android, modo TV, eficiência,
testes/docs). Os relatórios completos são privados, fora do Git (pasta de Auditorias, `PyRetro-geral-2026-12-09/`);
os códigos abaixo (1.1, A1, S1, B1, G1…) são os de cada relatório.

Regras da execução: uma sessão por vez no repositório; commits pequenos em português, **sem push**; Android só
compilado (celular desconectado); `pyretro-gui` só reinicia com o modo TV fechado; **dados da base não são
alterados** — as correções de dados viram lista para o Victor (lote D).

## E1 — Python: integridade dos dados (Sonnet) — relatório `codigo-python.md`

- 1.8 `unificar` concatena `tempo` como texto; somar como duração (e listar cards já afetados, sem corrigir).
- 1.1 `juntar`/`fundir` perdem `_play_sessions`, `favorite`, `joguei_em`, `ids_antigos`, `port`/`port_recomp`;
  recusar absorver card com `edicoes`/`tipo_card`.
- 1.2/1.9 recalcular `jogar` (`aplicar_regra`) e somar sessões ao fundir.
- 1.16 `merge_owned` ignorar "™/®"; 1.10 `/api/library/track` não aceitar plataforma/fonte livres do cliente.
- 1.4/1.5 falha do gancho do diário e segmento ilegível: registrar e tentar de novo, nunca pular calado.
- 1.12 manifesto de saves ilegível não pode virar vazio e ser sobrescrito.
- 2.1 checar `Host` (DNS rebinding); 3.2 exceções sem log.
- Fonte perdida ao absorver card em coleção (E12 de `db-estrutura.md`); wishlist recriando card unificado (E1).
- Teste para cada correção.

## E2 — Python: eficiência, testes e repositório (Sonnet) — `eficiencia.md`, `testes-docs-saude.md`

- G1: `git rm` do `.gddoc` com e-mail; ignorar `*.gddoc *.gdsheet *.gdslides` (segue no histórico: decisão V).
- S1 memoizar nomes de arcade; S2/3.1 servir capa sem carregar a Biblioteca; S6/S7 cache do catálogo, gzip,
  `Cache-Control`; S8 cache de `appdetails` da Steam por appid; S5 DAT relido a cada 5 min.
- T1–T3 isolamento dos testes (um pode disparar sync real); `serve_forever(0.02)` nos testes.
- D1–D3 README e roadmap desatualizados.

## E3 — Android (Sonnet; compilar, não instalar) — `codigo-android.md`, `eficiencia.md`

- A1 `DownloadService.follow` nunca chamado; A2 ficha "Na fila" não observa a fila + corrida do `running`.
- A3 girar durante ação longa derruba o app; A4 estado perdido ao girar.
- A11 "Só deste celular" não libera espaço; A12 modo caminho quebra saves/texturas de PSP; A13 playlist.
- C1–C3 foco caindo em "Sistemas"; B5 gravações na thread principal e erros engolidos.
- Eficiência A1–A3 (favoritar/port fora da UI, prioridade da pré-busca).
- Versão nova (minor), testes JVM.

## E4 — Modo TV (Sonnet) — `modo-tv-js-e-design.md`

- B1 ficha espremida aberta pela grade; B2 "▶ Jogar" em coleção/edições; B3/A3 B fecha o que está por cima;
  B16/B18 foco inicial na ação principal; A1 LT/RT preso; A4/A9 contagens que não batem; F2–F4.

## Pesados, depois (P/V)

- 4.1/4.3 dividir `gui/server.py` com travas declaradas por rota; regra única de fusão.
- A5 Android: uma conexão SQLite só para o diário; A3+A4 (eficiência) Biblioteca lida uma vez por recarga.
- S4 state do diário por registro e compactação.
- 1.17 diário e `library.json` dentro da pasta do Insync (V); A8 build `release` (V).
- B19 "Continuar", B5 filtro navegável, B20 ficha de TV em duas colunas.

## D — Dados (Victor decide)

Correções jogo a jogo (nomes, plataformas, datas, sinopses e capas de outro jogo, duplicatas, ROMs sem card,
desejos da Steam que a loja não vende) estão nos relatórios `db-*.md`, com seção "Dúvidas para o Victor".
Aplicar só depois do OK dele, pelo código do projeto, com backup antes.
