"""RL1: catálogo do RecompLauncher só lido, casado pelo IGDB, sem rede e sem o app."""
import json
import tempfile
import unittest
from pathlib import Path

from core import recomp


def _port(id_, nome, igdb=None, systems=("windows",), stars=0, pacote=None, game=None):
    p = {"id": id_, "name": nome, "systems": list(systems), "stars": stars, "game": game or nome}
    if igdb:
        p["about"] = {"igdb": igdb, "name": game or nome}
    if pacote:
        p["android_package"] = pacote
    return p


class TestRecomp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.pasta = Path(self.tmp.name)
        (self.pasta / "cache").mkdir()
        apps = [
            _port("sf64-win", "Star Fox 64 Win", 2591, ("windows",), stars=900),
            _port("sf64", "Star Fox 64 Recompiled", 2591, ("windows", "linux"), stars=500),
            _port("sf64-old", "Star Fox antigo", 2591, ("linux",), stars=9999),
            _port("minish", "Minish Cap Recomp", 1035, ("windows", "android"), stars=46, pacote="com.mstan.minishcaprecomp"),
            _port("gsun", "Golden Sun Decomp", None, ("android",), pacote="com.x.gsun", game="Golden Sun"),
        ]
        (self.pasta / "cache/pc-catalog.json").write_text(json.dumps({"apps": apps, "replaced": {"sf64-old": "sf64"}}))
        (self.pasta / "library.json").write_text(json.dumps({"format": 4, "installed": {"sf64": {"exe": "x"}}}))
        self.lib = {"games": [
            {"id": "sf", "nome": "Star Fox 64", "plataforma": "Nintendo 64", "fontes": ["rom:N64"], "pesquisa": {"igdb_id": 2591}},
            {"id": "mc", "nome": "The Legend of Zelda: The Minish Cap", "plataforma": "GBA", "fontes": ["rom:GBA"], "pesquisa": {"igdb_id": 1035}},
            {"id": "gs", "nome": "Golden Sun", "plataforma": "GBA", "fontes": ["rom:GBA"]},
            {"id": "gsw", "nome": "Golden Sun", "plataforma": "GBA", "fontes": ["wishlist:retro"]},
            {"id": "x", "nome": "Outro", "plataforma": "GBA", "fontes": ["rom:GBA"], "pesquisa": {"igdb_id": 5}},
        ]}

    def test_casa_pelo_igdb_linux_primeiro_e_ignora_substituido(self):
        certos = recomp.casar(self.lib, recomp.carregar(self.pasta))
        self.assertEqual(set(certos), {"sf", "mc"})
        self.assertEqual(certos["sf"]["id"], "sf64")
        self.assertTrue(certos["sf"]["linux"]); self.assertTrue(certos["sf"]["instalado"])
        self.assertFalse(certos["sf"]["android"])
        self.assertEqual(certos["mc"]["pacote"], "com.mstan.minishcaprecomp")
        self.assertFalse(certos["mc"]["instalado"])

    def test_por_nome_vira_duvida_sem_desejo(self):
        d = recomp.duvidas(self.lib, recomp.carregar(self.pasta))
        self.assertEqual([x["cartao"] for x in d], ["gs"])
        self.assertEqual(d[0]["port"]["pacote"], "com.x.gsun")

    def test_sem_app_tudo_vazio(self):
        dados = recomp.carregar(self.pasta / "nao-existe")
        self.assertEqual(dados, {"ports": [], "instalados": set()})
        itens = [{"id": "sf"}]
        self.assertEqual(recomp.anotar(itens, self.lib, dados), [{"id": "sf"}])

    def test_anotar_usa_confirmado_no_cartao(self):
        lib = {"games": [*self.lib["games"], {"id": "c", "nome": "C", "port_recomp": {"id": "sf64", "nome": "SF", "linux": True}}]}
        itens = recomp.anotar([{"id": "sf"}, {"id": "c"}, {"name": "sem id"}], lib, recomp.carregar(self.pasta))
        self.assertEqual(itens[0]["recomp"]["id"], "sf64")
        self.assertTrue(itens[1]["recomp"]["instalado"])
        self.assertNotIn("recomp", itens[2])

    def test_para_cartao_sem_instalado(self):
        r = recomp.casar(self.lib, recomp.carregar(self.pasta))["sf"]
        self.assertNotIn("instalado", recomp.para_cartao(r))

    def test_catalogo_corrompido_nao_quebra(self):
        (self.pasta / "cache/pc-catalog.json").write_text("{")
        self.assertEqual(recomp.carregar(self.pasta)["ports"], [])


if __name__ == "__main__":
    unittest.main()
