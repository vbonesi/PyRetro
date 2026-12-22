# RomM como referência para o PyRetro

Pesquisa documental em 23/10/2026; nenhum serviço instalado e nenhum acervo importado.
As páginas `latest` são móveis; a página de saves consultada é da **5.3.0-beta**.
Não tratar recursos dessa documentação como homologados em toda versão estável.

## O que aproveitar

| Referência observada | Aplicação proposta ao PyRetro |
|---|---|
| Dispositivo tem identidade e registra a última versão sincronizada | Manter baseline por origem/dispositivo ao acrescentar Drive direto; não usar somente data como árbitro |
| Save e state são conceitos distintos; state depende do emulador/core | Mostrar core e versão conhecidos antes de restaurar; não prometer compatibilidade só pela extensão |
| Escolha de versão antes de abrir o jogo | Oferecer recuperação explícita na ficha, preservando a versão atual |
| Pedido de instalação espera o dispositivo e informa conclusão/falha | Fila persistente deve distinguir recebido, baixando, validado e pronto; término do transporte não prova jogo completo |

Fontes primárias:
[dispositivos](https://docs.romm.app/latest/using/devices/) e
[saves/states na 5.3.0-beta](https://docs.romm.app/5.3.0-beta/using/saves-and-states/).

## Decisão técnica desta rodada

Recomendação: aproveitar os conceitos de identidade de dispositivo, baseline,
compatibilidade e estado explícito da fila na arquitetura atual. PyRetro já possui
sincronização explícita, baseline e histórico; substituir isso por outro servidor
agora ampliaria instalação, migração e superfícies de conflito sem resolver a
homologação pendente. Esta é uma avaliação de arquitetura, não uma medição comparativa.

Não copiar a política de retenção automaticamente: no PyRetro a remoção de versões
deve continuar explícita. Não importar tempo acumulado nem sobrepor states entre
cores. Uma prova futura deve usar fixtures: duas pontas alteradas offline, origem
indisponível, retry sem duplicação, recuperação e identidade após renomear ROM.

## Atualização de 22/12/2026 — comparação com a 5.5.2

Pesquisa nas notas de versão e na documentação `latest`; o RomM não foi instalado nem testado.
Conclusão mantida: aproveitar ideias, não trocar. O RomM é um servidor de ROMs para vários usuários e
aparelhos; o PyRetro reúne ROMs, lojas, desejos e progresso de uma pessoa, sem servidor sempre ligado.

| Assunto | RomM 5.5.2 | PyRetro hoje |
|---|---|---|
| Identificação | Por hash (Hasheous, Playmatch, ScreenScraper) | Por nome e serial; hash é o B3 do plano 0.9 |
| Conquistas | Progresso do RetroAchievements por jogo | Não tem |
| Saves | Canais por partida, snapshot de save + state, versões fixadas, conversão entre emuladores | Histórico das 10 últimas versões, sem fixar |
| Conflito de save | Guarda a versão divergente como ramo | Guarda as versões divergentes e pede escolha (equivalente) |
| Descoberta | Duração (HowLongToBeat), parecidos, recomendações, coleções por filtro | Filtro único e Sortear |
| Patches | Aplica pelo app | Não tem |
| Lojas e desejos | Centrado nas ROMs | Steam, Epic, GOG, PSN, Xbox e Switch; tenho/joguei/quero |
| Uso com controle | Modo console retirado na 5.5.0; fica com outros apps | Modo TV e Android próprios, abrindo os emuladores |

### O que aproveitar, em ordem

1. **Hash das ROMs** (B3 do [plano 0.9](historico/plano-0.9-2026-12-07.md)): avaliar o Hasheous ao lado dos DATs.
2. **Fixar uma versão do save** (B2): a versão fixada não conta nas 10 nem é apagada pela limpeza.
3. **Conquistas** (1.1): dependem do hash.
4. **Duração no filtro e no Sortear** (depois do 1.0): conferir antes se o IGDB, já usado, fornece o dado.
5. **Jogos parecidos e filtros salvos** (depois do 1.0).
6. **Patches IPS/BPS/UPS** (depois do 1.0): item 4 do [plano de evolução](plano-evolucao-2026-11-08.md).

Fora: jogo no navegador, transmissão pelo servidor, múltiplos usuários e conversão de saves entre emuladores.

Fontes: [notas da 5.5.0](https://github.com/rommapp/romm/releases/tag/5.5.0),
[saves](https://docs.romm.app/latest/using/saves-and-states/),
[conquistas](https://docs.romm.app/latest/using/retroachievements/),
[coleções por filtro](https://docs.romm.app/latest/using/smart-collections/) e
[recomendações](https://docs.romm.app/latest/using/recommendations/).
