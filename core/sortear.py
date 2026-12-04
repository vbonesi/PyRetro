"""
Sorteio aleatório de jogos da coleção - junta sistemas leves (sempre
locais, roms_root/<CODE>/ já sincronizado via Google Drive) e pesados
(PS/PS2/GameCube/Wii/PSP/3DS, ver core/heavy_roms.py) num pool só.

Sistema pesado é o complicado: boa parte só existe no Google Drive,
nunca foi baixada pro PC, então sortear "de verdade" entre eles pede o
catálogo completo da nuvem, não só roms_root local. Mas listar isso ao
vivo via rclone (heavy_roms.list_drive_items) pode levar até ~90s POR
SISTEMA (ver docstring de lá) - inviável rodar em toda chamada de
sortear, ainda mais pra "sortear de tudo" (6 sistemas pesados = minutos
de espera). Por isso o catálogo fica cacheado em
cache/heavy_catalog.json, atualizado sob demanda por
`retrosync heavy-catalog --apply`, e o sortear só lê esse arquivo -
funciona offline, só fica desatualizado se algo mudar no Drive depois
do último refresh (aceitável pra esse caso de uso).
"""
import json
import random
from pathlib import Path

from core import heavy_roms as heavy_mod
from core import playlist as playlist_mod


def refresh_heavy_catalog(cfg: dict) -> dict:
    """{codigo: [{"name","size","is_dir"}]} de tudo que existe no Drive
    pra cada sistema pesado, filtrado pelas extensões configuradas -
    mesmo critério de heavy_roms.list_local (pasta inteira sempre conta
    como um item, arquivo solto só se a extensão bater). Guarda o item
    inteiro (não só o nome) pra GUI poder mostrar tamanho sem precisar
    de outra chamada ao Drive - achado 27/08: só nome perdia o tamanho
    de tudo que ainda não foi baixado pro PC."""
    heavy = heavy_mod.downloadable_systems(cfg)  # pesados e leves: tudo que dá para baixar do Drive
    catalog = {}
    for code, sysinfo in heavy.items():
        exts_lower = {e.lower().lstrip(".") for e in sysinfo.get("exts", [])}
        items = heavy_mod.list_drive_items(code, cfg)
        catalog[code] = sorted(
            (i for i in items if i["is_dir"] or Path(i["name"]).suffix.lower().lstrip(".") in exts_lower),
            key=lambda i: i["name"],
        )
    return catalog


def load_heavy_catalog(cache_path: Path) -> dict:
    if not cache_path.exists():
        return {}
    return json.loads(cache_path.read_text()).get("systems", {})


def save_heavy_catalog(cache_path: Path, catalog: dict) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps({"systems": catalog}, indent=1, ensure_ascii=False))


GRUPOS = {"leve", "pesado", "biblioteca"}

# Quatro grupos do Sortear (plano de 27/11/2026): o Drive só guarda retrô; o resto vira card "onde jogar".
RETRO_CODES = frozenset({"FC", "SFC", "MD", "SMS", "GG", "GB", "GBC", "GBA", "N64", "PCE", "PCECD", "ARCADE"})
MOBILE = frozenset({"Mobile", "Android"})   # 03/12/2026: Android e iOS viraram uma plataforma só
GRUPOS_ONDE_JOGAR = ("retro", "geracoes", "quero", "tenho", "celular", "todos")
# "Entre gerações": os sistemas que não são retrô nem moderno (pedido do Victor, 28/11/2026).
SISTEMAS_ENTRE_GERACOES = frozenset({"PS", "PS2", "PSP", "NDS", "3DS", "NGC", "WII"})
_PLATAFORMAS_QUERO = ("switch", "ps4")        # "quero jogar" que existe no Switch ou no PS4
_PLATAFORMAS_TENHO = ("ps4", "xbox", "pc")    # "já tenho" no PS4, Xbox ou PC


def _pool_retro(cfg: dict, roms_root: Path, catalog: dict) -> list:
    pool = []
    for c, info in cfg["systems"].items():
        if c in RETRO_CODES:
            pool += [(c, n, "leve") for n in _light_names(c, roms_root, info, catalog)]
    for c in heavy_mod.load_heavy_systems(cfg):
        if c in RETRO_CODES:
            pool += [(c, item["name"], "pesado") for item in catalog.get(c, [])]
    return pool


def _pool_celular(cfg: dict, catalog: dict, library: dict) -> list:
    """S1 (28/11/2026): só o que baixa ou abre no celular: ROM retrô que está no Drive (sistemas leves e pesados; entradas de coleção
    com ROM retrô entram pela própria ROM) e jogo de celular (cards de plataforma "Mobile", ou "Android" antigo, com posse). Nunca PS1…Wii nem console moderno."""
    pool = []
    for c in cfg["systems"]:
        if c in RETRO_CODES:
            pool += [(c, item["name"], "leve") for item in catalog.get(c, []) if not item.get("is_dir")]
    for c in heavy_mod.load_heavy_systems(cfg):
        if c in RETRO_CODES:
            pool += [(c, item["name"], "pesado") for item in catalog.get(c, [])]
    for g in library["games"]:
        fontes = g.get("fontes") or []
        if g.get("oculto") or g.get("plataforma") not in MOBILE or not fontes or all(f.startswith("wishlist:") for f in fontes):
            continue
        pool.append((g["id"], g["nome"], "biblioteca"))
    return pool


def _pool_geracoes(library: dict) -> list:
    """[(id, nome, "biblioteca")] dos cards de PS1, PS2, PSP, DS, 3DS, GameCube e Wii. Um card pode estar também em
    "quero" (ex.: um PS2 que existe no PS4)."""
    return [(g["id"], g["nome"], "biblioteca") for g in library["games"]
            if not g.get("oculto") and any(f.startswith("rom:") and f[4:] in SISTEMAS_ENTRE_GERACOES for f in g.get("fontes", []))]


def _pool_onde_jogar(library: dict, modo: str) -> list:
    """[(id, nome, "biblioteca")] dos cards fora do retrô: "quero" (existe no Switch ou PS4) ou "tenho" (PS4, Xbox, PC)."""
    from core import onde_roda as onde_roda_mod

    pool = []
    for g in library["games"]:
        if g.get("oculto") or onde_roda_mod.eh_retro(g):
            continue
        jogar = onde_roda_mod.estado(g)
        if modo == "quero":
            ok = jogar["estado"] == "quero" and any(p in onde_roda_mod.existentes(g) for p in _PLATAFORMAS_QUERO)
        else:
            ok = jogar["estado"] == "tenho" and jogar["plataforma"] in _PLATAFORMAS_TENHO
        if ok:
            pool.append((g["id"], g["nome"], "biblioteca"))
    return pool

# Sub-grupos da Biblioteca (11/09, pedido do usuário: "colocar em
# sistemas específicos a biblioteca também, com o nintendo switch, PS4
# e Xbox's, e o resto como PC") - console primeiro, loja de PC cai tudo
# junto em "pc" (Steam/GOG/Epic/Amazon/etc, e os poucos Android/iOS
# também, não vale abrir grupo próprio pra 10 jogos). "PS4" do pedido
# generalizado pra "playstation" porque a coleção real mistura PSN
# (rótulo genérico, sem geração), PlayStation 3 e PlayStation 4 - 39
# jogos ao todo, pouco pra valer separar por geração.
BIBLIOTECA_SUBGRUPOS = {
    "Nintendo Switch": "switch", "Nintendo Switch 2": "switch",
    "Xbox": "xbox", "Xbox One": "xbox", "Xbox Series S": "xbox", "Xbox 360": "xbox",
    "PSN": "playstation", "PlayStation 4": "playstation", "PlayStation 3": "playstation",
}


def _grupo_biblioteca_da_plataforma(plataforma: str) -> str:
    return BIBLIOTECA_SUBGRUPOS.get(plataforma, "pc")


def _pool_biblioteca(library: dict, rom_names_by_code: dict, subgrupo: str | None = None) -> list:
    """[(id, nome, "biblioteca")] - só jogo que não "mora" numa ROM
    (mesma exclusão de is_rom_backed do gui/server.py, reimplementada
    aqui pra não criar dependência circular com o servidor) e não
    oculto, senão sortear traria de volta um jogo que o usuário
    escondeu de propósito. `subgrupo` ("switch"/"xbox"/"playstation"/
    "pc"), se passado, filtra também pela plataforma (ver
    BIBLIOTECA_SUBGRUPOS)."""
    from core import library as library_mod

    pool = []
    for g in library["games"]:
        if g.get("oculto"):
            continue
        if g["fontes"] and all(f.startswith("wishlist:") for f in g["fontes"]):
            continue
        code = library_mod.rom_code_for_plataforma(g["plataforma"])
        if code and library_mod.covers_mod.normalize(g["nome"]) in rom_names_by_code.get(code, set()):
            continue
        if subgrupo and _grupo_biblioteca_da_plataforma(g["plataforma"]) != subgrupo:
            continue
        pool.append((g['id'], g["nome"], "biblioteca"))
    return pool


def _light_names(code: str, roms_root: Path, info: dict, catalog: dict) -> list:
    """Nomes sorteáveis de um sistema leve: o que está no PC mais o que está no Drive (baixável)."""
    names = set(playlist_mod.list_local_names(code, roms_root, info["exts"]))
    names.update(item["name"] for item in catalog.get(code, []) if not item["is_dir"])
    return sorted(names)


def build_pool(cfg: dict, roms_root: Path, catalog: dict, system: str | None,
               library: dict | None = None, rom_names_by_code: dict | None = None,
               rom_index: dict | None = None, genero: str | None = None) -> list:
    """[(codigo, nome, "leve"|"pesado"|"biblioteca")]. Sem `system`,
    junta leve (local, ao vivo) + pesado (catálogo cacheado) + Biblioteca
    (se `library` foi passada) - cada JOGO com peso igual, não cada
    sistema, então um sistema com mais jogos tem mais chance de
    propósito (reflete o tamanho real da coleção em vez de dar o mesmo
    peso pra FC com 200 jogos e N64 com 20).

    `system` também aceita os 3 GRUPOS ("leve"/"pesado"/"biblioteca",
    28/08→31/08: pedido do usuário depois de notar que só dava pra
    sortear sistema por sistema, "permitir sorteio por grupos") - sorteia
    só dentro daquele grupo, mesmo peso por jogo de sempre.

    `genero` (11/09, pedido do usuário: "no sorteio de jogo, permitir
    combo de grupo/plataforma e gênero") filtra o pool no final, depois
    de montado - precisa de `rom_index` (core.library.index_by_rom_name)
    pra achar o gênero de ROM leve/pesada (só tem se a ROM já tiver
    registro na Biblioteca; sem registro, fica de fora do sorteio com
    filtro de gênero ativo, mesmo critério de "sem dado = fica de fora"
    usado no preenchimento de gênero).

    Levanta ValueError(codigo) se `system` não bater com nenhum sistema
    OU grupo conhecido."""
    light = cfg["systems"]
    heavy = heavy_mod.load_heavy_systems(cfg)

    if system:
        code = system.upper()
        chave = system.lower()
        if chave in GRUPOS_ONDE_JOGAR:
            lib = library if library is not None else {"games": []}
            pool = []
            if chave in ("retro", "todos"):
                pool += _pool_retro(cfg, roms_root, catalog)
            if chave in ("geracoes", "todos"):
                pool += _pool_geracoes(lib)
            if chave in ("quero", "todos"):
                pool += _pool_onde_jogar(lib, "quero")
            if chave in ("tenho", "todos"):
                pool += _pool_onde_jogar(lib, "tenho")
            if chave == "celular":
                pool += _pool_celular(cfg, catalog, lib)
        elif chave.startswith("biblioteca:"):
            subgrupo = chave.split(":", 1)[1]
            pool = _pool_biblioteca(library, rom_names_by_code or {}, subgrupo) if library is not None else []
        elif chave in GRUPOS:
            if chave == "biblioteca":
                pool = _pool_biblioteca(library, rom_names_by_code or {}) if library is not None else []
            else:
                pool = []
                fontes = light if chave == "leve" else heavy
                for c, info in fontes.items():
                    if chave == "leve":
                        pool += [(c, n, "leve") for n in _light_names(c, roms_root, info, catalog)]
                    else:
                        pool += [(c, item["name"], "pesado") for item in catalog.get(c, [])]
        elif code in light:
            names = _light_names(code, roms_root, light[code], catalog)
            pool = [(code, n, "leve") for n in names]
        elif code in heavy:
            pool = [(code, item["name"], "pesado") for item in catalog.get(code, [])]
        else:
            raise ValueError(code)
    else:
        pool = []
        for code, info in light.items():
            pool += [(code, n, "leve") for n in _light_names(code, roms_root, info, catalog)]
        for code in heavy:
            pool += [(code, item["name"], "pesado") for item in catalog.get(code, [])]
        if library is not None:
            pool += _pool_biblioteca(library, rom_names_by_code or {})

    if genero:
        pool = _filtrar_por_genero(pool, genero, library, rom_index)
    return pool


def _filtrar_por_genero(pool: list, genero: str, library: dict | None, rom_index: dict | None) -> list:
    from core import library as library_mod

    biblioteca_por_id = {g['id']: g for g in library['games']} if library else {}
    biblioteca_por_nome = {g["nome"]: g for g in library["games"]} if library else {}
    out = []
    for code, nome, kind in pool:
        if kind == "biblioteca":
            g = biblioteca_por_id.get(code) if code else biblioteca_por_nome.get(nome)
        else:
            # nome aqui é o de ARQUIVO (com extensão, ver
            # list_local_names/catalog) - find_for_rom casa pelo nome
            # gravado no registro (sem extensão), então precisa do
            # stem primeiro, mesmo critério já usado pra exibir
            # iniciado/finalizado/gênero na galeria de ROM (ver
            # `label = Path(f).stem` em gui/server.py).
            g = library_mod.find_for_rom(rom_index, Path(nome).stem, code) if rom_index else None
        if g and g.get("genero") == genero:
            out.append((code, nome, kind))
    return out


def generos_disponiveis(library: dict) -> list[str]:
    """Lista ordenada de gêneros distintos já usados na Biblioteca -
    popula o <select> de gênero do sorteio."""
    return sorted({g["genero"] for g in library["games"] if g.get("genero")})


def draw(pool: list) -> tuple:
    return random.choice(pool)
