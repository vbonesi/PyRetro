# Changelog

Mais novo primeiro, só o ciclo atual (do parecer técnico de 21/12/2026 em diante). O que veio antes está em
[`historico/`](historico/): [01/11 a 15/12/2026](historico/changelog-2026-11-a-12.md) e
[31/07 a 31/10/2026](historico/changelog-2026-07-a-10.md), onde ficam as datas citadas no código e nos outros docs
("ver docs/changelog.md 27/08").

## 24/12/2026 — Falhas na nuvem, Android 1.2.7 (Claude)

- Cada aparelho publica as suas 50 falhas mais recentes em `falhas/<aparelho>.json` na nuvem, só quando mudam, e mostra as
  dos outros: no PC, em Mais › Diagnóstico; no celular, em Situação (`core/falhas.py`, `CloudFalhas.kt`). Fecha a parte da
  nuvem do A0.
- O PC publica a cada 15 min; o celular, ao abrir ou voltar ao app e na rotina em segundo plano. Não conseguir publicar não
  entra no registro: sem rede, cada tentativa viraria uma falha nova.
- `/api/diagnostics`, feito para copiar e enviar, continua sem as falhas.
- Android 1.2.7 (code 136). Compilada, com testes e lint. **Não instalada: o celular não estava no cabo.**

## 24/12/2026 — BIOS e ROM de outro console na Saúde do acervo (Claude)

- A conferência da Saúde passou a olhar as **BIOS deste PC** (`core/bios.py`), pelo MD5 da `System.dat` da libretro: PS1 (as
  três regiões), PC Engine CD e a escolhida no PCSX2. No Arcade só entra a BIOS que algum jogo do Drive pede, comparada
  arquivo a arquivo com o DAT do FBNeo. BIOS dispensável (Game Boy, Mega Drive…) só aparece se estiver lá e for a errada.
- **ROM no sistema errado** agora reconhece mais 33 consoles e acessórios, a maioria fora do PyRetro (Saturn, GameCube,
  Wii, DS, 3DS, Dreamcast, 32X, Atari…). Famicom Disk System, Satellaview, Sufami Turbo, SG-1000 e SuperGrafx valem como
  do sistema que os abre. Trilha de áudio igual em vários consoles não acusa disco trocado.
- BIOS com problema dá selo vermelho no PC e não vai para o celular, que tem as dele.
- Rodado com o acervo real: 791 ROMs, nenhuma no sistema errado e nenhuma BIOS com problema.

## 23/12/2026 — Ensaio de restauração (Claude)

- `retrosync.py ensaio-restauracao` baixa da nuvem o snapshot mais recente da Biblioteca e uma amostra de saves para uma
  pasta temporária, confere os hashes e registra a data do ensaio que passou. Sem `--apply`, só diz o que baixaria.
- `/diagnostics` avisa quando nenhum ensaio passou, quando o último tem mais de 30 dias e quando há mudança da Biblioteca
  ou save deste PC sem envio há mais de 24 h (olhando só o disco).
- Testado em fixtures e, com autorização, nos dados reais: passou com 2.333 jogos na Biblioteca e 10 de 398 saves
  conferidos. `pyretro-gui` reiniciado.
- O primeiro push quebrou o lint da CI (um import sem uso no teste); corrigido, com os dois arquivos novos formatados.

## 23/12/2026 — Sair durante a busca do save conferido no celular (Claude)

No aparelho, com a 1.2.6: tocar em Jogar e sair durante a busca não abre o emulador, a volta mostra "Jogo não aberto" sem
oferecer tempo, e saves e estados ficaram iguais (MD5). Faltam save novo do PC, modo avião, rede ruim e Cancelar.

## 23/12/2026 — Menos passos até os jogos instalados (Claude)

- Chegar a um jogo da Steam instalado eram 6 toques mais a procura entre 215 cartões (29 instalados). Agora a tela Sistemas
  tem a fileira **Neste PC**, com os abertos por último primeiro (um jogo recente fica a 3 toques), e a grade de um sistema
  tem o chip **Instalados**, já ligado quando há algum. Só `gui/static/`: não precisa reiniciar o serviço.

## 23/12/2026 — Teclado nos emuladores do PC (Claude)

Ajuste na máquina, sem código: RetroArch sem atalhos soltos perigosos; N64 com o analógico nas setas; PCSX2 e PPSSPP salvando em
F2 e carregando em F4, como o RetroArch; Switch 2 com um perfil "Teclado" para carregar à mão e sem F6 reiniciando. Falta
conferir jogando.

## 22/12/2026 — Sair durante a busca do save não conta partida, Android 1.2.6 (Claude)

- Na 1.2.5, sair do PyRetro durante "Trazendo o save mais novo" deixava uma sessão de jogo ativa sem o jogo ter aberto, e
  depois podia oferecer um tempo que não existiu. Agora o jogo só abre com o app na frente; na volta, o aviso "Jogo não
  aberto" oferece Jogar de novo (`GameSaveSync.depoisDaBusca`). Achado por leitura do código, em revisão do PR #7.
- Android 1.2.6 (code 135). Compilada, com testes e lint. Instalada no celular (o app abre). **A correção não foi
  conferida no aparelho.**

## 22/12/2026 — Save mais novo antes de jogar, Android 1.2.5 (Claude)

- Pedido do Victor (tudo sincronizado na hora de jogar): ao tocar em Jogar, o app traz da nuvem o save mais novo do jogo
  antes de abrir o emulador, e só abre quando a sincronização termina (abrir antes deixaria ela gravar o save com o
  emulador aberto); sem conta ou PSP abre direto, sem rede abre com o save que tem, Cancelar não abre. Num conflito,
  pergunta: Ver saves ou Jogar assim (`GameFlows.play`, `GameSaveSync.conflitoAntesDeJogar`).
- Textos que ainda citavam o notebook como outra ponta dos saves agora citam a nuvem.
- Android 1.2.5 (code 134). Compilada no PC, com testes e lint, e instalada no celular em 22/12 (o app abre). **O save antes de
  jogar ainda não foi conferido no aparelho.**

## 22/12/2026 — Respostas do Victor sobre os docs (Claude)

- Adicionar jogo novo busca no IGDB pelo notebook, também no celular (`nuvem.md` dizia que o cadastro usava só a Biblioteca local).
- Item 1 do plano de evolução (identificação por hash): o reconhecimento de cartuchos e discos foi feito pela Saúde do
  acervo; o MD5 das BIOS e os DATs dos demais sistemas seguem abertos no roadmap.
- Plano da auditoria de 09–10/12 foi para `docs/historico/`; no roadmap ficou só o que depende do Victor (1.17 e as 4
  dúvidas do lote D); os demais pesados já tinham saído nos lotes E5 a E7.
- Homologação física do plano de 09/11 já feita: a tabela saiu do roadmap e foi para `historico/roadmap-concluido-2026-12.md`.

## 22/12/2026 — DS fora do código; Android 1.2.4 (Claude)

- O Victor tirou DS, 3DS, GameCube e Wii do acervo. Saem o `[systems.NDS]` do `config.example.toml`, o DS do lançador do PC,
  do cartão de Sistemas, do filtro "Onde jogar", do Sortear "Entre gerações" (agora PS1, PS2 e PSP) e a configuração do
  melonDS em `tools/configure_xbox.py`. O texto da plataforma ("Nintendo 3DS", "Game Cube"…) não vira mais console do card.
  Os nomes seguem nas tabelas de identificação, como manda `docs/sistemas.md`.
- Android 1.2.4 (code 133): sem o core do DS, a pasta `Nintendo DS`, a playlist e o cartão do DS; "Entre gerações" igual ao
  do PC. Compilada no PC depois do merge, com testes e lint; APK enviado ao Victor para instalar, **não conferida no
  aparelho**.
- Ajuda da CLI: `sync` só faz capas e `heavy-roms` aparece na lista de comandos.

## 22/12/2026 — `heavy-roms --send` e `--download` só copiam com `--apply`; docs enxutos (Claude)

- `heavy-roms --send` e `--download` copiavam na hora, sem `--apply`, contra o princípio de que todo comando só simula.
  Decisão do Victor: exigir `--apply` (PR #4, `tests/test_heavy_roms_cli.py`).
- Docs enxutos (PR #3): changelog de 01/11 a 15/12, itens feitos do roadmap e o README do Android por versão foram para
  `docs/historico/`; comandos da CLI em `docs/cli.md`.
- Depois do merge: `heavy-roms --send` sem `--apply` simula mesmo sem o celular conectado (apontamento da revisão do PR #4);
  a ajuda do comando deixou de citar os sistemas que saíram. 845 testes Python.
- `tools/formatar-mexidos.sh --check` passa a falhar quando há Kotlin mexido e falta o `ktlint` (correção prometida no
  PR #2, fechado porque os commits dele já estavam no `main`).

## 22/12/2026 — PS1 baixa no celular, Android 1.2.3 (Claude)

- A ficha de PS1 oferece "Baixar para este celular" e depois "Jogar neste celular", como nos sistemas retrô. PSP e DS seguem sem download: não há ROM
  deles no Drive.
- "É retrô" e "o celular baixa" eram a mesma lista; agora `OndeRoda.BAIXA` é à parte. Grupos do Sortear e posse não mudam; o filtro "Neste
  aparelho" passa a contar o PS1.
- Code 132, instalado e conferido: Toy Story Racer baixado pelo app com MD5 idêntico, aberto no SwanStation em 5x. 311 testes do Android.

## 22/12/2026 — Teste no aparelho, Android 1.2.2 (Claude)

- **1.2.1 conferida com teclas:** selo em Sistemas, botão e painel da Saúde, B, ficha e volta. Ficha de PS1 sem DuckStation e sem texturas.
- **1.2.2 (code 131), instalada; selo conferido em retrato e paisagem, volta do foco em retrato:** o selo saiu de cima do logo e foi para a linha da contagem; voltar de um jogo aberto pelo
  painel da Saúde cai nele (o `focusRestorer` da grade desviava para o último card focado); a ficha de PS1, PS2, PSP e DS dizia "Sem ROM no Drive" mesmo com a ROM lá, e agora
  diz "Não baixa neste celular"; frase truncada corrigida na tela de texturas.
- **PS1 do celular em 5x** (era 1x), medido no Gran Turismo 2 com o CRT: 2.801 quadros em corrida, 13 atrasados, nenhum perdido, GPU perto de 80%.
  Um estado gravado em 1x abre em 5x.
- "Entre gerações" do Sortear do PC deixa de procurar 3DS, GameCube e Wii; Manutenção não promete mais sincronizar saves.

## 22/12/2026 — Limpeza dos sistemas aposentados, Android 1.2.1 (Claude)

- [`docs/sistemas.md`](sistemas.md) passa a ser a referência do que está em uso e do que saiu, com data e motivo.
- **PC:** saiu o comando `emu-sync`, com a tela e as rotas dele: só levava saves do PS2 ao AetherSX2 do celular, que não está instalado.
  Era o último uso do modo Termux. Saíram também o DuckStation do perfil de controle e do foco de janela, e GameCube, Wii e 3DS do
  `config.example.toml` e do rótulo "Entre gerações".
- **Android 1.2.1 (code 130), instalado no mesmo dia:** sem "Abrir DuckStation" e sem "Texturas HD" na ficha de PS1.
- Guias de emuladores e de armazenamento reescritos só com o que vale hoje; README, modo TV, nuvem e saves de PSP corrigidos. Treze
  documentos encerrados e o levantamento de agosto foram para [`historico/`](historico/README.md).
- Os nomes dos sistemas antigos ficam nas tabelas de identificação: reconhecem jogos de coletânea e "joguei em".

## 22/12/2026 — Saúde do acervo no celular, Android 1.2.0 (Claude)

- Cada sistema do app mostra o mesmo selo do modo TV (✓, ! ou ✗). Dentro de um sistema com pendência, o primeiro botão diz o motivo e abre a lista:
  o que fazer em cada caso e os jogos, que levam à ficha. Embaixo, a data da última conferência.
- Quem confere continua sendo só o PC. Ele publica um resumo em `saude/resumo.json` na nuvem quando algo muda (`core/saude.py:publicar`); o app lê ao
  abrir e guarda uma cópia, que vale sem internet (`CloudSaude.kt`). O celular não lê ROM nenhuma para isso.
- Com o serviço ligado, o PC verifica a cada 15 minutos se há resumo novo e faz a conferência diária mesmo sem ninguém abrir Sistemas (sem baixar disco).
- 845 testes Python e 310 do Android.

## 22/12/2026 — O selo de Sistemas diz qual é o problema (Claude)

- Dentro de um sistema com "!" ou "✗", um botão ao lado da ordem diz o motivo ("! 3 ROMs sem cartão"). Ele abre a lista dos jogos com o que fazer
  em cada caso, e cada jogo leva à própria ficha; voltar devolve o foco ao botão. Antes o selo só apontava, sem explicar.
- Mais › Saúde do acervo também passa a dizer o que fazer em cada seção.

## 22/12/2026 — Saúde do acervo também nos discos, no PC (Claude)

- Mais › Saúde do acervo passa a conferir os jogos em disco (ISO e CHD) de PS1, PS2, PSP e PC Engine CD, pelas listas do Redump.
- ISO: reconhecido pelo MD5 que o Drive já informa. O que nenhuma lista tem é olhado só no começo: tem índice de disco e não está cortado?
- CHD: lido inteiro por `core/chd.py` (CHD v5, sem chdman), com a soma de verificação de cada bloco e o MD5 de cada trilha. Áudio em FLAC pela
  libFLAC do sistema. Bloco corrompido, arquivo cortado ou disco de outro console aparece como suspeita de defeito.
- Usa a cópia deste PC quando é a mesma do Drive; senão baixa para uma pasta temporária e apaga. A conferência automática nunca baixa disco: o que
  faltar aparece em "Discos sem conferir" até alguém pedir a conferência. Cada disco é lido uma vez só, em processo à parte.
- No acervo real: 12 discos, nenhum defeito, 10 iguais ao original do Redump; dois ISO de PS2 têm o tamanho exato do original americano e conteúdo diferente (modificado ou alterado; não dá para saber qual).
- Fora: CUE/BIN, CSO, RVZ e discos divididos. 842 testes Python e 115 do modo TV.

## 22/12/2026 — Conflito de PSP pela pasta inteira, PC e Android 1.1.3 (Claude)

- O conflito de um save de PSP é escolhido uma vez, para a pasta: manter a deste aparelho ou usar a da nuvem, com o aparelho e a data de cada uma.
- Enquanto não se escolhe, nenhum arquivo da pasta sincroniza. Antes, os que não estavam em conflito iam sozinhos e podiam deixar o save com
  metade de cada aparelho.
- O que vem da nuvem é baixado e conferido antes da primeira troca; sem rede, nada muda. O que sai de uso vai para o histórico da pasta.
- Correção: com duas versões na nuvem (os dois aparelhos enviaram ao mesmo tempo), escolher uma podia não encerrar o conflito, em qualquer save.
- Regra em `core/saves_conjunto.py` (`lados`, `resolver`) e `SavesConjunto.kt`/`CloudSaves.resolveFolder`, com os mesmos casos de teste.
- 833 testes Python e 115 do modo TV; no celular, em pasta de teste e com nuvem simulada.

## 22/12/2026 — Save de PSP volta inteiro, PC e Android 1.1.2 (Claude)

- No PSP cada save é uma pasta com vários arquivos. Em Mais › Saves (PC) e Saves por jogo (Android) as versões, o restaurar e o fixar agora são
  da **pasta inteira**; nos arquivos dela sobram só o conflito e o esquecer.
- As trocas feitas juntas viram um ponto, e a pasta volta como estava logo antes delas. Se um arquivo falhar, os já trocados voltam; restaurar
  também se desfaz pela versão que sai de uso. Arquivo criado depois continua lá.
- O emulador grava sem passar pelo histórico: quando não há cópia daquela data, a tela diz qual arquivo vai com a cópia mais próxima.
- Fixar a pasta copia todos os arquivos com a mesma hora. Regra em `core/saves_conjunto.py` e `SavesConjunto.kt`, com os mesmos casos de teste.
- Conferido no celular com um save de mentira e em pasta de teste. 822 testes Python e 114 do modo TV.

## 22/12/2026 — Saves grandes pela nuvem, Android 1.1.1 (Claude)

- Um arquivo de 388 MB nos saves de PSP estourava a memória do app e parava a sincronização do grupo inteiro. O conteúdo dos saves agora passa
  por arquivo temporário, em partes, nos dois sentidos.
- Sincronização com erro em um arquivo atualiza a lista mesmo assim: o que já foi deixa de aparecer como pendente.
- Instalada; sincronização completa feita no aparelho, sem conflito, com hash conferido. 300 testes JVM.

## 22/12/2026 — Saves por jogo no celular, Android 1.1.0 (Claude)

- **Saves por jogo** (era "Saves na nuvem") lista jogos, pendentes primeiro, com a mesma regra do PC (`SavesPainel.kt`). Na ficha de cada um:
  situação de cada save e estado, conflito com aparelho e data de envio, versões anteriores, fixar e esquecer. "Saves" na ficha do jogo abre
  direto os arquivos dele.
- **Fixar versão:** a fixada vira `.pyretro-fixada-…` ao lado do save, fora da conta das 10, da poda e da sincronização. Dá para fixar o save em uso.
- **Restaurar:** o save em uso vai para o histórico antes, e a versão restaurada segue para a nuvem na próxima sincronização.
- Sem internet, a tela mostra os saves do aparelho, e fixar e restaurar continuam funcionando.
- Limites: no PSP, restaurar é arquivo por arquivo; o nome do jogo de PSP só aparece se o ID dele já foi escolhido na ficha.
- Token do Drive vencido no meio da comparação (visto no aparelho): a leitura agora busca outro e repete uma vez, em vez de falhar.
- **Instalada e conferida no celular em 22/12**, com teclas de controle: lista, ficha, fixar, restaurar e volta do foco, com um save de
  mentira; `StorageSmoke` passou. 299 testes JVM. Não exercitados em aparelho: conflito e esquecer pela tela nova.

## 22/12/2026 — Tela única de saves e versão fixada (Claude)

- **Mais › Saves** (era "Saves na nuvem") mostra os jogos, não mais uma lista de caminhos: pendentes primeiro, depois os em dia e, à
  parte, configurações e pastas internas dos emuladores. PSP e PS2 aparecem pelo nome, a partir do serial (`core/saves_painel.py`).
- Na ficha do jogo: o save deste PC, o último envio de cada aparelho, qual é a versão atual da nuvem, conflito com data e aparelho de
  cada lado, versões anteriores e as cópias feitas pela ficha. B volta à lista, no mesmo jogo.
- **Fixar versão (RM2):** a versão fixada não conta nas 10 do histórico nem é apagada pela limpeza. Dá para fixar também o save em uso.
- **Restaurar versão anterior:** o save em uso vai para o histórico antes. Só muda o PC; a próxima sincronização envia, ou mostra
  conflito se a nuvem também mudou.
- Sem rede, a tela mostra o que está no PC, e fixar e restaurar continuam funcionando. Com jogo aberto, nada disso é aceito.
- A leitura da nuvem ficou paralela: a comparação caiu de 21 s para 6 s no acervo real.
- Limites: só PC; estados do celular não aparecem, porque cada aparelho guarda os seus; no PSP, restaurar é arquivo por arquivo.
- 814 testes Python e 113 JS.

## 22/12/2026 — Saúde do acervo, primeira entrega do 1.1 (Claude)

- **Mais › Saúde do acervo** (`core/saude.py`, `/api/saude`): confere as ROMs de cartucho do Drive e mostra suspeita de defeito,
  sistema errado, repetidas, cartão sem ROM, ROM sem cartão e ROM sem capa. Só lê: nada apaga nem renomeia.
- O MD5 vem do próprio Drive. Só se lê o que ele não reconhece: o começo da ROM ou, com cabeçalho (NES, copiador de SNES,
  `.smd`) ou outra ordem de bytes (N64), ela inteira. O resultado fica guardado por MD5.
- **Medido no acervo:** 779 ROMs, 174 originais e 117 traduções ou modificadas (37% reconhecidas), usando as listas No-Intro, TOSEC,
  hacks e homebrew da libretro-database. Quase todo o resto deve ser tradução de fã fora das listas; por isso "não reconhecida" não conta
  como problema. Defeito é só o que a ROM denuncia (vazia, zerada, cortada, sem a assinatura do console): nenhuma.
- **Selo nos cartões de Sistemas:** ✓ conferido sem problema, ! pendência de cadastro ou ROM repetida, ✗ suspeita de defeito ou sistema errado.
  Sistema sem conferência nem pendência fica sem selo.
- **Conferência automática:** ao abrir Sistemas, no máximo uma vez por dia, e depois de atualizar o catálogo do Drive. Não roda com
  jogo aberto; se falhar, espera uma hora. ROM de MD5 já conhecido não é lida de novo: sem novidade no acervo, leva uns 2 s.
- Limite: tradução desconhecida com bytes trocados no meio passa despercebida, porque não há com o que comparar.
- 803 testes Python e 112 JS.

## 22/12/2026 — PyRetro 1.0 (Claude)

- **PC 1.0.0** (tag `v1.0`) e **Android 1.0.0 (code 124)**. Sem recurso novo: é a 0.50.1 com o número do 1.0, assinada com a mesma
  chave, para atualizar por cima sem perder os dados do app.
- README com o que o PyRetro faz e o mapa das telas; primeiros passos do README do Android refeitos (falavam da 0.7).
- O Victor decidiu fechar sem a semana de uso prevista no plano. O que ficou para o 1.1 está no [roadmap](roadmap.md).

## 22/12/2026 — Saves insistem até subir, falhas do PC em arquivo e corte do 1.0 (Claude)

- **Defeito:** ao voltar do jogo, o app tentava enviar os saves uma vez só, já tinha apagado a sessão e descartava o erro. Rede
  fora, emulador ainda gravando o `.state.auto` ou o app encerrado pelo Android deixavam o save só no celular, sem aviso.
  Os estados do DKC2 de 09/12 só subiram em 10/12, e os de 20/12, à mão em 21/12. Qual das três causas agiu em cada dia não dá
  para provar: nada era registrado.
- **Android 0.50.1 (code 123):** `PendingSaves` grava a pendência ao abrir o jogo e só a tira com tudo enviado; `SavesWorker`
  insiste em segundo plano quando há rede; a rotina de 15 min cobre quem não volta ao PyRetro (com o jogo talvez aberto, só
  envia, nunca baixa). Cada falha vai para o registro. Conferido no aparelho com pendência simulada: saiu sozinha e nenhum save mudou.
- **Ciclo real no celular** (Super Darius, sem progresso; estado de teste esquecido depois). Saindo do jogo sem voltar ao PyRetro e
  com o processo dele encerrado, a primeira tentativa falhou sem rede (erro de DNS), ficou no registro e a seguinte enviou, cerca de 2 min
  após sair do jogo. Voltando ao PyRetro, o estado novo chegou em 15 s. Os 17 saves e estados que já existiam ficaram idênticos.
- **PC:** o envio ao fechar o jogo tenta de novo em 30 s, 2 min e 10 min. `core/falhas.py` grava os avisos do servidor em
  `Logs/falhas.log` (uma linha por falha, com rodízio), mostrados em Mais › Diagnóstico; `/api/diagnostics`, feito para
  copiar e enviar, continua sem eles.
- **Conflito e restauração** testados com cópias de um save real: divergência detectada, nada sobrescrito, versão vencida
  guardada e cópia restaurada igual.
- **1.0:** corte registrado no [plano 0.9](historico/plano-0.9-2026-12-07.md). 795 testes Python e 291 JVM.

## 22/12/2026 — Índice de texturas atualizado pela planilha nova (Claude)

- `core/texturas_fontes.json` regerado com a "Texture Packs Archive" de 21/12: 936 → 964 fontes (32 novas: 27 de PS2, 2 de
  PSP, 3 de PS1; 4 saíram, todas de um autor que a planilha pôs na lista negra). Nenhuma das novas é de jogo da Biblioteca.
- `tools/gerar_fontes_texturas.py` não lê mais a aba 3DS: rodar o gerador traria de volta o sistema retirado em 07/12.
- Blood Will Tell: o pacote do catálogo (SLUS-20782, o mesmo código da ROM) passa a casar com "Blood Will Tell - Tezuka
  Osamu's Dororo" na ficha, na lista de texturas e no índice de fontes. Exceção nomeada em `core/texturas.py`
  (`NOMES_COMPLETOS`), porque a regra geral continua sendo nome igual. 790 testes Python e 111 JS.
- Catálogo do Internet Archive conferido: os 352 pacotes seguem lá com o mesmo SHA-1; nenhum pacote novo nos dois itens.

## 21/12/2026 — Parecer técnico, 2º PR: docs enxutos, formatador, pyproject e guarda de caminhos (Claude)

- **Docs (recomendação 4):** as seções superadas do roadmap (estado de 09/11, entregas e encerramentos de outubro, "Status
  atual" de outubro, arquitetura de dois modos, PyRetro Shop) foram para `docs/historico/roadmap-ate-2026-11.md`, e o
  roadmap caiu de 591 para cerca de 170 linhas. As entradas até 31/10 deste changelog foram para
  `docs/historico/changelog-2026-07-a-10.md` (de 5.760 para cerca de 1.050 linhas aqui), tudo do mais novo para o mais
  antigo: as de 28–29/10 e as do Android 0.37.3 a 0.38.1, que estavam no fim, voltaram para a data delas, e o bloco de
  01/08 a 15/09, que estava em ordem crescente, foi invertido. Nenhuma linha se perdeu (conferido linha a linha). Foram
  também para `docs/historico/` a auditoria e a revisão Android × PC de outubro, o plano de melhorias de 28/10 e o plano
  do PyRetro Shop; links ajustados. O CLAUDE.md, fora do Git, não foi mexido.
- **Formatador (5):** `pyproject.toml` com o ruff a 120 colunas e aspas como estão, `.editorconfig` com o Kotlin a 160
  (ktlint, estilo IntelliJ) e `tools/formatar-mexidos.sh`, que formata só o que mudou desde o `main` (`--check` só
  confere). A CI cobra os arquivos Python que um pull request cria. Nada reformatado em massa; só
  `tests/test_public_docs.py`, que este PR mexeu.
- **`pyproject.toml` (7):** assumido que o PyRetro roda direto do checkout (os caminhos de `config.toml`, `cache/` e
  `tools/` partem da pasta do checkout): saíram o script `retrosync` e o build-system; versão 0.9.0 e descrição atual.
- **Privacidade (8):** `tests/test_public_docs.py` recusa `/home/<nome>` com nome que não seja de exemplo; o caminho
  que saiu de `docs/trabalho-em-conjunto.md` no 1º PR teria sido pego. O escopo `drive` do celular e o build de release
  (9) ficaram como decisão do Victor no roadmap; dividir `gui/server.py` e `retrosync.py` (6) segue para depois do 1.0.

## 21/12/2026 — Parecer técnico: CI, 7z declarado e registro de falhas no Android 0.50.0 (Claude)

- **CI:** `.github/workflows/testes.yml` roda os testes Python no 3.11 e no 3.13 (com o `7z` instalado) a cada push e pull
  request, inclusive a guarda de privacidade (`tests/test_public_docs.py`), e o `ruff check .` só com as regras F
  (`pyproject.toml`). Para começar verde: saíram 14 imports, 7 variáveis e 6 f-strings sem uso; `gui/rotas/roms.py` importa
  `queue`, que só aparecia numa anotação. O `tv_apps_mod` de `gui/server.py` ficou (os testes do modo TV o trocam por ali).
- **7z:** `core/organize.py` chamava o `7z` sem conferir se ele existe. Agora, sem ele, o compactado aparece como "precisa do 7z" (era
  "ilegível") e mover recusa com "instale o p7zip", sem tocar em nada; arquivo solto continua normal. O Diagnóstico confere o
  `7z`. Os 5 testes que abrem compactados de verdade são pulados sem ele, com o motivo, e `TestSem7z` cobre o caminho sem ele.
  README: `7z`, `ffprobe` e ImageMagick em Requisitos; Testes explica a CI; `emu-sync`, `wishlist-sync` e `fill-generos`
  documentados em Comandos.
- **Android 0.50.0 (code 122), A0 1ª parte:** `Falhas.kt` grava cada falha no logcat (tag `PyRetro`) e em
  `files/logs/falhas.log` (gira em 256 KB e guarda o anterior); a Situação ganhou "Falhas registradas" com as 50 mais
  recentes. Ligado em abrir jogo e nos avisos de erro do `GameFlows`, download que falha, saves depois do download, esvaziar a
  lixeira de ROMs, sincronização em segundo plano e o serviço da fila. Testes JVM em `FalhasTest`. **Não compilada nem
  instalada** (sessão sem SDK do Android).
- **Docs:** roadmap com o estado do Android (0.49.3 instalada), o histórico do Git reescrito em 11/12, o item de CI fechado e as
  seis recomendações restantes do parecer; um caminho local saiu de `docs/trabalho-em-conjunto.md`. 788 Python (17 pulados).
