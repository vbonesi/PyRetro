"""Cartões da tela Sistemas (R1 do plano de 07/12/2026): um cartão por console, em três grupos.

- **Modernos**: Switch, PS4, Xbox, Steam, PC (Epic + GOG + Amazon e o que roda no PC sem loja), Switch 2 e Celular
  (comprado na loja do celular ou "joguei em" celular, 11/12/2026).
- **Retrô**: um cartão por sistema com jogo (PS1…DS, Xbox 360 e os retrô de ``core/consoles``). "Joguei em" um sistema
  (ROM emulada, cópia pirata…) põe o jogo no cartão dele, como a ROM (``consoles`` do item).
- **Listas**: Jogando e Desejados. (O cartão Port saiu em 08/12/2026: o jogo com port fica no console original,
  com a marca ``port``; ver ``eh_port``.)

A regra de "que jogo cai em qual cartão" (``pertence``) é a mesma em ``gui/static/tv/sistemas.js`` e no Android
(``SistemasRules.kt``); os testes conferem os três com os mesmos casos. Os itens são os do catálogo da TV (formato de
``core/tv.catalog``) mais os Desejados (``core/filtro.desejados``), sem repetir o mesmo ``id``.
"""
from __future__ import annotations

from core import consoles as consoles_mod
from core import filtro as filtro_mod
from core import onde_roda as orr

# (código, nome, cor, silhueta). A chave do logo é o código em minúsculas (PyRetro-Nuvem/logos/<chave>.svg).
MODERNOS = [("switch", "Switch", "#c4262e", "hybrid"), ("ps4", "PS4", "#1f4fa8", "pad"), ("xbox", "Xbox", "#1d7a33", "box"),
            ("steam", "Steam", "#1b2838", "pc"), ("pc", "PC", "#3a3f4b", "pc"), ("switch2", "Switch 2", "#8a1f26", "hybrid"),
            ("celular", "Celular", "#2a5d7a", "handheld")]
RETRO = [("SFC", "SNES", "#5b4b8a", "cart"), ("FC", "NES", "#8b2c2c", "cart"), ("GBA", "GBA", "#3d3a8f", "handheld"),
         ("MD", "Mega Drive", "#222222", "cart"), ("SMS", "Master System", "#1f3d7a", "cart"), ("GBC", "GBC", "#6b2a8a", "handheld"),
         ("GB", "GB", "#4f6b3a", "handheld"), ("GG", "Game Gear", "#333333", "handheld"), ("N64", "N64", "#2f6b3a", "cart"),
         ("PS", "PS1", "#555b66", "disc"), ("PS2", "PS2", "#1c2b55", "disc"), ("PSP", "PSP", "#2a2a2a", "handheld"),
         ("NDS", "DS", "#6b6f78", "handheld"), ("xbox360", "Xbox 360", "#4f7a1d", "box"), ("PCE", "PC Engine", "#6b5a2a", "cart"),
         ("PCECD", "PC Engine CD", "#5a4a22", "disc"), ("ARCADE", "Arcade", "#7a3a10", "arcade")]
LISTAS = [("jogando", "Jogando", "#0f6b5a", "play"), ("desejados", "Desejados", "#7a2a55", "star")]
GRUPOS = [("modernos", "Modernos", MODERNOS), ("retro", "Retrô", RETRO), ("listas", "Listas", LISTAS)]
CODIGOS = {c for _, _, cartoes in GRUPOS for c, *_ in cartoes}
_LOJAS_PC_FORA_DA_STEAM = ("heroic:",)


def _t(g: dict) -> dict:
    return g.get("tracking") or {}


def _fontes(g: dict) -> list[str]:
    return [str(f) for f in _t(g).get("fontes") or []]


def _lojas_pc(g: dict) -> set[str]:
    """Lojas de PC em que o Victor tem o jogo ("Steam", "Epic", …), pelo ``tenho_em`` do card."""
    return {str(x.get("loja") or x.get("rotulo") or "") for x in _t(g).get("tenho_em") or [] if x.get("plataforma") == "pc"}


def eh_steam(g: dict) -> bool:
    fontes = _fontes(g)
    return "steam" in fontes or "wishlist:steam" in fontes or "Steam" in _lojas_pc(g)


def _pc_fora_da_steam(g: dict) -> bool:
    """Prova de PC que não é a Steam: Heroic (Epic, GOG, Amazon) ou "tenho em" outra loja de PC."""
    return any(f.startswith(_LOJAS_PC_FORA_DA_STEAM) for f in _fontes(g)) or bool(_lojas_pc(g) - {"Steam", ""})


def eh_port(g: dict) -> bool:
    """Marca "tem port" do cartão (campo ``port``); não muda o cartão em que o jogo cai."""
    return bool(_t(g).get("port"))


def _no_pc(g: dict) -> bool:
    return "pc" in (g.get("consoles") or []) or ((_t(g).get("onde_roda") or {}).get("pc") or {}).get("existe") is True


def pertence(g: dict, codigo: str) -> bool:
    """O item cai no cartão ``codigo``? (mesma regra no JS e no Kotlin)."""
    t = _t(g)
    if codigo in ("switch", "ps4", "xbox", "switch2"):
        return filtro_mod.casa_onde(g, {"onde": [codigo], "dispositivo": "pc"})
    if codigo == "steam":
        return eh_steam(g)
    if codigo == "pc":
        # PC = Epic + GOG + Amazon e o que roda no PC sem loja; o que só tem a Steam fica no cartão dela.
        if not _no_pc(g) and not _pc_fora_da_steam(g):
            return False
        if _pc_fora_da_steam(g):
            return True
        return not eh_steam(g)
    if codigo == "jogando":
        return bool(t.get("iniciado")) and not t.get("finalizado")
    if codigo == "desejados":
        return bool(g.get("desejo"))
    if codigo in consoles_mod.FILTRO_CODES or codigo in orr.EXTRAS_JOGUEI:
        return codigo in (g.get("consoles") or []) or g.get("code") == codigo
    return False


def itens(catalogo: list[dict], lib: dict) -> list[dict]:
    """Biblioteca (tenho + joguei) e Desejados num só conjunto; os desejos levam ``desejo: True``."""
    desejos = filtro_mod.desejados(lib)
    ids = {g["id"] for g in desejos}
    out, vistos = [], set()
    for g in catalogo:   # o mesmo card uma vez só (duas ROMs ligadas ao mesmo card contam um jogo, como no modo TV)
        if g.get("id"):
            if g["id"] in vistos:
                continue
            vistos.add(g["id"])
        out.append({**g, "desejo": True} if g.get("id") in ids else g)
    for g in desejos:
        if g["id"] not in vistos:
            out.append({**g, "desejo": True})
            vistos.add(g["id"])
    return out


def sistemas(lista: list[dict]) -> dict:
    """Grupos e cartões com a contagem; retrô sem jogo não aparece (moderno e lista sempre aparecem)."""
    grupos = []
    for gid, nome, cartoes in GRUPOS:
        saida = []
        for codigo, rotulo, cor, silhueta in cartoes:
            n = sum(1 for g in lista if pertence(g, codigo))
            if gid == "retro" and not n:
                continue
            saida.append({"code": codigo, "nome": rotulo, "contagem": n, "cor": cor, "silhueta": silhueta, "logo": codigo.lower(), "grupo": gid})
        grupos.append({"id": gid, "nome": nome, "cartoes": saida})
    total = len({g.get("id") or (g.get("code"), g.get("romName")) for g in lista})
    return {"total": total, "grupos": grupos}


def do_sistema(lista: list[dict], codigo: str) -> list[dict]:
    if codigo not in CODIGOS:
        raise ValueError(f"sistema desconhecido: {codigo}")
    return [g for g in lista if pertence(g, codigo)]


assert not (set(orr.PLATAFORMAS) - CODIGOS)
