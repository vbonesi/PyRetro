"""`heavy-roms --send` e `--download` copiavam na hora, sem `--apply`, contra o princípio de que todo comando só simula
por padrão (revisão do PR #3, 22/12/2026: decisão do Victor de exigir `--apply`)."""

import argparse
import contextlib
import io
import unittest
from unittest import mock

import isolamento  # noqa: F401 - HOME temporário antes de importar o projeto
import retrosync

CFG = {"pc": {"roms_root": "/tmp/roms"}, "android": {"jogos_root": "/sdcard/Jogos"}}
ITEM = {"name": "Jogo.iso", "size": 10, "is_dir": False}


class HeavyRomsApply(unittest.TestCase):
    def setUp(self):
        hm = retrosync.heavy_mod
        for alvo in (
            mock.patch.object(retrosync, "load_config", return_value=CFG),
            mock.patch.object(hm, "load_heavy_systems", return_value={"PS2": {"exts": ["iso"]}}),
            mock.patch.object(hm, "list_local", return_value=[ITEM]),
            mock.patch.object(hm, "list_drive_items", return_value=[ITEM]),
            mock.patch.object(hm, "list_remote_names", return_value=set()),
            mock.patch.object(retrosync.adb_mod, "ensure_connected", return_value="serial"),
        ):
            alvo.start()
            self.addCleanup(alvo.stop)
        self.send = mock.patch.object(hm, "send_to_phone", return_value=(True, "ok")).start()
        self.download = mock.patch.object(hm, "download_from_drive", return_value=(True, "ok")).start()
        self.addCleanup(mock.patch.stopall)

    def rodar(self, **args):
        base = {"system": "PS2", "send": None, "download": None, "overwrite": False, "apply": False}
        base.update(args)
        with contextlib.redirect_stdout(io.StringIO()) as saida:
            retrosync.cmd_heavy_roms(argparse.Namespace(**base))
        return saida.getvalue()

    def test_send_sem_apply_so_simula(self):
        self.assertIn("simulação", self.rodar(send="Jogo.iso"))
        self.send.assert_not_called()

    def test_send_sem_celular_so_o_apply_falha(self):
        retrosync.adb_mod.ensure_connected.side_effect = retrosync.adb_mod.AdbError("sem celular")
        self.assertIn("simulação", self.rodar(send="Jogo.iso"))
        with self.assertRaises(SystemExit):
            self.rodar(send="Jogo.iso", apply=True)
        self.send.assert_not_called()

    def test_download_sem_apply_so_simula(self):
        self.assertIn("simulação", self.rodar(download="Jogo.iso"))
        self.download.assert_not_called()

    def test_com_apply_envia_e_baixa(self):
        self.rodar(send="Jogo.iso", apply=True)
        self.send.assert_called_once()
        self.rodar(download="Jogo.iso", apply=True)
        self.download.assert_called_once()

    def test_parser_aceita_apply(self):
        argv = ["retrosync", "heavy-roms", "PS2", "--send", "Jogo.iso", "--apply"]
        trava = mock.MagicMock()
        with (
            mock.patch.object(retrosync, "_dispatch") as dispatch,
            mock.patch("sys.argv", argv),
            mock.patch.object(retrosync.file_lock_mod, "exclusive", trava),
        ):
            retrosync.main()
        self.assertTrue(dispatch.call_args.args[0].apply)


if __name__ == "__main__":
    unittest.main()
