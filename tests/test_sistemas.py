"""R1 (plano de 07/12/2026): cartões da tela Sistemas (core/sistemas.py) e a rota /api/tv/systems."""
import json
import unittest
from pathlib import Path

from core import library as lm
from core import sistemas as si
from tests.test_api import BaseAPI

CASOS = json.loads((Path(__file__).parent / "fixtures" / "sistemas_casos.json").read_text())


def item(c):
    """Caso neutro -> item no formato do catálogo da TV."""
    t = {"fontes": c["fontes"], "iniciado": c.get("iniciado", False), "finalizado": c.get("finalizado", False),
         "tenho_em": [{"plataforma": "pc", "loja": l, "rotulo": l} for l in c["lojas_pc"]],
         "onde_roda": {p: {"existe": True} for p in c["consoles"] if p in ("switch", "ps4", "xbox", "pc", "switch2")}}
    g = {"id": c["id"], "name": c["id"], "tracking": t, "consoles": c["consoles"], "local": False}
    if c.get("code"):
        g["code"] = c["code"]
    if c.get("desejo"):
        g["desejo"] = True
    return g


class TestRegra(unittest.TestCase):
    itens = [item(c) for c in CASOS["itens"]]

    def test_casos_compartilhados(self):
        for codigo, ids in CASOS["esperado"].items():
            self.assertEqual([g["id"] for g in si.do_sistema(self.itens, codigo)], ids, codigo)

    def test_pc_soma_epic_gog_amazon_e_steam_fica_separada(self):
        pc = {g["id"] for g in si.do_sistema(self.itens, "pc")}
        self.assertTrue({"hades", "control", "amazon"} <= pc)
        self.assertNotIn("fez", pc)

    def test_grupos_e_retro_sem_jogo_some(self):
        d = si.sistemas(self.itens)
        self.assertEqual([g["id"] for g in d["grupos"]], ["modernos", "retro", "listas"])
        self.assertEqual([c["code"] for c in d["grupos"][0]["cartoes"]], ["switch", "ps4", "xbox", "steam", "pc", "switch2"])
        retro = {c["code"]: c["contagem"] for c in d["grupos"][1]["cartoes"]}
        self.assertEqual(retro, {"SFC": 1, "PS2": 1})
        cartao = d["grupos"][0]["cartoes"][4]
        self.assertEqual((cartao["nome"], cartao["contagem"], cartao["logo"]), ("PC", 4, "pc"))
        self.assertEqual(d["total"], len(self.itens))

    def test_codigo_desconhecido(self):
        with self.assertRaises(ValueError):
            si.do_sistema(self.itens, "wii")


class TestRota(BaseAPI):
    def test_contagens_batem_com_a_biblioteca(self):
        quero = lm._blank_game("Quero Muito", "Nintendo Switch", "q"); quero["fontes"] = ["wishlist:switch"]
        quero["onde_roda"] = {"switch": {"existe": True, "gb": None, "manual": False}}; quero["jogar"] = {"estado": "quero", "plataforma": "switch", "loja": None}
        tenho = lm._blank_game("Ja Tenho", "Nintendo Switch", "t"); tenho["fontes"] = ["switch"]
        tenho["onde_roda"] = {"switch": {"existe": True, "gb": None, "manual": False}}; tenho["jogar"] = {"estado": "tenho", "plataforma": "switch", "loja": None}
        epic = lm._blank_game("Da Epic", "PC", "e"); epic["fontes"] = ["heroic:epic"]
        self.gravar_biblioteca([quero, tenho, epic])
        status, d = self.pedir("/api/tv/systems")
        self.assertEqual(status, 200)
        cartoes = {c["code"]: c["contagem"] for g in d["grupos"] for c in g["cartoes"]}
        self.assertEqual(cartoes["switch"], 2)
        self.assertEqual(cartoes["pc"], 1)
        self.assertEqual(cartoes["desejados"], 1)
        status, d = self.pedir("/api/tv/systems?code=switch")
        self.assertEqual((status, d["ids"]), (200, ["q", "t"]))
        self.assertEqual(self.pedir("/api/tv/systems?code=wii")[0], 400)


if __name__ == "__main__":
    unittest.main()
