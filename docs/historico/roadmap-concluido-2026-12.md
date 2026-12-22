# Roadmap: itens concluídos até 22/12/2026 (histórico)

Itens marcados como feitos no [`roadmap`](../roadmap.md), tirados de lá em 22/12/2026 com o texto igual. O que segue aberto
está no roadmap; os detalhes de cada entrega, no [changelog](../changelog.md).

## Parecer técnico de 21/12/2026 (feitos)

- [x] **L — 1. CI no GitHub Actions** (21/12). `.github/workflows/testes.yml` roda a suíte Python no 3.11 e no 3.13, com o
  `7z` instalado, a cada push e pull request (a guarda de privacidade junto) e o `ruff check .` com as regras F. Para começar
  verde, saíram os imports, variáveis e f-strings sem uso que o ruff apontava.
- [x] **L — 2. `7z` como dependência declarada** (21/12). Sem ele, Organizar mostra "precisa do 7z" e não move nada; o
  Diagnóstico confere o `7z`; os testes que abrem compactados são pulados com o motivo. README lista `7z`, `ffprobe` e
  ImageMagick em Requisitos.
- [x] **L — 4. Enxugar a documentação** (21/12, 2º PR). As seções superadas do roadmap, o changelog até 31/10 e os
  planos encerrados (auditoria e revisão de outubro, plano de melhorias de 28/10, PyRetro Shop) foram para
  `docs/historico/`, não para o changelog nem para `docs/arquivo/` como o parecer sugeria: o roadmap já
  previa `docs/historico/` ("Documentação enxuta", abaixo). Este roadmap caiu de 591 para cerca de 170 linhas e o changelog
  de 5.760 para cerca de 1.050. O CLAUDE.md, fora do Git, foi encurtado em 22/12; o diário de sessões virou arquivo privado.
- [x] **L — 5. Formatador só nos arquivos mexidos** (21/12, 2º PR). `pyproject.toml` (ruff, 120 colunas, aspas como estão)
  e `.editorconfig` (Kotlin com ktlint no estilo IntelliJ, 160 colunas). `tools/formatar-mexidos.sh` formata só o que mudou
  desde o `main` (`--check` só confere); a CI cobra os arquivos Python que um pull request cria. Nada foi reformatado em
  massa: hoje 176 dos 224 arquivos Python sairiam diferentes do `ruff format`. O ktlint não está instalado em lugar
  nenhum; sem ele, o script avisa e deixa o Kotlin como está.
- [x] **L — 7. `pyproject.toml`** (21/12, 2º PR). Assumido que o PyRetro roda direto do checkout, como o README já dizia
  ("Sem `pip install` nenhum"): `config.toml`, `cache/` e `tools/` são achados a partir da pasta do checkout, e instalar
  em `site-packages` quebraria esses caminhos. Saíram o script `retrosync` e o build-system; versão 0.9.0 (ciclo 0.9) e
  descrição atual.

## Plano revisado de 09/11/2026 (feitos)

- [x] **L — Repositório público sem artefatos do Drive** (10/12). O atalho do Insync e o pacote de revisão saíram do índice
  (continuam no disco), o `.gitignore` passou a cobri-los e `tests/test_public_docs.py` recusa atalhos, pacotes em `docs/` e
  e-mail pessoal.
- [x] **V — Histórico do Git** (11/12). Reescrito a pedido do Victor sem os dois arquivos e enviado com força; todo hash citado
  nos docs de 15/10 a 11/12 é do histórico antigo. Falta só conferir se algum arquivo do Drive citado está compartilhado por
  link.
- [x] **L — Testes no GitHub Actions** (21/12). O repositório não tinha nenhum workflow. Feito pelo parecer técnico de
  21/12, item 1 acima. *Pronto quando:* o Actions estiver verde no `main`. Os testes JS e o Android seguem locais.
- [x] **V/L — DuckStation do celular** (08/11). O Victor apagou o app, sem nada a perder; o último resto dele no código do
  Android saiu em 22/12 (1.2.1).
- [x] **L — Regras de 29/10 no `AGENTS.md`** (22/12; `AGENTS.md` e `CLAUDE.md` ficam fora do Git). Levar ao `AGENTS.md` versionado as regras que
  hoje só estão em `PENDENCIAS-PARA-CHATGPT-2026-10-29.md`: ROM só sai depois de `rclone check`
  ou MD5 idêntico, nada de `pkill -f` com padrão da própria linha, um agente por vez no
  celular. O documento foi para o histórico.
- [x] **L — Documentação enxuta** (21/12). As seções superadas deste roadmap foram para
  [`historico/roadmap-ate-2026-11.md`](roadmap-ate-2026-11.md) e o changelog até 31/10 para
  [`historico/changelog-2026-07-a-10.md`](changelog-2026-07-a-10.md), com as entradas fora de lugar (28–29/10 e
  Android 0.37.3 a 0.38.1, não as 0.24.x) na ordem certa. Item 4 do parecer técnico, acima.

## Homologação física do plano de 09/11 (feita)

O Victor confirmou em 22/12/2026 que esta homologação já foi feita. Tabela como estava no roadmap:

| Fluxo | Onde | Situação em 09/11 |
|---|---|---|
| Atalhos do Nova 2 Lite em jogo (salvar e carregar estado, sair) | RetroArch, PCSX2, PPSSPP | pendente |
| PS1 no SwanStation com controle, gravando no cartão | PC → celular | pendente (só captura sem controle) |
| Foco por geometria (abas, Sortear, pesquisa, Filtro) | Android 0.25.4 com o G8 | pendente (eventos simulados ok) |
| Moonlight → Sunshine com o PyRetro primeiro | cliente Moonlight | validado em 29/10; o app caiu em 09/11, reconfirmar |
