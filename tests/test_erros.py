"""Mensagem de erro para a tela (2.4 da auditoria): do projeto vai limpa, inesperada vira genérica e vai ao log."""
import json
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

import isolamento  # noqa: F401
sys.path.insert(0, str(Path(__file__).parent.parent))
from core import erros
from core.adb import AdbError
from core.cloud import NotFound


class TestParaTela(unittest.TestCase):
    def test_tira_o_nome_do_remoto_do_rclone(self):
        """Revisão r3, B3: "drive:Jogos/…" vira "Jogos/…"; "rom:FC", hora e "Erro: …" ficam."""
        self.assertEqual(erros.para_tela(ValueError("falha ao mover drive:Jogos/ROMs/x.sfc: Failed to copy")),
                         "falha ao mover Jogos/ROMs/x.sfc: Failed to copy")
        for texto in ("fonte rom:FC sem arquivo", "às 10:30 deu Erro: nada", "veja https://x.com/a"):
            self.assertEqual(erros.para_tela(ValueError(texto)), texto)

    def test_value_error_do_projeto_passa(self):
        self.assertEqual(erros.para_tela(ValueError("nome inválido"), "renomear"), "nome inválido")

    def test_lookup_error_sem_aspas(self):
        self.assertEqual(erros.para_tela(LookupError("cópia não encontrada")), "cópia não encontrada")

    def test_oserror_do_sistema_vira_generica_e_vai_ao_log(self):
        e = FileNotFoundError(2, "No such file or directory", str(Path.home() / "Drive/x.json"))
        with self.assertLogs("pyretro.erros", "WARNING") as log:
            msg = erros.para_tela(e, "ler o arquivo")
        self.assertEqual(msg, "Falhou ao ler o arquivo; detalhes no log.")
        self.assertIn("Drive/x.json", "\n".join(log.output))

    def test_keyerror_typeerror_e_rede_viram_genericas(self):
        for e in (KeyError("pc"), TypeError("x"), urllib.error.URLError("dns"), TimeoutError("timed out"),
                  json.JSONDecodeError("Expecting value", "", 0)):
            with self.assertLogs("pyretro.erros", "WARNING"):
                self.assertEqual(erros.para_tela(e, "sincronizar"), "Falhou ao sincronizar; detalhes no log.", e)

    def test_stderr_do_rclone_primeira_linha_util_sem_casa(self):
        stderr = (f"2026/12/11 10:00:00 NOTICE: Config file \"{Path.home()}/.config/rclone/rclone.conf\" not found\n"
                  f"2026/12/11 10:00:01 ERROR : Jogos/ROMs/x.iso: Failed to copy: googleapi: Error 404\n"
                  f"2026/12/11 10:00:01 Failed to copy with 1 errors\n")
        msg = erros.para_tela(OSError(stderr), "baixar a ROM")
        self.assertEqual(msg, "Jogos/ROMs/x.iso: Failed to copy: googleapi: Error 404")
        self.assertEqual(erros.para_tela(NotFound(stderr)), msg)  # NotFound do core/cloud é OSError sem errno

    def test_rclone_dentro_de_value_error_do_projeto(self):
        msg = erros.para_tela(ValueError("rclone falhou: 2026/12/11 10:00:00 CRITICAL: Failed to create file system"))
        self.assertEqual(msg, "rclone falhou: 2026/12/11 10:00:00 CRITICAL: Failed to create file system")
        msg = erros.para_tela(ValueError("2026/12/11 10:00:00 CRITICAL: Failed to create file system\noutra"))
        self.assertEqual(msg, "Failed to create file system")

    def test_caminho_de_usuario_some_da_mensagem_do_projeto(self):
        msg = erros.para_tela(OSError(f"falha ao mover {Path.home()}/Jogos/a.srm: sem espaço"))
        self.assertEqual(msg, "falha ao mover ~/Jogos/a.srm: sem espaço")
        self.assertEqual(erros.para_tela(ValueError("arquivo /home/outra/x")), "arquivo ~/x")

    def test_excecoes_exibiveis_do_projeto(self):
        self.assertEqual(erros.para_tela(AdbError("celular desconectado")), "celular desconectado")

    def test_mensagem_longa_e_cortada(self):
        self.assertEqual(len(erros.para_tela(ValueError("x" * 1000))), erros.MAX_CHARS)


class TestRota(unittest.TestCase):
    def test_rota_nao_devolve_oserror_cru(self):
        sys.path.insert(0, str(Path(__file__).parent.parent / "gui"))
        import test_api
        caso = type("Caso", (test_api.BaseAPI,), {"runTest": lambda self: None})
        caso.setUpClass()
        try:
            t = caso()
            cru = PermissionError(13, "Permission denied", str(Path.home() / ".local/bin/app"))
            with mock.patch("core.tv_apps.launch", side_effect=cru), self.assertLogs("pyretro.erros", "WARNING"):
                status, corpo = t.pedir("/api/tv/apps/launch", {"id": "x"})
            self.assertEqual(status, 400)
            self.assertEqual(corpo, {"error": "Falhou ao abrir o app; detalhes no log."})
            with mock.patch("core.tv_apps.launch", side_effect=ValueError("app desconhecido")):
                self.assertEqual(t.pedir("/api/tv/apps/launch", {"id": "x"}), (400, {"error": "app desconhecido"}))
        finally:
            caso.tearDownClass()


if __name__ == "__main__":
    unittest.main()
