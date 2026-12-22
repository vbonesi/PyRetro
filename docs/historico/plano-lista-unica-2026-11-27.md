# Plano de 27/11/2026 (noite): retrô no Drive, o resto vira lista "onde jogar"

Plano fechado com o Victor em 27/11 (noite); nada executado ainda. Marcas: **P** pesado, **L** leve, **V** Victor.

## Decisões já tomadas
- **Fica no Drive (retrô):** NES, SNES, Mega Drive, Master System, Game Gear, GB, GBC, GBA, N64, PC Engine,
  PC Engine CD e Arcade (FBNeo). Cerca de 10 GB.
- **Sai do Drive (lixeira, 30 dias para desfazer):** ROMs de PS1, PS2, PSP, DS, 3DS, GameCube, Wii e **todos** os
  dumps de Switch. Cerca de 505 GB mais a pasta NSW. **Ficam (Jogando, conferido pelo Victor):** PS2 Guitar Hero III e
  Need for Speed: Underground 2; Switch Life is Strange: True Colors, Portal 2, Squad 51 vs the Flying Saucers, Streets of
  Rage 4, Super Mario Bros. Wonder, Zelda: Breath of the Wild e Touhou Luna Nights. Os dois de PS1 em Jogando saem.
- **O card fica:** nota, tempo, finalizado, saves e sinopse continuam no banco.
- **Jogos que o Victor já tem** (Steam, Epic, GOG, Xbox, PS4 etc.) continuam separados por loja, como hoje.
- **Jogos que ele não tem** viram um card só, "Quero jogar", que mostra onde o jogo existe entre as plataformas
  dele: **Switch, PS4, Xbox Series S, PC e Switch 2** (Switch 2 só por emulação, por enquanto). Ordem de
  prioridade no card: **Switch e PS4 primeiro**, depois Xbox e PC.
- Cada plataforma mostra um **tamanho aproximado em GB** (ordem de grandeza, sem fonte).
- Se existe no PS4, o card mostra PS4 (as marcas "não" da planilha não tiram a plataforma).
- **Steam e Xbox continuam como listas de preço** (IsThereAnyDeal acompanha a Steam): o que roda no PC fica na
  lista da Steam; o PyRetro gera a lista do que falta adicionar na wishlist da Steam e na do Xbox, para o Victor
  acompanhar preço pelos dois (não há API para escrever wishlist; ele adiciona à mão).
- Quando o Victor baixa ou compra, indica no app em qual plataforma (e, se for PC, em qual loja); o card passa a
  "tenho" naquela loja.
- **Pesquisa de disponibilidade:** IGDB (plataformas e ports de cada jogo) + lojas; web só onde o IGDB falhar.
  Campo manual por plataforma ("tem/não tem", confirmado pelo Victor) vence a pesquisa.

## Fases propostas
- **F0 (L)** Cópia de segurança: retrato completo do banco pela API e manifesto (nome, tamanho, MD5, ID do Drive)
  de tudo que vai para a lixeira.
- **F1 (P)** Modelo de dados: `onde_roda` por plataforma (existe, tamanho aproximado, manual), estado
  `quero jogar`/`tenho em <loja>`, ação "baixei/comprei em…"; junção de cards repetidos entre listas; sync da Steam
  sem apagar card.
- **V0 (V)** Criar o app de desenvolvedor da Twitch para o IGDB e pôr a chave no config (não no chat).
- **F2 (P)** Pesquisa: IGDB para todos os cards fora do retrô e dos Desejados; tamanhos aproximados; relatório
  das dúvidas.
- **F3 (L)** Modo TV: selos de plataforma na ordem de prioridade, filtros "Roda no PS4/Switch/…", ação de escolher
  onde jogar. Android depois.
- **F4 (L)** Listas "falta na wishlist da Steam" e "falta na wishlist do Xbox".
- **V1 (V)** Victor revisa a lista de remoção e corrige disponibilidades à mão.
- **F5 (L) — feito em 28/11 (ver changelog).** Remoção para a lixeira do Drive (exceto a lista de Jogando acima), catálogo e índice do celular
  atualizados; sistemas fora do retrô deixam de oferecer download no PC e no Android.
- **F6 (L)** Sortear em quatro grupos; aposentar o PyRetro Shop.

## Decisões da segunda rodada
- **Sync da Steam nunca apaga card:** jogo que sai da wishlist da Steam só gera aviso.
- **Celular:** as ROMs que já estão lá ficam (o Victor apaga à mão). Daqui em diante o PC e o Android só baixam ROM retrô.
- **Sortear** em quatro grupos: jogos retrô; quero jogar que existe no Switch ou no PS4; jogos que já tenho (PS4, Xbox, PC);
  todos.
- **PyRetro Shop (Tinfoil) aposentado:** sai o índice `shop.json` do Drive, o botão e o comando; o Victor tira do SD
  `credentials.json`/`gdrive.token` e a fonte gdrive do Tinfoil.
- **Emuladores ficam** no PC e no celular (PCSX2, Dolphin, PPSSPP, Azahar, SwanStation etc.): quando não houver versão
  de Switch ou PS4, o Victor joga por eles.

## F2b — unificar as edições de um mesmo jogo (28/11/2026)

Decisões do Victor: **remaster, remake ou port de um jogo só** = card único com a cara da edição mais moderna (nome, capa, sinopse); as antigas ficam dentro, em `edicoes`, e o progresso (nota, finalizado, tempo, observações) migra, com os IDs antigos em `ids_antigos`. **Coleção** (Castlevania Requiem, Mega Man X Legacy Collection 2, Uncharted: The Nathan Drake Collection) = card da coleção, com a lista dos jogos de dentro (nome e plataforma originais); os cards antigos viram entradas, e uma ROM retrô que fica no Drive continua jogável a partir da entrada (e aparece no grupo retrô).

> As ferramentas de rodada única de `tools/` e as rotas que só elas usavam saíram do repositório em 12/12/2026 (auditoria 4.7); os nomes abaixo são registro histórico e continuam no histórico do Git.

- **Etapa 1 (feita): proposta, sem aplicar.** `tools/proposta_unificacao.py` usa `remakes`, `remasters`, `ports` e `bundles` do IGDB (e o nome, marcado [?], quando o IGDB não liga o card original ao jogo da coleção) e escreve `~/Downloads/PyRetro - proposta de unificação.txt` (fora do Git): 35 coleções e 12 versões. DLCs e expansões ficam fora das coleções.
- **Etapa 2 (feita): código, sem gravar no banco.** `core/edicoes.py`: `propor`, `unificar` (em memória; guarda o registro completo de cada card absorvido), `resolver_id` (alias) e `aplicar_proposta` (simula por padrão). Testes em `tests/test_onde_roda.py`.
- **Falta:** o Victor revisar a proposta (parte do V1); depois, aplicar pela API (rota ainda não criada de propósito) e mostrar `edicoes` na ficha e nos selos do modo TV e do Android. Casos com [?] e coleções com jogos sem card próprio pedem decisão: itens sem card viram só linha da lista.

## Adicionar jogo com preenchimento automático (28/11/2026)

Código em `core/adicionar.py`; tela do modo TV em Ferramentas → ➕ Adicionar jogo (também em ⋯ Ações da Biblioteca); testes em
`tests/test_adicionar.py` e `tests/test_app.html`. O Android usa as mesmas rotas (todas POST com o token CSRF; `X-PyRetro-CSRF`).

Corpo comum: `{nome, plataforma, loja?, situacao}`. `plataforma` = `switch`, `switch2`, `ps4`, `xbox`, `pc` (exige `loja`: `Steam`, `Epic`,
`GOG` ou `Amazon`) ou um código retrô (`FC SFC MD SMS GG GB GBC GBA N64 PCE PCECD`, só `tenho`/`joguei`). `situacao` = `quero`, `tenho` ou `joguei`.

- `POST /api/adicionar/buscar` → `{ok, candidatos: [{igdb_id, nome, ano, plataformas: [rótulos], capa}]}` (até 5, sem DLC; IGDB com cache).
- `POST /api/adicionar/preparar` (+ `igdb_id`) → simulação, nada é gravado: `{nome, plataforma, situacao, campos: {genero, desenvolvedora, lancamento,
  sinopse, sinopse_lingua: "pt"|"en"}, capa_url, onde: {plataformas}, steam_appid, relacionados, duplicata: {mesmo: {id, nome, plataforma}|null,
  relacionados: [{id, nome, relacao}]}, faltando: [...]}`.
- `POST /api/adicionar/aplicar` (+ `igdb_id`, `modo`, `alvo_id?`) → `{id, nome, criado, faltando, unidos, jogar, capa}`. `modo`: `criar` (recusa se já
  há card do mesmo jogo, erro 400), `atualizar` (+ `alvo_id` = `duplicata.mesmo.id`; só preenche o que está vazio, nunca troca o que o Victor escreveu) ou
  `unir` (cria o card e absorve `duplicata.relacionados` como versões, via `core/edicoes.py`).
- Preenchimento: capa (IGDB; SteamGridDB se faltar), gênero (IGDB → categorias do acervo; "hack and slash" vira Ação), desenvolvedora, lançamento
  (data do IGDB), `onde_roda` (mesma lógica do F2), sinopse (Steam pt-BR quando o IGDB dá o appid; senão o resumo do IGDB em inglês com
  `sinopse_lingua: "en"`). `tenho`/`joguei` põem a fonte de posse (`psn`, `steam`…) e `jogar = tenho`; `joguei` marca iniciado; `quero` deixa
  `fontes` vazio e `jogar = quero`. O card guarda `faltando` (`capa`, `genero`, `desenvolvedora`, `lancamento`, `sinopse`, `sinopse_pt`) para a
  análise com IA completar depois. Erros: 400 (dado inválido), 502 (IGDB fora do ar ou sem chave).

## Coleções com nota por jogo, "Tenho: …" e mesmo jogo em várias lojas (28/11/2026)

Código: `core/colecao.py`, `core/mesmo_jogo.py`, `onde_roda.tenhos`; testes em `tests/test_colecao.py` e `tests/test_mesmo_jogo.py`; modo TV em `game.js`/`library.js`.

- **Progresso por jogo de coleção.** Entrada de `edicoes` com `tipo: "item"` guarda `progresso` = `{nota (0–11), iniciado, finalizado, platinado, tempo "hh:mm:ss",
  observacoes, data_final}`. `core/edicoes.unificar(tipo="colecao")` não funde mais o progresso no card: ele fica na entrada. Versão continua com uma nota no card;
  `edicoes` de versão só guardam histórico.
  `POST /api/colecao/progresso` `{id, entrada (nome do jogo), campos: {nota?, finalizado?, tempo?...}}` → `{ok, progresso}` (400 nota fora de 0–11 ou entrada que não
  existe; 404 card desconhecido). `GET /api/estatisticas` soma as entradas (com_nota, nota_media, zerados, jogando, platinados, tempo). Ranking: no cliente, cada entrada com
  nota é um item "Jogo (Coleção)" (`core/colecao.ranking()` tem a mesma regra para o servidor); o card da coleção só entra com nota própria.
- **`tenho_em`.** `tracking.tenho_em` no `/api/tv/catalog` = `[{plataforma, loja, rotulo}]` (Switch, PS4, Xbox, PC com loja, Switch 2), derivado das fontes de posse e do `jogar`.
  Ficha e cartão mostram "Tenho: Switch · Steam" (cartão só com 2+).
- **Mesmo jogo em várias lojas.** `POST /api/mesmo-jogo/previa` → `{claros: [[card]], duvidosos: [{cards, motivos}]}`; `POST /api/mesmo-jogo/aplicar` funde só os claros
  (nota = a maior, tempo somado, ids antigos em `ids_antigos`, nomes em `nomes_alt`). Duvidoso = Switch+Switch 2, coleção/versão, ids do IGDB diferentes ou nomes diferentes.

### Mesmo jogo: detecção forte e "joguei em…" (28/11/2026, noite)

- `core/mesmo_jogo.chave_forte(nome)`: sem acento, ™/®, pontuação (`:` `-` `—`) e sufixos de edição (Complete, Game of the Year, Definitive, Enhanced, Premium,
  Wild Hunt, Remastered, Legacy…); `GTA` = Grand Theft Auto. Casa por id do IGDB (`pesquisa.igdb_id`) **ou** nome forte; entram cards de posse, só de desejo e com progresso.
  `previa` devolve `{claros, duvidosos, retro}`; cada grupo traz `cards` (com `situacoes`), `motivo` (por que casou) e, nos duvidosos, `motivos` (`[?]` = compra, assinatura ou
  empréstimo? quando um card de console tem progresso e há outra loja, ou um card só de desejo tem progresso). `retro` = card com ROM e fonte de loja (ex.: Celeste GBA), só aviso.
- **Situação por plataforma:** `tenho` (fonte de posse; `tracking.tenho_em`), `quero` (wishlist) e `joguei` (`joguei_em: [{plataforma, loja, via: emprestimo|assinatura|demo,
  servico}]`, vem em `tracking.joguei_em`). O progresso (nota, tempo, finalizado) fica no card. A ficha mostra "Tenho: Steam · Joguei: Xbox (Game Pass)".
  `POST /api/onde-roda/joguei-em` `{id, plataforma, via, loja?, servico?, remover?}` → `{joguei_em}` (400 via inválida). Na fusão (`fundir(ids, via={id: {via, servico}})`) a posse do card
  marcado vira `joguei_em`, não `tenho`; o desejo da plataforma que já é minha sai. Nada é aplicado sem o "pode" do Victor.


## Próximos itens (pedido do Victor, 28/11/2026 noite)
- **S1 (L) — feito em 28/11 (servidor e modo TV; Android pela sessão do celular). Sortear "dá para jogar no celular":** grupo novo no Sortear (PC e Android) com o que roda no celular: ROM retrô no Drive ou já no aparelho, Android nativo. Critério: o grupo só sorteia jogo com download ou abertura possível no celular.
- **S2 (L) — feito em 28/11 (servidor e modo TV; Android pela sessão do celular). Filtro por console:** volta o filtro de plataforma, agora pelos consoles em que o jogo existe (`onde_roda`: Switch, Switch 2, PS4, Xbox Series S, PC) mais cada console retrô individual (Arcade, NES, SNES, Mega Drive, Master System, Game Gear, GB, GBC, GBA, N64, PC Engine, PC Engine CD), também pelas entradas das coleções. No modo TV, no painel lateral de filtros; no Android, no "Filtro ▾". Critério: escolher "PS4" lista todo card que existe no PS4, seja ele tenho ou quero.

### Contrato S1 e S2 para o Android (28/11/2026)

- **S1, grupo "Dá para jogar no celular":** `GET /api/sortear/systems` ganhou o grupo `{code: "celular", label: "📱 Dá para jogar no celular", kind: "grupo"}`; `GET /api/sortear?system=celular[&genero=…]`
  sorteia dentro dele (o mesmo formato do Sortear de sempre). A regra (`core/sortear._pool_celular`): (a) ROM retrô **que está no Drive** (sistemas
  `ARCADE FC SFC MD SMS GG GB GBC GBA N64 PCE PCECD`, leves e pesados; as entradas de coleção com ROM retrô entram pela própria ROM, sem entrada duplicada);
  (b) jogo **Android nativo** (card de plataforma `Android`, não oculto, com posse; só desejo não entra). Nunca PS1, PS2, PSP, DS, 3DS, GameCube, Wii nem console moderno.
  `GET /api/sortear/celular` → `{regra, total, jogos: [{code, name, kind}]}` para o Android conferir a mesma lista. No Android: sortear entre o que o catálogo do Drive tem para
  esses sistemas e os cards Android com posse, igual.
- **S2, filtro por console:** cada item de `/api/tv/catalog` ganhou `consoles: [string]` (`core/consoles.py`): as plataformas modernas em que o jogo existe segundo `onde_roda`
  (`switch`, `ps4`, `xbox`, `pc`, `switch2`, na ordem de prioridade; **tenho ou quero**, não importa) mais os códigos retrô do card: o `code` da ROM, a fonte `rom:X` e as entradas
  de coleção (`edicoes` de `tipo: "item"` com `rom: "rom:X"`). Entrada de versão e de sistema fora do retrô (PS2 etc.) não contam. Rótulos retrô (ordem da tela): Arcade, NES (`FC`),
  SNES (`SFC`), Mega Drive (`MD`), Master System (`SMS`), Game Gear (`GG`), Game Boy (`GB`), Game Boy Color (`GBC`), Game Boy Advance (`GBA`), Nintendo 64 (`N64`), PC Engine (`PCE`),
  PC Engine CD (`PCECD`). Escolher "PS4" lista todo card com `ps4` em `consoles`. No modo TV é o filtro "Console" do painel lateral (modern + "Quero jogar" + seção Retrô, sem consoles vazios).
  No Android ("Filtro ▾"): calcular `consoles` do card com a mesma regra a partir de `onde_roda`, `fontes` e `edicoes`.


## S3 — Sortear e filtros num modelo só (aprovado e feito em 28/11/2026 no servidor e no modo TV; Android pela sessão do celular)

**Auditoria do que existe (`core/sortear.py`, `gui/static/tv/catalog.js`, Android `OndeRoda`):**
- O Sortear tem seis grupos fixos (`retro`, `geracoes`, `quero`, `tenho`, `celular`, `todos`), cada um com uma regra própria, e um filtro de gênero à parte. Eles não conversam com os filtros da Biblioteca.
- `tenho` só olha PS4, Xbox e PC: **o Switch ficou de fora**, embora agora seja o console principal. `quero` só olha Switch e PS4.
- `retro` e `celular` sorteiam **arquivos de ROM**, não cards. O mesmo jogo pode sair por dois caminhos, e uma ROM sem card aparece sem dados.
- `geracoes` depende de `rom:PS…` nas fontes. Depois do F5 quase nada disso tem arquivo, então ele sorteia jogo que não abre em lugar nenhum.
- A Biblioteca tem filtros rápidos, um painel lateral (plataforma, gênero, ordem, onde roda) e o S2 (console). São três jeitos de dizer "onde".

**Proposta: um filtro só, e o Sortear é "sortear desta lista".**
1. **Filtro único** (modo TV, painel lateral; Android, "Filtro ▾"), em seções verticais, com contagem ao lado de cada opção:
   - **Onde jogar** (várias): *Neste aparelho* (no celular: ROM retrô e Android nativo; no PC: retrô, emulados e jogos instalados), Switch, Switch 2, PS4, Xbox, PC e cada retrô.
   - **Situação**: Tenho, Quero, Jogando, Não comecei, Finalizado.
   - **Gênero** (várias).
   - **Ordem**: A–Z, nota, recente, tempo e tamanho.
   - Os filtros ativos aparecem como fichas no topo ("Switch · Tenho · RPG ✕"), e "Limpar" volta tudo.
2. **🎲 Sortear** vira um botão em **qualquer lista filtrada** (Biblioteca, Desejados) que sorteia um card daquela seleção. Sem lista própria, sem regra própria.
3. **Atalhos prontos** (a página Sortear vira uma grade de atalhos que só preenchem o filtro e sorteiam):
   - "Jogar agora aqui": neste aparelho, Tenho ou retrô, não finalizado.
   - "Algo no Switch hoje": Switch, Tenho, não finalizado.
   - "Da lista de desejos": Quero, com escolha de plataforma.
   - "Retrô aleatório": todos os retrô.
   - "Continuar": Jogando.
4. O sorteio é sempre de **cards**, que já trazem as entradas de coleção. ROM sem card não entra.
5. O último filtro fica guardado por tela, e no celular o atalho padrão é "Jogar agora aqui".

**Critério de pronto:** a mesma combinação de filtros dá a mesma contagem no PC e no celular. Sortear com um filtro ativo nunca traz um jogo fora dele. Os seis grupos antigos somem, ou viram atalhos. Testes Python, JS e JVM.

### Contrato S3 para o Android (28/11/2026) — `core/filtro.py`, mesmo modelo no servidor e no modo TV

**Filtro** (quatro seções; entre seções vale **E**, dentro de cada seção as opções marcadas valem **OU**). Parâmetros de rota (CSV) e nomes na tela:

| Parâmetro | Valores | Regra |
|---|---|---|
| `onde` | `aqui`, `switch`, `ps4`, `xbox`, `pc`, `switch2`, `retro:ARCADE`, `retro:FC`, `retro:SFC`, `retro:MD`, `retro:SMS`, `retro:GG`, `retro:GB`, `retro:GBC`, `retro:GBA`, `retro:N64`, `retro:PCE`, `retro:PCECD` | Moderno: `onde_roda[p].existe == true` (tenho ou quero) ou `p` em `consoles`. `retro:X`: `X` em `consoles` do card (S2). `aqui`: ver abaixo. |
| `situacao` | `tenho`, `quero`, `jogando`, `nao_comecei`, `finalizado` | `jogando`: `iniciado` e não `finalizado`. `nao_comecei`: nem `iniciado` nem `finalizado`. `finalizado`: `finalizado`. `tenho`: posse (`tracking.tenho_em`) ou retro com ROM (no Drive, baixada ou local). `quero`: `jogar.estado == "quero"`. **Se `onde` tem plataforma moderna, `tenho`/`quero` valem só nelas** ("Switch · Tenho" = posse no Switch; "PS4 · Quero" = desejo que existe no PS4). Sem plataforma moderna em `onde`, valem em qualquer uma. |
| `genero` | nomes de gênero (`tracking.genero`) | igual ao nome. |
| `q` | texto | contido no nome, sem acento nem caixa. |
| `ordem` | `nome` (padrão), `nota`, `recente`, `tempo`, `tamanho`, `plataforma` | só ordena. `tamanho` = maior `onde_roda[p].gb`. No servidor `recente`/`tempo` caem em nome (tempo e último jogo moram no aparelho). |
| `dispositivo` | `pc` (padrão), `celular` | muda só o `aqui`. |
| `lista` | `biblioteca` (padrão), `desejados` | Desejados = cards só de desejo (todas as fontes `wishlist:*`), fora do catálogo. |

- **`aqui`, no PC:** `local == true` (instalado ou ROM no PC). **No celular (`dispositivo=celular`; no Android, calcule do próprio aparelho):** ROM retrô baixada ou no Drive, ou card Android com posse. O PC devolve a mesma regra com `dispositivo=celular` para conferência.
- **Contagens:** cada opção mostra quantos cards entrariam se ela fosse marcada **com as outras seções aplicadas e a própria seção solta** (assim dá para trocar de console vendo quanto viria). `total` = cards da seleção atual.
- **Fichas** no topo: uma por opção marcada (`Switch · Tenho · RPG ✕`) e "Limpar". Atalhos só preenchem o filtro.

**Rotas (todas GET; erro 400 com `{error}` para valor desconhecido):**
- `/api/filtro?<filtro>` → `{filtro, total, onde: {opção: n}, situacao: {opção: n}, genero: {nome: n}}` (opções de `onde` sem jogo e não marcadas ficam fora).
- `/api/filtro/sortear?<filtro>` → `{total, game}` com um **card** da seleção (item do catálogo, nunca entrada de coleção; 404 `{error, total: 0}` se vazia). Sortear nunca sai do filtro.
- `/api/filtro/atalhos` → `{atalhos: [{id, rotulo, filtro, lista?}]}`: `aqui` "Jogar agora aqui" (`onde=aqui`, `situacao=jogando,nao_comecei`), `switch` "Algo no Switch hoje" (`onde=switch`, `situacao=tenho`), `desejos` "Da lista de desejos" (`lista=desejados`, `situacao=quero`; a tela deixa escolher a plataforma), `retro` "Retrô aleatório" (todos os `retro:*`), `continuar` "Continuar" (`situacao=jogando`).
- **Compatibilidade:** `/api/sortear`, `/api/sortear/systems` e `/api/sortear/celular` (Android 0.37.x) continuam como estão; o modo TV deixou de usá-los. Só saem quando o Android migrar.

**Guarda por tela:** o último filtro fica guardado por tela (`Biblioteca` e `Desejados`), cada uma com o seu; no celular o atalho padrão é "Jogar agora aqui".

**Correções do S3 (28/11/2026, noite):**
- **ROM sem card não entra (regra única).** Com algum filtro ativo (`onde`, `situacao` ou `genero`), item do catálogo **sem `id`** (ROM do Drive sem cadastro: Super Turrican, Mega Turrican, Advance Wars…) não conta nem é sorteado, no servidor, no modo TV e no Android. Sem filtro, a lista mostra tudo.
- **Linhas de ROM trazem o registro.** `tracking` das linhas de ROM (DS, PS2, PSP, retrô) agora leva `onde_roda`, `jogar`, `fontes`, `edicoes`, `tipo_card`, `joguei_em`, `plataforma` (e `tenho_em` derivado), então `consoles` e o filtro enxergam Dementium & cia. no Switch/PS4/PC. O Android deve calcular `consoles` das linhas de ROM com o mesmo registro (não ignorar `onde_roda` delas).
- **"Neste aparelho" no celular** (`dispositivo=celular`): card com `id` e ROM retrô no Drive, baixada ou local, ou card Android com posse. Servidor: **1.027** (1.034 antes de tirar as 7 ROMs sem card do PC/Drive). Para achar a diferença com o app, `GET /api/filtro?onde=aqui&dispositivo=celular&ids=1` devolve `ids` (ordenados): compare com os ids do app.
- **Chave de ROM sem extensão (28/11, noite):** `recent.rom_key` tratava ". 2" de "Super Mario Bros. 2" e "Show do Milhao - Vol. 2" como extensão, e `group_discs` fundia SMB/2/3, G.I. Joe 1/2 e Show do Milhão 1/2 num card só (os outros sumiam do catálogo). Agora só ".letras" (até 5) conta como extensão; as 5 ROMs voltaram ao catálogo e "aqui no celular" foi para **1.031**. Extensões do Android devem seguir o `config.toml` (MD `md bin smd gen`, SFC `sfc smc fig swc bs`).
- **Card de coleção não conta como "aqui" pelas entradas** (ex.: Turrican Flashback, de Switch, com entradas SFC e MD): só a ROM própria do card (item com `code` retrô) conta; as ROMs das entradas já entram pelos seus cards.

### Regra tenho × quero (29/11/2026) — `core/onde_roda.estado_regra`, usada por `core/filtro.py`

Palavras do Victor: tudo que não está em loja oficial (Steam, Xbox, PSN, GOG, Amazon, Epic…), nem em ROM, nem em Jogando vai para **quero**.
- **tenho** = (1) fonte de posse que não seja `wishlist:*` nem `rom:*` (`steam`, `xbox`, `psn`, `psn:fisico`, `switch`, `switch2`, `heroic:*`); (2) fonte `rom:*`; (3) `iniciado` e não `finalizado`.
- **quero** = o resto, inclusive cards de unificação que só têm `wishlist:*` ou nenhuma fonte.
- Sem exceção manual: "tenho" sem loja oficial, ROM nem Jogando vira quero (Jamboree, Hello Kitty, Wylde Flowers: ROM saiu do Drive depois de instalada no Switch); retrô (`eh_retro`) não carrega `jogar`.
- Filtro S3: `quero` e `tenho` seguem o estado **efetivo** (`onde_roda.estado_efetivo`: regra, senão o gravado). O Android deve calcular o mesmo a partir de `fontes`, `iniciado`, `finalizado` e `jogar` do card; `jogar` gravado passa a bater com a regra depois da migração.

### Atalhos de console e filtro `sem_outra` (29/11/2026)
- Novo parâmetro de filtro `sem_outra=1` (`core/filtro.casa_sem_outra`): com plataforma moderna em `onde`, tira o card que o Victor já **tem** em outra plataforma moderna (tenho em Steam/Xbox/PC etc.). Android: igual (`tenho_em` do card ∖ plataformas de `onde` vazio).
- `/api/filtro/atalhos` agora devolve 8 atalhos: `aqui`, `switch` ("Algo no Switch hoje": `onde=switch&sem_outra=1`, tenho ou quero), `ps4` ("Algo no PS4": `onde=ps4&sem_outra=1`), `xbox` ("Algo no Xbox": `onde=xbox&situacao=tenho`), `pc` ("Algo no PC": `onde=pc&situacao=tenho`), `desejos`, `retro`, `continuar`.
- Desejados: um card pode estar em várias listas (`wishlist:steam` + `wishlist:xbox`); `GET /api/wishlist` devolve o mesmo card em cada lista e `filtro?lista=desejados` devolve **uma vez**. A tela deve mostrar um card só com as listas como selos. Adicionar/sincronizar casa pelo nome sem ®, ™ nem "Standard Edition" e acrescenta a fonte em vez de criar card.

### Terceira situação "joguei" (29/11/2026)
Decisão do Victor: finalizado **sem posse e sem ROM** (emprestado, Game Pass…) não é tenho nem quero. `jogar.estado == "joguei"` (`onde_roda.estado_regra`): fora de "Quero", de "Da lista de desejos" e dos Desejados; aparece só no filtro **Finalizado** (e no Ranking, se tiver nota). Ordem da regra: loja oficial → tenho; ROM → tenho; iniciado e não finalizado → tenho; finalizado → joguei; resto → quero. Rota `/api/onde-roda/jogar` aceita `estado: "joguei"`. Android: mesmo cálculo a partir de `fontes`, `iniciado`, `finalizado`; não há opção nova de `situacao`.

### Listas por situação (29/11/2026): Biblioteca = tenho + joguei; Desejados = todo quero
- **ROM só é posse se o arquivo existe (30/11/2026).** Fora do retrô, a fonte `rom:<sistema>` conta como "tenho" só se o arquivo está no Drive (`cache/heavy_catalog.json`) ou no PC (`~/Games/PyRetro/ROMs/<sistema>`); sem arquivo: finalizado = joguei, iniciado e não finalizado = tenho (Jogando), o resto = quero (`onde_roda.estado_regra`, `roms_sem_arquivo`). Retrô nunca é checado (fica no Drive). O servidor já retirou a fonte `rom:` dos cards sem arquivo (`POST /api/onde-roda/rom-sem-arquivo`), então **o app pode continuar tratando `rom:*` presente como posse**: o dado publicado já vem limpo. Cards antigos de ROM sem arquivo e sem estado gravado ficam fora de Biblioteca e Desejados (não viram "quero" sozinhos).
- `lista=biblioteca` (padrão) **não traz** card "quero" (estado efetivo, `onde_roda.estado_efetivo`): tenho, jogando e finalizados/joguei. O filtro "Quero" não faz sentido nela (fica vazio).
- `lista=desejados` traz **todo card quero**, com ou sem `wishlist:*` (Jamboree, Wylde Flowers etc.), um item por card; oculto e retrô ficam de fora. O filtro "Loja" (Todos, Steam, PS4, Xbox, Switch, "Sem loja") é da tela: use `fontes` do card (`wishlist:*`; "Sem loja" = nenhuma). `/api/wishlist` continua por fonte (legado).
