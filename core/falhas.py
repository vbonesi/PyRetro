"""Registro de falhas do PC (A0 do plano 0.9; o par do `Falhas.kt` do Android).

Tudo o que o servidor já avisa no journal (loggers "pyretro.*", nível WARNING para cima) vai também para
`<acervo>/Logs/falhas.log`, uma linha por falha e com rodízio. O Diagnóstico do modo TV mostra as mais recentes.
O traceback continua só no journal. Registrar nunca derruba quem chamou.

Cada aparelho publica as suas mais recentes em `falhas/<aparelho>.json` na nuvem, e o Diagnóstico de cada um mostra as dos
outros (`CloudFalhas.kt` no Android). Falha ao publicar não entra no registro: sem rede, ela mesma viraria a novidade.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path

from core import erros

ARQUIVO = "falhas.log"
LIMITE = 256 * 1024
MOSTRAR = 50
MAX_TEXTO = 300
NUVEM = "falhas"  # pasta na nuvem
VERSAO = 1
log = logging.getLogger("pyretro.falhas")


class _UmaLinha(logging.Formatter):
    """"aaaa-mm-dd hh:mm:ss · mensagem · Tipo: erro", sem quebra de linha, sem traceback e sem a pasta do usuário."""

    def format(self, record):
        partes = [record.getMessage()]
        erro = record.exc_info[1] if record.exc_info else None
        if erro is not None and str(erro) not in partes[0]:
            partes.append(f"{type(erro).__name__}: {erro}")
        textos = [erros._sem_casa(re.sub(r"\s+", " ", p).strip())[:MAX_TEXTO] for p in partes]
        return " · ".join([self.formatTime(record, "%Y-%m-%d %H:%M:%S"), *[t for t in textos if t]])


class _Arquivo(RotatingFileHandler):
    def handleError(self, record):  # disco cheio ou pasta sumida: o journal já tem a falha
        pass


def instalar(pasta: Path) -> logging.Handler | None:
    """Liga o arquivo aos loggers do projeto. Chamado só pelo main() do servidor; os testes usam pasta própria."""
    try:
        pasta.mkdir(parents=True, exist_ok=True)
        handler = _Arquivo(pasta / ARQUIVO, maxBytes=LIMITE, backupCount=1, encoding="utf-8", delay=True)
    except OSError as erro:
        log.warning("registro de falhas desligado: %s", erro)
        return None
    handler.setLevel(logging.WARNING)
    handler.setFormatter(_UmaLinha())
    logging.getLogger("pyretro").addHandler(handler)
    return handler


def ultimas(pasta: Path, n: int = MOSTRAR) -> list[str]:
    """As `n` falhas mais recentes, da mais nova para a mais antiga."""
    linhas: list[str] = []
    for nome in (ARQUIVO + ".1", ARQUIVO):
        try:
            linhas += (pasta / nome).read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
    return [linha for linha in linhas if linha.strip()][-n:][::-1]


def publicar(storage, pasta: Path, aparelho: str, nome: str = "PC") -> bool:
    """Manda as falhas deste aparelho para a nuvem só quando mudaram desde o último envio. Devolve se enviou."""
    linhas = ultimas(pasta)
    marca = pasta / "falhas-publicadas.md5"
    if not linhas and not marca.exists():
        return False
    conteudo = json.dumps({"versao": VERSAO, "nome": nome, "falhas": linhas}, ensure_ascii=False).encode()
    atual = hashlib.md5(conteudo).hexdigest()
    try:
        if marca.read_text() == atual:
            return False
    except OSError:
        pass
    storage.put(f"{NUVEM}/{aparelho}.json", conteudo, overwrite=True)
    marca.write_text(atual)
    return True


def dos_outros(storage, aparelho: str) -> list[dict]:
    """[{nome, falhas}] dos outros aparelhos, da nuvem. O que não dá para entender fica de fora."""
    out = []
    for arquivo in storage.list(NUVEM):
        caminho = arquivo["path"]
        if not caminho.endswith(".json") or caminho == f"{NUVEM}/{aparelho}.json":
            continue
        try:
            dados = json.loads(storage.get(caminho))
            if dados["versao"] == VERSAO:
                out.append({"nome": str(dados["nome"]), "falhas": [str(x) for x in dados["falhas"]][:MOSTRAR]})
        except (ValueError, KeyError, TypeError, FileNotFoundError):
            continue
    return sorted(out, key=lambda x: x["nome"])
