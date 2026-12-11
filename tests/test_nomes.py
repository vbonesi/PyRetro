"""4.4: uma só origem para normalizar nomes (core/nomes.py), com as diferenças de cada chave mantidas."""
import unittest

import isolamento  # noqa: F401
from core import nomes


class TestNomes(unittest.TestCase):
    def test_base_e_palavras(self):
        self.assertEqual(nomes.base("Pokémon™ Café"), "pokemon  cafe")
        self.assertEqual(nomes.palavras("The Sims™ 4: Deluxe!"), "the sims 4 deluxe")
        self.assertEqual(nomes.chave_desejo("Halo Infinite Standard Edition"), "halo infinite")

    def test_capa_e_launchbox_mantem_tm_grudado(self):
        """Índice de ROMs e cache de capas foram gravados com ™ → "tm" (conferido em 11/12/2026: 7 nomes da base)."""
        self.assertEqual(nomes.chave_capa("The Sims™ 4 (USA) [!]"), "simstm4")
        self.assertEqual(nomes.chave_capa("Metal Slug (NGM-007)(NGH-007)", solta=True), "metalslug")
        self.assertEqual(nomes.chave_launchbox("The Legend of Zelda (Europe)"), "thelegendofzelda")
        self.assertEqual(nomes.compacta("Super Mario-Bros.™"), "supermariobrostm")

    def test_forte_igdb_e_etiquetas(self):
        self.assertEqual(nomes.chave_forte("The Witcher 3: Wild Hunt — Remastered"), "witcher 3")
        self.assertEqual(nomes.chave_forte("GTA V"), "grand theft auto v")
        self.assertEqual(nomes.chave_igdb("Ratchet & Clank (USA) [PT-BR]"), "ratchet and clank")
        self.assertEqual(nomes.chave_igdb("Bjørn"), "bj rn")  # letra fora do ASCII separa, como antes
        self.assertEqual(nomes.sem_etiquetas("Zelda™ (USA) [b1]"), "Zelda")


if __name__ == "__main__":
    unittest.main()
