"""R1 (plano de 07/12/2026): cartões da tela Sistemas (core/sistemas.py) e a rota /api/tv/systems."""
import json
import urllib.request
import unittest
from pathlib import Path

import isolamento  # noqa: F401 - HOME, config e caches de teste (antes de core/server)
from core import library as lm
from core import sistemas as si
from tests.test_api import BaseAPI

CASOS = json.loads((Path(__file__).parent / "fixtures" / "sistemas_casos.json").read_text())


def item(c):
    """Caso neutro -> item no formato do catálogo da TV."""
    t = {"fontes": c["fontes"], "iniciado": c.get("iniciado", False), "finalizado": c.get("finalizado", False), "port": c.get("port", False),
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
        self.assertEqual([c["code"] for c in d["grupos"][0]["cartoes"]], ["switch", "ps4", "xbox", "steam", "pc", "switch2", "celular"])
        retro = {c["code"]: c["contagem"] for c in d["grupos"][1]["cartoes"]}
        self.assertEqual(retro, {"SFC": 1, "SMS": 1, "PS2": 1, "xbox360": 1, "N64": 1})
        cartao = d["grupos"][0]["cartoes"][4]
        self.assertEqual((cartao["nome"], cartao["contagem"], cartao["logo"]), ("PC", 4, "pc"))
        self.assertEqual(d["total"], len(self.itens))

    def test_port_e_marca_e_nao_cartao(self):
        # 08/12/2026: o jogo com port fica no console original; não existe mais o cartão Port.
        self.assertNotIn("port", si.CODIGOS)
        sm64 = next(g for g in self.itens if g["id"] == "sm64port")
        self.assertTrue(si.eh_port(sm64))
        self.assertFalse(si.eh_port(next(g for g in self.itens if g["id"] == "ct")))

    def test_consoles_compartilhados(self):
        # 11/12/2026: "joguei em" (Xbox 360, celular, retrô emulado) e a compra no celular põem o jogo no cartão certo.
        from core import consoles as co
        for c in CASOS["consoles"]:
            self.assertEqual(co.de_card(c["tracking"], c.get("code"), c.get("plataforma")), c["esperado"], c["caso"])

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


class StorageFalso:
    def __init__(self, arquivos):
        self.arquivos = arquivos

    def list(self, prefix=""):
        return [{"path": p, "size": len(d)} for p, d in self.arquivos.items() if p.startswith(prefix)]

    def get(self, path):
        return self.arquivos[path]


class TestLogos(unittest.TestCase):
    SVG = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><path d="M0 0h10v10z"/></svg>'

    def test_com_a_pasta_baixa_sem_ela_volta_a_silhueta(self):
        import tempfile
        from core import logos
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "logos"
            r = logos.sincronizar(StorageFalso({"logos/switch.svg": self.SVG, "logos/ps4.svg": b'<svg onload="x()"></svg>',
                                                "logos/../fora.svg": self.SVG, "logos/Steam.svg": self.SVG}), cache)
            self.assertEqual((r["baixados"], r["recusados"]), (["switch"], ["ps4"]))
            self.assertEqual(logos.disponiveis(cache), {"switch"})
            self.assertIsNotNone(logos.caminho(cache, "switch"))
            self.assertIsNone(logos.caminho(cache, "../switch"))
            r = logos.sincronizar(StorageFalso({}), cache)   # pasta sumiu do Drive
            self.assertEqual((r["removidos"], logos.disponiveis(cache)), (["switch"], set()))


class TestRotaLogos(BaseAPI):
    def test_logo_servido_e_marcado_no_cartao(self):
        import server as srv
        antigo = srv.LOGOS_CACHE
        srv.LOGOS_CACHE = self.raiz / "cache" / "logos"
        try:
            srv.LOGOS_CACHE.mkdir(parents=True, exist_ok=True)
            (srv.LOGOS_CACHE / "switch.svg").write_bytes(TestLogos.SVG)
            status, d = self.pedir("/api/tv/systems")
            cartoes = {c["code"]: c for g in d["grupos"] for c in g["cartoes"]}
            self.assertTrue(cartoes["switch"]["temLogo"]); self.assertFalse(cartoes["ps4"]["temLogo"])
            with urllib.request.urlopen(self.url + "/api/tv/logos/switch.svg", timeout=10) as r:
                self.assertEqual((r.headers["Content-Type"], r.read()), ("image/svg+xml", TestLogos.SVG))
            self.assertEqual(self.pedir("/api/tv/logos/ps4.svg")[0], 404)
        finally:
            srv.LOGOS_CACHE = antigo
