"""Console de cada card (filtro "Console" do modo TV e do Android, S2 do plano de 27/11/2026).

Um card aparece no console X quando o jogo existe nele (`onde_roda`: switch, switch2, ps4, xbox, pc, tenho ou quero) ou, para retrô,
quando tem ROM do sistema (fonte `rom:X`, o `code` do item) ou uma entrada de coleção (`edicoes` tipo `item`) com ROM do sistema.
Também quando o Victor jogou nele sem ter o jogo (`joguei_em`, inclusive `xbox360` e `celular`) ou comprou na loja do celular
(fonte `celular`). Ordem: modernos, sistemas/retrô, Xbox 360, celular.
"""
from __future__ import annotations

from core import onde_roda as orr

# Código retrô -> rótulo (a ordem é a da tela).
RETRO = [("ARCADE", "Arcade"), ("FC", "NES"), ("SFC", "SNES"), ("MD", "Mega Drive"), ("SMS", "Master System"), ("GG", "Game Gear"),
         ("GB", "Game Boy"), ("GBC", "Game Boy Color"), ("GBA", "Game Boy Advance"), ("N64", "Nintendo 64"), ("PCE", "PC Engine"),
         ("PCECD", "PC Engine CD")]
RETRO_CODES = {c for c, _ in RETRO}
# Sistemas entre o retrô e os modernos (PS1…Wii): também viram opção do filtro "Onde jogar" (06/12/2026), pelo código, pela
# fonte `rom:X` ou pelo nome da plataforma do card (os Desejados vêm sem `code`).
SISTEMAS = [("PS", "PS1"), ("PS2", "PS2"), ("PSP", "PSP"), ("NDS", "DS")]
SISTEMAS_CODES = {c for c, _ in SISTEMAS}
FILTRO_CODES = RETRO_CODES | SISTEMAS_CODES
_PLATAFORMA_SISTEMA = {"sony - playstation": "PS", "playstation": "PS", "playstation 1": "PS", "sony - playstation 2": "PS2", "playstation 2": "PS2",
                       "sony - psp": "PSP", "psp": "PSP", "nintendo - nintendo ds": "NDS", "nintendo ds": "NDS", "nintendo - 3ds": "3DS",
                       "nintendo 3ds": "3DS", "nintendo - gamecube": "NGC", "gamecube": "NGC", "nintendo - wii": "WII", "wii": "WII"}


def sistema_da_plataforma(plataforma) -> str | None:
    return _PLATAFORMA_SISTEMA.get(str(plataforma or "").strip().lower())
MODERNOS = [(p, orr.ROTULOS[p]) for p in orr.PLATAFORMAS]


def de_card(tracking: dict | None, code: str | None = None, plataforma: str | None = None) -> list[str]:
    """Consoles do card: plataformas modernas onde existe (ordem de prioridade) e códigos retrô (sem repetir)."""
    t = tracking or {}
    out = [p for p in orr.PLATAFORMAS if ((t.get("onde_roda") or {}).get(p) or {}).get("existe") is True]
    retro = []
    if code in FILTRO_CODES:
        retro.append(code)
    for p in (plataforma, t.get("plataforma")):
        if sis := sistema_da_plataforma(p):
            retro.append(sis)
    for f in t.get("fontes") or []:
        if str(f).startswith("rom:") and f[4:] in FILTRO_CODES:
            retro.append(f[4:])
    for e in t.get("edicoes") or []:
        rom = e.get("rom")
        if e.get("tipo") == "item" and rom and str(rom).startswith("rom:") and rom[4:] in RETRO_CODES:
            retro.append(rom[4:])
    # 11/12/2026: onde jogou sem ter ("joguei em": Xbox 360, celular, retrô emulado…) e a compra na loja do celular (fonte `celular`).
    extras = []
    for e in t.get("joguei_em") or []:
        plat = e.get("plataforma") if isinstance(e, dict) else None
        if plat in orr.PLATAFORMAS:
            out += [plat] if plat not in out else []
        elif plat in FILTRO_CODES:
            retro.append(plat)
        elif plat in orr.EXTRAS_JOGUEI:
            extras.append(plat)
    if orr.CELULAR in (t.get("fontes") or []):
        extras.append(orr.CELULAR)
    out = [p for p in orr.PLATAFORMAS if p in out]
    return out + [c for c in dict.fromkeys(retro) if c not in out] + [c for c in orr.EXTRAS_JOGUEI if c in extras]
