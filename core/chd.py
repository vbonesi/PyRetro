"""Leitor de CHD v5 (imagem de disco comprimida) só para conferir: percorre o arquivo inteiro, valida o CRC de cada bloco
e devolve o MD5 de cada trilha, comparável com as listas do Redump. Não depende do chdman, que nem toda máquina tem.

O formato é o do MAME (`chd.cpp`, `chdcodec.cpp`, `cdrom.cpp`). O áudio em FLAC é decodificado pela libFLAC do sistema;
sem ela, os blocos de áudio ficam sem conferir e são contados em `sem_conferir`.
"""

import binascii
import ctypes
import ctypes.util
import functools
import hashlib
import json
import lzma
import operator
import re
import struct
import sys
import zlib

QUADRO, SETOR = 2448, 2352  # um quadro = setor do disco + 96 bytes de subcódigo
SINCRONIA = b"\x00" + b"\xff" * 10 + b"\x00"
GUARDAR = 2048  # setores do começo da trilha de dados: cabem o descritor, o diretório e o SYSTEM.CNF
_NENHUM, _PROPRIO, _PAI = 4, 5, 6


class Defeito(ValueError):
    """O arquivo está estragado, com o motivo em português."""


class NaoSuportado(ValueError):
    """CHD que este leitor não sabe abrir: não diz nada sobre o arquivo."""


# --- mapa dos blocos ---------------------------------------------------------------
class _Bits:
    def __init__(self, dados):
        self.dados, self.pos, self.fim = dados, 0, len(dados) * 8

    def espiar(self, n):
        inicio = self.pos >> 3
        pedaco = int.from_bytes(self.dados[inicio : inicio + 9].ljust(9, b"\0"), "big")
        return (pedaco >> (72 - (self.pos & 7) - n)) & ((1 << n) - 1)

    def ler(self, n):
        v = self.espiar(n) if n else 0
        self.pos += n
        if self.pos > self.fim:
            raise Defeito("índice de blocos cortado")
        return v


def _huffman(bits):
    """Tabela {8 bits seguintes: (símbolo, tamanho)} dos 16 códigos do mapa."""
    tamanhos: list = []
    while len(tamanhos) < 16:
        n = bits.ler(4)
        if n != 1:
            tamanhos.append(n)
            continue
        n = bits.ler(4)
        tamanhos += [1] if n == 1 else [n] * (bits.ler(4) + 3)
    tamanhos = tamanhos[:16]
    if max(tamanhos) > 8:
        raise Defeito("índice de blocos inválido")
    inicio, proximo = 0, {}
    for t in range(8, 0, -1):
        proximo[t] = inicio
        inicio = (inicio + tamanhos.count(t)) >> 1
    tabela: list = [None] * 256
    for simbolo, t in enumerate(tamanhos):
        if t:
            base = proximo[t] << (8 - t)
            proximo[t] += 1
            if base + (1 << (8 - t)) > 256:
                raise Defeito("índice de blocos inválido")
            tabela[base : base + (1 << (8 - t))] = [(simbolo, t)] * (1 << (8 - t))
    return tabela


def _mapa(f, cab):
    """[(tipo, posição, tamanho, crc)] de cada bloco."""
    f.seek(cab["mapa"])
    topo = f.read(16)
    if len(topo) < 16:
        raise Defeito("arquivo cortado: falta o índice de blocos")
    tamanho, posicao, crc = struct.unpack(">I6sH", topo[:12])
    posicao, (b_tam, b_proprio, b_pai) = int.from_bytes(posicao, "big"), topo[12:15]
    corpo = f.read(tamanho)
    if len(corpo) < tamanho:
        raise Defeito("arquivo cortado: falta parte do índice de blocos")
    bits = _Bits(corpo)
    tabela = _huffman(bits)

    def simbolo():
        achado = tabela[bits.espiar(8)]
        if achado is None:
            raise Defeito("índice de blocos inválido")
        bits.ler(achado[1])
        return achado[0]

    tipos: list = []
    ultimo = 0
    while len(tipos) < cab["blocos"]:
        s = simbolo()
        if s == 7:
            tipos += [ultimo] * (3 + simbolo())
        elif s == 8:
            alto = simbolo()
            tipos += [ultimo] * (3 + 16 + (alto << 4) + simbolo())
        else:
            ultimo = s
            tipos.append(s)
    out, cru, proprio, pai = [], bytearray(), 0, 0
    for n, tipo in enumerate(tipos[: cab["blocos"]]):
        comprimento = soma = 0
        onde = posicao
        if tipo <= _NENHUM:
            comprimento = bits.ler(b_tam) if tipo < _NENHUM else cab["bloco"]
            soma = bits.ler(16)
            posicao += comprimento
        elif tipo in (_PROPRIO, 9, 10):
            proprio = bits.ler(b_proprio) if tipo == _PROPRIO else proprio + (tipo == 10)
            tipo, onde = _PROPRIO, proprio
        elif tipo in (_PAI, 11, 12, 13):
            unidades = cab["bloco"] // cab["unidade"]
            pai = bits.ler(b_pai) if tipo == _PAI else n * unidades if tipo == 11 else pai + unidades * (tipo == 13)
            tipo, onde = _PAI, pai
        else:
            raise Defeito("índice de blocos inválido")
        out.append((tipo, onde, comprimento, soma))
        cru += bytes([tipo]) + comprimento.to_bytes(3, "big") + onde.to_bytes(6, "big") + soma.to_bytes(2, "big")
    if binascii.crc_hqx(bytes(cru), 0xFFFF) != crc:
        raise Defeito("índice de blocos corrompido")
    return out


# --- compressão ----------------------------------------------------------------------
def _inflar(dados, n):
    out = zlib.decompressobj(-15).decompress(dados, n)
    if len(out) != n:
        raise Defeito("bloco incompleto")
    return out


def _lzma(dados, n, bloco):
    filtro = [{"id": lzma.FILTER_LZMA1, "dict_size": max(4096, bloco), "lc": 3, "lp": 0, "pb": 2}]
    d, out = lzma.LZMADecompressor(lzma.FORMAT_RAW, filters=filtro), b""
    while len(out) < n:
        mais = d.decompress(dados, n - len(out))
        dados = b""
        if not mais:
            raise Defeito("bloco incompleto")
        out += mais
    return out


_DOBRO = bytes((i << 1) ^ (0x11D if i & 0x80 else 0) for i in range(256))
_META = bytes(dict((i ^ _DOBRO[i], i) for i in range(256))[i] for i in range(256))
_num = int.from_bytes


def _indices(maiores, menores, mult, passo):
    total = maiores * menores
    return [
        operator.itemgetter(*(((m >> 1) * mult + (m & 1) + passo * k) % total for m in range(maiores)))
        for k in range(menores)
    ]


_P, _Q = _indices(86, 24, 2, 86), _indices(52, 43, 86, 88)


def _paridade(fonte, linhas):
    n = 86 if linhas is _P else 52
    a = b = 0
    for linha in linhas:
        v = _num(bytes(linha(fonte)), "big")
        b ^= v
        a = _num((a ^ v).to_bytes(n, "big").translate(_DOBRO), "big")
    a = _num((_num(a.to_bytes(n, "big").translate(_DOBRO), "big") ^ b).to_bytes(n, "big").translate(_META), "big")
    return a.to_bytes(n, "big") + (a ^ b).to_bytes(n, "big")


def refazer_ecc(setor):
    """O CHD tira a sincronia e a correção de erro dos setores em que elas são previsíveis; aqui voltam."""
    fonte = (b"\0\0\0\0" if setor[15] == 2 else setor[12:16]) + setor[16:0x81C]
    p = _paridade(fonte, _P)
    return SINCRONIA + setor[12:0x81C] + p + _paridade(fonte + p, _Q)


@functools.cache
def _libflac():
    nome = ctypes.util.find_library("FLAC")
    if not nome:
        return None
    lib = ctypes.CDLL(nome)
    lib.FLAC__stream_decoder_new.restype = ctypes.c_void_p
    return lib


class _Flac:
    """Decodifica os quadros FLAC soltos de um bloco, com o cabeçalho que o CHD não guarda."""

    _LER = ctypes.CFUNCTYPE(
        ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t), ctypes.c_void_p
    )
    _DIZER = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint64), ctypes.c_void_p)
    _GRAVAR = ctypes.CFUNCTYPE(
        ctypes.c_int,
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_uint32),
        ctypes.POINTER(ctypes.POINTER(ctypes.c_int32)),
        ctypes.c_void_p,
    )
    _ERRO = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p)

    def __init__(self, lib):
        self.lib, self.dec = lib, ctypes.c_void_p(lib.FLAC__stream_decoder_new())
        self.fns = self._LER(self._ler), self._DIZER(self._dizer), self._GRAVAR(self._gravar), self._ERRO(self._erro)

    def _ler(self, _d, destino, n, _c):
        pedaco = self.dados[self.pos : self.pos + n[0]]
        ctypes.memmove(destino, pedaco, len(pedaco))
        self.pos += len(pedaco)
        n[0] = len(pedaco)
        return 0 if pedaco else 1

    def _dizer(self, _d, onde, _c):
        onde[0] = self.pos
        return 0

    def _gravar(self, _d, quadro, canais, _c):
        n = quadro[0]  # blocksize é o primeiro campo do cabeçalho do quadro
        juntas = (ctypes.c_int32 * (2 * n))()
        juntas[0::2], juntas[1::2] = canais[0][:n], canais[1][:n]
        self.saida.append(struct.pack(f">{2 * n}h", *juntas))
        self.n += n
        return 0

    def _erro(self, _d, _estado, _c):
        self.ruim = True

    def decodificar(self, dados, amostras, bloco):
        """(bytes em big-endian, quantos bytes de `dados` foram usados)."""
        info = struct.pack(">HH", bloco, bloco) + bytes(6) + ((44100 << 44) | (1 << 41) | (15 << 36)).to_bytes(8, "big")
        topo = b"fLaC\x80\0\0\x22" + info + bytes(16)
        self.dados, self.pos, self.saida, self.n, self.ruim = topo + dados, 0, [], 0, False
        ler, dizer, gravar, erro = self.fns
        if self.lib.FLAC__stream_decoder_init_stream(self.dec, ler, None, dizer, None, None, gravar, None, erro, None):
            raise NaoSuportado("a libFLAC não abriu")
        try:
            while self.n < amostras and not self.ruim:
                antes = self.n, self.pos
                if not self.lib.FLAC__stream_decoder_process_single(self.dec):
                    break
                if (self.n, self.pos) == antes and self.lib.FLAC__stream_decoder_get_state(self.dec) >= 4:
                    break
            usados = ctypes.c_uint64()
            self.lib.FLAC__stream_decoder_get_decode_position(self.dec, ctypes.byref(usados))
        finally:
            self.lib.FLAC__stream_decoder_finish(self.dec)
        if self.ruim or self.n != amostras:
            raise Defeito("bloco de áudio corrompido")
        return b"".join(self.saida), usados.value - len(topo)


@functools.cache
def _flac():
    lib = _libflac()
    return _Flac(lib) if lib else None


def _descomprimir(codec, dados, bloco):
    """O conteúdo do bloco; None quando falta com que abrir."""
    if codec == b"zlib":
        return _inflar(dados, bloco)
    if codec == b"lzma":
        return _lzma(dados, bloco, bloco)
    if codec not in (b"cdzl", b"cdlz", b"cdfl"):
        return None
    quadros = bloco // QUADRO
    n = quadros * SETOR
    if codec == b"cdfl":
        if _flac() is None:
            return None
        amostras = n // 4
        while amostras > 2048:
            amostras //= 2
        base, usados = _flac().decodificar(dados, n // 4, amostras)
        marcas, sub = b"", dados[usados:]
    else:
        marcas = dados[: (quadros + 7) // 8]
        inicio = len(marcas) + (2 if bloco < 65536 else 3)
        meio = inicio + int.from_bytes(dados[len(marcas) : inicio], "big")
        base = _inflar(dados[inicio:meio], n) if codec == b"cdzl" else _lzma(dados[inicio:meio], n, n)
        sub = dados[meio:]
    sub = _inflar(sub, quadros * 96)
    out = []
    for i in range(quadros):
        setor = base[i * SETOR : (i + 1) * SETOR]
        if marcas and marcas[i // 8] >> (i % 8) & 1:
            setor = refazer_ecc(setor)
        out += (setor, sub[i * 96 : (i + 1) * 96])
    return b"".join(out)


# --- o arquivo ------------------------------------------------------------------------
def _cabecalho(f):
    h = f.read(124)
    if h[:8] != b"MComprHD":
        raise Defeito("sem a assinatura de CHD")
    if len(h) < 124 or struct.unpack(">I", h[12:16])[0] != 5:
        raise NaoSuportado("CHD de versão antiga")
    logico, mapa, meta, bloco, unidade = struct.unpack(">QQQII", h[32:64])
    if not bloco or not unidade:
        raise Defeito("cabeçalho de CHD inválido")
    if any(h[104:124]):
        raise NaoSuportado("CHD que depende de outro")
    codecs = [h[16 + 4 * i : 20 + 4 * i] for i in range(4)]
    if not any(codecs[0]):
        raise NaoSuportado("CHD sem compressão")
    return {
        "mapa": mapa, "meta": meta, "bloco": bloco, "unidade": unidade, "codecs": codecs,
        "blocos": (logico + bloco - 1) // bloco,
    }  # fmt: skip


def _trilhas(f, cab):
    """[(tipo, primeiro quadro, quadros)]; vazio quando não é CD."""
    out, inicio, onde = [], 0, cab["meta"]
    for _ in range(200):
        if not onde:
            break
        f.seek(onde)
        topo = f.read(16)
        if len(topo) < 16:
            raise Defeito("arquivo cortado: faltam os dados das trilhas")
        tamanho, onde = int.from_bytes(topo[5:8], "big"), int.from_bytes(topo[8:16], "big")
        texto = f.read(tamanho).decode("latin-1") if topo[:4] in (b"CHT2", b"CHTR") else ""
        m = re.search(r"TYPE:(\S+) .*?FRAMES:(\d+)", texto)
        if m:
            quadros = int(m[2])
            out.append((m[1], inicio, quadros))
            inicio += quadros + -quadros % 4  # cada trilha começa em múltiplo de 4
    return out


def conferir(caminho, avisar=lambda feito, total: None) -> dict:
    """Lê o CHD inteiro. {trilhas: [md5], setores: [2048 bytes do começo da trilha de dados], sem_conferir}.
    Levanta `Defeito` no primeiro bloco estragado."""
    with open(caminho, "rb") as f:
        cab = _cabecalho(f)
        mapa, trilhas = _mapa(f, cab), _trilhas(f, cab)
        somas, setores, sem_conferir = [hashlib.md5() for _ in trilhas], [], 0
        dados_em = next((i for i, t in enumerate(trilhas) if t[0] != "AUDIO"), None)
        por_quadro = [i for i, (_, _, n) in enumerate(trilhas) for _ in range(n + -n % 4)]

        def bloco(n, profundo=0):
            tipo, onde, comprimento, soma = mapa[n]
            if tipo == _PROPRIO:
                if onde >= n or profundo > 50:
                    raise Defeito(f"bloco {n} aponta para lugar nenhum")
                return bloco(onde, profundo + 1)
            if tipo == _PAI:
                raise NaoSuportado("CHD que depende de outro")
            f.seek(onde)
            lido = f.read(comprimento)
            if len(lido) < comprimento:
                raise Defeito(f"arquivo cortado no bloco {n} de {len(mapa)}")
            try:
                claro = lido if tipo == _NENHUM else _descomprimir(cab["codecs"][tipo], lido, cab["bloco"])
            except (zlib.error, lzma.LZMAError, struct.error, IndexError, Defeito) as erro:
                raise Defeito(f"bloco {n} de {len(mapa)} corrompido") from erro
            if claro is not None and binascii.crc_hqx(claro, 0xFFFF) != soma:
                raise Defeito(f"bloco {n} de {len(mapa)} corrompido")
            return claro

        completas = [True] * len(trilhas)
        for n in range(len(mapa)):
            claro = bloco(n)
            if n % 500 == 0:
                avisar(n, len(mapa))
            if claro is None:
                sem_conferir += 1
            if not trilhas:
                if claro is not None and len(setores) < GUARDAR:
                    setores += [claro[i : i + 2048] for i in range(0, len(claro), 2048)]
                continue
            por_bloco = cab["bloco"] // QUADRO
            for i in range(por_bloco):
                quadro = n * por_bloco + i
                if quadro >= len(por_quadro):
                    break
                t = por_quadro[quadro]
                tipo, inicio, quantos = trilhas[t]
                if quadro - inicio >= quantos:
                    continue
                if claro is None:
                    completas[t] = False
                    continue
                setor = claro[i * QUADRO : i * QUADRO + SETOR]
                if tipo == "AUDIO":  # o CHD guarda o áudio com os bytes trocados em relação ao .bin
                    trocado = bytearray(SETOR)
                    trocado[0::2], trocado[1::2] = setor[1::2], setor[0::2]
                    somas[t].update(trocado)
                    continue
                cru = tipo.endswith("_RAW")
                somas[t].update(setor if cru else setor[:2048])
                if t == dados_em and len(setores) < GUARDAR:
                    pulo = (24 if setor[15] == 2 else 16) if cru else 0
                    setores.append(setor[pulo : pulo + 2048])
    return {
        "trilhas": [s.hexdigest() for s, ok in zip(somas, completas) if ok],
        "setores": setores,
        "sem_conferir": sem_conferir,
    }


def sistema(setores) -> str | None:
    """De que console é o disco, pelo que ele mesmo diz."""
    if len(setores) > 16 and setores[16][1:6] == b"CD001" and setores[16][8:19] == b"PLAYSTATION":
        return "PS"
    return "PCECD" if any(b"PC Engine CD-ROM SYSTEM" in s for s in setores) else None


def main(caminho) -> dict:
    """O que core/saude.py lê: `trilhas` e `sistema`, ou `defeito`, ou `aberto` (por que não deu para conferir)."""
    try:
        r = conferir(caminho)
    except Defeito as erro:
        return {"defeito": str(erro)}
    except NaoSuportado as erro:
        return {"aberto": str(erro)}
    out = {"trilhas": r["trilhas"], "sistema": sistema(r["setores"])}
    if r["sem_conferir"]:
        out["aberto"] = "parte do disco usa uma compressão que este PC não abre"
    return out


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1])))
