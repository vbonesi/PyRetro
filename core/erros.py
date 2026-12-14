"""Mensagem de erro que pode ir para a tela (2.4 da auditoria de 10/12/2026).

Antes, cada rota devolvia `str(e)`: um `OSError` do sistema ou o stderr do rclone chegava ao cliente com caminho
absoluto, nome do remoto e linhas de log em inglês. A regra agora é uma só, aqui:

- mensagem escrita pelo próprio projeto (`ValueError`, `LookupError`, `RuntimeError`, `OSError` sem `errno`,
  subclasses de `Exibivel`) vai para a tela, limpa: sem a pasta do usuário e, se veio do rclone, só a primeira
  linha útil, sem data e nível;
- exceção inesperada (`OSError` do sistema, `KeyError`, `TypeError`, erro de rede, JSON...) vira
  "Falhou ao <ação>; detalhes no log." e o detalhe (com traceback) vai para o log do serviço (journal).
"""
from __future__ import annotations

import binascii
import json
import logging
import re
import urllib.error
from pathlib import Path

log = logging.getLogger("pyretro.erros")

MAX_CHARS = 300
_DATA_RCLONE = re.compile(r"^\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}\s+(?:(?P<nivel>[A-Z]+)\s*:\s*)?")
_CASA = re.compile(r"/(?:home|Users)/[^/\s'\"]+")
# Prefixo do remoto do rclone ("drive:Jogos/ROMs/…" → "Jogos/ROMs/…"); só colado num caminho com barra, para não comer
# "rom:FC", horários nem "Erro: …" (revisão r3, B3).
_REMOTO = re.compile(r"(?<![\w/.-])[A-Za-z][\w-]*:(?=[^\s/:'\"]+/)")


class Exibivel(Exception):
    """Base das exceções do projeto cuja mensagem foi escrita para a tela (adb, memory card, texturas)."""


def _sem_casa(texto: str) -> str:
    casa = str(Path.home())
    if casa not in ("/", ""):
        texto = texto.replace(casa, "~")
    return _REMOTO.sub("", _CASA.sub("~", texto))


def linha_util(texto: str) -> str:
    """Primeira linha útil de uma saída do rclone (ou de qualquer texto): sem a data e o nível que o rclone põe
    no começo; prefere a primeira linha de erro (ERROR/CRITICAL/Failed) às de aviso."""
    linhas = [l.strip() for l in str(texto).splitlines() if l.strip()]
    if not linhas:
        return ""
    if not any(_DATA_RCLONE.match(l) for l in linhas):
        return " ".join(linhas) if len(linhas) > 1 else linhas[0]
    limpas = []
    for l in linhas:
        m = _DATA_RCLONE.match(l)
        nivel = (m.group("nivel") or "") if m else ""
        limpas.append((nivel, l[m.end():].strip() if m else l))
    for nivel, l in limpas:
        if nivel in ("ERROR", "CRITICAL") or l.lower().startswith("failed"):
            return l
    return limpas[0][1]


def limpar(texto: str) -> str:
    """Texto pronto para a tela: primeira linha útil, sem a pasta do usuário, no máximo MAX_CHARS."""
    t = _sem_casa(linha_util(texto))
    return t if len(t) <= MAX_CHARS else t[:MAX_CHARS - 1] + "…"


def exibivel(e: BaseException) -> bool:
    """A mensagem de `e` foi escrita pelo projeto para a tela?"""
    if isinstance(e, Exibivel):
        return True
    if isinstance(e, (UnicodeError, json.JSONDecodeError, binascii.Error)):
        return False  # são ValueError, mas a mensagem é do Python, em inglês
    if isinstance(e, urllib.error.URLError) or isinstance(e, TimeoutError):
        return False  # OSError sem errno, mas vindo da rede
    if isinstance(e, OSError):
        return e.errno is None and bool(e.args) and isinstance(e.args[0], str)
    if isinstance(e, KeyError):
        return False  # acesso a dicionário: o projeto levanta LookupError com texto
    return isinstance(e, (ValueError, LookupError)) or type(e) is RuntimeError


def para_tela(e: BaseException, acao: str = "concluir a ação") -> str:
    """Mensagem de `e` para devolver ao cliente. Inesperada: genérica, com o detalhe no log."""
    if exibivel(e):
        msg = limpar(str(e).strip("'") if isinstance(e, LookupError) else str(e))
        if msg:
            return msg
    log.warning("Falhou ao %s: %s: %s", acao, type(e).__name__, e, exc_info=e)
    return f"Falhou ao {acao}; detalhes no log."
