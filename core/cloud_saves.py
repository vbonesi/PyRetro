"""Saves na nuvem, sem depender do Insync nem de escrita condicional (plano de 28/10, etapa G).

Funciona sobre qualquer `core.cloud.Storage` (rclone, pasta local, memória). Desenho para provedores
"burros", sem compare-and-swap:

    <grupo>/blobs/<sha256>            conteúdo imutável (nunca sobrescrito, nunca apagado por aqui)
    <grupo>/devices/<dispositivo>.json  manifesto que SÓ aquele dispositivo escreve

Como cada dispositivo escreve só o próprio manifesto, dois aparelhos nunca disputam o mesmo
arquivo. A versão "atual" de um save é o conjunto de cabeças: entradas que nenhuma outra entrada
declara como `base`. Uma única cabeça = sem conflito; várias = conflito, e nada é sobrescrito até
o usuário escolher. Todo conteúdo antigo continua nos blobs (histórico) e, no PC, em
`.pyretro-history/` antes de qualquer substituição local.

O estado local guarda só a linha de base (o hash da última sincronização de cada arquivo).
"""
import hashlib
import json
import logging
import os
import re
import shutil
import time
import math
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from core import cloud as cloud_mod

SKIP_DIRS = {'.pyretro-pending', '.pyretro-history', '.pyretro-cloud', '.pyretro-conflicts'}
PART = '.pyretro-part'
MAX_BYTES = 512 * 1024 * 1024
HISTORY_KEEP = 10  # versões anteriores guardadas por arquivo em .pyretro-history
ANTERIOR, FIXADA = '.previous', '.fixada'  # a fixada (RM2) fica fora da conta das HISTORY_KEEP e da poda


class Conflict(ValueError):
    pass


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


log = logging.getLogger('pyretro')


_PASTA = re.compile(r'^(?:.+/)?SAVEDATA/[^/]+$')


def pasta_de(rel):
    """PSP: a pasta que forma um save só (ver core/saves_conjunto.py); None quando o save é um arquivo só."""
    pasta = rel.rpartition('/')[0]
    return pasta if _PASTA.match(pasta) else None


def segurar(items):
    """Os itens que podem andar sozinhos: numa pasta com conflito, os outros arquivos dela esperam a escolha. Baixar
    ou enviar só eles deixaria o save com metade de cada aparelho."""
    presas = {pasta_de(i['path']) for i in items if i['action'] == 'conflict'} - {None}
    return [i for i in items if i['action'] in ('conflict', 'same') or pasta_de(i['path']) not in presas]


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def safe_relative(rel):
    """Caminho relativo aceito (vindo do disco ou, principalmente, de um manifesto remoto)."""
    if (not isinstance(rel, str) or not rel or rel.startswith('/') or '\\' in rel or '\x00' in rel
            or any(part in ('', '.', '..') or part in SKIP_DIRS or part.endswith(PART) for part in rel.split('/'))):
        raise ValueError('caminho de save inválido: ' + repr(rel))
    return rel


def decide(local, baseline, heads):
    """Ação para UM arquivo: 'none' | 'same' | 'push' | 'pull' | 'conflict'.

    `local`: hash do arquivo no disco (None se não existe). `baseline`: hash da última sincronização.
    `heads`: conjunto de hashes atuais na nuvem."""
    heads = set(heads)
    if local is None:
        if not heads:
            return 'none'
        return 'pull' if len(heads) == 1 else 'conflict'  # restaurar o que falta; nunca propaga exclusão
    if not heads:
        return 'push'
    if heads == {local}:
        return 'same'
    if local == baseline:  # não mudei desde a última sincronização
        return 'pull' if len(heads) == 1 else 'conflict'
    if baseline is not None and heads == {baseline}:  # só eu mudei
        return 'push'
    return 'conflict'


class CloudSaves:
    def __init__(self, storage, device, root, group='saves', state_path=None, now=time.time, exclude=(), workers=8, path_filter=None):
        if not device or '/' in device or device.startswith('.'):
            raise ValueError('nome de dispositivo inválido')
        self.storage, self.device, self.root, self.group, self.now = storage, device, Path(root), group, now
        self.workers = workers
        self.exclude = set(exclude)  # pastas de topo que nunca sobem (ex.: runtime-logs)
        self.path_filter = path_filter or (lambda path: True)
        self.state_path = Path(state_path) if state_path else self.root / '.pyretro-cloud' / f'{group}.json'
        self.last_manifests = {}  # os da última `plan`, para a tela de saves dizer quem enviou e quando
        self.unreadable = set()  # aparelhos cujo manifesto está na nuvem mas não deu para ler (ver `manifests`)

    # --- estado local -------------------------------------------------------------------
    def _baseline(self):
        try:
            return json.loads(self.state_path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {}

    def _save_baseline(self, baseline):
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.state_path.with_name(self.state_path.name + PART)
        temporary.write_text(json.dumps(baseline, sort_keys=True, indent=1), encoding='utf-8')
        os.replace(temporary, self.state_path)

    def local_files(self, gravar=True):
        """{caminho: sha256} do disco. O hash só é refeito quando tamanho ou data mudam (cache ao lado
        do estado); um save que mudou sem mudar tamanho nem data, caso raro, só é visto na próxima edição."""
        cache_path = self.state_path.with_name(self.state_path.stem + '.hashes.json')
        try:
            cache = json.loads(cache_path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            cache = {}
        found, fresh = {}, {}
        for current, dirs, names in os.walk(self.root):
            here = Path(current)
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not (here / d).is_symlink()
                       and not (here == self.root and d in self.exclude)]
            for name in names:
                path = here / name
                if path.is_symlink() or name.endswith(PART):
                    continue
                rel = path.relative_to(self.root).as_posix()
                if not self.path_filter(rel):
                    continue
                stat = path.stat()
                known = cache.get(rel)
                if known and known[0] == stat.st_size and known[1] == stat.st_mtime_ns:
                    sha = known[2]
                else:
                    sha = sha256_file(path)
                found[rel] = sha; fresh[rel] = [stat.st_size, stat.st_mtime_ns, sha]
        if gravar and fresh != cache:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            temporary = cache_path.with_name(cache_path.name + PART)
            temporary.write_text(json.dumps(fresh, sort_keys=True), encoding='utf-8')
            os.replace(temporary, cache_path)
        return found

    def parados(self, antes_de):
        """Saves deste aparelho diferentes da última sincronização e gravados antes de `antes_de`. Só lê o disco:
        não fala com a nuvem (o que só falta baixar não aparece aqui) e não grava o cache de hashes."""
        baseline = self._baseline()
        return [rel for rel, sha in self.local_files(gravar=False).items()
                if baseline.get(rel) != sha and (self.root / rel).stat().st_mtime < antes_de]

    # --- nuvem --------------------------------------------------------------------------
    def _manifest_path(self, device):
        return f'{self.group}/devices/{device}.json'

    def manifests(self):
        """{aparelho: manifesto}. Manifesto que existe e não deu para ler entra em `self.unreadable`: não é o mesmo que
        não existir, e quem altera alguma coisa tem que olhar (`_check_readable`)."""
        out, self.unreadable = {}, set()
        items = [i for i in self.storage.list(f'{self.group}/devices') if i['path'].endswith('.json')]

        def ler(item):
            try:
                return json.loads(self.storage.get(item['path']))
            except cloud_mod.NotFound:
                return cloud_mod.NotFound  # sumiu entre a listagem e a leitura (aparelho esquecido): não existe (revisão r2 #4)
            except ValueError:
                return None  # não derruba a prévia nem os outros aparelhos
        with ThreadPoolExecutor(max_workers=self.workers) as pool:  # cada leitura no Drive leva segundos
            lidos = list(pool.map(ler, items))
        for item, data in zip(items, lidos):
            name = item['path'].rsplit('/', 1)[-1]
            if data is cloud_mod.NotFound:
                continue
            if isinstance(data, dict) and isinstance(data.get('files'), dict):
                out[name[:-5]] = data
            else:
                self.unreadable.add(name[:-5])
                log.warning('manifesto de saves ilegível: %s', item['path'])
        return out

    def _check_readable(self, unreadable):
        """O manifesto deste aparelho nunca é recriado por cima de um que não deu para ler."""
        if self.device in unreadable:
            raise ValueError('o manifesto de saves deste aparelho está na nuvem mas não pôde ser lido; '
                             'nada foi alterado, tente de novo')

    @staticmethod
    def heads(manifests):
        """{caminho: {sha: [dispositivos]}} só com as cabeças (versões não substituídas)."""
        entries, written = {}, {}
        for device, manifest in manifests.items():
            for rel, entry in manifest['files'].items():
                try:
                    safe_relative(rel)
                    sha = entry['sha256']
                    if not (isinstance(sha, str) and len(sha) == 64):
                        continue
                    at = float(entry.get('at') or 0)
                except (ValueError, KeyError, TypeError):
                    continue
                entries.setdefault(rel, []).append((device, sha, entry.get('base') or [], at))
                written[(rel, sha)] = max(written.get((rel, sha), 0.0), at)
        # Uma entrada só substitui outra MAIS ANTIGA: duas entradas que citam uma à outra (resolução de
        # conflito a favor de um lado enquanto o outro enviava) não podem se anular e sumir com o save.
        superseded = set()
        for rel, rows in entries.items():
            for _device, _sha, base, at in rows:
                for b in base:
                    if isinstance(b, str) and (rel, b) not in superseded and written.get((rel, b), 0.0) <= at:
                        superseded.add((rel, b))
        result = {}
        for rel, rows in entries.items():
            heads = {}
            for device, sha, _base, _at in rows:
                if (rel, sha) not in superseded:
                    heads.setdefault(sha, []).append(device)
            if heads:
                result[rel] = heads
        return result

    # --- planejar e aplicar -------------------------------------------------------------
    @staticmethod
    def deleted_heads(manifests):
        return {entry['sha256'] for manifest in manifests.values() for entry in manifest['files'].values()
                if isinstance(entry,dict) and entry.get('deleted') is True and entry.get('size')==0 and isinstance(entry.get('sha256'),str)}

    def plan(self, include_same=False):
        manifests=self.last_manifests=self.manifests()
        local, baseline, heads = self.local_files(), self._baseline(), self.heads(manifests)
        deleted=self.deleted_heads(manifests)
        items = []
        for rel in sorted(set(local) | set(heads)):
            if not self.path_filter(rel):
                continue
            action = decide(local.get(rel), baseline.get(rel), heads.get(rel, {}))
            head_set=set(heads.get(rel,{}))
            if head_set and head_set<=deleted and local.get(rel) is None and baseline.get(rel) in head_set:
                continue
            if head_set and head_set<=deleted and (local.get(rel) is None or local.get(rel)==baseline.get(rel)):action='forget'
            if not include_same and action == 'same' and baseline.get(rel) == local.get(rel):
                continue  # já sincronizado: nada a fazer
            if action != 'none':
                items.append({'path': rel, 'action': action, 'local': local.get(rel), 'baseline': baseline.get(rel),
                              'deletedHeads': sorted(head_set & deleted),
                              'heads': {sha: sorted(devs) for sha, devs in heads.get(rel, {}).items()}})
        return items

    def apply(self, items=None):
        """Executa a prévia. Conflitos não são resolvidos aqui (ver `resolve`). Devolve um resultado por
        arquivo; um erro num arquivo não interrompe os demais. Com o manifesto de outro aparelho ilegível só
        sobem arquivos: baixar ou esquecer com a nuvem pela metade poderia voltar um save no tempo."""
        unreadable = set()
        if items is None:
            items = segurar(self.plan()); unreadable = set(self.unreadable)
        baseline, manifests = self._baseline(), self.manifests()
        unreadable |= self.unreadable
        # O Diagnóstico lê `self.unreadable`: guarda a união das duas leituras, a mesma que bloqueia (revisão r3, B4).
        self.unreadable = set(unreadable)
        self._check_readable(unreadable)
        own = manifests.get(self.device) or {'version': 1, 'device': self.device, 'generation': 0, 'files': {}}
        results, wrote = [], False
        pushes = []
        stamp=self._next_at(manifests)
        for item in items:
            rel, action = item['path'], item['action']
            try:
                safe_relative(rel)
                # Save que não mudou desde a última sincronização só parece sem versão na nuvem porque o manifesto
                # de outro aparelho não abriu: reenviar viraria conflito falso quando ele voltar (igual ao Android).
                if action == 'push' and unreadable and item.get('local') == item.get('baseline'):
                    raise ValueError('manifesto ilegível de ' + ', '.join(sorted(unreadable)) + '; tente de novo')
                if action == 'push':
                    pushes.append({**item,'at':stamp}); continue  # o envio dos blobs roda em paralelo, logo abaixo
                if action in ('pull', 'forget') and unreadable:
                    raise ValueError('manifesto ilegível de ' + ', '.join(sorted(unreadable)) + '; tente de novo')
                if action == 'pull':
                    self._pull(rel, next(iter(item['heads'])), baseline)
                elif action == 'forget':
                    self._forget_local(rel,item['local']);baseline[rel]=sorted(item['heads'])[0]
                elif action == 'same':
                    baseline[rel] = item['local']
                results.append({'path': rel, 'action': action, 'ok': action != 'conflict',
                                **({'conflict': item['heads']} if action == 'conflict' else {})})
            except (OSError, ValueError, cloud_mod.NotFound, Conflict) as error:
                results.append({'path': rel, 'action': action, 'ok': False, 'error': str(error)})
        if pushes:
            # Cada chamada ao Drive leva segundos; vários blobs ao mesmo tempo (o manifesto só sai depois).
            with ThreadPoolExecutor(max_workers=self.workers) as pool:
                outcomes = list(pool.map(self._upload_blob, pushes))
            for item, (entry, error) in zip(pushes, outcomes):
                if error:
                    results.append({'path': item['path'], 'action': 'push', 'ok': False, 'error': error})
                else:
                    own['files'][item['path']] = entry; baseline[item['path']] = entry['sha256']; wrote = True
                    results.append({'path': item['path'], 'action': 'push', 'ok': True})
        if wrote:
            own['generation'] = int(own.get('generation', 0)) + 1
            own['updated'] = self.now()
            self.storage.put(self._manifest_path(self.device), json.dumps(own, sort_keys=True).encode('utf-8'), overwrite=True)
        self._save_baseline(baseline)
        return results

    def _upload_blob(self, item):
        """Envia o blob de um arquivo e devolve (entrada do manifesto, erro)."""
        rel = item['path']
        try:
            path = self.root / rel
            size = path.stat().st_size
            if size > MAX_BYTES:
                raise ValueError(f'{rel}: maior que o limite de {MAX_BYTES} bytes')
            data = path.read_bytes()
            sha = sha256_bytes(data)
            if sha != item['local']:
                raise Conflict(f'{rel}: o arquivo mudou durante a sincronização; tente de novo')
            try:
                self.storage.put(f'{self.group}/blobs/{sha}', data)
            except cloud_mod.Exists:
                pass  # mesmo hash = mesmo conteúdo
            return {'sha256': sha, 'size': size, 'base': sorted(set(item['heads']) - {sha}), 'at': item.get('at',self.now())}, None
        except (OSError, ValueError, Conflict) as error:
            return None, str(error)

    def _pull(self, rel, sha, baseline):
        data = self.storage.get(f'{self.group}/blobs/{sha}')
        if sha256_bytes(data) != sha:
            raise ValueError(f'{rel}: o conteúdo baixado não confere com o hash; nada foi alterado')
        target = self.root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_file():  # a versão local vai para o histórico antes de ser substituída
            self._keep_history(rel, target)
        temporary = target.with_name(target.name + PART)
        temporary.write_bytes(data)
        os.replace(temporary, target)
        baseline[rel] = sha

    def _keep_history(self, rel, target):
        """Move a versão local para `.pyretro-history/<rel>/` e fica só com as HISTORY_KEEP mais recentes. A idade
        é a do nome (hora em que saiu de uso), não a data do arquivo, que continua a da gravação do save."""
        history = self.root / '.pyretro-history' / rel
        history.mkdir(parents=True, exist_ok=True)
        guardado = history / f'{time.time_ns()}{ANTERIOR}'
        os.replace(target, guardado)
        versions = sorted((p for p in history.glob('*' + ANTERIOR) if p.stem.isdigit()), key=lambda p: int(p.stem))
        for old in versions[:-HISTORY_KEEP]:
            try:
                old.unlink()
            except OSError as error:  # a poda nunca impede a sincronização
                log.warning('não deu para podar o histórico de %s: %s', rel, error)
        return guardado

    # --- versões anteriores deste aparelho -----------------------------------------------
    def _alvo(self, rel):
        target = self.root / safe_relative(rel)
        if not self.path_filter(rel):
            raise ValueError('save fora deste grupo')
        if target.is_symlink() or not target.resolve().is_relative_to(self.root.resolve()):
            raise ValueError('arquivo fora da pasta de saves')
        return target

    def _versao(self, rel, ident):
        if not (isinstance(ident, str) and ident.isdigit()):
            raise ValueError('versão inválida')
        for suffix in (ANTERIOR, FIXADA):
            path = self.root / '.pyretro-history' / rel / (ident + suffix)
            if path.is_file() and not path.is_symlink():
                return path
        raise LookupError('versão não encontrada')

    def versoes(self, rel):
        """Versões guardadas de um arquivo, a que saiu de uso por último primeiro. `gravado` é a data do save;
        `saiu`, quando ele foi substituído (ou fixado)."""
        self._alvo(rel)
        history = self.root / '.pyretro-history' / rel
        found = []
        for path in history.iterdir() if history.is_dir() else ():
            if path.suffix in (ANTERIOR, FIXADA) and path.stem.isdigit() and path.is_file():
                stat = path.stat()
                found.append({'id': path.stem, 'fixada': path.suffix == FIXADA, 'size': stat.st_size,
                              'gravado': stat.st_mtime, 'saiu': int(path.stem) / 1e9})
        return sorted(found, key=lambda v: -int(v['id']))

    def fixar(self, rel, ident=None, fixada=True):
        """Fixa (ou solta) uma versão guardada. Sem `ident`, fixa uma cópia do save em uso. Devolve o id."""
        target = self._alvo(rel)
        if ident is not None:
            path = self._versao(rel, ident)
            os.replace(path, path.with_suffix(FIXADA if fixada else ANTERIOR))
            return ident
        if not target.is_file():
            raise LookupError('não há save em uso para fixar')
        atual = sha256_file(target)
        history = self.root / '.pyretro-history' / rel
        for v in self.versoes(rel):
            if v['fixada'] and sha256_file(history / (v['id'] + FIXADA)) == atual:
                return v['id']  # já fixado: não duplica
        history.mkdir(parents=True, exist_ok=True)
        ident = str(time.time_ns())
        temporary = history / (ident + PART)
        shutil.copy2(target, temporary)
        os.replace(temporary, history / (ident + FIXADA))
        return ident

    def restaurar(self, rel, ident):
        """Põe uma versão guardada em uso. O save atual vai para o histórico, e a versão continua lá. Só mexe neste
        aparelho: a próxima sincronização envia, ou mostra conflito se a nuvem também mudou."""
        target = self._alvo(rel)
        data = self._versao(rel, ident).read_bytes()  # antes de guardar o atual: a poda pode levar justo esta
        if target.is_file():
            if sha256_file(target) == sha256_bytes(data):
                raise ValueError('esta versão já é a que está em uso')
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + PART)
        temporary.write_bytes(data)
        if target.is_file():
            self._keep_history(rel, target)
        os.replace(temporary, target)
        return {'path': rel, 'ok': True}

    def resolve(self, rel, choice, sha=None):
        """Resolve um conflito. `choice='local'`: a versão deste dispositivo vence e passa a substituir
        todas as cabeças. `choice='remote'`: baixa a cabeça `sha` (obrigatória se houver mais de uma) e a
        local vai para o histórico. Nada é apagado nos dois casos."""
        safe_relative(rel)
        manifests = self.manifests()
        heads = self.heads(manifests).get(rel, {})
        local = self.local_files().get(rel)
        if choice == 'local':
            if local is None:
                raise ValueError('não há versão local para manter')
            item = {'path': rel, 'action': 'push', 'local': local, 'baseline': None, 'heads': heads}
            return self.apply([item])[0]
        if choice == 'remote':
            if sha is None and len(heads) == 1:
                sha = next(iter(heads))
            if sha not in heads:
                raise ValueError('escolha uma das versões da nuvem')
            action='forget' if sha in self.deleted_heads(manifests) else 'pull'
            result = self.apply([{'path': rel, 'action': action, 'local': local, 'baseline': None, 'heads': {sha: heads[sha]}}])[0]
            if result['ok'] and action == 'pull' and len(heads) > 1:
                # Com duas versões na nuvem, só baixar não resolve: a escolhida precisa substituir a outra.
                return self.apply([{'path': rel, 'action': 'push', 'local': sha, 'baseline': None, 'heads': heads}])[0]
            return result
        raise ValueError('escolha desconhecida: ' + str(choice))

    def _next_at(self,manifests):
        seen=max((float(e.get('at',0)) for m in manifests.values() for e in m['files'].values() if isinstance(e,dict)),default=0)
        return max(self.now(),math.nextafter(seen,math.inf))

    def _forget_local(self,rel,expected):
        target=self.root/safe_relative(rel)
        if target.is_symlink() or not target.resolve().is_relative_to(self.root.resolve()):raise ValueError('arquivo fora da pasta de saves')
        actual=sha256_file(target) if target.is_file() else None
        if actual!=expected:raise Conflict('save mudou depois da prévia; nada foi esquecido localmente')
        if actual is not None:self._keep_history(rel,target)

    def forget(self,rel,expected_local,expected_heads):
        safe_relative(rel)
        if not self.path_filter(rel):raise ValueError('save fora deste grupo')
        manifests=self.manifests();heads=self.heads(manifests).get(rel,{})
        self._check_readable(self.unreadable)
        if self.unreadable:raise ValueError('manifesto ilegível de '+', '.join(sorted(self.unreadable))+'; nada foi esquecido, tente de novo')
        local=self.local_files().get(rel)
        if local!=expected_local or set(heads)!=set(expected_heads):raise Conflict('save ou nuvem mudou; confira a prévia novamente')
        if local is None and not heads:raise ValueError('save não encontrado')
        if local:
            _,error=self._upload_blob({'path':rel,'local':local,'heads':heads})
            if error:raise ValueError(error)
        marker=hashlib.sha256(('deleted:'+str(uuid.uuid4())).encode()).hexdigest()
        own=manifests.get(self.device) or {'version':2,'device':self.device,'generation':0,'files':{}}
        own['version']=2;own['files'][rel]={'sha256':marker,'size':0,'deleted':True,'base':sorted(set(heads)|({local} if local else set())),'at':self._next_at(manifests)}
        own['generation']=int(own.get('generation',0))+1
        self.storage.put(self._manifest_path(self.device),json.dumps(own).encode(),overwrite=True)
        self._forget_local(rel,local)
        baseline=self._baseline();baseline[rel]=marker;self._save_baseline(baseline)
        return {'path':rel,'action':'forget','ok':True}
