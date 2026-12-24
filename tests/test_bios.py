"""BIOS deste PC: ausente, trocada, escolhida no PCSX2 e pedida por jogo de Arcade."""

import hashlib
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path

import isolamento  # noqa: F401 - HOME e config de teste (antes de core)

from core import bios

FBNEO = """<datafile>
<game isbios="yes" name="neogeo"><rom name="sp-s2.sp1" crc="{crc:08x}"/><rom name="outra.rom" crc="00000001"/></game>
<game name="pai" romof="neogeo"/><game name="filho" romof="pai"/><game name="solto"/>
</datafile>"""


def rom(nome, dados):
    return f"\trom ( name {nome} size {len(dados)} crc 0 md5 {hashlib.md5(dados).hexdigest()} sha1 0 )\n"


class TestBios(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.sistema, self.ps2 = self.base / "BIOS/RetroArch", self.base / "BIOS/PS2"
        self.fbneo = self.sistema / "fbneo"
        for pasta in (self.fbneo, self.ps2, self.base / "ROMs/ARCADE"):
            pasta.mkdir(parents=True)
        (self.fbneo / "FBNeo (Neogeo only).dat").write_text(FBNEO.format(crc=zlib.crc32(b"neogeo")))
        self.lista, self.ini = self.base / "bios.dat", self.base / "PCSX2/inis/PCSX2.ini"
        self.lista.write_text(
            'game (\n\tname "System"\n\tcomment "Sony - PlayStation"\n'
            + "".join(rom(f"scph550{i}.bin", b"ps%d" % i) for i in range(3))
            + rom("syscard3.pce", b"pce")
            + rom("gba_bios.bin", b"gba")
            + rom('"pcsx2/bios/ps2-0200e.bin"', b"ps2")
            + ")\n"
        )
        self.cfg = {"pc": {"roms_root": str(self.base / "ROMs")}}

    def conferir(self, *codes, zips=()):
        achados = bios.conferir(self.cfg, codes, zips, self.lista, self.ini)
        return {(a["code"], a["nome"]): a["detalhe"] for a in achados}

    def zip(self, caminho, dados):
        with zipfile.ZipFile(caminho, "w") as z:
            z.writestr("qualquer nome", dados)

    def test_ausente_e_trocada_so_nos_sistemas_do_acervo(self):
        (self.sistema / "scph5500.bin").write_bytes(b"ps0")
        (self.sistema / "scph5501.bin").write_bytes(b"outra coisa")
        r = self.conferir("PS")
        self.assertEqual(set(r), {("PS", "scph5501.bin"), ("PS", "scph5502.bin")})
        self.assertIn("MD5 diferente", r["PS", "scph5501.bin"])
        self.assertEqual(r["PS", "scph5502.bin"], "ausente; usada por jogos europeus")
        self.assertEqual(self.conferir("SFC"), {})

    def test_dispensavel_so_e_apontada_quando_esta_errada(self):
        self.assertEqual(self.conferir("GBA"), {})
        (self.sistema / "gba_bios.bin").write_bytes(b"gba")
        self.assertEqual(self.conferir("GBA"), {})
        (self.sistema / "gba_bios.bin").write_bytes(b"errada")
        self.assertEqual(list(self.conferir("GBA")), [("GBA", "gba_bios.bin")])

    def test_ps2_vale_a_escolhida_no_pcsx2(self):
        self.assertEqual(list(self.conferir("PS2")), [("PS2", "BIOS do PS2")])
        (self.ps2 / "Boa.BIN").write_bytes(b"ps2")
        self.assertEqual(self.conferir("PS2"), {})
        self.ini.parent.mkdir(parents=True)
        self.ini.write_text(f"[Folders]\nBios = {self.ps2}\n[Filenames]\nBIOS = Sumida.bin\n")
        self.assertIn("ausente; é a escolhida", self.conferir("PS2")["PS2", "Sumida.bin"])
        self.ini.write_text(f"[Folders]\nBios = {self.ps2}\n[Filenames]\nBIOS = Boa.BIN\n")
        self.assertEqual(self.conferir("PS2"), {})

    def test_pasta_relativa_do_pcsx2_parte_da_configuracao_dele(self):
        (self.base / "PCSX2/bios").mkdir(parents=True)
        self.ini.parent.mkdir(parents=True)
        self.ini.write_text("[Folders]\nBios = bios\n[Filenames]\nBIOS = Boa.bin\n")
        (self.base / "PCSX2/bios/Boa.bin").write_bytes(b"ps2")
        self.assertEqual(self.conferir("PS2"), {})

    def test_arcade_so_cobra_a_bios_que_algum_jogo_pede(self):
        self.assertEqual(self.conferir(zips=["solto.zip"]), {})
        jogos = ["filho.zip", "pai.zip"]
        self.assertEqual(
            self.conferir(zips=jogos), {("ARCADE", "neogeo.zip"): "ausente; usada por filho, pai"}
        )  # o pai que falta não é BIOS
        self.zip(self.fbneo / "neogeo.zip", b"nada a ver")
        self.assertIn("nenhum dos arquivos", self.conferir(zips=jogos)["ARCADE", "neogeo.zip"])
        (self.fbneo / "neogeo.zip").write_bytes(b"PK quebrado")
        self.assertIn("corrompido", self.conferir(zips=jogos)["ARCADE", "neogeo.zip"])
        self.zip(self.sistema / "neogeo.zip", b"neogeo")  # uma boa em qualquer lugar que o FBNeo procura basta
        self.assertEqual(self.conferir(zips=jogos), {})

    def test_sem_a_lista_nao_diz_nada(self):
        self.lista.unlink()
        self.assertIsNone(bios.conferir(self.cfg, ["PS"], [], self.lista, self.ini))


if __name__ == "__main__":
    unittest.main()
