"""4.5: uma tabela só de texto de plataforma → código (core/plataformas.py)."""
import unittest

import isolamento  # noqa: F401
from core import consoles, edicoes, library, plataformas


class TestPlataformas(unittest.TestCase):
    def test_tabela_unica(self):
        self.assertIs(library.PLATAFORMA_ROM_CODES, plataformas.TEXTO_CODIGO)
        for texto, codigo in (("Sony - PlayStation", "PS"), ("SNES", "SFC"), ("Nintendo - 3DS", "3DS"),
                              ("NEC - PC Engine CD - TurboGrafx-CD", "PCECD"), ("Steam", None), ("", None)):
            self.assertEqual(library.rom_code_for_plataforma(texto), codigo, texto)

    def test_sistema_do_filtro_so_os_do_meio(self):
        self.assertEqual(consoles.sistema_da_plataforma("Sony - PlayStation 2"), "PS2")
        self.assertEqual(consoles.sistema_da_plataforma("PlayStation 1"), "PS")
        self.assertIsNone(consoles.sistema_da_plataforma("SNES"))  # retrô entra pelo código/ROM, não pelo texto

    def test_rotulo_de_card(self):
        self.assertEqual(edicoes.rotulo_card({"plataforma": "Sony - PlayStation", "fontes": []}), "PS1")
        self.assertEqual(edicoes.rotulo_card({"plataforma": "Nintendo Switch 2", "fontes": []}), "Switch 2")
        self.assertEqual(edicoes.rotulo_card({"plataforma": "Steam", "fontes": ["rom:SFC"]}), "SNES")
        self.assertEqual(edicoes.rotulo_card({"plataforma": "Amiga", "fontes": []}), "Amiga")


if __name__ == "__main__":
    unittest.main()
