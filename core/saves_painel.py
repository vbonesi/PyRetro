"""Mais › Saves: a situação de cada jogo no PC, no celular e na nuvem, num lugar só (B2 do 1.1).

`cloud_sync` trabalha arquivo por arquivo. Aqui os arquivos viram jogos: o nome vem do próprio arquivo (RetroArch), do
serial (PSP e PS2) ou do cartão de memória. O que não é save de jogo (configuração de emulador, pasta interna do Dolphin,
`Backup`) vai para um grupo à parte, sem sumir. Só leitura: resolver, restaurar e fixar ficam no motor.
"""

import re

from core import cloud_sync, consoles, saves_conjunto, serials

_ESTADO = re.compile(r"\.state(?:\d+|\.auto)?(?:\.png)?$", re.I)
_SERIAL = re.compile(r"^([A-Z]{4})[-_]?(\d{5})")
# Pior primeiro: é o que o jogo mostra quando os arquivos dele divergem, e a ordem da lista.
ORDEM = ["conflict", "pull", "forget", "push", "local", "same"]


def _por_serial(console: str, nome: str) -> tuple:
    m = _SERIAL.match(nome)
    if not m:
        return nome, nome
    serial = f"{m[1]}-{m[2]}"
    return serial, serials.cached_index().get(console, {}).get(serial) or serial


def jogo_de(path: str) -> dict:
    """{chave, nome, code, label} do jogo dono do arquivo; `code` vazio = não é save de um jogo."""
    partes = path.split("/")
    topo, arquivo = partes[0], partes[-1]
    if topo in ("saves", "states") and len(partes) >= 2:
        code = partes[1] if len(partes) > 2 else ""
        label = _ESTADO.sub("", arquivo) if topo == "states" else arquivo.rsplit(".", 1)[0]
        if len(partes) == 2 or code in consoles.FILTRO_CODES:
            return {"chave": f"{code}:{label}", "nome": label, "code": code or "?", "label": label}
    elif topo == "PPSSPP" and len(partes) > 2 and partes[1] in ("SAVEDATA", "PPSSPP_STATE"):
        serial, nome = _por_serial("PSP", partes[2])
        return {"chave": f"PSP:{serial}", "nome": nome, "code": "PSP", "label": ""}
    elif topo == "PS2" and len(partes) == 3 and partes[1] == "sstates":
        serial, nome = _por_serial("PS2", arquivo)
        return {"chave": f"PS2:{serial}", "nome": nome, "code": "PS2", "label": ""}
    elif topo == "PS2" and len(partes) == 3 and partes[1] == "memcards":
        nome = arquivo.rsplit(".", 1)[0]
        return {"chave": f"PS2:{arquivo}", "nome": f"Memory card {nome}", "code": "PS2", "label": ""}
    grupo = f"{topo} · {partes[1]}" if len(partes) > 2 else topo
    return {"chave": f"outros:{grupo}", "nome": grupo, "code": "", "label": ""}


def nome_do_aparelho(device: str, proprio: str) -> str:
    if device == proprio:
        return "Este PC"
    return "Celular" if device.startswith(("android", "celular")) else device


def painel(cfg, store=None, nuvem=True) -> dict:
    """{jogos, outros, contagem, unreadable}. Com `nuvem=False` (sem rede ou sem nuvem) mostra só o que está neste PC."""
    if nuvem:
        motores, planos = cloud_sync.planos(cfg, store, include_same=True)
    else:
        motores = cloud_sync.engines(cfg, store or object())
        planos = [
            [{"path": p, "action": "local", "local": sha, "heads": {}} for p, sha in m.local_files().items()]
            for m in motores
        ]
    grupos: dict = {}
    for motor, plano in zip(motores, planos):
        for item in plano:
            path, dono = item["path"], jogo_de(item["path"])
            jogo = grupos.setdefault(dono["chave"], {**dono, "arquivos": []})
            jogo["arquivos"].append(_arquivo(motor, item, path))
        for pasta in {saves_conjunto.pasta_de(i["path"]) for i in plano if i["action"] == "conflict"} - {None}:
            dela = [i for i in plano if saves_conjunto.pasta_de(i["path"]) == pasta]
            grupos[jogo_de(dela[0]["path"])["chave"]].setdefault("conflitos", {})[pasta] = [
                {**lado, "aparelhos": sorted({nome_do_aparelho(d, motor.device) for d in lado["devices"]})}
                for lado in saves_conjunto.lados(saves_conjunto.com_datas(motor, dela))
            ]
    jogos = sorted(grupos.values(), key=lambda j: j["nome"].casefold())
    for jogo in jogos:
        jogo["arquivos"].sort(key=lambda a: (ORDEM.index(a["action"]), a["path"]))
        jogo["situacao"] = jogo["arquivos"][0]["action"]
        jogo["quando"] = max((a["quando"] for a in jogo["arquivos"]), default=0)
    jogos.sort(key=lambda j: (ORDEM.index(j["situacao"]), -j["quando"]))
    contagem = {s: sum(j["situacao"] == s for j in jogos) for s in ORDEM}
    return {
        "jogos": [j for j in jogos if j["code"]],
        "outros": [j for j in jogos if not j["code"]],
        "contagem": {s: n for s, n in contagem.items() if n},
        "unreadable": cloud_sync._ilegiveis(motores) if nuvem else [],
    }


def _arquivo(motor, item, path) -> dict:
    """Uma linha da ficha: o que há neste PC, o que há na nuvem e o último envio de cada aparelho."""
    try:
        stat = (motor.root / path).stat() if item["local"] else None
    except OSError:  # sumiu entre a leitura e agora
        stat = None
    apagadas, versoes, envios = set(item.get("deletedHeads") or []), {}, []
    for device, manifesto in motor.last_manifests.items():
        entrada = manifesto["files"].get(path)
        if not isinstance(entrada, dict) or not isinstance(entrada.get("sha256"), str):
            continue
        sha = entrada["sha256"]
        try:
            at = float(entrada.get("at") or 0)
        except (TypeError, ValueError):
            at = 0.0
        nome = nome_do_aparelho(device, motor.device)
        envios.append(
            {"aparelho": nome, "at": at, "atual": sha in item["heads"], "apagado": bool(entrada.get("deleted"))}
        )
        if sha in item["heads"]:
            v = versoes.setdefault(
                sha, {"sha": sha, "aparelhos": [], "at": 0.0, "size": entrada.get("size"), "apagada": sha in apagadas}
            )
            v["aparelhos"].append(nome)
            v["at"] = max(v["at"], at)
    local = {"sha": item["local"], "size": stat.st_size, "mtime": stat.st_mtime} if stat else None
    return {
        "path": path,
        "pasta": saves_conjunto.pasta_de(path),  # PSP: restaura e fixa a pasta inteira
        "group": motor.group,
        "action": item["action"],
        "local": local,
        "heads": sorted(item["heads"]),
        "nuvem": sorted(versoes.values(), key=lambda v: -v["at"]),
        "envios": sorted(envios, key=lambda e: -e["at"]),
        "quando": max([local["mtime"] if local else 0.0, *(e["at"] for e in envios)]),
    }
