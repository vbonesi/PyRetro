"""O que um card nunca perde quando outro é absorvido (juntar, fundir e unificar).

Cada chamador continua decidindo os seus campos próprios (nota, tempo, observações...); aqui ficam os que só
fazem sentido de um jeito: sessões de jogo, favorito, "joguei em", marca de port e identidade antiga."""
from __future__ import annotations

import copy


def herdar(fica: dict, sai: dict) -> None:
    """Passa de `sai` para `fica`, em memória. Em conflito vale o que `fica` já tem."""
    if sai.get("_play_sessions"):
        sessoes = fica.setdefault("_play_sessions", {})
        for evento, segundos in sai["_play_sessions"].items():
            sessoes.setdefault(evento, segundos)
    for marca in ("favorite", "port"):
        if sai.get(marca):
            fica[marca] = True
    for campo in ("port_recomp", "port_de_fa", "quem", "pesquisa"):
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


def unificado(card: dict) -> bool:
    """Card que já guarda edições ou entradas de coleção: não pode ser o absorvido numa junção simples."""
    return bool(card.get("edicoes") or card.get("tipo_card"))
