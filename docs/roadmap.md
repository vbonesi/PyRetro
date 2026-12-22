# Roadmap

Estado atual e próximos passos do PyRetro. Histórico detalhado (bugs
achados, testes, o raciocínio por trás de cada decisão) fica em
[`docs/changelog.md`](changelog.md) - este arquivo é só "o que está
pronto" (resumo) e "o que vem a seguir". Atualizado em 21/12/2026. As seções superadas, os planos encerrados e
o changelog até outubro ficam em [`docs/historico/`](historico/).

## Parecer técnico — 21/12/2026

Revisão do projeto inteiro (código, testes, docs e boas práticas) com nove recomendações em ordem de ganho por esforço.
As três primeiras entraram no 1º PR de 21/12 (#1); a 4, a 5, a 7 e parte da 8 no 2º, que depende dele. A 6 e a 9
seguem abertas, com o motivo em cada uma.

- [x] **L — 1. CI no GitHub Actions** (21/12). `.github/workflows/testes.yml` roda a suíte Python no 3.11 e no 3.13, com o
  `7z` instalado, a cada push e pull request (a guarda de privacidade junto) e o `ruff check .` com as regras F. Para começar
  verde, saíram os imports, variáveis e f-strings sem uso que o ruff apontava.
- [x] **L — 2. `7z` como dependência declarada** (21/12). Sem ele, Organizar mostra "precisa do 7z" e não move nada; o
  Diagnóstico confere o `7z`; os testes que abrem compactados são pulados com o motivo. README lista `7z`, `ffprobe` e
  ImageMagick em Requisitos.
- [ ] **L — 3. Registro de falhas no Android (A0).** 1ª parte feita em 21/12 (Android 0.50.0, instalada
  no mesmo dia): `Falhas.kt` grava no logcat e em `files/logs/falhas.log` e a Situação mostra as 50 mais recentes. Falta:
  (22/12) o lado do PC está feito; falta forçar um erro de abrir e de download no celular; publicar o registro na nuvem ficou para o 1.1;
  o lado do PC (`pyretro-gui`, com o Diagnóstico do modo TV); revisar os `runCatching` que ainda descartam o erro (cerca de 75
  dos 158 no parecer; os de download, saves e remoção já registram).
- [x] **L — 4. Enxugar a documentação** (21/12, 2º PR). As seções superadas do roadmap, o changelog até 31/10 e os
  planos encerrados (auditoria e revisão de outubro, plano de melhorias de 28/10, PyRetro Shop) foram para
  [`docs/historico/`](historico/), não para o changelog nem para `docs/arquivo/` como o parecer sugeria: o roadmap já
  previa `docs/historico/` ("Documentação enxuta", abaixo). Este roadmap caiu de 591 para cerca de 170 linhas e o changelog
  de 5.760 para cerca de 1.050. Falta o CLAUDE.md curto, que fica fora do Git (no Drive): é do Victor decidir se o diário de
  sessões sai dele.
- [x] **L — 5. Formatador só nos arquivos mexidos** (21/12, 2º PR). `pyproject.toml` (ruff, 120 colunas, aspas como estão)
  e `.editorconfig` (Kotlin com ktlint no estilo IntelliJ, 160 colunas). `tools/formatar-mexidos.sh` formata só o que mudou
  desde o `main` (`--check` só confere); a CI cobra os arquivos Python que um pull request cria. Nada foi reformatado em
  massa: hoje 176 dos 224 arquivos Python sairiam diferentes do `ruff format`. O ktlint não está instalado em lugar
  nenhum; sem ele, o script avisa e deixa o Kotlin como está.
- [ ] **P — 6. Dividir `gui/server.py` (2.085 linhas) e `retrosync.py` (1.201).** É o item 4.1 do plano de auditoria; seguir
  `core/biblioteca/` e `gui/rotas/`. Depois do 1.0: os recursos estão congelados (plano 0.9) e a divisão do servidor
  precisa das travas declaradas por rota, desenho de modelo maior. Ficou de fora do 2º PR por isso.
- [x] **L — 7. `pyproject.toml`** (21/12, 2º PR). Assumido que o PyRetro roda direto do checkout, como o README já dizia
  ("Sem `pip install` nenhum"): `config.toml`, `cache/` e `tools/` são achados a partir da pasta do checkout, e instalar
  em `site-packages` quebraria esses caminhos. Saíram o script `retrosync` e o build-system; versão 0.9.0 (ciclo 0.9) e
  descrição atual.
- [ ] **L — 8. Pequenas brechas de privacidade.** Feito em 21/12 (2º PR): `tests/test_public_docs.py` recusa caminho
  `/home/<nome>` com nome que não seja de exemplo (o caminho que estava em `docs/trabalho-em-conjunto.md` teria sido pego).
  Falta decisão do Victor sobre o escopo `drive` do token do celular (`GoogleDrive.kt`): o app cria pastas, envia, move e
  manda para a lixeira no Drive, então não serve `drive.readonly`; e o `drive.file` só enxerga o que o próprio app criou,
  não o acervo posto lá pelo rclone. A saída seria uma conta Google só para o acervo (migrar o acervo e o remoto do
  rclone) ou manter o `drive`. A ACL do Tailscale para a porta 8443 segue opcional enquanto o tailnet só tiver aparelhos
  do Victor.
- [ ] **M — 9. Build de release do Android, agora para o 1.1** (item A8; o 1.0 saiu com a chave de sempre): R8 ligado e chave própria guardada fora do Git. Ficou
  de fora do 2º PR porque depende do Victor: o app instalado é assinado com a chave de debug, e o Android só atualiza um
  app com a mesma chave. Trocar de chave obriga a desinstalar uma vez, o que apaga os dados internos do app no celular.
  Caminhos: (a) R8 num build de release ainda assinado com a chave de debug, sem desinstalar; (b) chave própria, criada
  pelo Victor com o `keytool` e guardada fora do Git, com uma reinstalação planejada. Os dois precisam compilar e testar
  no aparelho, porque o R8 pode quebrar o que usa reflexão.

## Estado em 22/12/2026 — 1.0

- **1.0 fechado** (tag `v1.0`), encerrando o [ciclo 0.9](plano-0.9-2026-12-07.md). A semana de uso prevista foi dispensada pelo
  Victor: atrito que aparecer vira 1.0.x.
- **1.1 em andamento:** saúde do acervo (B3) feita no PC em 22/12 e mostrada no Android 1.2.0 (Mais › Saúde do acervo): ROMs de cartucho reconhecidas pelo
  MD5 do Drive. Selo por cartão em Sistemas e conferência automática
  também feitos em 22/12, e os discos (CHD/ISO) no mesmo dia. O Hasheous (RM1) não foi avaliado.
- **Tela única de saves e fixar versão (B2, RM2):** feitas no PC (Mais › Saves) e no Android 1.1.0 em 22/12.
  O save de PSP volta e é fixado como pasta inteira (Android 1.1.2), e o conflito
  também é da pasta (1.1.3).
- **Para o 1.1, ainda:**
  falhas publicadas na nuvem (A0), auditoria por sistema (B1) e o build de release (item 9, acima).
- **Em execução:** correções da auditoria geral de 09–10/12 ([plano](plano-auditoria-2026-12-10.md)).
- **Feito desde 09/11:** navegação nova (17/11), lista única "onde jogar" (27/11), navegação por sistemas (07/12) e
  integração com o RecompLauncher (08/12).
- Android **1.1.3 (code 128)**, instalada em 22/12; Biblioteca, saves e capas pela nuvem própria ([`nuvem.md`](nuvem.md)). PC com o acervo em
  `~/Games/PyRetro` ([`armazenamento.md`](armazenamento.md)).

O plano revisado de 09/11, abaixo, é mais antigo: onde diz "pendente" e contradiz o que está acima, vale o que está acima.

## Integração com o RecompLauncher — 08/12/2026

Plano em `docs/plano-recomplauncher-2026-12-08.md`. RL0–RL6 com código feito (o Victor liberou antes do 1.0); falta o
V0 (instalar e jogar ports pelo RecompLauncher) e, depois dele, o teste do RL3 com o Star Fox 64 e o Nova 2 Lite, o do
RL6 com Golden Sun ou Minish Cap e o G8, e a varredura com controle no Android 0.44.0. O Victor confirma os ports em
Ferramentas › Ports do RecompLauncher.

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
- [x] **L — Documentação enxuta** (21/12). As seções superadas deste roadmap foram para
  [`historico/roadmap-ate-2026-11.md`](historico/roadmap-ate-2026-11.md) e o changelog até 31/10 para
  [`historico/changelog-2026-07-a-10.md`](historico/changelog-2026-07-a-10.md), com as entradas fora de lugar (28–29/10 e
  Android 0.37.3 a 0.38.1, não as 0.24.x) na ordem certa. Item 4 do parecer técnico, acima.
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
  22/09/2026 e o passo a passo nunca foi testado no aparelho. Fica em `docs/` porque o código aponta para ele.
- [`docs/historico/`](historico/) - o que já foi superado: o roadmap até novembro (com "Arquitetura de dois modos",
  citada em `core/sync.py` e `core/emu_sync.py`, "Status atual" de outubro e os encerramentos de 21–22/10), o changelog de
  31/07 a 31/10, a auditoria e a revisão Android × PC de outubro, o plano de melhorias de 28/10 e o plano aposentado do
  PyRetro Shop.
