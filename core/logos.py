"""Logos oficiais dos cartões da tela Sistemas (R6 do plano de 07/12/2026).

Os logos não entram no Git (o repositório é público): ficam em ``PyRetro-Nuvem/logos/<chave>.svg`` no Drive. O PC copia a
pasta para ``cache/logos`` de tempos em tempos; o que não está no cache aparece como silhueta própria (``gui/static/tv/systems.js``).
Sem a pasta no Drive, o cache esvazia e voltam as silhuetas.
"""
from __future__ import annotations

import re
import threading
import time
from pathlib import Path

PASTA = "logos"
MAX_BYTES = 512 * 1024
CHAVE = re.compile(r"^[a-z0-9]{1,16}$")
_PERIGOSO = re.compile(rb"<script|\bon[a-z]+\s*=|javascript:|<foreignObject", re.I)
INTERVALO = 6 * 3600
_lock = threading.Lock()
_ultima = {"quando": 0.0}


def valido(chave: str, dados: bytes) -> bool:
    return bool(CHAVE.match(chave)) and 0 < len(dados) <= MAX_BYTES and b"<svg" in dados[:4096].lower() and not _PERIGOSO.search(dados)


def disponiveis(cache: Path) -> set[str]:
    try:
        return {p.stem for p in Path(cache).glob("*.svg") if CHAVE.match(p.stem)}
    except OSError:
        return set()


def caminho(cache: Path, chave: str) -> Path | None:
    if not CHAVE.match(chave or ""):
        return None
    p = Path(cache) / f"{chave}.svg"
    return p if p.is_file() else None


def sincronizar(storage, cache: Path) -> dict:
    """Copia ``logos/*.svg`` do Drive para ``cache`` e tira do cache o que saiu do Drive. Arquivo suspeito não entra."""
    cache = Path(cache)
    remotos = {}
    for row in storage.list(PASTA + "/"):
        nome = row["path"].rsplit("/", 1)[-1]
        if row["path"] == f"{PASTA}/{nome}" and nome.endswith(".svg") and CHAVE.match(nome[:-4]) and 0 < row["size"] <= MAX_BYTES:
            remotos[nome[:-4]] = row
    cache.mkdir(parents=True, exist_ok=True)
    baixados, recusados = [], []
    for chave, row in sorted(remotos.items()):
        destino = cache / f"{chave}.svg"
        if destino.is_file() and destino.stat().st_size == row["size"]:
            continue
        dados = storage.get(row["path"])
        if not valido(chave, dados):
            recusados.append(chave)
            continue
        tmp = destino.with_suffix(".tmp")
        tmp.write_bytes(dados)
        tmp.replace(destino)
        baixados.append(chave)
    removidos = []
    for chave in (disponiveis(cache) - set(remotos)) | set(recusados):
        try:
            (cache / f"{chave}.svg").unlink()
            removidos.append(chave)
        except OSError:
            pass
    return {"baixados": baixados, "removidos": sorted(removidos), "recusados": recusados}


def sincronizar_em_segundo_plano(cfg, cache: Path, agora=time.time) -> bool:
    """No máximo uma cópia a cada ``INTERVALO``; não espera a rede (a tela usa o que já está no cache)."""
    from core import cloud_sync
    if not cloud_sync.enabled(cfg):
        return False
    with _lock:
        if agora() - _ultima["quando"] < INTERVALO:
            return False
        _ultima["quando"] = agora()

    def run():
        try:
            sincronizar(cloud_sync.storage(cfg), cache)
        except Exception:   # sem rede ou sem Drive: ficam as silhuetas
            pass
    threading.Thread(target=run, name="pyretro-logos", daemon=True).start()
    return True
