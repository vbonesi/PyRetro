"""Joguei em (11/12/2026): vias pirata/grátis/emulação, Xbox 360, celular e retrô, e a posse comprada na loja do celular."""
import copy
import json
import unittest
from pathlib import Path

import isolamento  # noqa: F401 - HOME, config e caches de teste (antes de core/server)
from core import filtro as fm
from core import onde_roda as orr
from tests.test_api import BaseAPI
from tests.test_mesmo_jogo import card

CASOS = json.loads((Path(__file__).parent / "fixtures" / "sistemas_casos.json").read_text())


class TestModelo(unittest.TestCase):
    def setUp(self):
        orr.usar_indice_roms({})

    def tearDown(self):
        orr.usar_indice_roms(None)

    def test_vias_e_rotulos_compartilhados(self):
        self.assertEqual(list(orr.VIAS), CASOS["vias"])
        for c in CASOS["joguei"]:
            self.assertEqual(orr.rotulo_joguei(c["entrada"]), c["rotulo"])

    def test_posse_compartilhada(self):
        for c in CASOS["posse"]:
            t = copy.deepcopy(c["tracking"])
            self.assertEqual(orr.estado_regra(t)[0], c["estado"], c["caso"])
            self.assertEqual([x["plataforma"] for x in orr.tenhos(t)], c["tenho_em"], c["caso"])

    def test_marca_plataformas_novas(self):
        g = {"nome": "FIFA 14", "fontes": [], "finalizado": True}
        orr.marcar_joguei(g, "xbox360", "pirata")
        orr.marcar_joguei(g, "SFC", "emulacao")
        orr.marcar_joguei(g, "celular", "assinatura", servico="Play Pass ou Apple Arcade")
        self.assertEqual([e["plataforma"] for e in g["joguei_em"]], ["xbox360", "SFC", "celular"])
        self.assertEqual(g.get("onde_roda"), None)   # joguei em não mexe em onde_roda
        self.assertEqual(orr.estado_regra(g)[0], "joguei")
        for plat, via in (("dreamcast", "emulacao"), ("xbox360", "compra"), ("3DS", "emulacao")):
            with self.assertRaises(ValueError):
                orr.marcar_joguei(g, plat, via)
        orr.tirar_joguei(g, "SFC")
        self.assertEqual([e["plataforma"] for e in g["joguei_em"]], ["xbox360", "celular"])

    def test_comprado_no_celular_vira_tenho(self):
        g = {"nome": "Cut the Rope Classic", "fontes": [], "finalizado": True, "jogar": {"estado": "joguei", "plataforma": None, "loja": None}}
        orr.tenho_em(g, "celular")
        self.assertEqual(g["fontes"], ["celular"])
        self.assertEqual(g["jogar"], {"estado": "tenho", "plataforma": "celular", "loja": None})
        self.assertNotIn("onde_roda", g)
        self.assertEqual(orr.tenhos(g), [{"plataforma": "celular", "loja": None, "rotulo": "Celular"}])
        self.assertIsNone(orr.mudanca_regra(g))
        orr.tenho_em(g, "celular")
        self.assertEqual(g["fontes"], ["celular"])   # idempotente

    def test_fonte_celular_sem_jogar_a_regra_poe_tenho(self):
        g = {"nome": "Where's My Water?", "fontes": ["celular"], "finalizado": True, "jogar": {"estado": "joguei", "plataforma": None, "loja": None}}
        self.assertEqual(orr.jogar_efetivo(g), {"estado": "tenho", "plataforma": "celular", "loja": None})
        self.assertEqual(orr.aplicar_regra(g), "tenho")
        self.assertNotIn("celular", g.get("onde_roda") or {})

    def test_filtro_situacao_joguei(self):
        itens = [
            {"id": "a", "name": "FIFA 14", "consoles": ["xbox360"], "tracking": {"fontes": [], "finalizado": True, "jogar": {"estado": "joguei"},
                                                                         "joguei_em": [{"plataforma": "xbox360", "via": "pirata"}]}},
            {"id": "b", "name": "Plague", "consoles": ["xbox", "pc"], "tracking": {"fontes": ["steam"], "tenho_em": [{"plataforma": "pc"}],
                                                                           "joguei_em": [{"plataforma": "xbox", "via": "assinatura"}]}},
            {"id": "c", "name": "Antigo", "consoles": [], "tracking": {"fontes": [], "finalizado": True, "jogar": {"estado": "joguei"}}},
            {"id": "d", "name": "Zelda", "consoles": ["switch"], "tracking": {"fontes": ["switch"], "tenho_em": [{"plataforma": "switch"}]}},
        ]
        nomes = lambda **p: [g["id"] for g in fm.aplicar(itens, fm.normalizar(p))]
        self.assertEqual(nomes(situacao="joguei"), ["a", "b", "c"])
        self.assertEqual(nomes(situacao="joguei", onde="xbox"), ["b"])
        self.assertEqual(nomes(situacao="tenho"), ["b", "d"])


class TestRota(BaseAPI):
    def test_joguei_em_aceita_os_valores_novos(self):
        g = card("Naruto STORM Revolution", "Xbox 360", [])
        self.gravar_biblioteca([g])
        s, d = self.pedir("/api/onde-roda/joguei-em", {"id": g["id"], "plataforma": "xbox360", "via": "pirata"})
        self.assertEqual((s, d["joguei_em"]), (200, [{"plataforma": "xbox360", "loja": None, "via": "pirata", "servico": None}]))
        s, d = self.pedir("/api/onde-roda/joguei-em", {"id": g["id"], "plataforma": "GBA", "via": "emulacao"})
        self.assertEqual((s, len(d["joguei_em"])), (200, 2))
        s, d = self.pedir("/api/onde-roda/joguei-em", {"id": g["id"], "plataforma": "wii", "via": "emulacao"})
        self.assertEqual(s, 400)

    def test_comprado_no_celular_pela_rota(self):
        g = card("Cut the Rope Classic", "Mobile", [])
        self.gravar_biblioteca([g])
        s, d = self.pedir("/api/onde-roda/jogar", {"id": g["id"], "estado": "tenho", "plataforma": "celular"})
        self.assertEqual((s, d["jogar"]), (200, {"estado": "tenho", "plataforma": "celular", "loja": None}))
        self.assertEqual(d["onde_roda"], {})


if __name__ == "__main__":
    unittest.main()
