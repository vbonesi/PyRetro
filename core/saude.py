"""
Saúde do acervo (1.1, B3): reconhece as ROMs de cartucho do Drive pelo MD5 e aponta o que merece ser olhado. Só lê.

O Drive já informa o MD5 de cada arquivo, então a maioria não precisa ser baixada. Só se lê o conteúdo dos formatos em que
o arquivo traz algo além da ROM (cabeçalho iNES, copiador de SNES, `.smd`, ordem de bytes do N64) e o começo dos outros,
para conferir a assinatura do console. O resultado fica guardado por MD5: a segunda rodada só olha o que mudou.

As listas são as da libretro-database (No-Intro, TOSEC, hacks e homebrew). Medido em 22/12/2026: só 37% do acervo é
reconhecido, porque quase todo o resto é tradução de fã que nenhuma lista cataloga. Por isso "não reconhecida" é
informação, nunca problema; problema é o que a própria ROM denuncia (zerada, cortada, sem a assinatura do console).

Discos: as listas são as do Redump. O ISO se reconhece pelo MD5 do Drive; o CHD é comprimido e precisa ser lido inteiro
(core/chd.py), da cópia deste PC quando é a mesma do Drive, ou baixado para uma pasta temporária e apagado em seguida.

As listas dos consoles que o PyRetro não atende (Saturn, GameCube, DS…) servem só para notar ROM na pasta errada.
As BIOS deste PC são conferidas na mesma rodada (core/bios.py).
"""

import hashlib
import json
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from core import bios as bios_mod
from core import heavy_roms
from core.arquivos import gravar_atomico
from core.nomes import compacta

BASE = "https://raw.githubusercontent.com/libretro/libretro-database/master/"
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
DISCOS = {
    "PS": "Sony - PlayStation",
    "PS2": "Sony - PlayStation 2",
    "PSP": "Sony - PlayStation Portable",
    "PCECD": "NEC - PC Engine CD - TurboGrafx-CD",
}
TODOS = {**SISTEMAS, **DISCOS}
# Só para notar ROM na pasta errada: a chave é o nome que aparece na tela.
OUTROS = {
    "Famicom Disk System": ("no-intro", "Nintendo - Family Computer Disk System"),
    "Satellaview": ("no-intro", "Nintendo - Satellaview"),
    "Sufami Turbo": ("no-intro", "Nintendo - Sufami Turbo"),
    "SG-1000": ("no-intro", "Sega - SG-1000"),
    "SuperGrafx": ("no-intro", "NEC - PC Engine SuperGrafx"),
    "32X": ("no-intro", "Sega - 32X"),
    "Nintendo DS": ("no-intro", "Nintendo - Nintendo DS"),
    "Nintendo DSi": ("no-intro", "Nintendo - Nintendo DSi"),
    "Nintendo 3DS": ("no-intro", "Nintendo - Nintendo 3DS"),
    "Virtual Boy": ("no-intro", "Nintendo - Virtual Boy"),
    "Pokémon Mini": ("no-intro", "Nintendo - Pokemon Mini"),
    "Atari 2600": ("no-intro", "Atari - 2600"),
    "Atari 5200": ("no-intro", "Atari - 5200"),
    "Atari 7800": ("no-intro", "Atari - 7800"),
    "Atari Jaguar": ("no-intro", "Atari - Jaguar"),
    "Atari Lynx": ("no-intro", "Atari - Lynx"),
    "ColecoVision": ("no-intro", "Coleco - ColecoVision"),
    "MSX": ("no-intro", "Microsoft - MSX"),
    "Neo Geo Pocket": ("no-intro", "SNK - Neo Geo Pocket"),
    "Neo Geo Pocket Color": ("no-intro", "SNK - Neo Geo Pocket Color"),
    "WonderSwan": ("no-intro", "Bandai - WonderSwan"),
    "WonderSwan Color": ("no-intro", "Bandai - WonderSwan Color"),
    "Mega-CD": ("redump", "Sega - Mega-CD - Sega CD"),
    "Saturn": ("redump", "Sega - Saturn"),
    "Dreamcast": ("redump", "Sega - Dreamcast"),
    "GameCube": ("redump", "Nintendo - GameCube"),
    "Wii": ("redump", "Nintendo - Wii"),
    "Neo Geo CD": ("redump", "SNK - Neo Geo CD"),
    "PC-FX": ("redump", "NEC - PC-FX"),
    "3DO": ("redump", "The 3DO Company - 3DO"),
    "PS3": ("redump", "Sony - PlayStation 3"),
    "Xbox": ("redump", "Microsoft - Xbox"),
    "Xbox 360": ("redump", "Microsoft - Xbox 360"),
}
# Acessórios e irmãos que o emulador do sistema também abre: ali o arquivo está no lugar certo.
DA_FAMILIA = {
    "Famicom Disk System": "FC",
    "Satellaview": "SFC",
    "Sufami Turbo": "SFC",
    "SG-1000": "SMS",
    "SuperGrafx": "PCE",
}
LISTAS = [(g, c) for g in GRUPOS for c in SISTEMAS] + [("redump", c) for c in DISCOS]
LISTAS += [(g, nome) for nome, (g, _) in OUTROS.items()]
ARQUIVOS = [(f"{g}-{c}.dat", f"metadat/{g}/{TODOS[c] if c in TODOS else OUTROS[c][1]}.dat") for g, c in LISTAS]
ARQUIVOS.append((bios_mod.LISTA, "dat/System.dat"))
VALIDADE_S = 30 * 24 * 3600
VERSAO = 1  # muda quando a análise muda: descarta o que está guardado por MD5
CURTOS = {
    "suspeitas": ("ROM com suspeita de defeito", "ROMs com suspeita de defeito"),
    "sistema": ("ROM no sistema errado", "ROMs no sistema errado"),
    "bios": ("BIOS com problema", "BIOS com problema"),
    "repetidas": ("ROM repetida", "ROMs repetidas"),
    "abertos": ("disco sem conferir", "discos sem conferir"),
    "sem_rom": ("cartão sem a ROM", "cartões sem a ROM"),
    "sem_card": ("ROM sem cartão", "ROMs sem cartão"),
    "sem_capa": ("ROM sem capa", "ROMs sem capa"),
}
FAZER = {
    "suspeitas": "O arquivo parece estragado. Troque a ROM no Drive.",
    "sistema": "O arquivo é de outro console. Mova para a pasta certa no Drive.",
    "bios": "O emulador deste PC lê este arquivo. Ponha o certo na pasta BIOS e escolha Conferir de novo.",
    "repetidas": "É o mesmo jogo mais de uma vez. Pode ficar só com um arquivo.",
    "abertos": "Em Mais › Saúde do acervo, escolha Conferir de novo.",
    "sem_rom": "O jogo está na Biblioteca, mas o arquivo não está no Drive. Reponha a ROM ou remova o cartão.",
    "sem_card": "O jogo abre, mas ainda não está na Biblioteca. Abra, escolha Editar jogo e salve para criar o cartão.",
    "sem_capa": "Abra o jogo e escolha uma imagem em Capa.",
}
# O que muda quando quem lê está no celular (o resto do texto vale nos dois).
FAZER_CELULAR = {
    "abertos": "No PC, em Mais › Saúde do acervo, escolha Conferir de novo.",
    "sem_card": "O jogo abre, mas ainda não está na Biblioteca. Abra e escolha Adicionar à Biblioteca.",
    "sem_capa": "Abra o jogo e escolha uma imagem em Trocar capa.",
}
NUVEM = "saude/resumo.json"  # lido pelo Android (CloudSaude.kt)
COMECO = 1024
COMECO_DISCO = 17 * 2048  # até o descritor do volume, que diz o tamanho do disco
_ROM = re.compile(r'rom \( name "?(.*?)"? size (\d+) .*?md5 "?([0-9A-Fa-f]{32})')
_LOGO_GB = bytes.fromhex("CEED6666CC0D000B03730083000C000D")
_N64 = {b"\x80\x37\x12\x40": 1, b"\x37\x80\x40\x12": 2, b"\x40\x12\x37\x80": 4}


# --- listas ------------------------------------------------------------------
def baixar_listas(pasta, abrir=urllib.request.urlopen, agora=time.time) -> list:
    """Baixa as listas ausentes ou com mais de 30 dias; devolve as que falharam (a cópia antiga continua valendo)."""
    pasta.mkdir(parents=True, exist_ok=True)

    def uma(par):
        nome, remoto = par
        destino = pasta / nome
        if destino.is_file() and agora() - destino.stat().st_mtime < VALIDADE_S:
            return None
        url = BASE + urllib.parse.quote(remoto)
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
        return [f for f in grupo.map(uma, ARQUIVOS) if f]


def indice(pasta) -> dict:
    """{md5: [(grupo, código, nome)]}, na ordem de LISTAS. Fora dos sistemas em uso, o código é o nome do console."""
    out: dict = {}
    for grupo, code in LISTAS:
        try:
            texto = (pasta / f"{grupo}-{code}.dat").read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        code = DA_FAMILIA.get(code, code)
        for nome, _tamanho, md5 in _ROM.findall(texto):
            nome = re.sub(r" \(Track \d+\)$", "", nome.rsplit(".", 1)[0])
            out.setdefault(md5.lower(), []).append((grupo, code, nome))
    return out


# --- leitura do Drive ----------------------------------------------------------
def _rclone(args, timeout):
    r = subprocess.run(["rclone", *args], capture_output=True, timeout=timeout)
    if r.returncode != 0:
        raise OSError("o rclone não conseguiu ler o Drive")
    return r.stdout


def listar(cfg: dict) -> list:
    """[{code, name, size, md5}] das ROMs de cartucho, dos discos (ISO e CHD) e dos zips de Arcade no Drive. Falha levanta erro: vazio pareceria acervo sumido."""
    rc = heavy_roms._rclone_cfg(cfg)
    filtros = [x for code in (*TODOS, "ARCADE") for x in ("--include", f"/{code}/*")]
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
    exts.update((c, {"iso", "chd"}) for c in DISCOS)
    exts["ARCADE"] = {"zip"}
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
    return _rclone(
        ["cat", caminho]
        if tudo
        else ["cat", "--count", str(COMECO_DISCO if rom["code"] in DISCOS else COMECO), caminho],
        180,
    )


def eh_chd(rom: dict) -> bool:
    return rom["name"].lower().endswith(".chd")


def ler_chd(cfg: dict, rom: dict, baixar: bool) -> dict | None:
    """O que `core/chd.py` achou no disco; None quando ele não está neste PC e não é para baixar."""
    local = Path(cfg["pc"]["roms_root"]).expanduser() / rom["code"] / rom["name"]
    if local.is_file() and local.stat().st_size == rom["size"]:
        with open(local, "rb") as f:
            if hashlib.file_digest(f, "md5").hexdigest() == rom["md5"]:
                return _abrir_chd(local)
    if not baixar:
        return None
    rc = heavy_roms._rclone_cfg(cfg)
    staging = heavy_roms.download_staging(cfg)
    staging.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="saude-", dir=staging) as tmp:
        copia = Path(tmp) / "disco.chd"
        _rclone(["copyto", f"{rc['remote']}:{rc['drive_roms_root']}/{rom['code']}/{rom['name']}", str(copia)], 3600)
        return _abrir_chd(copia)


def _abrir_chd(caminho) -> dict:
    # Processo à parte e sem pressa: são dezenas de segundos de CPU, que travariam o servidor do modo TV.
    r = subprocess.run(
        ["nice", "-n", "15", sys.executable, "-m", "core.chd", str(caminho)],
        capture_output=True,
        timeout=1800,
        cwd=Path(__file__).parent.parent,
    )
    if r.returncode != 0:
        raise OSError("não consegui ler o disco")
    return json.loads(r.stdout)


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
    if code in DISCOS:  # só ISO chega aqui; o descritor do volume diz quantos setores o disco tem
        volume = dados[16 * 2048 :]
        if volume[1:6] != b"CD001":
            return "sem o índice de um disco"
        esperado = int.from_bytes(volume[80:84], "little") * 2048
        if tamanho < esperado:
            return f"cortado: faltam {esperado - tamanho} bytes"
    elif code == "FC":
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


def analisar_chd(rom: dict, lido: dict) -> dict:
    defeito = lido.get("defeito")
    if not defeito and lido.get("sistema") and lido["sistema"] != rom["code"]:
        defeito = f"o disco é de {lido['sistema']}"
    out = {"alternativos": lido.get("trilhas", []), "problema": defeito}
    if lido.get("aberto"):
        out["aberto"] = lido["aberto"]
    return out


# --- rodada completa -------------------------------------------------------------
def _guardado(caminho) -> dict:
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        return dados["roms"] if dados.get("versao") == VERSAO else {}
    except (OSError, ValueError, KeyError, AttributeError):
        return {}


def conferir(
    cfg,
    pasta,
    avisar=lambda feito, total: None,
    listar=listar,
    ler=ler,
    baixar=baixar_listas,
    ler_chd=ler_chd,
    baixar_discos=True,
    bios=bios_mod.conferir,
) -> dict:
    """Confere o acervo e grava o resultado em `pasta/resultado.json`; devolve o mesmo dicionário.
    Sem `baixar_discos`, o CHD que não está neste PC fica para quando alguém pedir a conferência."""
    falhas_listas = baixar(pasta)
    listas, roms, caminho = indice(pasta), listar(cfg), pasta / "roms.json"
    if not listas:
        raise OSError("não consegui baixar as listas de ROMs; confira a internet")
    # O MD5 de um zip de Arcade não diz nada; o nome diz quais BIOS o jogo pede.
    zips, roms = [r["name"] for r in roms if r["code"] == "ARCADE"], [r for r in roms if r["code"] != "ARCADE"]
    antes = _guardado(caminho)
    # A chave leva o sistema: o mesmo arquivo em outra pasta tem outra assinatura esperada.
    chave = lambda r: f"{r['code']}:{r['md5']}"  # noqa: E731
    guardado = {chave(r): antes[chave(r)] for r in roms if chave(r) in antes}
    # MD5 conhecido já diz o que é e que está inteira: não precisa ler (cada leitura custa segundos no Drive).
    novas, ilegiveis = [r for r in roms if chave(r) not in guardado and r["md5"] not in listas], 0
    discos, novas = [r for r in novas if eh_chd(r)], [r for r in novas if not eh_chd(r)]
    total = len(novas) + len(discos)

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
            avisar(n, total)

    def um_disco(rom):
        try:
            lido = ler_chd(cfg, rom, baixar_discos)
            return rom, lido and analisar_chd(rom, lido), False
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return rom, None, True

    with ThreadPoolExecutor(3) as grupo:
        for n, (rom, analise, falhou) in enumerate(grupo.map(um_disco, discos), len(novas) + 1):
            ilegiveis += falhou
            if analise:
                guardado[chave(rom)] = analise
                guardar()
            avisar(n, total)
    guardar()
    resultado = {
        "quando": time.time(),
        "ilegiveis": ilegiveis,
        "listas_com_falha": falhas_listas,
        "bios": bios(cfg, sorted({r["code"] for r in roms}), zips, pasta / bios_mod.LISTA),
        "roms": [avaliar(r, guardado.get(chave(r)), listas) for r in roms],
    }
    gravar_atomico(pasta / "resultado.json", json.dumps(resultado, ensure_ascii=False))
    return resultado


def avaliar(rom: dict, analise: dict | None, listas: dict) -> dict:
    """Acrescenta à ROM: `tipo` (original, variante ou None), `nome` da lista, `sistema` se for de outro e `problema`."""
    analise = analise or {}
    achados = [a for m in [rom["md5"], *analise.get("alternativos", [])] for a in listas.get(m, ())]
    daqui = [a for a in achados if a[1] == rom["code"]]
    if eh_chd(rom) and not daqui and len({a[1] for a in achados}) > 1:
        achados = []  # trilha de áudio igual em vários consoles (silêncio, aviso) não diz de qual é o disco
    out = {**rom, "tipo": None, "nome": None, "sistema": None, "problema": analise.get("problema")}
    if eh_chd(rom) and not achados:
        out["aberto"] = analise.get("aberto") if analise else "ainda não lido; Conferir de novo baixa e confere"
    if achados:
        grupo, code, nome = (daqui or achados)[0]
        # TOSEC marca entre colchetes o que não é o dump original ([tr pt], [h], [b]).
        out["tipo"] = (
            "original" if grupo in ("no-intro", "redump") or (grupo == "tosec" and "[" not in nome) else "variante"
        )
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
        for code in TODOS:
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
            ("bios", "BIOS deste PC com problema", resultado.get("bios")),
            (
                "repetidas",
                "ROMs repetidas",
                [item(c, " = ".join(n), nome) for (c, nome), n in iguais.items() if len(n) > 1],
            ),
            (
                "abertos",
                "Discos sem conferir",
                [item(r["code"], r["name"], r["aberto"]) for r in roms if r.get("aberto")],
            ),
        ]
    secoes += [
        ("sem_rom", "Cartões sem a ROM no Drive", sem_rom),
        ("sem_card", "ROMs sem cartão na Biblioteca", sem_card),
        ("sem_capa", "ROMs sem capa", sem_capa),
    ]
    out["secoes"] = [
        {"id": i, "titulo": t, "fazer": FAZER[i], "itens": sorted(x, key=lambda y: (y["code"], y["nome"].lower()))}
        for i, t, x in secoes
        if x is not None  # BIOS não conferida (sem lista): a seção vazia diria que está tudo certo
    ]
    return out


def selos(dados: dict) -> dict:
    """{código: {estado, texto, secoes}} para os cartões de Sistemas, a partir de `resumo`. Vermelho só para o arquivo;
    pendência de cadastro é amarela; verde só para sistema conferido. Sem conferência nem pendência, sem selo.
    `secoes` traz os jogos e o que fazer: a tela do sistema mostra sem precisar abrir Mais › Saúde do acervo."""
    out = {s["code"]: {"estado": "ok", "texto": "ROMs sem problema", "secoes": []} for s in dados["sistemas"]}
    for secao in dados["secoes"]:
        por_sistema: dict = {}
        for i in secao["itens"]:
            por_sistema.setdefault(i["code"], []).append(i)
        for code, itens in por_sistema.items():
            selo = out.setdefault(code, {"estado": "ok", "texto": "", "secoes": []})
            if secao["id"] in ("suspeitas", "sistema", "bios"):
                selo["estado"] = "problema"
            elif selo["estado"] == "ok":
                selo["estado"] = "atencao"
            um, varios = CURTOS[secao["id"]]
            texto = f"{len(itens)} {um if len(itens) == 1 else varios}"
            selo["texto"] = f"{selo['texto']} · {texto}" if selo["secoes"] else texto
            selo["secoes"].append({**secao, "itens": itens})
    return out


def para_celular(dados: dict) -> bytes:
    """O resumo que o Android mostra: a data da conferência e os selos. Quem confere é só o PC."""
    prontos = selos({**dados, "secoes": [s for s in dados["secoes"] if s["id"] != "bios"]})  # as BIOS são as do PC
    for selo in prontos.values():
        selo["secoes"] = [{**s, "fazer": FAZER_CELULAR.get(s["id"], s["fazer"])} for s in selo["secoes"]]
    return json.dumps(
        {"versao": 1, "quando": dados["quando"], "selos": prontos}, ensure_ascii=False, sort_keys=True
    ).encode()


def publicar(storage, pasta, dados: dict) -> bool:
    """Manda o resumo para a nuvem só quando ele mudou desde o último envio. Devolve se enviou."""
    conteudo = para_celular(dados)
    marca, atual = pasta / "publicado.md5", hashlib.md5(conteudo).hexdigest()
    try:
        if marca.read_text() == atual:
            return False
    except OSError:
        pass
    storage.put(NUVEM, conteudo, overwrite=True)
    pasta.mkdir(parents=True, exist_ok=True)
    marca.write_text(atual)
    return True
