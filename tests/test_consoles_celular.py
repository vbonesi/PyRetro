"""S1 (Sortear "dá para jogar no celular") e S2 (console de cada card, inclusive entradas de coleção)."""
import unittest

import isolamento  # noqa: F401 - HOME, config e caches de teste (antes de core/server)
from core import consoles as cs
from core import library as lm
from core import sortear
from tests.test_api import BaseAPI


class TestConsoles(unittest.TestCase):
    def test_moderno_retro_e_entrada_de_colecao(self):
        t = {"onde_roda": {"ps4": {"existe": True}, "switch": {"existe": True}, "xbox": {"existe": False}}, "fontes": ["wishlist:psn"]}
        self.assertEqual(cs.de_card(t), ["switch", "ps4"])  # ordem de prioridade; tenho ou quero não importa
        self.assertEqual(cs.de_card({"fontes": ["rom:GBA"]}, None), ["GBA"])
        self.assertEqual(cs.de_card({}, "SFC"), ["SFC"])
        colecao = {"onde_roda": {"switch": {"existe": True}}, "edicoes": [
            {"tipo": "item", "rom": "rom:GBA"}, {"tipo": "item", "rom": "rom:GBA"}, {"tipo": "item", "rom": "rom:GB"},
            {"tipo": "item", "rom": None}, {"tipo": "versao", "rom": "rom:MD"}, {"tipo": "item", "rom": "rom:PS2"}]}
        self.assertEqual(cs.de_card(colecao), ["switch", "GBA", "GB"])  # PS2 e versão não contam


class TestCelular(unittest.TestCase):
    def test_pool_so_retro_no_drive_e_android_nativo(self):
        cfg = {"systems": {"GBA": {"exts": ["gba"], "capas": "GBA"}, "PS": {"exts": ["cue"], "capas": "PS"}}, "heavy_systems": {"N64": {"nome": "N64"}, "PS2": {"nome": "PS2"}}}
        catalog = {"GBA": [{"name": "Advance Wars.gba", "is_dir": False}, {"name": "pasta", "is_dir": True}], "PS": [{"name": "Crash.cue", "is_dir": False}],
                   "N64": [{"name": "Banjo.z64"}], "PS2": [{"name": "GTA.iso"}]}
        android = lm._blank_game("Cut the Rope", "Android", "ctr"); android["fontes"] = ["xbox"]
        desejo = lm._blank_game("Wish", "Android", "w"); desejo["fontes"] = ["wishlist:steam"]
        switch = lm._blank_game("Zelda", "Nintendo Switch", "z"); switch["fontes"] = ["switch"]
        oculto = lm._blank_game("Escondido", "Android", "o"); oculto["fontes"] = ["xbox"]; oculto["oculto"] = True
        pool = sortear._pool_celular(cfg, catalog, {"games": [android, desejo, switch, oculto]})
        self.assertEqual(sorted((c, n) for c, n, _ in pool), [("GBA", "Advance Wars.gba"), ("N64", "Banjo.z64"), ("ctr", "Cut the Rope")])

    def test_celular_e_grupo_do_sortear(self):
        self.assertIn("celular", sortear.GRUPOS_ONDE_JOGAR)
        cfg = {"systems": {"FC": {"exts": ["nes"], "capas": "NES"}}, "heavy_systems": {}}
        pool = sortear.build_pool(cfg, __import__("pathlib").Path("/nonexistent"), {"FC": [{"name": "Mario.nes", "is_dir": False}]}, "celular", library={"games": []})
        self.assertEqual(pool, [("FC", "Mario.nes", "leve")])


class TestRotas(BaseAPI):
    def test_grupo_e_regra_do_celular_e_consoles_no_catalogo(self):
        status, d = self.pedir("/api/sortear/systems")
        self.assertIn("celular", [g["code"] for g in d["grupos"]])
        status, d = self.pedir("/api/sortear/celular")
        self.assertEqual(status, 200)
        self.assertIn("Android", d["regra"])
        self.assertEqual(d["total"], len(d["jogos"]))
        g = lm._blank_game("Colecao", "Nintendo Switch", "col"); g["fontes"] = ["switch"]
        g["tipo_card"] = "colecao"; g["edicoes"] = [{"tipo": "item", "nome": "Jogo GBA", "rom": "rom:GBA"}]
        g["onde_roda"] = {"switch": {"existe": True, "gb": None, "manual": False}}
        self.gravar_biblioteca([g])
        status, cat = self.pedir("/api/tv/catalog")
        card = next(x for x in cat if x["name"] == "Colecao")
        self.assertEqual(card["consoles"], ["switch", "GBA"])


if __name__ == "__main__":
    unittest.main()
