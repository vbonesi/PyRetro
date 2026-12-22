# Armazenamento do PC

O acervo mora em `~/Games/PyRetro`, fora do Drive. A migração de outubro, passo a passo, está em
[`historico/armazenamento-migracao-2026-10-28.md`](historico/armazenamento-migracao-2026-10-28.md).

| Pasta | Conteúdo |
|---|---|
| `ROMs/<código>` | ROMs baixadas neste PC |
| `BIOS` | BIOS dos emuladores |
| `Saves` | saves e estados do RetroArch (por sistema), PS2, PPSSPP e o legado do DuckStation |
| `Capas`, `Biblioteca`, `Backups` | capas, `library.json` e cópias de segurança |
| `NSW` | sobra da época dos dumps de Switch |
| `Logs` | `falhas.log` |

- `[storage]` no `config.toml` define `games_root`, `nsw_root` e as categorias migradas; `core/storage.py` resolve os caminhos.
- O código do PyRetro continua em `~/Drive/Jogos/PyRetro`.
- **`~/Downloads` é um link para `~/Drive/Temp`:** o que estiver ali vai para a nuvem.
- Biblioteca, saves, capas e backups viajam pela [nuvem do PyRetro](nuvem.md), não pelo Insync.

## ROMs sob demanda

O Drive (`Jogos/ROMs/<código>`) guarda o acervo; o PC e o celular baixam só o que você pede. Antes de apagar uma cópia local, a
do Drive tem de ser idêntica (`rclone check` ou MD5). No Arcade os clones dependem dos zips "pai" e das BIOS.

## Remover

`core/removal.py` mostra a prévia e aplica três ações: `local`, `drive` (lixeira do Drive) e `both`. Favoritos, iniciados e jogos em
execução são protegidos, arquivos compartilhados são preservados e a última cópia gera aviso. Saves, estados, capa e
cadastro nunca são tocados. No Drive, exige `[rclone] can_write = true`.

- `GET /api/storage/removal-plan?scope=local|drive|both&code=&entry=`
- `POST /api/storage/removal-apply` (`scope, code, entry, token, confirm`)

## Regras

1. Mover dado do acervo é copiar, conferir e só então apagar. Nunca `mv` nem `rm` dentro de `~/Drive`: apaga também na nuvem.
2. Destino que já existe é conferido, não sobrescrito.
3. Só o Victor muda a sincronização seletiva do Insync. Desmarcar uma pasta apaga a cópia local.

Prévia do que existe, sem escrever nada: `python3 -m core.storage` (ou `--json`).
