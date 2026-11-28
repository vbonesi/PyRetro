"""Mesmo jogo em mais de uma plataforma/loja (ex.: Celeste no Switch e na Steam): um card só (pedido do Victor, 28/11/2026).

Junta cards de posse com o mesmo nome em lojas diferentes. `tenho_em` (onde_roda.tenhos) sai das fontes do card resultante.
Progresso: nota = a maior, tempo somado, finalizado/platinado/iniciado = ou, data final = a mais recente, observações com a plataforma.
Os ids e nomes do card absorvido ficam como alias (`ids_antigos`, `nomes_alt`) para sync da Steam, favoritos e wishlists.
Casos claros vão sozinhos; os duvidosos só são listados."""
from __future__ import annotations

import re
import unicodedata

from core import onde_roda as orr


_SUFIXOS = re.compile(r"\b(complete|game of the year|goty|definitive|enhanced|premium|deluxe|ultimate|standard|special|gold|legacy|"
                      r"remastered|remaster|wild hunt|director s cut|edition|the)\b")


def chave_forte(nome: str) -> str:
    """Nome sem acento, ™/®, pontuação e sufixos de edição: 'The Witcher 3: Wild Hunt — Remastered' -> 'witcher 3'."""
    s = unicodedata.normalize("NFD", nome or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[™®©]", " ", s)
    s = re.sub(r"\bgta\b", "grand theft auto", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", _SUFIXOS.sub(" ", s)).strip()


def _posse_fontes(g: dict) -> list[str]:
    return [f for f in g.get("fontes") or [] if not f.startswith(("wishlist:", "rom:")) and orr.plataforma_da_fonte(f)]


def _desejo_fontes(g: dict) -> list[str]:
    return [f for f in g.get("fontes") or [] if f.startswith("wishlist:")]


def _elegivel(g: dict) -> bool:
    return not g.get("oculto") and not orr.eh_retro(g) and bool(_posse_fontes(g) or _desejo_fontes(g) or g.get("joguei_em"))


def _igdb(g: dict):
    return (g.get("pesquisa") or {}).get("igdb_id")


def _tem_progresso(g: dict) -> bool:
    return bool(g.get("iniciado") or g.get("finalizado") or g.get("nota") not in (None, "") or g.get("tempo"))


def situacoes(g: dict) -> list[dict]:
    """Situação do card em cada plataforma: tenho (posse), quero (wishlist) ou joguei (empréstimo/assinatura/demo)."""
    out = [{"estado": "tenho", "rotulo": t["rotulo"], "plataforma": t["plataforma"], "loja": t["loja"]} for t in orr.tenhos(g)]
    posse = {(o["plataforma"], o["loja"]) for o in out}
    for f in _desejo_fontes(g):
        plat = orr.plataforma_da_fonte(f)
        if plat and (plat, None) not in posse:
            out.append({"estado": "quero", "rotulo": orr.ROTULOS[plat], "plataforma": plat, "loja": None})
    for e in orr.joguei_em(g):
        out.append({"estado": "joguei", "rotulo": orr.rotulo_joguei(e), "plataforma": e["plataforma"], "loja": e.get("loja"), "via": e.get("via")})
    return out


def _componentes(cards: list[dict]) -> list[tuple[list[dict], list[str]]]:
    """Agrupa por id do IGDB ou nome forte; devolve (cards, motivos de por que casaram)."""
    pai = list(range(len(cards)))

    def raiz(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i
    elos: dict = {}
    motivos: dict[tuple, str] = {}
    for i, g in enumerate(cards):
        for chave, rot in ((("id", _igdb(g)), f"id {_igdb(g)} no IGDB"), (("nome", chave_forte(g["nome"])), None)):
            if chave[1] in (None, ""):
                continue
            if chave in elos:
                pai[raiz(i)] = raiz(elos[chave])
            else:
                elos[chave] = i
    grupos: dict[int, list[int]] = {}
    for i in range(len(cards)):
        grupos.setdefault(raiz(i), []).append(i)
    out = []
    for idx in grupos.values():
        if len(idx) < 2:
            continue
        lista = [cards[i] for i in idx]
        mot = []
        ids = {_igdb(g) for g in lista if _igdb(g)}
        if len(ids) == 1 and sum(1 for g in lista if _igdb(g)) > 1:
            mot.append(f"mesmo id do IGDB ({next(iter(ids))})")
        nomes = {g["nome"] for g in lista}
        if len(nomes) == 1:
            mot.append("mesmo nome")
        else:
            mot.append(f"nomes diferem só por edição/pontuação (\"{chave_forte(lista[0]['nome'])}\")")
        out.append((lista, mot))
    return out


def _incertos(lista: list[dict]) -> list[str]:
    """Cards cuja posse pode ter sido assinatura ou empréstimo: [?] para o Victor decidir."""
    msgs = []
    com_posse = [g for g in lista if _posse_fontes(g)]
    for g in lista:
        so_desejo = not _posse_fontes(g) and _desejo_fontes(g)
        if so_desejo and _tem_progresso(g):
            msgs.append(f"[?] '{g['nome']}' [{g.get('plataforma')}] tem progresso mas só está na lista de desejos: joguei por empréstimo/assinatura?")
        for t in orr.tenhos(g):
            if t["plataforma"] in ("xbox", "ps4", "switch") and _tem_progresso(g) and any(o is not g for o in com_posse):
                msgs.append(f"[?] '{g['nome']}' [{g.get('plataforma')}] tem progresso e posse no {t['rotulo']}, mas há outra loja: compra ou assinatura?")
                break
    return msgs


def _motivos_duvida(lista: list[dict]) -> list[str]:
    motivos = []
    fontes = [set(g["fontes"]) for g in lista]
    if any(("switch" in a or "wishlist:switch" in a) and ("switch2" in b or "wishlist:switch2" in b) for a in fontes for b in fontes):
        motivos.append("Switch e Switch 2 (pode ser remake ou edição à parte)")
    if any(g.get("tipo_card") or g.get("edicoes") for g in lista):
        motivos.append("algum card já é coleção ou versão unificada")
    ids = {_igdb(g) for g in lista if _igdb(g)}
    if len(ids) > 1:
        motivos.append("ids do IGDB diferentes")
    motivos += _incertos(lista)
    return motivos


def grupos(library: dict) -> dict:
    """{"claros": [{"cards", "motivo"}], "duvidosos": [{"cards", "motivo", "motivos"}], "retro": [...]}.
    Casa por id do IGDB ou nome forte; inclui cards só de desejo e cards com progresso."""
    cards = [g for g in library.get("games", []) if _elegivel(g)]
    claros, duvidosos = [], []
    for lista, motivo in _componentes(cards):
        if not any(_posse_fontes(g) for g in lista) and not any(g.get("joguei_em") for g in lista):
            continue  # só desejos repetidos: é do `grupos_repetidos` do F1
        duvida = _motivos_duvida(lista)
        item = {"cards": lista, "motivo": motivo}
        (duvidosos.append({**item, "motivos": duvida}) if duvida else claros.append(item))
    # card retrô (ROM) com fonte de loja e o mesmo nome em outro card: só avisa
    retro = []
    for g in library.get("games", []):
        if g.get("oculto") or not orr.eh_retro(g) or not _posse_fontes(g):
            continue
        outros = [o for o in cards if chave_forte(o["nome"]) == chave_forte(g["nome"])]
        if outros:
            retro.append({"cards": [g, *outros], "motivo": ["card retrô (ROM) com fonte de loja e o mesmo nome em outro card"]})
    return {"claros": claros, "duvidosos": duvidosos, "retro": retro}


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


def fundir(library: dict, ids: list[str], via: dict | None = None) -> dict:
    """Funde os cards `ids` no que tiver mais dados; devolve o card que ficou.
    `via` = {id_do_card: {"via": "assinatura"|"emprestimo"|"demo", "servico": "Game Pass"}}: a posse desse card vira
    "joguei via ..." (`joguei_em`), não "tenho"."""
    via = via or {}
    cards = [next((g for g in library["games"] if g["id"] == i), None) for i in ids]
    if len(cards) < 2 or any(c is None for c in cards):
        raise ValueError("ids inválidos para fundir")
    cards.sort(key=lambda g: -_completude(g))
    base = cards[0]
    novos_joguei = []
    for g in cards:
        if g["id"] in via:
            for t in orr.tenhos(g):
                novos_joguei.append((t["plataforma"], t["loja"], via[g["id"]]))
            g["fontes"] = [f for f in g["fontes"] if f not in _posse_fontes(g)]
            if g.get("jogar", {}) and (g.get("jogar") or {}).get("estado") == "tenho":
                g["jogar"] = None
    for outro in cards[1:]:
        notas = [n for n in (base.get("nota"), outro.get("nota")) if n not in (None, "")]
        tempo = _segundos(base.get("tempo")) + _segundos(outro.get("tempo"))
        datas = [d for d in (base.get("data_final"), outro.get("data_final")) if d]
        obs = [t for t in (base.get("observacoes"), f"[{outro.get('plataforma')}] {outro['observacoes']}" if outro.get("observacoes") else None) if t]
        antigos = [outro["id"], *(outro.get("ids_antigos") or [])]
        orr.juntar(library, base["id"], outro["id"])
        if notas:
            base["nota"] = max(notas)
        base["tempo"] = _hms(tempo) if tempo else base.get("tempo")
        base["data_final"] = max(datas) if datas else None
        base["observacoes"] = "\n".join(obs) or None
        alias = base.setdefault("ids_antigos", [])
        alias.extend(i for i in antigos if i not in alias)
    for plat, loja, v in novos_joguei:
        orr.marcar_joguei(base, plat, v["via"], loja, v.get("servico"))
    # Desejo de onde o jogo já é meu (ou que virou "joguei") deixa de ser desejo.
    donas = {orr.plataforma_da_fonte(f) for f in _posse_fontes(base)}
    base["fontes"] = [f for f in base["fontes"] if not (f.startswith("wishlist:") and orr.plataforma_da_fonte(f) in donas)]
    return base


def resumo(g: dict) -> dict:
    return {"id": g["id"], "nome": g["nome"], "plataforma": g.get("plataforma"), "fontes": g.get("fontes"), "nota": g.get("nota"),
            "tempo": g.get("tempo"), "finalizado": bool(g.get("finalizado")), "situacoes": situacoes(g)}


def _grupo(item: dict) -> dict:
    return {"cards": [resumo(c) for c in item["cards"]], "motivo": item["motivo"], **({"motivos": item["motivos"]} if "motivos" in item else {})}


def previa(library: dict) -> dict:
    g = grupos(library)
    return {"claros": [_grupo(i) for i in g["claros"]], "duvidosos": [_grupo(i) for i in g["duvidosos"]], "retro": [_grupo(i) for i in g["retro"]]}


def aplicar_claros(library: dict) -> list[dict]:
    """Funde só os casos claros; devolve [{ficou, nome, absorveu: [ids]}]."""
    feitos = []
    for item in grupos(library)["claros"]:
        ids = [c["id"] for c in item["cards"]]
        base = fundir(library, ids)
        feitos.append({"ficou": base["id"], "nome": base["nome"], "absorveu": [i for i in ids if i != base["id"]]})
    return feitos


def _sit(c: dict) -> str:
    rot = {"tenho": "tenho", "quero": "quero", "joguei": "joguei"}
    return ", ".join(f"{x['rotulo']}: {rot[x['estado']]}" for x in c["situacoes"]) or "sem situação"


def texto(p: dict) -> str:
    def grupo(g):
        nome = g["cards"][0]["nome"]
        plat = " | ".join(f"{c['plataforma']} ({_sit(c)})" for c in g["cards"])
        extra = ("; " + "; ".join(g["motivos"])) if g.get("motivos") else ""
        return f"  {nome}: {plat}  <- {'; '.join(g['motivo'])}{extra}"
    out = ["PyRetro - mesmo jogo em várias plataformas", "",
           "Nada foi aplicado. Cada linha: plataformas do grupo e a situação de cada uma (tenho / quero / joguei), e por que casaram.",
           "Ao fundir: nota = a maior, tempo somado, ids antigos como alias; quem era assinatura/empréstimo vira 'joguei', não 'tenho'.", "",
           f"CLAROS ({len(p['claros'])}):"]
    out += [grupo(g) for g in p["claros"]]
    out += ["", f"PRECISAM DE VOCÊ ({len(p['duvidosos'])}): [?] = não dá para saber se foi compra, assinatura ou empréstimo.", ""]
    out += [grupo(g) for g in p["duvidosos"]]
    out += ["", f"CARD RETRÔ COM FONTE DE LOJA ({len(p['retro'])}): só aviso.", ""]
    out += [grupo(g) for g in p["retro"]]
    return "\n".join(out) + "\n"
