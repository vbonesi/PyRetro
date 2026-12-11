"""Rotas do servidor (gui/rotas): a trava fica declarada na própria rota (4.1 da auditoria de 10/12/2026)."""
import inspect
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import isolamento  # noqa: F401 - HOME, config e caches de teste (antes de core/server)

sys.path.insert(0, str(Path(__file__).parent.parent / "gui"))
import server  # noqa: E402,F401 - liga as rotas
import rotas  # noqa: E402


def todas():
    for (metodo, caminho), lista in rotas._exatas.items():
        for r in lista:
            yield metodo, "/".join(caminho), r
    for metodo, caminho, _n, r in rotas._prefixos:
        yield metodo, "/".join(caminho) + "/*", r


class TestTravas(unittest.TestCase):
    def test_quem_grava_declara_a_trava(self):
        faltando = []
        for metodo, caminho, r in todas():
            fonte = inspect.getsource(r.fn)
            if "save_library(" in fonte and "biblioteca" not in r.travas and "_library_transaction" not in fonte:
                faltando.append(f"{metodo} {caminho}: grava a Biblioteca sem trava")
            if "save_registry(" in fonte and "registry" not in r.travas and "_registry_transaction" not in fonte:
                faltando.append(f"{metodo} {caminho}: grava o registry sem trava")
        self.assertEqual(faltando, [])

    def test_travas_em_ordem_fixa(self):
        for _m, _c, r in todas():
            self.assertEqual(list(r.travas), [t for t in rotas.TRAVAS if t in r.travas])

    def test_trava_desconhecida_recusa(self):
        with self.assertRaises(ValueError):
            rotas.rota("POST", "/api/x", travas=("biblioteka",))

    def test_exata_antes_do_prefixo(self):
        self.assertEqual(rotas.achar("POST", ["api", "onde-roda", "faltam-txt"]).travas, ())
        self.assertEqual(rotas.achar("POST", ["api", "onde-roda", "juntar"]).travas, ("biblioteca",))
        self.assertIsNone(rotas.achar("POST", ["api", "onde-roda", "a", "b"]))


if __name__ == "__main__":
    unittest.main()
