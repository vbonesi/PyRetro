"""Filtro único da Biblioteca e dos Desejados, e "sortear desta lista" (S3 do plano de 27/11/2026).

Um modelo só para o servidor, o modo TV e o Android. Quatro seções combinadas por E; dentro de cada seção, as opções marcadas combinam por OU:

- ``onde``: ``aqui`` (neste aparelho), ``switch ps4 xbox pc switch2`` e ``retro:CODE`` (``retro:SFC``…).
- ``situacao``: ``tenho``, ``quero``, ``joguei``, ``jogando``, ``nao_comecei``, ``finalizado``. ``joguei`` = jogou sem ter o jogo
  ("joguei em…", ou a situação "joguei" sem plataforma marcada).
- ``quem``: quem joga (``victor``, ``thici``, ``ambos``). "victor" e "thici" incluem os marcados como ``ambos``.
- ``genero``: nomes de gênero. ``q``: texto no nome. ``ordem``: ``nome nota recente tempo tamanho plataforma`` (só ordena, não filtra).

Quando ``onde`` tem plataformas modernas, ``tenho`` e ``quero`` valem *naquela* plataforma ("Switch · Tenho"). Sem plataforma moderna, valem em qualquer uma.
"""
from __future__ import annotations

import random

from core import consoles as consoles_mod
from core import onde_roda as orr

MODERNAS = orr.PLATAFORMAS
RETRO = consoles_mod.RETRO_CODES
SITUACOES = ("tenho", "quero", "joguei", "jogando", "nao_comecei", "finalizado")
ORDENS = ("nome", "nota", "recente", "tempo", "tamanho", "plataforma")
DISPOSITIVOS = ("pc", "celular")


def _csv(valor) -> list[str]:
    if valor is None:
        return []
    partes = valor if isinstance(valor, (list, tuple)) else str(valor).split(",")
    return [p.strip() for p in partes if str(p).strip()]


def normalizar(params: dict) -> dict:
    """Filtro canônico a partir dos parâmetros (listas ou CSV). Valor desconhecido de ``onde``/``situacao`` levanta ValueError."""
    onde, situacao = _csv(params.get("onde")), _csv(params.get("situacao"))
    for o in onde:
        if o != "aqui" and o not in MODERNAS and not (o.startswith("retro:") and o[6:] in consoles_mod.FILTRO_CODES):
            raise ValueError(f"onde desconhecido: {o}")
    for s in situacao:
        if s not in SITUACOES:
            raise ValueError(f"situacao desconhecida: {s}")
    ordem = str(params.get("ordem") or "nome")
    if ordem not in ORDENS:
        raise ValueError(f"ordem desconhecida: {ordem}")
    dispositivo = str(params.get("dispositivo") or "pc")
    if dispositivo not in DISPOSITIVOS:
        raise ValueError(f"dispositivo desconhecido: {dispositivo}")
    quem = _csv(params.get("quem"))
    for q in quem:
        if q not in ("victor", "thici", "ambos"):
            raise ValueError(f"quem desconhecido: {q}")
    sem_outra = str(params.get("sem_outra") or "").lower() in ("1", "true", "sim") or params.get("sem_outra") is True
    return {"onde": onde, "situacao": situacao, "genero": _csv(params.get("genero")), "quem": quem, "q": str(params.get("q") or "").strip(),
            "ordem": ordem, "dispositivo": dispositivo, "sem_outra": sem_outra}


def _t(g: dict) -> dict:
    return g.get("tracking") or {}


def _tenho_plataformas(g: dict) -> set[str]:
    return {x.get("plataforma") for x in _t(g).get("tenho_em") or []}


def _joguei_plataformas(g: dict) -> set[str]:
    return {x.get("plataforma") for x in _t(g).get("joguei_em") or [] if isinstance(x, dict)}


def _joguei(g: dict, modernas: list[str]) -> bool:
    """Situação "joguei": com plataforma moderna em `onde`, jogou nela sem ter; sem, qualquer "joguei em…" ou o estado "joguei"."""
    plats = _joguei_plataformas(g)
    if modernas:
        return bool(plats & set(modernas))
    t = _t(g)
    efetivo = orr.estado_efetivo(t) if t.get("fontes") is not None else (t.get("jogar") or {}).get("estado")
    return bool(plats) or efetivo == "joguei"


def _retro_com_rom(g: dict) -> bool:
    return g.get("code") in RETRO and bool(g.get("local") or g.get("driveName") or g.get("downloadName"))


def _quero_plataformas(g: dict) -> set[str]:
    jogar = _t(g).get("jogar") or {}
    t = _t(g)
    # Regra de 29/11/2026 (onde_roda.estado_efetivo): sem loja oficial, sem ROM e fora de Jogando = quero.
    efetivo = orr.estado_efetivo(t) if t.get("fontes") is not None else jogar.get("estado")
    if efetivo != "quero":
        return set()
    return {p for p in MODERNAS if ((_t(g).get("onde_roda") or {}).get(p) or {}).get("existe") is True} or ({jogar["plataforma"]} if jogar.get("plataforma") else set())


def _aqui(g: dict, dispositivo: str) -> bool:
    if dispositivo == "celular":
        # ROM só no PC (`local` sem Drive) não está no celular: só conta o que o Drive tem.
        return (g.get("code") in RETRO and bool(g.get("driveName") or g.get("downloadName"))) or (
            _t(g).get("plataforma") in ("Mobile", "Android") and bool(_tenho_plataformas(g) or _t(g).get("fontes")))
    return bool(g.get("local"))


def _norm(s) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", str(s or "")) if unicodedata.category(c) != "Mn").lower()


def casa_onde(g: dict, f: dict) -> bool:
    if not f["onde"]:
        return True
    consoles = set(g.get("consoles") or []) | ({g["code"]} if g.get("code") in consoles_mod.FILTRO_CODES else set())
    for o in f["onde"]:
        if o == "aqui" and _aqui(g, f["dispositivo"]):
            return True
        if o in MODERNAS and (((_t(g).get("onde_roda") or {}).get(o) or {}).get("existe") is True or o in consoles):
            return True
        if o.startswith("retro:") and o[6:] in consoles:
            return True
    return False


def casa_situacao(g: dict, f: dict) -> bool:
    if not f["situacao"]:
        return True
    modernas = [o for o in f["onde"] if o in MODERNAS]
    t = _t(g)
    for s in f["situacao"]:
        if s == "tenho":
            tem = _tenho_plataformas(g)
            if (tem & set(modernas) if modernas else (tem or _retro_com_rom(g))):
                return True
        elif s == "quero":
            if (_quero_plataformas(g) & set(modernas)) if modernas else bool(_quero_plataformas(g)):
                return True
        elif s == "joguei" and _joguei(g, modernas):
            return True
        elif s == "jogando" and t.get("iniciado") and not t.get("finalizado"):
            return True
        elif s == "nao_comecei" and not t.get("iniciado") and not t.get("finalizado"):
            return True
        elif s == "finalizado" and t.get("finalizado"):
            return True
    return False


def casa_sem_outra(g: dict, f: dict) -> bool:
    """`sem_outra`: tira o card que o Victor já tem (posse) em plataforma moderna fora das de `onde` ("Algo no PS4" não traz
    o que ele já tem na Steam ou no Switch). Sem plataforma moderna em `onde` não filtra."""
    modernas = {o for o in f["onde"] if o in MODERNAS}
    return not (f.get("sem_outra") and modernas and (_tenho_plataformas(g) - modernas))


def casa_genero(g: dict, f: dict) -> bool:
    return not f["genero"] or _t(g).get("genero") in f["genero"]


def casa_quem(g: dict, f: dict) -> bool:
    if not f["quem"]:
        return True
    marca = _t(g).get("quem")
    return bool(marca) and any(q == marca or (marca == "ambos" and q in ("victor", "thici")) for q in f["quem"])


def casa_q(g: dict, f: dict) -> bool:
    return not f["q"] or _norm(f["q"]) in _norm(g.get("name"))


_SECOES = {"onde": casa_onde, "situacao": casa_situacao, "genero": casa_genero, "quem": casa_quem, "sem_outra": casa_sem_outra}


def ativo(f: dict) -> bool:
    return bool(f["onde"] or f["situacao"] or f["genero"] or f["quem"])


def aplicar(items: list[dict], f: dict, ignorar: str | None = None) -> list[dict]:
    """Itens que passam por todas as seções (``ignorar`` pula uma seção: contagem de cada seção com as outras ativas).
    Regra única (S3): com algum filtro ativo, **ROM sem card** (item sem ``id``) não entra, nem na contagem nem no sorteio."""
    if ativo(f):
        items = [g for g in items if g.get("id")]
    testes = [fn for nome, fn in _SECOES.items() if nome != ignorar] + [casa_q]
    return [g for g in items if all(t(g, f) for t in testes)]


def _tamanho(g: dict) -> float:
    return max([(e or {}).get("gb") or 0 for e in (_t(g).get("onde_roda") or {}).values()] or [0])


def ordenar(items: list[dict], ordem: str) -> list[dict]:
    nome = lambda g: (_norm(g.get("name")), str(g.get("platform") or ""))
    chave = {"nome": nome, "plataforma": lambda g: (str(g.get("platform") or ""),) + nome(g),
             "nota": lambda g: (-(_t(g).get("nota") if _t(g).get("nota") is not None else -1),) + nome(g),
             "tempo": lambda g: (-((g.get("playtime") or {}).get("seconds") or 0),) + nome(g),
             "tamanho": lambda g: (-_tamanho(g),) + nome(g)}.get(ordem, nome)
    if ordem == "recente":   # mais recente primeiro; empate e sem data, por nome
        return sorted(sorted(items, key=nome), key=lambda g: str(g.get("lastPlayed") or ""), reverse=True)
    return sorted(items, key=chave)


def contagens(items: list[dict], f: dict) -> dict:
    """Total e contagem de cada opção, com as outras seções aplicadas (a seção da própria opção não restringe a si mesma)."""
    out = {"total": len(aplicar(items, f)), "onde": {}, "situacao": {}, "genero": {}, "quem": {}}
    base = aplicar(items, f, "onde")
    opcoes = ["aqui", *MODERNAS, *(f"retro:{c}" for c, _ in consoles_mod.SISTEMAS), *(f"retro:{c}" for c, _ in consoles_mod.RETRO)]
    for o in opcoes:
        n = len([g for g in base if casa_onde(g, {**f, "onde": [o]})])
        if n or o in f["onde"]:
            out["onde"][o] = n
    base = aplicar(items, f, "situacao")
    for s in SITUACOES:
        out["situacao"][s] = len([g for g in base if casa_situacao(g, {**f, "situacao": [s]})])
    base = aplicar(items, f, "genero")
    for g in base:
        nome = _t(g).get("genero")
        if nome:
            out["genero"][nome] = out["genero"].get(nome, 0) + 1
    base = aplicar(items, f, "quem")
    for q in ("victor", "thici", "ambos"):
        out["quem"][q] = len([g for g in base if casa_quem(g, {**f, "quem": [q]})])
    out["genero"] = dict(sorted(out["genero"].items(), key=lambda kv: _norm(kv[0])))
    return out


def sortear(items: list[dict], f: dict, rng=random) -> dict | None:
    """Um card da seleção filtrada (nunca fora dela); itens de entrada de coleção não entram, só cards."""
    pool = [g for g in aplicar(items, f) if not g.get("parent")]
    return rng.choice(pool) if pool else None


# Atalhos prontos da página Sortear: só preenchem o filtro.
ATALHOS = [
    {"id": "aqui", "rotulo": "Jogar agora aqui", "filtro": {"onde": ["aqui"], "situacao": ["jogando", "nao_comecei"]}},
    {"id": "switch", "rotulo": "Algo no Switch hoje", "filtro": {"onde": ["switch"], "sem_outra": True}},
    {"id": "ps4", "rotulo": "Algo no PS4", "filtro": {"onde": ["ps4"], "sem_outra": True}},
    {"id": "xbox", "rotulo": "Algo no Xbox", "filtro": {"onde": ["xbox"], "situacao": ["tenho"]}},
    {"id": "pc", "rotulo": "Algo no PC", "filtro": {"onde": ["pc"], "situacao": ["tenho"]}},
    {"id": "desejos", "rotulo": "Da lista de desejos", "filtro": {"situacao": ["quero"]}, "lista": "desejados"},
    {"id": "retro", "rotulo": "Retrô aleatório", "filtro": {"onde": [f"retro:{c}" for c, _ in consoles_mod.RETRO]}},
    {"id": "continuar", "rotulo": "Continuar", "filtro": {"situacao": ["jogando"]}},
]


def _eh_quero(g: dict) -> bool:
    return orr.estado_efetivo(g) == "quero"


def desejados(lib: dict) -> list[dict]:
    """Desejados = **todo** card "quero" (regra de 29/11/2026), tenha ou não `wishlist:*`, no mesmo formato do catálogo, para o mesmo filtro."""
    out = []
    for g in lib.get("games", []):
        if g.get("oculto") or orr.eh_retro(g) or not _eh_quero(g):
            continue
        out.append({"id": g["id"], "name": g["nome"], "platform": g.get("plataforma") or "", "tracking": {**g, "tenho_em": orr.tenhos(g)},
                    "consoles": consoles_mod.de_card(g), "local": False})
    return out


def _quero_no_catalogo(g: dict) -> bool:
    t = _t(g)
    return bool(g.get("id")) and t.get("fontes") is not None and not g.get("code") in RETRO and orr.estado_efetivo(t) == "quero"


def lista(nome: str, catalogo: list[dict], lib: dict) -> list[dict]:
    if nome == "desejados":
        return desejados(lib)
    if nome in ("", "biblioteca"):   # Biblioteca = tenho + joguei: o que é "quero" mora só nos Desejados
        return [g for g in catalogo if not _quero_no_catalogo(g)]
    raise ValueError(f"lista desconhecida: {nome}")
