"""S3: filtro único (core/filtro.py), contagens, sorteio da lista filtrada e rotas."""
import random
import unittest

import isolamento  # noqa: F401 - HOME, config e caches de teste (antes de core/server)
from core import filtro as fl
from core import library as lm
from tests.test_api import BaseAPI


def item(nome, plataforma="Nintendo Switch", tenho=(), quero=(), existe=(), genero=None, iniciado=False, finalizado=False, **extra):
    onde = {p: {"existe": True} for p in set(existe) | set(tenho) | set(quero)}
    t = {"genero": genero, "iniciado": iniciado, "finalizado": finalizado, "onde_roda": onde,
         "tenho_em": [{"plataforma": p} for p in tenho], "jogar": {"estado": "quero" if quero else ("tenho" if tenho else None)}}
    g = {"name": nome, "platform": plataforma, "tracking": t, "local": False, "consoles": [p for p in fl.MODERNAS if p in onde]}
    g.update({"id": nome}); g.update(extra); return g


ITENS = [
    item("Zelda", tenho=["switch"], genero="Aventura"),
    item("Celeste", tenho=["switch", "pc"], genero="Plataforma", iniciado=True),
    item("Hades", quero=["switch"], genero="Ação"),
    item("Bloodborne", quero=["ps4"], genero="Ação"),
    item("Chrono Trigger", plataforma="SNES", genero="RPG", code="SFC", consoles=["SFC"], driveName="ct.sfc", finalizado=True, iniciado=True),
    item("Mario World", plataforma="SNES", genero="Plataforma", code="SFC", consoles=["SFC"], driveName="mw.sfc"),
]


class TestModelo(unittest.TestCase):
    def nomes(self, **p):
        return [g["name"] for g in fl.ordenar(fl.aplicar(ITENS, fl.normalizar(p)), "nome")]

    def test_normalizar_recusa_valor_desconhecido(self):
        for ruim in ({"onde": "wii"}, {"situacao": "x"}, {"ordem": "z"}, {"dispositivo": "tv"}, {"onde": "retro:XX"}):
            with self.assertRaises(ValueError):
                fl.normalizar(ruim)
        self.assertEqual(fl.normalizar({"onde": "switch,retro:SFC"})["onde"], ["switch", "retro:SFC"])

    def test_secoes_combinam_por_e_opcoes_por_ou(self):
        self.assertEqual(self.nomes(onde="switch"), ["Celeste", "Hades", "Zelda"])
        self.assertEqual(self.nomes(onde="switch,ps4"), ["Bloodborne", "Celeste", "Hades", "Zelda"])
        self.assertEqual(self.nomes(onde="switch", situacao="tenho"), ["Celeste", "Zelda"])  # tenho no Switch
        self.assertEqual(self.nomes(onde="ps4", situacao="tenho"), [])
        self.assertEqual(self.nomes(onde="switch", situacao="quero"), ["Hades"])
        self.assertEqual(self.nomes(situacao="quero"), ["Bloodborne", "Hades"])
        self.assertEqual(self.nomes(onde="switch", situacao="tenho", genero="Aventura"), ["Zelda"])
        self.assertEqual(self.nomes(onde="retro:SFC"), ["Chrono Trigger", "Mario World"])
        self.assertEqual(self.nomes(onde="retro:SFC", situacao="finalizado"), ["Chrono Trigger"])
        self.assertEqual(self.nomes(onde="retro:SFC", situacao="nao_comecei"), ["Mario World"])
        self.assertEqual(self.nomes(situacao="jogando"), ["Celeste"])
        self.assertEqual(self.nomes(q="chrono"), ["Chrono Trigger"])

    def test_tenho_inclui_retro_com_rom(self):
        self.assertIn("Mario World", self.nomes(situacao="tenho"))

    def test_contagens_ignoram_a_propria_secao(self):
        c = fl.contagens(ITENS, fl.normalizar({"onde": "switch"}))
        self.assertEqual(c["total"], 3)
        self.assertEqual(c["onde"]["ps4"], 1)      # trocar de console mostra o que viria
        self.assertEqual(c["onde"]["retro:SFC"], 2)
        self.assertEqual(c["situacao"]["tenho"], 2)
        self.assertEqual(c["genero"]["Ação"], 1)
        c2 = fl.contagens(ITENS, fl.normalizar({"genero": "Ação"}))
        self.assertEqual(c2["genero"]["Ação"], 2)  # a própria seção não restringe a si

    def test_sortear_nunca_sai_da_selecao(self):
        f = fl.normalizar({"onde": "switch", "situacao": "tenho"})
        for seed in range(30):
            self.assertIn(fl.sortear(ITENS, f, random.Random(seed))["name"], {"Zelda", "Celeste"})
        self.assertIsNone(fl.sortear(ITENS, fl.normalizar({"onde": "xbox"})))

    def test_sortear_so_de_cards(self):
        filho = item("Dentro", parent=ITENS[0])
        self.assertIsNone(fl.sortear([filho], fl.normalizar({})))

    def test_ordem_por_nota_e_tamanho(self):
        a, b = item("A"), item("B"); a["tracking"]["nota"] = 5; b["tracking"]["nota"] = 9
        self.assertEqual([g["name"] for g in fl.ordenar([a, b], "nota")], ["B", "A"])
        a["tracking"]["onde_roda"]["switch"] = {"existe": True, "gb": 20}
        self.assertEqual(fl.ordenar([b, a], "tamanho")[0]["name"], "A")

    def test_atalhos_sao_filtros_validos(self):
        for a in fl.ATALHOS:
            fl.normalizar(a["filtro"])


class TestQuemJoga(unittest.TestCase):
    """E2 (02/12/2026): campo `quem` por card e filtro; victor/thici incluem os marcados como ambos."""

    def test_update_game_valida_quem(self):
        lib = {"games": [{"id": "a", "nome": "A", "plataforma": "Nintendo Switch", "fontes": []}]}
        self.assertTrue(lm.update_game(lib, "a", "quem", "Thici"))
        self.assertEqual(lib["games"][0]["quem"], "thici")
        with self.assertRaises(ValueError):
            lm.update_game(lib, "a", "quem", "todos")
        lm.update_game(lib, "a", "quem", "")
        self.assertIsNone(lib["games"][0]["quem"])

    def test_filtro_por_quem(self):
        itens = [item("Lake", quem="thici"), item("Zelda", quem="victor"), item("Mario Kart", quem="ambos"), item("Sem marca")]
        for g in itens:
            g["tracking"]["quem"] = g.pop("quem", None)
        nomes = lambda **p: sorted(g["name"] for g in fl.aplicar(itens, fl.normalizar(p)))
        self.assertEqual(nomes(quem="thici"), ["Lake", "Mario Kart"])
        self.assertEqual(nomes(quem="victor"), ["Mario Kart", "Zelda"])
        self.assertEqual(nomes(quem="ambos"), ["Mario Kart"])
        self.assertEqual(nomes(quem="victor,thici"), ["Lake", "Mario Kart", "Zelda"])
        self.assertEqual(fl.contagens(itens, fl.normalizar({}))["quem"], {"victor": 2, "thici": 2, "ambos": 1})
        with self.assertRaises(ValueError):
            fl.normalizar({"quem": "x"})


class TestAtalhosConsoles(unittest.TestCase):
    ITENS = [
        item("So PS4 quero", plataforma="PlayStation 4", quero=["ps4"]),
        item("PS4 tenho", plataforma="PlayStation 4", tenho=["ps4"]),
        item("PS4 e Switch (tenho no Switch)", tenho=["switch"], existe=["ps4"]),
        item("PS4 e Steam (tenho na Steam)", tenho=["pc"], existe=["ps4"]),
        item("Switch quero", quero=["switch"]),
        item("Xbox tenho", tenho=["xbox"]),
        item("Xbox quero", quero=["xbox"]),
        item("PC tenho", tenho=["pc"]),
        item("PC quero", quero=["pc"]),
    ]

    def nomes(self, atalho):
        a = next(a for a in fl.ATALHOS if a["id"] == atalho)
        return sorted(g["name"] for g in fl.aplicar(self.ITENS, fl.normalizar(a["filtro"])))

    def test_ps4_tudo_menos_o_que_tem_em_outra(self):
        self.assertEqual(self.nomes("ps4"), ["PS4 tenho", "So PS4 quero"])

    def test_switch_tudo_menos_o_que_tem_em_outra(self):
        self.assertEqual(self.nomes("switch"), ["PS4 e Switch (tenho no Switch)", "Switch quero"])

    def test_xbox_e_pc_so_tenho(self):
        self.assertEqual(self.nomes("xbox"), ["Xbox tenho"])
        self.assertEqual(self.nomes("pc"), ["PC tenho", "PS4 e Steam (tenho na Steam)"])


class TestRotas(BaseAPI):
    def test_contagem_sorteio_e_desejados(self):
        quero = lm._blank_game("Quero Muito", "Nintendo Switch", "q"); quero["fontes"] = ["wishlist:switch"]
        quero["onde_roda"] = {"switch": {"existe": True, "gb": None, "manual": False}}; quero["jogar"] = {"estado": "quero", "plataforma": "switch", "loja": None}
        tenho = lm._blank_game("Ja Tenho", "Nintendo Switch", "t"); tenho["fontes"] = ["switch"]
        tenho["onde_roda"] = {"switch": {"existe": True, "gb": None, "manual": False}}; tenho["jogar"] = {"estado": "tenho", "plataforma": "switch", "loja": None}
        self.gravar_biblioteca([quero, tenho])
        status, d = self.pedir("/api/filtro?onde=switch&situacao=tenho")
        self.assertEqual(status, 200)
        self.assertEqual(d["filtro"]["onde"], ["switch"])
        self.assertGreaterEqual(d["total"], 1)
        status, d = self.pedir("/api/filtro/sortear?onde=switch&situacao=tenho")
        self.assertEqual((status, d["game"]["name"]), (200, "Ja Tenho"))
        status, d = self.pedir("/api/filtro/sortear?lista=desejados&situacao=quero")
        self.assertEqual((status, d["game"]["name"], d["total"]), (200, "Quero Muito", 1))
        self.assertEqual(self.pedir("/api/filtro?onde=wii")[0], 400)
        self.assertEqual(self.pedir("/api/filtro?lista=x")[0], 400)
        self.assertEqual(self.pedir("/api/filtro/sortear?onde=xbox")[0], 404)
        status, d = self.pedir("/api/filtro/atalhos")
        self.assertEqual([a["id"] for a in d["atalhos"]], ["aqui", "switch", "ps4", "xbox", "pc", "desejos", "retro", "continuar"])


if __name__ == "__main__":
    unittest.main()


class TestRegraROMSemCard(unittest.TestCase):
    def test_rom_sem_card_fica_fora_com_filtro_ativo(self):
        solta = {"name": "Super Turrican", "platform": "SNES", "code": "SFC", "consoles": ["SFC"], "local": True, "driveName": "st.sfc", "tracking": {}}
        card = dict(solta, id="x", name="Chrono")
        itens = [solta, card]
        self.assertEqual(len(fl.aplicar(itens, fl.normalizar({}))), 2)           # sem filtro, tudo aparece
        self.assertEqual([g["name"] for g in fl.aplicar(itens, fl.normalizar({"onde": "retro:SFC"}))], ["Chrono"])
        self.assertEqual([g["name"] for g in fl.aplicar(itens, fl.normalizar({"onde": "aqui"}))], ["Chrono"])
        self.assertIsNone(fl.sortear([solta], fl.normalizar({"onde": "retro:SFC"})))


class TestTrackingDeROM(BaseAPI):
    def test_linha_de_rom_traz_onde_roda_e_consoles(self):
        g = lm._blank_game("Chrono Trigger", "Super Nintendo", "ct"); g["fontes"] = ["rom:SFC"]
        g["onde_roda"] = {"switch": {"existe": True, "gb": None, "manual": False}}
        idx = lm.index_by_rom_name({"games": [g]})
        t = lm.rom_tracking_info(idx, "Chrono Trigger", "SFC")
        self.assertEqual(t["onde_roda"], g["onde_roda"])
        self.assertEqual(t["fontes"], ["rom:SFC"])


class TestChaveDeROM(unittest.TestCase):
    def test_numero_depois_de_ponto_nao_e_extensao(self):
        from core import recent, tv
        self.assertEqual(recent.rom_key("FC", "Super Mario Bros. 2"), "rom:FC:supermariobros2")
        self.assertEqual(recent.rom_key("FC", "Super Mario Bros. 3.nes"), "rom:FC:supermariobros3")
        self.assertEqual(recent.rom_key("MD", "Show do Milhao - Vol. 2"), "rom:MD:showmilhaovol2")
        self.assertNotEqual(recent.rom_key("FC", "Super Mario Bros. 2"), recent.rom_key("FC", "Super Mario Bros."))
        itens = [{"code": "FC", "romName": n, "name": n, "local": False} for n in ("Super Mario Bros.", "Super Mario Bros. 2", "Super Mario Bros. 3")]
        self.assertEqual(len(tv.group_discs(itens)), 3)   # não são discos do mesmo jogo


class TestAquiCelular(unittest.TestCase):
    def test_rom_so_no_pc_nao_esta_no_celular(self):
        so_pc = {"id": "ff6", "name": "FF VI", "code": "SFC", "local": True, "tracking": {}, "consoles": ["SFC"]}
        no_drive = dict(so_pc, id="ct", driveName="ct.sfc", local=False)
        f = fl.normalizar({"onde": "aqui", "dispositivo": "celular"})
        self.assertEqual([g["id"] for g in fl.aplicar([so_pc, no_drive], f)], ["ct"])
        self.assertEqual(len(fl.aplicar([so_pc, no_drive], fl.normalizar({"onde": "aqui"}))), 1)   # no PC, o local conta


class TestCompradoViraTenho(unittest.TestCase):
    def test_marcar_comprado_deixa_jogar_como_tenho(self):
        from core import onde_roda as orr
        g = lm._blank_game("FF VII Remake", "Xbox", "ff7"); g["fontes"] = ["wishlist:xbox"]
        orr.quero_jogar(g)
        self.assertEqual(lm.mark_wishlist_owned({"games": [g]}, "wishlist:xbox", "ff7")["fonte_posse"], "xbox")
        self.assertEqual((g["jogar"]["estado"], g["jogar"]["plataforma"]), ("tenho", "xbox"))

    def test_pc_pede_loja_e_desejo_de_outra_plataforma_fica(self):
        from core import onde_roda as orr
        g = lm._blank_game("Hades", "Steam", "h"); g["fontes"] = ["wishlist:steam"]; orr.quero_jogar(g)
        lm.mark_wishlist_owned({"games": [g]}, "wishlist:steam", "h")
        self.assertEqual((g["jogar"]["estado"], g["jogar"]["plataforma"], g["jogar"]["loja"]), ("tenho", "pc", "Steam"))
        outro = lm._blank_game("X", "Xbox", "x"); outro["fontes"] = ["xbox", "wishlist:switch"]
        outro["jogar"] = {"estado": "quero", "plataforma": "switch", "loja": None}
        self.assertFalse(lm.alinhar_jogar_com_posse(outro))   # quer no Switch, tem no Xbox: continua quero


class TestListasBibliotecaDesejados(unittest.TestCase):
    def test_quero_so_nos_desejados(self):
        def card(nome, fontes, **kw):
            return {"id": nome, "nome": nome, "plataforma": "Nintendo Switch", "fontes": fontes, **kw}
        lib = {"games": [card("Com lista", ["wishlist:switch"]), card("Sem lista", []), card("Tenho", ["switch"]),
                         card("Joguei", [], finalizado=True), card("Jogando", ["wishlist:steam"], iniciado=True),
                         card("Retro", ["rom:SFC"]), card("Oculto", [], oculto=True)]}
        self.assertEqual(sorted(g["name"] for g in fl.desejados(lib)), ["Com lista", "Sem lista"])
        catalogo = [{"id": g["id"], "name": g["nome"], "tracking": {**g, "tenho_em": []}, "consoles": []} for g in lib["games"]]
        self.assertEqual(sorted(g["name"] for g in fl.lista("biblioteca", catalogo, lib)),
                         ["Jogando", "Joguei", "Retro", "Tenho"])
