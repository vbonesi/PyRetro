"""Saves de PSP como conjunto: cada save é uma pasta com vários arquivos, e misturar datas pode estragá-lo.

O histórico guarda arquivo por arquivo, com a hora em que cada versão saiu de uso. Daqui saem os *pontos* da pasta: trocas
feitas juntas (uma sincronização, uma restauração, uma fixação) e como a pasta inteira estava logo antes delas. A regra
(`pontos`) é a mesma de `SavesConjunto.kt`, com os casos em `tests/fixtures/saves_conjunto_casos.json`.

O conflito também é da pasta: `lados` diz entre quais aparelhos escolher e `resolver` põe a pasta inteira de um deles.
"""

import os
import shutil
import time

from core.cloud_saves import FIXADA, PART, pasta_de, sha256_bytes, sha256_file

JUNTAS = 300  # segundos entre duas trocas da mesma sincronização
FOLGA = 2  # a data de gravação pode vir arredondada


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


def _conferir(motor, pasta):
    if not isinstance(pasta, str) or pasta_de(pasta + "/x") != pasta:
        raise ValueError("esta pasta não é um save em conjunto")
    motor._alvo(pasta + "/x")  # recusa caminho de fora da pasta de saves


def _ler(motor, pasta: str) -> dict:
    _conferir(motor, pasta)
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


# --- conflito ------------------------------------------------------------------------------
def lados(itens: list) -> list:
    """As versões da pasta que estão na nuvem, uma por aparelho, a mais recente primeiro: [{devices, at, versoes}].

    `itens` são os da pasta: {path, action, local, heads: {sha: [aparelhos]}, at: {sha: envio}}. Arquivo que o aparelho não
    tem entre as versões atuais entra com a mais recente. Fica de fora o lado igual ao que já está em uso."""
    aparelhos = sorted({d for i in itens if i["action"] == "conflict" for ds in i["heads"].values() for d in ds})
    achados: list = []
    for aparelho in aparelhos:
        versoes, at = {}, 0
        for i in itens:
            if not i["heads"]:
                continue
            dele = [sha for sha, ds in i["heads"].items() if aparelho in ds]
            versoes[i["path"]] = max(dele or i["heads"], key=lambda sha: (i["at"].get(sha, 0), sha))
            at = max([at, *(i["at"].get(sha, 0) for sha in dele)])
        if all(versoes.get(i["path"], i["local"]) == i["local"] for i in itens):
            continue
        igual = next((x for x in achados if x["versoes"] == versoes), None)
        if igual:
            igual["devices"].append(aparelho)
            igual["at"] = max(igual["at"], at)
        else:
            achados.append({"devices": [aparelho], "at": at, "versoes": versoes})
    return sorted(achados, key=lambda x: -x["at"])


def com_datas(motor, itens: list) -> list:
    """Os itens do plano com a hora em que cada versão da nuvem foi enviada, como `lados` espera."""
    prontos = []
    for i in itens:
        at: dict = {}
        for manifesto in motor.last_manifests.values():
            entrada = manifesto["files"].get(i["path"])
            if isinstance(entrada, dict) and entrada.get("sha256") in i["heads"]:
                try:
                    at[entrada["sha256"]] = max(at.get(entrada["sha256"], 0), float(entrada.get("at") or 0))
                except (TypeError, ValueError):
                    pass
        prontos.append({**i, "at": at})
    return prontos


class _JaBaixados:
    """A nuvem com o conteúdo da pasta já em mãos: uma queda de rede não pega a troca no meio."""

    def __init__(self, storage, blobs):
        self._storage, self._blobs = storage, blobs

    def get(self, path):
        return self._blobs[path] if path in self._blobs else self._storage.get(path)

    def __getattr__(self, nome):
        return getattr(self._storage, nome)


def resolver(motor, pasta: str, escolha: str, versoes=None) -> dict:
    """Resolve o conflito da pasta de uma vez. `local`: a deste aparelho vence; o que só existe na nuvem vem junto. `remote`:
    vale o lado `versoes` ({path: sha}, como veio de `lados`). O que sai de uso vai para o histórico."""
    _conferir(motor, pasta)
    itens = com_datas(motor, [i for i in motor.plan(True) if pasta_de(i["path"]) == pasta])
    if motor.unreadable:
        raise ValueError("manifesto ilegível de " + ", ".join(sorted(motor.unreadable)) + "; tente de novo")
    if not any(i["action"] == "conflict" for i in itens):
        raise ValueError("esta pasta não está mais em conflito; compare novamente")
    if escolha == "local":
        if not any(i["local"] for i in itens):
            raise ValueError("não há versão local para manter")
        alvo = {i["path"]: i["local"] or max(i["heads"], key=lambda s: (i["at"].get(s, 0), s)) for i in itens}
    elif escolha == "remote":
        if versoes not in [x["versoes"] for x in lados(itens)]:
            raise ValueError("a nuvem mudou; compare novamente e escolha de novo")
        alvo = versoes
    else:
        raise ValueError("escolha desconhecida: " + str(escolha))
    baixar, esquecer, enviar = [], [], []
    for i in itens:
        sha = alvo.get(i["path"])
        if sha is None:
            continue  # só existe aqui: segue para a nuvem na próxima sincronização
        if sha in i["deletedHeads"]:
            esquecer.append(i)
            continue
        if sha != i["local"]:
            baixar.append({**i, "action": "pull", "heads": {sha: i["heads"][sha]}})
        elif set(i["heads"]) == {sha}:
            baixar.append({**i, "action": "same"})
        if set(i["heads"]) != {sha}:
            enviar.append({**i, "action": "push", "local": sha, "baseline": None})
    # Tudo o que depende da rede vem antes da primeira troca.
    blobs = {}
    for i in baixar:
        if i["action"] == "pull":
            sha = next(iter(i["heads"]))
            caminho = f"{motor.group}/blobs/{sha}"
            blobs[caminho] = motor.storage.get(caminho)
            if sha256_bytes(blobs[caminho]) != sha:
                raise ValueError(f"{i['path']}: o conteúdo baixado não confere com o hash; nada foi alterado")
    baixados = {i["path"] for i in baixar if i["action"] == "pull"}
    for i in enviar:
        if i["path"] not in baixados:
            _, erro = motor._upload_blob(i)
            if erro:
                raise ValueError(erro)
    nuvem = motor.storage
    motor.storage = _JaBaixados(nuvem, blobs)
    try:
        feitos = motor.apply(baixar) if baixar else []
        _parar_se_falhou(feitos)
        for i in esquecer:
            if len(i["heads"]) > 1:  # a exclusão precisa valer sobre as outras versões
                feitos.append(motor.forget(i["path"], i["local"], list(i["heads"])))
            else:
                feitos += motor.apply([{**i, "action": "forget"}])
        _parar_se_falhou(feitos)
        if enviar:
            feitos += motor.apply(enviar)
        _parar_se_falhou(feitos)
    finally:
        motor.storage = nuvem
    return {"path": pasta, "ok": True, "arquivos": len({r["path"] for r in feitos})}


def _parar_se_falhou(feitos):
    ruins = [f"{r['path'].rsplit('/', 1)[-1]} ({r.get('error')})" for r in feitos if not r["ok"]]
    if ruins:
        raise ValueError("a pasta ficou pela metade, escolha de novo o mesmo lado: " + "; ".join(ruins))
