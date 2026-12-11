"""Progresso por jogo dentro de coleção, ranking/estatísticas por entrada e "tenho em" de vários lugares."""
import json
import unittest

import isolamento  # noqa: F401 - HOME, config e caches de teste (antes de core/server)
from core import colecao as col
from core import library as lm
from core import onde_roda as orr
from tests.test_api import BaseAPI


def colecao(nome="N. Sane Trilogy"):
    g = lm._blank_game(nome, "PlayStation 4")
    g["tipo_card"] = "colecao"
    g["edicoes"] = [
        {"id": "c1", "nome": "Crash Bandicoot", "tipo": "item", "progresso": {}},
        {"id": "c2", "nome": "Crash Bandicoot 2", "tipo": "item", "progresso": {}},
        {"id": None, "nome": "Edição velha", "tipo": "edicao", "progresso": {"nota": 3}},
    ]
    return g


class TestProgresso(unittest.TestCase):
    def test_definir_valida_e_apaga(self):
        g = colecao()
        p = col.definir(g, "Crash Bandicoot 2", {"nota": "9,5".replace(",", "."), "finalizado": True, "tempo": "12:30:00"})
        self.assertEqual(p, {"nota": 9.5, "finalizado": True, "tempo": "12:30:00", "iniciado": True})
        col.definir(g, "Crash Bandicoot 2", {"nota": None, "finalizado": False})
        self.assertNotIn("nota", g["edicoes"][1]["progresso"])
        with self.assertRaises(ValueError):
            col.definir(g, "Crash Bandicoot 2", {"nota": 12})
        with self.assertRaises(ValueError):
            col.definir(g, "Edição velha", {"nota": 5})  # versão não tem progresso próprio
        with self.assertRaises(ValueError):
            col.definir(g, "Crash Bandicoot", {"cor": "azul"})

    def test_tempo_do_item_passa_pela_validacao_do_card(self):
        """Revisão da rodada 2, #6: "31h" era gravado e contava 0 h."""
        g = colecao()
        with self.assertRaises(ValueError):
            col.definir(g, "Crash Bandicoot 2", {"tempo": "31h"})
        self.assertEqual(col.definir(g, "Crash Bandicoot 2", {"tempo": "5:07"})["tempo"], "05:07:00")
        self.assertNotIn("tempo", col.definir(g, "Crash Bandicoot 2", {"tempo": "0"}))

    def test_ranking_e_estatisticas_contam_entradas_e_nao_edicoes(self):
        g = colecao()
        col.definir(g, "Crash Bandicoot", {"nota": 8, "finalizado": True, "tempo": "10:00:00"})
        col.definir(g, "Crash Bandicoot 2", {"nota": 9, "iniciado": True, "tempo": "02:30:00"})
        r = col.ranking([g])
        self.assertEqual([(x["nome"], x["nota"]) for x in r], [("Crash Bandicoot 2 (N. Sane Trilogy)", 9.0), ("Crash Bandicoot (N. Sane Trilogy)", 8.0)])
        e = col.estatisticas([g])
        self.assertEqual((sorted(e["notas"]), e["finalizados"], e["jogando"], e["horas"]), ([8.0, 9.0], 1, 1, 12.5))
        g["oculto"] = True
        self.assertEqual(col.ranking([g]), [])


class TestUnificar(unittest.TestCase):
    def test_colecao_guarda_o_progresso_na_entrada_e_versao_no_card(self):
        from core import edicoes
        colec = lm._blank_game("N. Sane Trilogy", "PlayStation 4", "nst")
        jogo = lm._blank_game("Crash Bandicoot", "PlayStation 4", "crash")
        jogo.update(nota=8, finalizado=True, tempo="10:00:00")
        lib = {"games": [colec, jogo]}
        edicoes.unificar(lib, "nst", ["crash"], tipo="colecao")
        self.assertIsNone(colec.get("nota"))
        self.assertFalse(colec.get("finalizado"))
        entrada = colec["edicoes"][0]
        self.assertEqual((entrada["tipo"], entrada["progresso"]["nota"], entrada["progresso"]["finalizado"]), ("item", 8, True))
        self.assertEqual([x["nome"] for x in col.ranking([colec])], ["Crash Bandicoot (N. Sane Trilogy)"])
        versao = lm._blank_game("Hades", "Steam", "h1")
        antigo = lm._blank_game("Hades Classic", "Xbox", "h2")
        antigo.update(nota=7)
        lib2 = {"games": [versao, antigo]}
        edicoes.unificar(lib2, "h1", ["h2"], tipo="versao")
        self.assertEqual(versao["nota"], 7)  # versão: uma nota só, no card


class TestTenhos(unittest.TestCase):
    def test_lista_de_posse_de_varias_lojas(self):
        g = lm._blank_game("Celeste", "Nintendo Switch")
        g["fontes"] = ["steam", "switch", "wishlist:xbox", "rom:GBA"]
        self.assertEqual([t["rotulo"] for t in orr.tenhos(g)], ["Switch", "Steam"])
        g["jogar"] = {"estado": "tenho", "plataforma": "pc", "loja": "GOG"}
        self.assertEqual([t["rotulo"] for t in orr.tenhos(g)], ["Switch", "Steam", "GOG"])
        self.assertEqual(orr.tenhos(lm._blank_game("Nada", "PS4")), [])


class TestRotas(BaseAPI):
    def setUp(self):
        self.c = colecao()
        self.gravar_biblioteca([self.c])

    def test_progresso_grava_e_aparece_nas_estatisticas_e_no_catalogo(self):
        status, d = self.pedir("/api/colecao/progresso", {"id": self.c["id"], "entrada": "Crash Bandicoot", "campos": {"nota": 9, "finalizado": True}})
        self.assertEqual((status, d["progresso"]["nota"]), (200, 9.0))
        salvo = json.loads(self.lib_path.read_text())["games"][0]
        self.assertEqual(salvo["edicoes"][0]["progresso"]["nota"], 9.0)
        status, e = self.pedir("/api/estatisticas")
        self.assertEqual((e["com_nota"], e["zerados"]), (1, 1))
        status, d = self.pedir("/api/colecao/progresso", {"id": self.c["id"], "entrada": "Nope", "campos": {"nota": 1}})
        self.assertEqual(status, 400)
        status, d = self.pedir("/api/colecao/progresso", {"id": "x", "entrada": "Crash Bandicoot", "campos": {}})
        self.assertEqual(status, 404)

    def test_catalogo_traz_tenho_em(self):
        g = lm._blank_game("Celeste", "Nintendo Switch")
        g["fontes"] = ["switch", "steam"]
        self.gravar_biblioteca([g])
        status, cat = self.pedir("/api/tv/catalog")
        card = next(x for x in cat if x["name"] == "Celeste")
        self.assertEqual([t["rotulo"] for t in card["tracking"]["tenho_em"]], ["Switch", "Steam"])


if __name__ == "__main__":
    unittest.main()
