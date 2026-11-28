#!/usr/bin/env python3
"""Os 76 removidos (F5) cuja versão moderna não era card (28/11/2026): cria o card moderno e une o antigo dentro.
Lê a lista do TXT em ~/Downloads (seção "SEM CARD MODERNO"), resolve o jogo no IGDB pelo nome e usa a mesma montagem de
`retro_moderno_aplicar` (sinopse/gênero/capa do card antigo; coleção ganha sinopse com os jogos de dentro).
[?] (não aplica): "retrocompatível, conferir" (Xbox 360), card que já é de Switch, coleção que não lista o jogo.
Sem --aplicar só simula e escreve a lista dos [?]."""
from __future__ import annotations
import json, re, sys
from pathlib import Path
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ)); sys.path.insert(0, str(RAIZ / "tools"))
import retrosync
from core import library as lib_mod, cloud_sync, onde_igdb as ig, onde_roda as orr, edicoes
import onde_roda_igdb as oi
import retro_moderno_aplicar as A

TXT = Path("~/Downloads/PyRetro - unificação dos removidos.txt").expanduser()
TIPOS = {"remake": "remake", "remaster": "remaster", "port": "port", "coleção": "colecao"}
PLAT = {6: "PC", 130: "Switch", 48: "PS4", 49: "Xbox", 169: "Xbox"}
CAMPOS = ("name,summary,first_release_date,game_type,genres.name,cover.image_id,involved_companies.developer,"
          "involved_companies.company.name,platforms")


def main(aplicar=False):
    cfg = retrosync.load_config()
    lib = lib_mod.load_library(cloud_sync.library_file(cfg))
    linhas = TXT.read_text().split("== SEM CARD MODERNO NO BANCO")[1].splitlines()
    por_nome = {(g["nome"], g.get("plataforma")): g for g in lib["games"] if not orr.eh_retro(g)}
    alvos, duvidas = {}, []
    for ln in linhas:
        partes = [x.strip() for x in ln.split(" | ")]
        if len(partes) != 4:
            continue
        nome, plat, alvo_txt, _ = partes
        g = por_nome.get((nome, plat))
        m = re.match(r"(.*) \((remake|remaster|port|coleção), ([^)]*)\)(.*)$", alvo_txt)
        if not g or not m:
            duvidas.append((nome, alvo_txt, "card ou alvo não reconhecido")); continue
        tnome, tipo = m.group(1), TIPOS[m.group(2)]
        if "retrocompatível" in m.group(4):
            duvidas.append((nome, alvo_txt, "só roda por retrocompatibilidade (Xbox 360)")); continue
        if plat == "Nintendo Switch":
            duvidas.append((nome, alvo_txt, "o card já é de Switch (jogo moderno)")); continue
        r = oi.q("games", f'fields {CAMPOS}; where name = "{oi.esc(tnome)}" & platforms = (6,130,48,49,169); limit 10;')
        r = sorted(r, key=lambda c: (c.get("game_type") not in (3, 13, 8, 9, 11, 0), -(c.get("total_rating_count") or 0)))
        c = next((c for c in r if ig.norm(c["name"]) == ig.norm(tnome)), None)
        if not c:
            duvidas.append((nome, alvo_txt, "não achei o jogo no IGDB pelo nome")); continue
        a = alvos.setdefault(c["id"], {"nome": c["name"], "tipo": tipo, "plats": sorted({PLAT[p] for p in c.get("platforms") or [] if p in PLAT}),
                                       "cards": [], "igdb": c, "filhos": None})
        if tipo == "colecao" and a["filhos"] is None:
            a["filhos"] = [{"id": f["id"], "name": f["name"], "platforms": f.get("platforms"), "release_dates": f.get("release_dates"),
                            "origens": f.get("origens") or []} for f in oi.filhos_da_colecao(c["id"])]
        a["cards"].append(g["id"])
    for iid, a in list(alvos.items()):
        if a["tipo"] == "colecao":
            chaves = {edicoes._chave_jogo(f["name"]) for f in a["filhos"] or []}
            for cid in list(a["cards"]):
                g = next(x for x in lib["games"] if x["id"] == cid)
                if edicoes._chave_jogo(g["nome"]) not in chaves:
                    duvidas.append((g["nome"], a["nome"], "a coleção não lista este jogo no IGDB")); a["cards"].remove(cid)
        if not a["cards"]:
            del alvos[iid]
    absorvidos = {i for a in alvos.values() for i in a["cards"]}
    existentes = {}
    for g in lib["games"]:
        if not orr.eh_retro(g) and not g.get("oculto") and g["id"] not in absorvidos:
            existentes.setdefault(ig.norm(g["nome"]), g)
    grupos = []
    for iid, a in alvos.items():
        gr = A.montar(lib["games"], iid, a, existentes)
        gr["sem_rom"] = True
        grupos.append(gr)
    print(len(grupos), "grupos;", sum(len(g["entram"]) for g in grupos), "cards antigos;", len(duvidas), "[?]")
    r = A.post("/api/onde-roda/retro-moderno", {"grupos": grupos, "apply": aplicar})
    print("aplicado" if r["aplicado"] else "simulação", len(r["grupos"]))
    if aplicar:
        import shutil, time, urllib.request
        raiz = Path(cfg["pc"]["library_root"]).expanduser(); por = {g["id"]: g for g in lib["games"]}; ok_n = 0
        for gr, f in zip(grupos, r["grupos"]):
            if not f["criado"]:
                continue
            dest = raiz / f["capa"]; dest.parent.mkdir(parents=True, exist_ok=True); ok = False
            cv = (alvos_por_nome(alvos, f["nome"]) or {}).get("igdb", {}).get("cover")
            if cv:
                try:
                    with urllib.request.urlopen(f"https://images.igdb.com/igdb/image/upload/t_cover_big/{cv['image_id']}.jpg", timeout=30) as resp:
                        ok = lib_mod.gravar_png(resp.read(), dest)
                except Exception as e:
                    print("capa IGDB falhou", f["nome"], e)
            if not ok:
                for rid in gr["entram"]:
                    cp = por.get(rid, {}).get("capa")
                    if cp and (raiz / cp).exists():
                        shutil.copyfile(raiz / cp, dest); ok = True; break
            ok_n += ok
        print("capas:", ok_n)
    with TXT.open("a") as f:
        f.write("\n\n== 76 SEM CARD: APLICAÇÃO (28/11/2026) ==\n" + (f"Aplicados: {len(grupos)} cards modernos criados/usados, {sum(len(g['entram']) for g in grupos)} cards antigos unidos.\n" if aplicar else "(simulação)\n")
                + "NÃO aplicados ([?]):\n" + "\n".join(f"{a} | {b} | {c}" for a, b, c in duvidas) + "\n") if aplicar else None


def alvos_por_nome(alvos, nome):
    return next((a for a in alvos.values() if a["nome"] == nome or (a["igdb"] or {}).get("name") == nome), None)


if __name__ == "__main__":
    main("--aplicar" in sys.argv)
