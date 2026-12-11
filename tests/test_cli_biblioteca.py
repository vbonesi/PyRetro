"""CLI da Biblioteca (retrosync.py): a busca na rede fica fora da trava (1.7) e o
`wishlist-sync` segue a regra do servidor, em que lista manual só acrescenta (4.8)."""
import argparse
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import isolamento  # noqa: F401 - HOME temporário antes de importar o projeto
import retrosync
from core import library as lm


class CliBiblioteca(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.path = self.tmp / "library.json"
        self.cfg = {"pc": {"library_root": str(self.tmp)}, "steam": {}}
        self.travada = False

        @contextlib.contextmanager
        def exclusive(_path):
            self.travada = True
            try:
                yield
            finally:
                self.travada = False

        for alvo in (mock.patch.object(retrosync, "load_config", return_value=self.cfg),
                     mock.patch.object(retrosync.file_lock_mod, "exclusive", exclusive),
                     mock.patch.object(retrosync.generos_mod, "preencher_generos_biblioteca", return_value={})):
            alvo.start()
            self.addCleanup(alvo.stop)

    def gravar(self, *games):
        lm.save_library(self.path, {"games": list(games)}, hooks=False)

    def rodar(self, comando, **args):
        with contextlib.redirect_stdout(io.StringIO()) as saida:
            comando(argparse.Namespace(**args))
        return saida.getvalue()

    def jogo(self, nome, plataforma, fontes):
        g = lm._blank_game(nome, plataforma)
        g["fontes"] = list(fontes)
        return g


class TestRedeForaDaTrava(CliBiblioteca):
    def test_library_refresh_busca_sem_trava_e_grava_com_ela(self):
        self.gravar()

        def ler_steam(_cfg):
            self.assertFalse(self.travada, "a consulta à Steam rodou segurando a trava da Biblioteca")
            return [{"nome": "Celeste", "plataforma": "Steam", "fonte": "steam"}]

        gravacoes = []
        original = lm.save_library

        def save(path, library, *a, **k):
            gravacoes.append(self.travada)
            return original(path, library, *a, **k)

        with mock.patch.object(lm, "read_steam_library", ler_steam), mock.patch.object(lm, "save_library", save):
            self.rodar(retrosync.cmd_library_refresh, source="steam", apply=True)
        self.assertEqual(gravacoes, [True])
        self.assertEqual([g["nome"] for g in lm.load_library(self.path)["games"]], ["Celeste"])

    def test_main_nao_trava_em_volta_dos_comandos_de_rede(self):
        chamadas = []
        with mock.patch.object(retrosync, "_dispatch", lambda args: chamadas.append(self.travada)), \
                mock.patch("sys.argv", ["retrosync.py", "wishlist-sync", "steam", "--apply"]), \
                mock.patch("core.cloud_sync.instalar_diario"):
            retrosync.main()
        self.assertEqual(chamadas, [False])

    def test_capa_achada_nao_desfaz_o_que_mudou_durante_a_busca(self):
        a = self.jogo("A", "Steam", ["steam"])
        self.gravar(a)
        copia = lm.load_library(self.path)
        copia["games"][0]["capa"] = "capas/a.png"
        # Enquanto a busca rodava, o modo TV deu nota ao jogo.
        atual = lm.load_library(self.path)
        atual["games"][0]["nota"] = 9
        lm.save_library(self.path, atual, hooks=False)
        self.assertEqual(retrosync._gravar_capas(self.path, copia["games"]), 1)
        g = lm.load_library(self.path)["games"][0]
        self.assertEqual((g["capa"], g["nota"]), ("capas/a.png", 9))


class TestWishlistSyncDaCli(CliBiblioteca):
    def test_lista_manual_so_acrescenta(self):
        antigo = self.jogo("Bloodborne", "PlayStation 4", ["wishlist:psn"])
        self.gravar(antigo)
        arquivo = self.tmp / "psn.txt"
        arquivo.write_text("Astro Bot\n")
        saida = self.rodar(retrosync.cmd_wishlist_sync, source="psn", arquivo=str(arquivo), apply=True)
        nomes = {g["nome"]: g["fontes"] for g in lm.load_library(self.path)["games"]}
        self.assertEqual(nomes, {"Bloodborne": ["wishlist:psn"], "Astro Bot": ["wishlist:psn"]})
        self.assertIn("nada é removido", saida)
        self.assertNotIn("apagado", saida)

    def test_aceita_as_listas_do_switch(self):
        acao = next(a for a in retrosync.build_parser()._subparsers._group_actions[0].choices["wishlist-sync"]._actions
                    if a.dest == "source")
        self.assertEqual(set(acao.choices), set(lm.WISHLIST_FONTES))

    def test_steam_lista_quem_saiu_sem_apagar(self):
        self.gravar(self.jogo("Hades", "Steam", ["wishlist:steam"]))
        with mock.patch.object(lm, "read_steam_wishlist",
                               return_value=[{"nome": "Celeste", "appid": 1, "genero": None}]):
            saida = self.rodar(retrosync.cmd_wishlist_sync, source="steam", arquivo=None, apply=True)
        nomes = {g["nome"] for g in lm.load_library(self.path)["games"]}
        self.assertEqual(nomes, {"Hades", "Celeste"})
        self.assertIn("aviso: Hades", saida)


if __name__ == "__main__":
    unittest.main()
