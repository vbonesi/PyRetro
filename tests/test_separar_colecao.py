"""Tirar um jogo de dentro de uma coleção (core/edicoes.py:separar), pedido do Victor em 12/12/2026."""
import copy
import json
import unittest

import isolamento  # noqa: F401 - HOME, config e caches de teste (antes de core/server)
from core import edicoes as ed
from core import library as lm
from tests.test_api import BaseAPI


def biblioteca():
    c = lm._blank_game("Disney Classic Games", "Nintendo Switch")
    c["fontes"] = ["wishlist:switch"]
    rom = lm._blank_game("Aladdin", "Nintendo - Nintendo Entertainment System")
    rom["fontes"] = ["rom:FC"]
    rom["_play_sessions"] = {"pc:1": 600}
    outro = lm._blank_game("Aladdin", "Sega - Mega Drive - Genesis")
    outro["fontes"] = ["rom:MD"]
    lib = {"games": [c, rom, outro]}
    ed.unificar(lib, c["id"], [rom["id"], outro["id"]], tipo="colecao")
    return lib, c["id"], rom


class TestSeparar(unittest.TestCase):
    def test_card_volta_com_o_progresso_da_entrada(self):
        lib, cid, rom = biblioteca()
        c = lib["games"][0]
        self.assertIn(rom["id"], c["ids_antigos"])
        self.assertEqual(c["_play_sessions"], {"pc:1": 600})
        entrada = next(e for e in c["edicoes"] if e["id"] == rom["id"])
        entrada["progresso"].update({"nota": 8.0, "finalizado": True, "iniciado": True})
        card = ed.separar(lib, cid, rom["id"])
        self.assertEqual((card["id"], card["plataforma"], card["fontes"]), (rom["id"], rom["plataforma"], ["rom:FC"]))
        self.assertEqual((card["nota"], card["finalizado"], card["iniciado"]), (8.0, True, True))
        self.assertEqual(card["_play_sessions"], {"pc:1": 600})
        self.assertIn(card, lib["games"])
        self.assertNotIn(rom["id"], [e["id"] for e in c["edicoes"]])
        self.assertNotIn(rom["id"], c.get("ids_antigos", []))
        self.assertNotIn("_play_sessions", c)  # a sessão era só do card: não conta em dobro
        self.assertIn("Aladdin", c.get("nomes_alt", []) + [e["nome"] for e in c["edicoes"]])  # o Aladdin de MD segue lá

    def test_progresso_apagado_na_entrada_nao_volta_do_registro(self):
        lib, cid, rom = biblioteca()
        c = lib["games"][0]
        entrada = next(e for e in c["edicoes"] if e["id"] == rom["id"])
        entrada["registro"]["nota"] = 5  # nota antiga do card; na entrada ela foi apagada depois
        entrada["progresso"].pop("nota", None)
        card = ed.separar(lib, cid, rom["id"])
        self.assertIsNone(card["nota"])

    def test_erros(self):
        lib, cid, rom = biblioteca()
        antes = copy.deepcopy(lib)
        with self.assertRaises(ValueError):
            ed.separar(lib, rom["id"] + "x", rom["id"])  # coleção inexistente
        with self.assertRaises(ValueError):
            ed.separar(lib, cid, "nao-existe")
        lib["games"][0]["edicoes"].append({"id": None, "nome": "Final Cut", "tipo": "item", "progresso": {}, "registro": None})
        with self.assertRaises(ValueError):
            ed.separar(lib, cid, None)
        lib["games"][0]["edicoes"].pop()
        lib["games"].append({**lm._blank_game("Aladdin", "Nintendo - Nintendo Entertainment System"), "id": rom["id"]})
        with self.assertRaises(ValueError):
            ed.separar(lib, cid, rom["id"])  # já há card vivo com esse ID
        lib["games"].pop()
        self.assertEqual(lib, antes)


class TestRota(BaseAPI):
    def test_separar_grava_e_recusa(self):
        lib, cid, rom = biblioteca()
        self.gravar_biblioteca(lib["games"])
        status, d = self.pedir("/api/colecao/separar", {"id": cid, "entrada": rom["id"]})
        self.assertEqual((status, d["card"]), (200, rom["id"]))
        salvo = {g["id"]: g for g in json.loads(self.lib_path.read_text())["games"]}
        self.assertIn(rom["id"], salvo)
        self.assertNotIn(rom["id"], [e["id"] for e in salvo[cid]["edicoes"]])
        status, d = self.pedir("/api/colecao/separar", {"id": cid, "entrada": rom["id"]})
        self.assertEqual(status, 400)


if __name__ == "__main__":
    unittest.main()
