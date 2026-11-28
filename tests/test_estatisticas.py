"""Zerar as estatísticas de um card pela API (sessões, tempo local e último jogado)."""
import json
import unittest

from core import library as lm
from core import playtime as pt
from core import recent
from tests.test_api import BaseAPI
import server


class TestZerar(BaseAPI):
    def test_zera_so_estatisticas_do_card(self):
        g = lm._blank_game("Zool", "Nintendo - Game Boy", "zool-gb")
        g["fontes"] = ["rom:GB"]
        g["_play_sessions"] = {"android-1": 240}
        g["nota"] = 7; g["tempo"] = "01:00:00"
        outro = lm._blank_game("Outro", "Steam", "outro")
        outro["_play_sessions"] = {"e": 60}
        self.gravar_biblioteca([g, outro])
        chave = recent.rom_key("GB", "Zool")
        pt.record(server.PLAYTIME_PATH, chave, 120)
        pt.record(server.PLAYTIME_PATH, "pc:outro", 90)
        recent.touch(server.LAST_PLAYED_PATH, chave)
        status, d = self.pedir("/api/library/zerar-estatisticas", {"id": "zool-gb"})
        self.assertEqual((status, d["sessoes"], d["playtime"], d["last_played"]), (200, 1, [chave], [chave]))
        salvo = {x["id"]: x for x in json.loads(self.lib_path.read_text())["games"]}
        self.assertNotIn("_play_sessions", salvo["zool-gb"])
        self.assertEqual((salvo["zool-gb"]["nota"], salvo["zool-gb"]["tempo"]), (7, "01:00:00"))
        self.assertEqual(salvo["outro"]["_play_sessions"], {"e": 60})
        self.assertNotIn(chave, pt.load(server.PLAYTIME_PATH))
        self.assertIn("pc:outro", pt.load(server.PLAYTIME_PATH))
        self.assertNotIn(chave, recent.load(server.LAST_PLAYED_PATH))
        status, d = self.pedir("/api/library/zerar-estatisticas", {"id": "nao-existe"})
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
