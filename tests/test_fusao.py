"""Regra única de fusão de cards (core/fusao.py): a tabela campo → regra que juntar, fundir e unificar usam."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import isolamento  # noqa: F401 - HOME, config e caches de teste (antes de core/server)

from core import fusao


class TestSomarProgresso(unittest.TestCase):
    def cards(self):
        return ({"nota": 7, "tempo": "10:00:00", "data_final": "2025-01-01", "observacoes": "a", "plataforma": "Steam"},
                {"nota": 9, "tempo": "02:30:00", "data_final": "2026-05-01", "observacoes": "b", "plataforma": "Switch",
                 "finalizado": True})

    def test_fundir_fica_com_a_maior_nota(self):
        fica, sai = self.cards()
        fusao.somar_progresso(fica, sai, nota="maior")
        self.assertEqual((fica["nota"], fica["tempo"], fica["data_final"], fica["finalizado"]), (9, "12:30:00", "2026-05-01", True))
        self.assertEqual(fica["observacoes"], "a\n[Switch] b")

    def test_unificar_fica_com_a_nota_do_card_que_fica(self):
        fica, sai = self.cards()
        fusao.somar_progresso(fica, sai, nota="fica")
        self.assertEqual(fica["nota"], 7)
        fica["nota"] = None
        fusao.somar_progresso(fica, sai, nota="fica")
        self.assertEqual(fica["nota"], 9)

    def test_unificar_nao_troca_nota_zero(self):
        """Revisão da rodada 2, #5: a mesma regra de nota 0 de `juntar`/`completar`."""
        fica, sai = self.cards()
        fica["nota"] = 0
        fusao.somar_progresso(fica, sai, nota="fica")
        self.assertEqual(fica["nota"], 0)
        fica, sai = self.cards()
        fica["nota"], sai["nota"] = None, 0
        fusao.somar_progresso(fica, sai, nota="fica")
        self.assertEqual(fica["nota"], 0)

    def test_completar_so_preenche_o_que_falta(self):
        fica = {"genero": "", "nota": 5}
        fusao.completar(fica, {"genero": "RPG", "nota": 8}, ("genero", "nota"))
        self.assertEqual(fica, {"genero": "RPG", "nota": 5})

    def test_completar_nao_troca_nota_zero(self):
        fica = {"nota": 0, "tempo": 0}
        fusao.completar(fica, {"nota": 8, "tempo": "01:00:00"}, ("nota", "tempo"))
        self.assertEqual(fica, {"nota": 0, "tempo": "01:00:00"})

    def test_politica_desconhecida_recusa(self):
        with self.assertRaises(ValueError):
            fusao.somar_progresso({}, {}, nota="media")


if __name__ == "__main__":
    unittest.main()
