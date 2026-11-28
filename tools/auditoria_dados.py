#!/usr/bin/env python3
"""Reparos de dados da auditoria (28/11/2026), pela API. Subcomandos: roms [--aplicar] (zera `rom` de entradas cujo arquivo saiu do Drive,
conferindo `cache/heavy_catalog.json`)."""
import json, sys
from pathlib import Path
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ)); sys.path.insert(0, str(RAIZ / "tools"))
import retro_moderno_aplicar as A


def presentes():
    cat = json.loads((RAIZ / "cache" / "heavy_catalog.json").read_text())["systems"]
    out = {}
    for code, itens in cat.items():
        out[code] = [Path(i["name"]).stem if not i.get("is_dir") else i["name"] for i in itens if i.get("is_dir") or i.get("size", 1) > 0]
    return out


if __name__ == "__main__":
    ap = "--aplicar" in sys.argv
    if sys.argv[1] == "roms":
        r = A.post("/api/onde-roda/limpar-roms", {"presentes": presentes(), "apply": ap})
        print("aplicado" if r["aplicado"] else "simulação", len(r["mudados"]))
        for m in r["mudados"]:
            print(m)
