"""Gravação atômica de arquivos de estado (1.6/4.6 da auditoria de 10/12/2026).

Temporário com nome único e oculto na mesma pasta, `fsync` do conteúdo antes da troca e da pasta depois: uma queda
de energia deixa o arquivo antigo ou o novo inteiro, nunca vazio; duas gravações não disputam o mesmo temporário; e o
Insync não vê um `library.json.tmp` aparecer e sumir a cada gravação.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path


def _modo(path: Path) -> int:
    try:
        return path.stat().st_mode & 0o7777
    except OSError:
        return 0o644  # arquivo novo: o de sempre (ler a umask exigiria trocá-la, e isso vale para o processo todo)


def gravar_atomico(path, dados: str | bytes, encoding: str = "utf-8") -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conteudo = dados.encode(encoding) if isinstance(dados, str) else dados
    fd, nome = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as saida:
            os.fchmod(saida.fileno(), _modo(path))  # mkstemp cria 0600; o arquivo continua com as permissões de antes
            saida.write(conteudo)
            saida.flush()
            os.fsync(saida.fileno())
        os.replace(nome, path)
    finally:
        Path(nome).unlink(missing_ok=True)
    try:  # a troca de nome também precisa chegar ao disco
        pasta = os.open(path.parent, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(pasta)
    except OSError:
        pass
    finally:
        os.close(pasta)
