#!/usr/bin/env python3
"""Aplica (ou simula) a rodada "retrô com versão moderna" de 28/11/2026, pela API do `pyretro-gui` (porta 8000).

Lê `cache/retro_moderno_plano.json` (ver retro_moderno_plano.py): para cada alvo claro, usa o card moderno que já existe
ou cria um (Switch > PS4 > Xbox > PC, como "quero jogar"), e une os cards retrô dentro dele (`edicoes`, progresso, ids antigos).
Sinopse, gênero e capa vêm do card retrô quando o jogo é um só; coleção ganha sinopse com os jogos de dentro.
Sem `--aplicar` só simula. Com `--aplicar` grava o banco e baixa as capas (IGDB; senão a do card retrô).
Antes de aplicar, tire o retrato do banco (a cópia fica na pasta de auditoria, fora do Git)."""
from __future__ import annotations
import json, shutil, sys, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ)); sys.path.insert(0, str(RAIZ / "tools"))
import retrosync
from core import onde_igdb as ig, onde_roda as orr, library as lib_mod, cloud_sync, edicoes
from retro_moderno_plano import PLAT_CARD, GENEROS, melhor_plataforma

API = "http://127.0.0.1:8000"


def post(caminho, corpo):
    import http.cookiejar  # noqa: F401
    req = urllib.request.Request(API + caminho, json.dumps(corpo).encode(), {"Content-Type": "application/json", "X-PyRetro-CSRF": csrf()})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read())


_CSRF = []


def csrf():
    if not _CSRF:
        with urllib.request.urlopen(API + "/api/csrf", timeout=30) as r:
            _CSRF.append(list(json.loads(r.read()).values())[0])
    return _CSRF[0]


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d") if ts else None


def desenvolvedora(c):
    ics = c.get("involved_companies") or []
    for ic in ics:
        if ic.get("developer") and (ic.get("company") or {}).get("name"):
            return ic["company"]["name"]
    return next((ic["company"]["name"] for ic in ics if (ic.get("company") or {}).get("name")), None)


def lista_pt(nomes):
    nomes = list(nomes)
    return nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " e " + nomes[-1]


def montar(lib_jogos, alvo_id, a, existentes):
    por = {g["id"]: g for g in lib_jogos}
    retros = [por[i] for i in a["cards"] if i in por]
    c = a.get("igdb") or {}
    plat = melhor_plataforma(a["plats"])
    colecao = a["tipo"] == "colecao"
    fica = existentes.get(int(alvo_id)) or existentes.get(ig.norm(a["nome"]))
    grupo = {"fica": fica["id"] if fica else None, "entram": [g["id"] for g in retros],
             "tipo": (fica or {}).get("tipo_card") or ("colecao" if colecao else "versao")}
    filhos = a.get("filhos") or []
    if colecao:
        nomes_retro = {edicoes._chave_jogo(g["nome"]) for g in retros} | {edicoes._chave_jogo(n) for g in retros for n in g.get("nomes_alt", [])}
        extras = []
        for f in filhos:
            if edicoes._chave_jogo(f["name"]) in nomes_retro:
                continue
            extras.append({"nome": f["name"], "plataforma": edicoes.plataforma_original(f)})
        grupo["extras"] = extras
    if fica:
        return grupo
    jogos = [f["name"] for f in filhos] or [g["nome"] for g in retros]
    dev = desenvolvedora(c) or next((g.get("desenvolvedora") for g in retros if g.get("desenvolvedora")), None)
    if colecao:
        sinopse = (f"Coletânea oficial{' da ' + dev if dev else ''} com {len(jogos)} jogo{'s' if len(jogos) != 1 else ''}"
                   f", entre eles {lista_pt(jogos[:4])}." if len(jogos) > 1 else f"Relançamento oficial reunindo {lista_pt(jogos)}.")
        genero = "Coletânea"
    else:
        sinopse = next((g["sinopse"] for g in retros if g.get("sinopse")), None)
        genero = next((g["genero"] for g in retros if g.get("genero")), None)
        if not genero:
            genero = next((GENEROS[x["name"].lower()] for x in c.get("genres") or [] if x["name"].lower() in GENEROS), None)
    nome_plat, fonte, chave = PLAT_CARD[plat]
    onde = {}
    for p in a["plats"]:
        k = PLAT_CARD[p][2]
        onde[k] = {"existe": True, "gb": None, "manual": False}
    novo = {"nome": c.get("name") or a["nome"], "plataforma": nome_plat, "genero": genero, "sinopse": sinopse,
            "lancamento": iso(c.get("first_release_date")) or next((g.get("lancamento") for g in retros if g.get("lancamento")), None),
            "desenvolvedora": dev, "fontes": [fonte], "onde_roda": onde, "jogar": {"estado": "quero", "plataforma": None, "loja": None},
            "pesquisa": {"fonte": "igdb", "estado": "igdb", "igdb_id": int(alvo_id), "igdb_nome": c.get("name") or a["nome"], "confianca": 1.0},
            "com_capa": True}
    grupo["novo"] = novo
    return grupo


def main(aplicar=False):
    cfg = retrosync.load_config()
    raiz_lib = Path(cfg["pc"]["library_root"]).expanduser()
    lib = lib_mod.load_library(cloud_sync.library_file(cfg))
    plano = json.loads((RAIZ / "cache" / "retro_moderno_plano.json").read_text())
    existentes = {}
    for g in lib["games"]:
        if orr.eh_retro(g) or g.get("oculto"):
            continue
        p = g.get("pesquisa") or {}
        if p.get("igdb_id"):
            existentes.setdefault(p["igdb_id"], g)
        existentes.setdefault(ig.norm(g["nome"]), g)
    grupos, capas = [], {}
    for aid, a in plano["alvos"].items():
        gr = montar(lib["games"], aid, a, existentes)
        grupos.append(gr)
        capas[len(grupos) - 1] = (a.get("igdb") or {}).get("cover", {}) .get("image_id") if (a.get("igdb") or {}).get("cover") else None
    ports = plano["ports_de_fa"]
    novos = sum(1 for g in grupos if g.get("novo"))
    print(len(grupos), "grupos;", novos, "cards novos;", sum(len(g["entram"]) for g in grupos), "cards retrô absorvidos;", len(ports), "ports de fã")
    r = post("/api/onde-roda/retro-moderno", {"grupos": grupos, "ports": ports, "apply": aplicar})
    print("aplicado" if r["aplicado"] else "simulação", len(r["grupos"]), "grupos;", r["notas_port"], "notas de port")
    if not aplicar:
        return
    por = {g["id"]: g for g in lib["games"]}
    feitos = 0
    for i, f in enumerate(r["grupos"]):
        if not f["criado"]:
            continue
        dest = raiz_lib / f["capa"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        ok = False
        if capas.get(i):
            try:
                with urllib.request.urlopen(f"https://images.igdb.com/igdb/image/upload/t_cover_big/{capas[i]}.jpg", timeout=30) as resp:
                    ok = lib_mod.gravar_png(resp.read(), dest)
            except Exception as e:
                print("capa IGDB falhou", f["nome"], e)
        if not ok:
            for rid in grupos[i]["entram"]:
                cp = por.get(rid, {}).get("capa")
                if cp and (raiz_lib / cp).exists():
                    shutil.copyfile(raiz_lib / cp, dest); ok = True; break
        feitos += ok
        time.sleep(0.1)
    print("capas gravadas:", feitos, "de", sum(1 for f in r["grupos"] if f["criado"]))
    (RAIZ / "cache" / "retro_moderno_aplicado.json").write_text(json.dumps({"grupos": r["grupos"], "plano": grupos}, ensure_ascii=False))


if __name__ == "__main__":
    main("--aplicar" in sys.argv)
