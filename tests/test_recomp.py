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

    def test_android_vem_antes_de_linux(self):
        grupo = [{"id": "lin", "systems": ["linux", "windows"], "stars": 900},
                 {"id": "and", "systems": ["windows", "android"], "android_package": "a.b", "stars": 10}]
        r = recomp.resumo(grupo, {})
        self.assertEqual(r["id"], "and"); self.assertTrue(r["android"]); self.assertEqual(r["pacote"], "a.b")
        # O que já está instalado no PC continua ganhando.
        self.assertEqual(recomp.resumo(grupo, {"lin": {}})["id"], "lin")
        # Port só de celular não vira o port do PC, mas continua sendo o do celular.
        so_cel = [{"id": "lin", "systems": ["linux"], "stars": 1},
                  {"id": "cel", "systems": ["android", "macos"], "android_package": "c.d", "stars": 99}]
        r = recomp.resumo(so_cel, {})
        self.assertEqual((r["id"], r["android_id"], r["pacote"]), ("lin", "cel", "c.d"))

    def test_revisao_poe_celular_primeiro(self):
        r = recomp.revisao(self.lib, recomp.carregar(self.pasta))
        self.assertEqual([x["cartao"] for x in r["certos"]], ["mc", "sf"])

    def test_por_nome_vira_duvida_sem_desejo(self):
        d = recomp.duvidas(self.lib, recomp.carregar(self.pasta))
        self.assertEqual([x["cartao"] for x in d], ["gs"])
        self.assertEqual(d[0]["port"]["pacote"], "com.x.gsun")

    def test_sem_app_tudo_vazio(self):
        dados = recomp.carregar(self.pasta / "nao-existe")
        self.assertEqual(dados, {"ports": [], "instalados": {}})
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

    def test_revisao_e_marcar(self):
        dados = recomp.carregar(self.pasta)
        r = recomp.revisao(self.lib, dados)
        self.assertTrue(r["disponivel"])
        self.assertEqual({x["cartao"] for x in r["certos"]}, {"sf", "mc"})
        self.assertEqual([x["cartao"] for x in r["duvidas"]], ["gs"])
        self.assertFalse(any(x["marcado"] for x in r["certos"]))
        self.assertEqual(recomp.marcar(self.lib, ["sf", "gs"], True, dados), 2)
        sf = next(g for g in self.lib["games"] if g["id"] == "sf")
        self.assertTrue(sf["port"]); self.assertEqual(sf["port_recomp"]["id"], "sf64")
        self.assertNotIn("instalado", sf["port_recomp"])
        self.assertEqual(recomp.marcar(self.lib, ["sf"], True, dados), 0)
        self.assertTrue(next(x for x in recomp.revisao(self.lib, dados)["certos"] if x["cartao"] == "sf")["marcado"])
        self.assertEqual(recomp.marcar(self.lib, ["sf"], False, dados), 1)
        self.assertFalse(sf["port"]); self.assertNotIn("port_recomp", sf)

    def test_instalado_ganha_do_mais_estrelado(self):
        grupo = [_port("a", "A", 1, ("linux",), stars=900), _port("b", "B", 1, ("windows",), stars=1)]
        self.assertEqual(recomp.resumo(grupo, {"b": {}})["id"], "b")
        self.assertEqual(recomp.resumo(grupo, {})["id"], "a")

    def test_comando_play_so_para_instalado(self):
        home = self.pasta / "home"; (home / "AppImages").mkdir(parents=True)
        app = home / "AppImages/recomplauncher.appimage"; app.write_text(""); app.chmod(0o755)
        dados = recomp.carregar(self.pasta)
        self.assertEqual(recomp.comando("sf64", dados, home), [str(app), "--play", "sf64"])
        self.assertEqual(recomp.comando(None, dados, home), [str(app)])
        for ruim in ("minish", "--help", "x; rm"):
            with self.assertRaises(ValueError):
                recomp.comando(ruim, dados, home)

    def test_segundos_do_launcher(self):
        (self.pasta / "library.json").write_text(json.dumps({"installed": {"sf64": {"played_secs": 125}}}))
        self.assertEqual(recomp.casar(self.lib, recomp.carregar(self.pasta))["sf"]["segundos"], 125)

    def test_marca_manual_aparece(self):
        self.lib["games"][0]["port"] = True
        r = recomp.revisao(self.lib, recomp.carregar(self.pasta))
        sf = next(x for x in r["certos"] if x["cartao"] == "sf")
        self.assertTrue(sf["manual"]); self.assertFalse(sf["marcado"])

    def test_marcar_recusa_cartao_sem_port(self):
        with self.assertRaises(ValueError):
            recomp.marcar(self.lib, ["x"], True, recomp.carregar(self.pasta))


if __name__ == "__main__":
    unittest.main()
