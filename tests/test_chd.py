import binascii
import hashlib
import json
import lzma
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

import isolamento  # noqa: F401 - HOME, config e caches de teste

from core import chd

QUADROS = 8
BLOCO = QUADROS * chd.QUADRO


def deflate(b):
    c = zlib.compressobj(9, zlib.DEFLATED, -15)
    return c.compress(b) + c.flush()


def setor_dados(n, texto=b""):
    corpo = (texto + bytes((n * 7 + i) % 251 for i in range(2048)))[:2048]
    cabeca = b"\0" * 12 + bytes([0, 2, n % 75, 1])
    return chd.refazer_ecc(cabeca + corpo + binascii.crc32(corpo).to_bytes(4, "little") + bytes(8) + bytes(276))


def setor_audio(n):
    return b"".join(struct.pack(">hh", (n * 40 + i) % 3000, -((n + i) % 2000)) for i in range(588))


def comprimir(codec, setores):
    base, sub = b"".join(setores), deflate(bytes(96 * QUADROS))
    if codec == 2:
        cru = subprocess.run(
            ["flac", "-s", "-c", "--force-raw-format", "--endian=big", "--sign=signed", "--channels=2", "--bps=16"]
            + ["--sample-rate=44100", "--blocksize=1176", "--no-seektable", "--no-padding", "-"],
            input=base,
            capture_output=True,
            check=True,
        ).stdout
        i = 4
        while True:  # pula os metadados: o CHD guarda só os quadros
            fim, tamanho = cru[i] & 0x80, int.from_bytes(cru[i + 1 : i + 4], "big")
            i += 4 + tamanho
            if fim:
                break
        return cru[i:] + sub
    marcas = 0
    if setores[0][:12] == chd.SINCRONIA:
        base = b"".join(bytes(12) + s[12:0x81C] + bytes(276) for s in setores)
        marcas = 0xFF
    filtro = [{"id": lzma.FILTER_LZMA1, "dict_size": 1 << 16, "lc": 3, "lp": 0, "pb": 2}]
    corpo = deflate(base) if codec == 1 else lzma.compress(base, lzma.FORMAT_RAW, filters=filtro)
    return bytes([marcas]) + len(corpo).to_bytes(2, "big") + corpo + sub


def montar(blocos, trilhas):
    """Um CHD v5 pequeno: `blocos` = [(tipo, setores ou bloco repetido)]."""
    arquivo, entradas, bits = bytearray(124), bytearray(), []
    campo = lambda v, n: bits.append(format(v, f"0{n}b"))  # noqa: E731
    for _ in range(16):
        campo(4, 4)  # todos os códigos com 4 bits: o código é o próprio símbolo
    for tipo, _ in blocos:
        campo(tipo, 4)
    primeiro = len(arquivo)
    for tipo, conteudo in blocos:
        if tipo == 5:
            campo(conteudo, 8)
            entradas += bytes([5]) + bytes(3) + conteudo.to_bytes(6, "big") + bytes(2)
            continue
        claro = b"".join(s + bytes(96) for s in conteudo)
        dados = claro if tipo == 4 else comprimir(tipo, conteudo)
        soma = binascii.crc_hqx(claro, 0xFFFF)
        if tipo != 4:
            campo(len(dados), 24)
        campo(soma, 16)
        entradas += bytes([tipo]) + len(dados).to_bytes(3, "big") + len(arquivo).to_bytes(6, "big")
        entradas += soma.to_bytes(2, "big")
        arquivo += dados
    texto = "".join(bits)
    corpo = int(texto.ljust(-(-len(texto) // 8) * 8, "0"), 2).to_bytes(-(-len(texto) // 8), "big")
    mapa = len(arquivo)
    arquivo += len(corpo).to_bytes(4, "big") + primeiro.to_bytes(6, "big")
    arquivo += binascii.crc_hqx(bytes(entradas), 0xFFFF).to_bytes(2, "big") + bytes([24, 8, 8, 0]) + corpo
    meta = len(arquivo)
    for i, (tipo, quadros) in enumerate(trilhas):
        t = f"TRACK:{i + 1} TYPE:{tipo} SUBTYPE:NONE FRAMES:{quadros} PREGAP:0\0".encode()
        proximo = 0 if i == len(trilhas) - 1 else len(arquivo) + 16 + len(t)
        arquivo += b"CHT2\x01" + len(t).to_bytes(3, "big") + proximo.to_bytes(8, "big") + t
    arquivo[:16] = b"MComprHD" + struct.pack(">II", 124, 5)
    arquivo[16:32] = b"cdlzcdzlcdfl\0\0\0\0"
    arquivo[32:64] = struct.pack(">QQQII", len(blocos) * BLOCO, mapa, meta, BLOCO, chd.QUADRO)
    return bytes(arquivo), primeiro


@unittest.skipUnless(shutil.which("flac") and chd._libflac(), "sem FLAC nesta máquina")
class TestAudio(unittest.TestCase):
    def test_audio_confere_com_os_bytes_do_bin(self):
        audio = [setor_audio(n) for n in range(QUADROS)]
        arquivo, _ = montar([(2, audio)], [("AUDIO", QUADROS)])
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "a.chd"
            p.write_bytes(arquivo)
            bruto = bytearray(b"".join(audio))
            bruto[0::2], bruto[1::2] = bruto[1::2], bruto[0::2]
            self.assertEqual(
                chd.conferir(p), {"trilhas": [hashlib.md5(bruto).hexdigest()], "setores": [], "sem_conferir": 0}
            )


class TestChd(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = Path(tmp.name) / "d.chd"
        self.setores = [setor_dados(n) for n in range(24)]
        self.setores[16] = setor_dados(16, b"\x01CD001\x01\0PLAYSTATION")
        s = self.setores
        self.arquivo, self.primeiro = montar(
            [(0, s[:8]), (1, s[8:16]), (4, s[16:24]), (5, 1)], [("MODE1_RAW", 22), ("MODE1_RAW", 8)]
        )

    def ler(self, dados):
        self.p.write_bytes(dados)
        return chd.main(self.p)

    def test_ecc_conhecido(self):
        # Setor zerado de modo 1 tem correção de erro que se calcula à mão: só o cabeçalho contribui.
        s = chd.refazer_ecc(bytes(12) + b"\0\2\0\1" + bytes(2336))
        self.assertEqual((s[:12], s[16:0x81C], len(s)), (chd.SINCRONIA, bytes(0x80C), 2352))
        self.assertNotEqual(s[0x81C:], bytes(276))

    def test_le_todos_os_tipos_de_bloco_e_separa_as_trilhas(self):
        s = self.setores
        certo = [hashlib.md5(b"".join(x)).hexdigest() for x in (s[:22], s[8:16])]
        self.assertEqual(self.ler(self.arquivo), {"trilhas": certo, "sistema": "PS"})

    def test_estrago_corte_e_arquivo_alheio(self):
        ruim = bytearray(self.arquivo)
        ruim[self.primeiro + 40] ^= 0x10
        self.assertIn("bloco 0 de 4 corrompido", self.ler(bytes(ruim))["defeito"])
        self.assertIn("cortado", self.ler(self.arquivo[:3000])["defeito"])
        self.assertIn("assinatura", self.ler(b"x" * 500)["defeito"])
        mapa = struct.unpack(">Q", self.arquivo[40:48])[0]
        ruim = bytearray(self.arquivo)
        ruim[mapa + 30] ^= 1
        self.assertIn("índice", self.ler(bytes(ruim))["defeito"])

    def test_versao_antiga_nao_vira_defeito(self):
        antigo = bytearray(self.arquivo)
        antigo[15] = 4
        self.assertEqual(self.ler(bytes(antigo)), {"aberto": "CHD de versão antiga"})

    def test_roda_como_processo_a_parte(self):
        self.p.write_bytes(self.arquivo)
        raiz = Path(__file__).parent.parent
        r = subprocess.run([sys.executable, "-m", "core.chd", str(self.p)], capture_output=True, cwd=raiz, check=True)
        self.assertEqual(json.loads(r.stdout)["sistema"], "PS")


if __name__ == "__main__":
    unittest.main()
