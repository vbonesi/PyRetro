"""Mesmo jogo em mais de uma plataforma: casos claros fundem, duvidosos só listam."""
import json
import unittest

from core import library as lm
from core import mesmo_jogo as mj
from core import onde_roda as orr
from tests.test_api import BaseAPI


def card(nome, plataforma, fontes, **campos):
    g = lm._blank_game(nome, plataforma, lm._slug(nome, plataforma))
    g["fontes"] = fontes
    g.update(campos)
    return g


class TestGrupos(unittest.TestCase):
    def test_claro_duvidoso_e_ignorado(self):
        lib = {"games": [
            card("Celeste", "Nintendo Switch", ["switch"]),
            card("Celeste", "Steam", ["steam"], nota=10, tempo="03:30:00", finalizado=True),
            card("Hades", "Nintendo Switch", ["switch"]), card("Hades", "Nintendo Switch 2", ["switch2"]),
            card("Sozinho", "Steam", ["steam"]),
            card("Quero", "PlayStation 4", ["wishlist:psn"]), card("Quero", "Steam", ["wishlist:steam"]),
            card("Retro", "Nintendo - Game Boy Advance", ["rom:GBA", "steam"]), card("Retro", "Steam", ["steam"]),
        ]}
        g = mj.grupos(lib)
        self.assertEqual([[c["plataforma"] for c in l["cards"]] for l in g["claros"]], [["Nintendo Switch", "Steam"]])
        self.assertEqual(len(g["duvidosos"]), 1)
        self.assertIn("Switch 2", g["duvidosos"][0]["motivos"][0])
        self.assertEqual(len(g["retro"]), 1)  # card retrô com fonte de loja e o mesmo nome em outro card

    def test_fundir_soma_tempo_maior_nota_e_guarda_alias(self):
        a = card("Celeste", "Nintendo Switch", ["switch"], nota=9, tempo="05:00:00", observacoes="ótimo")
        b = card("Celeste", "Steam", ["steam"], nota=10, tempo="03:30:00", finalizado=True, observacoes="difícil", data_final="2026-01-02", capa="capas/x.png", sinopse="s", genero="Plataforma")
        lib = {"games": [a, b]}
        base = mj.fundir(lib, [a["id"], b["id"]])
        self.assertEqual(len(lib["games"]), 1)
        self.assertEqual((base["nota"], base["tempo"], base["finalizado"], base["data_final"]), (10, "08:30:00", True, "2026-01-02"))
        self.assertEqual(sorted(base["fontes"]), ["steam", "switch"])
        self.assertIn(a["id"], base["ids_antigos"])
        self.assertIn("[Nintendo Switch] ótimo", base["observacoes"])
        self.assertEqual([t["rotulo"] for t in orr.tenhos(base)], ["Switch", "Steam"])

    def test_fundir_nao_perde_sessoes_marcas_nem_joguei(self):
        fica = card("Celeste", "Nintendo Switch", ["switch"], nota=9, capa="capas/a.png", _play_sessions={"e1": 60},
                    joguei_em=[{"plataforma": "ps4", "loja": None, "via": "demo", "servico": None}])
        sai = card("Celeste", "Steam", ["steam"], favorite=True, port=True, port_recomp={"id": "x"}, quem="thici",
                   _play_sessions={"e1": 90, "e2": 120}, ids_antigos=["velho"],
                   joguei_em=[{"plataforma": "xbox", "loja": None, "via": "assinatura", "servico": "Game Pass"}])
        base = mj.fundir({"games": [fica, sai]}, [fica["id"], sai["id"]])
        self.assertEqual(base["_play_sessions"], {"e1": 60, "e2": 120})  # conflito: vale o do card que fica
        self.assertEqual((base["favorite"], base["port"], base["port_recomp"], base["quem"]), (True, True, {"id": "x"}, "thici"))
        self.assertEqual([e["plataforma"] for e in base["joguei_em"]], ["ps4", "xbox"])
        self.assertEqual(base["ids_antigos"], [sai["id"], "velho"])

    def test_absorver_desejo_numa_posse_recalcula_jogar(self):
        desejo = card("Hades", "PlayStation 4", ["wishlist:psn"], nota=9, capa="c", sinopse="s",
                      jogar={"estado": "quero", "plataforma": None, "loja": None})
        posse = card("Hades", "Steam", ["steam"])
        lib = {"games": [desejo, posse]}
        base = mj.fundir(lib, [desejo["id"], posse["id"]])
        self.assertEqual((base["id"], base["jogar"]["estado"], base["jogar"]["plataforma"]), (desejo["id"], "tenho", "pc"))

    def test_card_unificado_nunca_e_absorvido(self):
        colecao = card("Mega Man", "Nintendo Switch", ["switch"], tipo_card="colecao", edicoes=[{"nome": "MM 1", "tipo": "item"}])
        cheio = card("Mega Man", "Steam", ["steam"], nota=9, capa="c", sinopse="s", genero="Ação")
        with self.assertRaises(ValueError):
            orr.juntar({"games": [cheio, colecao]}, cheio["id"], colecao["id"])
        lib = {"games": [colecao, cheio]}
        base = mj.fundir(lib, [cheio["id"], colecao["id"]])  # menos completa, mas é ela que fica
        self.assertEqual((base["id"], len(base["edicoes"]), len(lib["games"])), (colecao["id"], 1, 1))

    def test_dois_unificados_sao_recusados_sem_mexer(self):
        a = card("Doom", "Nintendo Switch", ["switch"], tipo_card="versao", edicoes=[{"nome": "Doom", "tipo": "atual"}])
        b = card("Doom", "Steam", ["steam"], tipo_card="versao", edicoes=[{"nome": "Doom", "tipo": "atual"}])
        lib = {"games": [a, b]}
        with self.assertRaises(ValueError):
            mj.fundir(lib, [a["id"], b["id"]], via={b["id"]: {"via": "demo"}})
        self.assertEqual((len(lib["games"]), b["fontes"]), (2, ["steam"]))

    def test_texto_da_previa(self):
        lib = {"games": [card("Celeste", "Nintendo Switch", ["switch"]), card("Celeste", "Steam", ["steam"])]}
        t = mj.texto(mj.previa(lib))
        self.assertIn("CLAROS (1)", t)
        self.assertIn("Celeste", t)


class TestDeteccaoForte(unittest.TestCase):
    def test_chave_forte_tira_edicao_marca_e_pontuacao(self):
        self.assertEqual(mj.chave_forte("The Witcher 3: Wild Hunt — Remastered"), mj.chave_forte("The Witcher 3"))
        self.assertEqual(mj.chave_forte("GTA V"), mj.chave_forte("Grand Theft Auto V Enhanced"))
        self.assertEqual(mj.chave_forte("Hades™ - Complete Edition"), "hades")
        self.assertNotEqual(mj.chave_forte("Grand Theft Auto Vice City"), mj.chave_forte("Grand Theft Auto V"))

    def test_casa_por_nome_forte_por_id_e_inclui_desejo_e_progresso(self):
        lib = {"games": [
            card("The Witcher 3", "Xbox One", ["xbox"]), card("The Witcher 3: Wild Hunt — Remastered", "Steam", ["steam"]),
            card("Jogo Raro", "Steam", ["steam"], pesquisa={"igdb_id": 7}), card("Outro Nome Qualquer", "Nintendo Switch", ["switch"], pesquisa={"igdb_id": 7}),
            card("Plague", "Xbox One", ["xbox"], iniciado=True), card("Plague", "Steam", ["steam"]),
            card("Wish", "Steam", ["steam"]), card("Wish", "PlayStation 4", ["wishlist:psn"]),
        ]}
        g = mj.grupos(lib)
        nomes = lambda lst: sorted(c["cards"][0]["nome"] for c in lst)
        self.assertEqual(nomes(g["claros"]), ["Jogo Raro", "The Witcher 3", "Wish"])
        self.assertIn("mesmo id do IGDB (7)", next(c for c in g["claros"] if c["cards"][0]["nome"] == "Jogo Raro")["motivo"])
        self.assertEqual(nomes(g["duvidosos"]), ["Plague"])  # progresso no Xbox + posse em outra loja: compra ou assinatura?
        self.assertTrue(any("[?]" in m for m in g["duvidosos"][0]["motivos"]))

    def test_fundir_com_assinatura_vira_joguei_e_nao_tenho(self):
        xbox = card("A Plague Tale", "Xbox One", ["xbox"], iniciado=True, nota=9, tempo="08:00:00")
        steam = card("A Plague Tale", "Steam", ["steam"], tempo="01:00:00")
        lib = {"games": [xbox, steam]}
        base = mj.fundir(lib, [xbox["id"], steam["id"]], via={xbox["id"]: {"via": "assinatura", "servico": "Game Pass"}})
        self.assertEqual([t["rotulo"] for t in orr.tenhos(base)], ["Steam"])
        self.assertEqual(orr.rotulo_joguei(base["joguei_em"][0]), "Xbox Series S (Game Pass)")
        self.assertEqual((base["nota"], base["tempo"]), (9, "09:00:00"))
        self.assertEqual([s["estado"] for s in mj.situacoes(base)], ["tenho", "joguei"])

    def test_desejo_some_quando_o_jogo_ja_e_meu(self):
        a = card("Wish", "Steam", ["steam"]); b = card("Wish", "PC", ["wishlist:steam"])
        base = mj.fundir({"games": [a, b]}, [a["id"], b["id"]])
        self.assertEqual(base["fontes"], ["steam"])


class TestJogueiEm(BaseAPI):
    def test_rota_marca_e_remove(self):
        g = card("Plague", "Steam", ["steam"])
        self.gravar_biblioteca([g])
        s, d = self.pedir("/api/onde-roda/joguei-em", {"id": g["id"], "plataforma": "xbox", "via": "assinatura", "servico": "Game Pass"})
        self.assertEqual((s, d["joguei_em"][0]["servico"]), (200, "Game Pass"))
        s, d = self.pedir("/api/onde-roda/joguei-em", {"id": g["id"], "plataforma": "xbox", "via": "compra"})
        self.assertEqual(s, 400)
        s, d = self.pedir("/api/onde-roda/joguei-em", {"id": g["id"], "plataforma": "xbox", "remover": True})
        self.assertEqual(d["joguei_em"], [])


class TestRota(BaseAPI):
    def test_previa_nao_grava_e_aplicar_funde_so_claros(self):
        self.gravar_biblioteca([card("Celeste", "Nintendo Switch", ["switch"]), card("Celeste", "Steam", ["steam"]),
                                card("Hades", "Nintendo Switch", ["switch"]), card("Hades", "Nintendo Switch 2", ["switch2"])])
        status, p = self.pedir("/api/mesmo-jogo/previa", {})
        self.assertEqual((status, len(p["claros"]), len(p["duvidosos"])), (200, 1, 1))
        self.assertEqual(p["claros"][0]["cards"][0]["situacoes"][0]["estado"], "tenho")
        self.assertEqual(len(json.loads(self.lib_path.read_text())["games"]), 4)
        status, d = self.pedir("/api/mesmo-jogo/aplicar", {})
        self.assertEqual((status, len(d["fundidos"])), (200, 1))
        self.assertEqual(len(json.loads(self.lib_path.read_text())["games"]), 3)


if __name__ == "__main__":
    unittest.main()
