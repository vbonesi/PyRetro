"""Console de cada card (filtro "Console" do modo TV e do Android, S2 do plano de 27/11/2026).

Um card aparece no console X quando o jogo existe nele (`onde_roda`: switch, switch2, ps4, xbox, pc, tenho ou quero) ou, para retrô,
quando tem ROM do sistema (fonte `rom:X`, o `code` do item) ou uma entrada de coleção (`edicoes` tipo `item`) com ROM do sistema.
"""
from __future__ import annotations

from core import onde_roda as orr

# Código retrô -> rótulo (a ordem é a da tela).
RETRO = [("ARCADE", "Arcade"), ("FC", "NES"), ("SFC", "SNES"), ("MD", "Mega Drive"), ("SMS", "Master System"), ("GG", "Game Gear"),
         ("GB", "Game Boy"), ("GBC", "Game Boy Color"), ("GBA", "Game Boy Advance"), ("N64", "Nintendo 64"), ("PCE", "PC Engine"),
         ("PCECD", "PC Engine CD")]
RETRO_CODES = {c for c, _ in RETRO}
MODERNOS = [(p, orr.ROTULOS[p]) for p in orr.PLATAFORMAS]


def de_card(tracking: dict | None, code: str | None = None) -> list[str]:
    """Consoles do card: plataformas modernas onde existe (ordem de prioridade) e códigos retrô (sem repetir)."""
    t = tracking or {}
    out = [p for p in orr.PLATAFORMAS if ((t.get("onde_roda") or {}).get(p) or {}).get("existe") is True]
    retro = []
    if code in RETRO_CODES:
        retro.append(code)
    for f in t.get("fontes") or []:
        if str(f).startswith("rom:") and f[4:] in RETRO_CODES:
            retro.append(f[4:])
    for e in t.get("edicoes") or []:
        rom = e.get("rom")
        if e.get("tipo") == "item" and rom and str(rom).startswith("rom:") and rom[4:] in RETRO_CODES:
            retro.append(rom[4:])
    return out + [c for c in dict.fromkeys(retro) if c not in out]
