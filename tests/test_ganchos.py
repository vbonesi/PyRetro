"""T1: importar o servidor não liga o diário nem a nuvem; só o main() (registrar_ganchos)."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import isolamento  # noqa: E402,F401
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gui"))
import server as srv  # noqa: E402
from core import library as lm  # noqa: E402


class TestGanchos(unittest.TestCase):
    def test_importar_o_servidor_nao_registra_ganchos(self):
        nossos = [h for h in lm.AFTER_SAVE + lm.AFTER_SAVE_DIFF if getattr(h, "__module__", "") == "server"]
        self.assertEqual(nossos, [])

    def test_registrar_ganchos_uma_vez_e_so_para_a_biblioteca_real(self):
        with mock.patch.object(lm, "AFTER_SAVE", []), mock.patch.object(lm, "AFTER_SAVE_DIFF", []), \
                mock.patch.object(srv, "_is_real_library", side_effect=lambda p: p == "real"), \
                mock.patch.object(srv, "load_config", return_value={}), \
                mock.patch.object(srv.cloud_sync_mod, "schedule_library_snapshot") as agendar, \
                mock.patch.object(srv.cloud_sync_mod, "record_library_change") as anotar:
            srv.registrar_ganchos()
            srv.registrar_ganchos()
            self.assertEqual((len(lm.AFTER_SAVE), len(lm.AFTER_SAVE_DIFF)), (1, 1))
            for caminho in ("outra", "real"):
                lm.AFTER_SAVE[0](caminho)
                lm.AFTER_SAVE_DIFF[0](caminho, {}, {})
            self.assertEqual((agendar.call_count, anotar.call_count), (1, 1))


if __name__ == "__main__":
    unittest.main()
