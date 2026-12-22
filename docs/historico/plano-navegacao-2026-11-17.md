# Plano da nova navegação (PC e Android) — 17/11/2026

Pedido do Victor depois do uso real: a navegação segue ruim no PC e no celular. Decisões dele em 17/11:

- Refazer a navegação com tempo, nos dois aparelhos, inspirada em Steam Big Picture (interface do Deck),
  Playnite, LaunchBox/ES-DE, Google TV/PS5 e Daijishō/iiSU.
- No PC a interface tem de funcionar **bem com mouse e teclado**, mas **principalmente com controle**.
  Uma interface só, não dois modos.
- **Descontinuar a web (`/`)**, depois que o modo TV cobrir o que só ela faz.
- Android: mesma estrutura, interface **nativa** (Jetpack Compose), mantendo as classes de dados atuais.
  O app continua funcionando sem o notebook.

Ciclo: **P** = pesado (desenho, risco, mais revisão), **L** = leve (critério claro), **V** = Victor.
Executado por outra sessão; cada item termina com testes verdes e um commit pequeno, sem push.

## Diagnóstico

- 14 coleções no topo do modo TV (`gui/static/tv.js`, `collections`), 8 no Android (`COLLECTIONS` em `MainActivity.kt`).
- "ROMs leves", "ROMs pesadas" e "Biblioteca" separam o jogo pelo lugar do arquivo.
- Ficha, ferramentas, busca e configurações são `<dialog>`: sem endereço, sem histórico, o voltar do mouse
  e o Alt+← não funcionam e o foco se perde.
- O mouse foi adaptado depois; a web cobria o mouse.

## Estrutura alvo

- **5 destinos** numa barra lateral: Início, Biblioteca, Desejados, Apps e stream, Ferramentas. Busca sempre no topo.
- **Início**: destaque "Continuar" e fileiras (Jogando, Favoritos, Neste PC, Adicionados há pouco, Recentes).
- **Biblioteca única**: jogos de PC, ROMs leves e pesadas e Switch juntos, sem duplicar. Filtros rápidos (Tudo,
  Jogando, Neste PC/celular, Favoritos, Ranking, Finalizados) trocados por LB/RB; painel de filtros (sistema,
  gênero, só local, ordem). Estatísticas no cabeçalho; Sortear é um botão. Analógico direito/letra pula por inicial.
- **Ficha do jogo é página** com endereço: uma ação principal (Jogar, Baixar e jogar, Transmitir), fileira
  secundária (Saves, Capa, Editar, Texturas, Progresso) e o raro num menu "⋯".
- **Voltar unificado**: B, Esc, Alt+←, botão voltar do mouse e gesto do Android fazem `history.back()`/pilha.
- **Entrada decide o visual**: mexeu o mouse, aparecem cursor, hover e setas; usou o controle, o cursor some e
  aparece o anel de foco. Barra de dicas no rodapé conforme o aparelho (Xbox, PlayStation, teclado/mouse).
- **Teclado**: digitar já busca; Ctrl+K busca; Enter abre; Esc volta. **Mouse**: botão direito = Menu = opções do jogo.
- **Um só motor de foco** por geometria, com memória por região/fileira, foco fixo na fileira (a fileira corre),
  sem armadilha.
- **Android**: barra inferior (Início, Biblioteca, Desejados, Busca) em retrato; barra lateral em paisagem ou com
  controle ligado. Mesmos nomes e ações do PC.

## Itens

### PC (modo TV)

- **N1 (P) — Módulos e rotas, sem mudar o comportamento.** Dividir `tv.js` em módulos ES (`api`, `state`,
  `router` por hash, `focus`, `input`, telas). Rotas `#/inicio`, `#/biblioteca`, `#/jogo/<chave>`, `#/desejados`,
  `#/apps`, `#/ferramentas/<id>`. Pronto: testes JS e Python verdes; todas as coleções atuais ainda abrem;
  recarregar a página numa rota volta à mesma tela; voltar do navegador funciona entre telas.
- **N2 (P) — Motor de foco e modo de entrada.** Módulo único de navegação espacial (vizinho por geometria,
  memória por região), `data-input="pad|mouse|keys"` no `<body>`, cursor escondido no modo controle, barra de dicas
  que muda com o aparelho. Pronto: testes JS do vizinho e da memória; trocar entre mouse e controle sem recarregar.
- **N3 (P) — Barra lateral com os 5 destinos e o novo Início.** Substitui a fileira de 14 coleções. View/Select abre
  a barra; ← na borda esquerda também. Pronto: nenhum destino exige mais de 2 movimentos a partir do Início.
- **N4 (P) — Biblioteca única.** Visão que junta tudo a partir do catálogo atual da TV (sem duplicar jogo com ROM e
  registro), filtros rápidos, painel de filtros, pulo por letra, Estatísticas e Sortear. Pronto: as antigas
  coleções Neste PC, Favoritos, Sistemas, Jogando, Ranking, ROMs leves/pesadas são alcançáveis como filtro; testes.
- **N5 (L) — Ficha do jogo como página.** Reaproveitar as ações atuais; ação principal por contexto; "⋯".
  Ferramentas também viram páginas (`#/ferramentas/<id>`). Pronto: nenhum `<dialog>` para ficha/ferramenta; só
  confirmações e teclado da busca continuam como diálogo.
- **N6 (L) — Mouse e teclado completos.** Hover, menu de contexto no botão direito, digitar para buscar, Ctrl+K,
  roda horizontal nas fileiras, botões 4/5 do mouse. Pronto: dá para usar tudo sem controle.
- **N7 (L) — Portar o que só a web faz.** Envio de dumps do Switch do Downloads (`/api/switch/upload*`) no Organizar;
  capa a partir de arquivo (`/api/cover/upload`, `/api/library/cover_upload`) no Capa; conferir que apagar
  save/state está coberto pela ficha. `/api/heavy/send` (adb) é obsoleto e não será portado.
- **N8 (L) — Desligar a entrada da web.** `/` redireciona para `/tv`; diagnóstico continua; tirar o "voltar à
  interface completa" do Menu; atualizar README e `docs/modo-tv.md`. Não apagar os arquivos ainda.
- **V1 (V)** — Uso real por 1–2 semanas no PC (mouse, Nova 2 Lite, Steam Link) e lista de atritos.
  Corre em paralelo com o Android (decisão do Victor em 17/11); cada atrito vira um item N10, N11…
- **N10 (L) — Atritos do primeiro uso (17/11).**
  - *Tela cheia:* com o "Seu console" aberto, `documentElement.requestFullscreen()` põe a página na camada superior
    por cima do `<dialog>` modal, que continua aberto por baixo (fantasma translúcido). Fechar o diálogo antes de pedir
    a tela cheia; na janela do PyRetro (QtWebEngine, já em tela cheia) o botão alterna a janela pelo Qt e, ao sair
    da tela cheia do elemento, `gui/app.py` volta ao estado inicial (tela cheia, salvo `--windowed`) em vez de
    `showNormal()`. Rótulo do botão conforme o estado ("Tela cheia"/"Sair da tela cheia").
  - *Capas do mesmo tamanho:* moldura fixa **3:4** em todos os cards (fileiras, Biblioteca, busca, escolha de capa).
    Capa com proporção perto da moldura (entre 0,62 e 0,9 de largura/altura) preenche com `object-fit:cover`
    (corte leve, ancorado no topo para não cortar o título); capa larga (caixas de N64/SNES/Genesis americanas,
    capas de Steam) ou muito alta fica inteira com `contain` sobre um fundo da própria capa desfocado e escurecido.
    Decidir pela proporção real no `load` da imagem (`naturalWidth/naturalHeight`), sem mudar o servidor.
    Ficha do jogo: mesma regra, moldura maior. Pronto: nenhuma faixa vazia nos cards; testes JS da regra.
- **N11 (L) — Fechar e tela cheia na janela do PyRetro (V1, 23/11).**
  - *Tela cheia sem efeito:* na janela nativa (QtWebEngine), a janela já abre em tela cheia. O botão pede a tela cheia do elemento,
    e ao sair dela o `gui/app.py` chama o estado inicial, que também é tela cheia: nada muda. Na janela nativa, o botão deve alternar a
    **própria janela** entre tela cheia e janela maximizada com moldura, por uma ponte pequena entre a página e o Qt. Sugestão: uma
    subclasse de `QWebEnginePage` cujo `acceptNavigationRequest` intercepta `pyretro-app://fullscreen` e `pyretro-app://quit` e recusa a
    navegação; a página sabe que está na janela nativa por um marcador no user agent (por exemplo `PyRetroApp/1`). O Qt devolve o estado
    à página com `runJavaScript`, e o rótulo "Tela cheia"/"Sair da tela cheia" acompanha. F11 faz o mesmo. No Chrome (sem o marcador),
    o comportamento atual continua.
  - *Fechar:* pelo Moonlight os atalhos (Alt+F4, Super) não chegam, e não há como sair. Botão **"Fechar o PyRetro"** que o controle
    alcança: no fim da barra lateral (ou no "Seu console") e no Menu. Pede confirmação ("Fechar o PyRetro?"), só aparece na janela nativa e
    encerra a aplicação Qt (`QApplication.quit()`); o servidor `pyretro-gui` continua no ar. Pelo Moonlight, fechar o app encerra a
    transmissão, e isso é esperado.
  - Pronto: os dois testados na janela nativa (`python3 gui/app.py`, com e sem `--windowed`): o botão de tela cheia alterna nos dois
    sentidos, o rótulo acompanha, e Fechar encerra só a janela. Testes JS para a decisão de mostrar o botão e para o rótulo.
- **N9 (L) — Remover a web. Feito em 28/11 (ver changelog).** Depois do V1: apagar `index.html`, `app.js`, `style.css` e as rotas usadas só por
  eles; adaptar testes. Mudança no setup (links/atalhos que apontem para `/`) vai para o setup-linux-bonesi.

### Android

- **A1 (P) — Compose e casca nova.** Dependências do Compose, tema com a identidade atual, Activity com barra
  inferior/lateral e navegação com pilha. Telas antigas acessíveis durante a migração. Pronto: build, testes JVM,
  APK com versão nova.
- **A2 (P) — Início e Biblioteca únicos em Compose.** Neste celular, Catálogo, Sistemas, Favoritos e Ranking viram
  filtros; foco do controle com memória (G8/teclado de eventos `adb shell input gamepad keyevent`).
- **A3 (L) — Ficha do jogo em Compose**, com as mesmas ações e nomes do PC.
- **A4 (L) — Desejados, Stream, Situação/Opções em Compose**; remover as Views antigas da `MainActivity`.
- **A5 (L) — Telas que ainda são da versão anterior (17/11). FEITO em 28/11 (Android 0.35.0): `MainActivity` apagada, tudo em Compose.** A4c levou à casca as pastas, outra ROM, arquivo no Drive, conta Google, CUE/M3U, Adicionar à
  Biblioteca, Opções, Estatísticas e Sortear. Sobraram, na `MainActivity` reduzida (sem lançador nem coleções, abre por `EXTRA_SCREEN`/`EXTRA_ACTION` e fecha
  sozinha): **Texturas HD**, **saves de PSP/3DS** (ID do título), **Espaço e jogos fixados**, **Lixeira de ROMs**, **Saves e estados · todos os jogos**, **Saves na nuvem**
  (visão geral), **Organizar ROMs novas**, **índice manual do Drive**, **playlists do RetroArch**, **pastas e permissões**, **apps instalados**, **alterações pendentes**
  e **reordenar a fila/cópias parciais**. Motivo de não irem no A4c: cada um é um diálogo grande com fluxo próprio (SAF, rclone, notebook) e nenhum é do dia a dia;
  portá-los sem aparelho para testar multiplicaria o risco. Pronto: nenhuma tela da `MainActivity` sobra e ela é apagada.
- **V2 (V)** — Teste no celular com toque e com o G8.

Ordem: N1 → N8, N10, A1 → A4 (com o V1 correndo em paralelo), V2, N9.

## Regras para a execução

- Testes: `python3 -m unittest discover -s tests` e `tests/test_app.html` pelo servidor; JVM e build pelo
  `tools/build_android.py` (ver README). Atualizar os testes que dependiam das coleções antigas.
- Antes de commitar: `git reflog` e `git diff --summary` (o Drive já regrediu refs e tirou `+x`).
- Reiniciar o `pyretro-gui` só com o modo TV fechado. `gui/static/*` não precisa de reinício.
- Não ler `library.json` nem `config.toml`; nada de endereço local, auditoria ou acervo no repositório (público).
- Registrar cada item no `docs/changelog.md` e marcar no Notion.

## Pendências da auditoria do app (28/11/2026, 0.36.2) — pausada a pedido do Victor

**Feito e commitado (sem push):** 0.35.0 (A5, `557b63e`), 0.36.0 Adicionar jogo (`e88f469`), 0.36.1 (`ea03633`: ROM fora do índice do Drive não baixa) e 0.36.2 (`55f7461`: "Onde jogar" da prévia). No aparelho está a 0.36.1; o APK da 0.36.2 está em `cache/artifacts/`.

**Falta da auditoria:** fila de downloads em detalhe; resultado da comparação de Saves na nuvem; saves de PSP/3DS por ID; paisagem; Ranking, Estatísticas e Sortear contra o PC; `adb logcat` completo; Adicionar jogo de ponta a ponta (o notebook não responde pelo celular; só a leitura do JSON foi conferida no PC).

**Falta das correções pedidas pelo Victor (nada começado):**
1. Busca: entrada solta de coleção (Lunar, Advance Wars GBA, Rondo of Blood PCECD) sai sem capa. Usar a capa da entrada, senão a do card pai; mostrar "em <coleção>" e abrir a ficha da coleção; retrô unificado que virou card fantasma não aparece. Ideia: mapa (código, título da edição) → card da coleção/versão a partir de `Edicoes.lista`, aplicado nos cards de id vazio (`CloudCatalog` cria `drive:<código>:<id>`); capa vem de `capas/items` na nuvem.
2. FF VI duplicado: sincronizar depois de `7a53d91` e conferir se sobra um só; se não, investigar cache/índice do app.
3. FF VII duplicado: só depois da fusão no servidor.

**Observações menores:** primeira tecla do controle na Biblioteca cai em "Situação"; ficha de PS1 ainda mostra Saves/Texturas HD; índice manual do Drive lista DS, 3DS, PS e PSP.

## Pendências do app depois da 0.36.8 (28/11/2026, à noite) — pausadas a pedido do Victor

**Feito:** sincronização do diário só baixa o segmento novo (0.36.7); card de versão unificada não herda "Neste celular" (0.36.8); FF VI de SNES apagado do celular com backup (`~/Games/PyRetro/Backups/Celular FF VI SNES 2026-11-28/`); nada do Rondo no celular (`Jogos/PCECD` vazio).

**Falta:**
1. **Toy Story Racer em "Continuar jogando"** (e o FF VI tinha o mesmo problema): o PC tem `iniciado: false` no diário; ver de onde o app tira "Jogando" (`iniciado` do diário, `played:` local ou estado local que vence o do PC), respeitar o do PC e zerar o estado local desse jogo (há "Zerar estatísticas" na ficha, mas ele zera só tempo/Recentes, não `iniciado`).
2. **Rondo na busca:** continua aparecendo solto ("em Castlevania Requiem…") porque o índice do Drive do app não atualizou (o celular estava sem DNS); depois de atualizar o índice (`drive-index-at` = 0 e reabrir), ele deve sumir.
3. **Capas:** 83 jogos da Biblioteca sem item em `capas/items` na nuvem (42 Switch, 27 3DS, 8 Epic…); reconferir depois que a sessão-mãe publicar as faltantes. Identidade = sha256 do id do jogo.
4. **Diário:** o PC publicou o `add` de 2.255 jogos (`b53e46e`); conferir que `remote:pc` chega ao fim e a contagem do app contra os ~2.591 do PC; FF VII ainda aparece duas vezes (fusão do servidor pendente).
5. Auditoria: fila e ranking com nota por jogo de coleção ficaram só parcialmente conferidos.
