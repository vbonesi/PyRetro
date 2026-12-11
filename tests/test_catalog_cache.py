"""S6/S7: catálogo montado uma vez, gzip nos JSON grandes e capas versionadas guardadas pelo navegador."""
import gzip
import json
import os
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

import isolamento  # noqa: F401
from test_api import BaseAPI
from core import catalog_cache


class TestCache(unittest.TestCase):
    def setUp(self):
        self.agora, self.montagens = 0.0, 0
        self.cache = catalog_cache.Cache(ttl=30, clock=lambda: self.agora)

    def montar(self):
        self.montagens += 1
        return [{"n": self.montagens, "tracking": {}}]

    def test_reaproveita_e_devolve_copia(self):
        primeiro = self.cache.obter("a", self.montar)
        primeiro[0]["tracking"]["sujo"] = True
        self.assertEqual(self.cache.obter("a", self.montar), [{"n": 1, "tracking": {}}])

    def test_assinatura_invalidacao_e_prazo_remontam(self):
        self.cache.obter("a", self.montar)
        self.cache.obter("b", self.montar)
        self.cache.invalidar()
        self.cache.obter("b", self.montar)
        self.agora = 31
        self.cache.obter("b", self.montar)
        self.assertEqual(self.montagens, 4)

    def test_assinatura_da_pasta_ve_arquivo_sobrescrito(self):
        with tempfile.TemporaryDirectory() as tmp:
            capa = Path(tmp) / "capa.png"
            capa.write_bytes(b"1")
            antes = catalog_cache.assinatura_pasta(Path(tmp))
            os.utime(capa, ns=(1, 1))
            self.assertNotEqual(catalog_cache.assinatura_pasta(Path(tmp)), antes)
            self.assertEqual(catalog_cache.assinatura_pasta(Path(tmp) / "nao-existe")[1], None)

    def test_pedidos_simultaneos_montam_uma_vez(self):
        libera = threading.Event()

        def devagar():
            libera.wait(5)
            return self.montar()
        fios = [threading.Thread(target=self.cache.obter, args=("a", devagar)) for _ in range(4)]
        for f in fios:
            f.start()
        libera.set()
        for f in fios:
            f.join(5)
        self.assertEqual(self.montagens, 1)

    def test_assinatura_muda_com_o_arquivo(self):
        with tempfile.TemporaryDirectory() as tmp:
            alvo = Path(tmp) / "a"
            antes = catalog_cache.assinatura([alvo])
            alvo.write_text("1")
            depois = catalog_cache.assinatura([alvo])
            os.utime(alvo, ns=(1, 1))
            self.assertEqual(len({antes, depois, catalog_cache.assinatura([alvo])}), 3)


class TestRespostas(BaseAPI):
    def baixar(self, rota, **headers):
        with urllib.request.urlopen(urllib.request.Request(self.url + rota, headers=headers), timeout=30) as r:
            return r.headers, r.read()

    def test_catalogo_reflete_rom_nova_e_biblioteca_gravada(self):
        nomes = lambda: {g["name"] for g in self.pedir("/api/tv/catalog")[1]}
        self.assertNotIn("Terranigma", nomes())
        (self.raiz / "ROMs" / "SFC" / "Terranigma.sfc").write_bytes(b"rom")
        self.addCleanup((self.raiz / "ROMs" / "SFC" / "Terranigma.sfc").unlink)
        self.assertIn("Terranigma", nomes())
        self.gravar_biblioteca([{"id": "x", "nome": "Jogo Gravado", "plataforma": "PC", "fontes": ["steam"], "nomes_alt": []}])
        self.assertIn("Jogo Gravado", nomes())

    def test_json_grande_sai_compactado_so_para_quem_aceita(self):
        self.gravar_biblioteca([{"id": str(i), "nome": f"Jogo {i:04d}", "plataforma": "PC", "fontes": ["steam"], "nomes_alt": []}
                                for i in range(300)])
        headers, corpo = self.baixar("/api/tv/catalog", **{"Accept-Encoding": "gzip"})
        self.assertEqual(headers["Content-Encoding"], "gzip")
        self.assertEqual(int(headers["Content-Length"]), len(corpo))
        plano_headers, plano = self.baixar("/api/tv/catalog")
        self.assertIsNone(plano_headers["Content-Encoding"])
        self.assertEqual(json.loads(gzip.decompress(corpo)), json.loads(plano))
        self.assertIsNone(self.baixar("/api/csrf", **{"Accept-Encoding": "gzip"})[0]["Content-Encoding"])

    def test_capa_versionada_fica_no_navegador(self):
        capa = "/images/SFC/Chrono%20Trigger.png"
        self.assertEqual(self.baixar(capa + "?v=1")[0]["Cache-Control"], "private, max-age=86400")
        self.assertIsNone(self.baixar(capa)[0]["Cache-Control"])



class TestInvalidacao(unittest.TestCase):
    """Revisão da rodada 2, #2: fim de job e fim de sessão de jogo valem como POST (o que mudou nem sempre está na
    assinatura: conteúdo de pasta de jogo, instalação da Steam)."""

    def setUp(self):
        from test_api import srv
        self.srv = srv
        self.geracao = lambda: srv.CATALOGO._generation

    def test_fim_de_job_invalida(self):
        import queue
        antes = self.geracao()
        q = queue.Queue(maxsize=10)
        self.srv._emit_job(q, {"type": "log", "line": "x"})
        self.assertEqual(self.geracao(), antes)
        self.srv._emit_job(q, {"type": "job_done"})
        self.assertGreater(self.geracao(), antes)

    def test_fim_de_sessao_invalida(self):
        from unittest import mock
        antes = self.geracao()
        with mock.patch.object(self.srv, "load_config", return_value={}), \
                mock.patch.object(self.srv.cloud_sync_mod, "auto", return_value=False), \
                mock.patch.object(self.srv.LIBRARY_POLLER, "trigger"):
            self.srv._cloud_after_play()
        self.assertGreater(self.geracao(), antes)

if __name__ == "__main__":
    unittest.main()
