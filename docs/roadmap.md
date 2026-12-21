# Roadmap

Estado atual e próximos passos do PyRetro. Histórico detalhado (bugs
achados, testes, o raciocínio por trás de cada decisão) fica em
[`docs/changelog.md`](changelog.md) - este arquivo é só "o que está
pronto" (resumo) e "o que vem a seguir". Atualizado em 21/12/2026.

## Parecer técnico — 21/12/2026

Revisão do projeto inteiro (código, testes, docs e boas práticas) com nove recomendações em ordem de ganho por esforço.
As três primeiras entraram no PR de 21/12; as outras ficam aqui até alguém pegá-las.

- [x] **L — 1. CI no GitHub Actions** (21/12). `.github/workflows/testes.yml` roda a suíte Python no 3.11 e no 3.13, com o
  `7z` instalado, a cada push e pull request (a guarda de privacidade junto) e o `ruff check .` com as regras F. Para começar
  verde, saíram os imports, variáveis e f-strings sem uso que o ruff apontava.
- [x] **L — 2. `7z` como dependência declarada** (21/12). Sem ele, Organizar mostra "precisa do 7z" e não move nada; o
  Diagnóstico confere o `7z`; os testes que abrem compactados são pulados com o motivo. README lista `7z`, `ffprobe` e
  ImageMagick em Requisitos.
- [ ] **L — 3. Registro de falhas no Android (A0).** 1ª parte feita em 21/12 (Android 0.50.0, code 122, não compilada nem
  instalada): `Falhas.kt` grava no logcat e em `files/logs/falhas.log` e a Situação mostra as 50 mais recentes. Falta:
  compilar e instalar a 0.50.0 e forçar um erro de abrir, de download e de sync para conferir; publicar o registro na nuvem;
  o lado do PC (`pyretro-gui`, com o Diagnóstico do modo TV); revisar os `runCatching` que ainda descartam o erro (cerca de 75
  dos 158 no parecer; os de download, saves e remoção já registram).
- [ ] **L — 4. Enxugar a documentação.** Roadmap só com o estado atual (o resto vai para o changelog), planos concluídos em
  `docs/arquivo/` e um CLAUDE.md curto (regras, mapa do código, comandos, armadilhas), com o diário de sessões em outro
  arquivo. Junta com "Documentação enxuta", abaixo.
- [ ] **L — 5. Formatador só nos arquivos mexidos.** `ruff format` no Python e ktlint no Kotlin, com limite de linha (651
  linhas Python passam de 120 colunas e 787 Kotlin de 160). Nada de reformatar tudo de uma vez.
- [ ] **P — 6. Dividir `gui/server.py` (2.085 linhas) e `retrosync.py` (1.201).** É o item 4.1 do plano de auditoria; seguir
  `core/biblioteca/` e `gui/rotas/`. Depois do 1.0.
- [ ] **L — 7. `pyproject.toml`.** `pip install .` falha (layout plano com vários pacotes) e a versão e a descrição são de
  0.1.0. Listar os pacotes e alinhar versão e descrição, ou tirar o script e dizer que roda direto do checkout.
- [ ] **L — 8. Pequenas brechas de privacidade.** `tests/test_public_docs.py` passar a recusar caminhos com a pasta do
  usuário; avaliar uma pasta ou conta dedicada para o escopo `drive` do token do celular (`GoogleDrive.kt`). A ACL do
  Tailscale para a porta 8443 fica opcional enquanto o tailnet só tiver aparelhos do Victor.
- [ ] **M — 9. Build de release do Android para o 1.0** (item A8): R8 ligado e chave própria guardada fora do Git.

## Estado em 10/12/2026

- **Plano ativo:** [ciclo 0.9 até o 1.0](plano-0.9-2026-12-07.md) (07/12). Recursos congelados: o 1.0 depende de uma semana
  de uso sem atrito, não de recurso novo. Faltam o registro de falhas (A0), abrir e jogar (B1), saves sem vigiar (B2),
  saúde do acervo (B3) e o uso do Victor (V0/V1).
- **Em execução:** correções da auditoria geral de 09–10/12 ([plano](plano-auditoria-2026-12-10.md)).
- **Feito desde 09/11:** navegação nova (17/11), lista única "onde jogar" (27/11), navegação por sistemas (07/12) e
  integração com o RecompLauncher (08/12).
- Android **0.49.3 (code 121)**, instalada em 21/12 (a 0.50.0, com o registro de falhas, ainda não foi compilada); Biblioteca, saves e capas pela nuvem própria ([`nuvem.md`](nuvem.md)). PC com o acervo em
  `~/Games/PyRetro` ([`armazenamento.md`](armazenamento.md)).

As seções abaixo são mais antigas: onde dizem "pendente" e contradizem o que está acima, vale o que está acima.

## Integração com o RecompLauncher — 08/12/2026

Plano em `docs/plano-recomplauncher-2026-12-08.md`. RL0–RL6 com código feito (o Victor liberou antes do 1.0); falta o
V0 (instalar e jogar ports pelo RecompLauncher) e, depois dele, o teste do RL3 com o Star Fox 64 e o Nova 2 Lite, o do
RL6 com Golden Sun ou Minish Cap e o G8, e a varredura com controle no Android 0.44.0. O Victor confirma os ports em
Ferramentas › Ports do RecompLauncher.

## PyRetro Shop para o Switch — 11/11/2026

**Aposentado em 27/11/2026** (F6 do `docs/plano-lista-unica-2026-11-27.md`): saíram `core/switch_shop.py`, `core/tinfoil_auth.py`, o comando
`switch-shop`, o `tinfoil-auth` e o botão do modo TV. O `shop.json` do Drive saiu no F5 (28/11); o Victor tira do SD o
`credentials.json`/`gdrive.token` e a fonte gdrive do Tinfoil. Plano antigo em `docs/plano-switch-shop.md` (histórico).

## Estado em 09/11/2026 (histórico)

- Android **0.25.4 (code 46)**. Biblioteca local em SQLite com diário convergente entre PC e
  Android, catálogo direto do Drive, capas sob demanda com cache permanente e saves pelo
  protocolo v2 ([`nuvem.md`](nuvem.md)). Foco do controle por geometria: testado com eventos
  simulados, falta o G8 físico.
- PC: acervo em `~/Games/PyRetro`, só com os jogos em andamento ([`armazenamento.md`](armazenamento.md)).
  A nuvem é direta, por rclone, e o Insync não transporta mais ROMs, BIOS, saves, capas,
  Biblioteca nem backups. O modo TV é a janela nativa (PyQt6/QtWebEngine), aberta pelo
  Guide/PS/Home; o Bigscreen foi aposentado. O controle principal é o GameSir Nova 2 Lite. O
  PS1 roda no RetroArch/SwanStation, e o DuckStation saiu do PC.
- Testes em 09/11: **477 Python, 58 JS e 108 JVM**, todos verdes; lint com 0 erros e 122 avisos.
  AUD28-01 a 04 fechados e conferidos de novo no código atual (auditoria pessoal de 09/11).
- **Plano de evolução de 08/11/2026** ([`plano-evolucao-2026-11-08.md`](plano-evolucao-2026-11-08.md)): uso só do
  Victor, só Linux e Android, só os consoles atuais. Ordem: identificação por hash, Descobrir (no lugar de um
  catálogo/baixador de ROMs, que não será feito), conquistas, patches, mídia e coleções, opções por sistema/jogo e
  protótipo do player Android. Proposta aprovada, sem implementação.
- Estado de 28/10 (histórico): Android 0.14.0, OAuth publicado em 23/10, [registro da auditoria](AUDITORIA-2026-10-28.md)
  e [plano de melhorias](plano-melhorias-2026-10-28.md), cujas etapas de armazenamento e nuvem foram concluídas
  em 28–29/10. As seções abaixo da revisão de 09/11 são histórico: onde dizem "pendente", vale o plano revisado.

## Plano revisado — 09/11/2026

Revisão feita com o modelo maior (Opus) a partir da auditoria de 09/11. Ela complementa o plano
de evolução e não o substitui. **Ciclo:** **P** = pesado (modelo maior: desenho, risco, dado
real ou revisão); **L** = leve (execução com critério de pronto claro); **V** = Victor
(equipamento, conta ou decisão).

### 🔴 Agora: higiene e risco

- [x] **L — Repositório público sem artefatos do Drive** (10/12). O atalho do Insync e o pacote de revisão saíram do índice
  (continuam no disco), o `.gitignore` passou a cobri-los e `tests/test_public_docs.py` recusa atalhos, pacotes em `docs/` e
  e-mail pessoal.
- [x] **V — Histórico do Git** (11/12). Reescrito a pedido do Victor sem os dois arquivos e enviado com força; todo hash citado
  nos docs de 15/10 a 11/12 é do histórico antigo. Falta só conferir se algum arquivo do Drive citado está compartilhado por
  link.
- [x] **L — Testes no GitHub Actions** (21/12). O repositório não tinha nenhum workflow. Feito pelo parecer técnico de
  21/12, item 1 acima. *Pronto quando:* o Actions estiver verde no `main`. Os testes JS e o Android seguem locais.
- [ ] **L — Testes órfãos do Codex.** `codex/backups-nuvem` (`a0673c1`) tem 106 linhas de testes
  de envio paralelo e retomada de `publish_tree` que nunca chegaram ao `main`; a implementação
  equivalente entrou por `41af3e7`. Portar o que ainda valer e, depois, apagar as `codex/*` já
  integradas e a ref ambígua `codex/rodada-2` (as remotas, só com OK do Victor).
- [ ] **V/L — DuckStation do celular.** `Mcd001/002.mcd` e os estados existem só dentro do
  app. Exportar pelo próprio DuckStation e guardar em `Backups/` antes de qualquer
  desinstalação. No próximo APK, tirar o aviso do DuckStation da ficha de PS.

### 🟡 Próximas entregas (ordem do plano de evolução, com ajustes)

1. **P→L — Item 1, identificação por hash.** Começar pelos cartuchos com DAT No-Intro sem
   cabeçalho (SNES, GBA, NES, MD, GB/GBC) e pelo MD5 das BIOS. Os discos continuam por serial
   (`core/serials.py`), e o CHD fica fora da primeira entrega. O relatório é só leitura e os
   critérios de pronto estão no plano de evolução.
2. **L — Item 2, Descobrir.** Sugestão para a pergunta em aberto: promover para a Biblioteca
   **por clique**, coerente com "nada sozinho". Decisão do Victor.
3. **P→L — Item 3, conquistas.** Softcore por padrão (sugestão a confirmar). Chave só no
   `config.toml`, com teste de que ela não aparece em `/diagnostics` nem nos logs.
4. **L — Item 4, patches.** Como está no plano.
5. **L — Item 5, mídia.** Sugestão de limite padrão: 5 GB com remoção dos menos usados, sem
   tocar a mídia escolhida à mão. Decisão do Victor.
6. **P — Item 6, opções por sistema.** Desenhar antes, com o setup, quais chaves são de quem.
7. **P — Item 7, player Android.** Limitar o protótipo a duas sessões, com o go/no-go do plano.
   Fazer só depois dos itens 1 a 3, porque é o de maior risco e o único que mexe no fluxo de saves.

### 🟢 Robustez contínua

- [ ] **P→L — Ensaio de restauração.** Sem o histórico de versões do Insync, a nuvem do PyRetro
  é a única cópia fora do disco da Biblioteca, dos saves e dos backups. Proposta: um comando que
  restaura o snapshot mais recente da Biblioteca e uma amostra de saves numa pasta temporária,
  confere os hashes e registra a data do último ensaio bem-sucedido. `/diagnostics` avisaria
  quando o ensaio passasse de 30 dias ou houvesse pendências de `cloud_sync` com mais de 24 h.
  *Pronto quando:* o ensaio rodar em fixtures e uma vez com dados reais, com autorização.
- [ ] **L — Regras de 29/10 no `AGENTS.md`.** Levar ao `AGENTS.md` versionado as regras que
  hoje só estão em `PENDENCIAS-PARA-CHATGPT-2026-10-29.md`: ROM só sai depois de `rclone check`
  ou MD5 idêntico, nada de `pkill -f` com padrão da própria linha, um agente por vez no
  celular. Só então mover esse documento para histórico; o destinatário original não existe mais.
- [ ] **L — Documentação enxuta.** Este roadmap tem mais de 400 linhas de seções superadas.
  Mover para `docs/historico/` tudo o que está abaixo desta revisão, deixando aqui estado,
  plano e decisões. Pôr as entradas 0.24.x do `changelog.md`, hoje no fim, na ordem do arquivo.
- [ ] **L — Lint Android.** Corrigir os 2 `ApplySharedPref`, levar os 41 `SetTextI18n` para
  recursos com marcadores e tratar `UseKtx` em lote. `OldTargetApi` não importa para uso pessoal.

### Homologação física (V)

| Fluxo | Onde | Situação em 09/11 |
|---|---|---|
| Atalhos do Nova 2 Lite em jogo (salvar e carregar estado, sair) | RetroArch, Dolphin, Azahar | pendente |
| PS1 no SwanStation com controle, gravando no cartão | PC → celular | pendente (só captura sem controle) |
| Foco por geometria (abas, Sortear, pesquisa, Filtro) | Android 0.25.4 com o G8 | pendente (eventos simulados ok) |
| Atalhos de tela e sessão longa no 3DS | celular | pendente |
| Moonlight → Sunshine com o PyRetro primeiro | cliente Moonlight | validado em 29/10; o app caiu em 09/11, reconfirmar |

Registrar data, aparelho e resultado nesta tabela ao homologar.

### Decisões do Victor

- DS e 3DS no PC: a divisão de 15/10 ("somente celular") continua? O PC já abre os dois.
- Retirar o override `/run/udev:ro` do Chrome Flatpak e o fallback web do modo TV?
- Perguntas abertas do plano de evolução: promoção do "Quero jogar", softcore e limite da mídia.

## Entrega de backend e apoio — 23/10/2026

- **Concluído no servidor:** manifesto CUE/M3U/GDI, envio de membros com revalidação e
  prévia conservadora de remoção no PC. [Contrato](mobile-rom-bundles.md).
  **Pendente no produto:** consumidor Android/SAF e homologação; não liberar o
  formato pelo simples fato de o manifesto existir. Não há exclusão automática.
- **Concluído:** diagnóstico acessível em `/diagnostics`, com relatório exportável
  sem dados privados. Detecta presença de pastas/programas; rede e uso real são
  verificados separadamente.
- **Concluído:** [avaliação documental do RomM](avaliacao-romm.md).
- **Preparado:** [homepage, privacidade e condições OAuth](oauth/README.md).
  Publicar em domínio próprio/verificado e alterar Google Cloud continuam pendentes.
- **Setup conferido parcialmente:** auxiliar DS/3DS idempotente no notebook e
  melonDS atual sem pilha executável. Migração para melonDS DS exige cuidado com
  states incompatíveis; provisionamento limpo e controles físicos seguem pendentes
  em `setup-linux-bonesi/docs/PENDENTE-CONSOLIDAR.md`.

## Status atual

| Área | Status |
|---|---|
| Modo TV com controle, início, recentes, favoritos, busca Y e navegação por ombros/gatilhos | ✅ Implementado; detalhes em [`modo-tv.md`](modo-tv.md) |
| Abrir ROMs e jogos instalados Steam/Heroic | ✅ Implementado, com validação de arquivos e download confirmado |
| Sorteio com sugestão de jogar/transmitir/abrir loja nas duas interfaces | ✅ Implementado, com identidade por ID e link entre interfaces |
| Tempo de emuladores, duração manual e logos/prévias locais no modo TV | ✅ Implementado; registro separado do tempo histórico da Biblioteca |
| App Android com offline, G8/touch e ROMs do Drive sob demanda | APK instalado; touch, cache e pastas conferidos. G8 físico e provedor Drive pendentes |
| Android 0.6 · hub: baixar em um toque pelo notebook/Drive, saves por jogo, stream para consoles, Situação/Opções enxutas | ✅ 0.6 validada no aparelho em 22/10; 0.7.0 instalada (Início, nota, selos) |
| Texturas PSP/3DS e remoção confirmada da ROM ao finalizar no Android | ✅ Implementado; ZIP offline e preparação pelo PC, sem substituir saves/texturas existentes |
| Recuperação de versões pelo app, playlists e downloads retomáveis | ✅ Implementado na 0.3; instalado e instrumentação sintética aprovada no celular |
| Índice da nuvem por pasta concedida ou arquivos em lote | ✅ Implementado na 0.3; associação única, prévia e cache; provedor Drive real pendente |
| Central Android de situação e conexões | ✅ 0.4.1 instalada; resumos automáticos, permissões e foco corrigidos. Build/lint, 24 JVM e instrumentação retrato/paisagem aprovados; notebook respondeu via Tailscale |
| Espaço, jogos fixados e fila no Android | ✅ 0.5 instalada; filtros, proteção da ROM e fila sequencial com pausa/retomada/reordenação. Sem serviço em segundo plano |
| Saves/states/runtime pelo app Android | ✅ Versão 0.2: grupos, SHA-256, conflitos e histórico; sincronização real aguarda uso do usuário |
| Xbox/PS4 remotos e Switch Lite Wi-Fi | ✅ Homologados pelo Victor em 23/10 (sessões PS4/Xbox remotas e Switch) |
| GUI de capas (galeria, busca, flag/duplicada/renomear/apagar) | ✅ Pronto |
| Sync de capas PC↔celular via adb (`core/sync.py`) | ✅ Pronto, despriorizado (Drive cobre sistemas leves) |
| Sanitização de nomes / validação de PNG real | ✅ Pronto |
| Gestão de ROMs pesadas (PS/PS2/GameCube/Wii/PSP/3DS) | ✅ Pronto, testado no aparelho |
| Renomear com cascata (ROM+capa+save/state, multi-disco) | ✅ Pronto |
| Apagar com cascata (ROM+capa+save/state) | ✅ Pronto |
| Organizar ROM nova ("0-Organizar") | ✅ Pronto |
| Galeria em grid vertical | ✅ Pronto |
| ScreenScraper (3ª fonte de capa) | ✅ Pronto, testado (busca + download reais, credencial de dev liberada em 04/08) |
| Busca de capa por fonte (botão dedicado por fonte pra reprocessar sem_match/marcadas erradas) | ✅ Pronto, testado (LaunchBox + ScreenScraper) |
| Editor de memory card PS1/PS2 (`ps2vmc-tool`) | ✅ Pronto, testado (aba "💾 Saves" - listar/exportar/apagar/importar/transferir, nome do jogo resolvido via serial) |
| Gestão de save/state por jogo na galeria de capas | ✅ Pronto, testado (badges 💾/⏱ no card, apagar individual) |
| Esconder menus superiores da galeria | ✅ Pronto, testado (preferência salva) |
| ROMs pesadas via `rclone` (ver Drive + baixar sem adb) | ✅ Pronto, testado (listagem + download reais) |
| Backup de saves do Dolphin(GameCube)/PPSSPP (fora do RetroArch) | ✅ Pronto, testado no aparelho real (puxa via adb o que falta, nome resolvido via serial) |
| Backup de saves do Dolphin(Wii)/3DS | 🔍 Investigado, fora de escopo por decisão do usuário (custo maior - ver notas abaixo) |
| Sync de verdade PC↔Drive↔Android pra saves de sandbox (`retrosync emu-sync`, `core/emu_sync.py`) | ✅ Pronto, testado no aparelho real (Dolphin GC/Wii + PS2 AetherSX2, mais recente vence, filtra content/ vs data/ no Wii, roda em local_mode dentro do Termux) |
| Organizar já limpa tag de tradução/hack no nome (site, versão do patch, região da tradução) | ✅ Pronto, testado no acervo real (1827 ROMs, 0 falso positivo) |
| Galeria mostra ROM organizada sem capa nenhuma ainda (antes ficava invisível) | ✅ Pronto, testado (filtro "🖼 Só sem capa", badge conta separado) |
| Galeria/topbar responsivos no mobile (2 colunas, sem corte, rolagem horizontal) | ✅ Pronto, testado com o usuário no aparelho real |
| Busca geral no acervo (todos os sistemas de uma vez) + filtro por console | ✅ Pronto, testado |
| Nome real do jogo Arcade na visualização (romset curto só no arquivo) | ✅ Pronto, testado (216/218 do acervo real resolvidos) |
| Montar playlist `.lpl` do RetroArch (`retrosync rebuild-playlist`) | ✅ Pronto, testado no aparelho real (24/08) - PC e Android tratados separado, `core_path`/`core_name` "DETECT" |
| Backup datado das configs do RetroArch (`retrosync backup-config`) | ✅ Pronto, testado no aparelho real (24/08) - `retroarch.cfg`+`config/`+`playlists/`, PC e Android |
| Busca de capa a partir do catálogo no Drive (`retrosync fetch-covers-cloud`) | ✅ Pronto, testado no acervo real (24/08) - Saturn 37/37, Dreamcast 9/9 (1 via fallback LaunchBox) |
| PyRetro rodando no Android (Termux) | ❌ **Descontinuado (22/09/2026)** - saiu do plano: o PyRetro não roda mais no celular. O passo a passo ([`docs/termux_setup.md`](termux_setup.md)) fica como histórico, nunca chegou a ser testado no aparelho. O backend Python continua no PC; desde 20/10 há também cliente Android nativo, com offline (veja `android/README.md`). O `adb` permanece disponível para manutenção. |
| `sync.py` pra saves/states/runtime-logs | Trilha antiga cancelada; cliente Android 0.2 implementa sincronização explícita por grupo |

## Avaliação de robustez — encerramento de 21/10/2026

A base está bem encaminhada para uso pessoal confiável. O PC está mais próximo
de uma experiência consolidada; o Android 0.5 tem uma base funcional boa, mas
recente. Esta é uma avaliação qualitativa do projeto, sem percentual, prazo ou
comparação medida com produtos do mercado. A próxima etapa é consolidar a
arquitetura existente e comprovar previsibilidade no uso diário.

| Frente | Base disponível | Evidência ainda necessária |
|---|---|---|
| PC | Biblioteca, modo TV, controle, lançamento, downloads e clientes remotos | Sessões completas com controle físico: abrir, jogar, sair e recuperar foco (Steam Link e PS4/Xbox remoto ✅ 23/10) |
| Android | Offline, catálogo, execução local, saves, espaço, fixados, fila e Stream | G8 físico, provedor Drive real, diferentes emuladores e sincronização de saves reais entre as duas pontas |

Testes automatizados e instrumentação sintética aprovados sustentam as regras e
as proteções de dados. Para declarar um fluxo homologado, registrar também sua
execução real e as limitações encontradas. Uma matriz pequena dos sistemas mais
usados deve cobrir:

- Navegar, abrir o jogo, jogar, encerrar e voltar ao catálogo com foco e posição
  utilizáveis; repetir sessões e conferir uso prolongado.
- Trabalhar offline e recuperar-se de queda de rede, encerramento do processo,
  permissão de pasta expirada e origem/destino indisponível, sem perder pendências
  ou apresentar sucesso indevido.
- Retomar downloads e conferir saves nas duas pontas, incluindo conflitos e
  recuperação de versões. Escolher a pasta RetroArch antes dessa homologação;
  testes sintéticos não concedem essa pasta nem homologam o Drive/G8.

A 0.5 está instalada e publicada. A fila Android solicita pausa ao sair do app;
serviço em segundo plano ainda é proposta. Voltar de um jogo usa Recentes do
Android → PyRetro; encerrar a partida depende do emulador. Não há nova função,
automação ou teste real agendado por este registro de encerramento.

## Encerramento de 22/10/2026 — estado e fila revisada

Feito nesta conversa (detalhe no changelog de 21–22/10):
- Android 0.5.1/0.5.2: Sortear em coleção vazia, estado online real, cache de capas
  resistente a LAN↔Tailscale, sincronização de progresso tolerante a falhas,
  Fixados rápido, migração de chaves quando uma ROM é renomeada no PC.
- Vínculos jogo ↔ save/tempo/favoritos: cascata não toca save de outro jogo nem de
  outro sistema; renomear leva Biblioteca, modo TV e Android junto.
- Saves do RetroArch numa pasta por sistema (PC e celular), com backup e validação.
- DS (melonDS) e 3DS (Azahar na RTX) no PC, com o perfil Xbox; capas de 3DS/PSP
  completas; rclone configurado (somente leitura); ES-DE removido.
- Controle no modo TV: o Chrome Flatpak precisa de `/run/udev:ro`.

### Correções conhecidas (ainda abertas)
- **melonDS:** se o atualizador de cores do RetroArch baixar o core de novo, ele volta
  a pedir pilha executável e não carrega (`step_emulator_extras` resolve). Avaliar o
  `melondsds`, que não tem o problema e pode ter renderizador de alta resolução.
- **rclone:** ✅ client_id próprio desde 22/10 (modo Teste: refazer o login a cada ~7 dias até publicar o app).
- **Controles do 3DS:** atalhos Back+L3/R3 etc. aplicados, mas não confirmados no jogo.
- **Celular:** Tailscale estava desconectado; com ele ligado, "Carregar catálogo" traz
  as capas novas de PSP/3DS e o Pokémon X ganha capa.
- `configure_xbox.py` reordena as chaves do `NDS.opt` a cada simulação (sem mudança
  de conteúdo); tornar a edição idempotente.

### Próximas melhorias sugeridas
- Avisar na interface web quando um save foi preservado por existir em outro sistema
  (já existe o aviso; falta mostrar quais arquivos) e oferecer mover saves legados da
  raiz para a pasta do sistema pela própria tela (`core/save_layout.py`).
- Modo TV: indicar quando o controle não é visto pela página (Gamepad API vazia) em vez
  de ficar sem resposta.
- Avaliar o RomM como referência para sincronização de saves e metadados.
- Consolidar o setup: itens em `setup-linux-bonesi/docs/PENDENTE-CONSOLIDAR.md`.

## Plano após 22/10/2026 (noite) — melhorias e um app só (histórico; vale o plano revisado de 09/11)

**Onde estamos:** Android **0.7.0 instalada** (Início com fileiras, nota 0–11, selos no
cartão, online percebido sem reiniciar); 0.6 validada no aparelho (download do PC e do
Drive com retomada, saves por jogo, stream, Situação/Opções). Modo TV com 💾 Saves na
ficha (leitura) e Ranking. rclone com client_id próprio (modo Teste: refazer
`rclone config reconnect drive:` a cada ~7 dias). Texturas com índice de fontes da
planilha comunitária (outra conversa, 22/10). Lote de interface da rodada anterior: concluído.

**Primeiro na próxima conversa:** a **0.8.0** já está instalada (23/10: Ranking, Filtro e capa
grande conferidos). Ligar o Tailscale do celular e conferir a nota (enviar ao notebook e ver
na web), os selos (💾 no Final Fantasy VI, ⬇ % durante um download), Recentes/Mais
jogados depois de abrir um jogo pelo app e o contador do Situação com uma pendência real. No modo TV, com o controle: ✎ Editar e 🖼 Capa de um jogo de verdade.

### Web → apps (o que falta portar)

| Função da web | Modo TV (PC) | App Android |
|---|---|---|
| Biblioteca, busca, sistemas, ROMs leves/pesadas | ✅ | ✅ (Catálogo) |
| Jogando · Ranking | ✅ · ✅ | Jogando no Início · ✅ (0.8.0) |
| Sortear | ✅ | ✅ |
| Progresso, nota, tempo | ✅ | ✅ (0.7.0) |
| Saves do jogo | ✅ cópia, apagar e restaurar (com cópia) | ✅ com sincronização |
| Texturas | ✅ ficha e Ferramentas (catálogo, importar, alvo celular) | ✅ PSP/3DS |
| Desejados (PSN/Xbox/Steam) | ✅ (ver, adicionar, Steam, Comprado, tirar) | ✅ ver, Comprado, tirar (0.9.0) |
| Estatísticas | ✅ | ✅ (0.9.0) |
| Capas (buscar/trocar/marcar) | ✅ | ✅ trocar pelo SteamGridDB (0.9.0) |
| Editar jogo (gênero, comentário, dados) | ✅ (renomear ROM na ficha) | ✅ (0.9.0) |
| Organizar ROM nova | ✅ (Ferramentas) | ❌ |
| Memory card PS1/PS2, saves PSP via adb | ✅ (Ferramentas) | ❌ |
| Renomear/apagar com cascata | ✅ (ficha) | ❌ |
| Manutenção, Configurações | ✅ (Ferramentas) | fica só no PC |

Em 23/10 o modo TV passou a cobrir tudo o que a web faz (ficha + 🛠 Ferramentas); a web
fica como diagnóstico e reserva. Android 0.9.0 (23/10) instalada e validada com Desejados,
Estatísticas, editar e capa. Comprado/Tirar, salvar edição e aplicar capa pelo app ainda não
foram usados de verdade (só abertos).

Regra: uma função por vez, primeiro no modo TV, depois no Android quando fizer sentido.
A web foi removida no N9 (28/11); `/` vai ao modo TV.

### Ordem combinada

1. **Conferir a 0.7.0 no celular** (acima).
2. ✅ **Desejados e Estatísticas no modo TV** e **Ranking no Android** (22/10, noite 5).
3. ✅ **Editar jogo e capas no modo TV** (22/10, noite 5; testar aplicar capa de verdade).
4. **Conta Google no app** (0.10.0 login e ROMs do Drive; 0.12.0 saves pela nuvem com pendência aplicada pelo PC; falta homologar no aparelho): ROMs e **saves pela nuvem** sem o notebook (cliente OAuth
   Android criado no projeto PyRetro; escopo amplo do Drive, ok em modo Teste). Rodada própria.
5. **Mouse/toque no modo TV** (1º passo em 22/10: botão direito, voltar, alvos) e
   identidade visual comum PC/Android.
6. **Organizar, renomear/apagar e memory card** — mexem em arquivos, por último.

Também na fila: "Adicionar à Biblioteca" para ROM só do celular; saves de PSP/3DS por
jogo (title ID); ✅ filtro, ficha com capa grande e contador no Situação (0.8.0); publicar o app OAuth (links de
página inicial/privacidade no Branding) para o token do rclone não vencer.

**Correções abertas (sem mudança):** melonDS e pilha executável (`step_emulator_extras`;
avaliar `melondsds`), atalhos do 3DS no jogo, avaliar RomM, consolidar o setup
(`setup-linux-bonesi/docs/PENDENTE-CONSOLIDAR.md`) e homologação física (G8; Steam
Link e PS4/Xbox remotos ✅ 23/10).

**Notas práticas:** compilar o APK com
`JAVA_HOME=~/.cache/pyretro/android-toolchain/jdk ANDROID_HOME=~/.cache/pyretro/android-toolchain/sdk python3 tools/build_android.py`;
endereço do notebook no app: `https://notebook.tailnet.ts.net:8443`; na Pasta
RetroArch, escolher a raiz `RetroArch` (o app recusa `saves`/`states` desde a 0.6.1).

## Rodada de 22/10/2026 (tarde) — hub de jogos e balanço da rodada anterior

Pedido do Victor a partir do uso: baixar a ROM direto quando o jogo está no
catálogo, um só botão Situação, Situação/Opções mais simples, funções ligadas ao
jogo (ROM, saves, stream) em vez de espalhadas em Opções, estrutura fechada (apps,
cores, pastas) e, como direção, **um app só** no PC e no Android, bom no controle,
no toque e no mouse/teclado, fazendo tudo o que a interface web faz.

**Feito (código; validação no notebook/celular pendente):**
- Android 0.6.0: cabeçalho único, coleção ativa destacada, ficha com ação principal
  por contexto, **⬇ Baixar** em um toque (notebook → acervo ou Drive via rclone,
  com retomada por Range e etag), seletor do Drive que já vincula e baixa,
  sugestão de stream para Xbox/PlayStation/Switch, **💾 Saves** por jogo, catálogo,
  progresso/tempo e capas atualizados sozinhos quando o notebook responde,
  Situação e Opções enxutas (Avançado recolhido; sem cores, pastas por sistema e
  Aparência na interface). Saves do FBNeo (`.fs`) passam a entrar na sincronização.
- PC: rotas `/api/mobile/rom/options` e `/api/mobile/rom/file` (`core/mobile_roms.py`).
- Modo TV: aviso quando a página não vê o controle (Gamepad API vazia por 10 s).
- Web: a cascata de renomear/apagar diz **quais** saves foram preservados.
- `configure_xbox.py`: edição idempotente; não reordena mais o `NDS.opt`.

**Correções da rodada anterior — situação:**

| Item | Situação |
|---|---|
| melonDS volta a pedir pilha executável se o atualizador baixar o core | Aberto, no notebook: rodar `step_emulator_extras` de novo; avaliar `melondsds` |
| rclone com client_id compartilhado | ✅ Client_id próprio em 22/10 (projeto PyRetro no Google Cloud). App em modo Teste: token vence em ~7 dias (`rclone config reconnect drive:`); publicar exige links de página inicial/privacidade no Branding |
| Atalhos do 3DS (Back+L3/R3…) | Aberto: conferir no jogo com o Xbox ligado |
| Celular com Tailscale desconectado | Aberto, ação no aparelho: ligar e deixar o app atualizar o catálogo sozinho |
| `NDS.opt` reordenado a cada simulação | ✅ Corrigido (teste em `test_controller_config.py`) |
| Mostrar quais saves foram preservados | ✅ Corrigido (`flat_kept`) |
| Mover saves legados da raiz pela tela | Despriorizado: a migração já foi feita nos dois lados em 22/10 e o RetroArch grava por sistema; o CLI `core.save_layout` continua para máquina nova |
| Aviso de controle não visto no modo TV | ✅ Feito |
| Avaliar RomM como referência | Aberto (pesquisa) |
| Consolidar o setup (`PENDENTE-CONSOLIDAR.md`) | Aberto: exige instalação real |

**A validar quando voltar ao notebook:** `git pull` nos três repositórios,
`python3 -m unittest discover -s tests`, reiniciar `pyretro-gui`, compilar e
instalar a 0.6.0 (`python3 tools/build_android.py`; `adb install --user 0 -r …`)
e conferir no celular: baixar um jogo leve que só está no PC, um PSP/3DS que só
está no Drive (rclone), pausar e retomar no meio, 💾 Saves de um jogo de RetroArch
com o notebook online e offline, stream de um jogo de Xbox/PS4 e de Switch, e
Situação/Opções nas duas orientações. A suíte `status` foi ajustada aos novos
textos, mas não rodou no aparelho.

### Continuação no notebook — fila da próxima rodada

Registrado em 22/10/2026 para a conversa local, que continua a implementação e
instala tudo no celular. Começar pelo roteiro de validação acima (branch
`claude/app-hub-mobile-ux-beurbv` nos três repositórios); só depois seguir o lote.

**Das anotações de uso ainda não atendidas:**
- **Adicionar o jogo:** ROM que só existe no celular → ação explícita "Adicionar à
  Biblioteca" no notebook (hoje nenhum cadastro é criado).
- **Nota 0–11 no app:** o dado vem no catálogo (`tracking.nota`) e o envio usa a
  mesma rota de edição do progresso (`/api/library/edit`); o modo TV já tem.
- **Saves de PSP/3DS por jogo:** hoje abrem o grupo inteiro (IDs do jogo, não nome
  da ROM); precisa do serial/title ID por jogo.
- **ROMs e saves sem o notebook (conta Google no app):** cliente OAuth Android já criado
  em 22/10 (projeto PyRetro). Além do download, o Victor quer **saves pela nuvem**: ler e
  gravar `Jogos/Saves` no Drive direto do celular, com as mesmas regras (conflito
  pergunta, versão anterior preservada). Exige escopo amplo do Drive (ok em modo Teste).
- **Um app só:** seguir a direção abaixo; nesta rodada só o Android deu o 1º passo.

**Lote de interface recomendado (só dados/rotas existentes, sem arquitetura nova):**
1. ✅ Android · **Início com fileiras** (0.6.2, 22/10): Continuar jogando, Recentes,
   Mais jogados, Favoritos, Prontos no celular, só com dados do celular.
2. ✅ Android · **Nota 0–11** na ficha (0.7.0, instalação pendente).
3. ✅ Android · **Selos no cartão** (0.7.0): ✓ finalizado, ⏱ minutos, 💾 tem save, barra de
   download do próprio jogo (fila já expõe bytes/total).
4. ✅ Modo TV · **💾 Saves na ficha** (leitura), reaproveitando as rotas da aba Saves da web.
5. ✅ Modo TV · **coleções Jogando e Ranking** (depois Desejados e Estatísticas), com
   as consultas que a web já faz.

Depois do lote: filtro por plataforma/gênero na grade do Android (o sorteio já
filtra), ficha com capa grande e tempo no topo, contador no botão Situação quando
houver pendência/falha, mouse/toque melhores no modo TV (roda, hover, alvos),
trocar/buscar capa pela ficha do modo TV e identidade visual comum PC/Android
(cores, ficha, selos, nomes das ações) com a mesma ação principal por contexto.

**Correções ainda abertas:** melonDS e pilha executável (`step_emulator_extras`;
avaliar `melondsds`), client_id próprio do rclone (agora também serve o download
do celular), atalhos do 3DS no jogo, Tailscale ligado no celular, avaliar RomM,
consolidar o setup (`setup-linux-bonesi/docs/PENDENTE-CONSOLIDAR.md`) e a
homologação física (G8, Drive real; Steam Link e PS4/Xbox remotos ✅ 23/10).

**Notas práticas:** a suíte `status` do celular desliga a atualização automática
(`MainActivity.automaticUpdates=false`) para não mexer nas preferências reais. Na
sessão em nuvem o Maven Central respondia 429; lá o build usou um init script
local com o espelho do Google, que não foi versionado e não é necessário no notebook.

### Direção: um app só (PC e Android)

O modo TV (`/tv`) passa a ser a interface principal também no PC, e o app Android
segue o mesmo desenho. A interface web completa (`/`) continua existindo até cada
função ter lugar no app; nada é removido antes disso. Ordem proposta:

1. **Mesmo modelo de ficha nos dois:** ação principal por contexto, saves do jogo,
   stream sugerido para consoles, download — o Android 0.6 é o primeiro passo; o
   modo TV já tem parte disso (download do Drive, stream, tempo) e ganha **💾 Saves**.
2. **Entrada por toque e mouse no modo TV:** hoje é feito para controle; garantir
   clique/rolagem, teclado completo e alvos de toque sem perder a navegação por foco.
3. **Funções da web dentro do app, por uso:** capas (buscar/trocar/marcar), editar
   jogo e nota na Biblioteca, organizar ROM nova, saves/memory card, texturas,
   renomear/apagar com cascata e manutenção. Uma por vez, com os testes atuais.
4. **Quando a web não tiver nada exclusivo**, o atalho do navegador vira só
   diagnóstico.

## Próximos passos (em ordem) — histórico; vale o plano revisado de 09/11

1. **Homologação de uso:** executar a matriz acima e corrigir os atritos. No PC,
   Xbox físico, retorno de foco, Steam Link e sessões PS4/Xbox remoto; no Android,
   G8, Drive, emuladores (com NDS/3DS priorizados), pacote real de texturas e saves
   com emuladores fechados/estados compatíveis. Detalhes em
   [`plano-frontend.md`](plano-frontend.md) e [`../android/README.md`](../android/README.md).
2. **Acabamento da interface:** aproximar a identidade visual PC/Android, indicar
   claramente a aba ativa e reduzir passos nas ações frequentes. Preservar foco,
   rolagem e legibilidade com controle e touch, conferindo retrato/paisagem.
3. **Downloads Android em segundo plano:** avaliar serviço com notificação e
   recuperação após encerramento do processo. Manter pausa/cancelamento explícitos,
   integridade e checkpoints. A fila atual já é sequencial e persistente; a
   retomada continua explícita e pode reler todo o prefixo pelo provedor.
4. **Diagnóstico acessível:** explicar causa da falha e ação de recuperação na
   própria interface; oferecer relatório compartilhável sem contas, credenciais,
   endereços privados ou inventário pessoal.
5. **Conjuntos e distribuição:** tratar CUE/M3U com todas as faixas/discos no
   download e na remoção; simplificar atualização do APK com assinatura estável.
   Hoje CUE/M3U dependentes exigem gerenciador, e instalar atualização continua
   restrito ao usuário principal, preservando a assinatura.
6. **Evoluções posteriores:** nomes por title ID para saves/texturas 3DS, fontes
   verificadas de logos/prévias/trailers, identidade de documentos no índice da
   nuvem e importação de runtime antigo com prévia sem duplicar sessões. Retenção
   de versões deve ser explícita e recuperável; não há limpeza automática ativada.

### Notas para backup fora do RetroArch

Achados via adb em 05/08. Flycast/Dreamcast passaram para RetroArch em 24/08;
ver o histórico no changelog.

- **Dolphin (Wii)** ainda exige tratar a estrutura tipo NAND por title ID
  hexadecimal (`Wii/title/<high>/<low>/data/`). Para mostrar nomes legíveis seria
  preciso cruzar uma base externa ou extrair o título da ROM local. O cliente
  0.2 já copia dados/extdata do 3DS por grupo, mas a análise ainda não traduz
  esses IDs para nomes de jogos.
- O app de 3DS instalado no aparelho é **Lime3DS**
  (`io.github.lime3ds.android`); conferir o pacote efetivamente usado ao homologar.

## Registro de encerramento — prioridades após a 0.3

Registrado em 21/10/2026 para continuação em outra conversa. A 0.3 está instalada;
testes sintéticos aprovados não substituem os testes de uso abaixo. As sugestões
são propostas de evolução, sem automação agendada. **Continuação em 21/10:** o
usuário pediu novas melhorias sem celular; a central do item 2 foi implementada
na 0.4, compilada e testada no notebook. Depois o celular foi reconectado: a 0.4.1
foi corrigida, instalada e testada no aparelho. Em seguida, Victor autorizou os
itens 3 e 4: espaço/fixação e fila sequencial foram instalados na 0.5, com
instrumentação sintética no celular. Retenção de versões, serviço em segundo
plano e homologação dos fluxos reais continuam pendentes.

1. **Fechar a homologação de uso:** Galileo G8 físico e touch, provedor Google
   Drive real, NDS/3DS e demais emuladores, pacote real de texturas e sincronização
   de saves entre as duas pontas. No PC, PS4/Xbox remoto, foco e Steam Link.
   Escolher a pasta RetroArch no app antes dos testes; as fixtures não a configuraram.
2. **Central de situação e conexões:** mostrar o que está disponível offline,
   última sincronização, alterações pendentes/conflitos e permissões de pastas
   expiradas. Oferecer a ação para resolver cada caso na mesma tela. É a melhoria
   recomendada primeiro, junto com a homologação, para explicar o estado do app.
   **Implementada na 0.4:** leitura local/cache, registros de contato, pendências
   por jogo, análises/aplicações de arquivos, concessões SAF, checkpoints e atalhos
   de emuladores/clientes/Tailscale. Concessão persistente não comprova existência
   do documento; abrir a central não consulta a rede. Na 0.4.1, layout/foco e
   atualização dos resumos foram conferidos por instrumentação em retrato/paisagem;
   G8 físico e homologação dos fluxos reais continuam pendentes.
3. **Gerenciar espaço pelo app:** tamanho dos jogos baixados, checkpoints e
   versões anteriores; filtros por sistema e progresso. Permitir fixar jogos para
   manter baixados e propor remoção confirmada de ROMs finalizadas, preservando
   saves. **0.5 implementada:** ROMs por tamanho, filtros, fixação e remoção
   individual confirmada/revalidada. Checkpoints têm consulta e descarte separados.
   Versões de saves não entram no total medido; retenção do histórico continua
   futura e deve ser explícita e recuperável.
4. **Evoluir downloads e índice da nuvem:** fila com progresso por jogo, pausa e
   cancelamento acessíveis; avaliar serviço Android com notificação para continuar
   em segundo plano. Deduplicar acessos ao mesmo documento por identidade do
   provedor, além da URI. Hoje a retomada é explícita e pode reler o prefixo; índice
   usa somente pastas/arquivos concedidos, sem varredura geral da conta Drive.
   **0.5 implementada:** fila sequencial persistente, bytes/estados, reordenação,
   pausa ao sair, retomada explícita e retirada sem descartar parcial. Não abre
   jogos automaticamente. Deduplicação da fila por documento/destino SAF; serviço
   com notificação e revisão ampla da identidade no índice continuam futuros.
5. **Conjuntos e identificação:** download/remoção segura de CUE/M3U com suas
   faixas/discos; nomes legíveis para saves/texturas 3DS identificados por title ID.
6. **Acabamento de console e histórico:** fontes automáticas verificadas de
   logos/prévias, progresso de downloads na tela inicial e importação do runtime
   antigo com prévia/conferência, evitando somar sessões já registradas.

## Arquitetura de dois modos

> **Nota (22/09/2026):** o modo Android saiu do plano - o PyRetro não roda
> mais no celular como backend Python. O cliente nativo acrescentado em 20/10 usa
> cache/ROMs locais e consulta o servidor quando solicitado. O desenho abaixo
> continua valendo como descrição do código (`local_mode` existe e é
> exercitado nos testes), mas não há intenção de usar.

`core/sync.py` (e o resto do backend) pensados pra dois modos de
operação:
- **Modo PC**: roda no computador, fala com o celular via `adb`.
- **Modo Android**: o próprio servidor rodando no aparelho (Termux),
  operando direto na estrutura de arquivos local - sem `adb` nenhum,
  porque já está rodando onde os arquivos estão.

A maior parte do backend (`heavy_roms.py`, `organize.py`,
`rom_rename.py`) já funciona nos dois modos sem mudança nenhuma, por
ser operação de arquivo local. Só `core/sync.py` (capas) é desenhado
100% em volta de `adb` hoje.

## Experiência de console

A ideia registrada em agosto passou a implementação em outubro. O PyRetro
orquestra os emuladores/lojas/clientes remotos existentes pelo modo TV, com início,
favoritos, pesquisa e sorteio pelo controle. O usuário escolheu experiência de console;
transmissão do Switch Lite usa SysDVR. Situação e limitações atuais estão em
[`modo-tv.md`](modo-tv.md) e [`plano-frontend.md`](plano-frontend.md).

## Outros documentos

- [`docs/changelog.md`](changelog.md) - histórico detalhado, bugs
  achados, testes.
- [`docs/fontes_de_capas.md`](fontes_de_capas.md) - pesquisa de fontes
  de capa alternativas.
- [`docs/capas_sem_correspondencia.md`](capas_sem_correspondencia.md) -
  capas não resolvidas por nenhuma fonte automática.
- [`docs/memory_card_editor.md`](memory_card_editor.md) - pesquisa do
  editor de memory card PS1/PS2.
- [`docs/termux_setup.md`](termux_setup.md) - passo a passo pra rodar o
  PyRetro direto no Android. **Histórico:** a trilha foi descontinuada em
  22/09/2026 e o passo a passo nunca foi testado no aparelho.
