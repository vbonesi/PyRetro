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
"""
import csv
import difflib
import http.client
import json
import logging
import re
import subprocess
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

from core import arquivos
from core import covers as covers_mod
from core import nomes as nomes_mod
from core import plataformas as plataformas_mod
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


_HEROIC_SOURCES = [
    ("legendary_library.json", "library", "Epic Games Store", "heroic:epic"),
    ("gog_library.json", "games", "GOG", "heroic:gog"),
    ("nile_library.json", "library", "Amazon Games", "heroic:amazon"),
]


def read_heroic_libraries(heroic_cfg: dict) -> list:
    """[{"nome", "plataforma", "fonte"}] de tudo que o Heroic Games
    Launcher já tem cacheado localmente pra Epic (legendary)/GOG
    (gogdl)/Amazon (nile) - sem nenhuma chamada de rede, só lê os 3
    JSON que o próprio Heroic mantém atualizado sozinho
    (store_cache/<loja>_library.json). Pula DLC/redistribuível
    (`install.is_dlc`, ex: "Galaxy Common Redistributables" da GOG)."""
    config_dir = Path(heroic_cfg.get("config_dir") or "~/.config/heroic").expanduser()
    cache_dir = config_dir / "store_cache"

    owned = []
    for filename, key, plataforma, fonte in _HEROIC_SOURCES:
        path = cache_dir / filename
        if not path.exists():
            continue
        data = json.loads(path.read_text())
        for g in data.get(key, []):
            if g.get("install", {}).get("is_dlc"):
                continue
            owned.append({"nome": g["title"], "plataforma": plataforma, "fonte": fonte})
    return owned


def read_steam_library(steam_cfg: dict) -> list:
    """[{"nome", "plataforma": "Steam", "fonte": "steam", "appid",
    "tempo"}] via API Web oficial (IPlayerService/GetOwnedGames) -
    precisa de `api_key` + `steamid64` em [steam] no config.toml.
    Levanta ValueError se faltar alguma das duas (config incompleta) ou
    RuntimeError se a API responder sem 'games' (perfil com "Detalhes
    do jogo" fora de Público - a API não erra, só devolve biblioteca
    vazia).

    `tempo` vem de `playtime_forever` (minutos jogados, contagem oficial
    da própria Steam) - pedido do usuário 11/09: "tempo total de jogos
    contabilizado de todas as fontes", não só o que foi digitado à mão.
    `merge_owned` só usa isso pra PREENCHER `tempo` vazio, nunca
    sobrescreve um valor que o usuário já tenha escrito."""
    api_key = steam_cfg.get("api_key")
    steamid64 = steam_cfg.get("steamid64")
    if not api_key or not steamid64:
        raise ValueError("faltando api_key/steamid64 em [steam] no config.toml")

    params = urllib.parse.urlencode({
        "key": api_key,
        "steamid": steamid64,
        "format": "json",
        "include_appinfo": 1,
        "include_played_free_games": 1,
    })
    url = f"https://api.steampowered.com/IPlayerService/GetOwnedGames/v1/?{params}"
    with urllib.request.urlopen(url, timeout=30) as r:
        data = json.loads(r.read())

    games = data.get("response", {}).get("games")
    if not games:
        raise RuntimeError(
            "API respondeu sem nenhum jogo - confira se \"Detalhes do jogo\" está "
            "Público no perfil Steam (Editar perfil > Privacidade), ou se o "
            "steamid64 está certo"
        )
    return [{"nome": g["name"], "plataforma": "Steam", "fonte": "steam", "appid": g["appid"],
             "tempo": minutos_para_tempo(g.get("playtime_forever"))} for g in games]


def steam_appid_index(steam_cfg: dict) -> dict:
    """{nome normalizado: appid} da biblioteca Steam do usuário - usado
    só pra achar capa (ver find_cover_steam_cdn). Falha de rede/config
    devolve {} em vez de levantar: capa da Steam é um ATALHO (fonte
    oficial, melhor qualidade), não a única - sem ela o fetch cai no
    SteamGridDB normalmente."""
    try:
        owned = read_steam_library(steam_cfg)
    except (ValueError, RuntimeError, OSError):
        return {}
    return {covers_mod.normalize(g["nome"]): g["appid"] for g in owned if g.get("appid")}


def steam_genero(appid) -> str | None:
    """Gênero (primeiro da lista, já em português - `l=portuguese` faz
    a própria Steam devolver traduzido, sem precisar de mapa manual)
    pro appid dado, via `appdetails` (API pública, sem chave). None se
    o app não existir mais/não tiver gênero cadastrado."""
    url = f"https://store.steampowered.com/api/appdetails?appids={appid}&l=portuguese"
    req = urllib.request.Request(url, headers={"User-Agent": _BROWSER_USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read())
    except (OSError, ValueError):
        return None
    entry = data.get(str(appid)) or {}
    if not entry.get("success"):
        return None
    generos = (entry.get("data") or {}).get("genres") or []
    return generos[0]["description"] if generos else None


# Espera entre tentativas da Steam (s). A loja limita `appdetails` a
# ~200 consultas por 5 min e responde 429; a wishlist faz uma por jogo.
_STEAM_RETRY_WAITS = (5, 20, 60)
_STEAM_RETRY_MAX_WAIT = 120
_sleep = time.sleep  # trocado nos testes


def _steam_get_json(url: str, timeout: int):
    """GET com novas tentativas para 429, 5xx e falha de rede/prazo.
    Respeita `Retry-After` (limitado). Outros erros HTTP e JSON inválido
    sobem na hora: repetir não muda a resposta."""
    req = urllib.request.Request(url, headers={"User-Agent": _BROWSER_USER_AGENT})
    for tentativa in range(len(_STEAM_RETRY_WAITS) + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code != 429 and e.code < 500 or tentativa == len(_STEAM_RETRY_WAITS):
                raise
            espera = _STEAM_RETRY_WAITS[tentativa]
            try:
                espera = max(espera, int(e.headers.get("Retry-After", "")))
            except (TypeError, ValueError, AttributeError):
                pass
        except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException):
            if tentativa == len(_STEAM_RETRY_WAITS):
                raise
            espera = _STEAM_RETRY_WAITS[tentativa]
        _sleep(min(espera, _STEAM_RETRY_MAX_WAIT))


def _load_steam_details(path) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save_steam_details(path, data) -> None:
    path = Path(path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        arquivos.gravar_atomico(path, json.dumps(data))
    except OSError:  # sem o cache a coleta só fica mais lenta
        logging.getLogger("pyretro").warning("não deu para guardar %s", path, exc_info=True)


def _steam_detail_fresh(entry, appid) -> bool:
    """Vale de 30 a 59 dias conforme o appid, para a lista inteira não vencer no mesmo dia."""
    try:
        dias = 30 + int(appid) % 30
        return bool(entry["nome"] and entry["tipo"]) and time.time() - float(entry["em"]) < dias * 86400
    except (KeyError, TypeError, ValueError):
        return False


def _steam_detail(appid) -> dict:
    detail_url = f"https://store.steampowered.com/api/appdetails?appids={appid}&l=portuguese"
    try:
        detail = _steam_get_json(detail_url, timeout=15)
    except (OSError, ValueError, http.client.HTTPException) as e:
        raise RuntimeError(f"falha ao resolver appid {appid} da wishlist; sincronização cancelada: {e}") from e
    if not isinstance(detail, dict):
        raise RuntimeError(f"appid {appid} da wishlist teve resposta inválida; sincronização cancelada")
    entry = detail.get(str(appid)) or {}
    if not entry.get("success"):
        raise RuntimeError(f"appid {appid} da wishlist não foi resolvido; sincronização cancelada")
    info = entry.get("data") or {}
    nome = info.get("name")
    if not nome:
        raise RuntimeError(f"appid {appid} da wishlist veio sem nome; sincronização cancelada")
    tipo = info.get("type")
    if not isinstance(tipo, str) or not tipo:
        raise RuntimeError(f"appid {appid} da wishlist veio sem tipo válido; sincronização cancelada")
    generos = info.get("genres") or []
    return {"nome": nome, "tipo": tipo, "genero": generos[0]["description"] if generos else None, "em": time.time()}


def read_steam_wishlist(steam_cfg: dict, progress=None, cache_path=None) -> list:
    """[{"nome","appid","genero"}] da lista de desejos
    pública da Steam (pedido do usuário 11/09: "sincronizar com a
    Wishlist da Steam ... ela atualiza automático"). O endpoint antigo
    (store.steampowered.com/wishlist/.../wishlistdata) foi
    descontinuado pela Valve - redireciona pra home sem avisar erro
    nenhum; usa `IWishlistService/GetWishlist` (API pública oficial,
    sem api_key, só steamid64 - funciona com o perfil/lista pública)
    que devolve só appid, então resolve nome/gênero um por um via
    `appdetails` (mesmo endpoint de `steam_genero`). Com `cache_path`,
    o que já foi consultado é guardado por appid e só o novo (ou
    vencido) vai à loja: sem ele a rodada leva minutos. Jogo ainda sem
    gênero não é guardado. Só importa o tipo `game`:
    DLC, software, demos e outros produtos não contam como jogos.
    Tipo ausente cancela a coleta, para uma resposta parcial não
    autorizar retiradas. Cada consulta tenta de novo em 429/5xx/rede
    (`_steam_get_json`) antes de cancelar. `progress(feitos, total)`,
    se dado, é chamado a cada jogo: a coleta leva minutos (10/11/2026:
    115 jogos em ~190 s) e o job precisa dar sinal de vida à tela."""
    steamid64 = steam_cfg.get("steamid64")
    if not steamid64:
        raise ValueError("faltando steamid64 em [steam] no config.toml")
    url = f"https://api.steampowered.com/IWishlistService/GetWishlist/v1/?steamid={steamid64}"
    try:
        data = _steam_get_json(url, timeout=30)
    except (OSError, ValueError, http.client.HTTPException) as e:
        raise RuntimeError(f"falha ao consultar a wishlist da Steam: {e}") from e
    response = data.get("response") if isinstance(data, dict) else None
    if not isinstance(response, dict) or not isinstance(response.get("items"), list):
        raise RuntimeError("wishlist da Steam sem lista de itens válida; sincronização cancelada")
    itens = response["items"]

    cache = _load_steam_details(cache_path) if cache_path else {}
    resultado = []
    total = len(itens)
    changed = False
    try:
        for feitos, item in enumerate(itens):
            if progress:
                progress(feitos, total)
            if not isinstance(item, dict):
                raise RuntimeError("wishlist da Steam contém item inválido; sincronização cancelada")
            appid = item.get("appid")
            if not appid:
                raise RuntimeError("wishlist da Steam contém item sem appid; sincronização cancelada")
            detail = cache.get(str(appid))
            if not _steam_detail_fresh(detail, appid):
                detail = _steam_detail(appid)
                if detail["genero"] or detail["tipo"] != "game":
                    cache[str(appid)] = detail
                    changed = True
            if detail["tipo"] == "game":
                resultado.append({"nome": detail["nome"], "appid": appid, "genero": detail.get("genero")})
    finally:
        # Também quando a rodada é cancelada no meio: a próxima continua de onde parou.
        if cache_path and changed:
            _save_steam_details(cache_path, cache)
    if progress:
        progress(total, total)
    return resultado


_PSN_CLIENT_ID = "09515159-7237-4370-9b40-3806e67c0891"
_PSN_REDIRECT_URI = "com.scee.psxandroid.scecompcall://redirect"
# client_id:client_secret fixos da API oficial da Sony (públicos - usados
# por qualquer app que fala com essa API, não é credencial nossa nem do
# usuário) codificados em Basic auth, mesmo valor usado pelo psn-api.
_PSN_TOKEN_BASIC = "Basic MDk1MTUxNTktNzIzNy00MzcwLTliNDAtMzgwNmU2N2MwODkxOnVjUGprYTV0bnRCMktxc1A="
# Hash SHA256 da query GraphQL "getPurchasedGameList" ("persisted
# query" - a API recusa a query em texto puro, só aceita o hash de uma
# query já conhecida do lado do servidor). Reverso-engenheiro pela
# comunidade (psn-api), não documentado pela Sony.
_PSN_PURCHASED_GAMES_HASH = "827a423f6a8ddca4107ac01395af2ec0eafd8396fc7fa204aaf9b7ed2eefa168"


def _psn_access_token(npsso: str) -> str:
    """Troca o npsso (token manual do usuário, ver read_psn_library) por
    um access_token de curta duração (~1h) - fluxo reverso-engenheirado
    documentado pela comunidade (psn-api/PSNAWP), não existe API oficial
    de app registrado pra isso:
    1) chama o /authorize da Sony com o npsso como cookie, SEM seguir o
       redirect (por isso http.client cru em vez de urllib.request, que
       seguiria sozinho) - o "code" vem na query string do header
       Location da resposta 302, não no corpo.
    2) troca esse code por um access_token via POST com a Basic auth
       fixa acima."""
    params = urllib.parse.urlencode({
        "access_type": "offline",
        "client_id": _PSN_CLIENT_ID,
        "redirect_uri": _PSN_REDIRECT_URI,
        "response_type": "code",
        "scope": "psn:mobile.v2.core psn:clientapp",
    })
    conn = http.client.HTTPSConnection("ca.account.sony.com", timeout=30)
    try:
        conn.request("GET", f"/api/authz/v3/oauth/authorize?{params}", headers={"Cookie": f"npsso={npsso}"})
        location = conn.getresponse().getheader("Location")
    finally:
        conn.close()

    if not location or "code=" not in location:
        raise RuntimeError(
            "npsso inválido ou expirado - gere um novo visitando "
            "https://ca.account.sony.com/api/v1/ssocookie logado no PSN pelo navegador"
        )
    code = urllib.parse.parse_qs(urllib.parse.urlparse(location).query).get("code", [None])[0]
    if not code:
        raise RuntimeError("não encontrei o 'code' no redirect da Sony - npsso inválido ou expirado")

    body = urllib.parse.urlencode({
        "code": code,
        "redirect_uri": _PSN_REDIRECT_URI,
        "grant_type": "authorization_code",
        "token_format": "jwt",
    }).encode()
    req = urllib.request.Request(
        "https://ca.account.sony.com/api/authz/v3/oauth/token",
        data=body, method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded", "Authorization": _PSN_TOKEN_BASIC},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        token_data = json.loads(r.read())

    access_token = token_data.get("access_token")
    if not access_token:
        raise RuntimeError(f"Sony não devolveu access_token: {token_data}")
    return access_token


def read_psn_trophy_titles(psn_cfg: dict) -> list:
    """[{"nome", "plataforma": "PSN", "fonte": "psn"}] via troféus
    (trophyTitles, paginado de 800 em 800). NÃO é a biblioteca possuída
    - é histórico de jogo: só aparece título que já foi ABERTO pelo
    menos uma vez (troféu sincroniza no primeiro launch), comprado e
    nunca aberto não entra. Mantido à parte de `read_psn_library`
    (biblioteca de verdade) porque cobre coisa que ela não cobre -
    jogo físico jogado, por exemplo - mas não é usado por
    `library-refresh psn` por padrão. Mesma autenticação de
    `read_psn_library`, ver docstring de lá pro `npsso`."""
    npsso = psn_cfg.get("npsso")
    if not npsso:
        raise ValueError("faltando npsso em [psn] no config.toml")
    access_token = _psn_access_token(npsso)

    games, offset = [], 0
    while True:
        req = urllib.request.Request(
            f"https://m.np.playstation.com/api/trophy/v1/users/me/trophyTitles?limit=800&offset={offset}",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read())
        games += [
            {"nome": t["trophyTitleName"], "plataforma": "PSN", "fonte": "psn"}
            for t in data.get("trophyTitles", [])
        ]
        offset = data.get("nextOffset")
        if not offset:
            break

    if not games:
        raise RuntimeError("nenhum jogo com troféu encontrado - conta nova, ou privacidade de troféus restrita?")
    return games


# Entitlements que aparecem junto na biblioteca de compras mas não são
# jogo (apps pré-instalados/parceiros) - lista pequena e best-effort,
# baseada só no que apareceu numa conta real (Spotify, PS4 Media
# Player); outra conta pode ter Netflix/YouTube/etc que não estão
# aqui - filtro incompleto de propósito, não dá pra saber os IDs de
# apps que nunca vimos.
_PSN_NON_GAME_ENTITLEMENT_PREFIXES = {
    "EP4950-CUSA01780_00",  # Spotify
    "IP9100-CUSA02012_00",  # PS4 Media Player (Reprodutor de mídia)
}


def read_psn_library(psn_cfg: dict) -> list:
    """[{"nome", "plataforma": "PSN", "fonte": "psn"}] via biblioteca de
    compras de verdade (GraphQL `getPurchasedGameList`, endpoint interno
    do site library.playstation.com) - PS4/PS5 apenas, `isActive: true`
    (não lista o que foi removido/reembolsado da conta). Igual ao caso
    do Xbox (ver read_xbox_library), é um endpoint reverso-engenheiro
    (query "persisted" via hash SHA256, não documentado publicamente) -
    se a Sony mudar o schema, o hash `_PSN_PURCHASED_GAMES_HASH` para de
    bater e isso quebra com um erro claro (não silencioso).

    Precisa de `apollo-require-preflight: true` no header - sem isso a
    API recusa com 400 "potential CSRF" (achado testando ao vivo, não
    documentado em lugar nenhum).

    Precisa de `npsso` em [psn] no config.toml - token manual, válido
    por ~2 meses, obtido visitando
    https://ca.account.sony.com/api/v1/ssocookie logado no PSN pelo
    navegador (copia o valor de "npsso" do JSON que a página devolve)."""
    npsso = psn_cfg.get("npsso")
    if not npsso:
        raise ValueError("faltando npsso em [psn] no config.toml")
    access_token = _psn_access_token(npsso)

    games, start, size = [], 0, 100
    while True:
        params = urllib.parse.urlencode({
            "operationName": "getPurchasedGameList",
            "variables": json.dumps({
                "isActive": True, "platform": ["ps4", "ps5"], "size": size, "start": start,
                "sortBy": "ACTIVE_DATE", "sortDirection": "desc",
            }),
            "extensions": json.dumps({
                "persistedQuery": {"version": 1, "sha256Hash": _PSN_PURCHASED_GAMES_HASH},
            }),
        })
        req = urllib.request.Request(
            f"https://web.np.playstation.com/api/graphql/v1/op?{params}",
            headers={"Authorization": f"Bearer {access_token}", "apollo-require-preflight": "true"},
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read())

        page = data.get("data", {}).get("purchasedTitlesRetrieve", {}).get("games")
        if page is None:
            raise RuntimeError(f"resposta inesperada da Sony (schema mudou?): {data}")
        for g in page:
            prefix = "-".join(g["entitlementId"].split("-")[:2])
            if prefix in _PSN_NON_GAME_ENTITLEMENT_PREFIXES:
                continue
            games.append({"nome": g["name"], "plataforma": f"PSN ({g['platform']})", "fonte": "psn"})

        if len(page) < size:
            break
        start += size

    if not games:
        raise RuntimeError("biblioteca de compras vazia - conta nova, ou só tem jogo físico/via PS Plus?")
    return games


def read_xbox_library(xbox_cfg: dict) -> list:
    """[{"nome", "plataforma": "Xbox", "fonte": "xbox:jogado"}] via
    OpenXBL (xbl.io), API não-oficial mantida pela comunidade - a
    Microsoft não tem API pública equivalente à da Steam (nem de
    biblioteca comprada, nem community-maintained como a do PSN acima).

    Fonte deliberadamente "xbox:jogado", não "xbox" - o único endpoint
    disponível (`/titles`) é histórico de jogo, não biblioteca: mistura
    comprado + Game Pass + disco de era 360 sem separação confiável
    (`gamePass.isGamePass` testado contra a conta real e não bate com
    jogos que sabidamente são Game Pass - ex: Victoria 3/EU4/HoI4 vêm
    com `isGamePass: false`, não dá pra confiar nesse campo). Decisão do
    usuário (27/08): importar tudo mesmo assim, mas com essa fonte
    marcada como "jogado" pra ficar explícito que não é o mesmo que
    "possuído" nas outras fontes - revisão de quais fazem sentido manter
    é manual, no library.json.

    Precisa de `api_key` em [xbox] no config.toml - grátis, gerada
    logando com a conta Microsoft/Xbox em https://xbl.io. Resposta vem
    envelopada em {"content": {...}, "code": ...} (formato do gateway do
    OpenXBL, não da Microsoft direto)."""
    api_key = xbox_cfg.get("api_key")
    if not api_key:
        raise ValueError("faltando api_key em [xbox] no config.toml")

    req = urllib.request.Request(
        "https://api.xbl.io/v2/titles",
        headers={
            "X-Authorization": api_key,
            "Accept": "application/json",
            # O Cloudflare na frente do xbl.io bloqueia a assinatura padrão
            # do urllib ("Python-urllib/x.y", 403 "browser_signature_banned")
            # mesmo com a chave certa - user-agent de navegador comum resolve.
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read())

    content = data.get("content", data)
    titles = content.get("titles") or []
    if not titles:
        raise RuntimeError("API respondeu sem nenhum jogo - confira se a chave do OpenXBL (xbl.io) está certa")
    return [{"nome": t["name"], "plataforma": "Xbox", "fonte": "xbox:jogado"} for t in titles]


# Fontes que só casam com registro da mesma plataforma. Achado 29/10: a pasta "FINAL FANTASY VI" do Switch
# (Pixel Remaster) virava fonte do registro da ROM de SNES, e o FF VII do Switch sumia dentro do registro
# da Steam - a pasta do NSW ficava sem jogo de Switch na Biblioteca. Entre lojas de PC o casamento por
# nome continua juntando de propósito (mesmo jogo na Steam e na Epic é um registro só).
FONTES_SO_DA_PLATAFORMA = {"switch", "switch2"}


def merge_owned(library: dict, owned: list) -> dict:
    """Cruza `owned` (jogos possuídos, vindos de alguma fonte externa)
    com library["games"]: nome normalizado IGUAL só anota a fonte a
    mais no registro existente (nunca mexe em nota/finalizado/etc);
    sem batida exata vira registro novo (possuído mas ainda sem
    acompanhamento). `possible_dupes` é só um alerta (difflib, corte
    0.8) pra revisão manual - nunca mescla sozinho por aproximação,
    pra não arriscar juntar dois jogos diferentes por engano.

    `item["tempo"]` é opcional (só a Steam manda, via playtime_forever
    da API - pedido do usuário 11/09: "tempo total de jogos contabilizado
    de todas as fontes") - quando vem, só PREENCHE `tempo` se o registro
    ainda não tiver nenhum (nunca sobrescreve tempo digitado à mão)."""
    # Indexa nome atual e apelidos, mas o atual tem PRIORIDADE: se dois
    # registros disputam o mesmo texto (um pelo nome vigente, outro por
    # um apelido antigo), o do nome vigente ganha - senão um rename
    # desfeito poderia sequestrar o jogo homônimo de verdade.
    by_norm = {}
    for g in library["games"]:
        by_norm.setdefault(_normalize(g["nome"]), []).append(g)
    for g in library["games"]:
        for apelido in g.get("nomes_alt", []):
            chave = _normalize(apelido)
            if chave not in by_norm:
                by_norm[chave] = [g]
    all_names = [g["nome"] for g in library["games"]]

    added = merged = 0
    possible_dupes = []

    for item in owned:
        norm = _normalize(item["nome"])
        existing = by_norm.get(norm)
        if existing and item["fonte"] in FONTES_SO_DA_PLATAFORMA:
            existing = [g for g in existing if g["plataforma"] == item["plataforma"]]
        if existing:
            for g in existing:
                if item["fonte"] not in g["fontes"]:
                    g["fontes"].append(item["fonte"])
                if item.get("tempo") and not g.get("tempo"):
                    g["tempo"] = item["tempo"]
            merged += 1
            continue

        close = difflib.get_close_matches(item["nome"], all_names, n=1, cutoff=0.8)
        if close:
            possible_dupes.append((item["nome"], close[0]))

        game = _blank_game(item["nome"], item["plataforma"],
                            _unique_game_id(library, item["nome"], item["plataforma"]))
        game["fontes"].append(item["fonte"])
        if item.get("tempo"):
            game["tempo"] = item["tempo"]
        library["games"].append(game)
        by_norm.setdefault(norm, []).append(game)
        all_names.append(item["nome"])
        added += 1

    return {"added": added, "merged": merged, "possible_dupes": possible_dupes}


def _limpa_nome_switch(nome: str) -> str:
    """Nome da pasta sem as tags entre colchetes do formato do dump
    ("[NSP]"/"[NSZ]"/"[XCI]") - elas não fazem parte do nome do jogo."""
    return re.sub(r"\s*\[[^\]]*\]", "", nome).strip()


_EXTENSOES_SWITCH = (".nsp", ".nsz", ".xci")


def nomes_dentro_da_colecao(entradas: list) -> list:
    """Sugestão de quais jogos uma coletânea contém, a partir dos nomes
    dos arquivos/pastas DE DENTRO dela. É só um chute pra pré-preencher
    a tela de decompor - quem decide é o usuário, que corrige na mão.

    Os três formatos que aparecem de verdade na coleção (conferidos no
    Drive em 29/08):
      "Portal", "Portal 2"                          -> subpasta por jogo, já limpo
      "Pikmin 1 [0100AA...][v0].nsp"                -> arquivo com title-id e versão
      "Castlevania Dominus Collection [ID][v0].nsp" -> só o nome da própria
                                                       coletânea (base + update)
    Tira extensão de dump, tira TODO grupo entre colchetes (title-id,
    versão, região) e deduplica preservando a ordem - o caso do
    Castlevania cai pra uma sugestão só (a própria coletânea), que é
    honesto: não dá pra adivinhar os jogos de dentro pelo nome do
    arquivo, e o usuário completa na mão."""
    vistos, saida = set(), []
    for entrada in entradas:
        nome = entrada.get("name", "") if isinstance(entrada, dict) else str(entrada)
        if nome.lower().endswith(_EXTENSOES_SWITCH):
            nome = nome.rsplit(".", 1)[0]
        nome = re.sub(r"\s*\[[^\]]*\]", "", nome)
        # Anotação de tamanho que aparece em pasta baixada por torrent
        # ("Demonschool (0.89 GB)") - é do arquivo, não do jogo, e sem
        # tirar isso o mesmo jogo apareceria duas vezes na sugestão.
        nome = re.sub(r"\s*\(\s*\d+([.,]\d+)?\s*(GB|MB|KB)\s*\)", "", nome, flags=re.I).strip()
        # Numeração de ordem que o usuário escreve na subpasta pra deixar a
        # série na sequência certa ("1. Demons of Asteborg", "2. Astebros").
        # É organização da pasta, não nome do jogo. Exige o ponto/parêntese
        # E o espaço depois de propósito: assim "1979 Revolution" e
        # "13 Sentinels" passam intactos.
        nome = re.sub(r"^\d{1,2}[.)]\s+", "", nome).strip()
        chave = _normalize(nome)
        if nome and chave not in vistos:
            vistos.add(chave)
            saida.append(nome)
    return saida


def pasta_nsw(roms_root: Path, cfg: dict | None = None) -> Path:
    """Pasta local do NSW: `[pc] nsw_root` quando a migração de armazenamento a definiu
    (core/storage.py), senão `roms_root/NSW` como sempre."""
    custom = (cfg or {}).get("pc", {}).get("nsw_root")
    return Path(custom).expanduser() if custom else roms_root / "NSW"


def mapa_pastas_switch(roms_root: Path, cfg: dict | None = None) -> dict:
    """{nome limpo: nome real da pasta} - ex: {"Portal Companion
    Collection": "Portal Companion Collection [NSP]"}. Precisa existir
    porque a Biblioteca guarda o nome LIMPO, mas pra olhar dentro da
    pasta é preciso o nome real (com a tag do dump). Cobre local e
    Drive, com a local ganhando quando o mesmo jogo está nos dois."""
    mapa = {}
    if cfg:
        from core import heavy_roms as _heavy
        for item in _heavy.list_drive_items("NSW", cfg):
            if item["is_dir"]:
                mapa[_limpa_nome_switch(item["name"])] = item["name"]
    switch_dir = pasta_nsw(roms_root, cfg)
    if switch_dir.is_dir():
        for entrada in switch_dir.iterdir():
            if entrada.is_dir():
                mapa[_limpa_nome_switch(entrada.name)] = entrada.name
    return mapa


def conteudo_da_pasta_switch(pasta_real: str, roms_root: Path, cfg: dict | None = None) -> list:
    """Nomes dos itens DENTRO de uma pasta de jogo do Switch (local se
    existir, senão Drive). Uma chamada só de rclone, na pasta
    específica - listar a NSW inteira leva minutos e não serve aqui."""
    local = pasta_nsw(roms_root, cfg) / pasta_real
    if local.is_dir():
        return [{"name": e.name} for e in sorted(local.iterdir())]
    if not cfg:
        return []
    import json as _json
    import subprocess as _sp
    from core import heavy_roms as _heavy
    rc = _heavy._rclone_cfg(cfg)
    alvo = f"{rc['remote']}:{rc['drive_roms_root']}/NSW/{pasta_real}"
    try:
        r = _sp.run(["rclone", "lsjson", alvo], capture_output=True, text=True, timeout=90)
        if r.returncode != 0:
            return []
        return [{"name": i["Name"]} for i in _json.loads(r.stdout)]
    except (OSError, ValueError, _sp.SubprocessError):
        return []


def read_switch_library(roms_root: Path, cfg: dict | None = None) -> list:
    """[{"nome", "plataforma": "Nintendo Switch", "fonte": "switch"}] a
    partir da pasta NSW - cada jogo é uma pasta (dump NSP/NSZ/XCI, ex:
    "Nine Sols [NSZ]"), mesma convenção de "pasta = 1 item" que
    core/heavy_roms.py já usa pros consoles pesados, só que aqui é só
    leitura de nome (sem gestão de arquivo - Switch não roda via
    RetroArch, enviar/baixar/renomear não fazem sentido e arriscariam
    mexer em jogo de verdade à toa).

    Junta as DUAS pontas (correção 28/08): a pasta local
    (`roms_root/NSW/`) E a do Google Drive (via rclone, mesma função que
    os sistemas pesados usam). Ler só a local estava perdendo quase tudo
    - o usuário mantém o grosso da coleção no Drive e só puxa pro PC o
    que vai jogar, então a pasta local varia de tamanho o tempo todo
    (tinha 22 num dia e 4 no outro) enquanto o Drive segue crescendo.
    Sem `cfg`, lê só a local (o lado do Drive precisa de [rclone]).

    Cruzamento com o que já existe na planilha (nota/observações
    preservadas) é feito por `merge_owned`, igual Heroic/Steam - jogo
    que faz parte de uma coletânea/bundle sem nome exato igual ao da
    planilha não é forçado a casar (fica como possível duplicata só
    reportada, ou vira registro novo separado - aceito por decisão do
    usuário, "não daria pra separar, paciência")."""
    return _ler_pastas_switch(pasta_nsw(roms_root, cfg), "NSW", "Nintendo Switch", "switch", cfg)


def read_switch2_library(roms_root: Path, cfg: dict | None = None) -> list:
    """Mesma leitura do Switch para a pasta `NSW2` (ROMs de Switch 2, para emular no PC):
    plataforma "Nintendo Switch 2", fonte `switch2`. Sistema próprio desde 24/11/2026, porque
    o Switch 1 do Victor (Tinfoil, SysDVR) não roda esses jogos."""
    return _ler_pastas_switch(roms_root / "NSW2", "NSW2", "Nintendo Switch 2", "switch2", cfg)


def _ler_pastas_switch(local: Path, codigo: str, plataforma: str, fonte: str, cfg: dict | None) -> list:
    nomes = set()
    if local.is_dir():
        for entry in local.iterdir():
            if entry.is_dir():
                nomes.add(_limpa_nome_switch(entry.name))

    if cfg:
        from core import heavy_roms as _heavy
        for item in _heavy.list_drive_items(codigo, cfg):
            if item["is_dir"]:
                nomes.add(_limpa_nome_switch(item["name"]))

    return [{"nome": n, "plataforma": plataforma, "fonte": fonte}
            for n in sorted(nomes) if n]


def read_manual_list(path: Path, plataforma: str, fonte: str) -> list:
    """[{"nome", "plataforma", "fonte"}] a partir de um arquivo texto,
    um jogo por linha (linha vazia ou começando com # é ignorada) - pra
    fonte sem API confiável (PSN/Xbox, ver docs/changelog.md 27/08) ou
    qualquer lista avulsa que o usuário levantar na mão."""
    games = []
    for line in path.read_text(encoding="utf-8").splitlines():
        nome = line.strip()
        if not nome or nome.startswith("#"):
            continue
        games.append({"nome": nome, "plataforma": plataforma, "fonte": fonte})
    return games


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
