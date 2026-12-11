"""O que um card nunca perde quando outro é absorvido (juntar, fundir e unificar).

Cada chamador continua decidindo os seus campos próprios (nota, tempo, observações...); aqui ficam os que só
fazem sentido de um jeito: sessões de jogo, favorito, "joguei em", marca de port e identidade antiga."""
from __future__ import annotations

import copy

from core import onde_roda as orr


_DO_JOGO = ("port_recomp", "port_de_fa", "quem", "pesquisa")


def herdar(fica: dict, sai: dict, item: bool = False) -> None:
    """Passa de `sai` para `fica`, em memória. Em conflito vale o que `fica` já tem.

    `item=True` (entrada de coleção): `sai` é outro jogo, então a identidade dele (IGDB, port, "quem") fica só
    no `registro` da entrada e não vira marca da coleção."""
    if sai.get("_play_sessions"):
        sessoes = fica.setdefault("_play_sessions", {})
        for evento, segundos in sai["_play_sessions"].items():
            sessoes.setdefault(evento, segundos)
    for marca in ("favorite",) if item else ("favorite", "port"):
        if sai.get(marca):
            fica[marca] = True
    for campo in () if item else _DO_JOGO:
        if not fica.get(campo) and sai.get(campo):
            fica[campo] = copy.deepcopy(sai[campo])
    if sai.get("joguei_em"):
        lista = fica.get("joguei_em") or []
        vistos = {(e.get("plataforma"), e.get("loja")) for e in lista}
        fica["joguei_em"] = lista + [dict(e) for e in sai["joguei_em"] if (e.get("plataforma"), e.get("loja")) not in vistos]
    antigos = fica.setdefault("ids_antigos", [])
    for i in [sai["id"], *(sai.get("ids_antigos") or [])]:
        if i != fica["id"] and i not in antigos:
            antigos.append(i)


def herdar_fontes(fica: dict, sai: dict) -> None:
    """Posse e desejo de loja do absorvido passam a valer no card que fica (a edição guarda a cópia dela).
    `rom:` não passa: a ROM continua só na entrada, e no card faria um jogo moderno virar retrô. Desejo numa
    plataforma em que o card agora é meu deixa de existir."""
    novas = [f for f in sai.get("fontes") or [] if not f.startswith("rom:") and f not in fica.get("fontes", [])]
    if not novas:
        return
    fontes = [*fica.get("fontes", []), *novas]
    donas = {orr.plataforma_da_fonte(f) for f in fontes if not f.startswith(("wishlist:", "rom:"))} - {None}
    fica["fontes"] = [f for f in fontes if not (f.startswith("wishlist:") and orr.plataforma_da_fonte(f) in donas)]


def unificado(card: dict) -> bool:
    """Card que já guarda edições ou entradas de coleção: não pode ser o absorvido numa junção simples."""
    return bool(card.get("edicoes") or card.get("tipo_card"))
