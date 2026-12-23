"""Ensaio de restauração: prova que o que está na nuvem volta.

Baixa o snapshot mais recente da Biblioteca e uma amostra de saves para uma pasta temporária, confere os hashes e
registra a data do último ensaio que passou. Da nuvem só lê (`list` e `get`); não toca na Biblioteca nem nos saves
em uso. Estados e Backups ficam de fora.

O registro fica ao lado do `library.json`, em `ensaio-restauracao.json`: só datas, contagens e o hash do snapshot.
"""

import hashlib
import json
import random
import tempfile
import time
from pathlib import Path

from core import arquivos
from core import cloud_saves as cloud_saves_mod
from core import cloud_snapshots as snapshots_mod
from core import cloud_sync

AMOSTRA = 10
VALIDADE_DIAS = 30


class Falhou(ValueError):
    """O ensaio não passou: o que está na nuvem não voltou inteiro."""


def arquivo_do_registro(cfg):
    return cloud_sync.library_file(cfg).with_name('ensaio-restauracao.json')


def ultimo(cfg):
    """Registro do último ensaio bem-sucedido, ou None (nunca rodou, ilegível ou sem pasta da Biblioteca)."""
    try:
        data = json.loads(arquivo_do_registro(cfg).read_text(encoding='utf-8'))
        return data if isinstance(data, dict) and isinstance(data.get('ok_at'), (int, float)) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _leitor(store, root):
    """Motor de saves só para ler os manifestos e restaurar dentro de `root` (a pasta temporária)."""
    return cloud_saves_mod.CloudSaves(
        store,
        'ensaio',
        root,
        group='saves',
        exclude=cloud_sync.EXCLUDE,
        path_filter=lambda path: not cloud_sync.is_state(path),
    )


def _saves_na_nuvem(engine):
    """({caminho: [sha, ...]} das versões em vigor, {sha: tamanho declarado})."""
    manifests = engine.manifests()
    if engine.unreadable:
        raise Falhou('manifesto de saves ilegível de ' + ', '.join(sorted(engine.unreadable)))
    esquecidas = engine.deleted_heads(manifests)
    saves = {}
    for rel, heads in engine.heads(manifests).items():
        vivas = sorted(set(heads) - esquecidas)
        if vivas and engine.path_filter(rel):
            saves[rel] = vivas
    tamanhos = {
        entry.get('sha256'): entry.get('size')
        for manifest in manifests.values()
        for entry in manifest['files'].values()
        if isinstance(entry, dict)
    }
    return saves, tamanhos


def _snapshot(store):
    atual = snapshots_mod.latest(store, 'library')
    if not (isinstance(atual, dict) and isinstance(atual.get('file'), str) and isinstance(atual.get('sha256'), str)):
        raise Falhou('não há snapshot da Biblioteca na nuvem')
    return atual


def previa(cfg, store=None, amostra=AMOSTRA):
    """O que o ensaio baixaria, sem baixar o snapshot nem os saves e sem gravar nada."""
    store = store or cloud_sync.storage(cfg)
    atual = _snapshot(store)
    saves, _ = _saves_na_nuvem(_leitor(store, Path(tempfile.gettempdir()) / 'pyretro-ensaio-previa'))
    return {
        'snapshot': atual['file'],
        'bytes': atual.get('size'),
        'saves_na_nuvem': len(saves),
        'amostra': min(amostra, len(saves)),
    }


def ensaiar(cfg, store=None, amostra=AMOSTRA, now=time.time, escolher=random.sample):
    """Restaura numa pasta temporária (apagada no fim), confere e registra. Levanta `Falhou`, `OSError` ou
    `ValueError` sem mexer no registro anterior."""
    if amostra < 1:
        raise ValueError('a amostra precisa de pelo menos 1 save')
    store = store or cloud_sync.storage(cfg)
    atual = _snapshot(store)
    with tempfile.TemporaryDirectory(prefix='pyretro-ensaio-') as tmp:
        destino = Path(tmp) / 'library.json'
        snapshots_mod.restore(store, 'library', destino, atual['file'])
        dados = destino.read_bytes()
        if hashlib.sha256(dados).hexdigest() != atual['sha256']:
            raise Falhou('o snapshot restaurado não confere com o SHA-256 registrado')
        biblioteca = json.loads(dados)
        jogos = biblioteca.get('games') if isinstance(biblioteca, dict) else None
        if not isinstance(jogos, list):
            raise Falhou('o snapshot restaurado não é uma Biblioteca')

        engine = _leitor(store, Path(tmp) / 'saves')
        saves, tamanhos = _saves_na_nuvem(engine)
        if not saves:
            raise Falhou('não há saves na nuvem')
        escolhidos = escolher(sorted(saves), min(amostra, len(saves)))
        versoes = 0
        for rel in escolhidos:
            for sha in saves[rel]:  # em conflito, as duas versões precisam voltar
                try:
                    engine._pull(rel, sha, {})  # confere o hash do blob antes de gravar
                except (OSError, ValueError) as error:
                    raise Falhou(f'save não restaurado: {rel} ({error})') from error
                restaurado = engine.root / rel
                if cloud_saves_mod.sha256_file(restaurado) != sha or restaurado.stat().st_size != tamanhos.get(sha):
                    raise Falhou(f'save restaurado não confere: {rel}')
                versoes += 1

    resultado = {
        'schema': 1,
        'ok_at': now(),
        'snapshot_sha256': atual['sha256'],
        'jogos': len(jogos),
        'saves_na_nuvem': len(saves),
        'saves_conferidos': len(escolhidos),
        'versoes_conferidas': versoes,
    }
    registro = arquivo_do_registro(cfg)
    registro.parent.mkdir(parents=True, exist_ok=True)
    arquivos.gravar_atomico(registro, json.dumps(resultado, indent=1))
    return resultado
