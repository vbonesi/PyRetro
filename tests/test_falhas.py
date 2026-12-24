import json
import logging
import queue
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import cloud, falhas

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gui"))
import server  # noqa: E402


class ComRegistro(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pasta = Path(tmp.name) / "Logs"
        handler = falhas.instalar(self.pasta)
        self.addCleanup(handler.close)
        self.addCleanup(logging.getLogger("pyretro").removeHandler, handler)


class TestFalhas(ComRegistro):
    def test_uma_linha_por_falha_sem_pasta_do_usuario_e_a_mais_nova_primeiro(self):
        log = logging.getLogger("pyretro.teste")
        log.info("não entra")
        log.warning("primeira\nquebrada")
        try:
            raise OSError(2, "sumiu", str(Path.home() / "x"))
        except OSError:
            log.warning("segunda", exc_info=True)
        linhas = falhas.ultimas(self.pasta)
        self.assertEqual(len(linhas), 2)
        self.assertIn("segunda · FileNotFoundError", linhas[0])
        self.assertNotIn(str(Path.home()), linhas[0])
        self.assertTrue(linhas[1].endswith("primeira quebrada"))

    def test_sem_arquivo_devolve_vazio_e_respeita_o_limite(self):
        self.assertEqual(falhas.ultimas(self.pasta / "nada"), [])
        for i in range(5):
            logging.getLogger("pyretro").warning("f%d", i)
        self.assertEqual([x.split(" · ")[-1] for x in falhas.ultimas(self.pasta, 2)], ["f4", "f3"])

    def test_erro_de_tarefa_entra_uma_vez_e_sucesso_nao(self):
        q = queue.Queue()
        server._emit_job(q, {"type": "error", "message": "sem espaço"})
        server._emit_job(q, {"type": "error", "message": "Falhou ao baixar a ROM; detalhes no log."})
        server._emit_job(q, {"type": "system_done", "result": {"ok": False, "message": "rclone parou"}})
        server._emit_job(q, {"type": "system_done", "result": {"ok": True, "message": "ok"}})
        self.assertEqual([x.split(" · ")[-1] for x in falhas.ultimas(self.pasta)], ["tarefa: rclone parou", "tarefa: sem espaço"])


class TestNuvem(ComRegistro):
    def test_publica_so_o_que_mudou_e_nada_enquanto_nao_houver_falha(self):
        nuvem = cloud.MemoryStorage()
        self.assertFalse(falhas.publicar(nuvem, self.pasta, "pc"))
        self.assertEqual(nuvem.list(), [])
        logging.getLogger("pyretro.teste").warning("caiu")
        self.assertTrue(falhas.publicar(nuvem, self.pasta, "pc"))
        self.assertFalse(falhas.publicar(nuvem, self.pasta, "pc"))
        dados = json.loads(nuvem.get("falhas/pc.json"))
        self.assertEqual((dados["versao"], dados["nome"], len(dados["falhas"])), (1, "PC", 1))
        self.assertTrue(dados["falhas"][0].endswith("caiu"))

    def test_envio_que_falha_e_tentado_de_novo(self):
        nuvem = cloud.MemoryStorage()
        logging.getLogger("pyretro.teste").warning("caiu")
        with patch.object(nuvem, "put", side_effect=OSError("sem rede")), self.assertRaises(OSError):
            falhas.publicar(nuvem, self.pasta, "pc")
        self.assertTrue(falhas.publicar(nuvem, self.pasta, "pc"))

    def test_dos_outros_ignora_o_proprio_e_o_que_nao_entende(self):
        nuvem = cloud.MemoryStorage()
        celular = {"versao": 1, "nome": "Celular X", "falhas": ["b", "a"]}
        for nome, texto in {
            "pc": json.dumps({**celular, "nome": "PC"}),
            "android-1": json.dumps(celular),
            "novo": json.dumps({**celular, "versao": 2}),
            "quebrado": "{",
            "lista": "[]",
        }.items():
            nuvem.put(f"falhas/{nome}.json", texto.encode())
        self.assertEqual(falhas.dos_outros(nuvem, "pc"), [{"nome": "Celular X", "falhas": ["b", "a"]}])

    def test_servidor_publica_so_no_servico_e_sem_rede_nao_vira_falha_nova(self):
        nuvem = cloud.MemoryStorage()
        logging.getLogger("pyretro.teste").warning("caiu")
        with patch.object(server, "pasta_de_logs", return_value=self.pasta), \
                patch.object(server, "load_config", return_value={"cloud": {"remote": "x", "device": "sala"}}), \
                patch.object(server.cloud_sync_mod, "storage", return_value=nuvem):
            self.assertFalse(server.publicar_falhas())
            with patch.object(server, "SAUDE_AUTOMATICA", True):
                with patch.object(nuvem, "put", side_effect=OSError("sem rede")):
                    self.assertFalse(server.publicar_falhas())
                self.assertEqual(len(falhas.ultimas(self.pasta)), 1)
                self.assertTrue(server.publicar_falhas())
        self.assertEqual([x["path"] for x in nuvem.list()], ["falhas/sala.json"])


class TestEnvioDosSaves(ComRegistro):
    def enviar(self, respostas, status="finished"):
        esperas = []
        with patch.object(server.cloud_sync_mod, "sync", side_effect=respostas) as sync, \
                patch.object(server.PLAY_SESSIONS, "status", return_value={"status": status}):
            ok = server._enviar_saves({}, dormir=esperas.append)
        return ok, sync.call_count, esperas

    def test_tenta_de_novo_ate_enviar_e_registra_a_falha(self):
        ok, vezes, esperas = self.enviar([OSError("sem rede"), {"errors": [1]}, {"errors": []}])
        self.assertEqual((ok, vezes, esperas), (True, 3, [0, 30, 120]))
        self.assertIn("envio dos saves falhou", falhas.ultimas(self.pasta)[0])

    def test_desiste_depois_da_ultima_e_para_com_outro_jogo_aberto(self):
        self.assertEqual(self.enviar([{"errors": [1]}] * 4)[:2], (False, 4))
        self.assertEqual(self.enviar([{"errors": [1]}] * 4, status="running")[:2], (False, 1))


if __name__ == "__main__":
    unittest.main()
