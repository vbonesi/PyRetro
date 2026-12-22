"""Mais › Saves (B2 e RM2 do 1.1): versões fixadas, restauração e painel por jogo. Tudo em pastas temporárias."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import isolamento  # noqa: F401 - HOME, config e caches de teste (antes de core/server)

from core import cloud, cloud_saves, cloud_sync, saves_painel
from tests.test_api import BaseAPI, srv


def grava(raiz, rel, dados):
    alvo = Path(raiz) / rel
    alvo.parent.mkdir(parents=True, exist_ok=True)
    alvo.write_bytes(dados)


class TestVersoes(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz, self.outra = Path(tmp.name) / "pc", Path(tmp.name) / "cel"
        self.nuvem = cloud.MemoryStorage()
        self.pc = cloud_saves.CloudSaves(self.nuvem, "pc", self.raiz)
        self.cel = cloud_saves.CloudSaves(self.nuvem, "android-1", self.outra)

    def rodada(self, dados):
        """O celular grava, envia, e o PC baixa: a versão que estava no PC vai para o histórico."""
        grava(self.outra, "J.srm", dados)
        self.cel.apply()
        self.pc.apply()

    def conteudo(self, versao):
        return self.pc._versao("J.srm", versao["id"]).read_bytes()

    def test_fixada_nao_conta_nas_dez_nem_e_podada(self):
        self.rodada(b"v0")
        self.rodada(b"v1")
        self.pc.fixar("J.srm", self.pc.versoes("J.srm")[0]["id"])
        for n in range(2, 15):
            self.rodada(b"v%d" % n)
        versoes = self.pc.versoes("J.srm")
        self.assertEqual([self.conteudo(v) for v in versoes if v["fixada"]], [b"v0"])
        self.assertEqual([self.conteudo(v) for v in versoes if not v["fixada"]], [b"v%d" % n for n in range(13, 3, -1)])

    def test_solta_volta_a_contar(self):
        self.rodada(b"v0")
        self.rodada(b"v1")
        ident = self.pc.versoes("J.srm")[0]["id"]
        self.pc.fixar("J.srm", ident)
        self.pc.fixar("J.srm", ident, fixada=False)
        for n in range(2, 13):
            self.rodada(b"v%d" % n)
        self.assertNotIn(b"v0", [self.conteudo(v) for v in self.pc.versoes("J.srm")])

    def test_fixar_o_atual_guarda_copia_sem_duplicar_nem_enviar(self):
        self.rodada(b"v0")
        ident = self.pc.fixar("J.srm")
        self.assertEqual(self.pc.fixar("J.srm"), ident)
        self.assertEqual((self.raiz / "J.srm").read_bytes(), b"v0")
        self.assertEqual(len(self.pc.versoes("J.srm")), 1)
        self.assertEqual(self.pc.plan(), [])

    def test_restaurar_a_mais_antiga_com_historico_cheio_e_enviar(self):
        for n in range(11):
            self.rodada(b"v%d" % n)
        antiga = self.pc.versoes("J.srm")[-1]
        self.assertEqual(self.conteudo(antiga), b"v0")
        self.pc.restaurar("J.srm", antiga["id"])
        self.assertEqual((self.raiz / "J.srm").read_bytes(), b"v0")
        self.assertEqual(self.conteudo(self.pc.versoes("J.srm")[0]), b"v10")  # o que estava em uso
        self.assertEqual([i["action"] for i in self.pc.plan()], ["push"])
        self.pc.apply()
        self.cel.apply()
        self.assertEqual((self.outra / "J.srm").read_bytes(), b"v0")

    def test_restaurar_com_a_nuvem_mudada_vira_conflito(self):
        self.rodada(b"v0")
        self.rodada(b"v1")
        grava(self.outra, "J.srm", b"novo")
        self.cel.apply()
        self.pc.restaurar("J.srm", self.pc.versoes("J.srm")[0]["id"])
        self.assertEqual([i["action"] for i in self.pc.plan()], ["conflict"])

    def test_recusas(self):
        self.rodada(b"v0")
        ident = self.pc.fixar("J.srm")
        with self.assertRaises(ValueError):
            self.pc.restaurar("J.srm", ident)  # já é a em uso
        with self.assertRaises(LookupError):
            self.pc.restaurar("J.srm", "123")
        for rel, versao in (("../fora", ident), ("J.srm", "../../J"), ("J.srm", None), (None, ident)):
            with self.subTest(rel=rel, versao=versao), self.assertRaises(ValueError):
                self.pc.restaurar(rel, versao)
        fora = self.raiz.parent / "fora.srm"
        fora.write_bytes(b"x")
        (self.raiz / "L.srm").symlink_to(fora)
        with self.assertRaises(ValueError):
            self.pc.fixar("L.srm")


class TestPainel(unittest.TestCase):
    def test_dono_do_arquivo(self):
        indice = {"PSP": {"ULUS-12345": "Jogo PSP"}, "PS2": {}}
        with patch.object(saves_painel.serials, "cached_index", return_value=indice):
            dono = {
                p: (d["code"], d["nome"])
                for p in (
                    "saves/SFC/Dr. Mario.srm",
                    "states/SFC/Dr. Mario.state.auto",
                    "states/SFC/Dr. Mario.state1.png",
                    "saves/ARCADE/fbneo/kof97.fs",
                    "saves/Solto.srm",
                    "PPSSPP/SAVEDATA/ULUS12345DATA/A.BIN",
                    "PS2/sstates/SLPM-66374 (861A).00.p2s",
                    "PS2/memcards/Mcd001.ps2",
                    "saves/Backup/X.srm",
                    "Dolphin/Wii/title/a/b.bin",
                )
                for d in [saves_painel.jogo_de(p)]
            }
        self.assertEqual(
            list(dono.values()),
            [("SFC", "Dr. Mario")] * 3
            + [
                ("ARCADE", "kof97"),
                ("?", "Solto"),
                ("PSP", "Jogo PSP"),
                ("PS2", "SLPM-66374"),
                ("PS2", "Memory card Mcd001"),
                ("", "saves · Backup"),
                ("", "Dolphin · Wii"),
            ],
        )

    def test_junta_save_e_estado_com_o_pior_na_frente(self):
        with tempfile.TemporaryDirectory() as tmp:
            pc, cel, nuvem = Path(tmp) / "pc", Path(tmp) / "cel", cloud.MemoryStorage()
            cfg = {"cloud": {"remote": "x", "device": "pc", "saves_dir": str(pc)}}
            grava(pc, "saves/SFC/A.srm", b"1")
            grava(pc, "states/SFC/A.state", b"e")
            grava(pc, "saves/SFC/B.srm", b"b")
            cloud_sync.sync(cfg, nuvem)
            celular = cloud_saves.CloudSaves(nuvem, "android-9", cel, group="saves")
            celular.apply()
            grava(cel, "saves/SFC/A.srm", b"22")
            grava(cel, "saves/GBA/C.srm", b"c")
            celular.apply()
            grava(pc, "saves/SFC/A.srm", b"333")
            d = saves_painel.painel(cfg, nuvem)
            self.assertEqual(
                [(j["nome"], j["situacao"], len(j["arquivos"])) for j in d["jogos"]],
                [("A", "conflict", 2), ("C", "pull", 1), ("B", "same", 1)],
            )
            a = d["jogos"][0]["arquivos"][0]
            self.assertEqual(
                (a["path"], a["local"]["size"], a["nuvem"][0]["aparelhos"]), ("saves/SFC/A.srm", 3, ["Celular"])
            )
            self.assertEqual(
                [(e["aparelho"], e["atual"]) for e in a["envios"]], [("Celular", True), ("Este PC", False)]
            )
            fora = saves_painel.painel(cfg, nuvem=False)
            self.assertEqual({j["nome"]: j["situacao"] for j in fora["jogos"]}, {"A": "local", "B": "local"})


class TestRotas(BaseAPI):
    def test_nuvem_fora_do_ar_ainda_mostra_o_pc(self):
        vazio = {"jogos": [], "outros": [], "contagem": {}, "unreadable": []}
        with (
            patch.object(cloud_sync, "enabled", return_value=True),
            patch.object(saves_painel, "painel", side_effect=[OSError("sem rede"), vazio]) as p,
        ):
            status, d = self.pedir("/api/saves/painel")
        self.assertEqual((status, d["enabled"], bool(d["erro"])), (200, True, True))
        self.assertEqual(p.call_args.kwargs, {"nuvem": False})

    def test_fixar_e_restaurar_por_http_e_recusa_com_jogo_aberto(self):
        with tempfile.TemporaryDirectory() as tmp:
            motor = cloud_saves.CloudSaves(object(), "pc", tmp)
            grava(tmp, "J.srm", b"novo")
            grava(tmp, ".pyretro-history/J.srm/5.previous", b"velho")
            corpo = {"path": "J.srm", "group": "saves", "id": "5"}
            with patch.object(cloud_sync, "motor_local", return_value=motor):
                with patch.object(srv.PLAY_SESSIONS, "status", return_value={"status": "running"}):
                    self.assertEqual(self.pedir("/api/saves/restaurar", corpo)[0], 409)
                self.assertEqual((Path(tmp) / "J.srm").read_bytes(), b"novo")
                self.assertEqual(self.pedir("/api/saves/fixar", corpo), (200, {"ok": True, "id": "5"}))
                self.assertEqual(self.pedir("/api/saves/restaurar", corpo)[0], 200)
                self.assertEqual((Path(tmp) / "J.srm").read_bytes(), b"velho")
                versoes = self.pedir("/api/saves/versoes?path=J.srm")[1]["versoes"]
                self.assertEqual([v["fixada"] for v in versoes], [False, True])
                self.assertEqual(self.pedir("/api/saves/restaurar", {**corpo, "id": "9"})[0], 404)

    def test_versoes_recusa_caminho_de_fora(self):
        self.assertEqual(self.pedir("/api/saves/versoes?group=saves&path=../x")[0], 400)
        self.assertEqual(self.pedir("/api/saves/versoes?group=outro&path=x")[0], 400)


if __name__ == "__main__":
    unittest.main()
