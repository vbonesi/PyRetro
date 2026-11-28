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
            card("Celeste", "Nintendo Switch", ["switch"], nota=9, tempo="05:00:00"),
            card("Celeste", "Steam", ["steam"], nota=10, tempo="03:30:00", finalizado=True),
            card("Hades", "Nintendo Switch", ["switch"]), card("Hades", "Nintendo Switch 2", ["switch2"]),
            card("Sozinho", "Steam", ["steam"]),
            card("Quero", "PlayStation 4", ["wishlist:psn"]), card("Quero", "Steam", ["wishlist:steam"]),
            card("Retro", "Nintendo - Game Boy Advance", ["rom:GBA"]), card("Retro", "Steam", ["steam"]),
        ]}
        g = mj.grupos(lib)
        self.assertEqual([[c["plataforma"] for c in l] for l in g["claros"]], [["Nintendo Switch", "Steam"]])
        self.assertEqual(len(g["duvidosos"]), 1)
        self.assertIn("Switch 2", g["duvidosos"][0]["motivos"][0])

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

    def test_texto_da_previa(self):
        lib = {"games": [card("Celeste", "Nintendo Switch", ["switch"]), card("Celeste", "Steam", ["steam"])]}
        t = mj.texto(mj.previa(lib))
        self.assertIn("CLAROS (1)", t)
        self.assertIn("Celeste", t)


class TestRota(BaseAPI):
    def test_previa_nao_grava_e_aplicar_funde_so_claros(self):
        self.gravar_biblioteca([card("Celeste", "Nintendo Switch", ["switch"]), card("Celeste", "Steam", ["steam"]),
                                card("Hades", "Nintendo Switch", ["switch"]), card("Hades", "Nintendo Switch 2", ["switch2"])])
        status, p = self.pedir("/api/mesmo-jogo/previa", {})
        self.assertEqual((status, len(p["claros"]), len(p["duvidosos"])), (200, 1, 1))
        self.assertEqual(len(json.loads(self.lib_path.read_text())["games"]), 4)
        status, d = self.pedir("/api/mesmo-jogo/aplicar", {})
        self.assertEqual((status, len(d["fundidos"])), (200, 1))
        self.assertEqual(len(json.loads(self.lib_path.read_text())["games"]), 3)


if __name__ == "__main__":
    unittest.main()
