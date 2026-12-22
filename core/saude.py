"""
Saúde do acervo (1.1, B3): reconhece as ROMs de cartucho do Drive pelo MD5 e aponta o que merece ser olhado. Só lê.

O Drive já informa o MD5 de cada arquivo, então a maioria não precisa ser baixada. Só se lê o conteúdo dos formatos em que
o arquivo traz algo além da ROM (cabeçalho iNES, copiador de SNES, `.smd`, ordem de bytes do N64) e o começo dos outros,
para conferir a assinatura do console. O resultado fica guardado por MD5: a segunda rodada só olha o que mudou.

As listas são as da libretro-database (No-Intro, TOSEC, hacks e homebrew). Medido em 22/12/2026: só 37% do acervo é
reconhecido, porque quase todo o resto é tradução de fã que nenhuma lista cataloga. Por isso "não reconhecida" é
informação, nunca problema; problema é o que a própria ROM denuncia (zerada, cortada, sem a assinatura do console).
"""

import hashlib
import json
import re
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from core import heavy_roms
from core.arquivos import gravar_atomico
from core.nomes import compacta

BASE = "https://raw.githubusercontent.com/libretro/libretro-database/master/metadat/"
GRUPOS = ("no-intro", "tosec", "hacks", "homebrew")  # ordem de preferência: o dump original vence a tradução
SISTEMAS = {
    "FC": "Nintendo - Nintendo Entertainment System",
    "SFC": "Nintendo - Super Nintendo Entertainment System",
    "GB": "Nintendo - Game Boy",
    "GBC": "Nintendo - Game Boy Color",
    "GBA": "Nintendo - Game Boy Advance",
    "N64": "Nintendo - Nintendo 64",
    "MD": "Sega - Mega Drive - Genesis",
    "SMS": "Sega - Master System - Mark III",
    "GG": "Sega - Game Gear",
    "PCE": "NEC - PC Engine - TurboGrafx 16",
}
VALIDADE_S = 30 * 24 * 3600
VERSAO = 1  # muda quando a análise muda: descarta o que está guardado por MD5
COMECO = 1024
_ROM = re.compile(r'rom \( name "?(.*?)"? size (\d+) .*?md5 "?([0-9A-Fa-f]{32})')
_LOGO_GB = bytes.fromhex("CEED6666CC0D000B03730083000C000D")
_N64 = {b"\x80\x37\x12\x40": 1, b"\x37\x80\x40\x12": 2, b"\x40\x12\x37\x80": 4}


# --- listas ------------------------------------------------------------------
def baixar_listas(pasta, abrir=urllib.request.urlopen, agora=time.time) -> list:
    """Baixa as listas ausentes ou com mais de 30 dias; devolve as que falharam (a cópia antiga continua valendo)."""
    pasta.mkdir(parents=True, exist_ok=True)

    def uma(par):
        grupo, code = par
        destino = pasta / f"{grupo}-{code}.dat"
        if destino.is_file() and agora() - destino.stat().st_mtime < VALIDADE_S:
            return None
        url = BASE + grupo + "/" + urllib.parse.quote(SISTEMAS[code] + ".dat")
        try:
            with abrir(urllib.request.Request(url, headers={"User-Agent": "PyRetro"}), timeout=60) as resposta:
                dados = resposta.read()
        except urllib.error.HTTPError as erro:
            if erro.code == 404:  # nem todo sistema tem lista em todo grupo; o vazio evita perguntar de novo
                destino.write_bytes(b"")
                return None
            return destino.name
        except OSError:
            return destino.name
        gravar_atomico(destino, dados)
        return None

    with ThreadPoolExecutor(5) as grupo:
        return [f for f in grupo.map(uma, [(g, c) for g in GRUPOS for c in SISTEMAS]) if f]


def indice(pasta) -> dict:
    """{md5: [(grupo, código, nome)]}, na ordem de GRUPOS."""
    out: dict = {}
    for grupo in GRUPOS:
        for code in SISTEMAS:
            try:
                texto = (pasta / f"{grupo}-{code}.dat").read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for nome, _tamanho, md5 in _ROM.findall(texto):
                out.setdefault(md5.lower(), []).append((grupo, code, nome.rsplit(".", 1)[0]))
    return out


# --- leitura do Drive ----------------------------------------------------------
def _rclone(args, timeout):
    r = subprocess.run(["rclone", *args], capture_output=True, timeout=timeout)
    if r.returncode != 0:
        raise OSError("o rclone não conseguiu ler o Drive")
    return r.stdout


def listar(cfg: dict) -> list:
    """[{code, name, size, md5}] das ROMs de cartucho no Drive. Falha levanta erro: vazio pareceria acervo sumido."""
    rc = heavy_roms._rclone_cfg(cfg)
    filtros = [x for code in SISTEMAS for x in ("--include", f"/{code}/*")]
    bruto = json.loads(
        _rclone(
            [
                "lsjson",
                "-R",
                "--files-only",
                "--hash",
                "--hash-type",
                "md5",
                "--no-modtime",
                "--no-mimetype",
                *filtros,
                f"{rc['remote']}:{rc['drive_roms_root']}",
            ],
            180,
        )
    )
    exts = {c: {e.lower().lstrip(".") for e in (cfg.get("systems", {}).get(c) or {}).get("exts", [])} for c in SISTEMAS}
    out = []
    for e in bruto:
        code, _, nome = e["Path"].partition("/")
        md5 = (e.get("Hashes") or {}).get("md5")
        if md5 and "/" not in nome and nome.rsplit(".", 1)[-1].lower() in exts.get(code, ()):
            out.append({"code": code, "name": nome, "size": e["Size"], "md5": md5.lower()})
    return out


def ler(cfg: dict, rom: dict, tudo: bool) -> bytes:
    rc = heavy_roms._rclone_cfg(cfg)
    caminho = f"{rc['remote']}:{rc['drive_roms_root']}/{rom['code']}/{rom['name']}"
    return _rclone(["cat", caminho] if tudo else ["cat", "--count", str(COMECO), caminho], 180)


# --- análise de uma ROM --------------------------------------------------------
def precisa_inteira(rom: dict) -> bool:
    ext = rom["name"].rsplit(".", 1)[-1].lower()
    return rom["code"] in ("FC", "N64") or ext == "smd" or rom["size"] % 1024 == 512


def variantes(code: str, dados: bytes) -> list:
    """O conteúdo como as listas o descrevem: sem cabeçalho e na ordem de bytes original."""
    out = []
    if dados[:4] == b"NES\x1a":
        out.append(dados[16 + (512 if dados[6] & 4 else 0) :])
    elif len(dados) % 1024 == 512:
        out.append(dados[512:])
    passo = _N64.get(dados[:4]) if code == "N64" else None
    if passo and passo > 1:
        certo = bytearray(len(dados) - len(dados) % 4)
        for i in range(passo):
            certo[i::passo] = dados[passo - 1 - i : len(certo) : passo]
        out.append(bytes(certo))
    if code == "MD" and len(dados) % 16384 == 512:  # .smd: blocos de 16 KiB com os bytes ímpares na frente
        plano = bytearray()
        for i in range(512, len(dados), 16384):
            bloco, par = dados[i : i + 16384], bytearray(16384)
            par[1::2], par[0::2] = bloco[:8192], bloco[8192:]
            plano += par
        out.append(bytes(plano))
    return out


def problema(code: str, tamanho: int, dados: bytes) -> str | None:
    """O que a própria ROM denuncia; `dados` pode ser só o começo. Na dúvida, nada: tradução muda soma e tamanho."""
    if tamanho == 0:
        return "arquivo vazio"
    if not any(dados):
        return "começo zerado: envio incompleto?"
    if code == "FC":
        if dados[:4] not in (b"NES\x1a", b"UNIF", b"FDS\x1a") and dados[1:15] != b"*NINTENDO-HVC*":
            return "sem a assinatura de NES"
        if dados[:4] == b"NES\x1a" and dados[7] & 0x0C != 8:
            esperado = 16 + (512 if dados[6] & 4 else 0) + dados[4] * 16384 + dados[5] * 8192
            if tamanho < esperado:
                return f"cortada: faltam {esperado - tamanho} bytes"
    elif code in ("GB", "GBC") and dados[0x104:0x114] != _LOGO_GB:
        return "sem a assinatura de Game Boy"
    elif code == "GBA" and dados[0xB2:0xB3] != b"\x96":
        return "sem a assinatura de Game Boy Advance"
    elif code == "N64" and dados[:4] not in _N64:
        return "sem a assinatura de Nintendo 64"
    elif code == "MD" and tamanho % 1024 != 512 and b"SEGA" not in dados[0x100:0x110]:
        return "sem a assinatura de Mega Drive"
    return None


def analisar(rom: dict, dados: bytes) -> dict:
    """O que se guarda por MD5: os hashes alternativos e o problema, se houver."""
    inteira = len(dados) == rom["size"]
    return {
        "alternativos": [hashlib.md5(v).hexdigest() for v in variantes(rom["code"], dados)] if inteira else [],
        "problema": problema(rom["code"], rom["size"], dados),
    }


# --- rodada completa -------------------------------------------------------------
def _guardado(caminho) -> dict:
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        return dados["roms"] if dados.get("versao") == VERSAO else {}
    except (OSError, ValueError, KeyError, AttributeError):
        return {}


def conferir(cfg, pasta, avisar=lambda feito, total: None, listar=listar, ler=ler, baixar=baixar_listas) -> dict:
    """Confere o acervo e grava o resultado em `pasta/resultado.json`; devolve o mesmo dicionário."""
    falhas_listas = baixar(pasta)
    listas, roms, caminho = indice(pasta), listar(cfg), pasta / "roms.json"
    if not listas:
        raise OSError("não consegui baixar as listas de ROMs; confira a internet")
    antes = _guardado(caminho)
    # A chave leva o sistema: o mesmo arquivo em outra pasta tem outra assinatura esperada.
    chave = lambda r: f"{r['code']}:{r['md5']}"  # noqa: E731
    guardado = {chave(r): antes[chave(r)] for r in roms if chave(r) in antes}
    # MD5 conhecido já diz o que é e que está inteira: não precisa ler (cada leitura custa segundos no Drive).
    novas, ilegiveis = [r for r in roms if chave(r) not in guardado and r["md5"] not in listas], 0

    def guardar():
        gravar_atomico(caminho, json.dumps({"versao": VERSAO, "roms": guardado}))

    def uma(rom):
        try:
            return rom, analisar(rom, ler(cfg, rom, precisa_inteira(rom)))
        except (OSError, subprocess.TimeoutExpired):
            return rom, None

    with ThreadPoolExecutor(8) as grupo:
        for n, (rom, analise) in enumerate(grupo.map(uma, novas), 1):
            if analise is None:
                ilegiveis += 1  # não guarda: tenta de novo na próxima
            else:
                guardado[chave(rom)] = analise
            if n % 50 == 0:
                guardar()  # a primeira rodada leva minutos: interrompida, continua daqui
            avisar(n, len(novas))
    guardar()
    resultado = {
        "quando": time.time(),
        "ilegiveis": ilegiveis,
        "listas_com_falha": falhas_listas,
        "roms": [avaliar(r, guardado.get(chave(r)), listas) for r in roms],
    }
    gravar_atomico(pasta / "resultado.json", json.dumps(resultado, ensure_ascii=False))
    return resultado


def avaliar(rom: dict, analise: dict | None, listas: dict) -> dict:
    """Acrescenta à ROM: `tipo` (original, variante ou None), `nome` da lista, `sistema` se for de outro e `problema`."""
    analise = analise or {}
    achados = next((listas[m] for m in [rom["md5"], *analise.get("alternativos", [])] if m in listas), [])
    daqui = [a for a in achados if a[1] == rom["code"]]
    out = {**rom, "tipo": None, "nome": None, "sistema": None, "problema": analise.get("problema")}
    if achados:
        grupo, code, nome = (daqui or achados)[0]
        # TOSEC marca entre colchetes o que não é o dump original ([tr pt], [h], [b]).
        out["tipo"] = "original" if grupo == "no-intro" or (grupo == "tosec" and "[" not in nome) else "variante"
        out["nome"], out["sistema"] = nome, None if daqui else code
    if achados:
        out["problema"] = None  # hash conhecido prova que o arquivo está inteiro
    return out


def ultimo(pasta) -> dict | None:
    try:
        dados = json.loads((pasta / "resultado.json").read_text(encoding="utf-8"))
        return dados if isinstance(dados.get("roms"), list) else None
    except (OSError, ValueError, AttributeError):
        return None


def resumo(resultado: dict | None, catalogo: list, biblioteca: list) -> dict:
    """O que a página mostra. As pendências de cadastro vêm do catálogo da TV e valem mesmo sem conferência.
    `biblioteca` são os cartões completos: coletânea que só está nos Desejados não aparece no catálogo."""

    def item(code, nome, detalhe=""):
        return {"code": code, "nome": nome, "detalhe": detalhe}

    # ROM de uma edição (Aladdin de SNES num cartão de Mega Drive, jogo de coletânea) não tem cartão próprio, e está certo.
    em_edicao = {
        (e.get("rom"), compacta(e.get("nome") or ""))
        for jogo in biblioteca
        for e in jogo.get("edicoes") or []
        if e.get("rom")
    }
    sem_rom, sem_card, sem_capa = [], [], []
    for jogo in catalogo:
        code, tracking = jogo.get("code"), jogo.get("tracking") or {}
        if not code:
            continue
        if jogo.get("driveName") or jogo.get("local"):
            if not jogo.get("id") and (f"rom:{code}", compacta(jogo["name"])) not in em_edicao:
                sem_card.append(item(code, jogo["name"]))
            if not jogo.get("cover"):
                sem_capa.append(item(code, jogo["name"]))
        elif f"rom:{code}" in (tracking.get("fontes") or []):
            sem_rom.append(item(code, jogo["name"]))
    out = {"quando": None, "sistemas": [], "ilegiveis": 0, "secoes": []}
    secoes = []
    if resultado:
        roms = resultado["roms"]
        out.update(quando=resultado["quando"], ilegiveis=resultado["ilegiveis"])
        for code in SISTEMAS:
            daqui = [r for r in roms if r["code"] == code]
            if daqui:
                out["sistemas"].append(
                    {
                        "code": code,
                        "total": len(daqui),
                        "original": sum(r["tipo"] == "original" for r in daqui),
                        "variante": sum(r["tipo"] == "variante" for r in daqui),
                        "problemas": sum(bool(r["problema"] or r["sistema"]) for r in daqui),
                    }
                )
        iguais: dict = {}
        for r in roms:
            if r["nome"]:
                iguais.setdefault((r["code"], r["nome"]), []).append(r["name"])
        secoes += [
            (
                "suspeitas",
                "ROMs com suspeita de defeito",
                [item(r["code"], r["name"], r["problema"]) for r in roms if r["problema"]],
            ),
            (
                "sistema",
                "ROMs no sistema errado",
                [item(r["code"], r["name"], f"é de {r['sistema']}: {r['nome']}") for r in roms if r["sistema"]],
            ),
            (
                "repetidas",
                "ROMs repetidas",
                [item(c, " = ".join(n), nome) for (c, nome), n in iguais.items() if len(n) > 1],
            ),
        ]
    secoes += [
        ("sem_rom", "Cartões sem a ROM no Drive", sem_rom),
        ("sem_card", "ROMs sem cartão na Biblioteca", sem_card),
        ("sem_capa", "ROMs sem capa", sem_capa),
    ]
    out["secoes"] = [
        {"id": i, "titulo": t, "itens": sorted(x, key=lambda y: (y["code"], y["nome"].lower()))} for i, t, x in secoes
    ]
    return out


def selos(dados: dict) -> dict:
    """{código: {estado, texto}} para os cartões de Sistemas, a partir de `resumo`. Vermelho só para o arquivo; pendência
    de cadastro é amarela; verde só para sistema conferido. Sem conferência nem pendência, o cartão fica sem selo."""
    motivos: dict = {}
    for secao in dados["secoes"]:
        for i in secao["itens"]:
            grave = secao["id"] in ("suspeitas", "sistema")
            conta = motivos.setdefault(i["code"], {True: 0, False: 0})
            conta[grave] += 1
    out = {s["code"]: {"estado": "ok", "texto": "ROMs sem problema"} for s in dados["sistemas"]}
    for code, conta in motivos.items():
        if conta[True]:
            out[code] = {"estado": "problema", "texto": f"{conta[True]} ROM(s) com suspeita de defeito"}
        else:
            out[code] = {"estado": "atencao", "texto": f"{conta[False]} pendência(s) em Saúde do acervo"}
    return out
