# Roadmap

Estado atual e próximos passos. O detalhe de cada entrega fica no [changelog](changelog.md); os sistemas em uso, em
[`sistemas.md`](sistemas.md); o que já foi feito ou superado, em [`historico/`](historico/README.md) (itens concluídos até
22/12 em [`roadmap-concluido-2026-12.md`](historico/roadmap-concluido-2026-12.md)). Atualizado em 22/12/2026.

Legenda: **P** = pesado (desenho, risco ou dado real); **L** = leve (critério de pronto claro); **V** = Victor
(equipamento, conta ou decisão).

## Estado em 22/12/2026

- **1.0 fechado** (tag `v1.0`), encerrando o [ciclo 0.9](historico/plano-0.9-2026-12-07.md). Atrito de uso vira 1.0.x.
- **Android 1.2.3 (code 132)** instalada e conferida em 22/12. Biblioteca, saves e capas pela [nuvem](nuvem.md); acervo do
  PC em `~/Games/PyRetro` ([`armazenamento.md`](armazenamento.md)).
- **Feito no 1.1 (22/12):** Saúde do acervo (B3) no PC e no Android 1.2.0 (cartuchos pelo MD5 do Drive, discos CHD/ISO,
  selo por cartão em Sistemas e conferência automática); tela única de saves e versão fixada (B2, RM2) no PC e no
  Android 1.1.0 a 1.1.3, com o save de PSP tratado como pasta inteira; PS1 baixa no celular (1.2.3).

## Próximos passos (1.1)

- [ ] **L — Registro de falhas (A0).** Feito: Android 0.50.0 (21/12; `Falhas.kt`, logcat, `files/logs/falhas.log`,
  Situação › Falhas registradas) e o lado do PC (22/12; Mais › Diagnóstico). Falta: forçar um erro de abrir e um de download
  no celular para conferir; publicar o registro na nuvem; revisar os `runCatching` que ainda descartam o erro (cerca de 75
  dos 158 contados no parecer; os de download, saves e remoção já registram).
- [ ] **P — Auditoria por sistema (B1).**
- [ ] **L — Hasheous (RM1):** não avaliado.
- [ ] **M — Build de release do Android** (item 9 do parecer e A8 da auditoria): R8 ligado e chave
  própria guardada fora do Git. Depende do Victor: o app instalado é assinado com a chave de debug, e o Android só
  atualiza um app com a mesma chave. Trocar de chave obriga a desinstalar uma vez, o que apaga os dados internos do app no celular.
  Caminhos: (a) R8 num build de release ainda assinado com a chave de debug, sem desinstalar; (b) chave própria, criada
  pelo Victor com o `keytool` e guardada fora do Git, com uma reinstalação planejada. Os dois precisam compilar e testar
  no aparelho, porque o R8 pode quebrar o que usa reflexão.
- [ ] **L — Correções da auditoria geral de 09–10/12** ([plano](plano-auditoria-2026-12-10.md)): o que ainda estiver aberto
  lá, inclusive os dados do lote D, que só o Victor decide.
- [ ] **V — RecompLauncher** ([plano](plano-recomplauncher-2026-12-08.md)). RL0–RL6 com código feito. Em 09/12 o Super Mario
  All-Stars PC Port foi instalado e aberto pelo PyRetro no PC e no celular (V0 e RL3). Em aberto: o Nova 2 Lite dentro
  do port, voltar ao PyRetro ao fechar o port e o teste do RL6 com Golden Sun ou Minish Cap e o G8. O Victor confirma os
  ports em Ferramentas › Ports do RecompLauncher.

## Depois do 1.1

- [ ] **P — Dividir `gui/server.py` (2.180 linhas) e `retrosync.py` (1.138).** Item 6 do parecer e 4.1 do plano de auditoria;
  seguir `core/biblioteca/` e `gui/rotas/`. Depois do 1.0, porque a divisão do servidor precisa das travas declaradas por
  rota.
- [ ] **V — Escopo `drive` do token do celular** (item 8 do parecer; a guarda de `/home/<nome>` já está feita), em `GoogleDrive.kt`. O app cria pastas, envia, move e
  manda para a lixeira no Drive, então não serve `drive.readonly`; e o `drive.file` só enxerga o que o próprio app criou,
  não o acervo posto lá pelo rclone. A saída seria uma conta Google só para o acervo (migrar o acervo e o remoto do
  rclone) ou manter o `drive`. A ACL do Tailscale para a porta 8443 segue opcional enquanto o tailnet só tiver aparelhos
  do Victor.
- [ ] **L — Testes órfãos do Codex.** `codex/backups-nuvem` (`a0673c1`) tem 106 linhas de testes
  de envio paralelo e retomada de `publish_tree` que nunca chegaram ao `main`; a implementação
  equivalente entrou por `41af3e7`. Portar o que ainda valer e, depois, apagar as `codex/*` já
  integradas e a ref ambígua `codex/rodada-2` (as remotas, só com OK do Victor).
- [ ] **P→L — Ensaio de restauração.** Sem o histórico de versões do Insync, a nuvem do PyRetro
  é a única cópia fora do disco da Biblioteca, dos saves e dos backups. Proposta: um comando que
  restaura o snapshot mais recente da Biblioteca e uma amostra de saves numa pasta temporária,
  confere os hashes e registra a data do último ensaio bem-sucedido. `/diagnostics` avisaria
  quando o ensaio passasse de 30 dias ou houvesse pendências de `cloud_sync` com mais de 24 h.
  *Pronto quando:* o ensaio rodar em fixtures e uma vez com dados reais, com autorização.
- [ ] **L — Lint Android.** Corrigir os 2 `ApplySharedPref`, levar os 41 `SetTextI18n` para
  recursos com marcadores e tratar `UseKtx` em lote. `OldTargetApi` não importa para uso pessoal.

### Plano de evolução (ordem do plano, com os ajustes de 09/11)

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

### Homologação física (V)

| Fluxo | Onde | Situação em 09/11 |
|---|---|---|
| Atalhos do Nova 2 Lite em jogo (salvar e carregar estado, sair) | RetroArch, PCSX2, PPSSPP | pendente |
| PS1 no SwanStation com controle, gravando no cartão | PC → celular | pendente (só captura sem controle) |
| Foco por geometria (abas, Sortear, pesquisa, Filtro) | Android 0.25.4 com o G8 | pendente (eventos simulados ok) |
| Moonlight → Sunshine com o PyRetro primeiro | cliente Moonlight | validado em 29/10; o app caiu em 09/11, reconfirmar |

Registrar data, aparelho e resultado nesta tabela ao homologar.

### Decisões do Victor

- Retirar o override `/run/udev:ro` do Chrome Flatpak e o fallback web do modo TV?
- Perguntas abertas do plano de evolução: promoção do "Quero jogar", softcore e limite da mídia.
