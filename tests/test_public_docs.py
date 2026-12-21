"""Guarda de privacidade: o repositório é público, então nenhum arquivo versionado pode
trazer o endereço real do tailnet (AUD28-01), e-mail pessoal, atalho do Insync ou pacote em docs/ (G1/G2), nem
caminho com a pasta de um usuário real (recomendação 8 do parecer técnico de 21/12/2026)."""

import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NEUTROS = {"notebook.tailnet.ts.net", "maquina.tailnet.ts.net"}
ATALHOS = (".gddoc", ".gdsheet", ".gdslides", ".gddraw", ".gdform")
PACOTES = (".zip", ".7z", ".tar", ".gz", ".rar")
# Nomes de exemplo usados nos testes e nos docs; um nome fora daqui é o de alguém de verdade. Para mostrar um caminho
# num doc, use `~/` ou `/home/<usuário>`.
USUARIOS_NEUTROS = {"u", "x", "outra", "privado", "test", "user", "usuario", "voce"}


def versionados():
    return subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split(
        "\0"
    )


class TestPublicDocs(unittest.TestCase):
    def test_no_real_tailnet_hostname_is_tracked(self):
        found = subprocess.run(
            ["git", "grep", "-h", "-o", "-E", r"[a-z0-9-]+\.[a-z0-9-]+\.ts\.net"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        ).stdout.split()
        self.assertEqual(sorted(set(found) - NEUTROS), [], "endereço real do tailnet em arquivo versionado")

    def test_no_drive_shortcut_or_archive_in_docs_is_tracked(self):
        ruins = [f for f in versionados() if f.endswith(ATALHOS) or (f.startswith("docs/") and f.endswith(PACOTES))]
        self.assertEqual(ruins, [], "atalho do Insync ou pacote versionado")

    def test_no_personal_email_is_tracked(self):
        found = subprocess.run(
            ["git", "grep", "-I", "-l", "-E", r"[A-Za-z0-9._%+-]+@(gmail|hotmail|outlook|yahoo|live|icloud)\.com"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        ).stdout.split()
        self.assertEqual(found, [], "e-mail pessoal em arquivo versionado")

    def test_no_real_home_folder_is_tracked(self):
        found = subprocess.run(
            ["git", "grep", "-I", "-h", "-o", "-E", r"/home/[A-Za-z0-9_.-]+"], cwd=ROOT, capture_output=True, text=True
        ).stdout.split()
        reais = sorted({c for c in found if c.removeprefix("/home/") not in USUARIOS_NEUTROS})
        self.assertEqual(reais, [], "caminho com a pasta de um usuário real em arquivo versionado")


if __name__ == "__main__":
    unittest.main()
