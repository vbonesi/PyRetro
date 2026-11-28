#!/usr/bin/env python3
"""Manifesto das ROMs e saves dos cards retrô absorvidos na rodada "retrô com versão moderna" (28/11/2026).

Só lê: lista, no Drive (rclone lsjson, com MD5 e ID) e no PC, os arquivos que pertencem SÓ a cards absorvidos, e grava o
manifesto na pasta de auditoria (fora do Git) para o `--lixeira` usar depois. Arcade: um zip pai que ainda serve a um jogo que
fica NÃO entra. Uso:
  retro_moderno_roms.py <retrato-do-banco-antes.json> <pasta-de-auditoria>      # gera o manifesto
  retro_moderno_roms.py --lixeira <pasta-de-auditoria>                          # manda para a lixeira (Drive e PC)
"""
from __future__ import annotations
import hashlib, json, shutil, subprocess, sys, time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
import retrosync
from core import library as lib_mod, arcade, cloud_sync, onde_roda as orr

CODIGOS = ("FC", "SFC", "MD", "SMS", "GG", "GB", "GBC", "GBA", "N64", "PCE", "PCECD", "ARCADE")
RAIZ_DRIVE = Path("~/Drive/Jogos/ROMs").expanduser()


def rclone_ls(code):
    r = subprocess.run(["rclone", "lsjson", "--hash", "--files-only", f"drive:Jogos/ROMs/{code}"], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"rclone {code}: {r.stderr[:200]}")
    return {x["Name"]: x for x in json.loads(r.stdout)}


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def gerar(retrato, pasta):
    cfg = retrosync.load_config()
    antes = lib_mod.load_library(Path(retrato))
    agora = lib_mod.load_library(cloud_sync.library_file(cfg))
    vivos = {g["id"] for g in agora["games"]}
    absorvidos = {g["id"] for g in antes["games"] if g["id"] not in vivos and orr.eh_retro(g)}
    idx = lib_mod.index_by_rom_name(antes)
    parents = arcade.load_dat(arcade.dat_dir(cfg))
    manifesto = {"gerado": time.strftime("%Y-%m-%d %H:%M"), "roms": [], "pulados": [], "saves_pc": [], "celular": []}
    ficam_zips = []
    candidatos = []
    for code in CODIGOS:
        pasta_code = RAIZ_DRIVE / code
        if not pasta_code.is_dir():
            continue
        remoto = rclone_ls(code)
        for arq in sorted(p for p in pasta_code.iterdir() if p.is_file()):
            recs = lib_mod.records_for_rom(idx, arq.stem, code)
            if not recs:
                if code == "ARCADE":
                    ficam_zips.append(arq.name)
                continue
            ids = {r["id"] for r in recs}
            if ids <= absorvidos:
                candidatos.append((code, arq, recs, remoto.get(arq.name)))
            else:
                if code == "ARCADE":
                    ficam_zips.append(arq.name)
                manifesto["pulados"].append({"codigo": code, "arquivo": arq.name, "motivo": "também serve a um card que fica"})
    deletar_arcade = {a.name for c, a, _, _ in candidatos if c == "ARCADE"}
    for code, arq, recs, rem in candidatos:
        if code == "ARCADE":
            ainda = [z for z in arcade.dependents(arq.name, ficam_zips, parents)]
            if ainda:
                manifesto["pulados"].append({"codigo": code, "arquivo": arq.name, "motivo": f"pai de {', '.join(ainda[:3])}"})
                continue
        if rem is None:
            manifesto["pulados"].append({"codigo": code, "arquivo": arq.name, "motivo": "não está no Drive (rclone)"}); continue
        local = md5(arq)
        igual = local == (rem.get("Hashes") or {}).get("md5")
        manifesto["roms"].append({"codigo": code, "arquivo": arq.name, "tamanho": arq.stat().st_size, "md5_local": local,
                                  "md5_drive": (rem.get("Hashes") or {}).get("md5"), "id_drive": rem.get("ID"), "igual": igual,
                                  "cards": [r["nome"] for r in recs]})
    # saves e estados do PC dos cards absorvidos
    for sub, chave in (("saves_root", "save"), ("states_root", "estado")):
        base = Path(cfg["pc"][sub]).expanduser()
        for pasta_sys in sorted(p for p in base.glob("*") if p.is_dir() and p.name != "Backup"):
            for arq in sorted(pasta_sys.iterdir()):
                if not arq.is_file():
                    continue
                nome = arq.name.split(".")[0]
                recs = lib_mod.records_for_rom(idx, nome, pasta_sys.name)
                if recs and {r["id"] for r in recs} <= absorvidos:
                    manifesto["saves_pc"].append({"tipo": chave, "sistema": pasta_sys.name, "arquivo": arq.name, "caminho": str(arq)})
    # celular: nomes prováveis (a sessão do celular confere quando o aparelho voltar)
    for r in manifesto["roms"]:
        stem = Path(r["arquivo"]).stem
        manifesto["celular"].append({"rom": f"/sdcard/Jogos/{r['codigo']}/{r['arquivo']}",
                                     "save": f"/sdcard/RetroArch/saves/{r['codigo']}/{stem}.*",
                                     "estado": f"/sdcard/RetroArch/states/{r['codigo']}/{stem}.state*"})
    alvo = Path(pasta) / "manifesto" / "retro-moderno-roms.json"
    alvo.write_text(json.dumps(manifesto, ensure_ascii=False, indent=1))
    divergentes = [r["arquivo"] for r in manifesto["roms"] if not r["igual"]]
    print(len(manifesto["roms"]), "ROMs;", len(manifesto["pulados"]), "puladas;", len(manifesto["saves_pc"]), "saves/estados no PC;",
          len(divergentes), "com MD5 diferente do Drive")


def lixeira(pasta):
    m = json.loads((Path(pasta) / "manifesto" / "retro-moderno-roms.json").read_text())
    cfg = retrosync.load_config()
    bkp = Path(cfg["pc"]["backups_root"]).expanduser() / "Saves retrô moderno 2026-11-28"
    recibo = {"inicio": time.strftime("%Y-%m-%d %H:%M"), "roms": [], "saves": []}
    # saves: cópia primeiro, lixeira depois
    for s in m["saves_pc"]:
        origem = Path(s["caminho"])
        if not origem.exists():
            continue
        destino = bkp / s["tipo"] / s["sistema"] / s["arquivo"]
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origem, destino)
        if md5(origem) == md5(destino):
            subprocess.run(["gio", "trash", str(origem)], check=True)
            recibo["saves"].append(s["caminho"])
    for r in m["roms"]:
        if not r["igual"]:
            print("pulado (MD5 difere):", r["arquivo"]); continue
        p = subprocess.run(["rclone", "deletefile", f"drive:Jogos/ROMs/{r['codigo']}/{r['arquivo']}"], capture_output=True, text=True)
        recibo["roms"].append({"arquivo": r["arquivo"], "codigo": r["codigo"], "ok": p.returncode == 0, "erro": p.stderr[:120]})
    recibo["fim"] = time.strftime("%Y-%m-%d %H:%M")
    (Path(pasta) / "recibo-retro-moderno-lixeira.json").write_text(json.dumps(recibo, ensure_ascii=False, indent=1))
    print(sum(1 for x in recibo["roms"] if x["ok"]), "ROMs na lixeira;", len(recibo["saves"]), "saves/estados do PC")


if __name__ == "__main__":
    if sys.argv[1] == "--lixeira":
        lixeira(sys.argv[2])
    else:
        gerar(sys.argv[1], sys.argv[2])
