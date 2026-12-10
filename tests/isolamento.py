"""Isola os testes do estado desta máquina (auditoria T2/T3). Importar antes de `server` e `core`.

HOME temporário (Heroic, PPSSPP, ~/.cache), sem o config.toml nem os controles remotos reais do projeto, e cache do
libretro próprio com o DAT de nomes do arcade já presente (vazio): nenhum teste sai para a rede por causa dele.
"""
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

HOME = Path(tempfile.mkdtemp(prefix="pyretro-testes-"))
atexit.register(shutil.rmtree, HOME, True)
os.environ["HOME"] = str(HOME)

import retrosync  # noqa: E402 - só depois do HOME: há caminhos calculados na importação
from core import covers, onde_roda, tv_apps  # noqa: E402

retrosync.CONFIG_PATH = HOME / "config.toml"
tv_apps.REMOTES_PATH = HOME / "tv_remotes.json"
covers.TREE_CACHE_DIR = HOME / "lt_trees"
covers.TREE_CACHE_DIR.mkdir()
(covers.TREE_CACHE_DIR / (covers.ROMNAME_DATS["ARCADE"][1] + ".dat")).write_text("")
# Sem índice fixado pelo teste, nenhum arquivo de ROM "existe": o índice não vem do catálogo do Drive nem das ROMs reais.
onde_roda._carregar_indice = lambda: onde_roda._INDICE_ROMS if onde_roda._INDICE_ROMS is not None else {}
