"""
Biblioteca de jogos "de fora" das ROMs - possuídos em lojas digitais
(Steam/GOG/Epic/Amazon/PSN/Xbox) + acompanhamento pessoal (iniciado/
finalizado/platinado/nota/tempo/observações), migrado da planilha do
Google Sheets que o usuário mantinha na mão. Sai de dentro de
`Drive/Jogos/` de propósito ([pc]/[android] `library_root` no
config.toml) - mesma pasta que o Google Drive Desktop já sincroniza
sozinho pra ROMs/Capas/Saves, então o celular recebe `library.json` de
graça, sem nenhum código de sync novo. O celular só LÊ esse arquivo -
nenhuma função daqui que fala com Heroic/Steam/etc faz sentido rodando
em modo Android (não tem Heroic instalado lá).

Um "jogo" é um registro só (ver `_blank_game`) - campos de
acompanhamento (nota, finalizado, etc) vêm da planilha importada;
`fontes` registra em quais lojas o jogo está confirmado como possuído
(ex: "heroic:epic"). Merge de fonte nova é sempre por nome normalizado
EXATO (`_normalize` - minúsculo, sem acento/pontuação) - quando bate,
entra como fonte a mais no registro existente; sem bater, vira registro novo;
nunca mescla por aproximação sozinho (mesmo cuidado que fetch-covers já
tem com fuzzy match: possíveis duplicatas só entram num relatório pra
revisão manual, ver `merge_owned`).

Desde 11/12/2026 (4.2 da auditoria) este arquivo guarda só o armazenamento (ler/gravar, ganchos, importar a planilha,
editar um campo). Os outros assuntos moram em core/biblioteca/ e continuam importáveis daqui:
`registro` (id, nome, tempo), `fontes_loja` (lojas, pastas do Switch, merge_owned), `desejos`, `rom_link`
(ROM ↔ Biblioteca) e `capas_loja`.
"""
import csv
import json
import logging
import urllib.request  # noqa: F401 - os testes trocam `library.urllib.request.urlopen`
from datetime import datetime
from pathlib import Path

from core import arquivos
from core import covers as covers_mod  # noqa: F401 - core/sortear.py usa `library_mod.covers_mod`
from core.biblioteca.registro import (  # noqa: F401 - reexportados (4.2)
    _slug,
    _normalize,
    _or_none,
    _to_bool,
    _to_float,
    _to_iso_date,
    _TEMPO_RE,
    tempo_para_horas,
    segundos_de_tempo,
    segundos_para_tempo,
    somar_tempos,
    normalizar_tempo,
    minutos_para_tempo,
    _blank_game,
    _unique_game_id,
    nomes_para_match,
    remove_game,
    _BROWSER_USER_AGENT,
)
from core.biblioteca.capas_loja import (  # noqa: F401 - reexportados (4.2)
    _STEAM_CDN_TEMPLATES,
    find_cover_steam_cdn,
    search_covers_steamgriddb,
    find_cover_steamgriddb,
    _find_cover_screenscraper,
    _SELOS_DE_RELANCAMENTO,
    gravar_png,
    nomes_alternativos_de_capa,
    PLATAFORMA_SCREENSCRAPER,
    fetch_covers,
)
from core.biblioteca.rom_link import (  # noqa: F401 - reexportados (4.2)
    PLATAFORMA_ROM_CODES,
    rom_code_for_plataforma,
    index_by_rom_name,
    _ARCADE_TITLES,
    _ARCADE_DIR,
    _arcade_dat_dir,
    _arcade_titles,
    rom_name_keys,
    records_for_rom,
    find_for_rom,
    rom_tracking_info,
    get_or_create_for_rom,
    AmbiguousROM,
    add_mobile_rom,
)
from core.biblioteca.desejos import (  # noqa: F401 - reexportados (4.2)
    WISHLIST_FONTE_POSSE,
    WISHLIST_PLATAFORMA_POSSE,
    WISHLIST_MANUAIS,
    WISHLIST_FONTES,
    WISHLIST_SO_DA_PLATAFORMA,
    _wishlist_key,
    add_to_wishlist,
    sync_wishlist,
    remove_from_wishlist,
    mark_wishlist_owned,
    alinhar_jogar_com_posse,
)
from core.biblioteca.fontes_loja import (  # noqa: F401 - reexportados (4.2)
    _HEROIC_SOURCES,
    read_heroic_libraries,
    read_steam_library,
    steam_appid_index,
    steam_genero,
    _STEAM_RETRY_WAITS,
    _STEAM_RETRY_MAX_WAIT,
    _sleep,
    _steam_get_json,
    _load_steam_details,
    _save_steam_details,
    _steam_detail_fresh,
    _steam_detail,
    read_steam_wishlist,
    _PSN_CLIENT_ID,
    _PSN_REDIRECT_URI,
    _PSN_TOKEN_BASIC,
    _PSN_PURCHASED_GAMES_HASH,
    _psn_access_token,
    read_psn_trophy_titles,
    _PSN_NON_GAME_ENTITLEMENT_PREFIXES,
    read_psn_library,
    read_xbox_library,
    FONTES_SO_DA_PLATAFORMA,
    merge_owned,
    _limpa_nome_switch,
    _EXTENSOES_SWITCH,
    nomes_dentro_da_colecao,
    pasta_nsw,
    mapa_pastas_switch,
    conteudo_da_pasta_switch,
    read_switch_library,
    read_switch2_library,
    _ler_pastas_switch,
    read_manual_list,
)

log = logging.getLogger("pyretro")


def load_library(path: Path) -> dict:
    if not path.exists():
        return {"games": []}
    return json.loads(path.read_text())


# Ganchos chamados depois de cada gravação do library.json (ex.: snapshot na nuvem, ver core/cloud_sync).
# Um gancho que falha nunca atrapalha a gravação (vai para o log).
AFTER_SAVE: list = []
# Ganchos que recebem também o antes e o depois: hook(path, antes, depois). Só lê o arquivo antigo se houver algum.
AFTER_SAVE_DIFF: list = []


def save_library(path: Path, library: dict, hooks: bool = True) -> None:
    """Grava de forma ATÔMICA: escreve num temporário do lado e só
    então troca pelo arquivo final (`os.replace`, que é atômico no
    mesmo sistema de arquivos). Achado 28/08: com `write_text` direto,
    qualquer leitura que caísse no meio da escrita pegava um JSON pela
    metade - e isso é fácil de acontecer aqui, porque a GUI é
    multi-thread (ThreadingHTTPServer) e ainda por cima costuma ter job
    de fundo gravando (library-refresh, fetch-covers) enquanto o
    usuário mexe na tela pelo celular. O sintoma seria exatamente
    "cliquei em finalizado e não consigo mais acessar": o GET seguinte
    estoura no json.loads e a tela não carrega. Com a troca atômica,
    quem lê sempre vê a versão inteira - a antiga ou a nova, nunca um
    pedaço."""
    seen, duplicados = set(), set()
    for game in library.get("games", []):
        game_id = game.get("id")
        if game_id in seen:
            duplicados.add(game_id)
        seen.add(game_id)
    if duplicados:
        raise ValueError(f"library.json contém id(s) duplicado(s): {', '.join(map(str, duplicados))}")
    path.parent.mkdir(parents=True, exist_ok=True)
    before = None
    if hooks and AFTER_SAVE_DIFF and path.exists():
        try:
            before = json.loads(path.read_text())
        except (OSError, ValueError):
            before = None
    arquivos.gravar_atomico(path, json.dumps(library, indent=1, ensure_ascii=False))
    for hook in (list(AFTER_SAVE) if hooks else []):
        try:
            hook(path)
        except Exception:  # noqa: BLE001
            log.exception("gancho depois de gravar a Biblioteca falhou")
    for hook in (list(AFTER_SAVE_DIFF) if hooks else []):
        try:
            hook(path, before, library)
        except Exception:  # noqa: BLE001
            log.exception("gancho do diário da Biblioteca falhou")


def import_sheet_csv(library: dict, csv_path: Path) -> dict:
    """Lê o CSV exportado do Google Sheets (Arquivo > Fazer download >
    CSV) e faz upsert em library["games"] pelo id (nome+plataforma) -
    rodar de novo com um CSV mais recente atualiza os campos de
    acompanhamento de quem já existe em vez de duplicar. Cabeçalho
    esperado: Nome do Jogo, Plataforma, Subgenero, Genero, Iniciado,
    Finalizado, Platinado, Nota, Savestate, Data Final, Tempo, Meta,
    Observações, Lançamento, Desenvolvedora ('Capa' é ignorada - a
    planilha usava =IMAGE() sobre busca do Bing, nunca uma capa de
    verdade; capa de verdade é buscada à parte, ver fetch_covers)."""
    by_identity = {(_normalize(g["nome"]), _normalize(g["plataforma"])): g
                   for g in library["games"]}
    added, updated = 0, 0

    with open(csv_path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            nome = (row.get("Nome do Jogo") or "").strip()
            if not nome:
                continue
            plataforma = (row.get("Plataforma") or "").strip()
            fields = {
                "nome": nome,
                "plataforma": plataforma,
                "subgenero": _or_none(row.get("Subgenero")),
                "genero": _or_none(row.get("Genero")),
                "iniciado": _to_bool(row.get("Iniciado")),
                "finalizado": _to_bool(row.get("Finalizado")),
                "platinado": _to_bool(row.get("Platinado")),
                "nota": _to_float(row.get("Nota")),
                "savestate": _to_bool(row.get("Savestate")),
                "data_final": _to_iso_date(row.get("Data Final")),
                "tempo": _or_none(row.get("Tempo")),
                "meta": _or_none(row.get("Meta")),
                "observacoes": _or_none(row.get("Observações")),
                "lancamento": _to_iso_date(row.get("Lançamento")),
                "desenvolvedora": _or_none(row.get("Desenvolvedora")),
            }
            identity = (_normalize(nome), _normalize(plataforma))
            if identity in by_identity:
                by_identity[identity].update(fields)
                updated += 1
            else:
                game = _blank_game(nome, plataforma, _unique_game_id(library, nome, plataforma))
                game.update(fields)
                library["games"].append(game)
                by_identity[identity] = game
                added += 1

    return {"added": added, "updated": updated}


# Campos de acompanhamento editáveis pela GUI (edição inline, ver
# gui/server.py "/api/library/update") - só esses; nome/plataforma/
# fontes continuam só via CLI (library-import-sheet/refresh/add), pra
# não arriscar quebrar o "id" (slug de nome+plataforma) editando pela
# tela. Diferente das fontes que só o PC fala com (Heroic/Steam/etc),
# isso aqui é leitura+escrita de arquivo local só - funciona igual
# rodando em modo Android (Termux), sem precisar de nada PC-only.
# Campos booleanos e de texto livre editáveis pela tela. `nome` e
# `plataforma` entraram em 28/08 (pedido: "estender o editar nome para
# todos os campos" - o gatilho foi um nome errado vindo da planilha,
# "Where's is my water?"). Editar os dois é seguro porque o `id` NÃO é
# recalculado: ele é gerado uma vez na criação e daí em diante é só uma
# chave opaca (é assim que /api/library/update e o tracking já
# funcionam). O que continua fora: `id` (chave) e `fontes` (é registro
# de posse confirmada por API, não opinião do usuário - muda via
# library-refresh/library-add).
# `port` (08/12/2026): o jogo tem port (oficial ou de fã) para jogar fora do emulador; o cartão fica no console
# original e o Victor procura o port no Recomp Launcher quando for jogar. Marca dele, editável no modo TV e no celular.
_CAMPOS_BOOL = {"iniciado", "finalizado", "platinado", "savestate", "oculto", "port"}
_CAMPOS_TEXTO = {"tempo", "observacoes", "sinopse", "nome", "plataforma", "genero",
                 "subgenero", "desenvolvedora", "meta"}
_CAMPOS_DATA = {"lancamento", "data_final"}
# Quem joga (02/12/2026): "victor", "thici" ou "ambos"; vazio = sem marca.
QUEM = ("victor", "thici", "ambos")
_CAMPOS_QUEM = {"quem"}
_CAMPOS_OBRIGATORIOS = {"nome", "plataforma"}
EDITABLE_FIELDS = {"nota"} | _CAMPOS_BOOL | _CAMPOS_TEXTO | _CAMPOS_DATA | _CAMPOS_QUEM


def update_game(library: dict, game_id: str, field: str, value) -> bool:
    """Atualiza UM campo de um jogo já cadastrado. Retorna False (não
    levanta erro) se o jogo ou o campo não existir - quem chama decide o
    que fazer (ver uso em gui/server.py). Levanta ValueError se o valor
    for inválido (nota fora de faixa, data em formato errado, ou
    nome/plataforma vazios)."""
    if field not in EDITABLE_FIELDS:
        return False
    game = next((g for g in library["games"] if g["id"] == game_id), None)
    if game is None:
        return False

    if field == "nota":
        value = None if value in (None, "") else float(value)
        if value is not None and not (0 <= value <= 11):
            raise ValueError("nota precisa estar entre 0 e 11")
    elif field in _CAMPOS_QUEM:
        value = (str(value).strip().lower() or None) if value is not None else None
        if value is not None and value not in QUEM:
            raise ValueError("quem deve ser victor, thici ou ambos")
    elif field in _CAMPOS_DATA:
        value = (str(value).strip() or None) if value is not None else None
        if value is not None:
            # Aceita tanto ISO (que é como guardamos) quanto dd/mm/aaaa
            # (como o usuário escrevia na planilha).
            iso = _to_iso_date(value)
            if iso is None:
                try:
                    datetime.strptime(value, "%Y-%m-%d")
                    iso = value
                except ValueError:
                    raise ValueError(f"data inválida: {value!r} (use aaaa-mm-dd ou dd/mm/aaaa)")
            value = iso
    elif field == "tempo":
        if value != game.get("tempo"):  # o formulário reenvia o que já está gravado: só o valor novo é conferido
            value = normalizar_tempo(value)
    elif field in _CAMPOS_TEXTO:
        value = (str(value).strip() or None) if value is not None else None
        if field in _CAMPOS_OBRIGATORIOS and not value:
            raise ValueError(f"{field} não pode ficar vazio")
    else:
        value = bool(value)

    # Renomear guarda o nome antigo como apelido, senão a próxima
    # sincronização (que casa por nome, ver merge_owned) não reconhece
    # mais este registro e recria o jogo do zero.
    if field == "nome" and value != game["nome"]:
        anteriores = game.setdefault("nomes_alt", [])
        if _normalize(game["nome"]) not in {_normalize(n) for n in anteriores}:
            anteriores.append(game["nome"])
        # O nome ATUAL nunca fica na lista de apelidos: além de
        # redundante, um apelido que na verdade é o nome vigente de
        # outro jogo causaria merge errado (renomear "Portal" pra
        # "Portal 2" por engano e voltar deixaria "Portal 2" como
        # apelido, e aí o "Portal 2" de verdade da loja cairia neste
        # registro).
        game["nomes_alt"] = [n for n in anteriores if _normalize(n) != _normalize(value)]

    game[field] = value
    return True
