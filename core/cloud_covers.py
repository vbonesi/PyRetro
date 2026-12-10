"""Capas exibidas: blobs imutáveis e ponteiro por identidade, sem varredura do acervo."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import logging
from pathlib import Path
import threading
from core import cloud

MAX_BYTES=8*1024*1024
# Fila e memória do que já foi visto. A fila é folgada porque o navegador agora guarda as capas (não pede de novo).
MAX_PENDING=500
MAX_DONE=10000
log=logging.getLogger('pyretro')
_pool=ThreadPoolExecutor(max_workers=2,thread_name_prefix='pyretro-cover')
_pending=set()
_completed={}
_lock=threading.Lock()
_library_cache={}
_library_lock=threading.Lock()
LAST={}


def item_path(identity):
    if not isinstance(identity,str) or not 0<len(identity)<=1024:
        raise ValueError('identidade de capa inválida')
    return 'capas/items/'+hashlib.sha256(identity.encode()).hexdigest()+'.json'


def publish(storage,identity,data):
    if not 0<len(data)<=MAX_BYTES:
        raise ValueError('capa vazia ou grande demais')
    sha=hashlib.sha256(data).hexdigest();blob='capas/blobs/'+sha
    try:storage.put(blob,data)
    except cloud.Exists:
        if storage.get(blob)!=data:raise ValueError('capa remota divergente')
    pointer={'sha256':sha,'size':len(data)};path=item_path(identity)
    try:previous=json.loads(storage.get(path))
    except cloud.NotFound:previous=None
    if previous!=pointer:storage.put(path,json.dumps(pointer).encode(),overwrite=True)
    return pointer


def get(storage,identity):
    pointer=json.loads(storage.get(item_path(identity)));sha=pointer['sha256']
    if not isinstance(sha,str) or len(sha)!=64 or any(c not in 'abcdef0123456789' for c in sha):raise ValueError('hash de capa inválido')
    data=storage.get('capas/blobs/'+sha)
    if not 0<len(data)<=MAX_BYTES or len(data)!=pointer['size'] or hashlib.sha256(data).hexdigest()!=sha:raise ValueError('capa não confere')
    return data


def _mtime(path):
    try:return Path(path).stat().st_mtime_ns
    except OSError:return 0


def _done(stamp):
    with _lock:return stamp in _completed


def _mark(stamp):
    with _lock:
        _completed[stamp]=True
        while len(_completed)>MAX_DONE:_completed.pop(next(iter(_completed)))


def _library(path):
    """(Biblioteca, índice por nome de ROM), relidos só quando o arquivo muda. Só leitura."""
    from core import library
    with _library_lock:
        stamp=(str(path),_mtime(path))
        if _library_cache.get('stamp')!=stamp:
            data=library.load_library(path)
            _library_cache.update(stamp=stamp,library=data,index=library.index_by_rom_name(data))
        return _library_cache['library'],_library_cache['index']


def _send(cfg,identity,source):
    from core import cloud_sync
    stamp=('envio',identity,str(source),_mtime(source))
    if _done(stamp):return
    if Path(source).stat().st_size>MAX_BYTES:
        # Marcada como vista: senão o arquivo inteiro era relido a cada exibição só para ser recusado.
        log.warning('capa grande demais para a nuvem: %s',source)
    else:
        publish(cloud_sync.storage(cfg),identity,Path(source).read_bytes())
        LAST.update(ok=True)
    _mark(stamp)


def _request(cfg,key,path,resolve):
    """A requisição de imagem só faz dois `stat`: a Biblioteca e a rede ficam no worker (fila limitada)."""
    from core import cloud_sync
    if not cloud_sync.enabled(cfg) or not Path(path).is_file():return
    library_file=cloud_sync.library_file(cfg)
    stamp=(*key,str(path),_mtime(path),_mtime(library_file))
    with _lock:
        if stamp in _pending or stamp in _completed or len(_pending)>=MAX_PENDING:return
        _pending.add(stamp)
    def run():
        try:
            for identity,source in resolve(*_library(library_file)):
                _send(cfg,identity,source)
            _mark(stamp)
        except Exception as error:
            LAST.update(ok=False,error=str(error));log.warning('publicação de capa falhou: %s',path,exc_info=True)
        finally:
            with _lock:_pending.discard(stamp)
    _pool.submit(run)


def displayed_rom(cfg,code,name,path):
    def resolve(_lib,index):
        from core import library, recent
        game=library.find_for_rom(index,name,code)
        identity=game['id'] if game else recent.rom_key(code,name)
        canonical=Path(cfg['pc']['library_root']).expanduser()/game['capa'] if game and game.get('capa') else None
        return [(identity,canonical if canonical and canonical.is_file() else path)]
    _request(cfg,('rom',code,name),path,resolve)


def displayed_library(cfg,relative,path):
    def resolve(lib,_index):
        return [(game['id'],path) for game in lib['games'] if game.get('capa')==relative]
    _request(cfg,('biblioteca',relative),path,resolve)
