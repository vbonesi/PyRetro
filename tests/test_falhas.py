import logging
import queue
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import falhas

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
