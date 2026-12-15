"""Adicionar jogo com preenchimento automático (core/adicionar.py): IGDB e Steam falsos, sem rede."""
import tempfile
import unittest
from pathlib import Path

from core import adicionar as ad
from core import library as library_mod
from core import onde_roda as orr
from tests.test_api import BaseAPI

HADES = {"id": 113112, "name": "Hades", "first_release_date": 1600905600, "platforms": [6, 130, 48, 169], "game_type": 0,
         "cover": {"image_id": "co2i2c"}, "total_rating_count": 900, "summary": "Escape the underworld.",
         "genres": [{"name": "Role-playing (RPG)"}, {"name": "Indie"}],
         "involved_companies": [{"developer": False, "company": {"name": "Editora X"}}, {"developer": True, "company": {"name": "Supergiant Games"}}]}
DLC = {"id": 5, "name": "Hades Soundtrack", "platforms": [6], "game_type": 1}


def igdb_falso(steam=True):
    chamadas = []

    def q(endpoint, corpo):
        chamadas.append((endpoint, corpo))
        if endpoint == "games" and corpo.startswith("search"):
            return [DLC, HADES]
        if endpoint == "games":
            return [HADES] if f"id = {HADES['id']}" in corpo else []
        if endpoint == "external_games":
            return [{"uid": "1145360", "external_game_source": 1}] if steam else []
        return []
    q.chamadas = chamadas
    return q


def steam_falsa(url):
    return {"1145360": {"data": {"short_description": "Fuja do submundo."}}}


def esc_ps4():
    return ad.escolha("ps4")


class TestBusca(unittest.TestCase):
    def test_busca_tira_dlc_e_limita_a_cinco(self):
        r = ad.buscar("Hades", esc_ps4(), igdb_falso())
        self.assertEqual([c["nome"] for c in r], ["Hades"])
        self.assertEqual(r[0]["ano"], 2020)
        self.assertIn("PS4", r[0]["plataformas"])
        self.assertTrue(r[0]["capa"].endswith("co2i2c.jpg"))

    def test_escolha_valida(self):
        with self.assertRaises(ValueError):
            ad.escolha("pc")  # sem loja
        with self.assertRaises(ValueError):
            ad.escolha("dreamcast")
        self.assertEqual(ad.escolha("pc", "GOG")["fonte"], "heroic:gog")
        self.assertEqual(ad.escolha("GBA")["fonte"], "rom:GBA")

    def test_nome_curto_recusado(self):
        with self.assertRaises(ValueError):
            ad.buscar(" ", esc_ps4(), igdb_falso())

    def test_genero_mapeia_para_categorias_do_acervo(self):
        self.assertEqual(ad.genero_de(HADES["genres"]), "RPG")
        self.assertEqual(ad.genero_de([{"name": "Racing"}]), "Corrida")
        self.assertEqual(ad.genero_de([{"name": "Hack and slash/Beat 'em up"}, {"name": "Indie"}]), "Ação")
        self.assertIsNone(ad.genero_de([{"name": "Coisa Nova"}]))


class TestPreparar(unittest.TestCase):
    def test_preenche_e_usa_sinopse_da_steam_em_pt(self):
        p = ad.preparar({"games": []}, "hades", esc_ps4(), "tenho", HADES["id"], igdb_falso(), steam_falsa)
        c = p["campos"]
        self.assertEqual((c["nome"], c["genero"], c["desenvolvedora"], c["lancamento"]), ("Hades", "RPG", "Supergiant Games", "2020-09-24"))
        self.assertEqual((c["sinopse"], c["sinopse_lingua"]), ("Fuja do submundo.", "pt"))
        self.assertEqual(p["faltando"], [])
        self.assertTrue(p["onde"]["plataformas"]["switch"]["existe"])
        self.assertIsNone(p["duplicata"]["mesmo"])

    def test_sem_steam_cai_no_resumo_em_ingles_marcado(self):
        p = ad.preparar({"games": []}, "Hades", esc_ps4(), "quero", HADES["id"], igdb_falso(steam=False), steam_falsa)
        self.assertEqual((p["campos"]["sinopse"], p["campos"]["sinopse_lingua"]), ("Escape the underworld.", "en"))
        self.assertIn("sinopse_pt", p["faltando"])

    def test_retro_nao_aceita_quero(self):
        with self.assertRaises(ValueError):
            ad.preparar({"games": []}, "Hades", ad.escolha("GBA"), "quero", 1, igdb_falso(), steam_falsa)

    def test_acha_duplicata_por_id_e_por_nome_e_plataforma(self):
        a = library_mod._blank_game("Hades", "PlayStation 4", "hades-ps4")
        b = library_mod._blank_game("Outro", "Steam", "outro")
        b["pesquisa"] = {"igdb_id": HADES["id"]}
        lib = {"games": [a, b]}
        d = ad.achar_duplicatas(lib, HADES["id"], "Hades", "PlayStation 4", {})
        self.assertEqual(d["mesmo"]["id"], "hades-ps4")
        d = ad.achar_duplicatas({"games": [b]}, HADES["id"], "Hades", "Xbox Series S", {})
        self.assertEqual(d["mesmo"]["id"], "outro")
        c = library_mod._blank_game("Hades II Remaster", "Steam", "h2")
        c["pesquisa"] = {"igdb_id": 77}
        d = ad.achar_duplicatas({"games": [c]}, HADES["id"], "Hades", "Xbox Series S", {77: "remaster"})
        self.assertEqual((d["mesmo"], d["relacionados"][0]["relacao"]), (None, "remaster"))


class TestAplicar(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.baixados = []

    def baixar(self, url):
        self.baixados.append(url)
        raise OSError("sem rede nos testes")

    def rodar(self, lib, situacao, plat="ps4", modo="criar", alvo=None, loja=None, steam=True):
        esc = ad.escolha(plat, loja)
        prep = ad.preparar(lib, "Hades", esc, situacao, HADES["id"], igdb_falso(steam), steam_falsa)
        return ad.aplicar(lib, prep, esc, modo, alvo, self.tmp / "capas", self.baixar)

    def test_tenho_cria_card_com_posse_e_dados(self):
        lib = {"games": []}
        r = self.rodar(lib, "tenho")
        g = lib["games"][0]
        self.assertEqual((g["nome"], g["plataforma"], g["fontes"], g["genero"], g["sinopse_lingua"]), ("Hades", "PlayStation 4", ["psn"], "RPG", "pt"))
        self.assertEqual(g["jogar"], {"estado": "tenho", "plataforma": "ps4", "loja": None})
        self.assertTrue(g["onde_roda"]["switch"]["existe"])
        self.assertEqual(g["pesquisa"]["igdb_id"], HADES["id"])
        self.assertEqual(r["faltando"], ["capa"])  # o download falso falhou
        self.assertTrue(self.baixados[0].endswith("co2i2c.jpg"))
        self.assertFalse(g["iniciado"])

    def test_joguei_marca_iniciado_e_pc_guarda_a_loja(self):
        lib = {"games": []}
        self.rodar(lib, "joguei", plat="pc", loja="GOG")
        g = lib["games"][0]
        self.assertTrue(g["iniciado"])
        self.assertEqual((g["plataforma"], g["fontes"], g["jogar"]["loja"]), ("GOG", ["heroic:gog"], "GOG"))

    def test_quero_nao_tem_fonte_de_posse(self):
        lib = {"games": []}
        self.rodar(lib, "quero", plat="switch")
        g = lib["games"][0]
        self.assertEqual((g["fontes"], g["jogar"]["estado"], g["plataforma"]), ([], "quero", "Nintendo Switch"))

    def test_retro_vira_card_com_fonte_rom(self):
        lib = {"games": []}
        self.rodar(lib, "tenho", plat="GBA")
        g = lib["games"][0]
        self.assertEqual((g["fontes"], g["plataforma"]), (["rom:GBA"], "Nintendo - Game Boy Advance"))
        self.assertTrue(orr.eh_retro(g))

    def test_duplicata_recusa_criar_e_atualiza_so_o_que_esta_vazio(self):
        lib = {"games": []}
        self.rodar(lib, "tenho")
        g = lib["games"][0]
        g["genero"] = "Ação"; g["nota"] = 9
        with self.assertRaises(ValueError):
            self.rodar(lib, "tenho")
        self.rodar(lib, "tenho", modo="atualizar", alvo=g["id"])
        self.assertEqual(len(lib["games"]), 1)
        self.assertEqual((g["genero"], g["nota"]), ("Ação", 9))  # nada do que o Victor escreveu é trocado
        self.assertEqual(g["fontes"], ["psn"])

    def test_atualizar_colecao_pelo_nome_de_um_item_nao_troca_o_igdb_nem_os_dados(self):
        colecao = library_mod._blank_game("Hades Collection", "PlayStation 4", "hades-collection")
        colecao["nomes_alt"] = ["Hades"]
        colecao["pesquisa"] = {"fonte": "igdb", "estado": "igdb", "igdb_id": 191745, "igdb_nome": "Hades Collection", "confianca": 1.0}
        colecao["onde_roda"] = {"ps4": {"existe": True, "gb": None, "manual": False}}
        lib = {"games": [colecao]}
        esc = ad.escolha("ps4")
        prep = ad.preparar(lib, "Hades", esc, "tenho", HADES["id"], igdb_falso(), steam_falsa)
        self.assertEqual(prep["duplicata"]["mesmo"]["id"], "hades-collection")
        ad.aplicar(lib, prep, esc, "atualizar", "hades-collection", self.tmp / "capas", self.baixar)
        self.assertEqual(len(lib["games"]), 1)
        self.assertEqual(colecao["pesquisa"]["igdb_id"], 191745)
        self.assertEqual(colecao["onde_roda"], {"ps4": {"existe": True, "gb": None, "manual": False}})
        self.assertIsNone(colecao.get("sinopse"))
        self.assertEqual(self.baixados, [])  # a capa do item não vira a da coleção
        self.assertEqual((colecao["fontes"], colecao["jogar"]["estado"]), (["psn"], "tenho"))  # a posse vale

    def test_unir_absorve_o_card_relacionado(self):
        velho = library_mod._blank_game("Hades Classic", "Steam", "hades-classic")
        velho["pesquisa"] = {"igdb_id": 99}
        lib = {"games": [velho]}
        esc = ad.escolha("ps4")
        prep = ad.preparar(lib, "Hades", esc, "tenho", HADES["id"], igdb_falso(), steam_falsa)
        prep["duplicata"]["relacionados"] = [{"id": "hades-classic", "nome": "Hades Classic", "relacao": "remaster"}]
        r = ad.aplicar(lib, prep, esc, "unir", None, self.tmp / "capas", self.baixar)
        self.assertEqual(r["unidos"], ["hades-classic"])
        self.assertEqual([g["nome"] for g in lib["games"]], ["Hades"])
        self.assertTrue(lib["games"][0]["edicoes"])


class TestRota(BaseAPI):
    def test_plataforma_invalida_e_pc_sem_loja_dao_400(self):
        status, d = self.pedir("/api/adicionar/buscar", {"nome": "Hades", "plataforma": "dreamcast"})
        self.assertEqual(status, 400)
        status, d = self.pedir("/api/adicionar/buscar", {"nome": "Hades", "plataforma": "pc"})
        self.assertEqual(status, 400)
        self.assertIn("loja", d["error"])

    def test_aplicar_sem_csrf_e_recusado(self):
        import urllib.request, urllib.error
        req = urllib.request.Request(self.url + "/api/adicionar/aplicar", data=b"{}", headers={"Content-Type": "application/json"})
        with self.assertRaises(urllib.error.HTTPError) as erro:
            urllib.request.urlopen(req)
        self.assertEqual(erro.exception.code, 403)


class TestCapaNaNuvem(unittest.TestCase):
    """14/12: a capa do jogo adicionado vai para a fila da nuvem na hora (antes só quando o modo TV a exibia)."""

    def test_poe_na_fila_so_quem_tem_capa_e_nao_derruba_o_adicionar(self):
        from unittest import mock
        import server as srv
        lib = {"games": [{"id": "inside", "capa": "capas/inside.png"}, {"id": "sem", "capa": None}]}
        raiz = Path("/raiz")
        with mock.patch.object(srv.cloud_covers, "displayed_library") as fila:
            srv.publicar_capa({}, lib, "inside", raiz)
            srv.publicar_capa({}, lib, "sem", raiz)
            srv.publicar_capa({}, lib, "nao-existe", raiz)
        fila.assert_called_once_with({}, "capas/inside.png", raiz / "capas/inside.png")
        with mock.patch.object(srv.cloud_covers, "displayed_library", side_effect=OSError("rede")), \
                self.assertLogs("pyretro", "WARNING"):
            srv.publicar_capa({}, lib, "inside", raiz)


def loja_falsa(en="Escape the underworld.", pt="Fuja do submundo.", data="17 Sep, 2020"):
    def http_json(url):
        texto = en if "l=english" in url else pt
        return {"1145360": {"data": {"short_description": texto, "developers": ["Estúdio da Loja"], "release_date": {"date": data}}}}
    return http_json


class TestDesejoDaSteamCompleto(unittest.TestCase):
    """15/12: o 🔄 Steam criava card só com nome e gênero, sem capa na nuvem."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name)
        self.lib = {"games": []}
        library_mod.sync_wishlist(self.lib, "wishlist:steam", "Steam", ["Hades"])
        self.card = self.lib["games"][0]
        self.card["genero"] = "Ação"

    @staticmethod
    def igdb(com_appid=True, candidatos=(HADES,)):
        def q(endpoint, corpo):
            if endpoint == "external_games":
                if "uid =" in corpo:
                    return [{"game": HADES["id"]}] if com_appid else []
                return [{"uid": "1145360"}]
            if corpo.startswith("search"):
                return list(candidatos)
            return [HADES] if f"id = {HADES['id']}" in corpo else []
        return q

    def completar(self, q, http=None, genero="Ação"):
        prep = ad.preparar_desejo_steam(self.lib, self.card, 1145360, q, http or loja_falsa())
        return prep, ad.completar_desejo_steam(self.lib, self.card["id"], prep, genero, self.raiz, lambda u: b"")

    def test_preenche_pelo_numero_da_loja_e_mantem_o_desejo(self):
        self.assertTrue(ad.card_cru(self.card))
        self.completar(self.igdb())
        self.assertEqual((self.card["genero"], self.card["desenvolvedora"], self.card["lancamento"], self.card["sinopse"]),
                         ("RPG", "Supergiant Games", "2020-09-24", "Fuja do submundo."))
        self.assertEqual(self.card["pesquisa"]["igdb_id"], HADES["id"])
        self.assertEqual(self.card["fontes"], ["wishlist:steam"])
        self.assertEqual(self.card["jogar"]["estado"], "quero")
        self.assertFalse(ad.card_cru(self.card))

    def test_genero_mudado_a_mao_fica(self):
        self.card["genero"] = "Briga de rua"
        self.completar(self.igdb())
        self.assertEqual(self.card["genero"], "Briga de rua")

    def test_sem_numero_casa_so_com_nome_igual_e_unico(self):
        self.assertEqual(ad.igdb_do_steam(1, "Hades", self.igdb(False)), HADES["id"])
        self.assertIsNone(ad.igdb_do_steam(1, "Hades II", self.igdb(False)))
        self.assertIsNone(ad.igdb_do_steam(1, "Hades", self.igdb(False, (HADES, {**HADES, "id": 9}))))

    def test_fora_do_igdb_usa_a_pagina_da_steam(self):
        prep, r = self.completar(self.igdb(False, ()))
        self.assertIsNone(prep["igdb_id"])
        self.assertEqual((self.card["desenvolvedora"], self.card["lancamento"], self.card["genero"]),
                         ("Estúdio da Loja", "2020-09-17", "Ação"))
        self.assertEqual(r["faltando"], ["capa"])

    def test_sinopse_so_em_ingles_e_data_vaga(self):
        d = ad.dados_steam(1145360, loja_falsa(pt="Escape the underworld.", data="Q3 2026"))
        self.assertEqual((d["sinopse_lingua"], d["lancamento"]), ("en", None))
        _, r = self.completar(self.igdb(), loja_falsa(pt="Escape the underworld."))
        self.assertIn("sinopse_pt", r["faltando"])

    def test_sinopse_sem_codigo_html(self):
        loja = loja_falsa(pt="As &quot;Transformações&quot; de Ryu &amp; Fou-Lu.")
        self.assertEqual(ad.dados_steam(1145360, loja)["sinopse"], 'As "Transformações" de Ryu & Fou-Lu.')
        self.assertEqual(ad.sinopse_steam("1145360", loja), 'As "Transformações" de Ryu & Fou-Lu.')

    def test_avisa_card_do_mesmo_jogo_mas_nao_o_proprio(self):
        prep, _ = self.completar(self.igdb())
        self.assertIsNone(prep["duplicata"]["mesmo"])
        self.lib["games"].append({"id": "outro", "nome": "Hades (PS4)", "plataforma": "PlayStation 4", "fontes": [],
                                  "pesquisa": {"igdb_id": HADES["id"]}})
        prep, _ = self.completar(self.igdb())
        self.assertEqual(prep["duplicata"]["mesmo"]["id"], "outro")

    def test_card_com_outra_fonte_oculto_ou_ja_preenchido_nao_e_cru(self):
        for mudanca in ({"fontes": ["wishlist:steam", "wishlist:psn"]}, {"oculto": True}, {"sinopse": "x"}):
            self.assertFalse(ad.card_cru({**self.card, **mudanca}))

    def rodar_job(self, aplicar=True, **falsos):
        from unittest import mock
        import server as srv
        from core import igdb
        path = self.raiz / "library.json"
        library_mod.save_library(path, {**library_mod.load_library(path), "games": []})
        linhas = []
        with mock.patch.object(srv, "load_config", return_value={"pc": {"library_root": str(self.raiz)}, "steam": {}}), \
                mock.patch.object(srv.library_mod, "read_steam_wishlist", return_value=[
                    {"nome": "Hades", "appid": 1145360, "genero": "Ação"}, {"nome": "Outro", "appid": 2, "genero": "Ação"}]), \
                mock.patch.object(igdb, "consulta", side_effect=falsos.get("q") or self.igdb()), \
                mock.patch.object(ad, "http_json", side_effect=loja_falsa()), mock.patch.object(ad, "baixar", side_effect=OSError("sem rede")), \
                mock.patch.object(srv, "publicar_capa") as publicar:
            srv.run_wishlist_sync_job(lambda e: linhas.append(e["line"]), "steam", "", aplicar)
        return {g["nome"]: g for g in library_mod.load_library(path)["games"]}, linhas, publicar

    def test_job_completa_publica_e_segue(self):
        jogos, linhas, publicar = self.rodar_job()
        self.assertEqual(jogos["Hades"]["desenvolvedora"], "Supergiant Games")
        self.assertIn("hades-steam", [c.args[2] for c in publicar.call_args_list])

    def test_job_com_igdb_fora_do_ar_mantem_os_cards(self):
        def q(endpoint, corpo):
            raise RuntimeError("IGDB falhou: games")
        jogos, linhas, _ = self.rodar_job(q=q)
        self.assertEqual(set(jogos), {"Hades", "Outro"})
        self.assertTrue(all(ad.card_cru(g) for g in jogos.values()))  # o próximo 🔄 tenta de novo
        self.assertTrue(any("IGDB falhou" in linha for linha in linhas))

    def test_simulacao_nao_completa_nem_grava(self):
        jogos, linhas, _ = self.rodar_job(aplicar=False)
        self.assertEqual(jogos, {})
        self.assertFalse(any("completando" in linha for linha in linhas))


if __name__ == "__main__":
    unittest.main()
