"""Saves de PSP como conjunto: cada save é uma pasta com vários arquivos, e misturar datas pode estragá-lo.

O histórico guarda arquivo por arquivo, com a hora em que cada versão saiu de uso. Daqui saem os *pontos* da pasta: trocas
feitas juntas (uma sincronização, uma restauração, uma fixação) e como a pasta inteira estava logo antes delas. A regra
(`pontos`) é a mesma de `SavesConjunto.kt`, com os casos em `tests/fixtures/saves_conjunto_casos.json`.
"""

import os
import re
import shutil
import time

from core.cloud_saves import FIXADA, PART, sha256_file

JUNTAS = 300  # segundos entre duas trocas da mesma sincronização
FOLGA = 2  # a data de gravação pode vir arredondada
_PASTA = re.compile(r"^(?:.+/)?SAVEDATA/[^/]+$")


def pasta_de(rel: str) -> str | None:
    """A pasta do conjunto a que o arquivo pertence; None quando o save é um arquivo só."""
    pasta = rel.rpartition("/")[0]
    return pasta if _PASTA.match(pasta) else None


def pontos(arquivos: dict) -> list:
    """`arquivos` = {path: {'atual': data de gravação ou None, 'versoes': [{id, saiu, gravado, fixada}]}}.

    Devolve os pontos, o mais recente primeiro. Em cada um, `arquivos` traz a versão que valia (`id` None = a em uso) e
    `incerto`: não há cópia daquela data, e vai a mais próxima (o emulador regrava sem passar pelo histórico)."""
    trocas = sorted((v["saiu"], path, v) for path, a in arquivos.items() for v in a["versoes"])
    grupos: list = []
    for saiu, path, versao in trocas:
        if not grupos or saiu - grupos[-1]["ate"] > JUNTAS or path in grupos[-1]["versoes"]:
            grupos.append({"id": versao["id"], "desde": saiu, "versoes": {}})
        grupos[-1]["ate"] = saiu
        grupos[-1]["versoes"][path] = versao
    feitos = []
    for g in grupos:
        linhas = []
        for path in sorted(arquivos):
            versao = g["versoes"].get(path)
            certa = versao is not None
            if not certa:
                depois = [v for v in arquivos[path]["versoes"] if v["saiu"] > g["ate"]]
                versao = min(depois, key=lambda v: v["saiu"], default=None)
                if versao is None and arquivos[path]["atual"] is None:
                    continue  # já não existia
            gravado = versao["gravado"] if versao else arquivos[path]["atual"]
            linhas.append(
                {
                    "path": path,
                    "id": versao["id"] if versao else None,
                    "gravado": gravado,
                    "incerto": not certa and gravado > g["ate"] + FOLGA,
                }
            )
        fixada = all(x["path"] in g["versoes"] and g["versoes"][x["path"]]["fixada"] for x in linhas)
        certos = [x["gravado"] for x in linhas if not x["incerto"]]
        feitos.append(
            {"id": g["id"], "saiu": g["desde"], "gravado": max(certos), "fixada": fixada, "arquivos": linhas}
        )
    return feitos[::-1]


def _ler(motor, pasta: str) -> dict:
    if not isinstance(pasta, str) or not _PASTA.match(pasta):
        raise ValueError("esta pasta não é um save em conjunto")
    motor._alvo(pasta + "/x")  # recusa caminho de fora da pasta de saves
    nomes = set()
    for raiz, serve in ((motor.root / pasta, "is_file"), (motor.root / ".pyretro-history" / pasta, "is_dir")):
        if raiz.is_dir():
            nomes |= {
                p.name for p in raiz.iterdir() if getattr(p, serve)() and not p.is_symlink() and not p.name.endswith(PART)
            }
    lidos = {}
    for nome in sorted(nomes):
        rel = f"{pasta}/{nome}"
        if motor.path_filter(rel):
            alvo = motor._alvo(rel)
            lidos[rel] = {
                "atual": alvo.stat().st_mtime if alvo.is_file() else None,
                "versoes": motor.versoes(rel),
            }
    return lidos


def listar(motor, pasta: str) -> list:
    achados = pontos(_ler(motor, pasta))
    for ponto in achados:
        ponto["size"] = sum(_origem(motor, x).stat().st_size for x in ponto["arquivos"])
    return achados


def _origem(motor, linha):
    return motor._versao(linha["path"], linha["id"]) if linha["id"] else motor.root / linha["path"]


def _ponto(motor, pasta, ident):
    achado = next((p for p in pontos(_ler(motor, pasta)) if p["id"] == ident), None)
    if achado is None:
        raise LookupError("versão não encontrada")
    return achado


def _copiar_fixada(motor, rel, origem, ident):
    historico = motor.root / ".pyretro-history" / rel
    historico.mkdir(parents=True, exist_ok=True)
    temporario = historico / (ident + PART)
    try:
        shutil.copy2(origem, temporario)
        os.replace(temporario, historico / (ident + FIXADA))
    finally:
        temporario.unlink(missing_ok=True)


def fixar(motor, pasta: str, ident=None, fixada=True) -> str:
    """Fixa a pasta inteira (sem `ident`, como está agora) ou solta um ponto fixado. Devolve o id do ponto."""
    if ident is None:
        lidos = _ler(motor, pasta)
        em_uso = [rel for rel, a in lidos.items() if a["atual"] is not None]
        if not em_uso:
            raise LookupError("não há save em uso para fixar")
        for p in pontos(lidos):
            if p["fixada"] and [x["path"] for x in p["arquivos"]] == em_uso and not _mudam(motor, p):
                return p["id"]  # já fixada: não duplica
        novo = str(time.time_ns())  # o mesmo em todos os arquivos: é o que os mantém juntos
        for rel in em_uso:
            _copiar_fixada(motor, rel, motor.root / rel, novo)
        return novo
    ponto = _ponto(motor, pasta, ident)
    desde, ate = _janela(motor, pasta, ponto)
    for x in ponto["arquivos"]:
        if x["id"] and desde <= int(x["id"]) <= ate:
            motor.fixar(x["path"], x["id"], fixada)
        elif fixada:  # não mudou naquela troca: ganha cópia própria, para a poda não levar
            _copiar_fixada(motor, x["path"], _origem(motor, x), ident)
    return ident


def _janela(motor, pasta, ponto):
    """Do primeiro ao último id das trocas do ponto: até a troca seguinte, que já é de outro ponto."""
    lista = pontos(_ler(motor, pasta))
    i = next(i for i, p in enumerate(lista) if p["id"] == ponto["id"])
    return int(ponto["id"]), (int(lista[i - 1]["id"]) - 1 if i else time.time_ns())


def _mudam(motor, ponto) -> list:
    """As linhas do ponto cujo conteúdo é diferente do que está em uso."""
    fora = []
    for x in ponto["arquivos"]:
        alvo = motor.root / x["path"]
        if x["id"] is None:
            continue
        origem = _origem(motor, x)
        igual = alvo.is_file() and alvo.stat().st_size == origem.stat().st_size
        if not (igual and sha256_file(alvo) == sha256_file(origem)):
            fora.append(x)
    return fora


def restaurar(motor, pasta: str, ident) -> dict:
    """Põe a pasta inteira como estava naquele ponto. O que sai de uso vai para o histórico, tudo junto (dá para desfazer).
    Se um arquivo falhar, os outros voltam: a pasta nunca fica misturada. Arquivo criado depois continua lá."""
    mudam = _mudam(motor, _ponto(motor, pasta, ident))
    if not mudam:
        raise ValueError("esta versão já é a que está em uso")
    prontos, feitos = [], []
    try:
        for x in mudam:  # todas as cópias antes da primeira troca: a poda pode levar uma delas
            alvo = motor.root / x["path"]
            alvo.parent.mkdir(parents=True, exist_ok=True)
            temporario = alvo.with_name(alvo.name + PART)
            prontos.append((x["path"], alvo, temporario))
            shutil.copy2(_origem(motor, x), temporario)
        for rel, alvo, temporario in prontos:
            guardado = motor._keep_history(rel, alvo) if alvo.is_file() else None
            feitos.append((alvo, guardado))
            os.replace(temporario, alvo)
    except OSError:
        for alvo, guardado in reversed(feitos):
            if guardado:
                os.replace(guardado, alvo)
            else:
                alvo.unlink(missing_ok=True)
        raise
    finally:
        for _, _, temporario in prontos:
            temporario.unlink(missing_ok=True)
    return {"path": pasta, "ok": True, "arquivos": len(feitos)}
