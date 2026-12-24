"""
BIOS deste PC (1.1): confere, pelo MD5, as que os emuladores em uso leem. Só lê; o resultado aparece na Saúde do acervo.

A lista é a `System.dat` da libretro-database, que diz o MD5 certo de cada nome de arquivo. No Arcade o MD5 do zip não
serve (quem recompacta muda o MD5 sem mudar a BIOS): vale o que está dentro, comparado com o DAT do FBNeo.

Só entra sistema que tem ROM no acervo. BIOS que o emulador dispensa (Game Boy, Mega Drive…) não faz falta quando não
está lá, mas é apontada quando está e não é a certa.
"""

import configparser
import hashlib
import re
import zipfile
from pathlib import Path

from core import arcade

LISTA = "bios.dat"
PCSX2_INI = Path.home() / ".var/app/net.pcsx2.PCSX2/config/PCSX2/inis/PCSX2.ini"
# Nomes que o SwanStation e o Beetle PCE procuram na pasta de sistema do RetroArch.
NECESSARIAS = {
    "PS": {
        "scph5500.bin": "jogos japoneses",
        "scph5501.bin": "jogos americanos",
        "scph5502.bin": "jogos europeus",
    },
    "PCECD": {"syscard3.pce": "todos os jogos"},
}
DISPENSAVEIS = {
    "FC": ["disksys.rom"],
    "GB": ["gb_bios.bin"],
    "GBC": ["gbc_bios.bin"],
    "GBA": ["gba_bios.bin"],
    "MD": ["bios_MD.bin"],
    "SMS": ["bios_E.sms", "bios_U.sms", "bios_J.sms"],
    "GG": ["bios.gg"],
}
_ROM = re.compile(r'rom \( name (?:"([^"]+)"|(\S+)) size \d+ .*?md5 "?([0-9A-Fa-f]{32})')


def ler_lista(caminho) -> dict:
    """{nome do arquivo, sem a pasta e em minúsculas: {md5}}; as de PS2 ficam juntas em "ps2", porque o nome é livre."""
    out: dict = {}
    try:
        texto = Path(caminho).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return out
    for com_aspas, simples, md5 in _ROM.findall(texto):
        nome = (com_aspas or simples).lower()
        chave = "ps2" if nome.startswith("pcsx2/bios/") else nome.rsplit("/", 1)[-1]
        out.setdefault(chave, set()).add(md5.lower())
    return out


def _md5(caminho) -> str:
    with open(caminho, "rb") as f:
        return hashlib.file_digest(f, "md5").hexdigest()


def _defeito(caminho, certos) -> str | None:
    if not caminho.is_file():
        return "ausente"
    try:
        achado = _md5(caminho)
    except OSError:
        return "não consegui ler o arquivo"
    return None if achado in certos else "não é a BIOS certa (MD5 diferente)"


def _ps2(cfg, certos, ini) -> tuple | None:
    """(nome, defeito) da BIOS escolhida no PCSX2. Sem escolha gravada, basta haver uma conhecida na pasta."""
    config = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        config.read(ini, encoding="utf-8")
    except (configparser.Error, UnicodeDecodeError):
        pass
    pasta = config.get("Folders", "Bios", fallback="")
    # Caminho relativo no PCSX2.ini parte da pasta de configuração dele; o absoluto passa por cima dela.
    pasta = Path(ini).parent.parent / pasta if pasta else arcade.dat_dir(cfg).parent.parent / "PS2"
    escolhida = config.get("Filenames", "BIOS", fallback="")
    if escolhida:
        defeito = _defeito(pasta / escolhida, certos)
        return (escolhida, f"{defeito}; é a escolhida no PCSX2") if defeito else None
    if any(not _defeito(f, certos) for f in sorted(pasta.glob("*")) if f.suffix.lower() == ".bin"):
        return None
    return "BIOS do PS2", f"nenhuma conhecida em {pasta.name}"


def _zip(caminho, crcs) -> str | None:
    try:
        with zipfile.ZipFile(caminho) as z:
            if z.testzip():
                return "zip corrompido"
            tem = {i.CRC for i in z.infolist()}
    except (OSError, zipfile.BadZipFile, NotImplementedError, RuntimeError):
        return "zip corrompido"
    return None if tem & crcs else "nenhum dos arquivos é o que o FBNeo espera"


def _arcade(cfg, zips) -> list:
    """[(zip, defeito)] das BIOS que os jogos de `zips` pedem. O FBNeo procura nas ROMs, em `fbneo/` e na pasta de sistema."""
    pasta = arcade.dat_dir(cfg)
    pais, conjuntos = arcade.load_dat(pasta), arcade.load_bios(pasta)
    pedem: dict = {}
    for jogo in zips:
        for nome in arcade.required_zips(jogo, pais):
            if Path(nome).stem in conjuntos:
                pedem.setdefault(nome, []).append(Path(jogo).stem)
    out = []
    for nome, jogos in sorted(pedem.items()):
        lugares = [Path(cfg["pc"]["roms_root"]).expanduser() / "ARCADE", pasta, pasta.parent]
        achados = [p / nome for p in lugares if (p / nome).is_file()]
        defeitos = [_zip(p, conjuntos[Path(nome).stem]) for p in achados] or ["ausente"]
        if all(defeitos):
            quais = ", ".join(jogos[:3]) + (f" e mais {len(jogos) - 3}" if len(jogos) > 3 else "")
            out.append((nome, f"{defeitos[0]}; usada por {quais}"))
    return out


def conferir(cfg, codes, zips, lista, ini=None) -> list | None:
    """[{code, nome, detalhe}] das BIOS com problema; None quando não há lista para comparar.
    `codes` são os sistemas com ROM no acervo e `zips` os jogos de Arcade."""
    certos = ler_lista(lista)
    if not certos:
        return None
    sistema, out = arcade.dat_dir(cfg).parent, []
    for code in codes:
        for nome, para in NECESSARIAS.get(code, {}).items():
            if defeito := _defeito(sistema / nome, certos.get(nome, ())):
                out.append((code, nome, f"{defeito}; usada por {para}"))
        for nome in DISPENSAVEIS.get(code, []):
            if (sistema / nome).is_file() and (defeito := _defeito(sistema / nome, certos.get(nome.lower(), ()))):
                out.append((code, nome, defeito))
    if "PS2" in codes and (achado := _ps2(cfg, certos.get("ps2", ()), ini or PCSX2_INI)):
        out.append(("PS2", *achado))
    out += [("ARCADE", *achado) for achado in _arcade(cfg, zips)]
    return [{"code": c, "nome": n, "detalhe": d} for c, n, d in out]
