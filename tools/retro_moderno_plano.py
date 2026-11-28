#!/usr/bin/env python3
"""Plano da rodada "retrô com versão moderna" (28/11/2026): separa os casos claros dos duvidosos e busca no IGDB
os dados para criar os cards modernos que ainda não existem. Só lê; grava `cache/retro_moderno_plano.json`.

Claro = casamento >= 0.95, o IGDB lista o console de origem no jogo casado, o item não é só "mesmo nome" e o card não é
tradução/hack. Os 9 de Jogando e os "manter" ficam de fora (ver `proposta_unificacao_removidos.MANTER`).
Port de fã só vale onde NÃO há versão oficial moderna (tabela `PORTS_DE_FA`, fonte = página do projeto)."""
from __future__ import annotations
import json, re, sys, time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ)); sys.path.insert(0, str(RAIZ / "tools"))
import retrosync
from core import onde_igdb as ig, library as lib_mod, cloud_sync
import onde_roda_igdb as oi

RES = RAIZ / "cache" / "retro_moderna.json"
SAIDA = RAIZ / "cache" / "retro_moderno_plano.json"
HACK = re.compile(r"pt-?br|\btrad\b|traduz|hack|\bpatch\b|\bproto|\bbeta\b|\bdemo\b|homebrew|\bmod\b", re.I)
# Ordem de prioridade do card novo: Switch, PS4, Xbox, PC (a mesma de core/onde_roda.PLATAFORMAS).
PLAT_CARD = {"Switch": ("Nintendo Switch", "wishlist:switch", "switch"), "PS4": ("PlayStation 4", "wishlist:psn", "ps4"),
             "Xbox": ("Xbox Series S", "wishlist:xbox", "xbox"), "PC": ("Steam", "wishlist:steam", "pc")}
GENEROS = {"platform": "Plataforma", "role-playing (rpg)": "RPG", "fighting": "Luta", "shooter": "Tiro", "racing": "Corrida",
           "sport": "Esporte", "simulator": "Simulação", "puzzle": "Quebra-cabeças", "strategy": "Estratégia",
           "real time strategy (rts)": "Estratégia", "turn-based strategy (tbs)": "Estratégia", "tactical": "Estratégia",
           "adventure": "Aventura", "hack and slash/beat 'em up": "Briga de rua", "pinball": "Pinball", "music": "Ritmo",
           "card & board game": "Jogo de cartas", "quiz/trivia": "Quiz", "visual novel": "Visual Novel", "point-and-click": "Aventura",
           "arcade": "Ação"}
# Port de fã (PC) para jogos SEM versão oficial moderna. Fonte: página do projeto; confirmado em 28/11/2026.
PORTS_DE_FA = {
    "the legend of zelda ocarina of time": ("Ship of Harkinian", "https://github.com/HarbourMasters/Shipwright", True, "N64"),
    "the legend of zelda majoras mask": ("2 Ship 2 Harkinian", "https://github.com/HarbourMasters/2ship2harkinian", True, "N64"),
    "perfect dark": ("Perfect Dark (port da decompilação)", "https://github.com/fgsfdsfgs/perfect_dark", True, "N64"),
    "the legend of zelda a link to the past": ("zelda3 (reimplementação em C)", "https://github.com/snesrev/zelda3", True, "SFC"),
    "super mario world": ("smw (reimplementação em C)", "https://github.com/snesrev/smw", True, "SFC"),
    "metroid ii return of samus": ("AM2R - Another Metroid 2 Remake (remake de fã, não precisa da ROM)",
                                   "https://sourceforge.net/app/am2r-another-metroid-2-remake/", False, "GB"),
}


def eh_hack(g):
    return bool(HACK.search(g["nome"]) or any(HACK.search(n) for n in g.get("nomes_alt", [])))


def codigo_rom(g):
    return next((f[4:] for f in g.get("fontes") or [] if f.startswith("rom:")), None)


def melhor_plataforma(plats):
    for p in ("Switch", "PS4", "Xbox", "PC"):
        if p in plats:
            return p
    return None


def main():
    cfg = retrosync.load_config()
    lib = lib_mod.load_library(cloud_sync.library_file(cfg))
    por = {g["id"]: g for g in lib["games"]}
    res = json.loads(RES.read_text())["resultados"]
    claros, duvidas, ports, sem_nada = {}, [], [], []
    for gid, r in res.items():
        g = por.get(gid)
        if not g:
            continue
        nome_norm = ig.norm(g["nome"])
        if r["estado"] != "igdb" or not r.get("itens"):
            fa = PORTS_DE_FA.get(nome_norm)
            if fa and r["estado"] == "igdb" and codigo_rom(g) == fa[3]:
                ports.append({"id": gid, "nome": g["nome"], "projeto": fa[0], "url": fa[1], "precisa_rom": fa[2]})
            else:
                sem_nada.append(gid)
            continue
        m = r["itens"][0]
        motivos = []
        if r["sim"] < 0.95: motivos.append(f"casamento fraco com {r['igdb_nome']!r} ({r['sim']})")
        if m["tipo"] == "mesmonome": motivos.append("só o nome é igual (sem relação no IGDB)")
        if not r.get("origem_ok", True): motivos.append("o IGDB não lista o console do card no jogo casado")
        if eh_hack(g): motivos.append("tradução/hack/protótipo: a versão moderna não o substitui")
        if motivos:
            duvidas.append({"id": gid, "nome": g["nome"], "alvo": m["nome"], "motivos": motivos})
            continue
        claros.setdefault(m["igdb_id"], {"nome": m["nome"], "tipo": m["tipo"], "plats": set(), "cards": []})
        c = claros[m["igdb_id"]]
        c["plats"].update(m["plats"]); c["cards"].append(gid)
        if m["tipo"] in ("remake", "remaster") and c["tipo"] in ("port", "colecao", "versao"):
            c["tipo"] = m["tipo"]
    alvos = sorted(claros)
    print(len(alvos), "alvos;", sum(len(c["cards"]) for c in claros.values()), "cards claros;", len(duvidas), "dúvidas;",
          len(ports), "ports de fã", flush=True)
    det = {}
    for i in range(0, len(alvos), 50):
        lote = alvos[i:i + 50]
        for c in oi.q("games", "fields name,summary,first_release_date,game_type,genres.name,cover.image_id,"
                      "involved_companies.developer,involved_companies.company.name,platforms,release_dates.platform,"
                      f"release_dates.date; where id = ({','.join(map(str, lote))}); limit 50;"):
            det[c["id"]] = c
    filhos = {}
    for n, iid in enumerate(alvos, 1):
        if (det.get(iid) or {}).get("game_type") in (3, 13):
            filhos[iid] = [{"id": f["id"], "name": f["name"], "platforms": f.get("platforms"),
                            "release_dates": f.get("release_dates"), "origens": [{k: o.get(k) for k in ("name", "platforms", "release_dates")}
                                                                                  for o in f.get("origens") or []]}
                           for f in oi.filhos_da_colecao(iid)]
        if n % 40 == 0:
            print(f"filhos {n}/{len(alvos)}", flush=True)
    out = {"gerado": time.strftime("%Y-%m-%d %H:%M"), "alvos": {str(i): {**{k: (sorted(v) if isinstance(v, set) else v) for k, v in c.items()},
                                                                         "igdb": det.get(i), "filhos": filhos.get(i)}
                                                                 for i, c in claros.items()},
           "duvidas": duvidas, "ports_de_fa": ports, "sem_nada": sem_nada}
    SAIDA.write_text(json.dumps(out, ensure_ascii=False))
    print("pronto")


if __name__ == "__main__":
    main()
