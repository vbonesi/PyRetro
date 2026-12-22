# Changelog

Mais novo primeiro. As entradas até 31/10/2026 estão em
[`historico/changelog-2026-07-a-10.md`](historico/changelog-2026-07-a-10.md): é lá que ficam as datas de julho a outubro
citadas no código e nos outros docs ("ver docs/changelog.md 27/08").

Os hashes citados nas entradas de 15/10 a 11/12/2026 são do histórico antigo: o Git foi reescrito em 11/12/2026 (saíram um
atalho do Drive e um pacote de revisão) e todos os commits ganharam hash novo.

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

## 15/12/2026 — 🔄 Steam cria o card completo (Claude)

- O 🔄 Steam criava card só com nome e gênero: sem data, desenvolvedora, sinopse nem `onde_roda`, e a capa não ia para a nuvem. Agora, depois de gravar a lista, cada card cru (só com a marca da Steam e sem esses três dados) é completado como no "Adicionar jogo" e a capa entra na fila da nuvem. O jogo é achado no IGDB pelo número da loja; sem ele, pelo nome, só se houver um único candidato igual. A página da Steam cobre o que o IGDB não tem (`core/adicionar.py`: `preparar_desejo_steam`, `completar_desejo_steam`).
- O gênero do IGDB substitui o da Steam só no card cru e se ninguém o mudou. IGDB fora do ar não perde nada: o card fica cru e o próximo 🔄 tenta de novo. Se já houver outro card do mesmo jogo, o job avisa.
- Sinopse que a Steam só tem em inglês sai em "faltou" como `sinopse_pt`; códigos HTML (`&quot;`) são convertidos; nome novo perde ™ e ®. A linha de comando (`wishlist-sync`) ainda cria o card cru, e o 🔄 seguinte o completa. Ensaiado numa cópia da Biblioteca com a Steam e o IGDB reais. 785 Python.

## 15/12/2026 — Desejo da Steam não cai mais em card de ROM (Claude)

- O 🔄 Steam casava o Battletoads da Steam (2020) com a ROM de NES de mesmo nome e punha a marca da Steam nela. Agora o desejo da Steam, como o da PSN, não entra em card com fonte `rom:`: casa com um card que não é ROM ou cria o seu (`core/biblioteca/desejos.add_to_wishlist`). Card "Battletoads" (Steam, 2020) criado pelo Adicionar jogo. Teste em `tests/test_library.py`.

## 15/12/2026 — "Adicionar jogo" não troca o IGDB de uma coleção pelo de um item dela (Claude)

- Adicionar pelo celular um jogo que é nome alternativo de uma coleção (Darkstalkers na Capcom Fighting Collection do Switch) caía em "Atualizar o card existente" e gravava na coleção a pesquisa do IGDB do item (id, nome e `onde_roda`). Esse id é usado para achar duplicatas, unir cards e casar ports do RecompLauncher. Agora, quando o card achado já aponta para outro jogo do IGDB, `core/adicionar.aplicar` só grava a posse (fonte, quero/tenho/joguei): dados, capa e pesquisa ficam os do card. Teste em `tests/test_adicionar.py`.
- A Capcom Fighting Collection voltou ao IGDB 191745 pelo diário. Nenhum outro card teve o IGDB trocado assim. 772 Python.

## 14/12/2026 — "Adicionar jogo" publica a capa na nuvem na hora (Claude)

- A capa de jogo adicionado só ia para a nuvem quando o modo TV a exibia pela rota de capas; o celular ficava sem ela (Inside e as 7 coletâneas de 14/12, publicadas à mão). Agora `/api/adicionar/aplicar` põe a capa na fila de fundo da nuvem logo depois de gravar, sem atrasar a resposta e sem derrubar o "Adicionar" se a nuvem falhar. Conferido: nenhum card com capa local ficou sem ponteiro na nuvem. 771 Python.

## 14/12/2026 — Busca do modo TV avisa o que está na outra lista (Claude)

- A busca fora dos Desejados só olhava a Biblioteca: um jogo adicionado sem loja (vai para Desejados › Sem loja) não aparecia. Agora o resumo da busca mostra "Também nos Desejados: N" (ou "Também na Biblioteca: N" nos Desejados), e o botão abre a outra lista com a mesma busca. Conferido no modo TV com o Inside e com "mega man" (9 na Biblioteca, 5 nos Desejados). 111 JS.

## 14/12/2026 — Revisão r3: B2–B5 e B9 no PC e no modo TV (Claude)

- **B2:** falha no token da PSN mostra só as chaves da resposta da Sony; o corpo vai ao log. **B3:** mensagens de erro para a tela tiram o nome do remoto do rclone. **B4:** o Diagnóstico de saves lembra a mesma união de manifestos ilegíveis que bloqueou a sincronização, e `LAST_SAVES` é trocado inteiro. **B5:** linha da nuvem ainda não conferida mostra "?" e "ainda não conferido" (não ✓); data quando não é de hoje. **B9:** item retrô iniciado e não finalizado dentro de uma coleção protege a ROM de Apagar e Remover. 770 Python e 110 JS.

## 14/12/2026 — Android 0.49.3 (code 121): B6, B7, B8 e foco da Lixeira (Claude)

- **B6:** a Situação só troca o aviso de manifesto de saves ilegível quando todos os grupos foram lidos; falha de rede ou de pasta mantém o aviso anterior. **B7:** trocar ou desconectar a conta Google esquece o índice do Drive (`drive-index:*` e `drive-index-at`), que a próxima sincronização relê. **B8:** `Plataformas` (cópia de `core/plataformas.py`: "PS1", "PS2", "3DS", "PlayStation 1", "Famicom"…) alimenta `OndeRoda.sistemaDaPlataforma` e a plataforma retrô das entradas de coleção. **Foco:** voltar da Lixeira (ou de outra ferramenta de Opções que sumiu) cai no botão que ocupa o lugar dela, não em "‹ Voltar". Compilada, não instalada.

## 12/12/2026 — Tirar jogo da coleção; Android 0.49.2 (code 120) (Claude)

- **Tirar da coleção:** jogo que entrou numa coleção por engano volta a ser card próprio (`core/edicoes.py:separar`, rota `/api/colecao/separar`). O card volta da cópia guardada na entrada (`registro`), com o progresso que a entrada ganhou depois; o ID sai dos `ids_antigos` da coleção e as sessões de jogo dele saem dela (nos dois, o tempo contaria em dobro). Favorito, "joguei em" e posse de loja ficam na coleção. Entrada só de nome (sem card guardado) não sai.
- **Modo TV:** botão "Tirar da coleção" em cada linha de "Jogos da coleção" que veio de um card; o segundo A confirma.
- **Android 0.49.2:** em "Jogos da coleção", "▸ Tirar jogo da coleção" lista as entradas separáveis; o segundo toque confirma. A separação é local e vai pelo diário (coleção e card novo juntos, o card como `add`). Compilada, não instalada.
- Dados: Aladdin (NES, Master System, GBA) e The Lion King (NES) saíram das coleções da Disney; Mortal Kombat de Master System saiu do Mortal Kombat: Legacy Kollection (não fazem parte delas).
- 766 testes Python, 110 JS e JVM (Edicoes.separar) passando.

## 11/12/2026 — Android 0.49.1 (code 119): voltar da Situação (Claude)

- Voltar da Situação devolve o foco ao botão Situação da tela que a abriu (Sistemas, Biblioteca, Busca, Desejados, Tem port no celular, Início), em vez de cair no 1º cartão. Instalada e conferida com o controle; a volta de "Abrir downloads" para a Situação e de um cartão para Sistemas seguem iguais. 272 testes JVM.

## 11/12/2026 — Auditoria, rodada 3: Python, modo TV e Android 0.49.0 (code 118) (Claude)

- **Erros na tela:** passam por um ponto só. Mensagem escrita pelo PyRetro aparece limpa (sem a pasta do usuário; do rclone, só a primeira linha útil); erro inesperado vira "Falhou ao …; detalhes no log." e o detalhe vai para o journal.
- **"Apagar" da ficha** protege, como o "Remover…", jogo iniciado e não finalizado (além do ★ Favorito), com o mesmo motivo na tela.
- **Catálogo:** o do modo TV é atualizado no fim de cada download, organização e sessão de jogo (antes podia ficar até 30 s velho); o de arcade na nuvem é reconferido uma vez por dia.
- **Saves e unificar:** manifesto de saves apagado no meio da leitura não bloqueia mais a rodada (PC e Android); unificar não troca mais nota 0; tempo de jogo de item de coleção recusa texto inválido.
- **Ilegíveis à vista:** segmento do diário e manifesto de saves que não deram para ler aparecem no Diagnóstico e em Saves na nuvem do modo TV (`/api/diagnostics`, chave `cloud`) e na Situação do Android, com contagem no botão; a prévia de saves diz qual aparelho está ilegível e o que fica bloqueado.
- **Modo TV:** o "Continuar" guardado no navegador traz só chave, nome, capa e plataforma, e a ficha abre pelo jogo inteiro; "Saves na nuvem" avisa que a comparação pode levar até meio minuto; o Diagnóstico mostra o nome de cada verificação.
- **Android 0.49.0:** a Busca não tira o foco do campo no meio da digitação; girar a ficha mantém o foco no mesmo botão; voltar de uma ferramenta (Lixeira incluída) ou de uma página aberta pela Situação devolve o foco ao botão que a abriu. Conectar outra conta Google troca o token guardado e esquece as pastas da conta anterior. O VACUUM do diário roda só com o app fora da tela. Banco gravado por versão mais nova mostra um aviso em vez de fechar o app. Instalada e conferida com o controle (foco da Lixeira, Situação, Busca e giro da ficha); a compilação final, que só troca "⚠" por "Atenção:" nos avisos, não foi instalada (celular desconectado).
- **Código:** normalização de nomes em `core/nomes.py` e tabela de plataformas em `core/plataformas.py`, sem mudar nenhum casamento; `core/library.py` dividido em `core/biblioteca/` (registro, fontes_loja, desejos, rom_link, capas_loja), de 1.840 para 340 linhas, com os mesmos nomes importáveis.
- 762 testes Python, 110 JS, 272 JVM. Revisão da rodada 3 sem bloqueio; f-strings do servidor voltaram a valer no Python 3.11.

## 11/12/2026 — Android 0.48.1 (code 117) (Claude)

- Ficha sem ação principal (card só "joguei", por exemplo) abre com o foco em "☆ Favoritar", não em "‹ Voltar"; ↑ continua levando ao Voltar. Instalada e conferida com o controle (FIFA 14 no Xbox 360; ActRaiser 2 segue abrindo em "▶ Jogar neste celular").

## 11/12/2026 — "Joguei em" com celular, retrô, pirata e grátis; Android 0.48.0 (code 116) (Claude)

- "Joguei em" aceita as vias pirata, grátis e emulação, e as plataformas Xbox 360, celular e os sistemas retrô (PS1, PS2, PSP, DS, arcade, NES, SNES, Mega Drive, Master System, Game Gear, GB, GBC, GBA, N64, PC Engine). `onde_roda` e o IGDB não mudam.
- Jogo comprado na loja do celular é "tenho" (fonte `celular`, pela rota `jogar` com a plataforma `celular`).
- Tela Sistemas: cartões novos Celular (entre os modernos) e Xbox 360 (no retrô, some quando vazio); o "joguei em" de um sistema põe o jogo no cartão dele. Filtro "Joguei" na Biblioteca e chip "Joguei" na grade do sistema, no modo TV e no Android; no Android, o chip "Tenho" deixa de incluir os jogos "joguei".
- Android 0.48.0 lê o "joguei em" e a fonte `celular`, e a ficha mostra "Já joguei no …". Compilada, testes JVM e lint verdes; instalada e conferida com o controle (cartões Celular e Xbox 360 em Sistemas, filtros Tenho/Joguei e ficha "Já joguei no …").
- **Dados:** os cards "joguei" sem posse ganharam a plataforma e o jeito como foram jogados; nenhum ficou fora de Sistemas. 734 testes Python, 105 JS.

## 11/12/2026 — Decisões da auditoria e Android 0.47.3 (code 115) (Claude)

- **PC:** jogo com ★ Favorito no modo TV não pode ser removido por "Remover…" (PC, Drive ou os dois) nem pelo "Apagar" da ficha; a tela diz o motivo. `.pyretro-history` dos saves guarda as 10 versões mais recentes de cada arquivo.
- **Limpeza:** saíram de `tools/` as 12 ferramentas de rodada única de novembro, as rotas `onde-roda/` que só elas usavam (`unificar`, `reparar-edicoes`, `retro-moderno`, `limpar-roms`, `ajustar`, `pesquisa`) e o código que ficou sem uso. `onde-roda/migrar` ficou (único caminho que junta cards repetidos só de desejo).
- **Android 0.47.2:** remover a ROM "Só deste celular" apaga o arquivo de vez, como a ferramenta Espaço; a remoção do Drive continua indo para a lixeira do Google. A Lixeira de ROMs só aparece enquanto sobrar algo das versões antigas. O histórico local de saves, estados e playlists (`.pyretro-previous-*`) guarda as 10 versões mais recentes de cada arquivo.
- **Android 0.47.3:** foco do controle volta ao mesmo jogo nos Destaques ao sair da ficha e fica no botão ao marcar/desmarcar favorito, port, fixar e progresso; ↑ a partir da barra com os Destaques rolados não fecha mais o app. **Instalada** no celular (a 0.47.1 migrou o diário v1→v2 sem erro) e conferida com o controle; a remoção que apaga de vez e a Lixeira sem itens antigos não foram exercitadas no aparelho. Falta: foco ao voltar da Lixeira cai em "‹ Voltar".
- **Dados:** aplicadas as correções da auditoria aprovadas pelo Victor (A e B, 398 itens; dúvidas C, 72 itens), com backup e diário publicado; cards de 2.341 para 2.322. Restam 4 dúvidas que dependem dele.
- **Wishlist do Xbox pela regra:** 42 desejos saíram do Xbox (32 ganharam a marca do PS4, 1 a do Switch, 9 já tinham a do PS4); a lista caiu de 133 para 91. O Victor tira da loja à mão.
- 725 testes Python, 104 JS, testes JVM e lint verdes.

## 11/12/2026 — Auditoria, lote E5: correções da revisão, servidor dividido e regra única de fusão (Claude)

- **Correções da revisão da rodada 1:** unificar um item numa coleção não leva mais IGDB, port nem "quem" do item para o card; no Android, uma falha comum de download não para a fila e os seguintes continuam (**0.47.1, code 113, compilada, não instalada**); no modo TV, Enter segurado não clica de novo num botão (o "Comprado" não se confirma sozinho).
- **Servidor:** rotas GET e POST saíram do `gui/server.py` para `gui/rotas/`, por área, com a trava da Biblioteca declarada em cada rota. Corpo inválido dá 400; "Criar o que falta" e `/api/setup/apply` viraram POST com CSRF; `/library-images/` serve só imagens da pasta de capas.
- **Fusão de cards:** uma regra só em `core/fusao.py`; juntar não troca mais nota 0 pela do outro card.
- **Dados e arquivos:** gravação atômica única (fsync e temporário de nome único); Organizar grava a marca da capa sob a trava; tempo jogado só aceita horas:minutos[:segundos]; apagar no Drive sempre pede a lixeira ao rclone; ROMs sem arquivo mostram a data do catálogo e recusam aplicar com catálogo velho ou sistema vazio; a CLI faz a rede fora da trava e o `wishlist-sync` segue a regra do servidor.
- **Saves na nuvem:** escolha desconhecida ao resolver é recusada; com o manifesto de outro aparelho ilegível, um save que não mudou não é reenviado (igual ao Android).
- **Wishlist da Steam:** apelido que é nome vigente de outro card não segura o desejo; sistema sem plataforma explica o que falta.
- **Modo TV:** o catálogo traz em `tracking.jogar` o estado que a regra dá; voltar do navegador com fichas empilhadas volta à anterior e fecha os painéis de dentro. O plano 0.9 cita os quatro arquivos de Ferramentas.
- 726 testes Python e 104 JS. Ficaram para depois: mensagens de exceção cruas (2.4), diário ilegível no Diagnóstico e status dos saves com manifesto ilegível; esperam decisão do Victor: "fixado" protege da remoção (1.14), limite do histórico de saves (3.4) e ferramentas de rodada única em `tools/` (4.7).

## 11/12/2026 — Android 0.47.0 (code 112): auditoria, lote E6 (Claude)

- Diário e Biblioteca numa só conexão SQLite por processo; o estado do diário passou a ser guardado por registro (banco v2, migrado do formato antigo sem perda) e as linhas já publicadas são compactadas. Sincronização sem novidade não grava nada; edições gravam só o jogo alterado.
- A Biblioteca é lida uma vez por recarga e montada fora da thread principal (Desejados incluídos); contagem de pendências e pré-busca de capas fora da tela, com pausa de 30 min entre pré-buscas.
- Foco: o Início volta à última fileira usada; Sistemas começa no primeiro cartão.
- Download confere o espaço da cópia final e avisa quanto falta; a publicação lê o arquivo 3 vezes em vez de 5.
- Remover, apagar ou restaurar ROM atualiza a playlist do RetroArch (com a atualização automática ligada); a remoção não segura mais a trava global durante o Drive.
- Token do Drive reaproveitado por 5 minutos; sessão de jogo divergente diz o jogo e os tempos.
- Compilada, testes JVM e lint verdes. **Não instalada** (celular desconectado); no aparelho segue a 0.46.0.

## 11/12/2026 — Modo TV: auditoria, rodada 2, lote E7 (Claude)

- Ficha em duas colunas com capa grande; Sistemas abre com a fileira "Continuar"; abrir um sistema reaproveita o catálogo já carregado.
- Filtro com Ordem e Gênero no alto, opções em colunas e salto por LB/RB. Biblioteca com uma contagem só e selos sem corte; Ports do RecompLauncher em abas.
- Confirmações ignoram o toque repetido e trocar a capa pede confirmação (dois toques no A). "Marcar port" não aparece em card de console atual sem port marcado; "✕" virou "⊖" nos filtros ativos e em "Tirar da lista".
- Erros de rede em português; console inexistente volta aos Sistemas; `catalog.js` e `tools-pages.js` divididos por tela.
- 102 testes JS; conferido no navegador em 720p e 1080p com teclado. Falta o controle real na TV.

## 10/12/2026 — Auditoria, lote E2: eficiência, testes e repositório (Claude)

- **Repositório público:** saíram do índice o atalho do Insync com e-mail e o pacote antigo de revisão (continuam no disco e no histórico: reescrever ou não é decisão do Victor). O `.gitignore` cobre atalhos do Google, pacotes em `docs/`, Biblioteca, bancos, saves, backups e segredos, e o teste de documentos públicos recusa os três casos.
- **Testes isolados:** importar o servidor não liga mais o diário nem a nuvem (um teste podia agendar a sincronização da Biblioteca real); HOME temporário, sem `config.toml`, catálogo de ROMs nem rede (`tests/isolamento.py`); Organizar cria `~/.cache` se faltar. Ordem embaralhada passa; a suíte caiu de 44 s para menos de 30 s.
- **Catálogo e telas:** montado uma vez e reaproveitado enquanto nada muda, JSON grande com gzip, capas com `?v=` guardadas um dia pelo navegador. No notebook: `/api/tv/catalog` de 907 para 194 ms e de 2,5 MB para 510 KB; início e filtros de ~900 para 150–190 ms; catálogo e filtro em paralelo de 2,2 s para 0,5 s. `/api/library` passou de 97 para 130 ms (custo da compressão, 2 MB para 376 KB).
- **Capas e rotinas:** servir uma capa não relê mais a Biblioteca (36–51 ms para 0,05 ms); capa acima de 8 MB é recusada uma vez só; o `config.toml` não é reinterpretado a cada ROM de arcade; os DATs do arcade só são relidos quando mudam (486 para 0,1 ms por ciclo).
- **Wishlist da Steam:** `appdetails` guardado por appid (30 a 59 dias) e fim da busca de capa que ninguém usava. Não medido numa sincronização real; a primeira rodada continua levando minutos.
- **Documentação:** README sem a interface web e sem os comandos `adb` que apontavam para pastas que não existem mais; roadmap com o estado atual.
- 690 testes Python. Nenhum dado da base foi alterado.

## 10/12/2026 — Android 0.46.0 e 0.46.1: correções da auditoria, lote E3 (Claude)

- Fila de downloads volta a rodar como serviço em primeiro plano (a notificação não existia) e a ficha passa de "Na fila" para "Jogar" sozinha. Depois do último arquivo a notificação diz "Sincronizando saves…".
- Girar a tela não recria mais a Activity (derrubava o app durante ação longa) e a tela aberta é guardada no estado salvo.
- Foco do controle deixa de cair em "Sistemas" na Busca, no Sortear, na ficha de coleção e na troca de filtro.
- Com "acesso a todos os arquivos", saves e texturas de PSP voltam a usar a pasta concedida; playlists automáticas continuam depois de mudar o modo de acesso.
- Lixeira de ROMs mostra o espaço ocupado e pode ser esvaziada (com confirmação); os textos de remoção avisam que o espaço só é liberado ao esvaziar.
- Favoritar e marcar port gravam fora da thread da tela e avisam quando a gravação falha; a Biblioteca é lida uma vez por carga e a prioridade da pré-busca de capas é calculada uma vez por jogo.
- 0.46.1: manifesto de saves ilegível não vira vazio nem é sobrescrito; segmento ilegível do diário não impede o envio.
- Conferido no celular com o controle (0.46.0): Sortear, Busca, LB/RB na Biblioteca, coleção, dois downloads (um com o app fora da tela) e giro durante a comparação de saves. Não conferido: esvaziar a lixeira, favoritar/port, playlists após trocar o modo de acesso e save de PSP real.

## 10/12/2026 — Modo TV: correções da auditoria, lote E4 (Claude)

- Ficha volta por camadas, abre com o foco na ação principal e ganha "Jogar" em coleções e edições.
- Listas e contagens batem com o filtro, e o foco fica no lugar quando a tela é redesenhada.
- "Criar o que falta" chama a rota que existe e o link de diagnóstico some no controle. 95 testes JS.

## 10/12/2026 — Auditoria, lote E1: integridade dos dados no Python (Claude)

- **Unir cards não perde mais nada:** o tempo é somado como duração (antes concatenava texto), sessões, favorito, "joguei em", marca de port e IDs antigos passam ao card que fica, e a situação (tenho/quero/joguei) é recalculada. Card com edições ou coleção é sempre o que fica; dois assim não se fundem. Ao unificar, a posse e o desejo de loja do absorvido também passam ao card (a ROM continua só na entrada).
- **Duplicatas:** a lista de desejos casa também pelos nomes antigos (não recria card já unificado) e o card novo já nasce com situação; nome com ™ não duplica entre lojas; `/api/library/track` tira plataforma e fonte do sistema configurado, não do cliente.
- **Nada some calado:** mudança que o diário não registrou fica em `library-journal-pendente.json` e entra na gravação ou sincronização seguinte; segmento ilegível do diário é tentado de novo em vez de pulado; manifesto de saves ilegível não é sobrescrito nem usado para baixar save; essas falhas saem no log do serviço.
- **Segurança:** o servidor recusa `Host` desconhecido (DNS rebinding).
- 670 testes Python. Nenhum dado da base foi alterado; os cards já afetados estão listados no relatório privado da auditoria.

## 09/12/2026 (noite) — Android 0.45.0: acesso a todos os arquivos e ports instalados (Claude)

- **Acesso a todos os arquivos** (`MANAGE_EXTERNAL_STORAGE`, app pessoal fora da Play Store): com a permissão dada, as ROMs são lidas, gravadas e removidas direto por caminho (`/storage/emulated/0/Jogos/<sistema>`, ou a pasta Jogos escolhida no seletor), sem passar pelo provedor de documentos do Android, que em 09/12 travou e devolvia as pastas vazias. Sem a permissão, tudo segue pelo seletor como antes. Opções › Pastas ganhou o botão "Permitir acesso a todos os arquivos" e a linha que diz qual modo está valendo.
- O caminho e o endereço do seletor apontam o mesmo arquivo (`LocalPaths`): fixações, fila, downloads em andamento, playlists e a lixeira antiga continuam valendo depois de ligar o acesso. RetroArch segue recebendo o caminho; o PPSSPP recebe o endereço da concessão da pasta Jogos (um `file://` não pode ser passado a outro app).
- Conferido no celular com o controle: com o acesso ligado, "Neste celular" lista as ROMs, a prévia de remoção do Mario mostra "Celular (1)", a remoção foi para a lixeira (`.pyretro-trash-…` na mesma pasta) e voltou pela Lixeira de ROMs, e o After Burner II (MD) baixou do Drive para `Jogos/MD` e abriu no RetroArch. Os registros novos ficaram `file://`, sem a concessão do seletor.
- **Ports instalados:** em Mais › Tem port no celular, o card mostra "✓ Instalado" quando o APK do port existe no aparelho (pelos apps com ícone já visíveis no `<queries>`, sem `QUERY_ALL_PACKAGES`), o cabeçalho conta os instalados e o botão "Só instalados" filtra. Ao voltar do RecompLauncher, o app avisa o port que chegou e a ficha troca "Instalar no RecompLauncher" por "Jogar o port". Super Mario All-Stars PC Port aparece como instalado; foco do controle conferido (filtro → card, volta da ficha ao mesmo card).
- 226 testes JVM. 0.45.0 (code 109) instalada.

## 09/12/2026 — RL3 no PC: Jogar o port baixa a ROM e abre o port (Claude)

- Super Mario All-Stars PC Port instalado no RecompLauncher do PC (AppImage Linux nativo, sem Proton). Pelo modo TV, "Jogar o port" sem a ROM agora pede "Baixar a ROM e abrir o port ao concluir?", baixa do Drive e abre o port (antes só avisava e focava um botão escondido no menu Mais). Conferido: ROM em `ROMs/SFC`, port aberto, tempo do RecompLauncher (2 min 29 s) lido na ficha. 81 testes JS.
- Falta: Nova 2 Lite no port e voltar ao PyRetro ao fechar.
- Achado: o RecompLauncher tem um controle de teste (MCP em 127.0.0.1, ligado por `RECOMPLAUNCHER_TEST_CONTROL=<token>` e `RECOMPLAUNCHER_TEST_CONTROL_PORT`), que permite instalar e abrir ports sem clicar.

## 09/12/2026 — Android 0.44.4: a barra não volta a Sistemas ao girar (Claude)

- Girar o celular recriava a tela e a barra marcava Sistemas com a subtela de Mais ainda aberta: o destino agora vai no estado salvo. Compilado (218 testes JVM); falta instalar e conferir no celular.
- Barra conferida no celular (retrato e paisagem): segue marcando Mais. 0.44.4 instalada.
- A prévia de remoção "Celular (0)" não era do app: o provedor de arquivos do Android (`com.android.externalstorage`) passou a devolver todas as pastas vazias, e o seletor do sistema mostrava a memória interna com "Nenhum item". Reiniciar o celular resolveu (a prévia voltou a listar o `.sfc`). Liberar o acesso do provedor pelo `appops` não mudou nada e foi desfeito.
- Itens novos: "Acesso a todos os arquivos" no app (ler e gravar `/sdcard/Jogos` por caminho, sem depender da concessão do seletor) e uma lista de ports instalados depois de "Instalar no RecompLauncher".

## 09/12/2026 — Android 0.44.3: foco preso ao descer a lista de ports; primeiro port no celular (Claude)

- 54 jogos marcados com port de fã que tem versão para o celular (os casamentos errados do RecompLauncher ficaram de fora).
- Super Mario All-Stars PC Port instalado pelo RecompLauncher do celular e aberto pela ficha do PyRetro ("Jogar o port") com o controle; o port aceitou a ROM.
- Corrigido: descendo "Tem port no celular" com o controle, o foco às vezes sumia e a tecla seguinte pulava para "Situação". A grade ganhou `focusRestorer()`, como as outras do app. Conferido com o controle em retrato e paisagem, sem nenhuma perda.
- Em aberto: o primeiro "Jogar o port" sem ROM deixou o jogo "Na fila" sem baixar (não se repetiu); a prévia de remoção da ROM baixada pela ficha mostra "Celular (0)".

## 09/12/2026 — Android 0.44.2: foco da lista de ports (Claude)

- Em Mais › **Tem port no celular**, o foco vai ao 1º card ao abrir e ao card de origem ao voltar da ficha (antes caía em "Sistemas" na barra). Commit `27e84b3`; conferido no celular com controle pela sessão-mãe. Sem push.

## 08/12/2026 (noite, 4) — RecompLauncher: uma marca só e o celular primeiro (Claude)

- Sai o selo **Port PC** (modo TV e Android): o selo é o **Port** de `tracking.port`, que o Victor liga em Ferramentas › Ports do RecompLauncher ou no botão da ficha; casamento ainda não confirmado não ganha selo. A dica do selo e a ficha dizem o nome do port de fã e se ele tem versão para o celular.
- **Android primeiro:** entre os ports de um jogo que rodam no PC, ganha o que também tem APK Android (depois Linux e estrelas; o já instalado no PC continua ganhando). Port só de celular não vira o port do PC, mas segue como o do celular. A revisão em Ferramentas lista primeiro os que têm versão para o celular. No Android, **Jogar o port** vem primeiro na fileira de botões da ficha. Android **0.44.1 (code 105)**.

## 08/12/2026 (noite, 3) — Integração com o RecompLauncher (RL0–RL6, plano `docs/plano-recomplauncher-2026-12-08.md`) (Claude)

- O Victor liberou o trabalho antes do 1.0, com o V0 (usar o RecompLauncher) ainda por fazer. **RL0**: achados no plano (abrir um port = `recomplauncher.appimage --play <id>`; o catálogo já traz o pacote Android de cada port; rotas do `recomplauncher://` não achadas).
- **RL1** `core/recomp.py`: lê só os arquivos do RecompLauncher (`cache/pc-catalog.json` e `library.json`, sem rede), casa pelo ID do IGDB e escolhe um port por jogo (o instalado, senão Linux e depois estrelas; ids substituídos fora). O `/api/tv/catalog` ganha `recomp` por cartão. Sem o app, tudo vazio e sem erro. Hoje: 121 cartões pelo IGDB e 124 dúvidas por nome.
- **RL2** Ferramentas › **Ports do RecompLauncher** (`/api/recomp/revisao`, `/api/recomp/marcar`): confirmar, um a um ou em lote, liga a marca `port` e grava `port_recomp` (`id`, `nome`, `linux`, `android`, `android_id`, `pacote`), que vai ao celular pelo diário; desfazer tira os dois. Dúvidas por nome à parte; marca feita à mão aparece como tal. O card e a ficha mostravam **Port PC** (trocado pelo selo **Port** na rodada seguinte). Nenhum port foi confirmado no banco: a escolha é do Victor.
- **RL3** Ficha do modo TV: **Jogar o port** (abre o port instalado pelo `--play`, exige a ROM no PC e mostra o tempo que o próprio RecompLauncher conta) ou **Instalar no RecompLauncher** (abre o app; o nome do port vai na mensagem). Falta o teste com um port instalado e o controle.
- **RL4** RecompLauncher em Mais › Apps (AppImage em `~/AppImages`); linha no `PENDENTE-CONSOLIDAR` do setup. Sem argumento de modo TV até conferir o `--bigpicture`.
- **RL5/RL6** Android **0.43.0** e **0.44.0 (code 104)**, instalada: selos **Port PC** / **Port no celular** e a linha do port na ficha, lista **Tem port no celular** em Mais, botão **Jogar o port** (abre o APK do port pelo pacote, depois de garantir a ROM retrô no celular) ou **Instalar no RecompLauncher** (abre o app dele). Manifesto com `<queries>` do RecompLauncher e da intent de lançador, sem `QUERY_ALL_PACKAGES`. A varredura com controle ficou para depois: celular bloqueado e nenhum port confirmado ainda.
- Port de recompilação não substitui a ROM: nada desta rodada apaga ROM, save ou cartão. Testes: 642 Python, 81 JS e 218 JVM verdes.

## 08/12/2026 (noite, 2) — Port vira marca no cartão do console (Claude)

- Pedido do Victor (ele vai usar o Recomp Launcher no PC e no Android): sai o cartão **Port** da tela Sistemas e a lista `wishlist:port` dos Desejados. Cada jogo fica no cartão do console original e ganha a marca **`port`** (campo booleano do cartão, editável como o progresso): selo "Port" na ficha e no card, botão **Marcar port / Tem port** na ficha do modo TV e do Android. A regra dos cartões (`core/sistemas.py`, `tv/sistemas.js`, `SistemasRules.kt`) e os casos compartilhados foram atualizados.
- Migração no banco: os 25 do Port voltam a `rom:<sistema>` com a marca; marcados também Oracle of Ages/Seasons, Minish Cap, A Link to the Past (GBA), Super Mario Advance 2, Super Mario Bros. e Fatal Frame (PS2), conforme o TXT comentado pelo Victor (32 no total). Saíram os cartões de Super Mario 64 DS e Monster Hunter 2 (sem arquivo). Banco copiado antes, fora do repositório.
- Android **0.42.0 (code 102)**.

## 08/12/2026 (noite) — Ports revistos (Claude)

- Critério do Victor: Port só para o que dá para jogar até o fim (oficial ou port de fã estável), com exceção do muito promissor. Ficam **25**; **16** voltam à ROM do console original (`rom:<sistema>` no lugar de `wishlist:port`, comentário com o motivo), entre eles Battletoads, Super R-Type, EarthBound, Yoshi's Island, DKC3 de GBA, Pokémon Emerald/Ruby/Sapphire e Streets of Rage de Master System. Zelda: Ocarina of Time e Star Fox 64 voltam como ROM de N64. As ROMs não estavam mais na lixeira do Drive: os cards ficam à espera do arquivo. Banco copiado antes, fora do repositório.

## 08/12/2026 — Logos das listas, Mega Drive e carrosséis (Claude)

- Logos (fora do Git, em `PyRetro-Nuvem/logos`): **Mega Drive** redesenhado (letreiro "MEGA DRIVE" largo e inclinado com as listras; o "MD" antigo está em `~/Games/PyRetro/Backups/Logo Mega Drive antigo 2026-12-08/`), **Arcade** = letreiro do MAME, **PC** = escudo do Heroic, e desenho próprio cheio para **Jogando** (controle), **Desejados** (coração com estrela) e **Port** (cartucho → monitor). SVG para o PC, PNG para o celular; nenhum código mudou para isso.
- Modo TV: nos carrosséis, ←/→ andam um cartão na própria fileira (pela geometria, o cartão anterior, já sob a barra, perdia para um botão da barra lateral ou da fileira de baixo); → no último cartão fica parado. Sem `scroll-snap` nos carrosséis de Sistemas (o snap encostava o cartão na borda e cortava o contorno do foco) e com folga lateral para o contorno.
- Android **0.41.2 (code 101)**: nas pontas dos carrosséis, → no último cartão não foge mais para a barra de baixo; ← no primeiro só sai em paisagem (para a barra lateral). Instalada; a varredura com controle depois da instalação não terminou (o celular saiu do USB).

## 07/12/2026 (noite) — 3DS e Azahar fora (Claude)

- Mesmo molde do Dolphin (`8b4baf5`): o 3DS sai do lançamento no PC (`core/play.py`), dos primeiros passos, dos apps do modo TV, das texturas (PC e celular; 7 fontes 3DS do índice), dos saves por ID de título (`game_save_ids`, `save_paths`), do perfil de controle (`tools/configure_xbox.py` não escreve mais o `qt-config.ini`; o modo automático ficou sem arquivo a trocar), do filtro "Onde jogar" e do cartão da tela Sistemas.
- Android **0.41.1 (code 100)**: sem lançar 3DS (Lime3DS/Azahar fora do manifesto), sem pasta/extensões de 3DS, sem saves SDMC, texturas só PSP, sem cartão 3DS.
- Ficam as tabelas de rótulo e identificação ("Nintendo 3DS" em `library`, `edicoes`, `launchbox`, `screenscraper`, `onde_igdb`, `platforms.js`, `PlatformData`), para reconhecer nomes. Nenhum card tinha `rom:3DS` nem plataforma 3DS (0 de 2.343).

## 07/12/2026 — Navegação por sistemas (R1–R7, plano `docs/plano-sistemas-2026-12-07.md`) (Claude)

- **R1** `core/sistemas.py` + `/api/tv/systems`: um cartão por console em três grupos (Modernos: Switch, PS4, Xbox, Steam, PC, Switch 2; Retrô com jogo; Listas: Jogando, Desejados, Port). PC = Epic + GOG + Amazon e o que roda no PC sem loja; Steam tem cartão próprio. Mesma regra no JS e no Kotlin, conferida pelos casos de `tests/fixtures/sistemas_casos.json`.
- **R2** Modo TV abre na tela **Sistemas** (carrosséis); a barra tem cinco destinos: Sistemas, Buscar, Sortear, Adicionar e Mais (Destaques, Apps e stream e Estatísticas foram para Mais).
- **R3** Grade do sistema com a capa em foco ao lado, chips Todos/Tenho/Quero/Jogando/Finalizado (LB/RB) e ordem; 720p e 1080p.
- **R4** Buscar = Biblioteca com filtro; Sortear com os escopos; Adicionar como página marcada na barra.
- **R5** Sem emojis de interface no modo TV e no Android (ícones de traço; glifos ✓ ★ ✎ ✕ ♡ ficam). `tests/test_sem_emoji.py` guarda isso.
- **R6** Logos oficiais fora do Git: `PyRetro-Nuvem/logos/<chave>.svg` (PC, cache em `cache/logos`, cópia a cada 6 h) e `<chave>.png` (Android, `filesDir/logos`). SVG com script/evento é recusado. Sem a pasta, silhuetas.
- **R7** Android **0.41.0 (code 99)** com a mesma navegação em Compose: barra embaixo em retrato, coluna em paisagem; carrosséis, grade com chips, Sortear e Mais. Instalada e varrida com controle (adb, tecla por tecla) em retrato e paisagem: carrosséis, grade com chips, ficha e volta ao mesmo jogo/cartão, Buscar, Sortear, Adicionar e Mais. Corrigidos na varredura: foco voltava ao cartão errado, desejado não abria da grade, cartões altos demais em paisagem, foco do Mais ao voltar. O último "➕" saiu do PC e do Android.

## 06/12/2026 (noite, 2) — loja "Port" nos Desejados e ACA Neo Geo (Claude)

- Nova lista de desejos **Port** (`wishlist:port`, plataforma PC): retrô que ganhou port nativo, recompilação de fã ou relançamento oficial em PC/Xbox. O card mantém a plataforma original e o comentário diz qual port, onde roda e se pede a ROM. Filtro "Loja → Port" nos Desejados (modo TV e Android). Android 0.40.12 (code 98): a ficha do desejo mostra o sistema original e o comentário do port; botão **PS4 · Chiaki** no Início (chiaki-up, `com.gameblabla.chiaki`, que só tem entrada de TV: o app agora cai no `getLeanbackLaunchIntentForPackage`). Validado no celular.
- 41 cards retrô passaram a Port (DK64, Diddy Kong Racing, F-Zero X, SSSV, Pokémon GBC/GBA, DKC2/3, Earthbound, Zelda NES e outros); ROMs na lixeira do Drive. Celeste e Portal 64 ficam.
- Neo Geo do arcade com versão ACA: 8 cards saíram e viraram desejo "ACA Neo Geo: …" no Switch (capa e dados copiados). Windjammers ficou só com a posse do PS4. Ghostlop, Matrimelee e Puzzle De Pon (sem ACA) ficam.

## 06/12/2026 (noite) — limpeza por console e Dolphin fora

- **Acervo enxugado console por console** (decisões do Victor): Wii (12) e 3DS (38) e GameCube (16) extintos; DS só perdeu os dois Kingdom Hearts; PS1 (20), PS2 (11) e PSP (6, com a ROM do Patapon 2) perderam o que tem versão de PC, port de fã ou versão nova; retrô perdeu 57 ROMs com port nativo ou coletânea (N64, SNES, Mega Drive, GBA, GB/GBC, NES). Cards pela rota `onde-roda/apagar`; ROMs para a lixeira do Drive. O que comprar/baixar ficou em TXTs fora do Git.
- **Dolphin removido**: sem GameCube/Wii no lançamento (`core/play.py`), apps do modo TV, primeiros passos, capas nos emuladores, texturas, filtro "Onde jogar" (PC e Android **0.40.9**, code 95), `tools/configure_xbox.py` e `emu_sync`. O backup de saves do Dolphin (`core/pc_backup.py`, `retrosync backup-saves`, rota e botão) saiu inteiro. Na máquina: Flatpak desinstalado com cópia em `Backups/Dolphin PC 2026-12-06/`; setup `f9652ea`.
- 623 testes Python; setup 213.

## 06/12/2026 — Filtro com PS1, PS2, PSP, DS, 3DS, GameCube e Wii (Claude)

- Pedido do Victor: nos Desejados (Quero) não dava para filtrar por esses sistemas; o filtro "Onde jogar" só tinha os modernos e o retrô. Agora `core/consoles.SISTEMAS` entra nas opções (`retro:PS`, `retro:NDS`…), casando pelo código, pela fonte `rom:X` ou pelo nome da plataforma do card (os Desejados vêm sem código). Mesmo no modo TV e no Android **0.40.7 (code 93)**. "Retrô aleatório" continua só com o retrô. Desejados hoje: PS1 66, PS2 55, PSP 39, DS 89, 3DS 37, GameCube 16, Wii 12. 624 Python; JVM e lint ok.

## 06/12/2026 — PS4 remoto (Chiaki) de volta (Claude)

- A pedido do Victor (PS4 desbloqueado): volta o app "PS4 remoto" (chiaki-ng, Flatpak `io.github.streetpea.Chiaki4deck` 1.10.1, reinstalado) no modo TV e a ação "Transmitir do PS4" na ficha. SysDVR continua fora. 624 testes Python.

## 05/12/2026 — Android 0.40.6: voltar da ficha mantém a lista; capas (Claude)

- Abrir um card e voltar fazia a lista recomeçar do topo e perder filtro/busca (Desejados e Busca não tinham memória;
  no toque, a memória de foco ficava vazia e a lista rolava ao primeiro card). Agora cada destino fica num
  `SaveableStateHolder` (rolagem, filtro, busca), o toque também marca o card aberto e a volta só rola se o card estiver fora da tela.
- Capas: 20 cards de PS/PS2/PSP sem ROM tinham perdido a capa (vinha do sistema pela ROM); a capa do `Named_Boxarts` foi
  copiada para a Biblioteca e ligada ao card. Capas que faltavam na nuvem (Grime, Grime II, Wolf Among Us, Re-Volt, Winx Club,
  Spiritfarer, Switch Sports, DQ Monsters, LittleBigPlanet 3, KOF XIII/XIV/XV) publicadas. Twinmotion EDU segue sem capa.

## 04/12/2026 — Celular baixa ROM leve pelo notebook de novo (Claude)

- O celular mostrava "Formato que o celular não abre" para NES, GBA, PC Engine CD e outros leves. Causa: as ROMs leves
  saíram da pasta local do PC (só ficam no Drive), e `/api/mobile/rom/options` só buscava no Drive os sistemas pesados,
  pelo nome exato do item. Agora `core/mobile_roms.py` aceita todo sistema baixável e casa o rótulo sem extensão com o
  único arquivo de mesmo nome no catálogo do Drive (dois candidatos = nada, o celular escolhe pelo Drive).
- Catálogo do Drive em cache (`cache/heavy_catalog.json`) atualizado: estava de 28/11, com ROMs que já saíram.
- 624 testes Python. Sem APK novo: a correção é só no notebook.

## 04/12/2026 — Cards que saem: mal avaliados, datados e hacks (Claude)

- O Victor marcou a lista de candidatos (nunca iniciados, sem nota dele): **157 cards apagados** (124 de ROM, 26 desejados sem loja, 5 de listas de
  desejos das lojas, 2 de Switch sem dump), **124 ROMs (572 MB) na lixeira do Drive**, nenhuma servindo a outro card, sem cópia local nem save.
  Banco: 2.478 registros (depois saíram o mvsc2 e o Easy Delivery Co. do Switch, arquivos na lixeira). Os 5 de loja (Steam/Xbox/Switch) ele tira à mão nas lojas.
- The Gardens Between e Keep Driving (Switch): ROMs na lixeira do Drive, cards passaram de tenho para **quero** (sem fonte `switch`).
- Corrigido `POST /api/onde-roda/apagar`: `fontes` entrou em `CAMPOS_PROGRESSO` e a rota recusava todo card de ROM.

## 03/12/2026 — Mobile e cards unidos (Claude)

- **Mobile:** Android e iOS viraram uma plataforma só, "Mobile" (manifesto de ícones, Sortear e filtro "no celular" aceitam Mobile e o Android antigo). Os 10 cards de celular mudaram para Mobile. Android **0.40.5 (code 91)** compilado, não instalado.
- **Cards unidos** pela rota `onde-roda/unificar`, com aprovação do Victor: FF IX (Steam + PS1); remasters, remakes e coleções sobre ROMs (30 grupos, 41 cards); mesmo jogo entre consoles antigos (34 grupos, 38 cards). BD de 2.681 para 2.602 cards visíveis (962 retrô, 348 intermediários, 1.292 modernos). Nenhuma ROM apagada.

## 02/12/2026 — Switch Lite: fila instalada pelo DBI e conferência de saves (Claude)
- **Instalação:** 12 jogos (Final Fantasy VI, Dredge, Jamestown Plus, Machinarium, Metroid Dread, Dragon Quest III HD-2D, Graveyard Keeper, Hades II, os dois Ori, Nine Sols, Inscryption) com base, update e DLCs enviados pelo DBI em modo MTP responder (35 arquivos, ~32 GB, ~1h20, sem falha) para "Instalação no cartão SD". Conferidos em `InstalledApplications.csv` do DBI: todos presentes na versão do update. DQ III: só o update v131072 (o v65536 é antigo); a pasta `SWITCH/` é mod do Atmosphère, não foi instalada. O KDE (kio) segura o aparelho: `kioclient copy` para o MTP funciona, `mtp-detect` não.
- **Saves:** o Lite só tinha saves de Portal 2, Valiant Hearts e Esquadrão 51; os três idênticos (hash) à última cópia do NPShop no Drive. Os jogos novos ainda não têm save. Nada foi sobrescrito; cópias dos dois lados em `Backups/Saves Switch Lite 2026-12-02/` (`NPShop-antes`, `Lite-antes`).
- **OLED:** `Para-OLED/` no mesmo backup traz passo a passo (BoTW precisa do update 1.6.0 + 2 DLCs antes de abrir o save) e lista dos saves mais recentes do NPShop.
- **Saves, rodada do OLED (02/12):** NPShop limpo a pedido do Victor (Knight Witch e Demons of Asteborg fora; só a versão mais recente de cada jogo; tudo na lixeira do Drive, cópia local mantida). Saves do OLED (perfil único Thici) exportados pelo MTP e comparados por hash com o NPShop: 7 idênticos; Wax Heads e Hello Kitty Island Adventure mais novos no OLED (timestamps dentro do save) e Open Roads novo, os três subidos ao NPShop (zip sem o `.save_meta` original no Open Roads); A Little to the Left difere sem como datar (decisão do Victor pendente). O save do BoTW (NPShop, perfil antigo) foi copiado para o perfil Thici do OLED por MTP (a pasta do jogo estava vazia); falta abrir o jogo para conferir.
- **Lite, segunda fila (02/12):** Super Mario Odyssey, Animal Well, Blasphemous II, Shovel Knight Treasure Trove, Mega Man 11, Rogue Legacy 2, Sea of Stars, Zelda Link's Awakening e Echoes of Wisdom (DKC Returns HD ficou de fora: ~15 GB livres de 107 no SD). Base do Graveyard Keeper reenviado (o do Drive estava sem base). Conferidos no DBI como `[B+U…]` (base+update+DLC). Lições: o DBI aberto pelo Álbum (modo applet) falha de verdade nos .nsz grandes; aberto pelo jogo (segurar R) funciona, mas o `kioclient` acusa "não foi possível gravar" no fim mesmo com a instalação concluída (falso negativo; o DBI instala depois da transferência e o MTP fica sem resposta uns minutos). Conferir sempre pela lista de instalados, nunca reenviar pelo erro.

## 02/12/2026 — Consoles a 85%: posse dos instalados, "quem joga" e fila (E1, E2, E4; Claude)

- **E1 (dados, pela API):** PS4 marcado como tenho no **mesmo card** (sem duplicar; `adicionar` modo `atualizar` grava a fonte `psn` e `jogar` = ps4; o Switch continua em
  `tenhos()` pela fonte `switch`): Live A Live, Dead Cells, Ninja Gaiden Ragebound, Mega Man Legacy Collection 2; Castlevania Requiem pelo "Comprado" da PSN. Detroit, Spider-Man,
  TLOU Remastered, Last Guardian, Heavy Rain e Horizon já estavam como tenho no PS4. Switch sem fonte (Wylde Flowers, Super Mario Party Jamboree, Hello Kitty): `jogar` = tenho
  Switch **e `iniciado`**, porque a regra de 29/11 só sustenta "tenho" com loja oficial, ROM com arquivo ou Jogando. DQ III HD-2D já é edição do card "I and II" (sem card novo).
- **Modelo:** posse em duas plataformas no mesmo card **é suportada** (`onde_roda.tenhos` soma as fontes de posse e o `jogar`); o que não existe é `quero`/Jogando **por console**:
  `jogar` guarda um estado só.
- **E2:** campo `quem` (`victor`/`thici`/`ambos`) em `core/library.py` (editável por `/api/library/edit`), seção `quem` no filtro único (`core/filtro.py` e `tv/filtro.js`; victor e
  thici incluem os marcados como ambos), painel "Quem joga" no Filtro e campo "Quem joga" no ✎ Editar do modo TV. Android: não feito (anotado no Notion). Marcados: Thici nos
  zerados dela, nos Life is Strange e no ACNH; "os dois" em Mario Kart 8 DX, Wonder (Mario Bros.), Jamboree, Crash N. Sane, Yoshi, Graveyard Keeper, Stardew e nos de visita da fila.
- **E4:** card quero de Nintendo Switch Sports (Switch); Overcooked AYCE, Unravel Two e Rayman Legends já tinham card (tenho em PC/Xbox/Switch), então ganharam só `onde_roda.ps4` =
  existe. Fila por console: sem modelo, anotado no Notion.
- **Ajuste do Victor (02/12, tarde):** Crash N. Sane agora é só PS4 (`jogar` = ps4, fonte `psn`; a fonte `switch` antiga continua no card porque nenhuma rotina a retira); Kirby's Return to
  Dream Land Deluxe = ambos; E4 trocado: cards quero de PS4 já existiam (Ghost of Tsushima, God of War, Uncharted 4, Until Dawn, Sackboy), criado LittleBigPlanet 3; Overcooked/Unravel/Rayman
  sem card novo (só `onde_roda.ps4`).
- Testes: 623 Python e 78 JS verdes.

## 01/12/2026 — Encerrar o jogo aberto pelo modo TV, com o controle (Claude)

- **Problema:** com um emulador aberto (PS2, Switch 2…), voltar ao PyRetro pelo botão Guide deixava o controle morto (o modo TV ignorava o pad enquanto `emulatorRunning`) e
  não havia como fechar o jogo por ali; o PyRetro também não sabia de emuladores abertos pela tela de Apps.
- `core/play.py`: o lançador roda em sessão própria (`start_new_session`) e `Sessions.stop()` encerra o grupo inteiro (SIGTERM, SIGKILL depois de 4 s) mais `flatpak kill` do app do
  sistema (`FLATPAK_APPS`; Switch 2 é AppImage e não usa). Fechar a pedido conta como fim normal da sessão (tempo e saves seguem o caminho de sempre), não como erro.
  `focus_emulator()` traz a janela do emulador de volta.
- `core/tv_apps.py`: emuladores abertos pela tela de Apps (`EMULATOR_KEYS`) passam a ser rastreados (`running()`, `stop()`); só vale enquanto o `pyretro-gui` não reinicia.
- Rotas: `POST /api/play/stop` (sessão e apps, com CSRF), `POST /api/play/focus`; `GET /api/play/status` ganhou `apps`.
- Modo TV: atalho fixo **Em jogo: …** na barra lateral e aviso "Jogo aberto" com **Voltar ao jogo** (foco inicial, o seguro), **Encerrar jogo** (dois toques) e **Ficar no PyRetro**;
  o aviso abre sozinho quando a janela do PyRetro volta ao foco com jogo aberto (depois de 8 s da abertura) e ao abrir o PyRetro com jogo já rodando. O pad deixou de ser
  bloqueado por `emulatorRunning` (continua parado sem foco, pelo `blur`).
- Testes: 3 + 2 + 2 Python novos (processo real com filho, SIGTERM ignorado, rota e CSRF) e 1 JS novo (atalho, aviso, confirmação, apps). **Precisa reiniciar o `pyretro-gui`** (e recarregar o modo TV).
  Atalho de segurar o Guide para encerrar o jogo fica como proposta (`pyretro-guide` é do setup).

## Android 0.38.1 — 28/11/2026
- "Neste aparelho" contava 1.005 contra 1.027 do servidor: o app só aceitava `md/gen/zip` no Mega Drive e `sfc/smc/zip` no Super Nintendo, e deixava de ligar ao cadastro os arquivos `.bin` e `.smd` (22 do MD) e `.fig` (Panel de Pon, Jelly Boy, Dragon Quest V/VI, Sailor Moon, DKC3, Mickey Mania…). Agora MD aceita `md gen smd bin zip` e SFC `sfc smc swc fig zip`, como o `config.toml`.

## Android 0.38.0 — 28/11/2026 (S3: filtro único e Sortear desta lista)
- `Filtro.kt` espelha `core/filtro.py`: Onde jogar (Neste aparelho, Switch, Switch 2, PS4, Xbox, PC e cada retrô), Situação (tenho, quero, jogando, não comecei, finalizado), Gênero e Ordem (A–Z, nota, tamanho, plataforma); seções por E, opções por OU; "tenho"/"quero" valem na plataforma moderna marcada. Contagens por opção com as outras seções aplicadas. Favoritos ficou como chave só do app.
- Biblioteca: botão "Filtro (N) ▾" com painel único, fichas dos filtros ativos (✕ e "Limpar"), **🎲 Sortear** em qualquer seleção (nunca sai do filtro, nunca entrada de coleção), atalhos em Ações (Jogar agora aqui, Algo no Switch hoje, Da lista de desejos, Retrô aleatório, Continuar) e último filtro guardado. LB/RB giram pela situação.
- Os seis grupos antigos do Sortear saem da tela (a classe `Grupo` fica só nos testes antigos). `recente` e `tempo` não existem no app ainda; "Desejados" só pelo atalho. Não conferido no aparelho nem contra `/api/filtro` (sem `adb`).

## Android 0.37.3 — 28/11/2026
- **Sincronização travada corrigida:** o `state` do diário (meta) chegou a 7 MB e `AndroidJournalDb.meta` falhava com "Row too big to fit into CursorWindow"; o app ficava em `remote:pc` 28011 (offline para o diário). Agora a leitura é em pedaços (`substr`). Depois do "Sincronizar agora": 28298.
- Reverte a 0.37.2 (ignorar `onde_roda` em linhas de DS/PS2/PSP): o servidor só deixa sem consoles algumas dessas linhas (ex.: Dementium), outras trazem (Air, Bully); o app segue o diário.

## 28/11/2026 (noite) — S3: filtro único e Sortear desta lista (Claude)

- `core/filtro.py`: um modelo de filtro (onde, situação, gênero, texto, ordem) para o servidor, o modo TV e o Android; rotas `GET /api/filtro` (total e contagens),
  `/api/filtro/sortear` (um card da seleção, 404 se vazia) e `/api/filtro/atalhos`. Contrato no plano de 27/11 ("Contrato S3").
- Modo TV: botão **Filtro ▾** com seções e contagens, fichas dos filtros ativos, **Limpar**, filtro guardado por tela, **🎲 Sortear desta lista** em Biblioteca e Desejados e
  página Sortear como grade de cinco atalhos. Saíram os botões Gênero e Console e o sorteio por grupos/ROM sem card. `/api/sortear*` seguem só para o Android 0.37.x.
- Testes: 590 Python e 72 de 73 JS (a falha é a antiga do teste "console").

## 28/11/2026 — S1 e S2: Sortear "dá para jogar no celular" e filtro por console (Claude)

- Novo grupo do Sortear `celular` (ROM retrô no Drive e jogo Android nativo; rota `/api/sortear/celular` com a regra) e campo `consoles` em cada item do catálogo
  (`core/consoles.py`): o filtro "Console" do modo TV lista tudo o que existe no PS4/Switch/Xbox/PC/Switch 2 (tenho ou quero) e cada retrô individual, contando as entradas
  das coleções. Contrato para o Android no plano de 27/11.

## 28/11/2026 — Mesmo jogo: 4 fusões aplicadas (Claude)

- Com o "pode" do Victor: GTA V (Steam + Xbox 360), The Witcher 3 (Xbox One + Steam), Stardew Valley e Rogue Legacy (Xbox One + Switch) viraram um card cada, com
  "Tenho: …" das duas lojas, ids e nomes antigos como alias. Retrato do banco antes em cópia privada. Celeste (card retrô GBA) e A Plague Tale ficaram de fora.

## 28/11/2026 — Mesmo jogo: detecção forte e situação por plataforma (Claude)

- A prévia casa por id do IGDB ou nome sem sufixos de edição (Witcher 3, GTA V, Stardew, Rogue Legacy; Celeste aparece como aviso retrô). Cada plataforma tem situação própria:
  tenho, quero ou joguei (empréstimo, assinatura, demo — `joguei_em`, rota `/api/onde-roda/joguei-em`); a ficha mostra "Tenho: … · Joguei: …". Fusão não aplicada.

## 28/11/2026 — Notas por jogo de coleção, "Tenho: …" e mesmo jogo em várias lojas (Claude)

- Cada jogo de dentro de uma coleção tem progresso próprio (nota, finalizado, tempo), editado por ✎ na ficha; Ranking e Estatísticas contam cada entrada como um jogo
  ("Crash Bandicoot 2 (N. Sane Trilogy)"). `unificar` de coleção deixa o progresso na entrada. `tracking.tenho_em` e selo "Tenho: Switch · Steam". `core/mesmo_jogo.py`
  funde o mesmo jogo de lojas diferentes (só os claros). Prévia real: 2 casos claros (Stardew Valley, Rogue Legacy; Xbox One + Switch) e nenhum duvidoso; **fusão ainda não aplicada**.

## 28/11/2026 — Adicionar jogo com preenchimento automático (Claude)

- `core/adicionar.py` e rotas `/api/adicionar/{buscar,preparar,aplicar}`: nome + plataforma (Switch, Switch 2, PS4, Xbox Series S, PC com loja ou retrô)
  + situação (joguei, tenho, quero) → até 5 candidatos do IGDB → prévia → card com capa, gênero, desenvolvedora, lançamento, `onde_roda` e sinopse
  (Steam em português ou resumo do IGDB marcado `sinopse_lingua: "en"`), com `faltando` para a análise com IA. Duplicata oferece atualizar; versões
  relacionadas oferecem unir (F2b). Tela no modo TV (Ferramentas e ⋯ Ações). Contrato para o Android no plano de 27/11. Testado com o IGDB real (Hades).

## 28/11/2026 — N9: a web antiga foi removida (Claude)

- Apagados `gui/static/index.html`, `app.js` e `style.css` e a rota `/web` (agora 404). Ficam `/` → `/tv`, `/diagnostics`, `logic.js` e
  `platforms.js` (o modo TV usa). `tests/test_app.html` perdeu os 12 testes do `app.js` (67 restam; o iframe e o CSS da web saíram, o `abrirTV`
  ficou); `tests/test_tv.py` agora espera 404 em `/web`. 539 Python; JS 66 de 67 (falha antiga do teste "console", sem relação).
- As rotas `/api/*` ficaram todas: só nove deixaram de ter cliente (`cover/delete_save`, `cover/unflag`, `emu_saves/list`, `heavy/roms`,
  `heavy/send`, `iniciados`, `ranking`, `search_library`, `texturas/fontes`) e têm testes de API; remover é limpeza futura.
- `pyretro-gui` reiniciado com o modo TV fechado; `/tv` carrega sem recurso quebrado.

## 28/11/2026 — F5: ROMs fora do retrô para a lixeira do Drive (Claude)

- Depois da revisão do Victor (V1) e da confirmação dele: **12.682 arquivos, 2.188 GB** (3DS 104, NDS 10, GameCube 23,5, Switch 1.651, PS 62,5,
  PS2 236,5, PSP 53, Wii 46,5) foram para a **lixeira do Drive** (recuperável por 30 dias), cada um com ID, tamanho e MD5 conferidos contra o
  manifesto do F0; recibos por sistema na cópia privada da auditoria. O `PyRetro-Nuvem/switch/shop.json` também. Só arquivos: as pastas ficaram.
- Ficaram os 9 de Jogando e os 6 marcados "manter" (Cat Rescue Story, FINAL FANTASY VI, Pokemon Legends Z-A, Super Mario 3D All-Stars, Blood Will
  Tell, Patapon 2). N64 não foi tocado (outra sessão). Dois arquivos de TMNT Mutants Unleashed divergiam do manifesto e já não estavam no Drive.
- Saves dos removidos no PC (PS1 GT2 e cartões, GameCube Smash/Beyblade, Wii NSMBW): cópia em `Backups/Saves removidos F5 2026-11-28/` e depois
  lixeira do sistema; os de dono incerto (cartões Mcd001/002, estados avulsos) não foram apagados. Catálogo do Drive reconstruído; o celular lê o
  Drive direto.
- Modo TV: a ficha de uma coleção ou versão (ex.: Advance Wars 1+2 Re-Boot Camp) lista as entradas com ROM retrô e abre a ficha do jogo, que oferece
  baixar e jogar; teste JS novo.

## 28/11/2026 — N64 com versão nativa: sete jogos retirados (Claude)

- Por decisão do Victor ("começar de novo pelo remake"): Super Mario 64, Doom 64, Shadow Man, Turok 2, Turok 3, Gex 3 e Star Wars Episode I: Racer saíram do banco, da pasta N64 do Drive e do PC (ROM, `.srm`, `.state` de Mario 64), tudo pela lixeira, com cópia dos arquivos do PC em `Backups/`. Rota `POST /api/onde-roda/apagar` (só cards cuja única fonte é `rom:` e sem progresso real; `iniciado` não conta). Catálogo do Drive atualizado (30 → 23). Celular: o Victor apaga à mão.

## 28/11/2026 — F2b aplicado: edições unificadas no banco (Claude)

- Revisão do Victor: recusado "Street Fighter Collection"; Pokémon Diamond/Pearl juntos com Brilliant Diamond/Shining Pearl; o resto aceito, incluindo os [?]. Rota `POST /api/onde-roda/unificar` (`apply` falso simula). **46 grupos, 28 cards absorvidos** (2.946 → 2.918), com cópia de segurança do banco antes (fora do repositório). Super Mario 64 (N64) não entrou: fica como linha "N64" na lista do 3D All-Stars, sem progresso. A exclusão de ROM/card/saves de N64 com port nativo no Switch **não foi feita**: espera a confirmação do Victor.
- Formato no card que fica: `tipo_card` (`versao` ou `colecao`), `ids_antigos` (aliases), `edicoes`: lista de `{id, nome, plataforma, tipo (atual/edicao/item), fontes, rom (fonte rom:X ou null), progresso, registro (card completo absorvido ou null)}`.

## 28/11/2026 — F2b: proposta e modelo de unificação de edições (Claude)

- `core/edicoes.py` (versão = card da moderna com `edicoes`; coleção = card com a lista dos jogos de dentro; progresso migra, `ids_antigos` como alias, registro completo preservado) e `tools/proposta_unificacao.py`, que gerou a proposta (35 coleções, 12 versões) em `~/Downloads`. **Nada aplicado no banco**: espera a revisão do Victor (V1). Plano: seção F2b de `docs/plano-lista-unica-2026-11-27.md`.

## 28/11/2026 — Sortear: grupo "Entre gerações" no PC (Claude)

- Quinto grupo do Sortear (`geracoes`), a pedido do Victor: cards de PS1, PS2, PSP, DS, 3DS, GameCube e Wii (fonte `rom:`), mesma lista e nome do Android 0.32.2. Ordem: retrô → entre gerações → quero jogar → já tenho → todos; um card pode estar em dois grupos (um PS2 que existe no PS4) e "Todos" o inclui. Rota `/api/sortear?system=geracoes`; o modo TV lê os grupos de `/api/sortear/systems`.

## 28/11/2026 — PC sem PS4 remoto e Switch Lite (Claude)

- A pedido do Victor ("chamar o PS4 via PC e Android e o Switch via PC, pode retirar"): saem do modo TV os apps "PS4 remoto" (Chiaki) e "Switch Lite" (SysDVR), junto com a montagem do comando e do IP deles, as ações "Transmitir do PS4/Switch Lite" da ficha e o CSS dos atalhos. Ficam o Xbox remoto (Greenlight), Steam, Heroic e emuladores. **Nada foi desinstalado da máquina** (Chiaki e SysDVR seguem instalados até o Victor decidir). Testes ajustados (528 Python); o `tests/test_app.html` foi editado mas não rodado no navegador.

## 28/11/2026 — F2: onde cada jogo roda, pesquisado no IGDB (Claude)

- **Pesquisa:** `core/igdb.py` (token Twitch app access, 4 req/s, cache em `cache/igdb/`), `core/onde_igdb.py` (casamento de nome por plataforma nativa; port, remaster, remake, coleção e edição contam; tamanho aproximado em GB por plataforma, com Steam `appdetails` para o PC e o tamanho real do dump para os de Switch) e `tools/onde_roda_igdb.py`. Escopo: 1.008 cards (Desejados de Xbox/Steam/PSN/Switch/Switch 2 e Biblioteca de PS1, PS2, PSP, DS, 3DS, GameCube, Wii, Switch, Switch 2).
- **Gravação:** `POST /api/onde-roda/pesquisa` (lote; nunca sobrescreve `manual`, nunca derruba plataforma provada pela fonte do card) via `tools/onde_roda_aplicar.py`. Cada plataforma ganha `edicao` (qual edição prova) e, no PC, `lojas`; o card ganha `pesquisa` (igdb_id, confiança).
- **Resultado:** 967 casados, 41 não verificados (sem chute). Existe em: PC 557, Xbox 429, Switch 397, PS4 354, Switch 2 145. Relatório de dúvidas em `~/Downloads` (fora do repositório). Listas "Falta na wishlist" regeradas: Steam 213, Xbox 154.
- **Correção no F1:** `eh_retro` tratava qualquer `rom:` como retrô; agora só FC, SFC, MD, SMS, GG, GB, GBC, GBA, N64, PCE, PCECD e ARCADE (PS1…Wii são "onde jogar").

## 28/11/2026 — Android 0.32.0: só ROM retrô baixa; cards mostram onde jogar (Claude)

- **Celular (adb), a pedido do Victor e depois de mostrar a lista:** a única ROM fora do retrô era o PS1 `Castlevania - Symphony of the Night.chd` (358 MB), apagada de `/sdcard/Jogos/PS`. PSP, NDS, 3DS e PC não tinham ROM (só saves, configs e shaders, que ficam); BIOS do PS1, saves e estados intactos. Lista em cópia privada, fora do repositório. Sem `Ni no Kuni`/PDF de `Download`: não são do PyRetro.
- **App (0.32.0, code 57):** `OndeRoda.kt` (espelho de `core/onde_roda.py`). Sistemas fora de FC/SFC/MD/SMS/GG/GB/GBC/GBA/N64/PCE/PCECD/ARCADE deixam de oferecer baixar, procurar ROM no Drive e escolher arquivo; o catálogo do Drive ignora arquivos desses sistemas. Cards e ficha mostram os selos de plataforma na ordem do modo TV (Switch, PS4, Xbox, PC, Switch 2; "✓" onde o Victor tem; "♡ Quero jogar" sem plataforma) e, na ficha, o tamanho aproximado.
- **Escopo (pedido do Victor):** saíram do app o stream de PS4 (PS Remote Play) e o "Transmitir do Switch pelo notebook" (SysDVR + Moonlight); ficam XBXPlay e Moonlight para o PC. Testes JVM e README ajustados. O PC (`core/tv_apps.py`, `core/game_actions.py`) é de outra sessão.
- **0.32.1 (code 58):** Sortear do app em quatro grupos, como no PC (retrô; quero jogar no Switch/PS4; já tenho no PS4/Xbox/PC; todos), incluindo os desejados; cards de Desejados passam a trazer os dados de `onde_roda`. Conferido no celular (3 sorteios por grupo: PS4 da wishlist, Epic, retrô). Biblioteca sincronizada às 00:21; o app tem 2665 jogos e o PC 2661 (diferença não investigada).
- **0.32.2 (code 59):** Sortear ganha "Entre gerações" (PS1, PS2, PSP, DS, 3DS, GameCube, Wii; PS2/GC/Wii pela fonte `rom:`), ordem retrô → entre gerações → quero → tenho → todos. Conferido no celular (DS, PS2, PS1).
- **N15, Android 0.33.0 (code 60): navegação do modo TV no app Compose.** Biblioteca: no lugar das duas faixas de chips, botões "Filtro: X ▾" e "⋯ Ações" que abrem um painel lateral de lista vertical (X abre filtros, Start abre ações com os 5 sorteios e Estatísticas, B fecha; LB/RB seguem trocando o filtro). Desejados: "Loja: X ▾" em painel (X). Ficha, Situação, Downloads e saves: faixas de botões viraram grade que quebra linha (`ButtonFlow`), sem rolagem lateral. Início: prateleiras com foco fixo (o card focado fica na 1ª coluna), "Ver tudo →" no fim (abre a Biblioteca) e LB/RB pulam uma tela. Memória de foco por tela (Biblioteca, Desejados, prateleiras). Conferido no celular com `input gamepad keyevent` e `uiautomator dump`; o foco inicial só aparece depois da 1ª tecla do controle (modo toque do Android). Fora desta rodada: "Ver tudo" não aplica filtro, e o item N15 não foi criado no Notion (conector não usado).
- **Android 0.37.1 (code 75): S1 e S2 alinhados ao contrato do servidor (`cde68ed`).** Consoles de um card (`OndeRoda.consoles`): `onde_roda`, o código da ROM, a fonte `rom:X` e só as `edicoes` de tipo "item" com `rom:`; versão e PS1…Wii não contam (a 0.37.0 também contava entradas de versão e a plataforma original). Grupo "Dá para jogar no celular": ROM retrô com download ou no aparelho **ou jogo Android nativo com posse** (plataforma Android, não oculto, fora do que é só desejo); nunca PS1…Wii nem console moderno. Testes em `OndeRodaTest` espelham o contrato. Sem adb (transferência ao Switch em andamento): só JVM.
- **Android 0.37.0 (code 74): S1 e S2.** S1: o Sortear ganha "Dá para jogar no celular" (só sorteia o que abre: ROM retrô para baixar ou já no aparelho). S2: o "Filtro ▾" da Biblioteca ganha a seção "Console" (Switch, Switch 2, PS4, Xbox Series S, PC e cada console retrô: Arcade, NES, SNES, Mega Drive, Master System, Game Gear, Game Boy, GBC, GBA, N64, PC Engine, PC Engine CD) com a contagem de cada um dentro do filtro rápido; o console vem de `onde_roda`, do sistema retrô do card e dos jogos de dentro de coleções/versões (`edicoes`). A regra é local; quando o servidor documentar a rota/os campos, o app só precisa lê-los. Compilado, JVM e lint passam (testes em `OndeRodaTest`); **não instalado nem visto no aparelho** (sem adb a pedido).
- **Android 0.36.8 (code 73): card de versão não herda "Neste celular".** Na 0.36.4 o jogo retrô solto que pertence a uma versão unificada (FF VI de SNES no card do Switch) passava ao card pai o progresso **e** o "no celular"; por isso o FF VI do Switch aparecia como pronto. Agora só iniciado, finalizado, favorito e nota passam; "Neste celular" vem só de ROM local de verdade.
- **Android 0.36.7 (code 72): a sincronização do diário não baixa mais o que já leu.** `LibraryJournal.pull` baixava os ~160 segmentos do PC (230 KB cada) a cada sincronização, só para descobrir que o recibo `remote:pc` já os cobria; as mudanças novas ficam no último segmento, então a sincronização em segundo plano estourava o prazo antes de chegar nelas e o app parecia parado (2.132 jogos; `remote:pc` em 26000 com o PC em 26007). Agora o nome do segmento (`from-to`) decide: o que o recibo cobre é pulado sem baixar, e o conteúdo precisa bater com o nome. Teste novo em `LibraryJournalTest`. Compilado, JVM e lint passam; instalar e conferir `remote:pc` = 26007 fica para quando o celular reconectar.
- **Android 0.36.6 (code 71): "Zerar estatísticas" no ⋯ Mais da ficha.** Zera, neste celular, o tempo (`time:`), o último jogado/Recentes (`played:`), os eventos de tempo ainda na fila offline (`time-event:`) e as sessões do registro do jogo (`_play_sessions`, sem gerar mudança no diário); pede confirmação e não toca em saves, estados, nota nem progresso. O que já foi publicado no Drive/notebook não volta atrás: precisa ser limpo do lado do servidor. `StatsReset` com teste (`StatsResetTest`).
- **Android 0.36.5 (code 70): entrada solta cujo pai é só um desejado abre a própria entrada.** Rondo of Blood (PCECD) mostra a capa e "em Castlevania Requiem…", mas a ficha do desejado não tem como baixar a ROM de dentro; por isso abrir leva à ficha da própria entrada, que baixa e joga. Só pai que é card da Biblioteca (coleção ou versão) recebe o clique. Conferido no aparelho: Rondo e Advance Wars com capa do pai e "em …", FF VI uma vez só, Sortear nos cinco grupos, Ranking (96), fila, 11 ferramentas do A5, retrato e paisagem.
- **Android 0.36.4 (code 69): jogo de coleção na busca e sem duplicar versão.** Entrada solta de ROM retrô (Advance Wars GBA, Rondo of Blood PCECD) que é um jogo de dentro de um card de coleção ou versão agora mostra a capa e o nome do card pai ("em <coleção>") e abre a ficha dele (o pai pode ser um desejado, como o Castlevania Requiem). Jogo solto que pertence a uma versão unificada (FF VI de SNES dentro do card do Switch) sai das listas e o estado dele (no celular, iniciado, finalizado, favorito, nota) passa ao card pai; a ficha continua com o botão "abrir" para jogar. O sistema vem do `rom:` da edição ou, quando o servidor o zerou, da plataforma original (SNES→SFC etc.). Instalado só a 0.36.3 no aparelho (Rondo e Advance Wars conferidos com "em …"); a 0.36.4 foi compilada, JVM e lint passam, **não instalada** (celular desconectou). `Edicoes.pais` com teste.
- **Android 0.36.2 (code 67): "Onde jogar" da prévia do Adicionar jogo.** O servidor manda `onde.plataformas` como mapa `{código: {existe, gb, edicao}}`, não como lista; o app lia lista e a linha "Onde jogar" saía vazia. Agora mostra só as que existem, com o tamanho (ex.: "Switch ~25 GB · PC ~8.5 GB"). Conferido contra as respostas reais de `/api/adicionar/buscar` e `/preparar` do PC (sem gravar nada); `AdicionarTest` ajustado.
- **Android 0.36.1 (code 66): ROM tirada do Drive não oferece mais baixar.** `CloudCatalog` mantinha `drive=true` herdado do cache antigo do notebook mesmo com o índice do Drive lido sem o arquivo; agora o cache só vale quando o índice do sistema está vazio ou não foi lido. Achado na auditoria com o celular real (Castlevania NES e DuckTales ainda mostravam "Baixar" depois da limpeza dos retrô modernos). Teste novo em `CloudCatalogTest`.
- **Android 0.36.0 (code 65): ➕ Adicionar jogo.** Em Opções → Ferramentas e em ⋯ Ações da Biblioteca. Nome, plataforma (Switch, Switch 2, PS4, Xbox, PC com loja, ou um código retrô) e situação (quero, tenho, joguei; retrô só os dois últimos) → até 5 candidatos do IGDB com capa, ano e plataformas → prévia do que será gravado (gênero, desenvolvedora, lançamento, sinopse com aviso quando é o resumo em inglês, onde jogar e o que não foi achado) → confirmação → criar, atualizar (se já existe o mesmo jogo) ou unir (se há versões relacionadas). Usa `/api/adicionar/buscar|preparar|aplicar` do servidor (`6881c2f`). Regras e leitura do JSON em `Adicionar.kt` com `AdicionarTest`. Compilado, JVM e lint passam; não testado no aparelho.
- **Android 0.35.0 (code 64): A5, a `MainActivity` foi apagada.** Todas as telas que sobravam viraram páginas Compose da casca (`ToolScreens.kt`, `Page.Tool`), com foco por controle (N15) e a mesma lógica sem tela: Espaço e jogos fixados (filtros por sistema e estado, fixar, remover uma ROM), Lixeira de ROMs, Saves e estados (pastas e versões locais), Saves na nuvem (visão geral, em `Page.Saves`), Organizar ROMs novas, Texturas HD, Índice manual do Drive, Playlists do RetroArch, Pastas e permissões, Apps instalados, Alterações pendentes, Downloads (reordenar e cópias parciais) e os saves de PSP/3DS por ID do título (candidatos, ID digitado, todos os jogos do emulador, árvore 3DS). Nenhuma rota da web antiga é usada: só `/api/organize/*`, `/api/mobile/*` e o que já existia no notebook, que o N9 não mexe. Apagados também a entrada do manifesto e o smoke instrumentado `SaveReviewSmoke` (dependia dos diálogos antigos). **Compilado e com JVM/lint passando; não testado no aparelho** (celular desconectado). `ToolRulesTest` novo.
- **Android 0.34.2 (code 63): coleção abre os jogos retrô de dentro.** Advance Wars 1+2 mostrava "Procurar a ROM no Drive" porque o arquivo do Drive não casa com o card da coleção (dois GBA, um card). Agora cada jogo da coleção com ROM retrô vira um botão "abrir" para a ficha jogável (`Edicoes.jogoDaEdicao`: mesmo código e título), e o botão principal some nesses cards. Conferido no aparelho: Advance Wars abre "Pronto para baixar do Drive". Teste JVM em `EdicoesTest`.
- **Android 0.34.1 (code 62): busca dentro de coletânea.** A Busca também casa os nomes das edições/jogos de dentro do card (`Edicoes.lista`): "mario 64" acha Super Mario 3D All-Stars. O achado só por dentro vem depois dos que casam pelo nome. Teste JVM em `ShellRulesTest`.
- **Android 0.34.0 (code 61): cards unificados (F2b).** `Edicoes.kt` lê `tipo_card`, `edicoes` e `ids_antigos`. A ficha mostra "Edições" (card de versão) ou "Jogos da coleção" (card de coleção) com nome e plataforma originais e o progresso de cada um. Coleção com entrada de ROM retrô (ex.: Rondo of Blood, PCECD) passa a ter o código desse sistema: baixa e joga pelo botão principal, casando o arquivo pelos nomes alternativos, e entra no grupo retrô do Sortear. Favoritos, recentes e tempo dos cards absorvidos migram para o card que ficou (`ids_antigos` → `pc:<id>`). Só compilado (celular desconectado): o Victor instala o APK à mão; testes JVM novos em `EdicoesTest`.

## 27/11/2026 (noite) — Lista "onde jogar", F0/F1/F3/F4/F6 do plano de retrô no Drive (Claude)

Plano em `docs/plano-lista-unica-2026-11-27.md`. **F2** (pesquisa IGDB, espera a chave da Twitch) e **F5** (remoção no Drive, espera a revisão V1) **não foram feitos**; nada foi apagado nem movido no Drive.
- **F0:** retrato do banco pela API (`/api/library`, `/api/wishlist`, `/api/tv/catalog`) e manifesto `rclone lsjson` (somente leitura: nome, tamanho, MD5 e ID) de PS, PS2, PSP, NDS, 3DS, NGC, WII e NSW,
  com os 9 de Jogando separados, em cópia privada, fora do repositório.
- **F1:** `core/onde_roda.py`. Cada card ganha `onde_roda` (Switch, PS4, Xbox, PC, Switch 2: existe, GB aproximado, `manual`) e `jogar` (`quero` ou `tenho` + plataforma, + loja no PC). Correção manual vence pesquisa e inferência;
  `tenho_em` ("baixei/comprei em…") exige a loja no PC; `juntar_repetidos` funde cards só de desejo repetidos entre listas (Switch × Switch 2 nunca); `migrar` é idempotente. Rotas `/api/onde-roda/{set,reset,jogar,juntar,migrar}`.
  **O sync da Steam nunca apaga card nem tira marca:** `sync_wishlist` só acrescenta e devolve `saiu`, que o job mostra como aviso. Migração aplicada no banco real (963 cards atualizados, nenhuma junção).
- **F3:** modo TV com selos de plataforma na ordem de prioridade (✓ onde ele tem), filtro "Onde roda" (Desejados e Biblioteca) e botão 🎮 Onde jogar na ficha (quero, baixei/comprei em…, corrigir existe/não existe). Desejados mostram um card por jogo.
- **F4:** 🏷 Falta na wishlist (Ferramentas): o que existe no PC / no Xbox e não está na wishlist da loja nem é dele, na tela e em `~/Downloads/falta-na-wishlist-{steam,xbox}.txt`. Vazio até a pesquisa (F2) ou o ✎ preencherem onde cada jogo roda.
- **F6:** Sortear em quatro grupos: Retrô (FC, SFC, MD, SMS, GG, GB, GBC, GBA, N64, PCE, PCECD, ARCADE), Quero jogar (existe no Switch ou PS4), Já tenho (PS4, Xbox, PC) e Todos.
  **PyRetro Shop aposentado:** saíram `core/switch_shop.py`, `core/tinfoil_auth.py`, o comando `switch-shop`, o `tinfoil-auth`, a rota `/api/switch/shop`, o botão e o gancho do `switch_upload`. O `shop.json` do Drive só sai no F5; o Victor tira do SD `credentials.json`/`gdrive.token`.
- Testes: 526 Python. JS no navegador: 77 de 78; falha só "prateleira mantém o foco…", que também falha no código anterior (sem foco do sistema na janela do teste). `pyretro-gui` reiniciado (modo TV fechado). Commits locais, sem push.

## 27/11/2026 (tarde) — Desejados da PSN viram PS4 e nova navegação do modo TV, N11 a N14 (Claude)

- **PS1:** os Desejados da PSN são do PS4. O rótulo "PlayStation" da loja casava com a sigla do **PS1** no card (o catálogo usa o rótulo como plataforma);
  agora `WISHLIST_STORES.psn` é "PS4" (modo TV e Android, só rótulo, compilado sem instalar), o botão é "➕ PS4" e `add_to_wishlist` da PSN grava
  `plataforma = "PlayStation 4"` (fonte continua `wishlist:psn`). Desejo de PSN também não entra mais num registro de **ROM** de outro console (Shadow of the
  Colossus do PS2 ganhava a marca de desejo do PS4). Migração pela API: os 24 registros com plataforma "PSN" passaram a "PlayStation 4".
- **N11:** filtros e ações em **painel lateral vertical** (`gui/static/tv/panel.js`) no lugar das faixas de chips com rolagem lateral; X, Start e B chegam a eles.
- **N12:** prateleiras do Início com foco fixo na 1ª coluna, sem barra de rolagem, com card "Ver tudo →". **N13:** ícones SVG na barra lateral, ícone fixo no
  centro do trilho. **N14:** memória de foco por rota, nenhuma rota abre sem foco, repetição do D-pad 300/80 ms. Detalhe em `docs/modo-tv.md`.
- Atenção ao testar no navegador: sem foco do sistema (janela não ativa) o `focusin` não dispara; o alinhamento das prateleiras é chamado também direto
  pelo motor de foco.
- **PS2 (dados, pela API):** seis nomes limpos com o antigo em `nomes_alt` (Nioh 2 fica só "Nioh 2", decisão do Victor); Left Behind saiu dos Desejados;
  entraram Uncharted: The Lost Legacy e Knack 2 (dados completos e capa). Shadow of the Colossus: o registro antigo era a ROM de PS2 com a marca de desejo;
  a marca saiu (a ROM fica na Biblioteca) e o cartão do remake de PS4 (Bluepoint, 2018) entrou. Resultado: 27 jogos em `psn`, todos "PlayStation 4".
- Testes: 513 Python e 77 JS. Pendente: V1/V3 do Victor no controle.

## 27/11/2026 — GTA (PS1, PSP e Switch), Houshin Engi e GTA IV nos Desejados do Xbox (Claude)

- Organizados de `~/Downloads`, com nomes no padrão do Drive, conferência de blocos zerados e MD5 igual no Drive:
  - **PS:** Grand Theft Auto 2 (`.ccd/.img/.sub`, o formato que o PS já aceita) e Houshin Engi - Aizouban (tradução de fãs para o inglês v1.0, `.cue` refeito
    para o nome novo do `.bin`).
  - **PSP:** Grand Theft Auto - Chinatown Wars PT-BR (tradução T1.0). O pacote de texturas HD que veio junto (ULUS10490, 46 arquivos) foi instalado no
    PPSSPP do PC; o `SAVEDATA` do pacote não foi copiado.
  - **Switch:** GTA III, Vice City e San Andreas The Definitive Edition, cada um com base e update. Os mods de voz/idioma russo vieram incompletos
    (`.part`) e ficaram de fora.
- Cadastros com gênero, desenvolvedora, lançamento, sinopse e capa (também em `Capas/<sistema>/Named_Boxarts`). GTA IV entrou nos Desejados do Xbox.
  Gênero "Corrida" corrigido para "Ação" em GTA Advance, Vice City Stories e GTA VI.
- Os três GTA do Switch ficaram em `NSW/<nome do jogo>` (Grove Street Games, 11/11/2021, capas da edição Definitive). Índice do Tinfoil regerado
  (1.706 arquivos). Originais de `~/Downloads` na lixeira depois do MD5.
- Heroic: na primeira leitura nenhum jogo novo; depois que o Victor atualizou a GOG na Heroic, entraram Bread and Fred (Epic; SandCastles Studio, 23/05/2023)
  e Arcadia Fallen (Amazon; Galdra Studios, 17/11/2021), com gênero, sinopse e capa. Os 71 da GOG já estavam no banco. Lista da Steam sem jogo novo.

## 24/11/2026 (noite) — Desejados de Switch e Switch 2, TOEM e TOEM 2 (Claude)

- **Duas listas de desejos novas, Switch e Switch 2** (`wishlist:switch`, `wishlist:switch2`), para os jogos que o Victor acompanha num bot de lançamentos.
  Funcionam como PSN/Xbox: só acrescentam, e sair da lista é pelo ✎ ("🗑 Tirar da lista" ou "✅ Comprado"). Diferença: o nome só casa com registro da mesma
  plataforma (`WISHLIST_SO_DA_PLATAFORMA`), para "Star Fox" do Switch 2 não marcar o do SNES. "Comprado" troca a marca pela fonte da pasta do Drive
  (`switch`/`switch2`). Abas na web, botões ➕ Switch / ➕ Switch 2 no modo TV e filtro no Android **0.31.3 (code 56, compilado, não instalado)**.
  Listas e plataformas num lugar só: `core/library.WISHLIST_MANUAIS`/`WISHLIST_FONTES`.
- Cadastrados nos Desejados com gênero, desenvolvedora, lançamento, sinopse e capa: Switch: The Wolf Among Us 2 (Telltale, previsto para 2027, gravado como
  2027-01-01) e Lost and Found Co. (Bit Egg; as notícias divergem entre 10/11/2026 e "início de 2027"; gravado 10/11/2026). Switch 2: Star Fox (Velan, 25/06/2026;
  a capa automática era a do SNES, trocada pela arte de 2026), Pokémon Pokopia, Mario Kart World, Fire Emblem: Fortune's Weave, Donkey Kong Bananza e Hyrule
  Warriors: Age of Imprisonment.
- **TOEM e TOEM 2** (Switch, Something We Made): o pacote baixado trazia os dois jogos; separados em `NSW/TOEM` e `NSW/TOEM 2`, cada um com base e update, MD5
  conferido no Drive e pasta local na lixeira. Gênero, dados, sinopse e capa preenchidos.
- **Urban Jungle** (base, update e o DLC Brother's Wedding Story em `DLC/`) e **Minami Lane** (base e update; a tradução russa automática, incompleta, ficou de
  fora) em `NSW/` do Drive, MD5 conferido e pastas locais na lixeira. O Urban Jungle era desejo do Xbox: o próprio cadastro virou Switch (capa, gênero e sinopse
  mantidos) e saiu dos Desejados; o registro duplicado que a leitura das pastas criou foi apagado. Minami Lane com dados, sinopse e capa. Índice do Tinfoil
  regerado (1.700 arquivos).
- **Fritchii nos apps do modo TV** ("Fritchii (Switch 2)"; o Lichii também, se estiver instalado): `core/tv_apps.APPIMAGES` acha o AppImage executável mais
  novo nos mesmos caminhos do `bonisarch-emulator switch2`. **Zelda Ocarina of Time em "Só neste PC"**: a cópia que o Insync baixou em `Jogos/ROMs/NSW2` tinha
  MD5 igual ao do Drive e foi copiada por reflink (btrfs, sem ocupar espaço a mais) para `~/Games/PyRetro/ROMs/NSW2`; o Jogar acha o `.nup` e o lançador
  monta o comando do Fritchii (conferido em `--dry-run`; o jogo não foi aberto).
- 511 testes Python (+3), 73 JS e 153 JVM passaram.

## 24/11/2026 — Switch 2 (NSW2) como plataforma própria e Trails in the Sky 1st Chapter (Claude)

- **Nova plataforma "Nintendo Switch 2"** (id `switch2`, sigla NSW2) no `assets/platforms/manifest.json` (web, modo TV e Android regenerados). Os jogos vêm da pasta
  `Jogos/ROMs/NSW2` do Drive (ROMs de Switch 2 para emular no PC), pela fonte `switch2` (`core/library.read_switch2_library`), lida junto com o Switch no
  "Atualizar do Switch e Switch 2" e no `retrosync library-refresh switch`. A fonte só casa com registro da mesma plataforma, como a do Switch: o mesmo título do
  N64/3DS/Switch continua outro registro. Cadastro manual ganhou "Switch 2"; Sortear junta ao grupo Switch. Fica fora do índice do Tinfoil e do SysDVR (o Switch 1 não roda).
- Cadastrados: **The Legend of Zelda Ocarina of Time** (Switch 2, Nintendo, 05/11/2026; capa provisória do SteamGridDB, arte do N64) e **Trails in the Sky 1st Chapter**
  (Switch, Nihon Falcom, 19/09/2025, base + update + DLCs no Drive).
- **Trails in the Sky 2nd Chapter não cadastrado:** a pasta do Drive só tem 30 DLCs (~100 KB cada), sem o jogo base nem update.
- Wishlist da Steam sincronizada (128 jogos): entrou **C.L.T.** (Uniday Studio, 24/11/2026, acesso antecipado), com capa do cabeçalho horizontal da loja (sem capa vertical em
  nenhuma fonte) e infos da loja. Nada saiu. A segunda rodada seguida levou 429 da Steam e cancelou sem gravar; a terceira, minutos depois, passou.
- Mais tarde no mesmo dia o Victor subiu de novo o 2nd Chapter (base + update) e ele foi **cadastrado** (RPG, Nihon Falcom, 17/09/2026, capa do SteamGridDB).
  Sem original local para MD5, conferi por amostragem (`rclone cat --offset`): o base tem cabeçalho PFS0 e 0 de 80 trechos zerados, mas o **update
  (v327680, 1,18 GB) tem 14 de 16 trechos de 1 MB zerados** (o update do 1st Chapter, de controle, 0 de 16): está corrompido e precisa subir de novo.
- **Repetidos fora da emulação** (Switch, Switch 2, lojas de PC, Xbox, PS3/PS4), a pedido do Victor: 16 casos. Decisões dele: Steam + Switch → se segue na
  biblioteca da Steam, sai do Switch (os 4 seguiam: Alex Kidd DX, Blasphemous, FF VII e FF IX; com o OK dele, pastas na lixeira do Drive, cadastros do Switch sem progresso apagados e índice do Tinfoil refeito); Amazon + Epic
  ficam nos dois; Steam/Epic + Xbox → se um lado for só desejo, sai o desejo, senão ele tira à mão (Celeste, Rise of the Tomb Raider, Overcooked e The Escapists 2
  são posse nos dois lados e ficam nos dois, decisão dele). Juntados: The Witcher 3 (Complete Edition virou apelido do Remastered, nome atual da Steam) e Galactic Civilizations III
  ("Test branch" virou apelido). Persona 5 Royal saiu da lista de desejos do Xbox (o Victor já tem no Switch).
- Heroic: 5 jogos novos (CLeM, Mark of the Deep, Werewolf: The Apocalypse - Earthblood na Epic; Kiborg e Squirrel with a Gun na Amazon), com capa oficial
  da Steam e infos da loja (Earthblood com a data da Epic, 04/02/2021).
- A Steam renomeou "The Sims 4" para "The Sims™ 4" e o `_normalize` não tira o ™: o nome novo virou apelido do registro, senão a próxima atualização duplicaria.
- **Switch 2 abre pelo PyRetro no PC (Lichii):** NSW2 passou a ser sistema pesado padrão (`core/heavy_roms.DEFAULT_HEAVY_SYSTEMS`, acrescentado ao
  carregar a configuração; uma seção no `config.toml` vence), só PC, extensões `nup/nsp/xci`, fora das capas do libretro (`COVERS_EXCLUDED`).
  "Nintendo Switch 2" mapeia para NSW2, então a pasta do Drive e o cadastro da Biblioteca são um item só no catálogo do modo TV (conferido no
  `/api/tv/catalog`: o Zelda aparece uma vez, com código NSW2 e o id do cadastro). Baixar usa o mesmo download de pasta dos outros pesados;
  jogar chama `bonisarch-emulator switch2`, que no setup (`bcf2c2f`) abre o AppImage do Lichii com `-f -g` e copia `SHADERS/*.bin` para
  `~/.cache/lichii/shader/<id>` sem sobrescrever. A janela `lichii` entrou na lista que o PyRetro traz para a frente. Capa do Zelda copiada para
  `Capas/Nintendo - Switch 2/Named_Boxarts`. **Não testado com o emulador:** o Lichii ainda não está instalado (AppImage e chaves/firmware de um
  Switch 2 são manuais, do Victor). O Moonlight não precisa de nada: transmite o PyRetro, que é o primeiro app do Sunshine.
  **Atualizado no mesmo dia:** o Victor usa o **Fritchii** (fork do Lichii ajustado para o OoT, já instalado em `~/AppImages`); o lançador
  (setup `c99a837`) o prefere, com o mesmo `-f -g`, e não copia `SHADERS/` para ele (cache próprio em `~/.cache/fritchii`, já com o do Zelda).
- Update do Trails 2nd Chapter refeito: o arquivo novo (MD5 `dabba09a…`, sem trechos zerados) substituiu o corrompido no Drive, com MD5 conferido
  depois do envio; o original de `Downloads` foi apagado.
- Testes: 508 Python (+5).

## 23/11/2026 — N11: tela cheia e Fechar na janela nativa (V1) (Claude)

- **Tela cheia sem efeito:** na janela do PyRetro o botão pedia a tela cheia do elemento e, ao sair, `gui/app.py` voltava ao estado inicial (também tela cheia). Agora há uma
  ponte página ↔ Qt: `BridgePage` (subclasse de `QWebEnginePage`) intercepta `pyretro-app://fullscreen` e `pyretro-app://quit` em `acceptNavigationRequest` e recusa a navegação.
  O perfil leva `PyRetroApp/1` no user agent; a página (`tv/native.js`) o usa para saber que está na janela nativa. Lá o botão e o F11 alternam a **própria janela** entre
  tela cheia e maximizada; o Qt devolve o estado por `runJavaScript` (`window.pyretroFullscreen`, também ao terminar de carregar) e o rótulo acompanha. No Chrome nada mudou.
- **Fechar:** botão "Fechar o PyRetro" em "Seu console" (que o Menu/Start abre), escondido fora da janela nativa; dois toques (o primeiro vira "Fechar o PyRetro?", zera ao fechar o diálogo).
  Chama `pyretro-app://quit` → `QApplication.quit()`; o `pyretro-gui` continua no ar.
- **Testado na janela nativa** (`--windowed` e sem a opção, via depuração remota do QtWebEngine): o botão e o F11 alternam nos dois sentidos, o rótulo acompanha, Fechar encerra só a janela
  (servidor 200 depois). A navegação `pyretro-app://` só dispara com gesto do usuário (clique ou tecla reais); chamada de script sem gesto é ignorada. Em `--windowed` a "maximizada" apareceu como
  janela normal no compositor deste teste. 503 Python, 73 testes de página (JS) passam.

## 18/11/2026 — Android 0.31.2: a lista atualiza na hora depois de remover (atrito do V2) (Claude)

- **Sintoma (Victor):** a remoção da ROM do Zool funcionou na 0.31.1, mas o jogo só saiu de "Neste celular" depois de reiniciar o app. **Causa:** `changed()` chamava `reload()`
  no executor `work` (uma thread), o mesmo da sincronização automática (progresso e catálogo, com rede) e dos outros trabalhos de fundo; a recarga ficava na fila atrás deles.
  Valia para toda ação que chama `changed()` (baixar, vincular ROM, pasta, conta Google, editar, catálogo).
- **Correção:** `reload()` roda em executor próprio (`reader`) e a leitura mais nova prevalece (`ReloadGate`: contador de geração; leitura antiga e lenta é descartada).
  A atualização dos Desejados pela rede saiu da recarga e roda no `work`, para não segurar a lista. Depois de uma remoção que tirou o arquivo do celular
  (escopos "Só deste celular" e "Dos dois", sem falhas), a lista é atualizada na hora na thread de UI: `localUri` zerado e, se era entrada só local (sem cadastro, PC ou Drive),
  a entrada sai da lista; o contador da Situação acompanha. Só então a recarga completa corre.
- Testes JVM: 153 (+5, `ReloadGateTest`: geração mais nova prevalece, entrada só local sai, cadastrada fica sem arquivo). Lint ok. APK 0.31.2 (code 55) compilado, **não instalado**; sem teste em aparelho.

## 17/11/2026 — Android 0.31.1: remover ROM não fica mais mudo (bug do V2) (Claude)

- **Sintoma (Victor, Zool → Remover → "Só deste celular"):** só o toast "Conferindo arquivos exclusivos e proteções…" e mais nada. **Causas confirmadas no código:**
  (1) as ações do usuário (`GameFlows`) usavam o mesmo executor de uma thread do trabalho de fundo (`reload`, `extras.wishlist(true)` na rede, `store.synchronize()` no Drive),
  então esperavam atrás de uma sincronização longa; (2) `RomRemoval.plan` listava o Drive inteiro mesmo no escopo "Só deste celular" (lento e sem prazo); (3) o único retorno
  visual era um toast de 3,5 s, e uma exceção virava "Não foi possível concluir." que passava batido.
- **Correção:** executor **separado** para ações do usuário (`actions`, 3 threads) e para o fundo (`work`); `withBusy` mostra **"Aguarde" com o texto do passo e botão Cancelar** até a prévia,
  o erro ou o fim, com **prazo de 30 s** ("Demorou demais" + **Tentar de novo**; resultado tardio é descartado). Vale para remover (prévia e aplicação, esta sem prazo nem cancelar), baixar
  (consultar notebook, procurar no Drive, conjunto CUE/M3U), Moonlight, Adicionar à Biblioteca, atualizar catálogo, conectar Google e Estatísticas. Falha da prévia agora abre aviso com
  "Tentar de novo"; o resultado da remoção também é um aviso, não toast.
- **Drive na prévia:** orçamento de **8 s** no escopo "Só deste celular" (só serve para avisar de última cópia; se estourar, a prévia sai com "Cópia no Drive não conferida") e 25 s nos
  escopos que exigem o Drive (erro claro "O Drive demorou para responder."). `RemovalRules.driveBudgetMs/expired`; 4 testes JVM (`RemovalBudgetTest`, inclusive o escopo local sem consultar o Drive).
- **Log:** `Log.i("PyRetro", …)` no início e no fim de cada fluxo (com duração e erro) e nas ações, sessão de jogo e prazo vencido, para o próximo diagnóstico por logcat.
- Build, lint e 148 testes JVM passaram; APK 0.31.1 (code 54) compilado, **não instalado, não testado em aparelho**.

## 17/11/2026 — Nova navegação, A4c: a casca assume pastas, ROM, conta Google e Opções; `MainActivity` reduzida, Android 0.31.0 (Claude)

- **Na casca (Compose):** escolher a pasta Jogos e a pasta RetroArch, outra ROM deste celular, arquivo no Drive (vincula e baixa), conectar/desconectar a conta Google
  (consentimento por `StartIntentSenderForResult`), baixar conjunto CUE/M3U, **Adicionar à Biblioteca**, **Opções** (pastas, endereço do notebook, catálogo, conta Google,
  notificações), **Estatísticas** e **🎲 Sortear** (no filtro aberto da Biblioteca). Seletores usam `registerForActivityResult` na `ShellActivity`.
- **`MainActivity` reduzida** de 1.785 para ~750 linhas: sem lançador (`exported=false`), sem coleções, grade, Início, ficha, busca, Desejados, navegação por controle da grade nem
  `EXTRA_COLLECTION`. Sobrou só o que a casca ainda abre por `EXTRA_SCREEN`/`EXTRA_ACTION`, e ela **fecha sozinha** quando o último diálogo termina. A notificação de download
  agora abre a `ShellActivity`. `MainActivity.automaticUpdates` virou `AppSync.enabled`.
- **Sobrou para o A5** (diálogos grandes, não são do dia a dia): Texturas HD, saves de PSP/3DS, Espaço e fixados, Lixeira de ROMs, Saves e estados de todos os jogos, Saves na nuvem
  (visão geral), Organizar ROMs novas, índice manual do Drive, playlists, pastas e permissões, apps instalados, alterações pendentes e reordenar fila/cópias parciais. Item A5 no plano e no Notion.
- **Instrumentação:** removi `InterfaceSmoke` e `StatusSmoke` (testavam as coleções e a Situação antigas, que já não existem) e as chamadas deles no `StorageSmoke`; `SaveReviewSmoke` continua
  (usa `MainActivity.keepOpen`). Nenhuma instrumentação foi executada (sem aparelho). Build, lint e 144 testes JVM passaram; APK 0.31.0 (code 53) **não instalado e não testado em aparelho**.

## 17/11/2026 — Nova navegação, correção do A4b: sessão de jogo não se perde com o app morto (Claude)

- Se o Android matasse o processo durante o jogo, ao voltar a `GameFlows.onResume()` rodava antes de a lista de jogos chegar: a sessão era apagada e o tempo e os saves
  se perdiam em silêncio. Agora `PlaySession.resolve` só apaga a sessão quando entrega (jogo achado) ou quando tem certeza de que o jogo sumiu; com a lista ainda
  vazia ela **continua guardada** e é tratada quando o `reload()` entrega os jogos (`deliverSession`). Jogo que não está mais na lista gera aviso ("Sessão de X min de um
  jogo que não está mais na lista…"), não silêncio. 3 testes JVM novos (pendente → entregue, jogo sumido, sem sair de cena). Android 0.30.1.

## 17/11/2026 — Nova navegação, A4b: fluxos da ficha na casca, Android 0.30.0 (Claude)

- **Jogar com o tempo registrado** roda na `ShellActivity`: `GameLauncher` (intent do RetroArch/PPSSPP/Lime3DS/Azahar, antes privada da `MainActivity`, que
  agora a usa) e `PlaySession` (sessão **guardada em disco**: sobrevive se o Android matar o app durante o jogo). Na volta, envia os saves do jogo sem
  perguntar e oferece "Registrar tempo" (1 a 1440 min; Salvar, Salvar e ver saves, Descartar). 8 testes JVM da regra de início, saída de cena e fim.
- **Baixar e fila:** `DownloadFlow` (enfileirar, vincular origem do notebook/Drive, pedir ao notebook que inicie o jogo) compartilhado com a tela antiga.
  Escolha de arquivo, "Notebook indisponível" e "Não achei no Drive" em diálogos Compose; página **Downloads** com iniciar/pausar, tentar de novo e tirar da fila.
- **Saves** (RetroArch, pela nuvem): comparar, sincronizar o que é seguro, resolver conflito (manter o do celular ou usar uma versão da nuvem) e **Esquecer este
  save**, todos com os mesmos textos de confirmação da tela antiga. **Trocar capa** (busca, miniaturas, confirmação antes de substituir) e **Editar** (gênero, datas,
  tempo, comentário, sinopse; só grava o que mudou). **Remover ROM**: mesmas três escolhas, mesma prévia e mesmo texto; só remove depois de "Manter/Confirmar".
- **Continua na tela antiga** (precisa de seletor do sistema, OAuth ou diálogo grande): escolher a pasta Jogos, outra ROM, arquivo no Drive, conectar a conta Google,
  Texturas HD, Adicionar à Biblioteca, baixar conjunto CUE/M3U, saves de PSP/3DS (ID do título) e pasta RetroArch, além de reordenar a fila e cópias parciais.
  O A4c precisa decidir o destino desses.
- Build, lint e testes JVM passaram; APK 0.30.0 (code 51) compilado, **não instalado e não testado em aparelho** (nenhum fluxo foi exercitado de verdade: jogar,
  tempo, download, saves, capa, editar e remover).

## 17/11/2026 — Nova navegação, A4a: Desejados, Busca e Situação/Opções em Compose, Android 0.29.0 (Claude)

- **Busca:** procura pelo nome (e plataforma/gênero, sem acento nem caixa) entre os jogos carregados; quem começa pelo termo vem antes; até 200
  resultados. Campo com anel de foco para o controle. Regra pura `LibraryRules.search`.
- **Desejados:** lista do notebook (cache + atualização online) em cards, filtro por loja (Todos/Steam/PlayStation/Xbox) e página de cada desejo com
  **Comprado** e **Tirar da lista**, sempre com confirmação (mesmas chamadas `NotebookExtras.leaveWishlist`; Comprado também atualiza o catálogo).
- **Situação e opções** (botão "Situação · N" no topo de cada tela): neste celular, notebook (com **Testar conexão**), conta Google, progresso/pendências
  (**Sincronizar agora**), downloads, pastas Jogos/RetroArch e versão. Textos em `SituationRules` (testados). Escolher pasta, conectar conta Google,
  Downloads, Saves na nuvem e as opções avançadas continuam abrindo a tela antiga (`EXTRA_SCREEN`) até o A4b/A4c.
- **Stream** deixou de ser destino: virou uma fileira no Início com os três clientes (XBXPlay, Remote Play, Moonlight).
- Testes JVM +8 (`ShellRulesTest`). Build e lint passaram; APK 0.29.0 (code 50) compilado, **não instalado e não testado em aparelho**.

## 17/11/2026 — Nova navegação, A3: ficha do jogo em Compose, Android 0.28.0 (Claude)

- **Ficha como página** na casca (`GameScreen.kt`), com voltar (botão, gesto e B do controle) e a capa na moldura 3:4. Uma **ação principal** por contexto
  (▶ Jogar neste celular, ⬇ Na fila, ⬇ Baixar, 📡 Transmitir do Xbox/PlayStation/Switch, 🖥 Moonlight, Procurar a ROM no Drive), fileira secundária
  (☆ Favoritar, 📌 Fixar, 💾 Saves, 🖼 Trocar capa, ✎ Editar, Texturas HD, 📚 Adicionar à Biblioteca), **Progresso e tempo** (iniciado/finalizado/platinado e
  nota com −1/−0,1/+0,1/+1) direto na ficha e o raro em **⋯ Mais** (Moonlight, DuckStation, outra ROM, arquivo no Drive, Remover). Mesmos nomes da tela antiga.
- Regras puras em `GameRules.kt` (`GameFacts`, `primary`, `state`, `notes`, `secondary`, `more`, `GameAction`) com 5 testes JVM.
- Favoritar, fixar, progresso e nota são feitos na própria ficha (mesmas chamadas ao `LibraryStore`/`SpaceStore`); finalizar um jogo que está no celular
  ainda oferece a remoção da ROM.
- **Limite honesto:** os fluxos pesados (jogar, baixar, saves, trocar ROM, Drive, editar, capa, remover, textures) ainda rodam na tela antiga: a ficha manda
  `EXTRA_GAME`+`EXTRA_ACTION` e a `MainActivity` executa a ação e seus diálogos. Isso sai no A4, quando as Views antigas forem removidas. Ao jogar, o
  voltar do emulador cai na tela antiga, não na ficha nova.
- Build, lint e testes JVM passaram; APK 0.28.0 (code 49) compilado, **não instalado**, não testado em aparelho (foco do controle, B, capa 3:4).

## 17/11/2026 — Nova navegação, correção do A2: atualização automática também na casca (Claude)

- A casca em Compose virou a entrada, mas a rotina de abertura/retomada continuava só na `MainActivity`: quem abrisse só Início ou Biblioteca nunca
  sincronizava progresso, nunca atualizava o catálogo e nunca baixava capas. Nova `AppSync` (compartilhada pelas duas activities): limite de 15 min
  **do processo** (`due`), passo escolhido por `plan` (Drive conectado → Worker + progresso; pendências → progresso; catálogo com mais de 6 h ou vazio
  → atualiza), pré-busca de capas e sonda do notebook. `MainActivity` passou a chamá-la (comportamento igual; `automaticUpdates` da instrumentação
  agora aponta para `AppSync.enabled`).
- `ShellActivity` chama a rotina no `onResume` (e agenda o `LibraryWorker` no `onCreate`) e recarrega a lista quando a sincronização termina. O
  subtítulo do Início mostra o estado ("Online · atualizado dd/mm/aaaa hh:mm" / "Offline · catálogo em cache de …").
- `GameCard` usa um mapa `key → LibEntry` montado uma vez no `ShellData`.
- 5 testes JVM novos (`AppSyncTest`: limite de 15 min, forçar/desligar, plano, 6 h, texto de estado). Build, lint e testes passaram.

## 17/11/2026 — Nova navegação, A2: Início e Biblioteca reais em Compose, Android 0.27.0 (Claude)

- **Início e Biblioteca abrem direto em Compose**, sem passar pela tela antiga. Início: fileiras do `HomeRules` (Continuar jogando, Recentes, Mais
  jogados, Favoritos, Prontos no celular) e atalhos para Sistemas, Stream e Desejados. Biblioteca: filtros rápidos **Tudo, Jogando, Neste celular,
  Favoritos, Ranking e Finalizados** (com contagem), trocados por **LB/RB** e também ao parar neles com o D-pad; grade adaptativa.
- Dados e lógica não foram duplicados: `LibraryStore.loadGames()` (mesma leitura de catálogo + pastas que a tela antiga usava em `reloadLocal`, que
  agora chama essa função) e `entryOf()`. Regras puras novas em `LibraryRules.kt` (`QuickFilter`, `LibraryRules.apply/counts/step`, `CoverRules.fit`),
  com 6 testes JVM; o Ranking reaproveita `GridRules.ranking`.
- **Cards na moldura 3:4 do N10:** proporção entre 0,62 e 0,9 → `ContentScale.Crop` ancorado no topo; o resto, capa inteira sobre a própria capa
  desfocada (`Modifier.blur`, Android 12+) ou só escurecida abaixo do API 31.
- **Controle:** anel de foco em todo card e chip; cada fileira, a grade e os chips usam `focusRestorer` (guardam o próprio foco). `hasGamepad`
  virou estado reativo via `InputManager.InputDeviceListener` (conectar/desconectar troca a barra inferior pela lateral na hora).
- A ficha continua sendo a da tela antiga: o card abre a `MainActivity` com `EXTRA_GAME` e ela abre a ficha assim que o jogo carrega (também em
  `onNewIntent`). Tema: o app não tinha preferência de tema salva, então segue o do sistema.
- Build, lint e 118 testes JVM (+6) passaram; APK `PyRetro-0.27.0-debug.apk` (code 48) compilado e **não instalado**. **Não testado em aparelho**
  (sem celular ligado, sem emulador): foco real do controle, LB/RB, blur, carregamento das capas e a troca do controle ao vivo.

## 17/11/2026 — Nova navegação, A1: Compose e casca nova do Android 0.26.0 (Claude)

- Dependências do Compose (BOM 2025.05.01, Material 3, activity-compose 1.10.1, plugin do compilador Kotlin 2.1.20): o Gradle baixou tudo com a
  toolchain atual, sem instalar nada novo na máquina.
- `ShellActivity` passa a ser a tela de entrada: tema do modo TV (`PyRetroTheme`: #0b1220, painel #1a2b3f, destaque #81e1ca, claro e escuro),
  barra inferior em retrato e lateral em paisagem ou com controle ligado, quatro destinos (Início, Biblioteca, Desejados, Busca) e pilha
  (voltar chega ao Início, depois sai). Lógica pura em `ShellNav.kt` (`Destination`, `NavStack`, `navLayout`) com 4 testes JVM.
- Telas antigas intactas: cada destino abre a `MainActivity` na coleção certa (`EXTRA_COLLECTION`, também em `onNewIntent`); o Início lista
  Sistemas, Favoritos, Ranking e Stream. A2 a A4 substituem essas telas.
- Build, 112 testes JVM (+4) e lint passaram; APK `PyRetro-0.26.0-debug.apk` (code 47) compilado, **não instalado** (o Victor instala).
  Não testado em aparelho: foco do controle dentro do Compose, tema claro e a troca retrato/paisagem.

## 17/11/2026 — Nova navegação, N10 (2/2): capas na moldura 3:4 (Claude)

- Todos os cards (fileiras, Biblioteca, busca, escolha de capa) e a ficha usam moldura **3:4** (`gui/static/tv/cover-frame.js`). Regra pura
  `coverFit(largura, altura)`, decidida pela proporção real no `load`: entre 0,62 e 0,9 → `cover` ancorado no topo; o resto (caixas largas de N64,
  capas de Steam, quadradas) → `contain` sobre a própria capa desfocada e escurecida (`--cover-url`). Sem mudança no servidor.
- Conferido na tela: Super Mario 64 (N64, larga) fica inteira com fundo desfocado; a versão DS e Final Fantasy XII (0,67) preenchem; Pokémon Ruby
  (GBA, 1:1) fica inteira. Ficha: `#detail-cover-frame` (a capa trocada/enviada por arquivo usa `setDetailCover`).
- Testes: 503 Python e 72 JS (+2 no N10).

## 17/11/2026 — Nova navegação, N10 (1/2): tela cheia sem o diálogo fantasma (Claude)

- Com "Seu console" aberto, "Tela cheia" deixava o `<dialog>` modal por baixo da camada superior do `requestFullscreen`. Agora o diálogo é fechado
  antes de pedir a tela cheia e o rótulo do botão segue o estado ("Tela cheia" / "Sair da tela cheia", também em `fullscreenchange`).
- `gui/app.py`: ao sair da tela cheia do elemento, a janela volta ao estado inicial (tela cheia, salvo `--windowed`) em vez de `showNormal()`.
- Teste JS novo (diálogo fechado antes do pedido; rótulo). Não testado na janela nativa (aberta pelo Victor): vale conferir no V1.

## 17/11/2026 — Nova navegação, N8: a web antiga deixa de ser a entrada (Claude)

- `GET /` agora redireciona (302) para `/tv`; `/diagnostics` e `/tests/test_app.html` continuam. Os arquivos da web (`index.html`, `app.js`,
  `style.css`) **não foram apagados** (N9, depois do uso do Victor); para os testes de `app.js` há `/web`, só por loopback e sem
  `X-Forwarded-For`, igual ao `/tests/test_app.html`.
- Saíram do modo TV os links "Interface completa" (Opções do console e Texturas): a ficha de Texturas manda para Ferramentas → Texturas HD.
  README e `docs/modo-tv.md` atualizados (a entrada é o modo TV; o retorno à interface completa deixou de existir).
- `pyretro-gui` reiniciado com a janela do modo TV fechada (conferido antes). Setup (links/atalhos que apontem para `/`) é do N9.
- Testes: 503 Python (+1: `/` redireciona, `/diagnostics` e `/web`) e 70 JS.

## 17/11/2026 — Nova navegação, N7: o que só a web fazia, agora no modo TV (Claude)

- **Dumps de Switch no Organizar** (🛠 Ferramentas → Organizar ROMs novas): lista os dumps de Switch de Downloads (`/api/switch/upload/pending`)
  com nome da pasta no Drive e gênero editáveis (ou automático) e **Subir** com confirmação (`/api/switch/upload`, mesmo envio da web: confere,
  manda a origem para a lixeira, busca capa e atualiza o índice do Switch). Dump ainda baixando não sobe.
- **Capa a partir de arquivo** (ficha → 🖼 Capa → 📁 Arquivo…): PNG ou JPEG de até 8 MB para `/api/cover/upload` (ROM) ou
  `/api/library/cover_upload` (Biblioteca), com a capa da ficha e dos cards atualizada.
- Conferido: apagar save/estado já está na ficha (💾 Saves → Apagar, com cópia em Backups e confirmação).
- Não portado de propósito: `/api/heavy/send` (envio por adb), obsoleto.
- Testes: 502 Python e 70 JS (+1: Organizar sobe dump de Switch e a ficha troca a capa por arquivo).

## 17/11/2026 — Nova navegação, N6: mouse e teclado completos (Claude)

- **Digitar já busca:** qualquer letra ou número fora de campo e de página abre a busca com o caractere e o foco no campo (com controle, o foco
  continua no teclado da tela); `Ctrl+K` e `/` também. Por isso `y`, `m` e as teclas 1–5 deixaram de ser atalhos: os destinos agora são
  **Alt+1…5** (ou a barra lateral e LT/RT) e o teclado de Y é só do controle.
- **Botão direito = opções do jogo** (`tv/context.js`): menu no cursor com Abrir, Favoritar, Editar jogo, Capa, Saves e Progresso e tempo (os
  painéis abrem já expandidos na ficha); ↑/↓ percorrem, Esc fecha e devolve o foco ao card; a tecla Menu do teclado abre o mesmo menu. O menu do
  navegador não aparece mais. Jogos dos Desejados só têm Abrir.
- Teclado: `Home`/`End` vão ao primeiro/último da região; `[`/`]` pulam de letra; Esc/Backspace voltam. Mouse: botão voltar faz o B, **botão avançar**
  refaz o último voltar; a roda do mouse corre as fileiras na horizontal (já existia, sem prender a página) e o hover só vale no modo mouse.
- Barra de dicas por aparelho atualizada (teclado, mouse e controle).
- Correção: carregar ou recarregar numa rota deixa o foco no conteúdo (filtro rápido ativo, destaque do Início, primeira capa), não na barra lateral; saiu a linha final do `init()` que a focava. Teste JS de carga por rota.
- Testes: 502 Python e 69 JS (+1: digitar, Ctrl+K, botão direito, Home/End e Alt+número). Conferido no navegador embutido com tecla e botão direito reais.

## 17/11/2026 — Nova navegação, N5: ficha do jogo e ferramentas como páginas (Claude)

- A ficha (`#details`) e as ferramentas (`#tool-dialog`) deixaram de ser `<dialog>`: são seções de página (`tv/pages.js`) que ocupam o conteúdo no
  lugar da lista, com a barra lateral à vista (← da ficha leva a ela; trocar de destino fecha a página). Só `settings-dialog` (opções do console)
  e `search-dialog` (teclado da tela, busca e edição de texto) continuam diálogos, como pedido; as confirmações seguem como botões de dois toques.
  O elemento da página tem `open`/`close()` para o código e os testes tratarem página e diálogo igual.
- Ficha: botão **← Voltar** no topo, ação principal (Jogar, Baixar e jogar, Transmitir), fileira secundária (Saves, Editar, Capa, Texturas, Progresso e
  tempo) e **⋯ Mais** com o raro (Personalizar mídia, Baixar, Remover…, Apagar ROM); confirmações que dependem de um desses botões abrem o menu.
- **Voltar devolve à origem:** abrir ficha ou ferramenta grava no histórico de onde veio (coleção, filtros e busca); voltar, e também recarregar na
  ficha e voltar, levam à coleção/filtro de origem em vez do Início.
- Testes: 502 Python e 67 JS (+1: páginas sem `<dialog>`, ⋯ Mais, ← à barra, troca de destino).

## 17/11/2026 — Nova navegação, N4: Biblioteca única (Claude)

- `tv/library.js`: a Biblioteca junta tudo num só catálogo (`/api/tv/catalog`: PC, ROMs leves e pesadas, Switch), cada jogo uma vez. Filtros
  rápidos **Tudo, Jogando, Neste PC, Favoritos, Ranking, Finalizados** (com contagem; LB/RB os trocam no controle) e painel de filtros (sistema,
  gênero, só neste PC e **ordem**: nome, nota, recentes, tempo, plataforma). Estatísticas no cabeçalho (jogos, jogando, finalizados,
  platinados, neste PC, nota média); **Estatísticas** e **Sortear** são botões. Pulo por inicial: `[`/`]` ou o analógico direito para os lados
  (vale na ordem por nome); PageUp/PageDown continuam paginando; o Ranking mostra o pódio.
- As coleções Neste PC, Favoritos, Jogando, Ranking, Sistemas, ROMs leves/pesadas e Pesquisa deixaram de existir como destinos: `load("favorites")`
  e os endereços antigos (`#/favoritos`, `#/neste-pc`, `#/roms-leves/<sistema>`…) viram filtros da Biblioteca. Os filtros vão no endereço
  (`#/biblioteca?f=playing&s=<sistema>&g=<gênero>&o=nota&l=1&q=…`): recarregar e voltar restauram a seleção; mudar filtro troca o endereço sem
  empilhar histórico.
- **Chave canônica:** a chave do catálogo (`rom:ARCADE:19xx`, `pc:<id>`…) é a que as rotas de ficha gravam; `findGameByKey` ainda aceita chaves
  antigas dos links já salvos.
- Correção: jogo multidisco (PS1 "Disc 1/Disc 2") vira um item do catálogo (`core/tv.py:group_discs`, com `discs`): chaves únicas (2.674 → 2.647 itens, 20 jogos com vários discos); "Jogar" junta as opções dos discos e o download pega o primeiro disco que falta.
- Testes: 502 Python e 66 JS (+1: Biblioteca única); os testes das coleções antigas passaram a usar o catálogo da TV e os filtros.

## 17/11/2026 — Nova navegação, N3: barra lateral com 5 destinos e novo Início (Claude)

- `tv/sidebar.js` + `<aside id="sidebar">`: Início, Biblioteca, Desejados, Apps e stream e Ferramentas, num trilho de ícones que abre com rótulos
  ao receber o foco (View/Select, `M`, ← na borda esquerda, ou o mouse). LT/RT (e as teclas 1–5) giram/escolhem os destinos: qualquer um fica a
  no máximo dois passos do Início. Em tela estreita a barra vira uma faixa de ícones acima do rodapé. Pesquisar foi para o topo, ao lado do relógio.
- A fileira das 14 coleções saiu. As visões antigas (Neste PC, Favoritos, Sistemas, Jogando, Ranking, Estatísticas, ROMs pesadas/leves, Sortear)
  ficam numa fileira sob **Biblioteca** até o N4 as transformar em filtros. B no Início leva à barra; B na barra volta ao conteúdo.
- Início: destaque "CONTINUAR" (jogo iniciado mais recente) e fileiras Jogando, Favoritos, Neste PC, Recentes e Mais jogados. Saíram a fileira de
  acesso rápido (os clientes remotos estão em Apps e stream) e "Steam e Heroic" (já contida em Neste PC).
- **"Adicionados há pouco" fica fora:** o cadastro não guarda data de inclusão confiável do jogo, e não inventei dado. Entra só se um campo novo (`adicionado_em`, gravado ao criar o registro) for decidido.
- Correção: ← sem vizinho na própria região (destaque, cabeçalho, filtros, galeria, fileiras) vai à barra lateral; as setas ‹ › das fileiras só entram no foco no modo mouse.
- Testes: 500 Python e 64 JS (+1: cinco destinos e alcance em até dois passos); o teste do Início passou a abrir os clientes remotos por Apps.

## 17/11/2026 — Nova navegação, N2: motor de foco e modo de entrada (Claude)

- `tv/focus.js`: `pickNeighbor` (vizinho por geometria, função pura) e memória por região. As áreas marcadas com `data-region` (menu,
  plataformas, gêneros, ações, destaque, galeria, acesso rápido e cada fileira do Início) lembram o último botão focado; entrar nelas por
  outra direção volta a ele. Dentro da região vale a geometria (a grade da galeria segue a ordem dos cards, como antes).
- `body[data-input="pad|keys|mouse"]` (`tv/input.js`): controle, teclado ou mouse/toque, trocando sem recarregar. Com o controle o cursor some e
  fica o anel de foco; hover só vale no modo mouse (o cursor parado não realça mais um segundo item); no mouse o anel só aparece para foco de
  teclado. Deslocamento de verdade do mouse conta, `pointermove` repetido nas mesmas coordenadas não. A barra de dicas muda com o aparelho
  (letras Xbox/PlayStation, teclado, mouse).
- Fora do N2, de propósito: "foco fixo na fileira" (a fileira correr sob o foco) e a barra lateral ficam para o N3.
- Também: N1 corrigido (`9d59c97`) — `findGameByKey` resolve o endereço da ficha vindo da Biblioteca, Ranking, Jogando e Desejados.
- Testes: 500 Python e 63 JS (+4: vizinho, memória, troca de entrada, chave da ficha).

## 17/11/2026 — Nova navegação, N1: módulos e rotas no modo TV (Claude)

- `gui/static/tv.js` (1.654 linhas) virou o ponto de entrada de módulos ES em `gui/static/tv/` (`api`, `state`, `router`, `focus`, `input`,
  `catalog`, `cards`, `home`, `search`, `settings`, `game*`, `play`, `wishlist`, `tools*`), sem mudar o comportamento. `tv.html` carrega
  `<script type="module">`; o servidor passou a servir `/static/tv/<arquivo>.js`. Estado compartilhado que muda entre módulos fica em `ui`
  (`state.js`); `tv.js` expõe alguns nomes em `window` só para `tests/test_app.html`.
- Rotas por hash (`router.js`): `#/inicio`, `#/biblioteca`, `#/desejados`, `#/apps`, `#/ferramentas[/<id>]`, `#/jogo/<chave>` e, por enquanto,
  uma rota por coleção antiga (`#/neste-pc`, `#/favoritos`, `#/sistemas`, `#/jogando`, `#/ranking`, `#/estatisticas`, `#/sortear`,
  `#/roms-pesadas/<sistema>`, `#/roms-leves/<sistema>`, `#/busca?q=`), que N3/N4 substituem. Recarregar volta à mesma tela (ficha e ferramenta
  reabrem sobre Início/Ferramentas); Alt+← e o botão voltar do mouse percorrem as telas. A ficha e as ferramentas continuam `<dialog>` (N5).
  Filtros (plataforma/gênero) ainda não entram no endereço.
- Testes: 499 Python (+1, rota dos módulos) e 59 JS (+1, ida e volta dos endereços); os testes do modo TV passaram a carregar o `tv.js` como módulo.

## 16/11/2026 — Terceiro lote de Switch (5 jogos) e sincronização de listas

- Subidos ao Drive (`Jogos/ROMs/NSW`, MD5 conferido), cadastrados, capeados e com infos: Xenoblade Chronicles 2 (+ Torna e DLCs), 3 e X Definitive Edition, Thronefall e Tanuki Pon's Summer. Originais de `Downloads` apagados; ficaram só os mods russos (não enviados).
- Heroic: 5 jogos novos (Trash Goblin, Jurassic World Evolution 2, Radiolight, WRC Generations, Knightica). Wishlist da Steam: 13 novos. Kingdom Hearts IV adicionado à lista Xbox (Urban Jungle já estava). Todos com capa e infos (desenvolvedora/data/sinopse da loja da Steam); Escape Academy 2 e Hope in the City usam o cabeçalho horizontal da loja (SteamGridDB não tem).
- Datas de Switch de Thronefall e Tanuki seguem a Steam (PC).

## 11/11/2026 — Segundo lote de Switch (25 jogos grandes por torrent)

- Fluxo: torrent em `~/Downloads` (= `Drive/Temp`) → `rclone copy` direto ao `Jogos/ROMs/NSW/<Jogo>` → `rclone check` por MD5 → só então apagar o
  original e o `Temp` (sem lixeira, a pedido do Victor). **Mover na nuvem não serviu:** o Insync sobe pouco e errado enquanto o torrent grava (o
  update do Astral Chain no `Temp` tinha MD5 diferente do original), então o upload sai do disco local (~1,5 MB/s por arquivo).
- Prontos: Astral Chain, Bayonetta 3, Inkonbini, LEGO Harry Potter Collection, Dragon Ball Z Kakarot, Kirby's Return to Dream Land Deluxe, Hyrule Warriors Definitive Edition, Lost in Random The Eternal Die, LEGO Horizon Adventures, Mario Strikers Battle League, Inazuma Eleven Victory Road, Monster Hunter Rise, Subnautica e Below Zero (originais apagados; Atelier Yumia já no Drive e cadastrado, original local pendente; Wolfenstein Youngblood, Front Mission 2 Remake, Raidou Remastered, Samurai Warriors 5, Xenoblade Chronicles Definitive Edition, Pokémon Shield, Wolfenstein II The New Colossus, Warriors Orochi 4 Ultimate, Police Simulator Patrol Officers (Aesir, 29/10/2024); Inkonbini: Nagai Industries, 30/04/2026). Bayonetta Origins também (MD5 conferido). Os três têm gênero,
  desenvolvedora, lançamento, sinopse e capa do SteamGridDB.
  Lixeira do Drive limpa das sobras do lote de 10/11 (mods em russo etc.). Demais jogos entram conforme os torrents terminam.
- **Encerrado em 12/11:** os 25 jogos do lote estão no Drive (`Jogos/ROMs/NSW`), com MD5 conferido, cadastrados e capeados; originais e `Temp` apagados,
  lixeira do Drive zerada. Sobras de `.part` (Sword, Totori, mod russo do Raidou) apagadas à mão pelo Victor. Transmission fechado e sem torrents.
  Datas e desenvolvedoras escritas de memória (só Inkonbini, Police Simulator e Front Mission 2 conferidos na web): vale revisar.

## 11/11/2026 — PyRetro Shop: índice do Tinfoil para o Switch

- `core/switch_shop.py`: uma chamada `rclone lsjson -R` na pasta `NSW` do Drive gera o índice de shop do Tinfoil
  (`{"files":[{"url":"gdrive:/<ID>#<nome>","size":N}],"success":"…"}`), sem parciais nem extensões fora de `.nsp .nsz .xci .xcz`, e o grava em
  `PyRetro-Nuvem/switch/shop.json` (`rclone rcat`, substitui o anterior). Se o rclone falhar, nada é gravado.
- Chamado por `retrosync switch-shop`, pelo botão **Atualizar índice do Switch (Tinfoil)** em 🛠 Ferramentas › Biblioteca do modo TV
  (`POST /api/switch/shop`, com CSRF) e ao fim do `switch_upload`; falha do índice ali não desfaz o envio, só avisa.
- O índice tem nomes e IDs do acervo: fica só no Drive, nunca no Git. Plano: `docs/historico/plano-switch-shop.md`. Falta o teste real no Switch (V1/V2, do Victor).
  Testes: `tests/test_switch_shop.py`.
- **P2 — credencial do Tinfoil sem rustfoil:** `retrosync tinfoil-auth <client.json> [--escopo readonly|drive] [--saida PASTA]`
  (`core/tinfoil_auth.py`) faz o login OAuth de app instalado (navegador, retorno em `127.0.0.1`, PKCE + `state`, só stdlib) e grava
  `credentials.json` + `gdrive.token` (`{"access_token","refresh_token"}`, formato conferido no fonte do rustfoil) com 0600, por padrão em
  `~/Downloads/COPY_TO_SD/switch/tinfoil/`. O token nunca é impresso. Escopo `drive.readonly`; `--escopo drive` se o Tinfoil recusar.
  Testes: `tests/test_tinfoil_auth.py` (troca de código simulada). O login de verdade é do Victor.

## 10/11/2026 — 28 jogos novos de Switch (NSW) no Drive e na Biblioteca

- Lote da lista de desejos que o Victor baixou: 28 jogos organizados como `ROMs/NSW/<Jogo>/` (base, update e DLC juntos, nomes de pasta
  sem `[NSZ]/[NSP]`). Traduções/mods em russo e sobras foram para a lixeira; Adventures of Mana é um port caseiro e ficou inteiro, como o do Duke Nukem.
- **Achado:** o Insync subiu arquivos enquanto o torrent ainda gravava, e parte das cópias do Drive ficou com o tamanho certo e o conteúdo
  diferente (trechos zerados). Tamanho não prova nada: a conferência foi por MD5 contra o original local, reenvio dos divergentes e só então
  lixeira do original. (A checagem só por tamanho em arquivos pequenos deixou passar 15 arquivos do Adventures of Mana; reenviados da
  lixeira após validar por decodificação e conferidos por MD5.) Final: 125 arquivos, todos com MD5 igual ao original.
- Cadastro pelo servidor (`refresh?source=switch`): 28 novos, 2.873 registros no total. Gênero, desenvolvedora, lançamento e sinopse preenchidos
  (LaunchBox e páginas das lojas). Capas: 23 de 28 (SteamGridDB/ScreenScraper, duas escolhidas à mão). **Sem capa:** Final Fantasy Resonance,
  Hole Digging Simulator 2025, Hole Digging Beach Simulator, Hole Digging Master e Village in the Shade (sem imagem nas fontes).
- Avisos "possível duplicata" do refresh (Graveyard Keeper × 2, Hole Digging Simulator × Beach Simulator) são jogos distintos. Nenhum código alterado.

## 10/11/2026 — Wishlist da Steam: progresso e novas tentativas

- A sincronização da Steam consulta a loja jogo a jogo (115 jogos levaram ~190 s) sem mandar nada à tela; a conexão de progresso podia
  ser cortada no caminho e a tela dizia que tinha caído, embora o job terminasse. Um 429 da loja (~200 consultas por 5 min) cancelava tudo.
- `core/library.py`: `_steam_get_json` tenta de novo em 429, 5xx e falha de rede (5, 20 e 60 s, respeitando `Retry-After`); falha que
  persiste continua cancelando a sincronização sem gravar, para uma lista parcial não tirar jogos. `read_steam_wishlist` aceita `progress`.
- `gui/server.py`: o job mostra "Steam: N de M jogos" a cada 10 e o stream SSE manda `: ping` a cada 15 s sem evento (vale para todos os
  jobs). Modo TV mostra o andamento na linha de status. 489 testes Python passam (6 novos).
- Rodado de verdade: 117 itens na Steam (115 jogos), entrou moon: Remix RPG Adventure e saiu The Gardens Between, que deixou a wishlist.

## 09–10/11/2026 — Os 5 jogos de PS1 retirados na reposição voltaram

- Victor baixou os 5 de PS1 cujos cadastros saíram em 07/11 por falta de ROM: Mortal Kombat Mythologies - Sub-Zero,
  Mortal Kombat - Special Forces, Mortal Kombat Trilogy (Rev 1), RayCrisis - Series Termination e RayStorm (todos USA, `.chd`).
- Organizados de Downloads para PS pelo Organizar, renomeados sem a região (convenção da pasta) e enviados ao Drive com MD5 conferido.
  Cadastros novos com gênero, sinopse, desenvolvedora e lançamento recuperados dos antigos (nenhum tinha progresso); capas NTSC-U pelo
  LaunchBox. Catálogo do Drive atualizado. Jogos não testados no emulador.

## 08/11/2026 — DuckStation removido do PC: PS1 só no RetroArch (PC e celular)

- Pedido do Victor: poucos jogos de PS1 têm pacote de textura, então tudo fica no RetroArch/SwanStation e os atalhos que ele já domina. O que saiu do PC
  foi para a **lixeira**: `~/AppImages/DuckStation-x64.AppImage`, `~/.local/share/duckstation`, o atalho do menu e o ícone; `settings.ini`,
  `playtime.dat` e o atalho ficaram em `~/Games/PyRetro/Backups/DuckStation PC 2026-11-08/`. Os memory cards e estados em `Saves/PS1-DuckStation` foram
  mantidos (há saves de jogos que não estão na biblioteca, como Yu-Gi-Oh!, Crash 3 e Driver).
- PyRetro: o PS1 não tem mais alternativa de emulador (`core/play.py`), o DuckStation saiu dos apps da TV (`core/tv_apps.py`) e das capas
  (`core/capas_emuladores.py`; o job passou a se chamar "Capas do PyRetro no PCSX2 e Dolphin"), o assistente de primeiros passos não o cobra mais
  (`core/firstrun.py`), a aba **Texturas** deixou de oferecer PS1 no PC e no celular (o catálogo nunca teve pacote de PS1; as 58 fontes de fórum
  ficam escondidas) e o exemplo `[memcards.ps1]` aponta para `.srm` do RetroArch. 477 testes Python e 58 de JavaScript passam.
- Setup (`setup-linux-bonesi`): saíram `step_duckstation`, o ícone e o tratamento do DuckStation em `install-emulator-library.py`; 214 testes. Correção à parte:
  o plano do `install-emulator-extras.py` propunha devolver ao Azahar o acesso à pasta antiga do Drive porque o link `sdmc` apontava para uma pasta inexistente
  do acervo novo; agora ele só recria a pasta (aplicado: `~/Games/PyRetro/Saves/Lime3DS/sdmc`).
- O preset CRT global (crt-royale) fica valendo para o PS1 no PC, por decisão do Victor. No celular ele também está ativo: os backups da configuração
  dele (07/11) têm `video_shader_enable = "true"` e `global.slangp` com o crt-royale, e o log do Castlevania de hoje mostrou os passes do shader sendo compilados.
- Pendente para o próximo APK: o aviso "DuckStation guarda texturas em Android/data..." na ficha de jogos de PS do app já não faz sentido.

## 08/11/2026 — PS1 do PC no RetroArch/SwanStation (mesmo princípio do celular)

- Pedido do Victor: o PS1 do PC passa a abrir no RetroArch com o SwanStation, como no celular, com as mesmas escolhas do DuckStation.
  `bonisarch-emulator psx` agora usa o núcleo `swanstation` e `psx-duckstation` abre o AppImage; no PyRetro o "Padrão do sistema" do PS1
  é o SwanStation e a lista de emuladores oferece "DuckStation" por jogo (`core/play.py` `STANDALONE`; testes novos em `test_play.py`).
  O assistente de primeiros passos (`core/firstrun.py`) passou a exigir o núcleo SwanStation e trata o DuckStation como opcional.
- Instalado no PC (com autorização do Victor para o download): núcleo `swanstation_libretro.so` do buildbot oficial (1,5 MB; ELF x86-64,
  `GNU_STACK RW`), BIOS `scph5500/5501/5502.bin` copiadas de `BIOS/PS1` para `BIOS/RetroArch`, `SwanStation.opt` com as opções
  equivalentes (5x, PGXP, true color, 16:9 + widescreen, fast boot) e `PS.rmp` com o analógico como analógico. Detalhes e a tabela
  DuckStation → SwanStation em `docs/emuladores-graficos.md`.
- Saves: o Gran Turismo 2 (único jogo do PC com progresso) foi copiado do `Mcd001.mcd` do DuckStation para `Saves/saves/PS/Gran Turismo 2.srm`
  (cartão bruto de 128 KB, mesmo formato). Originais intactos; estados do DuckStation não migram.
- Teste real no PC (tela bloqueada, por `--max-frames` + captura do RetroArch, saves/estados numa pasta descartável): Castlevania PT-BR chega
  ao título em 16:9 e o GT2 abre, lê o cartão migrado ("Loading Save Data") e o devolve idêntico. Não testei com controle nem em gameplay.
- Desvantagens conhecidas: SwanStation é um fork antigo do DuckStation (sem rewind/run-ahead, deinterlace adaptativo e correções novas), o preset
  CRT global do RetroArch vale para o PS1, e a aba Texturas e o editor de cartões do PyRetro ainda apontam para o DuckStation.
- Setup: `setup-linux-bonesi` ganhou o mesmo (lançador, `install-emulator-extras.py`, testes, docs). Achado à parte: o link `sdmc` do Azahar
  aponta para `~/Games/PyRetro/Saves/Lime3DS/sdmc`, que não existe; não mexi.

## 08/11/2026 — Android 0.25.4: foco do controle reescrito e PS1 no RetroArch

- Navegação por controle (G8): o direcional e o analógico passam a escolher o próximo botão pela posição na tela
  (`padNavigate`), em vez da busca de foco do Android. Antes, Sortear e Estatísticas (fora da vista na fileira de abas)
  só abriam por toque, o direcional parava com o campo de pesquisa selecionado e o pop-up Filtro não respondia.
  Agora: as abas, Sortear e Estatísticas são alcançadas; na pesquisa o direcional sai do campo e o A abre o teclado do
  controle; Filtro e os demais diálogos navegam. Esquerda/direita só andam na mesma linha. Uma trava única (60/110/180 ms)
  garante um passo por toque mesmo se o controle mandar tecla e eixo juntos, e, depois de tocar na tela, o analógico deixa
  o sistema sair do modo toque.
- Teste no S24 Ultra com eventos simulados (`adb shell input gamepad keyevent`; o G8 não estava no celular) e o foco lido
  pelo `uiautomator`: abas → Sortear/Estatísticas, pesquisa ↔ grade, teclado do controle, Filtro, Estatísticas e Situação.
  A trava única e o analógico em modo toque foram compilados, mas não rodados no aparelho. **Falta homologar com o G8 físico.**
- PS1 continua no RetroArch/SwanStation. O DuckStation do celular só abre jogo por caminho de arquivo e exige "Acesso a todos
  os arquivos"; com endereço de conteúdo (do arquivo ou da pasta) ele abre sem o disco, e o switch dessa permissão ficou
  travado no aparelho do Victor. O botão "Abrir DuckStation" só aparece se ele estiver instalado.
- Castlevania (SLPM-86023, tradução PT-BR do japonês) parava no menu da BIOS no SwanStation. Os arquivos de BIOS estavam
  certos (scph5500/5501/5502, MD5 iguais aos do DuckStation); o disco iniciava com `swanstation_BIOS_PatchFastBoot = "true"`
  (valor no `SwanStation.opt` do celular, vale para todo PS1). O estado automático antigo, gravado na tela da BIOS a cada 10 s,
  foi movido para `states/Backup/` no celular. Observação: há um preset de shader CRT (crt-royale) global no RetroArch do celular.
- Backup do DuckStation do celular em `Backups/DuckStation celular 2026-11-08` (Drive): cartões com nome (idênticos aos do PC),
  capas, tempo de jogo, estado automático antigo do Castlevania e as opções do SwanStation e do RetroArch de antes.
  **O DuckStation não foi desinstalado:** `Mcd001/002.mcd` e os estados `*_resume.sav`/`*_0.sav` do celular pertencem só ao
  app (o `adb` não lê) e não existem no PC nem no Drive; o app não sincroniza DuckStation.

## 07/11/2026 — Android 0.25.3: fim das capas "R" no catálogo do celular

- O "R" é o logo mostrado quando o app não liga um arquivo do Drive a um cadastro. Causas corrigidas no `CloudCatalog`:
  título com ponto era cortado como se fosse extensão ("Super Mario Bros. 2" virava "Super Mario Bros", e os três Mario
  disputavam o mesmo arquivo; idem G.I. Joe e Show do Milhão); rótulo de arcade com títulos alternativos ("Samurai Shodown /
  Samurai Spirits (NGM-045)") não casava; discos 2+ de PS1 apareciam soltos — agora herdam o cadastro do disco 1, como no PC.
  3 testes JVM novos (108 no total). Instalada no celular.
- Dados: código do set como nome alternativo em 225 cadastros de arcade (205 apelidos; ex. `mmatrix` em Mars Matrix), para
  o celular casar mesmo quando o título do DAT difere do cadastro. Cadastrados 31 jogos que estavam no Drive sem registro
  (29 de 3DS em `.cci`, Mario Galaxy 2 e FF Crystal Chronicles - My Life as a King no Wii), com capa, gênero, desenvolvedora,
  lançamento (LaunchBox) e sinopse.
- Resultado: catálogo do celular de 2.668 para 2.608 itens, sem duplicatas; PC sem item sem cadastro ou sem capa. Terranigma e
  Vagrant Story estavam duplicados no Drive; Victor escolheu manter `Terranigma.sfc` (tradução PT-BR) e `Vagrant Story.chd`.
  `Terranigma.smc` (original em inglês), `Vagrant Story.cue` e `Vagrant Story.bin` foram para a lixeira do Drive (nenhuma
  outra CUE usava o `.bin`); cache do catálogo do PC atualizado e réplica do catálogo do celular com zero itens "R".

## 07/11/2026 — Reposição das ROMs das coletâneas de Switch (lote 2)

- 38 ROMs de Downloads conferidas pelo CRC (No-Intro e DAT do FBNeo) e enviadas ao Drive com o nome do cadastro,
  conferidas byte a byte: 28 de NES/SNES/Mega Drive/Master System/Game Boy/GBA/Game Gear, 3 de Master System e 7 sets
  de arcade (gradius, gradius2, gradius3, hcastle, mk, mk3, puyopuy2; os clones vieram completos). Catálogo do Drive
  atualizado; os 38 aparecem ligados ao cadastro, com capa (copiada para a pasta de capas do sistema) e sinopse.
- Sonic 2, Mean Bean Machine e Sonic Blast vieram de Master System: os cadastros passaram de Game Gear para Master System
  (mesmo ID), com capa e data da versão de Master System. O Sonic 1 de Master System já existia; saiu o cadastro de Game Gear.
- Victor desistiu dos arcades não encontrados: saíram Puyo Puyo, Contra, Super Contra, Salamander, Life Force,
  Ultimate Mortal Kombat 3, Wonder Boy e Wonder Boy III: Monster Lair (sem progresso). mk4 não roda no FBNeo.
- Saves automáticos de teste do KOF '97 apagados (estado automático e `.fs` no PC, `.fs` no celular).
- Fechamento (Victor: "não vamos mais baixar nada"): Aladdin passou de Game Boy para GBA (veio a versão de GBA);
  Mortal Kombat (GG) e Wonder Boy III (SMS) entraram em espanhol, com o nome do cadastro; entraram também Mortal Kombat 3
  (SMS, Brasil), Mortal Kombat II (GG, espanhol) e mk4 (Arcade; não roda no FBNeo, o Victor ajusta depois). Saíram os que
  ficariam sem ROM: Triple Trouble (só beta), Sonic Drift (só demo), Sonic Chaos, Tails' Skypatrol, Wonder Boy (GG) e os
  5 de PS1. Nenhum cadastro de ROM ficou sem arquivo; lista de reposição apagada.
- Backups em `~/Games/PyRetro/Backups/Reposicao 2026-11-07/`. Celular sincronizado (2.809 jogos).

## 07/11/2026 — Jogos voltam a abrir pelo modo TV; analógico direito rola a tela

- **Corrigido: nenhum jogo abria pelo modo TV depois de ligar o PC.** O `pyretro-gui` sobe com o systemd
  do usuário antes da sessão gráfica e ficava sem `WAYLAND_DISPLAY`/`DISPLAY`; o RetroArch herdava isso,
  abria sem janela e fechava em ~2 s (achado com o KOF '97). `core/desktop_env.py` lê a tela atual em
  `systemctl --user show-environment` a cada lançamento, usado por emuladores, apps da TV e jogos de PC.
  Conferido pelo modo TV: o KOF '97 abriu.
- **Analógico direito no modo TV** rola na vertical e na horizontal a área em foco (ficha, ferramenta,
  página, fileira de capas), com zona morta e velocidade pela inclinação. Pedido do Victor: a cruz só
  mudava o foco e um texto comprido ficava sem como subir.
- **Jogar abre na hora; os saves vêm da nuvem ao baixar o jogo.** O A funcionava, mas o jogo só abria
  30 s depois: a sincronização de saves antes de abrir (prévia sozinha ~15 s) batia o limite, sem nada na
  tela, e o Menu apertado depois coincidia com a abertura. Por decisão do Victor, a sincronização saiu da
  abertura e passou para o fim do download do jogo (não roda com emulador aberto); ao fechar o jogo
  continua igual. Save novo do celular depois do download chega na próxima sincronização; se o PC jogar
  antes, vira conflito na tela de Saves, sem sobrescrever.
- Modo TV mostra letras Xbox no Nova 2 Lite também pelo Bluetooth (`Wireless Controller` 054c:09cc, só ele
  no registro); um DS4 de verdade usa "Botões: PlayStation".
- **PyRetro não passa mais por cima do jogo.** Ao abrir pelo Home, `tools/raise-window.sh` reativava a janela
  a cada segundo por 25 s (contra o Big Picture); um jogo aberto nesse intervalo perdia a frente (medido
  pelo KWin: RetroArch ativo e o PyRetro de volta 27 ms depois). Agora ativa quando a janela surge e só
  volta a trazê-la se a Steam tomar o foco.
- **Jogos ocupam a tela inteira.** RetroArch sem escala inteira (o KOF '97 ficava pequeno no centro);
  widescreen ligado no DuckStation (hack, com o banco de jogos dele desligando os incompatíveis), no Dolphin
  para GameCube e nos cheats do Flycast. PS2, N64 e PSP já estavam. Detalhes e como desfazer em
  `docs/emuladores-graficos.md`.
- 475 testes Python e 58 JS passaram.

## 07/11/2026 — GameSir Nova 2 Lite como controle principal do PC

- O Nova 2 Lite (23501-N2LITE) passa a ser o principal no registro de controles. Pelo cabo ele tenta o
  modo Xbox, a USB recusa (erro -71) e ele fica no modo PS4 (`054c:09cc`), que no Linux tem vibração e
  giroscópio pelo `hid-playstation`. Medido: nome SDL `Sony Computer Entertainment Wireless Controller`,
  GUID `0300e8fe4c050000cc09000011810000`; A/B/X/Y, View e Menu conferidos botão a botão.
- **Corrigido risco nos atalhos do RetroArch** com controles em modo PS4 (Nova 2 Lite e WGP16 Nova II):
  os índices eram os do Xbox, então LT fazia o papel do Back e LT+RB carregava o estado, LT+RT encerrava
  o jogo. `configure_xbox.py` agora escolhe os índices pelo driver (`retroarch: xpad|ds4` no registro).
- Perfil aplicado (cópia em `auditoria/controle-xbox-20261107-124453`): RetroArch (atalhos), Dolphin
  (GameCube, Wii e atalhos) e Azahar (GUID). PCSX2, DuckStation e PPSSPP já serviam pelo SDL.
- Modo TV mostra letras Xbox para o Nova pelo cabo (nome antigo "Sony Computer Entertainment" com o
  PID do DS4 v2). Home abre o PyRetro; a falha da janela ao abrir pelo botão foi do serviço
  `pyretro-guide` (sem `WAYLAND_DISPLAY`), corrigido no setup-linux-bonesi.
- Bluetooth medido como entrada própria (`gamesir-nova-2-lite-bt`: `Wireless Controller`,
  `05009b514c050000cc09000000810000`); o `--auto` do lançador escolhe cabo ou Bluetooth e agora também
  atualiza o `Hotkeys.ini` do Dolphin (antes os atalhos do Dolphin ficavam no nome da outra conexão).
- Círculo (Screenshot) e M não geram evento algum no PC, nem como clique do touchpad: não podem ativar
  atalhos. Alternativa: mapear um botão traseiro para View pelo app GameSir.
- 471 testes Python e 58 JS aprovados. Nenhum jogo aberto e nenhum estado criado ou carregado: os
  atalhos novos ainda precisam de confirmação em jogo.
