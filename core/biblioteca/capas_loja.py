"""Capas de jogos de loja: SteamGridDB, ScreenScraper e CDN da Steam, e o baixar em lote (fetch_covers).

Saiu de core/library.py (4.2 da auditoria de 10/12/2026), que continua reexportando estes nomes."""
from __future__ import annotations

import json
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from core import covers as covers_mod
from core.biblioteca.registro import _BROWSER_USER_AGENT


# Arte de biblioteca oficial da Steam (mesma imagem retrato que o
# cliente da Steam mostra), servida pelo CDN público - não precisa de
# chave nem de login, só do appid. `_2x` é a versão maior; nem todo
# jogo tem, por isso a lista tem fallback pra resolução normal.
_STEAM_CDN_TEMPLATES = [
    "https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/library_600x900_2x.jpg",
    "https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/library_600x900.jpg",
]


def find_cover_steam_cdn(appid) -> str | None:
    """URL da capa oficial da Steam pro `appid`, ou None se o jogo não
    tiver arte de biblioteca publicada (acontece com jogo antigo/
    removido - aí quem chama cai pro SteamGridDB)."""
    for template in _STEAM_CDN_TEMPLATES:
        url = template.format(appid=appid)
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": _BROWSER_USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                if r.status == 200:
                    return url
        except OSError:
            continue
    return None


def search_covers_steamgriddb(termo: str, api_key: str, max_jogos: int = 6,
                              por_jogo: int = 3) -> list:
    """[{"nome", "url"}] de capas CANDIDATAS pro termo buscado - pra
    escolha manual na tela, não pra aplicação automática. Diferente de
    `find_cover_steamgriddb` (que exige match exato justamente pra
    nunca aplicar capa de outro jogo sozinho), aqui volta tudo que a
    busca achou: quem decide é o humano olhando a prévia, mesmo
    princípio da busca de capa que os sistemas leves já tinham
    (search_cover_candidates em gui/server.py). Pedido do usuário
    28/08: "não consigo buscar nem alterar capa [na Biblioteca]...
    quero ir capeando todos os jogos de todas as abas".

    Devolve várias artes por jogo (`por_jogo`) porque o SteamGridDB
    costuma ter fan-art alternativa - útil quando a primeira não é a
    capa "oficial" que o usuário quer."""
    headers = {"Authorization": f"Bearer {api_key}", "User-Agent": _BROWSER_USER_AGENT}
    search_url = f"https://www.steamgriddb.com/api/v2/search/autocomplete/{urllib.parse.quote(termo)}"
    # O autocomplete do SteamGridDB chegou a levar ~60 s em 23/10; 15 s derrubava a busca toda.
    with urllib.request.urlopen(urllib.request.Request(search_url, headers=headers), timeout=45) as r:
        jogos = (json.loads(r.read()).get("data") or [])[:max_jogos]

    def grades(jogo):
        grids_url = f"https://www.steamgriddb.com/api/v2/grids/game/{jogo['id']}?dimensions=600x900"
        try:
            with urllib.request.urlopen(urllib.request.Request(grids_url, headers=headers), timeout=15) as r:
                return json.loads(r.read()).get("data") or []
        except (OSError, json.JSONDecodeError):
            return []

    # As grades em paralelo: o SteamGridDB chegou a levar 30 s por jogo (23/10), e em
    # sequência a busca passava de um minuto (o app Android desistia em 60 s).
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=max(1, len(jogos))) as pool:
        resultados = list(pool.map(grades, jogos))
    return [{"nome": jogo["name"], "url": grid["url"]}
            for jogo, grids in zip(jogos, resultados) for grid in grids[:por_jogo]]


def find_cover_steamgriddb(nome: str, api_key: str) -> str | None:
    """URL da melhor capa (grid 600x900, estilo "alternate" - o mesmo
    formato retrato que Steam/Heroic usam pra biblioteca) pro jogo
    `nome`, via SteamGridDB (steamgriddb.com/api/v2, chave gratuita em
    Preferences > API). Só devolve em MATCH EXATO (nome normalizado
    igual ao primeiro resultado da busca) - a API de busca não garante
    que o 1º resultado seja o jogo certo (ex: "Mario" pode devolver
    spin-off antes do principal), e mesmo cuidado do resto do projeto
    com fuzzy match vale aqui: melhor não achar capa nenhuma do que
    aplicar a de outro jogo sozinho. Devolve None sem levantar erro se
    não achar (sem jogo, sem grid, ou sem match exato)."""
    headers = {"Authorization": f"Bearer {api_key}", "User-Agent": _BROWSER_USER_AGENT}

    search_url = f"https://www.steamgriddb.com/api/v2/search/autocomplete/{urllib.parse.quote(nome)}"
    with urllib.request.urlopen(urllib.request.Request(search_url, headers=headers), timeout=15) as r:
        results = json.loads(r.read()).get("data") or []
    if not results:
        return None

    # Varre TODOS os resultados atrás de um match exato, não só o
    # primeiro (mudança 28/08: a busca da API não ordena por
    # relevância de forma confiável - "Portal" podia devolver "Portal
    # Knights" na frente e o jogo certo em 3º, e a versão antiga
    # desistia no 1º). Continua sendo match EXATO (nome normalizado
    # igual), só que agora considerando a lista inteira - o cuidado de
    # nunca aplicar capa de outro jogo sozinho fica intacto.
    # Segunda passada com `loose=True` (tira parênteses também) pega
    # coisas tipo "FINAL FANTASY VII (2013)" -> "Final Fantasy VII".
    for use_loose in (False, True):
        alvo = covers_mod.normalize(nome, loose=use_loose)
        for r in results:
            if covers_mod.normalize(r["name"], loose=use_loose) == alvo:
                grids_url = f"https://www.steamgriddb.com/api/v2/grids/game/{r['id']}?dimensions=600x900"
                with urllib.request.urlopen(urllib.request.Request(grids_url, headers=headers), timeout=15) as gr:
                    grids = json.loads(gr.read()).get("data") or []
                if grids:
                    return grids[0]["url"]
    return None


# Plataforma da Biblioteca -> código que o core/screenscraper.py
# entende (ver SYSTEM_MAP lá). Só o que tem equivalente de verdade -
# loja de PC (Steam/Epic/GOG/Amazon) não entra, o ScreenScraper é
# catálogo de console.
def _find_cover_screenscraper(nome: str, ss_code: str, cfg: dict) -> str | None:
    """URL da capa no ScreenScraper pro jogo `nome` dentro do sistema
    `ss_code`, ou None. Mesma regra de match EXATO das outras fontes
    (nome normalizado igual ao do resultado) - nunca aplica capa de
    outro jogo sozinho. Import local pra não criar dependência circular
    no topo do módulo (screenscraper importa covers, que é vizinho
    daqui). Devolve a `media_url` COM credencial embutida, que é o
    formato que o download entende - por isso nunca deve vazar pro
    cliente (ver docstring de core/screenscraper.py)."""
    from core import screenscraper as _ss
    try:
        resultados = _ss.search_game(ss_code, nome, cfg, limit=10)
    except (OSError, NotImplementedError, json.JSONDecodeError, KeyError):
        return None
    alvo = covers_mod.normalize(nome)
    for r in resultados:
        if covers_mod.normalize(r["name"]) == alvo:
            return r["media_url"]
    return None


# Selo da linha de relançamento que vem GRUDADO no título oficial do
# jogo na eShop. "ACA NEOGEO METAL SLUG" é o Metal Slug de Neo Geo
# publicado pela Hamster; "SEGA AGES Out Run" é o Out Run. O selo é do
# programa de relançamento, não do jogo.
_SELOS_DE_RELANCAMENTO = ("ACA NEOGEO ", "SEGA AGES ", "SEGA Ages ")


def gravar_png(data: bytes, dest: Path) -> bool:
    """Grava `data` em `dest` (sempre .png) garantindo que o CONTEÚDO
    seja PNG de verdade, não só a extensão.

    Achado em 29/08, depois de baixar 116 capas de coletânea decomposta:
    20 tinham bytes JPEG dentro de um arquivo .png. O bug já era
    conhecido do projeto - `core/launchbox.download_cover` converte por
    isso desde 02/08 ("o metadado da fonte não é garantia do conteúdo
    real") e existe até um `retrosync validate-covers` pra caçar o
    estrago - mas o caminho da Biblioteca nunca tinha recebido a
    correção, porque grava direto o que a URL devolve.

    Navegador tolera (fareja o conteúdo), mas RetroArch só exibe PNG de
    verdade e o `validate-covers` acusa - deixar os dois lados com a
    mesma regra é mais barato que lembrar da exceção depois.
    `convert` detecta o formato pelo conteúdo, então é idempotente e
    barato pra quem já veio PNG. Sem ImageMagick, grava o que veio (é
    melhor ter a capa do que não ter)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if data[:8].startswith(b"\x89PNG\r\n\x1a\n"):
        dest.write_bytes(data)
        return True

    tmp = dest.with_suffix(".origem.tmp")
    tmp.write_bytes(data)
    try:
        try:
            r = subprocess.run(["convert", str(tmp), str(dest)],
                               capture_output=True, text=True, timeout=30)
        except subprocess.TimeoutExpired:
            tmp.unlink(missing_ok=True)
            return False
        # O que prova a conversão é o CONTEÚDO ser PNG, não o tamanho.
        # (Copiei de início o `st_size > 1000` do launchbox e um teste
        # com imagem de cor sólida derrubou: lá a checagem é de
        # download vazio, aqui um PNG legítimo comprime pra 300 bytes.)
        convertido = (r.returncode == 0 and dest.exists()
                      and dest.read_bytes()[:8].startswith(b"\x89PNG\r\n\x1a\n"))
    except (OSError, subprocess.SubprocessError):
        convertido = False
    finally:
        tmp.unlink(missing_ok=True)

    if not convertido:
        dest.write_bytes(data)
    return True


def nomes_alternativos_de_capa(nome: str) -> list:
    """Outros nomes pelos quais o MESMO jogo pode estar catalogado nas
    fontes de capa. Só entra em ação depois que o nome de verdade não
    achou nada (ver fetch_covers) - nunca substitui a busca principal,
    porque as duas formas aparecem no acervo: "SEGA AGES Out Run" tem
    capa própria no SteamGridDB (a arte do relançamento) e "Out Run"
    sozinho não tem; já "ACA NEOGEO METAL SLUG" não tem e "Metal Slug"
    tem. Tentar só uma das duas perderia metade (conferido em 29/08 na
    API: 99 dos 108 ACA NEOGEO ficaram sem capa por causa do selo).

    Continua valendo a regra do projeto de nunca aplicar capa por
    aproximação: quem casa é o `find_cover_*`, sempre em match EXATO -
    aqui só se tira um prefixo conhecido e fixo, o que é uma reescrita
    do título, não um chute de semelhança."""
    alternativos = []
    for selo in _SELOS_DE_RELANCAMENTO:
        if nome.startswith(selo) and len(nome) > len(selo):
            alternativos.append(nome[len(selo):].strip())
    return alternativos


PLATAFORMA_SCREENSCRAPER = {
    "Nintendo Switch": "NSW",
    "Nintendo Switch 2": "NSW",   # ScreenScraper sem Switch 2 confirmado; capa de Switch é o mais próximo
    "PlayStation 4": "PS",     # ScreenScraper não separa PS4; PS1 é o mais próximo
    "PlayStation 3": "PS",
    "PlayStation 2": "PS2",
    "Nintendo 3DS": "3DS",
}


def fetch_covers(library: dict, capas_dir: Path, api_key: str, on_progress=None,
                 steam_appids: dict | None = None, cfg: dict | None = None) -> dict:
    """Busca capa pra todo jogo em library["games"] que ainda não tem
    `capa` - baixa em `capas_dir/<id>.png` e grava o caminho relativo
    (`capas/<id>.png`) no registro. `on_progress`, se passado, é
    chamado a cada jogo como on_progress(nome, status) - usado pela GUI
    pra progresso ao vivo, mesmo padrão de covers.process_system
    (opcional, não quebra quem chama sem isso).

    Três fontes, nessa ordem (28/08 - antes era só SteamGridDB):
    1. CDN oficial da Steam, quando o jogo está na biblioteca Steam do
       usuário (`steam_appids`, ver steam_appid_index) - é a mesma arte
       que o cliente da Steam mostra, sem depender de curadoria de
       terceiro, então vem primeiro por qualidade/confiabilidade.
    2. ScreenScraper, quando a plataforma do jogo tem equivalente lá
       (`PLATAFORMA_SCREENSCRAPER` + `cfg`) - curadoria melhor que o
       SteamGridDB, e cobre bem o que mais faltava: jogo de Switch.
    3. SteamGridDB (`api_key`), o mais genérico, pro que sobrou.
    Jogo oculto (`oculto`) é pulado - não faz sentido gastar rede com
    o que o usuário escondeu de propósito."""
    pending = [g for g in library["games"] if not g["capa"] and not g.get("oculto")]
    result = {"baixado": 0, "sem_match": 0, "erro": 0, "via_steam": 0, "via_ss": 0,
              "via_alias": 0, "aliases": []}
    steam_appids = steam_appids or {}

    for game in pending:
        url, via_steam, via_ss, alias_usado = None, False, False, None
        try:
            appid = steam_appids.get(covers_mod.normalize(game["nome"]))
            if appid:
                url = find_cover_steam_cdn(appid)
                via_steam = url is not None
            # O nome de verdade primeiro, sempre; só depois o título sem
            # o selo de relançamento (ver nomes_alternativos_de_capa).
            for i, nome in enumerate([game["nome"], *nomes_alternativos_de_capa(game["nome"])]):
                if url:
                    break
                if cfg:
                    ss_code = PLATAFORMA_SCREENSCRAPER.get(game["plataforma"])
                    if ss_code:
                        url = _find_cover_screenscraper(nome, ss_code, cfg)
                        via_ss = url is not None
                if not url:
                    url = find_cover_steamgriddb(nome, api_key)
                if url and i > 0:
                    alias_usado = nome
        except (OSError, json.JSONDecodeError, KeyError):
            result["erro"] += 1
            if on_progress:
                on_progress(game["nome"], "erro")
            continue

        if not url:
            result["sem_match"] += 1
            if on_progress:
                on_progress(game["nome"], "sem_match")
            continue

        capas_dir.mkdir(parents=True, exist_ok=True)
        dest = capas_dir / f"{game['id']}.png"
        req = urllib.request.Request(url, headers={"User-Agent": _BROWSER_USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                data = r.read()
        except OSError:
            result["erro"] += 1
            if on_progress:
                on_progress(game["nome"], "erro")
            continue
        if not gravar_png(data, dest):
            result["erro"] += 1
            if on_progress:
                on_progress(game["nome"], "erro")
            continue
        game["capa"] = f"capas/{game['id']}.png"
        result["baixado"] += 1
        if via_steam:
            result["via_steam"] += 1
        if via_ss:
            result["via_ss"] += 1
        if alias_usado:
            # Registrado nominalmente, não só contado: a capa veio de uma
            # busca por um título diferente do que está no registro, então
            # é o lote que mais merece uma conferida de olho.
            result["via_alias"] += 1
            result["aliases"].append((game["nome"], alias_usado))
        if on_progress:
            fonte = "steam" if via_steam else ("screenscraper" if via_ss else "steamgriddb")
            if alias_usado:
                fonte += f", buscado como {alias_usado!r}"
            on_progress(game["nome"], f"baixado ({fonte})")

    return result
