"""Revisão r3, B2: a resposta da Sony vai para o log, nunca inteira para a tela."""
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

import isolamento  # noqa: F401
sys.path.insert(0, str(Path(__file__).parent.parent))
from core.biblioteca import fontes_loja


class TestPsnErro(unittest.TestCase):
    def test_sem_access_token_mostra_so_as_chaves(self):
        conn = mock.MagicMock()
        conn.getresponse.return_value.getheader.return_value = "com.scee.psxandroid.scecompcall://redirect?code=abc"
        resposta = io.BytesIO(json.dumps({"error": "x", "segredo": "valor-da-conta"}).encode())
        with mock.patch.object(fontes_loja.http.client, "HTTPSConnection", return_value=conn), \
                mock.patch.object(fontes_loja.urllib.request, "urlopen", return_value=mock.MagicMock(
                    __enter__=lambda s: resposta, __exit__=lambda *a: False)), \
                self.assertLogs("pyretro", "WARNING") as log, self.assertRaises(RuntimeError) as erro:
            fontes_loja._psn_access_token("npsso")
        self.assertNotIn("valor-da-conta", str(erro.exception))
        self.assertIn("error, segredo", str(erro.exception))
        self.assertIn("valor-da-conta", "\n".join(log.output))


if __name__ == "__main__":
    unittest.main()
