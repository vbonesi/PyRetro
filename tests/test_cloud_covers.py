import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import isolamento  # noqa: F401
from core import cloud, cloud_sync, library, cloud_covers as covers

class TestCovers(unittest.TestCase):
    def test_demand_upload_content_addressing_and_integrity(self):
        store=cloud.MemoryStorage();self.assertEqual(store.list('capas'),[])
        first=covers.publish(store,'água',b'first');covers.publish(store,'água',b'first')
        self.assertEqual(len(store.list('capas')),2);self.assertEqual(covers.get(store,'água'),b'first')
        covers.publish(store,'água',b'second');self.assertEqual(covers.get(store,'água'),b'second')
        self.assertTrue(store.exists('capas/blobs/'+first['sha256']))
        store.put('capas/blobs/'+covers.publish(store,'other',b'bytes')['sha256'],b'wrong',overwrite=True)
        with self.assertRaises(ValueError):covers.get(store,'other')
        with self.assertRaises(cloud.NotFound):covers.get(store,'not-displayed')


class Sincrono:
    def __init__(self):
        self.fila = []

    def submit(self, f):
        self.fila.append(f)

    def rodar(self):
        fila, self.fila = self.fila, []
        for f in fila:
            f()


class TestExibidas(unittest.TestCase):
    """S2: servir a capa não lê a Biblioteca; identidade e envio ficam no worker."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "capas").mkdir()
        (self.root / "capas" / "jogo.png").write_bytes(b"canonica")
        self.rom = self.root / "Chrono Trigger.png"
        self.rom.write_bytes(b"do-sistema")
        self.lib = self.root / "library.json"
        self.gravar([{"id": "jogo", "nome": "Chrono Trigger", "plataforma": "SNES", "capa": "capas/jogo.png"}])
        self.cfg = {"cloud": {"remote": "teste:"}, "pc": {"library_root": str(self.root)}}
        self.store, self.pool = cloud.MemoryStorage(), Sincrono()
        for alvo, nome, valor in ((covers, "_pool", self.pool), (covers, "_completed", {}), (covers, "_pending", set()),
                                  (covers, "_library_cache", {}), (cloud_sync, "storage", lambda cfg: self.store)):
            patcher = mock.patch.object(alvo, nome, valor)
            patcher.start()
            self.addCleanup(patcher.stop)

    def gravar(self, jogos):
        self.lib.write_text(json.dumps({"games": jogos}))

    def test_requisicao_nao_le_a_biblioteca_e_o_envio_usa_a_capa_do_card(self):
        with mock.patch.object(library, "load_library", wraps=library.load_library) as leu:
            covers.displayed_rom(self.cfg, "SFC", "Chrono Trigger", self.rom)
            self.assertEqual(leu.call_count, 0)
            self.pool.rodar()
            self.assertEqual(covers.get(self.store, "jogo"), b"canonica")
            covers.displayed_rom(self.cfg, "SFC", "Chrono Trigger", self.rom)
            self.assertEqual(self.pool.fila, [])  # já vista: nem entra na fila
            covers.displayed_library(self.cfg, "capas/jogo.png", self.root / "capas" / "jogo.png")
            self.pool.rodar()
            self.assertEqual(leu.call_count, 1)  # a Biblioteca guardada serve para as duas rotas

    def test_biblioteca_mudada_resolve_de_novo_sem_reenviar_a_mesma_capa(self):
        covers.displayed_rom(self.cfg, "SFC", "Chrono Trigger", self.rom)
        self.pool.rodar()
        self.gravar([{"id": "jogo", "nome": "Chrono Trigger", "plataforma": "SNES", "capa": "capas/jogo.png", "nota": 9}])
        os.utime(self.lib, ns=(1, 1))
        with mock.patch.object(covers, "publish") as publicar:
            covers.displayed_rom(self.cfg, "SFC", "Chrono Trigger", self.rom)
            self.pool.rodar()
        publicar.assert_not_called()

    def test_capa_grande_demais_nao_e_relida_a_cada_exibicao(self):
        grande = self.root / "grande.png"
        grande.write_bytes(b"12345")
        with mock.patch.object(covers, "MAX_BYTES", 4), mock.patch.object(covers, "publish") as publicar:
            with self.assertLogs("pyretro", "WARNING"):
                covers.displayed_rom(self.cfg, "SFC", "Outro", grande)
                self.pool.rodar()
            covers.displayed_rom(self.cfg, "SFC", "Outro", grande)
            self.assertEqual(self.pool.fila, [])
        publicar.assert_not_called()
