# Plano — navegação por sistemas (07/12/2026)

Origem: pedido do Victor em 06/12, que aprovou a maquete `docs/maquete-sistemas.html` em 07/12, nos modos retrato e paisagem e no PC.
Opus planejou e o Sonnet executa. Itens marcados **P** (pesado), **L** (leve) e **V** (Victor). A ordem abaixo é a ordem de execução.

## Decisões já tomadas

- Um cartão por console. São três carrosséis: **Modernos** (Switch, PS4, Xbox, Steam, PC, Switch 2), **Retrô** (um por sistema com jogo) e **Listas** (Jogando, Desejados, Port).
- **PC** = Epic + GOG + Amazon. A **Steam** fica em cartão próprio.
- Cinco destinos com ícones de traço, sem emoji: **Sistemas** (início), **Buscar**, **Sortear**, **Adicionar** e **Mais**. "Mais" recebe Ferramentas, Apps e stream, saves, estatísticas e configurações.
- Os logos oficiais **não entram no Git**, porque o repositório é público. Ficam em `PyRetro-Nuvem/logos/<código>.svg`, no Drive. O PC lê do Drive e guarda em `cache/`; o Android baixa como já faz com as capas. Sem o arquivo, aparece uma silhueta própria que fica no repositório, como na maquete.
- Paisagem e TV usam o mesmo layout: destinos em coluna à esquerda e a grade com a capa em foco ao lado. O retrato do celular usa a barra embaixo.

## Itens

**R1 (L) — modelo dos cartões**
- O que fazer: em `core/`, uma função única `sistemas(lib)` que devolve os grupos, os cartões (código, nome, contagem, cor, chave do logo) e a regra de que jogo cai em qual cartão. Expor em `/api/tv/systems`. O Android ganha a mesma regra em Kotlin, com teste espelhado.
- Pronto quando: as contagens batem com a Biblioteca, o PC soma Epic, GOG e Amazon, e os testes passam.

**R2 (P) — modo TV: tela Sistemas e os cinco destinos**
- O que fazer: em `sidebar.js`, `DESTINATIONS` passa a ter os 5 novos. Criar `systems.js`, com carrosséis focáveis pelo controle: ←→ dentro do carrossel, ↑↓ entre carrosséis. A rota `#/` vira Sistemas. Biblioteca e Desejados passam a ser alcançados pelos cartões. O resto vai para "Mais".
- Pronto quando:
  - o controle percorre tudo sem ficar preso;
  - a memória de foco por rota se mantém;
  - nenhuma tela antiga fica inalcançável.

**R3 (P) — grade de um sistema**
- O que fazer: capa do jogo em foco (`hero`) ao lado; chips de situação Todos, Tenho, Quero, Jogando e Finalizados, mais a ordem. Reaproveitar `catalog.js`, `filtro.js` e `onde.js`.
- Pronto quando: a ficha abre e volta para o mesmo jogo, e funciona a 720p e a 1080p.

**R4 (L) — páginas Buscar, Sortear e Adicionar**
- O que fazer:
  - Buscar = campo de texto + painel de filtro completo (é o atual);
  - Sortear = página própria, com os escopos (Tudo, Retrô, por loja, Quero);
  - Adicionar = o fluxo IGDB de hoje, em página.
- Pronto quando: tudo funciona com controle, mouse e teclado.

**R5 (L) — fim dos emojis**
- O que fazer: trocar os emojis de interface por ícones de traço em `gui/static/tv/*.js` (hoje são ~12 ocorrências) e nas telas do Android.
- Pronto quando: `grep` sem emoji de interface.

**R6 (L) — logos fora do Git**
- O que fazer: `PyRetro-Nuvem/logos/`, cache no PC, download no Android e silhuetas de reserva no repositório.
- Pronto quando: sem a pasta, aparecem as silhuetas; com a pasta, aparecem os logos.
- Quem consegue os SVGs: **V**, ou o Claude a pedido, só para uso pessoal.

**R7 (P) — Android**
- O que fazer: a mesma navegação em Compose (`ShellActivity`/`NavUi.kt`). Barra embaixo em retrato e coluna em paisagem. Carrosséis, grade, Buscar, Sortear, Adicionar e Mais. Controle (G8/Nova) funcionando. Subir o `versionCode`.
- Pronto quando:
  - a varredura com o controle no celular, por adb e tecla por tecla, passa nos dois sentidos de tela;
  - o APK está instalado.

**V1 (V) — Victor usa no PC (TV) e no celular**
- Cada atrito vira um item novo.

## Cuidados

- Não reiniciar o `pyretro-gui` com o modo TV aberto.
- Sem foco do sistema, o `focusin` não dispara nos testes do navegador do app: chamar o alinhamento direto.
- Commits pequenos, um por item.
- **Sem push** até o Victor pedir.
- Atualizar `docs/changelog.md` e o `CLAUDE.md` ao fim.
