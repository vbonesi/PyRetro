"""Progresso por jogo dentro de uma coleção (pedido do Victor em 28/11/2026).

Cada entrada de `edicoes` com `tipo: "item"` guarda o próprio progresso em `progresso`
({nota, iniciado, finalizado, platinado, tempo, observacoes, data_final}). Ranking e Estatísticas contam cada
entrada com nota como um jogo ("Crash Bandicoot 2 (N. Sane Trilogy)"); o card da coleção só entra com nota própria.
Versão (remake/port de um jogo só) continua com uma nota no card: as edições dela só guardam histórico.
"""
from __future__ import annotations

CAMPOS = ("nota", "iniciado", "finalizado", "platinado", "tempo", "observacoes", "data_final")
_BOOL = ("iniciado", "finalizado", "platinado")


def itens(card: dict) -> list[dict]:
    """Entradas de jogo de uma coleção (as de versão não têm progresso próprio)."""
    return [e for e in card.get("edicoes") or [] if e.get("tipo") == "item"]


def achar(card: dict, nome: str) -> dict:
    for e in itens(card):
        if e.get("nome") == nome:
            return e
    raise ValueError(f"o card não tem esse jogo na coleção: {nome}")


def _nota(v):
    if v in (None, ""):
        return None
    n = float(v)
    if not 0 <= n <= 11:
        raise ValueError("a nota vai de 0 a 11")
    return round(n, 1)


def definir(card: dict, nome: str, campos: dict) -> dict:
    """Grava só os campos informados no progresso da entrada `nome`. Valor vazio/falso apaga o campo."""
    e = achar(card, nome)
    prog = e.setdefault("progresso", {})
    for k, v in campos.items():
        if k not in CAMPOS:
            raise ValueError(f"campo desconhecido: {k}")
        if k == "nota":
            v = _nota(v)
        elif k == "tempo":
            from core.library import normalizar_tempo
            v = normalizar_tempo(v)  # a mesma validação do tempo do card (revisão da rodada 2, #6)
        elif k in _BOOL:
            v = bool(v)
        elif isinstance(v, str):
            v = v.strip() or None
        if v in (None, "", False):
            prog.pop(k, None)
        else:
            prog[k] = v
    if prog.get("finalizado") or prog.get("platinado"):
        prog["iniciado"] = True
    return prog


def _horas(tempo) -> float:
    if isinstance(tempo, (int, float)):
        return float(tempo)
    try:
        h, m, *s = [float(x) for x in str(tempo).split(":")]
        return h + m / 60 + (s[0] / 3600 if s else 0)
    except (ValueError, TypeError):
        return 0.0


def estatisticas(library_games: list[dict]) -> dict:
    """Soma das entradas de coleção com progresso: nota, finalizados, jogando e horas."""
    notas, fin, jog, plat, horas = [], 0, 0, 0, 0.0
    for g in library_games:
        if g.get("oculto") or g.get("tipo_card") != "colecao":
            continue
        for e in itens(g):
            p = e.get("progresso") or {}
            if p.get("nota") is not None:
                notas.append(p["nota"])
            fin += bool(p.get("finalizado"))
            plat += bool(p.get("platinado"))
            jog += bool(p.get("iniciado") and not p.get("finalizado"))
            horas += _horas(p.get("tempo"))
    return {"notas": notas, "finalizados": fin, "platinados": plat, "jogando": jog, "horas": horas}


def ranking(library_games: list[dict]) -> list[dict]:
    """Entradas com nota, maior primeiro: {nome, card_id, entrada, nota}."""
    out = []
    for g in library_games:
        if g.get("oculto") or g.get("tipo_card") != "colecao":
            continue
        for e in itens(g):
            n = (e.get("progresso") or {}).get("nota")
            if n is not None:
                out.append({"nome": f"{e['nome']} ({g['nome']})", "card_id": g["id"], "entrada": e["nome"], "nota": n})
    return sorted(out, key=lambda x: (-x["nota"], x["nome"]))
