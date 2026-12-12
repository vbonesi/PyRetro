"""F2b (plano de 27/11/2026): várias edições do mesmo jogo viram um card só.

Duas formas, decididas pelo Victor:
- **Versão** (remaster, remake, port de um jogo só): fica o card da edição mais moderna, que mostra as antigas
  em `edicoes`; o progresso (nota, finalizado, tempo, observações) migra para ele.
- **Coleção** (Castlevania Requiem, Mega Man X Legacy Collection 2): fica o card da coleção, com `edicoes` listando
  cada jogo de dentro (nome e plataforma originais). Entrada que é ROM retrô guarda a fonte `rom:` e segue jogável.

Nada se perde: o registro completo de cada card absorvido fica em `edicoes[i]["registro"]` e os IDs antigos em
`ids_antigos` (alias). Este módulo só calcula e aplica em memória; quem chama grava (hoje, "Adicionar jogo")."""
from __future__ import annotations
import copy
from core import fusao
from core import onde_roda as orr
from core import onde_igdb as ig
from core import plataformas as pl

CAMPOS_PROGRESSO = ("nota", "finalizado", "platinado", "iniciado", "tempo", "observacoes", "data_final", "savestate", "fontes")
# Rótulos de plataforma do IGDB para mostrar a plataforma original de um jogo dentro de uma coleção.
_ROT = {7: "PS1", 8: "PS2", 9: "PS3", 38: "PSP", 46: "PS Vita", 48: "PS4", 167: "PS5", 20: "DS", 37: "3DS", 21: "GameCube",
        5: "Wii", 41: "Wii U", 130: "Switch", 508: "Switch 2", 4: "N64", 19: "SNES", 18: "NES", 24: "GBA", 33: "Game Boy",
        22: "Game Boy Color", 29: "Mega Drive", 32: "Saturn", 23: "Dreamcast", 86: "PC Engine", 150: "PC Engine CD",
        6: "PC", 12: "Xbox 360", 11: "Xbox", 49: "Xbox One", 169: "Xbox Series X|S", 34: "Android", 39: "iOS", 55: "Windows Phone", 3: "Linux", 14: "Mac",
        52: "Arcade", 64: "Master System", 35: "Game Gear", 27: "Mega CD", 13: "DOS", 15: "C64", 16: "Amiga", 25: "Amstrad CPC",
        26: "ZX Spectrum", 63: "Atari ST", 51: "Famicom Disk System", 58: "Super Famicom", 99: "Famicom", 78: "Sega CD", 30: "32X",
        50: "3DO", 59: "Atari 2600", 53: "MSX2", 73: "BlackBerry", 132: "Fire TV"}
# Ano de lançamento do aparelho: só desempata quando o IGDB não dá a data por plataforma.
_ERA = {13: 1981, 15: 1982, 26: 1982, 25: 1984, 16: 1985, 63: 1985, 18: 1983, 99: 1983, 51: 1986, 64: 1985, 29: 1988, 33: 1989,
        86: 1987, 150: 1988, 19: 1990, 58: 1990, 35: 1990, 78: 1991, 30: 1994, 7: 1994, 32: 1994, 50: 1993, 4: 1996, 6: 1996,
        14: 1998, 22: 1998, 23: 1998, 8: 2000, 3: 2000, 24: 2001, 21: 2001, 11: 2001, 20: 2004, 38: 2004, 12: 2005, 9: 2006,
        5: 2006, 34: 2008, 39: 2008, 73: 2008, 37: 2011, 46: 2011, 41: 2012, 48: 2013, 49: 2013, 132: 2014, 130: 2017,
        169: 2020, 167: 2020, 508: 2025, 52: 1975}
_MODERNOS_CARD = {"Nintendo Switch", "Nintendo Switch 2", "PlayStation 4", "Xbox One", "Xbox Series S", "Steam", "GOG", "Epic Games Store",
                  "Switch", "Switch 2", "PS4", "Xbox Series", "PC"}


def plataforma_original(jogo_igdb: dict | None) -> str | None:
    """Rótulo da plataforma de LANÇAMENTO de um jogo do IGDB: a de `release_dates` mais antiga; sem isso, a mais antiga
    pela era do aparelho. Se o jogo traz `origens` (os jogos dos quais ele é remake/remaster/port), valem as deles também.
    Plataformas sem rótulo conhecido são ignoradas (nunca devolve '#123' se houver outra)."""
    jogo_igdb = jogo_igdb or {}
    todos = [jogo_igdb, *(jogo_igdb.get("origens") or [])]
    datas = [(rd["date"], _ERA.get(rd["platform"], 9999), rd["platform"]) for j in todos for rd in j.get("release_dates") or []
             if isinstance(rd, dict) and rd.get("date") and rd.get("platform") in _ROT]
    if datas:
        return _ROT[min(datas)[2]]
    conhecidas = [i for j in todos for i in j.get("platforms") or [] if i in _ROT]
    if conhecidas:
        return _ROT[min(conhecidas, key=lambda i: _ERA.get(i, 9999))]
    return None


def rotulo_card(card: dict, jogo_igdb: dict | None = None) -> str | None:
    """Plataforma curta de um card antigo; se for versão moderna de jogo antigo (sem ROM), vale a original do IGDB."""
    rom = next((f[4:] for f in card.get("fontes", []) if f.startswith("rom:")), None)
    plat = card.get("plataforma")
    proprio = (pl.ROTULO.get(rom) or pl.ROTULO_MODERNO.get(plat) or pl.ROTULO.get(pl.codigo(plat) or "")
               or plat)
    orig = plataforma_original(jogo_igdb)
    if orig and not rom and card.get("plataforma") in _MODERNOS_CARD:
        return orig
    return proprio


def progresso(g: dict) -> dict:
    """Só o que tem valor: é o que migra para o card que fica."""
    return {c: g[c] for c in CAMPOS_PROGRESSO if g.get(c) not in (None, "", False, 0)}


def _chave_jogo(nome: str) -> str:
    """Nome sem 'Super'/'The' na frente: 'Mario Sunshine' = 'Super Mario Sunshine'."""
    n = ig.norm(nome)
    for pre in ("super ", "the "):
        if n.startswith(pre):
            n = n[len(pre):]
    return n


def _idade(rotulo: str | None) -> int:
    for i, r in _ROT.items():
        if r == rotulo:
            return _ERA.get(i, 9999)
    return 9999


def sem_repetidos(entradas: list[dict], marcar: bool = True) -> list[dict]:
    """O mesmo jogo de dentro de uma coleção pode vir de um card antigo e do IGDB (ou de dois cards). Fica uma linha:
    a de card (se houver) e, entre elas, a de plataforma mais antiga. Linha sem card repetida some; linha de card repetida
    segue guardada (tem o registro do card) mas com `repetido: true`, para a tela escondê-la."""
    grupos: dict[str, list[dict]] = {}
    for e in entradas:
        grupos.setdefault(_chave_jogo(e.get("nome") or ""), []).append(e)
    sair = set()
    for chave, itens in grupos.items():
        if not chave or len(itens) < 2:
            continue
        itens = sorted(itens, key=lambda e: (e.get("id") is None, 0 if e.get("rom") else 1, _idade(e.get("plataforma"))))
        for e in itens[1:]:
            if e.get("id") is None:
                sair.add(id(e))
            elif marcar:
                e["repetido"] = True
    return [e for e in entradas if id(e) not in sair]


# --- aplicação em memória -------------------------------------------------------------------------------
def resolver_id(library: dict, gid: str) -> str:
    """Segue o alias de um ID antigo até o card que o absorveu."""
    for g in library["games"]:
        if gid == g["id"] or gid in g.get("ids_antigos", []):
            return g["id"]
    return gid


def _entrada(g: dict, tipo: str) -> dict:
    return {"id": g["id"], "nome": g["nome"], "plataforma": rotulo_card(g) if tipo == "item" else g.get("plataforma"), "tipo": tipo,
            "fontes": list(g.get("fontes", [])), "rom": next((f for f in g.get("fontes", []) if f.startswith("rom:")), None),
            "progresso": progresso(g), "registro": copy.deepcopy(g)}


def unificar(library: dict, fica_id: str, entram_ids: list[str], tipo: str = "versao", extras: list[dict] | None = None) -> dict:
    """Absorve os cards `entram_ids` em `fica_id`. `extras` = entradas de coleção sem card próprio
    ({"nome","plataforma"}). Em memória; quem chama decide gravar."""
    if tipo not in ("versao", "colecao"):
        raise ValueError("tipo deve ser versao ou colecao")
    jogos = library["games"]
    fica = next((g for g in jogos if g["id"] == fica_id), None)
    if fica is None or fica_id in entram_ids:
        raise ValueError("card que fica inválido")
    absorvidos = []
    for i in entram_ids:
        g = next((x for x in jogos if x["id"] == i), None)
        if g is None:
            raise ValueError(f"card desconhecido: {i}")
        absorvidos.append(g)
    ed = fica.setdefault("edicoes", [])
    if not ed and tipo == "versao":
        ed.append({**_entrada(fica, "atual"), "registro": None})
    for g in absorvidos:
        ed.append(_entrada(g, "item" if tipo == "colecao" else "edicao"))
        if tipo != "colecao":  # coleção: o progresso fica na entrada correspondente (core/colecao.py), não no card
            fusao.somar_progresso(fica, g, nota="fica")
        alt = fica.setdefault("nomes_alt", [])
        for n in [g["nome"], *g.get("nomes_alt", [])]:
            if n != fica["nome"] and n not in alt:
                alt.append(n)
        fusao.herdar(fica, g, item=tipo == "colecao")  # sessões, favorito, "joguei em", IDs antigos (e port, se versão)
        fusao.herdar_fontes(fica, g)
        jogos.remove(g)
    for x in extras or []:
        ed.append({"id": None, "nome": x["nome"], "plataforma": x.get("plataforma"), "tipo": "item", "fontes": [],
                   "rom": None, "progresso": {}, "registro": None})
    fica["tipo_card"] = tipo
    if tipo == "colecao":
        itens = [e for e in ed if e.get("tipo") == "item"]
        mantidos = sem_repetidos(itens)
        ids_m = {id(e) for e in mantidos}
        fica["edicoes"] = [e for e in ed if e.get("tipo") != "item" or id(e) in ids_m]
    orr.aplicar_regra(fica)
    return fica




def separar(library: dict, col_id: str, entrada_id: str) -> dict:
    """Desfaz a absorção de um jogo por uma coleção (pedido do Victor em 12/12/2026: ROMs que não fazem parte dela).

    O card volta a partir de `registro`, com o progresso que a entrada ganhou depois (core/colecao.py); a entrada sai e
    o ID dele deixa de ser alias da coleção e as sessões dele saem dela. Favorito, "joguei em" e posse de loja que a
    absorção copiou para a coleção ficam nela: podem ser dela também. Em memória; quem chama grava. Devolve o card recriado."""
    from core import colecao as colecao_mod
    jogos = library["games"]
    col = next((g for g in jogos if g["id"] == col_id), None)
    if col is None or col.get("tipo_card") != "colecao":
        raise ValueError("o card não é uma coleção")
    e = next((x for x in col.get("edicoes") or [] if x.get("tipo") == "item" and x.get("id") == entrada_id), None)
    if e is None:
        raise ValueError("a coleção não tem esse jogo")
    if not e.get("registro"):
        raise ValueError(f"{e.get('nome')} não tem card guardado para voltar (entrada só de nome)")
    if any(g["id"] == entrada_id for g in jogos):
        raise ValueError(f"já existe um card com o ID {entrada_id}")
    card = copy.deepcopy(e["registro"])
    card["id"] = entrada_id
    prog = e.get("progresso") or {}
    for c in colecao_mod.CAMPOS:
        if c in prog:
            card[c] = prog[c]
        elif card.get(c) not in (None, "", False, 0):
            card[c] = False if c in colecao_mod._BOOL else None
    col["edicoes"].remove(e)
    sair = {entrada_id, *(card.get("ids_antigos") or [])}
    col["ids_antigos"] = [i for i in col.get("ids_antigos") or [] if i not in sair]
    if not col["ids_antigos"]:
        col.pop("ids_antigos")
    # Sessões são eventos únicos: as que vieram do card voltam só para ele (nos dois, o tempo contaria em dobro).
    if col.get("_play_sessions") and card.get("_play_sessions"):
        for evento in card["_play_sessions"]:
            col["_play_sessions"].pop(evento, None)
        if not col["_play_sessions"]:
            col.pop("_play_sessions")
    ficam = {x.get("nome") for x in col["edicoes"] if x.get("tipo") == "item"}
    nomes = {card["nome"], *(card.get("nomes_alt") or [])} - ficam
    if col.get("nomes_alt"):
        col["nomes_alt"] = [n for n in col["nomes_alt"] if n not in nomes]
    jogos.append(card)
    orr.aplicar_regra(card)
    orr.aplicar_regra(col)
    return card
