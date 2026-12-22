"""Save de PSP como conjunto (core/saves_conjunto.py): a pasta volta, e é fixada, inteira."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import isolamento  # noqa: F401 - HOME, config e caches de teste (antes de core/server)

from core import cloud, cloud_saves, cloud_sync, saves_conjunto, saves_painel
from tests.test_api import BaseAPI, srv

CASOS = json.loads((Path(__file__).parent / "fixtures" / "saves_conjunto_casos.json").read_text())
PASTA = "PPSSPP/SAVEDATA/ULUS12345SAVE"


class TestPontos(unittest.TestCase):
    def test_casos_compartilhados_com_o_android(self):
        for caso in CASOS:
            entrada = {
                p: {
                    "atual": a["atual"],
                    "versoes": [dict(zip(("id", "saiu", "gravado", "fixada"), v)) for v in a["versoes"]],
                }
                for p, a in caso["arquivos"].items()
            }
            saida = [
                {
                    "id": p["id"],
                    "fixada": p["fixada"],
                    "gravado": p["gravado"],
                    "arquivos": {x["path"]: x["id"] for x in p["arquivos"]},
                    "incertos": [x["path"] for x in p["arquivos"] if x["incerto"]],
                }
                for p in saves_conjunto.pontos(entrada)
            ]
            with self.subTest(caso["nome"]):
                self.assertEqual(saida, caso["pontos"])

    def test_pasta_de(self):
        self.assertEqual(saves_conjunto.pasta_de(PASTA + "/DATA.BIN"), PASTA)
        for rel in ("saves/SFC/A.srm", "PPSSPP/SAVEDATA/solto.bin", "PPSSPP/PPSSPP_STATE/x.ppst", PASTA + "/sub/x"):
            self.assertIsNone(saves_conjunto.pasta_de(rel))


class ComPasta(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz, self.outra = Path(tmp.name) / "pc", Path(tmp.name) / "cel"
        nuvem = cloud.MemoryStorage()
        self.pc = cloud_saves.CloudSaves(nuvem, "pc", self.raiz)
        self.cel = cloud_saves.CloudSaves(nuvem, "android-1", self.outra)

    def rodada(self, **arquivos):
        for nome, texto in arquivos.items():
            alvo = self.outra / PASTA / nome
            alvo.parent.mkdir(parents=True, exist_ok=True)
            alvo.write_text(texto)
        self.assertTrue(all(r["ok"] for r in self.cel.apply() + self.pc.apply()))

    def em_uso(self):
        return {p.name: p.read_text() for p in sorted((self.raiz / PASTA).iterdir())}


class TestRestaurar(ComPasta):
    def test_volta_a_pasta_inteira_desfaz_e_sincroniza(self):
        self.rodada(DATA="d1", SFO="s1", ICON="i")
        self.rodada(DATA="d2", SFO="s2")
        self.rodada(DATA="d3", SFO="s3", NOVO="n")
        pontos = saves_conjunto.listar(self.pc, PASTA)
        self.assertEqual(len(pontos), 2)
        r = saves_conjunto.restaurar(self.pc, PASTA, pontos[-1]["id"])
        self.assertEqual(r["arquivos"], 2)
        self.assertEqual(self.em_uso(), {"DATA": "d1", "ICON": "i", "NOVO": "n", "SFO": "s1"})
        self.assertTrue(all(x["ok"] for x in self.pc.apply() + self.cel.apply()))
        self.assertEqual((self.outra / PASTA / "SFO").read_text(), "s1")
        saves_conjunto.restaurar(self.pc, PASTA, saves_conjunto.listar(self.pc, PASTA)[0]["id"])  # desfaz
        self.assertEqual(self.em_uso()["DATA"] + self.em_uso()["SFO"], "d3s3")

    def test_falha_no_meio_devolve_tudo(self):
        self.rodada(DATA="d1", SFO="s1")
        self.rodada(DATA="d2", SFO="s2")
        antes, trocar = self.em_uso(), os.replace

        def falha(origem, destino):
            if str(origem).endswith("SFO" + cloud_saves.PART):
                raise OSError("disco cheio")
            return trocar(origem, destino)

        ident = saves_conjunto.listar(self.pc, PASTA)[0]["id"]
        with patch.object(saves_conjunto.os, "replace", falha), self.assertRaises(OSError):
            saves_conjunto.restaurar(self.pc, PASTA, ident)
        self.assertEqual(self.em_uso(), antes)

    def test_recusas(self):
        self.rodada(DATA="d1")
        ident = saves_conjunto.fixar(self.pc, PASTA)
        with self.assertRaises(ValueError):
            saves_conjunto.restaurar(self.pc, PASTA, ident)
        with self.assertRaises(LookupError):
            saves_conjunto.restaurar(self.pc, PASTA, "9")
        for pasta in ("saves/SFC", "../SAVEDATA/x", "PPSSPP/SAVEDATA/..", None):
            with self.assertRaises(ValueError):
                saves_conjunto.listar(self.pc, pasta)


class TestFixar(ComPasta):
    def test_fixar_a_atual_resiste_a_poda_e_nao_duplica(self):
        self.rodada(DATA="d0", SFO="s0")
        ident = saves_conjunto.fixar(self.pc, PASTA)
        self.assertEqual(saves_conjunto.fixar(self.pc, PASTA), ident)
        for n in range(1, 14):
            self.rodada(DATA=f"d{n}", SFO=f"s{n}")
        self.assertEqual([p["id"] for p in saves_conjunto.listar(self.pc, PASTA) if p["fixada"]], [ident])
        saves_conjunto.restaurar(self.pc, PASTA, ident)
        self.assertEqual(self.em_uso(), {"DATA": "d0", "SFO": "s0"})

    def test_fixar_ponto_antigo_guarda_tambem_o_que_nao_mudou_e_solta(self):
        self.rodada(DATA="d1", ICON="i1")
        self.rodada(DATA="d2")
        ident = saves_conjunto.listar(self.pc, PASTA)[0]["id"]
        saves_conjunto.fixar(self.pc, PASTA, ident)
        for n in range(3, 15):
            self.rodada(DATA=f"d{n}", ICON=f"i{n}")
        ponto = next(p for p in saves_conjunto.listar(self.pc, PASTA) if p["id"] == ident)
        self.assertTrue(ponto["fixada"])
        saves_conjunto.restaurar(self.pc, PASTA, ident)
        self.assertEqual(self.em_uso(), {"DATA": "d1", "ICON": "i1"})
        saves_conjunto.fixar(self.pc, PASTA, ident, fixada=False)
        self.assertFalse(any(p["fixada"] for p in saves_conjunto.listar(self.pc, PASTA)))


class TestLados(unittest.TestCase):
    def test_casos_compartilhados_com_o_android(self):
        for caso in json.loads((Path(__file__).parent / "fixtures" / "saves_lados_casos.json").read_text()):
            with self.subTest(caso["nome"]):
                self.assertEqual(saves_conjunto.lados(caso["itens"]), caso["lados"])
                self.assertEqual([i["path"] for i in cloud_saves.segurar(caso["itens"])], caso["andam"])


class TestConflito(ComPasta):
    def grava_pc(self, **arquivos):
        for nome, texto in arquivos.items():
            (self.raiz / PASTA / nome).write_text(texto)

    def conflito(self):
        """O celular mudou DATA, SFO e PIC; o PC mudou DATA e SFO: PIC sozinho poderia ser baixado."""
        self.rodada(DATA="d1", SFO="s1", PIC="p1", ICON="i")
        for nome, texto in {"DATA": "dc", "SFO": "sc", "PIC": "pc"}.items():
            (self.outra / PASTA / nome).write_text(texto)
        self.cel.apply()
        self.grava_pc(DATA="dp", SFO="sp")

    def lados(self):
        return saves_conjunto.lados(saves_conjunto.com_datas(self.pc, self.pc.plan(True)))

    def em_dia(self):
        for motor in (self.pc, self.cel, self.pc):
            self.assertTrue(all(r["ok"] for r in motor.apply()))
        self.assertEqual([i["action"] for m in (self.pc, self.cel) for i in m.plan()], [])
        self.assertEqual(self.em_uso(), {p.name: p.read_text() for p in sorted((self.outra / PASTA).iterdir())})

    def test_sincronizar_nao_mistura_a_pasta_em_conflito(self):
        self.conflito()
        resultado = self.pc.apply()
        self.assertEqual({r["path"].rsplit("/", 1)[-1] for r in resultado}, {"DATA", "SFO"})
        self.assertEqual(self.em_uso()["PIC"], "p1")

    def test_manter_a_deste_aparelho(self):
        self.conflito()
        saves_conjunto.resolver(self.pc, PASTA, "local")
        self.em_dia()
        self.assertEqual(self.em_uso(), {"DATA": "dp", "ICON": "i", "PIC": "p1", "SFO": "sp"})

    def test_usar_a_do_outro_guarda_a_daqui(self):
        self.conflito()
        lados = self.lados()
        self.assertEqual([x["devices"] for x in lados], [["android-1"]])
        saves_conjunto.resolver(self.pc, PASTA, "remote", lados[0]["versoes"])
        self.em_dia()
        self.assertEqual(self.em_uso(), {"DATA": "dc", "ICON": "i", "PIC": "pc", "SFO": "sc"})
        saves_conjunto.restaurar(self.pc, PASTA, saves_conjunto.listar(self.pc, PASTA)[0]["id"])
        self.assertEqual(self.em_uso(), {"DATA": "dp", "ICON": "i", "PIC": "p1", "SFO": "sp"})

    def test_duas_versoes_na_nuvem(self):
        for lado in ("local", "remote"):
            with self.subTest(lado):
                self.setUp()
                self.rodada(DATA="d1", SFO="s1")
                (self.outra / PASTA / "DATA").write_text("dc")
                (self.outra / PASTA / "SFO").write_text("sc")
                self.grava_pc(DATA="dp", SFO="sp")
                planos = self.pc.plan(), self.cel.plan()  # os dois comparam antes de qualquer um enviar
                self.pc.apply(planos[0])
                self.cel.apply(planos[1])
                versoes = next((x["versoes"] for x in self.lados() if x["devices"] == ["android-1"]), None)
                saves_conjunto.resolver(self.pc, PASTA, lado, versoes if lado == "remote" else None)
                self.em_dia()
                self.assertEqual(self.em_uso()["DATA"], "dp" if lado == "local" else "dc")

    def test_duas_versoes_de_um_arquivo_so(self):
        for lado in ("local", "remote"):
            with self.subTest(lado):
                self.setUp()
                for raiz, texto in ((self.outra, "c"), (self.raiz, "p")):
                    raiz.mkdir(parents=True)
                    (raiz / "J.srm").write_text(texto)
                planos = self.pc.plan(), self.cel.plan()
                self.pc.apply(planos[0])
                self.cel.apply(planos[1])
                sha = cloud_saves.sha256_bytes(b"c") if lado == "remote" else None
                self.assertTrue(self.pc.resolve("J.srm", lado, sha)["ok"])
                self.cel.apply()
                self.assertEqual(self.pc.plan() + self.cel.plan(), [])
                self.assertEqual((self.outra / "J.srm").read_text(), "p" if lado == "local" else "c")

    def test_queda_de_rede_nao_muda_nada(self):
        self.conflito()
        versoes, antes, ler = self.lados()[0]["versoes"], self.em_uso(), self.pc.storage.get
        sfo = versoes[PASTA + "/SFO"]

        def cai(caminho):
            if caminho.endswith(sfo):
                raise OSError("sem rede")
            return ler(caminho)

        with patch.object(self.pc.storage, "get", cai), self.assertRaises(OSError):
            saves_conjunto.resolver(self.pc, PASTA, "remote", versoes)
        self.assertEqual(self.em_uso(), antes)
        self.assertEqual(self.lados()[0]["versoes"], versoes)

    def test_apagado_no_outro_aparelho(self):
        self.rodada(DATA="d1", SFO="s1")
        for item in self.cel.plan(True):
            self.cel.forget(item["path"], item["local"], list(item["heads"]))
        self.grava_pc(DATA="dp", SFO="sp")
        saves_conjunto.resolver(self.pc, PASTA, "remote", self.lados()[0]["versoes"])
        self.assertEqual(self.em_uso(), {})
        self.assertEqual(self.pc.plan(), [])

    def test_recusas(self):
        self.rodada(DATA="d1")
        with self.assertRaises(ValueError):
            saves_conjunto.resolver(self.pc, PASTA, "local")  # não há conflito
        self.conflito()
        for escolha, versoes in (("remote", {PASTA + "/DATA": "0" * 64}), ("remote", None), ("os-dois", None)):
            with self.assertRaises(ValueError):
                saves_conjunto.resolver(self.pc, PASTA, escolha, versoes)
        with self.assertRaises(ValueError):
            saves_conjunto.resolver(self.pc, "saves/SFC", "local")

    def test_painel_diz_os_lados(self):
        self.conflito()
        with patch.object(cloud_sync, "planos", return_value=([self.pc], [self.pc.plan(True)])):
            jogo = saves_painel.painel({})["jogos"][0]
        self.assertEqual([x["aparelhos"] for x in jogo["conflitos"][PASTA]], [["Celular"]])


class TestRotas(BaseAPI):
    def test_conflito_por_http(self):
        corpo = {"pasta": PASTA, "group": "saves", "choice": "remote", "versoes": {"a": "b"}}
        with (
            patch.object(cloud_sync, "enabled", return_value=True),
            patch.object(cloud_sync, "resolve_pasta", return_value={"ok": True}) as r,
        ):
            self.assertEqual(self.pedir("/api/cloud/saves/resolve", corpo)[0], 200)
        self.assertEqual(r.call_args.args[1:], (PASTA, "remote", {"a": "b"}))

    def test_por_http(self):
        with tempfile.TemporaryDirectory() as tmp:
            motor = cloud_saves.CloudSaves(object(), "pc", tmp)
            for rel, texto in {f"{PASTA}/A": "novo", f".pyretro-history/{PASTA}/A/5.previous": "velho"}.items():
                alvo = Path(tmp) / rel
                alvo.parent.mkdir(parents=True, exist_ok=True)
                alvo.write_text(texto)
            corpo = {"pasta": PASTA, "group": "saves", "id": "5"}
            with patch.object(cloud_sync, "motor_local", return_value=motor):
                versoes = self.pedir(f"/api/saves/versoes?pasta={PASTA}")[1]["versoes"]
                self.assertEqual([(v["id"], v["size"]) for v in versoes], [("5", 5)])
                with patch.object(srv.PLAY_SESSIONS, "status", return_value={"status": "running"}):
                    self.assertEqual(self.pedir("/api/saves/restaurar", corpo)[0], 409)
                self.assertEqual(self.pedir("/api/saves/fixar", corpo), (200, {"ok": True, "id": "5"}))
                self.assertEqual(self.pedir("/api/saves/restaurar", corpo)[0], 200)
                self.assertEqual((Path(tmp) / PASTA / "A").read_text(), "velho")
                self.assertEqual(self.pedir("/api/saves/restaurar", {**corpo, "id": "9"})[0], 404)
                self.assertEqual(self.pedir("/api/saves/versoes?pasta=saves/SFC")[0], 400)


if __name__ == "__main__":
    unittest.main()
