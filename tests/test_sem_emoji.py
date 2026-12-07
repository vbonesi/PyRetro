"""R5 (plano de 07/12/2026): a interface do modo TV e do Android usa ícones de traço, não emojis."""
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
EMOJI = re.compile('[\U0001F300-\U0001FAFF✅⚡⛔⏱⏯⏸⏹⚙⚠☁⌛⭐❌➕➖]')


class TestSemEmoji(unittest.TestCase):
    def test_interface_sem_emoji(self):
        arquivos = [*(RAIZ / "gui/static/tv").glob("*.js"), RAIZ / "gui/static/tv.js", RAIZ / "gui/static/tv.html",
                    *(RAIZ / "android/app/src/main/java/com/pyretro/app").glob("*.kt")]
        achados = [f"{p.relative_to(RAIZ)}:{n}" for p in arquivos for n, linha in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if EMOJI.search(linha)]
        self.assertEqual(achados, [])


if __name__ == "__main__":
    unittest.main()
