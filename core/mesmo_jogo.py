"""Mesmo jogo em mais de uma plataforma/loja (ex.: Celeste no Switch e na Steam): um card só (pedido do Victor, 28/11/2026).

Junta cards de posse com o mesmo nome em lojas diferentes. `tenho_em` (onde_roda.tenhos) sai das fontes do card resultante.
Progresso: nota = a maior, tempo somado, finalizado/platinado/iniciado = ou, data final = a mais recente, observações com a plataforma.
Os ids e nomes do card absorvido ficam como alias (`ids_antigos`, `nomes_alt`) para sync da Steam, favoritos e wishlists.
Casos claros vão sozinhos; os duvidosos só são listados."""
from __future__ import annotations

from core import onde_roda as orr


def _posse(g: dict) -> bool:
    return any(not f.startswith(("wishlist:", "rom:")) and orr.plataforma_da_fonte(f) for f in g.get("fontes") or [])


def _elegivel(g: dict) -> bool:
    return not g.get("oculto") and _posse(g) and not orr.eh_retro(g)


def _chave(g: dict) -> str:
    return orr._norm(g["nome"])


def _igdb(g: dict):
    return (g.get("pesquisa") or {}).get("igdb_id")


def _motivos_duvida(lista: list[dict]) -> list[str]:
    motivos = []
    fontes = [set(g["fontes"]) for g in lista]
    if any("switch" in a and "switch2" in b for a in fontes for b in fontes):
        motivos.append("Switch e Switch 2 (pode ser remake ou edição à parte)")
    if any(g.get("tipo_card") or g.get("edicoes") for g in lista):
        motivos.append("algum card já é coleção ou versão unificada")
    ids = {_igdb(g) for g in lista if _igdb(g)}
    if len(ids) > 1:
        motivos.append("ids do IGDB diferentes")
    if len({g["nome"] for g in lista}) > 1:
        motivos.append("nomes escritos de forma diferente")
    lojas = [tuple(sorted(orr.plataforma_da_fonte(f) or "" for f in g["fontes"] if not f.startswith(("wishlist:", "rom:")))) for g in lista]
    if len(set(lojas)) == 1 and len({tuple(sorted(f for f in g["fontes"] if not f.startswith(("wishlist:", "rom:")))) for g in lista}) == 1:
        motivos.append("mesma loja nos dois cards")
    return motivos


def grupos(library: dict) -> dict:
    """{"claros": [[card, ...]], "duvidosos": [{"cards": [...], "motivos": [...]}]}: só grupos com 2+ cards de posse."""
    por_nome: dict[str, list[dict]] = {}
    for g in library.get("games", []):
        if _elegivel(g):
            por_nome.setdefault(_chave(g), []).append(g)
    claros, duvidosos = [], []
    for lista in por_nome.values():
        if len(lista) < 2:
            continue
        motivos = _motivos_duvida(lista)
        (duvidosos.append({"cards": lista, "motivos": motivos}) if motivos else claros.append(lista))
    return {"claros": claros, "duvidosos": duvidosos}


def _segundos(t) -> int:
    if isinstance(t, (int, float)):
        return int(t)
    try:
        h, m, *s = [int(float(x)) for x in str(t).split(":")]
        return h * 3600 + m * 60 + (s[0] if s else 0)
    except (ValueError, TypeError):
        return 0


def _hms(seg: int) -> str:
    return f"{seg // 3600:02d}:{seg % 3600 // 60:02d}:{seg % 60:02d}"


def _completude(g: dict) -> int:
    return sum(1 for c in ("nota", "tempo", "capa", "sinopse", "genero", "desenvolvedora", "lancamento", "finalizado", "iniciado") if g.get(c) not in (None, "", False))


def fundir(library: dict, ids: list[str]) -> dict:
    """Funde os cards `ids` no que tiver mais dados; devolve o card que ficou."""
    cards = [next((g for g in library["games"] if g["id"] == i), None) for i in ids]
    if len(cards) < 2 or any(c is None for c in cards):
        raise ValueError("ids inválidos para fundir")
    cards.sort(key=lambda g: -_completude(g))
    base = cards[0]
    for outro in cards[1:]:
        notas = [n for n in (base.get("nota"), outro.get("nota")) if n not in (None, "")]
        tempo = _segundos(base.get("tempo")) + _segundos(outro.get("tempo"))
        data = max([d for d in (base.get("data_final"), outro.get("data_final")) if d] or [None]) if (base.get("data_final") or outro.get("data_final")) else None
        obs = [t for t in (base.get("observacoes"), f"[{outro.get('plataforma')}] {outro['observacoes']}" if outro.get("observacoes") else None) if t]
        antigos = [outro["id"], *(outro.get("ids_antigos") or [])]
        orr.juntar(library, base["id"], outro["id"])
        if notas:
            base["nota"] = max(notas)
        base["tempo"] = _hms(tempo) if tempo else base.get("tempo")
        base["data_final"] = data
        base["observacoes"] = "\n".join(obs) or None
        alias = base.setdefault("ids_antigos", [])
        alias.extend(i for i in antigos if i not in alias)
    return base


def resumo(g: dict) -> dict:
    return {"id": g["id"], "nome": g["nome"], "plataforma": g.get("plataforma"), "fontes": g.get("fontes"), "nota": g.get("nota"),
            "tempo": g.get("tempo"), "finalizado": bool(g.get("finalizado"))}


def previa(library: dict) -> dict:
    g = grupos(library)
    return {"claros": [[resumo(c) for c in lista] for lista in g["claros"]],
            "duvidosos": [{"cards": [resumo(c) for c in d["cards"]], "motivos": d["motivos"]} for d in g["duvidosos"]]}


def aplicar_claros(library: dict) -> list[dict]:
    """Funde só os casos claros; devolve [{ficou, absorveu: [ids]}]."""
    feitos = []
    for lista in grupos(library)["claros"]:
        ids = [c["id"] for c in lista]
        base = fundir(library, ids)
        feitos.append({"ficou": base["id"], "nome": base["nome"], "absorveu": [i for i in ids if i != base["id"]]})
    return feitos


def texto(p: dict) -> str:
    def linha(c):
        return f"    - {c['nome']} [{c['plataforma']}] fontes={','.join(c['fontes'] or [])}" + (f" nota={c['nota']}" if c["nota"] is not None else "") + (f" tempo={c['tempo']}" if c["tempo"] else "") + (" finalizado" if c["finalizado"] else "")
    out = ["PyRetro - mesmo jogo em várias plataformas", "",
           f"CLAROS ({len(p['claros'])}): viram um card só com 'Tenho: …'; nota = a maior, tempo somado, ids antigos como alias.", ""]
    for lista in p["claros"]:
        out += [f"  {lista[0]['nome']}"] + [linha(c) for c in lista]
    out += ["", f"DUVIDOSOS ({len(p['duvidosos'])}): não mexo; diga quais juntar.", ""]
    for d in p["duvidosos"]:
        out += [f"  {d['cards'][0]['nome']}  -> {'; '.join(d['motivos'])}"] + [linha(c) for c in d["cards"]]
    return "\n".join(out) + "\n"
