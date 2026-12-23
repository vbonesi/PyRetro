# PyRetro Android

App nativo em Kotlin (Android 8 ou superior) para toque e controle. A Biblioteca fica em SQLite no aparelho e se
sincroniza pela [nuvem](../docs/nuvem.md) com a conta Google, sem o notebook ligado. Mapa das telas no
[README principal](../README.md); versão instalada no [roadmap](../docs/roadmap.md). O APK não contém banco, contas, IPs,
ROMs nem credenciais. A descrição antiga, por versão (0.2 a 0.14), está em
[`docs/historico/android-readme-ate-1.2.md`](../docs/historico/android-readme-ate-1.2.md).

## Primeiro uso

1. Instale o APK mais recente de `cache/artifacts/` (build pessoal assinado com a chave local de debug: preserve a chave
   para atualizar sem desinstalar).
2. Em **Opções › Pastas e permissões**, escolha a **Pasta Jogos** (cada sistema em `Jogos/<sistema>`) e a **Pasta
   RetroArch** (saves e estados por sistema). **Permitir acesso a todos os arquivos** faz as ROMs serem lidas e gravadas
   por caminho, sem o seletor do Android; sem a permissão, tudo segue pelo seletor.
3. Conecte a **conta Google**: dela vêm a Biblioteca, as capas, os saves e as ROMs.
4. Opcional: o endereço HTTPS privado do notebook, com o Tailscale ligado, para o que só ele faz (abaixo).

## Com a conta, sem o notebook

Biblioteca, progresso, favoritos, Desejados, sessões de tempo, estatísticas, capas, saves por jogo e download de ROMs do
Drive (`Jogos/ROMs`). Os downloads seguem com o app em segundo plano, com notificação e Pausar. Sem rede, continuam os jogos
baixados, o catálogo já carregado, as capas em cache, o progresso e o tempo; o envio acontece quando a rede volta.

**Precisa do notebook:** Adicionar jogo (a busca no IGDB roda nele), Organizar ROMs novas, Jogar no notebook pelo
Moonlight, texturas de PSP em RAR/7z ou do catálogo (o notebook prepara e manda em ZIP) e conjuntos CUE/M3U.

## Jogar

- **RetroArch:** abre a ROM local com o core padrão do PyRetro já instalado no RetroArch (PS1 SwanStation, NES
  Nestopia, PC Engine Beetle PCE…). O app não instala cores, BIOS nem emuladores.
- **PPSSPP** (PSP): recebe a ROM pela concessão da pasta Jogos.
- **Ports de fã:** "Jogar o port" ou "Instalar no RecompLauncher" na ficha; Mais › Tem port no celular mostra os instalados.
- **Transmissão:** Xbox pelo XBXPlay, PC pelo Moonlight e PS4 pelo Chiaki, com login e pareamento nesses apps. O Switch é
  chamado pelo PC.
- Ao voltar de um jogo, o app propõe os minutos jogados; você confirma ou descarta.
- Controle (Galileo G8 e padrão Android): direcional move o foco, A abre, B volta. Com controle conectado o app fica na
  horizontal. Ele não remapeia nada dentro dos emuladores.

## ROMs no celular

- **Baixar:** a ficha oferece **⬇ Baixar para este celular** nos sistemas que o celular abre (ver
  [`sistemas.md`](../docs/sistemas.md)). A fila (Downloads) baixa um por vez, retoma a cópia parcial e confere tamanho e
  SHA-256 antes de publicar; arquivo diferente com o mesmo nome nunca é substituído.
- **Fixar · manter baixado** é separado de favorito; para remover um fixado, desfixe antes.
- **Remover** é individual, com confirmação e nova conferência do arquivo. Ao marcar um jogo baixado como Finalizado, o app
  pergunta se mantém ou exclui a ROM (salvo se fixado). Saves, estados, texturas, progresso e a origem no Drive ficam.
  Descritor CUE/M3U isolado não é apagado. A **Lixeira de ROMs deste celular** só aparece enquanto sobrar algo das versões
  antigas.
- **Espaço e jogos fixados** lista as ROMs locais por tamanho, com filtros.
- **Índice manual do Drive:** arquivos em lote ou uma pasta escolhidos pelo seletor, sem baixar nada.

## Saves

Ao tocar em **Jogar**, o app traz antes o save mais novo do jogo da nuvem e só então abre o emulador (sem rede, abre com o
que tem; Cancelar não abre; o PSP fica na tela de saves); num
conflito, pergunta se você quer ver os saves ou jogar assim. Ao voltar do jogo e ao terminar um download, ele envia e traz
de novo, sem perguntar. **💾 Saves** na ficha e **Saves por jogo** comparam com a nuvem, com escolha nos conflitos e versões anteriores. Ficam as 10
versões mais recentes de cada arquivo (no celular, `.pyretro-previous-…` ao lado do save); a versão **fixada** (★,
`.pyretro-fixada-…`) não conta nas 10 e não é apagada. No PSP, o save é a pasta inteira, identificada pelo ID do título.
Feche o emulador antes. Protocolo e regras em [`nuvem.md`](../docs/nuvem.md).

## Opções

Adicionar jogo, Espaço e jogos fixados, Saves e estados · todos os jogos, Saves por jogo, Organizar ROMs novas (notebook),
Texturas HD, Índice manual do Drive, Playlists do RetroArch, Pastas e permissões, Apps instalados e Alterações pendentes.

- **Playlists do RetroArch:** gera ou atualiza `playlists/<sistema>.lpl` com as ROMs do celular (núcleo `DETECT`),
  preservando itens e campos de fora. Analise antes, com o RetroArch fechado; a versão anterior é recuperável.
- **Texturas HD** de PSP: ZIP local funciona offline; destino `PSP/TEXTURES/<ID>`; textura diferente já existente bloqueia a
  instalação.
- **Situação** mostra o que pede atenção (pendências, downloads, conflitos, pastas) e **Falhas registradas** (as mais
  recentes de `files/logs/falhas.log`).

## Compilar e instalar

Requer JDK 17, SDK Platform 35, Build Tools 35.0.0 e platform-tools (toolchain local em
`~/.cache/pyretro/android-toolchain/{jdk,sdk}`). Com `JAVA_HOME` e `ANDROID_HOME` configurados, na raiz do repositório:

```bash
python3 tools/build_android.py
```

O wrapper usa Gradle 8.13, AGP 8.13.0 e Kotlin 2.1.20 (`--gradle /caminho/gradle` usa um Gradle já instalado). O script
cria a chave local de debug em `android/.gradle/debug.keystore`, roda build, testes JVM e lint, e copia APK e SHA-256 para
`cache/artifacts/`, fora do Git. Não publique a chave. Instalação, com depuração USB autorizada (só no perfil principal,
para não criar cópia no Dual App da Samsung):

```bash
adb install --user 0 -r cache/artifacts/PyRetro-<versão>-debug.apk
```

Teste de armazenamento no aparelho, só com pasta sintética própria: `./gradlew :app:assembleDebugAndroidTest`, instale o
APK de teste no usuário 0 e rode
`adb shell am instrument -w com.pyretro.app.test/com.pyretro.app.StorageSmoke` (exige a concessão da Pasta Jogos). Depois,
desinstale só `com.pyretro.app.test`.

Contrato de lançamento do RetroArch: [documentação oficial](https://docs.libretro.com/guides/cli-intro/#on-android). Core
ausente pode deixar a tela preta ([issue 19357](https://github.com/libretro/RetroArch/issues/19357)).
