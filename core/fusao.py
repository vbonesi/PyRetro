"""Regra única de fusão de cards: juntar (`onde_roda.juntar`), fundir (`mesmo_jogo.fundir`) e unificar
(`edicoes.unificar`) passam por aqui.

Campo → regra:
- sessões, favorito, "joguei em", port, IGDB, "quem" e IDs antigos: `herdar` (o card que fica nunca perde nada;
  em entrada de coleção, a identidade do item fica só na entrada);
- fontes de loja e desejo: `herdar_fontes` (unificar) ou união simples (juntar);
- iniciado/finalizado/platinado/savestate: `unir_marcas` (ou);
- nota, tempo, data final, observações: `somar_progresso` (fundir e unificar: tempo somado, data mais recente,
  observações com a plataforma; nota pela política: a maior em `fundir`, a do card que fica em `unificar`) ou
  `completar` (juntar: só preenche o que falta)."""
from __future__ import annotations

import copy

from core import onde_roda as orr

MARCAS_PROGRESSO = ("iniciado", "finalizado", "platinado", "savestate")
PROGRESSO = (*MARCAS_PROGRESSO, "nota", "tempo", "data_final", "observacoes")


def _vazio(campo: str, valor) -> bool:
    """Nota 0 é nota (1.3); tempo 0 é "sem tempo"."""
    return valor is None or valor == "" or valor is False or (valor == 0 and campo == "tempo")


def unir_marcas(fica: dict, sai: dict) -> None:
    for k in MARCAS_PROGRESSO:
        fica[k] = bool(fica.get(k) or sai.get(k))


def completar(fica: dict, sai: dict, campos) -> None:
    """Preenche em `fica` os `campos` vazios com o valor de `sai`."""
    for c in campos:
        if _vazio(c, fica.get(c)) and not _vazio(c, sai.get(c)):
            fica[c] = sai[c]


def somar_progresso(fica: dict, sai: dict, nota: str = "fica") -> None:
    """Progresso de dois cards do mesmo jogo num só. `nota`: "maior" (fundir) ou "fica" (unificar: a de `sai` só
    entra se `fica` não tem)."""
    from core import library as lib_mod
    if nota not in ("fica", "maior"):
        raise ValueError("nota deve ser fica ou maior")
    unir_marcas(fica, sai)
    if nota == "maior":
        notas = [n for n in (fica.get("nota"), sai.get("nota")) if n not in (None, "")]
        if notas:
            fica["nota"] = max(notas)
    elif _vazio("nota", fica.get("nota")) and not _vazio("nota", sai.get("nota")):
        fica["nota"] = sai["nota"]  # nota 0 é nota também aqui (revisão da rodada 2, #5)
    fica["tempo"] = lib_mod.somar_tempos(fica.get("tempo"), sai.get("tempo"))
    if sai.get("data_final") and (not fica.get("data_final") or sai["data_final"] > fica["data_final"]):
        fica["data_final"] = sai["data_final"]
    if sai.get("observacoes"):
        fica["observacoes"] = (fica["observacoes"] + "\n" if fica.get("observacoes") else "") + f"[{sai.get('plataforma')}] {sai['observacoes']}"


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
