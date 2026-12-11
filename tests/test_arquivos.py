"""Gravação atômica (core/arquivos.py, 1.6/4.6)."""
import os
import stat
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import isolamento  # noqa: F401

from core import arquivos


class TestGravarAtomico(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(tempfile.mkdtemp())

    def tearDown(self):
        import shutil
        shutil.rmtree(self.pasta, ignore_errors=True)

    def test_grava_sem_deixar_temporario_e_mantem_permissao(self):
        alvo = self.pasta / "sub" / "a.json"
        arquivos.gravar_atomico(alvo, "{}")
        self.assertEqual(alvo.read_text(), "{}")
        self.assertEqual(stat.S_IMODE(alvo.stat().st_mode), 0o644)
        os.chmod(alvo, 0o600)
        arquivos.gravar_atomico(alvo, b"[1]")
        self.assertEqual((alvo.read_bytes(), stat.S_IMODE(alvo.stat().st_mode)), (b"[1]", 0o600))
        self.assertEqual([p.name for p in alvo.parent.iterdir()], ["a.json"])

    def test_gravacoes_simultaneas_nao_disputam_o_temporario(self):
        alvo = self.pasta / "b.json"
        erros = []

        def gravar(i):
            try:
                for _ in range(20):
                    arquivos.gravar_atomico(alvo, str(i) * 1000)
            except Exception as e:  # noqa: BLE001
                erros.append(e)
        ts = [threading.Thread(target=gravar, args=(i,)) for i in range(4)]
        [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(erros, [])
        self.assertEqual(len(set(alvo.read_text())), 1)


if __name__ == "__main__":
    unittest.main()
