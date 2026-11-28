"""Zerar as estatísticas de jogo de um card: sessões (`_play_sessions` no banco), tempo local (cache/playtime.json) e
último jogado (cache/last_played.json). Passa pela API para a mudança entrar no diário e chegar ao celular.
Não mexe em `tempo` (o tempo manual do Victor), nota nem progresso."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from core import file_lock
from core import playtime as playtime_mod
from core import recent as recent_mod


def chaves(game: dict) -> list[str]:
    """Chaves do jogo nos arquivos de cache: a do PC (`pc:<id>`) e a de ROM (`rom:<sistema>:<nome>`)."""
    out = [recent_mod.pc_key(game["id"])]
    for f in game.get("fontes") or []:
        if f.startswith("rom:"):
            out.append(recent_mod.rom_key(f[4:], game["nome"]))
            for alt in game.get("nomes_alt") or []:
                out.append(recent_mod.rom_key(f[4:], alt))
    return list(dict.fromkeys(out))


def _gravar(path: Path, texto: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".estat-")
    try:
        with os.fdopen(fd, "w") as saida:
            saida.write(texto)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def zerar(game: dict, last_played_path, playtime_path) -> dict:
    """Remove as estatísticas do card (em memória) e dos dois caches. Devolve o que existia."""
    achou = {"sessoes": len(game.get("_play_sessions") or {}), "playtime": [], "last_played": []}
    game.pop("_play_sessions", None)
    ks = chaves(game)
    pt = Path(playtime_path)
    with file_lock.exclusive(pt):
        jogos = playtime_mod.load(pt)
        achou["playtime"] = [k for k in ks if k in jogos]
        if achou["playtime"]:
            for k in achou["playtime"]:
                del jogos[k]
            _gravar(pt, json.dumps({"version": 1, "games": jogos}, ensure_ascii=False))
    lp = Path(last_played_path)
    with file_lock.exclusive(lp):
        dados = recent_mod.load(lp)
        achou["last_played"] = [k for k in ks if k in dados]
        if achou["last_played"]:
            for k in achou["last_played"]:
                del dados[k]
            _gravar(lp, json.dumps(dados, ensure_ascii=False, indent=1))
    return achou
