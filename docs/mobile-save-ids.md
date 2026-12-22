# Saves de PSP por jogo — consulta v1

`GET /api/mobile/saves/game?id=<ID da Biblioteca>` usa o `id` de
`/api/tv/catalog` ou `/api/library/add-rom`. Consulta sem escrita, sem rede/adb,
sem ler bytes de saves. Não precisa CSRF. 400 sem ID, 404 desconhecido;
resultado desconhecido ou plataforma não suportada retorna 200 com status.

Exemplo PSP identificado:

```json
{
  "schema":1,"id":"id-do-jogo","code":"PSP","status":"identified",
  "titleIds":["ULUS12345"],
  "candidates":[{"titleId":"ULUS12345","name":"Game (USA)","source":"redump-psp"}],
  "filters":[
    {"group":"psp-saves","kind":"psp-serial","titleId":"ULUS12345"},
    {"group":"psp-states","kind":"psp-serial","titleId":"ULUS12345"}
  ],
  "extdataStatus":"not-applicable","source":"URL do DAT PSP"
}
```

`status`: `identified`, `needs-choice`, `unknown`, `unsupported`. Só identified
preenche titleIds/filters automaticamente. Candidatos nunca autorizam copiar
todos: mostrar nome/região e pedir escolha, guardada pelo app por jogo/conta/raiz.
App pode armazenar a resposta para uso direto no Drive offline do notebook;
revalidar após renomear/corrigir cadastro ou trocar a ROM. A rota não comprova
presença de saves, compatibilidade entre versões nem que o emulador esteja fechado.

## PSP

Usa `core/serials.py`, índice Redump existente em `cache/serials_index.json`.
GET lê apenas o cache; ausente/inválido retorna unknown. Preparação explícita do
índice usa a função existente `serials.build_index()` (rede/escrita de cache;
nunca chamar por abertura automática da ficha). Nenhum download foi executado
para esta entrega. Fonte: [DAT PSP do libretro/Redump](https://github.com/libretro/libretro-database/blob/master/metadat/redump/Sony%20-%20PlayStation%20Portable.dat).

Serial `ULUS-12345` vira `ULUS12345`. Correspondência automática exige nome ou
alias exato, normalizando só Unicode, caixa e espaços, mantendo região/edição.
A normalização mais ampla do catálogo fornece apenas candidatos. Mais de um
serial, inclusive em aliases, exige escolha. Não fazer fuzzy match de títulos.

O filtro compara os nove caracteres iniciais do componente de pasta/arquivo,
depois de validar pelo `save_paths.accepted`: `ULUS12345DATA00/**` para saves,
`ULUS12345*.ppst/jpg/png` para states. Não confundir região ou usar simples busca
por substring. `core/game_save_ids.matches` é referência para espelhar no Kotlin.

O 3DS saiu em 07/12/2026: a rota responde `unsupported` para ele.
