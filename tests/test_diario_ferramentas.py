"""Ferramentas e CLI (processos fora do servidor) devem anotar no diário o que gravam na Biblioteca."""
import json
import tempfile
import unittest
from pathlib import Path

from core import cloud_sync as cs
from core import library as lm


class TestInstalarDiario(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)
        (self.raiz / "Biblioteca").mkdir()
        self.cfg = {"pc": {"library_root": str(self.raiz / "Biblioteca")}, "cloud": {"remote": "x:", "device": "pc"}}
        self.antes = list(lm.AFTER_SAVE_DIFF)
        lm.AFTER_SAVE_DIFF.clear()

    def tearDown(self):
        lm.AFTER_SAVE_DIFF[:] = self.antes
        self.tmp.cleanup()

    def test_gravar_pela_ferramenta_entra_no_diario_e_nao_duplica(self):
        self.assertTrue(cs.instalar_diario(lambda: self.cfg))
        self.assertFalse(cs.instalar_diario(lambda: self.cfg))  # idempotente
        caminho = self.raiz / "Biblioteca" / "library.json"
        biblio = {"games": [lm._blank_game("Jogo", "Steam", "jogo")]}
        lm.save_library(caminho, biblio)
        biblio["games"][0]["nota"] = 9
        biblio["games"].append(lm._blank_game("Novo", "GOG", "novo"))
        lm.save_library(caminho, biblio)
        diario = cs.journal(self.cfg)
        ops = [(r["op"], r["game_id"], r["field"]) for r in diario.rows()]
        self.assertIn(("add", "jogo", None), ops)
        self.assertIn(("set", "jogo", "nota"), ops)
        self.assertIn(("add", "novo", None), ops)
        self.assertEqual(len(ops), len(set(ops)))  # cada mudança uma vez só

    def test_emitir_adds_faltantes_so_para_quem_nunca_teve(self):
        caminho = self.raiz / "Biblioteca" / "library.json"
        a, b = lm._blank_game("A", "Steam", "a"), lm._blank_game("B", "Steam", "b")
        lm.save_library(caminho, {"games": [a, b]}, hooks=False)   # gravação direta: nada no diário
        self.assertEqual(cs.emitir_adds_faltantes(self.cfg), 2)
        self.assertEqual(sorted(r["game_id"] for r in cs.journal(self.cfg).rows() if r["op"] == "add"), ["a", "b"])
        self.assertEqual(cs.emitir_adds_faltantes(self.cfg), 0)  # idempotente

    def test_emitir_removes_faltantes_limpa_fantasmas_uma_vez(self):
        caminho = self.raiz / "Biblioteca" / "library.json"
        a, b = lm._blank_game("A", "Steam", "a"), lm._blank_game("B", "Steam", "b")
        lm.save_library(caminho, {"games": [a, b]}, hooks=False)
        cs.emitir_adds_faltantes(self.cfg)
        lm.save_library(caminho, {"games": [a]}, hooks=False)       # b sumiu sem `remove` (limpeza antiga)
        self.assertEqual(cs.emitir_removes_faltantes(self.cfg, conhecidos=["c"]), 2)   # b (diário) e c (celular)
        rem = sorted(r["game_id"] for r in cs.journal(self.cfg).rows() if r["op"] == "remove")
        self.assertEqual(rem, ["b", "c"])
        self.assertEqual(cs.emitir_removes_faltantes(self.cfg, conhecidos=["c"]), 0)   # idempotente

    def test_outro_arquivo_nao_polui_o_diario(self):
        cs.instalar_diario(lambda: self.cfg)
        lm.save_library(self.raiz / "outra.json", {"games": [lm._blank_game("X", "Steam", "x")]})
        self.assertEqual(cs.journal(self.cfg).count(), 0)


if __name__ == "__main__":
    unittest.main()
