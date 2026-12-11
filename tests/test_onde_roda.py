"""Modelo `onde_roda` (plano de 27/11/2026): plataformas, quero/tenho, junção e migração."""
import json
import sys
import copy
import unittest
from pathlib import Path

import isolamento  # noqa: F401 - HOME, config e caches de teste (antes de core/server)
sys.path.insert(0, str(Path(__file__).parent.parent))
from core import library as lm
from core import onde_roda as orr
from tests.test_api import BaseAPI


def jogo(nome, plataforma="Steam", **campos):
    g = lm._blank_game(nome, plataforma)
    g.update(campos)
    return g


class TestModelo(unittest.TestCase):
    def test_ordem_de_prioridade(self):
        self.assertEqual(orr.PLATAFORMAS, ("switch", "ps4", "xbox", "pc", "switch2"))

    def test_manual_vence_a_pesquisa(self):
        g = jogo("A")
        orr.definir(g, "ps4", existe=False, gb=12)
        self.assertFalse(orr.pesquisa(g, "ps4", existe=True, gb=99))
        self.assertEqual(g["onde_roda"]["ps4"], {"existe": False, "gb": 12.0, "manual": True})

    def test_pesquisa_grava_quando_nao_ha_manual(self):
        g = jogo("A")
        self.assertTrue(orr.pesquisa(g, "switch", existe=True, gb=3))
        self.assertEqual(orr.existentes(g), ["switch"])

    def test_inferencia_nao_toca_no_manual(self):
        g = jogo("A", fontes=["wishlist:psn", "wishlist:xbox"])
        orr.definir(g, "ps4", existe=False)
        orr.inferir(g)
        self.assertEqual(orr.existentes(g), ["xbox"])

    def test_plataforma_invalida(self):
        with self.assertRaises(ValueError):
            orr.definir(jogo("A"), "dreamcast", existe=True)

    def test_tenho_no_pc_exige_loja(self):
        g = jogo("A")
        with self.assertRaises(ValueError):
            orr.tenho_em(g, "pc")
        self.assertEqual(orr.tenho_em(g, "pc", "GOG"), {"estado": "tenho", "plataforma": "pc", "loja": "GOG"})
        self.assertTrue(g["onde_roda"]["pc"]["existe"])

    def test_tenho_fora_do_pc_ignora_loja(self):
        g = jogo("A")
        self.assertIsNone(orr.tenho_em(g, "ps4", "Steam")["loja"])

    def test_tenho_nao_desfaz_correcao_manual(self):
        g = jogo("A")
        orr.definir(g, "xbox", existe=False)
        orr.tenho_em(g, "xbox")
        self.assertFalse(g["onde_roda"]["xbox"]["existe"])


class TestJuncao(unittest.TestCase):
    def test_junta_card_repetido_entre_listas(self):
        a = jogo("Hades", "PlayStation 4", fontes=["wishlist:psn"], nota=9)
        b = jogo("Hades™", "Xbox", fontes=["wishlist:xbox"], genero="Ação")
        lib = {"games": [a, b]}
        feitos = orr.juntar_repetidos(lib)
        self.assertEqual(len(feitos), 1)
        self.assertEqual(len(lib["games"]), 1)
        g = lib["games"][0]
        self.assertEqual(g["fontes"], ["wishlist:psn", "wishlist:xbox"])
        self.assertEqual((g["nota"], g["genero"]), (9, "Ação"))
        self.assertIn("Hades™", g["nomes_alt"])

    def test_simulacao_nao_altera(self):
        lib = {"games": [jogo("X", fontes=["wishlist:psn"]), jogo("X", "Xbox", fontes=["wishlist:xbox"])]}
        self.assertEqual(len(orr.juntar_repetidos(lib, aplicar=False)), 1)
        self.assertEqual(len(lib["games"]), 2)

    def test_nao_junta_posse_nem_rom(self):
        lib = {"games": [jogo("Celeste", fontes=["steam"]), jogo("Celeste", "Xbox", fontes=["wishlist:xbox"]),
                         jogo("Celeste", "Game Boy Advance", fontes=["rom:GBA"])]}
        self.assertEqual(orr.juntar_repetidos(lib), [])
        self.assertEqual(len(lib["games"]), 3)

    def test_switch_e_switch2_nao_juntam(self):
        lib = {"games": [jogo("Star Fox", fontes=["wishlist:switch"]), jogo("Star Fox", fontes=["wishlist:switch2"])]}
        self.assertEqual(orr.juntar_repetidos(lib), [])

    def test_manual_sobrevive_a_juncao(self):
        a, b = jogo("Y", "PlayStation 4", fontes=["wishlist:psn"]), jogo("Y", "Xbox", fontes=["wishlist:xbox"])
        orr.definir(b, "ps4", existe=False, gb=5)
        lib = {"games": [a, b]}
        orr.juntar_repetidos(lib)
        self.assertEqual(lib["games"][0]["onde_roda"]["ps4"]["manual"], True)
        self.assertFalse(lib["games"][0]["onde_roda"]["ps4"]["existe"])


class TestMigracao(unittest.TestCase):
    def test_desejo_vira_quero_e_posse_vira_tenho(self):
        d = jogo("D", fontes=["wishlist:switch"])
        p = jogo("P", fontes=["heroic:epic"])
        r = jogo("R", "Super Nintendo", fontes=["rom:SFC"])
        lib = {"games": [d, p, r]}
        orr.migrar(lib)
        self.assertEqual(d["jogar"]["estado"], "quero")
        self.assertEqual(orr.existentes(d), ["switch"])
        self.assertEqual(p["jogar"], {"estado": "tenho", "plataforma": "pc", "loja": "Epic"})
        self.assertFalse(r["onde_roda"])
        self.assertIsNone(r["jogar"])

    def test_idempotente(self):
        lib = {"games": [jogo("D", fontes=["wishlist:psn"])]}
        orr.migrar(lib)
        snap = json.dumps(lib, sort_keys=True)
        self.assertEqual(orr.migrar(lib)["atualizados"], 0)
        self.assertEqual(json.dumps(lib, sort_keys=True), snap)


class TestAPI(BaseAPI):
    def setUp(self):
        self.a = jogo("Hades", "PlayStation 4", fontes=["wishlist:psn"])
        self.b = jogo("Hades", "Xbox", fontes=["wishlist:xbox"])
        self.gravar_biblioteca([self.a, self.b])

    def salvo(self):
        return json.loads(self.lib_path.read_text())["games"]

    def test_migrar_simula_e_aplica(self):
        status, d = self.pedir("/api/onde-roda/migrar", {"apply": False})
        self.assertEqual((status, d["aplicado"], len(d["juntados"])), (200, False, 1))
        self.assertEqual(len(self.salvo()), 2)
        status, d = self.pedir("/api/onde-roda/migrar", {"apply": True})
        jogos = self.salvo()
        self.assertEqual(len(jogos), 1)
        self.assertEqual(jogos[0]["jogar"]["estado"], "quero")
        self.assertEqual(sorted(k for k, v in jogos[0]["onde_roda"].items() if v["existe"]), ["ps4", "xbox"])

    def test_rom_sem_arquivo_recusa_aplicar_com_sistema_vazio(self):
        """1.19: com o NDS vazio no índice, o apply só vai com "forcar"; a prévia sempre diz de quando é o catálogo."""
        bolt = jogo("Bolt", "Nintendo DS", fontes=["rom:NDS"])
        bolt["jogar"] = {"estado": "tenho", "plataforma": "ps4", "loja": None}
        self.gravar_biblioteca([bolt])
        orr.usar_indice_roms({})
        self.addCleanup(orr.usar_indice_roms, None)
        status, d = self.pedir("/api/onde-roda/rom-sem-arquivo", {"apply": False})
        self.assertEqual((status, len(d["mudados"])), (200, 1))
        self.assertIn("NDS: nada", " ".join(d["catalogo"]["avisos"]))
        status, d = self.pedir("/api/onde-roda/rom-sem-arquivo", {"apply": True})
        self.assertEqual((status, d["ok"]), (409, False))
        self.assertEqual(self.salvo()[0]["fontes"], ["rom:NDS"])
        status, d = self.pedir("/api/onde-roda/rom-sem-arquivo", {"apply": True, "forcar": True})
        self.assertEqual((status, d["aplicado"]), (200, True))
        self.assertEqual(self.salvo()[0]["fontes"], [])

    def test_set_e_jogar(self):
        status, _ = self.pedir("/api/onde-roda/set", {"id": self.a["id"], "plataforma": "switch", "existe": True, "gb": 8})
        self.assertEqual(status, 200)
        self.assertTrue(next(g for g in self.salvo() if g["id"] == self.a["id"])["onde_roda"]["switch"]["manual"])
        status, _ = self.pedir("/api/onde-roda/jogar", {"id": self.a["id"], "estado": "tenho", "plataforma": "pc"})
        self.assertEqual(status, 400)
        status, d = self.pedir("/api/onde-roda/jogar", {"id": self.a["id"], "estado": "tenho", "plataforma": "pc", "loja": "Steam"})
        self.assertEqual(d["resultado"]["loja"], "Steam")

    def test_pesquisa_em_lote_respeita_manual_e_fonte(self):
        self.pedir("/api/onde-roda/set", {"id": self.a["id"], "plataforma": "switch", "existe": False})
        res = {"id": self.a["id"], "estado": "igdb", "igdb_id": 1, "plataformas": {
            "switch": {"existe": True, "gb": 5, "edicao": "X (original, Switch)"},
            "ps4": {"existe": False, "gb": None}, "pc": {"existe": True, "gb": 20, "lojas": ["Steam"]}}}
        status, d = self.pedir("/api/onde-roda/pesquisa", {"resultados": [res, {"id": "nao", "estado": "igdb"}]})
        self.assertEqual((status, d["ausentes"]), (200, ["nao"]))
        g = next(g for g in self.salvo() if g["id"] == self.a["id"])
        self.assertEqual(g["onde_roda"]["switch"]["existe"], False)   # manual vence
        self.assertEqual(g["onde_roda"]["ps4"]["existe"], True)       # fonte wishlist:psn prova
        self.assertEqual(g["onde_roda"]["pc"]["lojas"], ["Steam"])
        self.assertEqual(g["pesquisa"]["igdb_id"], 1)

    def test_id_desconhecido_404(self):
        status, _ = self.pedir("/api/onde-roda/set", {"id": "nao", "plataforma": "ps4", "existe": True})
        self.assertEqual(status, 404)

    def test_reset_apaga_correcao(self):
        self.pedir("/api/onde-roda/set", {"id": self.a["id"], "plataforma": "ps4", "existe": False})
        self.pedir("/api/onde-roda/reset", {"id": self.a["id"], "plataforma": "ps4"})
        self.assertNotIn("ps4", next(g for g in self.salvo() if g["id"] == self.a["id"])["onde_roda"])


if __name__ == "__main__":
    unittest.main()


class TestFaltamNaWishlist(unittest.TestCase):
    def test_steam_lista_o_que_roda_no_pc_e_nao_esta_nem_e_dele(self):
        a = jogo("Falta", "PlayStation 4", fontes=["wishlist:psn"]); orr.pesquisa(a, "pc", existe=True)
        b = jogo("Ja na lista", fontes=["wishlist:steam"]); orr.inferir(b)
        c = jogo("Ja comprei", fontes=["wishlist:psn"]); orr.pesquisa(c, "pc", existe=True); orr.tenho_em(c, "ps4")
        d = jogo("Retro", "Super Nintendo", fontes=["rom:SFC"]); orr.pesquisa(d, "pc", existe=True)
        e = jogo("Oculto", "PlayStation 4", fontes=["wishlist:psn"], oculto=True); orr.pesquisa(e, "pc", existe=True)
        f = jogo("So no PS4", "PlayStation 4", fontes=["wishlist:psn"]); orr.pesquisa(f, "pc", existe=False)
        lib = {"games": [a, b, c, d, e, f]}
        self.assertEqual(orr.faltam_na_wishlist(lib, "steam"), ["Falta"])

    def test_xbox_e_o_texto(self):
        a = jogo("Zeta", "PlayStation 4", fontes=["wishlist:psn"]); orr.pesquisa(a, "xbox", existe=True)
        b = jogo("alfa", "PlayStation 4", fontes=["wishlist:psn"]); orr.pesquisa(b, "xbox", existe=True)
        nomes = orr.faltam_na_wishlist({"games": [a, b]}, "xbox")
        self.assertEqual(nomes, ["alfa", "Zeta"])
        self.assertEqual(orr.texto_faltam("xbox", nomes).splitlines(), ["# Falta na wishlist da Xbox (2 jogos): adicione à mão", "alfa", "Zeta"])

    def test_loja_desconhecida(self):
        with self.assertRaises(ValueError):
            orr.faltam_na_wishlist({"games": []}, "gog")


class TestFaltamAPI(BaseAPI):
    def test_rota_e_txt_em_downloads(self):
        a = jogo("Falta no PC", "PlayStation 4", fontes=["wishlist:psn"]); orr.pesquisa(a, "pc", existe=True)
        self.gravar_biblioteca([a])
        status, d = self.pedir("/api/onde-roda/faltam")
        self.assertEqual((status, d), (200, {"steam": ["Falta no PC"], "xbox": []}))
        status, d = self.pedir("/api/onde-roda/faltam-txt", {})
        self.assertEqual(status, 200)
        txt = Path(d["pasta"]) / "falta-na-wishlist-steam.txt"
        self.assertIn("Falta no PC", txt.read_text(encoding="utf-8"))
        self.assertEqual(d["arquivos"]["xbox"]["total"], 0)


class TestSortearQuatroGruposAPI(BaseAPI):
    def test_grupos_e_sorteio_de_quero_jogar(self):
        a = jogo("Quero no PS4", "PlayStation 4", fontes=["wishlist:psn"]); orr.migrar_game(a)
        b = jogo("Quero so no Xbox", "Xbox", fontes=["wishlist:xbox"]); orr.migrar_game(b)
        self.gravar_biblioteca([a, b])
        status, d = self.pedir("/api/sortear/systems")
        self.assertEqual([g["code"] for g in d["grupos"]], ["retro", "geracoes", "quero", "tenho", "celular", "todos"])
        for _ in range(5):
            status, r = self.pedir("/api/sortear?system=quero")
            self.assertEqual((status, r["nome"]), (200, "Quero no PS4"))
        self.assertEqual(self.pedir("/api/sortear?system=tenho")[0], 404)

    def test_entre_geracoes(self):
        ps2 = jogo("Jogo de PS2", "Sony - PlayStation 2", fontes=["rom:PS2"])
        snes = jogo("Jogo de SNES", "Nintendo - Super Nintendo Entertainment System", fontes=["rom:SFC"])
        oculto = jogo("Escondido", "Sony - PSP", fontes=["rom:PSP"], oculto=True)
        self.gravar_biblioteca([ps2, snes, oculto])
        for _ in range(5):
            status, r = self.pedir("/api/sortear?system=geracoes")
            self.assertEqual((status, r["nome"]), (200, "Jogo de PS2"))


class TestShopAposentado(unittest.TestCase):
    def test_comando_e_modulos_sairam(self):
        import importlib.util
        self.assertIsNone(importlib.util.find_spec("core.switch_shop"))
        self.assertIsNone(importlib.util.find_spec("core.tinfoil_auth"))
        txt = (Path(__file__).parent.parent / "retrosync.py").read_text()
        self.assertNotIn("switch-shop", txt)
        self.assertNotIn("tinfoil-auth", txt)


class TestIgdbPuro(unittest.TestCase):
    def test_nome_limpo_e_nucleo(self):
        from core import onde_igdb as ig
        self.assertEqual(ig.norm("Resident Evil 4 (USA) [PT-BR]™"), "resident evil 4")
        self.assertGreaterEqual(ig.similaridade("Dino Crisis 2", "Dino Crisis 2"), 1.0)
        self.assertGreaterEqual(ig.similaridade("Tomb Raider", "Tomb Raider Remastered"), 0.9)

    def test_base_prefere_plataforma_nativa_e_port_conta(self):
        from core import onde_igdb as ig
        pool = [{"id": 416083, "name": "Dino Crisis 2", "platforms": [48, 167], "game_type": 11},
                {"id": 4132, "name": "Dino Crisis 2", "platforms": [9, 6, 7], "game_type": 0, "ports": [416083]}]
        base, sim, _ = ig.escolher_base(["Dino Crisis 2"], "Sony - PlayStation", pool)
        self.assertEqual(base["id"], 4132)
        tipos = ig.ids_relacionados(base)
        evs = ig.evidencias(base, {416083: pool[0]}, tipos, [])
        self.assertEqual(evs["ps4"][0]["tipo"], "port")
        r = ig.montar("Dino Crisis 2", "Sony - PlayStation", base, sim, evs)
        self.assertTrue(r["plataformas"]["ps4"]["existe"])
        self.assertFalse(r["plataformas"]["switch"]["existe"])
        self.assertTrue(r["plataformas"]["ps4"]["gb"] > 0)

    def test_sem_casamento_fica_nao_verificado(self):
        from core import onde_igdb as ig
        r = ig.montar("Zzz", "Steam", None, 0.3, None)
        self.assertEqual(r["estado"], "nao_verificado")


class TestEdicoes(unittest.TestCase):
    def setUp(self):
        from core import edicoes
        self.ed = edicoes
        self.ps2 = jogo("Shadow of the Colossus", "Sony - PlayStation 2", fontes=["rom:PS2"], nota=9, finalizado=True, tempo="12:00:00", observacoes="clássico")
        self.ps4 = jogo("Shadow of the Colossus", "PlayStation 4", fontes=["wishlist:psn"], tempo="01:30:00")
        self.rondo = jogo("Castlevania - Rondo of Blood", "NEC - PC Engine CD - TurboGrafx-CD", fontes=["rom:PCECD"], iniciado=True)
        self.colecao = jogo("Castlevania Requiem", "PlayStation 4", fontes=["wishlist:psn"])
        self.lib = {"games": [self.ps2, self.ps4, self.rondo, self.colecao]}

    def test_versao_migra_progresso_e_guarda_alias(self):
        fica = self.ed.unificar(self.lib, self.ps4["id"], [self.ps2["id"]], "versao")
        self.assertEqual(len(self.lib["games"]), 3)
        self.assertEqual((fica["nota"], fica["finalizado"], fica["tempo"]), (9, True, "13:30:00"))
        self.assertIn("clássico", fica["observacoes"])
        self.assertIn(self.ps2["id"], fica["ids_antigos"])
        self.assertEqual(self.ed.resolver_id(self.lib, self.ps2["id"]), self.ps4["id"])
        self.assertEqual(fica["edicoes"][1]["registro"]["nota"], 9)       # nada se perde
        self.assertEqual(fica["edicoes"][1]["rom"], "rom:PS2")

    def test_tempo_soma_como_duracao_e_nao_como_texto(self):
        self.ps2["tempo"], self.ps4["tempo"] = "30:00:00", "12:00:00"
        self.assertEqual(self.ed.unificar(self.lib, self.ps4["id"], [self.ps2["id"]], "versao")["tempo"], "42:00:00")

    def test_unificar_herda_sessoes_e_favorito(self):
        self.ps4["_play_sessions"] = {"a": 10}
        self.ps2.update(_play_sessions={"b": 20}, favorite=True)
        fica = self.ed.unificar(self.lib, self.ps4["id"], [self.ps2["id"]], "versao")
        self.assertEqual((fica["_play_sessions"], fica["favorite"]), ({"a": 10, "b": 20}, True))

    def test_unificar_leva_posse_ao_card_e_tira_o_desejo_correspondente(self):
        colecao = jogo("Collection of Mana", "Nintendo Switch", fontes=["wishlist:switch", "wishlist:steam"],
                       jogar={"estado": "quero", "plataforma": None, "loja": None})
        trials = jogo("Trials of Mana", "Nintendo Switch", fontes=["switch", "rom:SFC"])
        self.lib["games"] += [colecao, trials]
        fica = self.ed.unificar(self.lib, colecao["id"], [trials["id"]], "colecao")
        self.assertEqual(fica["fontes"], ["wishlist:steam", "switch"])   # rom: fica só na entrada
        self.assertEqual((fica["jogar"]["estado"], fica["jogar"]["plataforma"]), ("tenho", "switch"))
        self.assertEqual(fica["edicoes"][0]["rom"], "rom:SFC")

    def test_colecao_nao_herda_identidade_do_item(self):
        self.rondo.update(pesquisa={"igdb_id": 1234}, port=True, port_recomp="rondo", port_de_fa=True,
                          quem="Konami", _play_sessions={"s": 60}, favorite=True)
        fica = self.ed.unificar(self.lib, self.colecao["id"], [self.rondo["id"]], "colecao")
        for campo in ("pesquisa", "port", "port_recomp", "port_de_fa", "quem"):
            self.assertFalse(fica.get(campo), campo)
        self.assertEqual((fica["_play_sessions"], fica["favorite"]), ({"s": 60}, True))
        self.assertIn(self.rondo["id"], fica["ids_antigos"])
        self.assertEqual(fica["edicoes"][0]["registro"]["pesquisa"], {"igdb_id": 1234})  # fica na entrada

    def test_versao_herda_identidade_quando_falta(self):
        self.ps2.update(pesquisa={"igdb_id": 9}, port=True)
        fica = self.ed.unificar(self.lib, self.ps4["id"], [self.ps2["id"]], "versao")
        self.assertEqual((fica["pesquisa"], fica["port"]), ({"igdb_id": 9}, True))

    def test_unificar_leva_o_desejo_do_absorvido(self):
        genesis = jogo("Sega Genesis Classics", "Nintendo Switch", fontes=["switch"])
        sonic = jogo("Sonic 3D Blast", "Steam", fontes=["wishlist:steam"])
        self.lib["games"] += [genesis, sonic]
        fica = self.ed.unificar(self.lib, genesis["id"], [sonic["id"]], "colecao")
        self.assertEqual(fica["fontes"], ["switch", "wishlist:steam"])

    def test_tempo_de_um_lado_so_ou_ausente(self):
        self.ps2["tempo"], self.ps4["tempo"] = None, "00:45"
        self.assertEqual(self.ed.unificar(self.lib, self.ps4["id"], [self.ps2["id"]], "versao")["tempo"], "00:45:00")
        outro = jogo("Outro", "PlayStation 4", fontes=["wishlist:psn"], tempo=0)
        self.lib["games"].append(outro)
        self.rondo["tempo"] = None
        self.assertIsNone(self.ed.unificar(self.lib, outro["id"], [self.rondo["id"]], "versao")["tempo"])

    def test_colecao_lista_item_rom_retro_e_so_nome(self):
        fica = self.ed.unificar(self.lib, self.colecao["id"], [self.rondo["id"]], "colecao",
                                extras=[{"nome": "Symphony of the Night", "plataforma": "PS1"}])
        nomes = [(e["nome"], e["plataforma"], e["rom"]) for e in fica["edicoes"]]
        self.assertIn(("Castlevania - Rondo of Blood", "PC Engine CD", "rom:PCECD"), nomes)
        self.assertIn(("Symphony of the Night", "PS1", None), nomes)
        self.assertEqual(fica["tipo_card"], "colecao")

    def test_simulacao_nao_mexe_na_biblioteca(self):
        grupo = {"tipo": "versao", "fica": {"id": self.ps4["id"]}, "entram": [{"id": self.ps2["id"]}]}
        self.assertEqual(self.ed.aplicar_proposta(self.lib, [grupo])[0]["entraram"], 1)
        self.assertEqual(len(self.lib["games"]), 4)
        self.ed.aplicar_proposta(self.lib, [grupo], aplicar=True)
        self.assertEqual(len(self.lib["games"]), 3)

    def test_propor_versao_e_colecao(self):
        ig = {self.ps2["id"]: 1, self.ps4["id"]: 2, self.colecao["id"]: 3}
        det = {1: {"id": 1, "remakes": [2], "first_release_date": 1}, 2: {"id": 2, "first_release_date": 9}, 3: {"id": 3, "game_type": 3}}
        filhos = {3: [{"id": 50, "name": "Castlevania: Rondo of Blood", "platforms": [150]}]}
        jogos = {g["id"]: g for g in self.lib["games"]}
        gs = self.ed.propor(jogos, ig, det, filhos, {})
        tipos = {g["tipo"]: g for g in gs}
        self.assertEqual(tipos["versao"]["fica"]["id"], self.ps4["id"])
        self.assertEqual(tipos["colecao"]["entram"][0]["id"], self.rondo["id"])
        self.assertIn("FICA", self.ed.texto_proposta(gs))


class TestEdicoesPlataformaOriginal(unittest.TestCase):
    def setUp(self):
        from core import edicoes
        self.ed = edicoes

    def test_original_pela_data_de_lancamento(self):
        jogo_igdb = {"platforms": [48, 6, 49, 7], "release_dates": [{"platform": 48, "date": 1500000000},
                                                                     {"platform": 7, "date": 900000000}, {"platform": 6, "date": 1400000000}]}
        self.assertEqual(self.ed.plataforma_original(jogo_igdb), "PS1")

    def test_origem_e_empate_de_data(self):
        remaster = {"platforms": [48], "release_dates": [{"platform": 48, "date": 1500000000}],
                    "origens": [{"platforms": [7], "release_dates": [{"platform": 7, "date": 850000000}]}]}
        self.assertEqual(self.ed.plataforma_original(remaster), "PS1")
        self.assertEqual(self.ed.plataforma_original({"release_dates": [{"platform": 3, "date": 5}, {"platform": 6, "date": 5}]}), "PC")

    def test_sem_datas_usa_a_era_e_ignora_id_sem_rotulo(self):
        self.assertEqual(self.ed.plataforma_original({"platforms": [39, 130, 20]}), "DS")
        self.assertEqual(self.ed.plataforma_original({"platforms": [9999, 15, 26]}), "C64")
        self.assertIsNone(self.ed.plataforma_original({"platforms": [9999]}))
        self.assertNotIn("#", self.ed.rotulo_plataformas([9999, 15]) or "")

    def test_card_moderno_de_jogo_antigo_mostra_a_original(self):
        card = {"fontes": ["switch"], "plataforma": "Nintendo Switch"}
        self.assertEqual(self.ed.rotulo_card(card, {"platforms": [5, 130]}), "Wii")
        self.assertEqual(self.ed.rotulo_card({"fontes": ["rom:NGC"], "plataforma": "Nintendo - GameCube"}), "GameCube")

    def test_repetido_do_igdb_some_e_card_repetido_e_marcado(self):
        colecao = jogo("Super Mario 3D All-Stars", "Nintendo Switch", fontes=["switch"])
        sunshine = jogo("Mario Sunshine", "Nintendo - GameCube", fontes=["rom:NGC"])
        galaxy_wii = jogo("Mario Galaxy", "Nintendo - Wii", fontes=["rom:WII"])
        galaxy_sw = jogo("Super Mario Galaxy", "Nintendo Switch", fontes=["switch"])
        lib = {"games": [colecao, sunshine, galaxy_wii, galaxy_sw]}
        fica = self.ed.unificar(lib, colecao["id"], [sunshine["id"], galaxy_wii["id"], galaxy_sw["id"]], "colecao",
                                extras=[{"nome": "Super Mario Sunshine", "plataforma": "Switch"},
                                        {"nome": "Super Mario 64", "plataforma": "N64"}, {"nome": "Super Mario 64", "plataforma": "Switch"}])
        nomes = [(e["nome"], e["plataforma"], e.get("repetido", False)) for e in fica["edicoes"]]
        self.assertEqual(sum(1 for n, _, _ in nomes if "Sunshine" in n), 1)
        self.assertIn(("Mario Sunshine", "GameCube", False), nomes)
        self.assertIn(("Mario Galaxy", "Wii", False), nomes)
        self.assertIn(("Super Mario Galaxy", "Switch", True), nomes)    # card guardado, mas escondido
        self.assertEqual([p for n, p, _ in nomes if n == "Super Mario 64"], ["N64"])

    def test_reparar_edicoes_ja_gravadas_e_idempotente(self):
        card = {"tipo_card": "colecao", "edicoes": [
            {"id": None, "nome": "Turrican", "plataforma": "#73, #15, #26", "tipo": "item", "fontes": [], "rom": None},
            {"id": None, "nome": "Crash Bandicoot", "plataforma": "PS4, PC, Xbox One", "tipo": "item", "fontes": [], "rom": None},
            {"id": "x", "nome": "Super Mario Galaxy", "plataforma": "Nintendo Switch", "tipo": "item", "fontes": ["switch"], "rom": None,
             "registro": {"fontes": ["switch"], "plataforma": "Nintendo Switch"}}]}
        filhos = [{"name": "Crash Bandicoot", "platforms": [48, 7], "release_dates": [{"platform": 7, "date": 850000000}, {"platform": 48, "date": 1500000000}]},
                  {"name": "Turrican", "platforms": [73, 15, 26]}, {"name": "Super Mario Galaxy", "platforms": [5, 130]}]
        self.assertTrue(self.ed.reparar_edicoes(card, filhos))
        self.assertEqual([(e["nome"], e["plataforma"]) for e in card["edicoes"]],
                         [("Turrican", "C64"), ("Crash Bandicoot", "PS1"), ("Super Mario Galaxy", "Wii")])
        self.assertFalse(self.ed.reparar_edicoes(card, filhos))


class TestRetroModerno(unittest.TestCase):
    def _lib(self):
        retro = lambda i, n, rom: {"id": i, "nome": n, "plataforma": "Sega - Mega Drive - Genesis", "fontes": [f"rom:{rom}"],
                                    "nomes_alt": [], "nota": 8 if i == "a" else None}
        return {"games": [retro("a", "Castle of Illusion", "MD"), retro("b", "Castle of Illusion SMS", "SMS")]}

    def test_cria_card_moderno_e_une_retro(self):
        from core import edicoes
        lib = self._lib()
        spec = {"nome": "Castle of Illusion Remake", "plataforma": "Steam", "fontes": ["wishlist:steam"], "com_capa": True}
        r = edicoes.aplicar_retro_moderno(lib, [{"novo": spec, "entram": ["a", "b"], "tipo": "versao"}], aplicar=True)
        self.assertTrue(r[0]["criado"])
        self.assertEqual([g["nome"] for g in lib["games"]], ["Castle of Illusion Remake"])
        card = lib["games"][0]
        self.assertEqual(card["nota"], 8)
        self.assertEqual(sorted(card["ids_antigos"]), ["a", "b"])
        self.assertTrue(all(e.get("rom") is None for e in card["edicoes"]))
        self.assertEqual(card["capa"], f"capas/{card['id']}.png")

    def test_simulacao_nao_muda_e_recusa_card_sem_rom(self):
        from core import edicoes
        lib = self._lib()
        edicoes.aplicar_retro_moderno(lib, [{"novo": {"nome": "X", "plataforma": "Steam"}, "entram": ["a"]}], aplicar=False)
        self.assertEqual(len(lib["games"]), 2)
        lib["games"][0]["fontes"] = ["steam"]
        with self.assertRaises(ValueError):
            edicoes.aplicar_retro_moderno(lib, [{"novo": {"nome": "X", "plataforma": "Steam"}, "entram": ["a"]}], aplicar=True)


class TestRegraTenhoQuero(unittest.TestCase):
    """Regra de 29/11/2026: tenho = loja oficial, ROM ou Jogando; quero = o resto."""

    def g(self, fontes, **kw):
        return {"nome": "X", "fontes": fontes, **kw}

    def setUp(self):
        from core import covers
        orr.usar_indice_roms({"PS2": {covers.normalize("X")}})  # o arquivo de X existe no Drive

    def tearDown(self):
        orr.usar_indice_roms(None)

    def test_estado_regra(self):
        from core import onde_roda as o
        for f in ("steam", "xbox", "psn", "switch", "heroic:gog", "heroic:epic", "heroic:amazon", "psn:fisico"):
            self.assertEqual(o.estado_regra(self.g([f]))[0], "tenho", f)
        self.assertEqual(o.estado_regra(self.g(["rom:PS2"]))[0], "tenho")
        self.assertEqual(o.estado_regra(self.g(["wishlist:steam"], iniciado=True))[0], "tenho")
        self.assertEqual(o.estado_regra(self.g(["wishlist:steam"], iniciado=True, finalizado=True))[0], "joguei")
        self.assertEqual(o.estado_regra(self.g([], finalizado=True))[0], "joguei")
        self.assertEqual(o.estado_regra(self.g(["steam"], finalizado=True))[0], "tenho")
        self.assertEqual(o.estado_regra(self.g(["rom:PS2"], finalizado=True))[0], "tenho")
        self.assertEqual(o.estado_regra(self.g(["wishlist:switch"]))[0], "quero")
        self.assertEqual(o.estado_regra(self.g([]))[0], "quero")

    def test_mudanca_e_aplicacao(self):
        from core import onde_roda as o
        card = self.g(["wishlist:switch"], iniciado=True, jogar={"estado": "quero", "plataforma": None, "loja": None},
                      onde_roda={"switch": {"existe": True, "gb": None, "manual": False}})
        self.assertEqual(o.mudanca_regra(card)[0], "tenho")
        self.assertEqual(o.aplicar_regra(card), "tenho")
        self.assertEqual(card["jogar"]["plataforma"], "switch")
        self.assertIsNone(o.mudanca_regra(card))
        sem = self.g([])
        self.assertEqual(o.aplicar_regra(sem), "quero")
        self.assertEqual(sem["jogar"]["estado"], "quero")

    def test_jogar_efetivo_nao_mexe_no_card(self):
        from core import onde_roda as o
        card = self.g(["wishlist:switch"], iniciado=True, jogar={"estado": "quero", "plataforma": None, "loja": None},
                      onde_roda={"switch": {"existe": True, "gb": None, "manual": False}})
        antes = copy.deepcopy(card)
        self.assertEqual(o.jogar_efetivo(card), {"estado": "tenho", "plataforma": "switch", "loja": None})
        self.assertEqual(card, antes)
        o.aplicar_regra(card)
        self.assertIsNone(o.jogar_efetivo(card))   # já certo: vale o gravado

    def test_tenho_sem_prova_vira_quero_e_retro_fica(self):
        from core import onde_roda as o
        manual = self.g(["wishlist:switch"], jogar={"estado": "tenho", "plataforma": "switch", "loja": None})
        self.assertEqual(o.mudanca_regra(manual)[0], "quero")
        self.assertEqual(o.estado_efetivo(manual), "quero")
        self.assertIsNone(o.mudanca_regra(self.g(["rom:SFC"])))


class TestRomPrecisaDeArquivo(unittest.TestCase):
    """Regra de 30/11/2026: ROM só é posse se o arquivo existe no Drive (catálogo) ou no PC."""

    def setUp(self):
        idx = orr.indice_de_roms({"PS2": [{"name": "Guitar Hero III.iso", "is_dir": False}]}, {"PSP": ["Patapon 2.chd"]})
        orr.usar_indice_roms(idx)

    def tearDown(self):
        orr.usar_indice_roms(None)

    def g(self, nome, rom, **kw):
        return {"nome": nome, "fontes": [rom], **kw}

    def test_com_arquivo_no_drive_ou_no_pc_continua_tenho(self):
        self.assertEqual(orr.estado_regra(self.g("Guitar Hero III", "rom:PS2"))[0], "tenho")
        self.assertEqual(orr.estado_regra(self.g("Patapon 2", "rom:PSP"))[0], "tenho")
        self.assertEqual(orr.estado_regra(self.g("Outro", "rom:PS2", nomes_alt=["Guitar Hero III"]))[0], "tenho")

    def test_sem_arquivo_cai_para_joguei_jogando_ou_quero(self):
        marcado = {"jogar": {"estado": "tenho", "plataforma": "ps4", "loja": None}}
        self.assertEqual(orr.estado_regra(self.g("Bully", "rom:PS2", finalizado=True))[0], "joguei")
        self.assertEqual(orr.estado_regra(self.g("Bully", "rom:PS2", iniciado=True))[0], "tenho")
        self.assertEqual(orr.estado_regra(self.g("Bully", "rom:PS2"))[0], "quero")
        self.assertEqual(orr.estado_efetivo(self.g("Bully", "rom:PS2", **marcado)), "quero")
        self.assertEqual(orr.roms_sem_arquivo(self.g("Bully", "rom:PS2")), ["rom:PS2"])

    def test_retro_nao_depende_do_indice(self):
        self.assertEqual(orr.roms_sem_arquivo(self.g("Qualquer", "rom:SFC")), [])
        self.assertIsNone(orr.mudanca_regra(self.g("Qualquer", "rom:SFC")))

    def test_rom_antiga_sem_estado_nao_vira_desejo(self):
        self.assertIsNone(orr.mudanca_regra(self.g("Velho", "rom:NDS")))

    def test_limpar_tira_fonte_so_de_quem_tem_estado(self):
        tenho = self.g("Bully", "rom:PS2", jogar={"estado": "tenho", "plataforma": "ps4", "loja": None})
        antigo = self.g("Velho", "rom:NDS")
        fica = self.g("Guitar Hero III", "rom:PS2", jogar={"estado": "tenho", "plataforma": "ps4", "loja": None})
        retro = self.g("Qualquer", "rom:SFC")
        feitos = orr.limpar_roms_sem_arquivo({"games": [tenho, antigo, fica, retro]})
        self.assertEqual([f["nome"] for f in feitos], ["Bully"])
        self.assertEqual(tenho["fontes"], [])
        self.assertEqual(tenho["jogar"]["estado"], "quero")
        self.assertEqual(antigo["fontes"], ["rom:NDS"])
        self.assertEqual(fica["fontes"], ["rom:PS2"])
        self.assertEqual(orr.limpar_roms_sem_arquivo({"games": [tenho]}), [])  # idempotente

    def test_limpar_incluindo_sem_estado_vira_quero(self):
        antigo = self.g("Velho", "rom:NDS")
        ini = self.g("Jogando", "rom:PS2", iniciado=True)
        orr.limpar_roms_sem_arquivo({"games": [antigo, ini]}, incluir_sem_estado=True)
        self.assertEqual((antigo["fontes"], antigo["jogar"]["estado"]), ([], "quero"))
        self.assertEqual(orr.estado_regra(ini)[0], "tenho")  # Jogando: nunca vira quero

    def test_catalogo_velho_ou_sistema_vazio_vira_aviso(self):
        """1.19: tirar `rom:` em lote só com catálogo recente e sistema que tem alguma coisa no Drive ou no PC."""
        import os, tempfile, time
        cat = Path(tempfile.mkdtemp()) / "heavy_catalog.json"
        cat.write_text("{}")
        orr.CATALOGO_PATH = cat
        self.addCleanup(setattr, orr, "CATALOGO_PATH", None)
        tenho = {"jogar": {"estado": "tenho", "plataforma": "ps4", "loja": None}}
        feitos = orr.limpar_roms_sem_arquivo({"games": [self.g("Bully", "rom:PS2", **tenho), self.g("Bolt", "rom:NDS", **tenho)]})
        self.assertEqual([f["sistemas"] for f in feitos], [["PS2"], ["NDS"]])
        c = orr.conferir_catalogo(feitos)
        self.assertEqual(len(c["avisos"]), 1)
        self.assertIn("NDS: nada", c["avisos"][0])  # PS2 tem o Guitar Hero no índice; NDS está vazio
        self.assertLess(c["dias"], 1)
        velho = time.time() - 10 * 86400
        os.utime(cat, (velho, velho))
        self.assertIn("10 dias", orr.conferir_catalogo(feitos[:1])["avisos"][0])
        cat.unlink()
        self.assertIn("nunca foi gerado", orr.conferir_catalogo([])["avisos"][0])

    def test_sem_indice_nao_inventa_falta(self):
        orr.usar_indice_roms(None)
        orr._INDICE_ROMS = None
        self.assertEqual(orr.roms_sem_arquivo(self.g("X", "rom:PS2"), indice={}), ["rom:PS2"])


class TestFaltamSoModernos(unittest.TestCase):
    def test_regra_de_29_11(self):
        def pc(g):
            orr.pesquisa(g, "xbox", existe=True); return g
        ok = pc(jogo("Moderno", "PC", fontes=["wishlist:psn"]))
        aca = pc(jogo("ACA NEOGEO Metal Slug", "Nintendo Switch", fontes=["wishlist:psn"]))
        aca2 = pc(jogo("Arcade Archives Ikari", "Nintendo Switch", fontes=["wishlist:psn"]))
        aca3 = pc(jogo("ACA Neo Geo Fatal Fury", "PC", fontes=["wishlist:psn"]))
        ps2 = pc(jogo("Velho de PS2", "PlayStation 2", fontes=["rom:PS2", "wishlist:psn"]))
        colecao = pc(jogo("Coletânea", "PC", fontes=["wishlist:psn"], tipo_card="colecao",
                          edicoes=[{"tipo": "item", "rom": "rom:SFC"}, {"tipo": "item", "rom": "rom:MD"}]))
        mista = pc(jogo("Coletânea mista", "PC", fontes=["wishlist:psn"], tipo_card="colecao",
                        edicoes=[{"tipo": "item", "rom": "rom:SFC"}, {"tipo": "item", "rom": None}]))
        no_ps4 = pc(jogo("Existe no PS4", "PC", fontes=["wishlist:psn"])); orr.pesquisa(no_ps4, "ps4", existe=True)
        no_switch = pc(jogo("Existe no Switch", "PC", fontes=["wishlist:psn"])); orr.pesquisa(no_switch, "switch", existe=True)
        lib = {"games": [ok, aca, aca2, aca3, ps2, colecao, mista, no_ps4, no_switch]}
        self.assertEqual(orr.faltam_na_wishlist(lib, "xbox"), ["Coletânea mista", "Moderno"])


class TestWishlistCasaPorNome(unittest.TestCase):
    def test_sem_marca_nem_standard_edition_casa_com_card_de_outra_plataforma(self):
        from core import library as lm
        lib = {"games": [lm._blank_game("Hades II®", "Steam", "h")]}
        lib["games"][0]["fontes"] = ["wishlist:steam"]
        r = lm.add_to_wishlist(lib, "wishlist:xbox", "Xbox", ["Hades II Standard Edition"])
        self.assertEqual(len(lib["games"]), 1)
        self.assertEqual(sorted(lib["games"][0]["fontes"]), ["wishlist:steam", "wishlist:xbox"])
        self.assertEqual(r["adicionados"], 1)


class TestJogueiSemTer(unittest.TestCase):
    def test_aplicar_e_fora_dos_quero_e_desejados(self):
        from core import filtro as fl
        card = {"id": "j", "nome": "Emprestado", "fontes": ["wishlist:xbox"], "finalizado": True,
                "jogar": {"estado": "quero", "plataforma": None, "loja": None}}
        self.assertEqual(orr.aplicar_regra(card), "joguei")
        self.assertEqual(card["jogar"]["estado"], "joguei")
        self.assertIsNone(orr.mudanca_regra(card))
        self.assertEqual(fl.desejados({"games": [card]}), [])
        item = {"id": "j", "name": "Emprestado", "tracking": {**card, "tenho_em": []}, "consoles": [], "local": False}
        self.assertEqual(fl.aplicar([item], fl.normalizar({"situacao": "quero"})), [])
        self.assertEqual(len(fl.aplicar([item], fl.normalizar({"situacao": "finalizado"}))), 1)
