"""Ports de fã do RecompLauncher (RL1 do plano de 08/12/2026): só leitura dos arquivos dele.

O RecompLauncher (AppImage) guarda em ``~/.local/share/com.recomplauncher.app`` o catálogo de ports
(``cache/pc-catalog.json``) e a lista de instalados (``library.json``, chave ``installed``). O PyRetro só lê os dois,
sem rede: sem o app instalado, tudo volta vazio e sem erro.

- Casamento confiável só pelo ID do IGDB (``about.igdb`` no catálogo, ``pesquisa.igdb_id`` no cartão).
- Por nome vira "dúvida" (``duvidas``): o Victor decide na página de Ferramentas (RL2).
- Um port por jogo: com Linux primeiro, depois mais estrelas. O catálogo repete jogos.
- Port de recompilação não substitui a ROM: nada aqui apaga ROM, save ou cartão.

O resumo de um port (``resumo``) é o que vai ao modo TV e, quando o Victor confirma, ao campo ``port_recomp`` do cartão
(chega ao celular pela sincronização da Biblioteca): ``{id, nome, linux, android, pacote, instalado}``.
"""
from __future__ import annotations

import json
import threading
from pathlib import Path

from core import library as library_mod

PASTA = Path.home() / ".local/share/com.recomplauncher.app"
_cache: dict = {}
_lock = threading.Lock()
# Campos do resumo guardados no cartão; `instalado` é só do PC e não vai para o banco.
CAMPOS_CARTAO = ("id", "nome", "linux", "android", "android_id", "pacote")


def _ler_json(path: Path):
    try:
        st = path.stat()
    except OSError:
        return None
    chave = (str(path), st.st_mtime_ns, st.st_size)
    with _lock:
        if chave in _cache:
            return _cache[chave]
    try:
        dado = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    with _lock:
        for velho in [k for k in _cache if k[0] == str(path)]:
            del _cache[velho]
        _cache[chave] = dado
    return dado


def carregar(pasta: Path | None = None) -> dict:
    """{"ports": [...], "instalados": {id: registro}}; vazio se o RecompLauncher não estiver no PC."""
    pasta = Path(pasta or PASTA)
    catalogo = _ler_json(pasta / "cache/pc-catalog.json")
    biblioteca = _ler_json(pasta / "library.json")
    apps = catalogo.get("apps") if isinstance(catalogo, dict) else None
    substituidos = catalogo.get("replaced") if isinstance(catalogo, dict) else None
    substituidos = set(substituidos) if isinstance(substituidos, dict) else set()
    ports = [a for a in apps or [] if isinstance(a, dict) and isinstance(a.get("id"), str) and a["id"] not in substituidos]
    instalados = biblioteca.get("installed") if isinstance(biblioteca, dict) else None
    return {"ports": ports, "instalados": instalados if isinstance(instalados, dict) else {}}


def _igdb(port: dict):
    valor = (port.get("about") or {}).get("igdb")
    return valor if type(valor) is int and valor > 0 else None


def _sistemas(port: dict) -> set:
    return {s for s in port.get("systems") or [] if isinstance(s, str)}


def _android(port: dict) -> bool:
    return "android" in _sistemas(port) and isinstance(port.get("android_package"), str)


def _ordem(port: dict):
    # Android primeiro (08/12/2026): o Victor joga mais no celular, com controle; depois Linux, depois estrelas.
    estrelas = port.get("stars")
    return (_android(port), "linux" in _sistemas(port), estrelas if isinstance(estrelas, (int, float)) else 0)


def resumo(grupo: list[dict], instalados: set) -> dict:
    """Port escolhido de um jogo (Android primeiro, depois Linux e estrelas) e, à parte, o melhor com Android."""
    # O que o Victor já instalou no RecompLauncher ganha de qualquer outro port do mesmo jogo.
    no_pc = [p for p in grupo if p["id"] in instalados and _sistemas(p) & {"linux", "windows"}]
    # O port do PC tem de rodar no PC (Linux ou Windows pelo Proton); entre esses, o que também tem Android ganha.
    pc = [p for p in grupo if _sistemas(p) & {"linux", "windows"}]
    port = max(no_pc or pc or grupo, key=_ordem)
    andr = max((p for p in grupo if _android(p)),
               key=_ordem, default=None)
    return {"id": port["id"], "nome": str(port.get("name") or port["id"]), "linux": "linux" in _sistemas(port),
            "android": andr is not None, "android_id": andr["id"] if andr else None,
            "pacote": andr["android_package"] if andr else None,
            "instalado": port["id"] in instalados, "segundos": _segundos(instalados.get(port["id"]))}


def _segundos(registro) -> int:
    """Tempo jogado que o próprio RecompLauncher conta (`played_secs`, achado no RL0; formato a conferir no V0)."""
    valor = registro.get("played_secs") if isinstance(registro, dict) else None
    return int(valor) if isinstance(valor, (int, float)) and valor > 0 else 0


def _grupos(dados: dict, chave) -> dict:
    out: dict = {}
    for port in dados["ports"]:
        k = chave(port)
        if k:
            out.setdefault(k, []).append(port)
    return out


def _nomes_port(port: dict) -> set:
    return {library_mod._normalize(n) for n in (port.get("game"), (port.get("about") or {}).get("name"))
            if isinstance(n, str) and n.strip()}


def _igdb_cartao(g: dict):
    valor = (g.get("pesquisa") or {}).get("igdb_id")
    return valor if type(valor) is int and valor > 0 else None


def casar(lib: dict, dados: dict) -> dict:
    """{id do cartão: resumo} dos cartões com port pelo ID do IGDB (os certos)."""
    por_igdb = _grupos(dados, _igdb)
    out = {}
    for g in lib.get("games", []):
        grupo = por_igdb.get(_igdb_cartao(g))
        if grupo and not g.get("oculto"):
            out[g["id"]] = resumo(grupo, dados["instalados"])
    return out


def duvidas(lib: dict, dados: dict) -> list[dict]:
    """Cartões sem casamento pelo IGDB cujo nome bate com o jogo de um port: [{cartao, nome, plataforma, port}]."""
    por_nome: dict = {}
    for port in dados["ports"]:
        for n in _nomes_port(port):
            por_nome.setdefault(n, []).append(port)
    certos = casar(lib, dados)
    out = []
    for g in lib.get("games", []):
        if g["id"] in certos or g.get("oculto") or _so_desejo(g):
            continue
        grupo = por_nome.get(library_mod._normalize(g.get("nome") or ""))
        if grupo:
            out.append({"cartao": g["id"], "nome": g.get("nome"), "plataforma": g.get("plataforma"),
                        "port": resumo(grupo, dados["instalados"])})
    return sorted(out, key=lambda x: (x["nome"] or "").lower())


def _so_desejo(g: dict) -> bool:
    fontes = g.get("fontes") or []
    return bool(fontes) and all(str(f).startswith("wishlist:") for f in fontes)


def do_cartao(g: dict, certos: dict, dados: dict) -> dict | None:
    """Port de um cartão: o casamento pelo IGDB ou o que o Victor confirmou (campo ``port_recomp``), com ``instalado``."""
    if g.get("id") in certos:
        return certos[g["id"]]
    salvo = g.get("port_recomp")
    if isinstance(salvo, dict) and isinstance(salvo.get("id"), str):
        return {**{k: salvo.get(k) for k in CAMPOS_CARTAO}, "instalado": salvo["id"] in dados["instalados"],
                "segundos": _segundos(dados["instalados"].get(salvo["id"]))}
    return None


def anotar(itens: list[dict], lib: dict, dados: dict | None = None) -> list[dict]:
    """Põe ``recomp`` nos itens do catálogo da TV que têm port (pelo ``id`` do cartão)."""
    dados = dados if dados is not None else carregar()
    certos = casar(lib, dados)
    por_id = {g["id"]: g for g in lib.get("games", [])}
    for item in itens:
        g = por_id.get(item.get("id"))
        if g and (r := do_cartao(g, certos, dados)):
            item["recomp"] = r
    return itens


def para_cartao(r: dict) -> dict:
    """O que vai ao banco quando o Victor confirma (sem ``instalado``/``segundos``, que mudam no PC)."""
    return {k: r.get(k) for k in CAMPOS_CARTAO}


def revisao(lib: dict, dados: dict | None = None) -> dict:
    """Página de Ferramentas (RL2): {disponivel, certos: [...], duvidas: [...]}; cada linha diz se já está marcada."""
    dados = dados if dados is not None else carregar()
    por_id = {g["id"]: g for g in lib.get("games", [])}

    def linha(cartao, r):
        g = por_id[cartao]
        salvo = g.get("port_recomp") if isinstance(g.get("port_recomp"), dict) else {}
        return {"cartao": cartao, "nome": g.get("nome"), "plataforma": g.get("plataforma"), "port": r,
                "marcado": bool(g.get("port")) and salvo.get("id") == r["id"],
                # Marca "port" feita à mão (sem dizer qual port): confirmar só acrescenta o port_recomp.
                "manual": bool(g.get("port")) and salvo.get("id") != r["id"]}

    # Os que têm versão para o celular vêm primeiro na revisão.
    ordem = lambda x: (not x["port"].get("android"), (x["nome"] or "").lower())
    certos = sorted((linha(k, r) for k, r in casar(lib, dados).items()), key=ordem)
    return {"disponivel": bool(dados["ports"]), "certos": certos,
            "duvidas": sorted((linha(d["cartao"], d["port"]) for d in duvidas(lib, dados)), key=ordem)}


def marcar(lib: dict, cartoes: list, ligar: bool, dados: dict | None = None) -> int:
    """Confirma (ou desfaz) o port dos cartões: liga ``port`` e grava ``port_recomp``; desfazer tira os dois.

    Só aceita cartões que aparecem na revisão (casamento pelo IGDB ou dúvida por nome); devolve quantos mudaram.
    """
    dados = dados if dados is not None else carregar()
    achados = {**{d["cartao"]: d["port"] for d in duvidas(lib, dados)}, **casar(lib, dados)}
    if not isinstance(cartoes, list) or not all(isinstance(c, str) for c in cartoes):
        raise ValueError("lista de cartões inválida")
    mudou = 0
    for g in lib.get("games", []):
        if g["id"] not in cartoes:
            continue
        if ligar:
            if g["id"] not in achados:
                raise ValueError(f"sem port do RecompLauncher para {g.get('nome')!r}")
            novo = para_cartao(achados[g["id"]])
            if g.get("port") is not True or g.get("port_recomp") != novo:
                g["port"], g["port_recomp"] = True, novo
                mudou += 1
        elif g.get("port") or "port_recomp" in g:
            g["port"] = False
            g.pop("port_recomp", None)
            mudou += 1
    return mudou


# Mesmos caminhos da entrada de Mais › Apps (core/tv_apps.APPIMAGES).
APPIMAGE = ("AppImages/recomplauncher*.appimage", "AppImages/recomplauncher*.AppImage", "AppImages/RecompLauncher*.AppImage")


def comando(port_id: str | None, dados: dict, home: Path | None = None) -> list[str]:
    """argv para abrir o RecompLauncher; com ``port_id`` (instalado), já abre o port (``--play <id>``, achado no RL0).

    O próprio RecompLauncher acha a ROM pelas pastas dele (que apontam para as ROMs do PyRetro), usa o Proton nos
    ports de Windows e conta o tempo. Sem shell: o id vem do catálogo e é conferido aqui.
    """
    from core import tv_apps
    caminho = tv_apps.appimage(APPIMAGE, home)
    if caminho is None:
        raise ValueError("RecompLauncher não encontrado em ~/AppImages")
    if port_id is None:
        return [str(caminho)]
    if not isinstance(port_id, str) or port_id not in dados["instalados"] or not any(p["id"] == port_id for p in dados["ports"]):
        raise ValueError("port não instalado no RecompLauncher")
    return [str(caminho), "--play", port_id]
