"""Sincronização de saves e snapshots pela camada de nuvem, a partir do `config.toml`.

`[cloud]` (opcional; sem ele nada sobe):
    remote   = "drive:Jogos/PyRetro-Nuvem"   # qualquer remoto do rclone ou pasta local
    device   = "pc"                           # nome deste dispositivo
    saves_dir = "~/Games/PyRetro/Saves"       # padrão: a pasta de saves em vigor
"""
import json
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from core import cloud as cloud_mod
from core import cloud_saves as cloud_saves_mod
from core import cloud_snapshots as snapshots_mod
from core import library_journal as journal_mod
from core import file_lock, saves_conjunto

EXCLUDE = ('runtime-logs',)
log = logging.getLogger('pyretro')


def is_state(path):
    return bool({'states', 'sstates', 'savestates', 'statesaves', 'ppsspp_state'} & set(path.lower().split('/')[:-1]))


def enabled(cfg):
    return bool((cfg.get('cloud') or {}).get('remote'))


def aparelho(cfg):
    """Nome deste PC nos arquivos da nuvem."""
    return (cfg.get('cloud') or {}).get('device') or 'pc'


def storage(cfg):
    if not enabled(cfg):
        raise ValueError('nuvem não configurada: falta [cloud] remote no config.toml')
    return cloud_mod.RcloneStorage(cfg['cloud']['remote'])


def saves_root(cfg):
    section = cfg.get('cloud') or {}
    if section.get('saves_dir'):
        return Path(section['saves_dir']).expanduser()
    return Path(cfg['pc']['saves_root']).expanduser().parent


def auto(cfg):
    """Sincronizar sozinho ao terminar o download de um jogo e ao fechá-lo (`[cloud] auto = true`; desligado por padrão)."""
    return enabled(cfg) and bool((cfg.get('cloud') or {}).get('auto'))


def saves(cfg, store=None):
    return cloud_saves_mod.CloudSaves(store or storage(cfg), aparelho(cfg), saves_root(cfg),
                                      group='saves', exclude=EXCLUDE, path_filter=lambda path: not is_state(path))


def engines(cfg, store=None):
    store = store or storage(cfg)
    device = aparelho(cfg)
    return [saves(cfg, store), cloud_saves_mod.CloudSaves(store, device, saves_root(cfg), group=f'states/{device}',
                                                        exclude=EXCLUDE, path_filter=is_state)]


# Última leitura dos manifestos de saves (prévia ou sincronização): {'at', 'unreadable': [{'group', 'device'}]}.
# O Diagnóstico mostra os ilegíveis (revisão da rodada 1, #4); antes só iam para o log, item a item.
LAST_SAVES = {}


def _ilegiveis(engines_):
    return sorted(({'group': e.group, 'device': d} for e in engines_ for d in e.unreadable),
                  key=lambda i: (i['group'], i['device']))


def _lembrar_manifestos(engines_):
    # Troca o dict inteiro (quem lê usa `cloud_sync.LAST_SAVES` na hora): um GET do Diagnóstico no meio não vê
    # um dict vazio (revisão r3, B4).
    global LAST_SAVES
    LAST_SAVES = {'at': time.time(), 'unreadable': _ilegiveis(engines_)}


def pendencias(cfg, horas=24, now=time.time):
    """O que este PC ainda não enviou há mais de `horas`, olhando só o disco: {'biblioteca': n, 'saves': n}."""
    limite = now() - horas * 3600
    biblioteca = journal_mod.Journal.parados(library_file(cfg).with_name('library-journal.db'), limite)
    pendente = _pending_file(cfg)  # mudança que nem entrou no diário
    if pendente.is_file() and pendente.stat().st_mtime < limite:
        biblioteca += 1
    return {'biblioteca': biblioteca,
            'saves': sum(len(engine.parados(limite)) for engine in engines(cfg, object()))}


def planos(cfg, store=None, include_same=False):
    """(motores, prévias). Saves e estados ao mesmo tempo: a leitura do Drive é a parte lenta."""
    todos = engines(cfg, store)
    with ThreadPoolExecutor(max_workers=len(todos)) as pool:
        lidos = list(pool.map(lambda engine: engine.plan(include_same), todos))
    _lembrar_manifestos(todos)
    return todos, lidos


def motor_local(cfg, group):
    """O motor de um grupo para mexer só nas versões deste aparelho (fixar, restaurar): não fala com a nuvem."""
    engine = next((e for e in engines(cfg, object()) if e.group == group), None)
    if engine is None:
        raise ValueError('grupo de saves inválido')
    return engine


def status(cfg, store=None, include_same=False):
    """Prévia da sincronização: contagem por ação, a lista (conflitos primeiro) e os manifestos ilegíveis
    (`unreadable`: [{'group', 'device'}]; com eles, baixar e esquecer ficam bloqueados)."""
    todos, lidos = planos(cfg, store, include_same)
    items = [{**item, 'group': engine.group} for engine, lido in zip(todos, lidos) for item in lido]
    counts = {}
    for item in items:
        counts[item['action']] = counts.get(item['action'], 0) + 1
    order = {'conflict': 0, 'pull': 1, 'push': 2, 'same': 3}
    return {'counts': counts, 'items': sorted(items, key=lambda i: (order.get(i['action'], 9), i['path'])),
            'unreadable': _ilegiveis(todos)}


def sync(cfg, store=None):
    """Aplica pulls e pushes; conflitos ficam pendentes para o usuário."""
    todos = engines(cfg, store)
    try:
        results = [{**row, 'group': engine.group} for engine in todos for row in engine.apply()]
    finally:
        _lembrar_manifestos(todos)  # também quando o manifesto deste aparelho é ilegível e a rodada para
    errors = [r for r in results if not r['ok'] and not r.get('conflict')]
    for row in errors:  # a sincronização automática não tem tela: sem isto o erro sumia
        log.warning('save não sincronizado: %s (%s)', row['path'], row.get('error'))
    return {'results': results, 'conflicts': [r for r in results if r.get('conflict')], 'errors': errors}


def resolve(cfg, path, choice, sha=None, store=None, group='saves'):
    engine = next((e for e in engines(cfg, store) if e.group == group), None)
    if engine is None:
        raise ValueError('grupo de saves inválido')
    return engine.resolve(path, choice, sha)


def resolve_pasta(cfg, pasta, choice, versoes=None, store=None, group='saves'):
    """Conflito de um save de PSP: a pasta inteira de um lado só (core/saves_conjunto.py)."""
    engine = next((e for e in engines(cfg, store) if e.group == group), None)
    if engine is None:
        raise ValueError('grupo de saves inválido')
    return saves_conjunto.resolver(engine, pasta, choice, versoes)


def forget(cfg,path,expected_local,expected_heads,store=None,group='saves'):
    engine=next((e for e in engines(cfg,store) if e.group==group),None)
    if engine is None:raise ValueError('grupo de saves inválido')
    return engine.forget(path,expected_local,expected_heads)


# --- Biblioteca e Backups: snapshot direto na nuvem (sem Insync) --------------------------
LAST_SNAPSHOT = {}
_timer = None
_timer_lock = threading.Lock()


def library_file(cfg):
    return Path(cfg['pc']['library_root']).expanduser() / 'library.json'


def journal(cfg):
    """Diário de mudanças da Biblioteca (SQLite ao lado do library.json)."""
    return journal_mod.Journal(library_file(cfg).with_name('library-journal.db'), aparelho(cfg))


def _pending_file(cfg):
    """Estado anterior à primeira mudança que o diário não conseguiu registrar; só existe enquanto há pendência."""
    return library_file(cfg).with_name('library-journal-pendente.json')


def _read_pending(path):
    """(há pendência?, estado anterior). Pendência corrompida sai do caminho, sem ser apagada."""
    try:
        return True, json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return False, None
    except ValueError:
        log.exception('pendência do diário ilegível, guardada em %s.ilegivel', path)
        path.replace(path.with_name(path.name + '.ilegivel'))
        return False, None


def record_library_change(cfg, before, after):
    """Chamado a cada gravação da Biblioteca: registra o que mudou no diário local (sem rede).

    Se o diário falhar (banco travado, disco cheio), o estado anterior fica em disco e a próxima gravação, ou a próxima
    rodada de sincronização, registra tudo desde ele: a mudança não some calada."""
    if not enabled(cfg):
        return
    pending = _pending_file(cfg)
    waiting, older = _read_pending(pending)
    base = older if waiting else before
    try:
        journal(cfg).record(base, after)
    except Exception:
        if not waiting:  # fica o estado mais antigo ainda não registrado
            temporary = pending.with_name(pending.name + '.tmp')
            temporary.write_text(json.dumps(base, ensure_ascii=False), encoding='utf-8')
            temporary.replace(pending)
        raise
    pending.unlink(missing_ok=True)


def flush_pending(cfg):
    """Registra o que ficou pendente (chamar com a trava da Biblioteca). Devolve True se havia pendência."""
    waiting, older = _read_pending(_pending_file(cfg))
    if waiting:
        from core import library as library_mod
        record_library_change(cfg, older, library_mod.load_library(library_file(cfg)))
    return waiting


def emitir_adds_faltantes(cfg):
    """Anota no diário um `add` para cada jogo da Biblioteca que nunca teve `add` (os que vieram de edição direta do arquivo
    ou de antes do diário): sem ele o celular recebe só `set` de campos e nunca cria o jogo. Só anota; quem chama publica."""
    path = library_file(cfg)
    diary = journal(cfg)
    from core import library as library_mod
    with file_lock.exclusive(path):
        library = library_mod.load_library(path)
        com_add = {r['game_id'] for r in diary.rows(0, origin='local') if r['op'] == 'add'}
        sem = {g['id'] for g in library['games']} - com_add
        antes = {**library, 'games': [g for g in library['games'] if g['id'] not in sem]}
        return diary.record(antes, library)


def emitir_removes_faltantes(cfg, conhecidos=()):
    """Anota um `remove` para cada jogo que o diário ainda dá como vivo (último `add` sem `remove`) ou que os aparelhos
    reportam em `conhecidos`, mas que já não está na Biblioteca: fusões e limpezas feitas antes do gancho do diário deixaram
    "fantasmas" no celular (cards que contam em filtros e no Sortear). Só anota; quem chama publica."""
    path = library_file(cfg)
    diary = journal(cfg)
    from core import library as library_mod
    with file_lock.exclusive(path):
        library = library_mod.load_library(path)
        vivos = {}
        for r in diary.rows(0, origin='local'):
            if r['op'] == 'add':
                vivos[r['game_id']] = True
            elif r['op'] == 'remove':
                vivos[r['game_id']] = False
        fantasmas = ({i for i, v in vivos.items() if v} | set(conhecidos)) - {g['id'] for g in library['games']}
        fantasmas -= {i for i, v in vivos.items() if v is False}
        depois = {**library, 'games': library['games'] + [{'id': i} for i in sorted(fantasmas)]}
        return diary.record(depois, library)


def instalar_diario(load_config=None):
    """Registra no processo atual o gancho que anota no diário cada gravação do library.json real.

    O servidor faz isso sozinho; ferramentas e comandos da CLI (processos à parte) chamam esta função, senão a mudança
    que gravam nunca entra no diário e o celular não a recebe. Idempotente: não duplica nem se o servidor já registrou."""
    from core import library as library_mod
    if any(getattr(h, 'pyretro_diario', False) for h in library_mod.AFTER_SAVE_DIFF):
        return False
    if load_config is None:
        import retrosync
        load_config = retrosync.load_config

    def gancho(path, before, after):
        cfg = load_config()
        if Path(path).resolve() == library_file(cfg).resolve():
            record_library_change(cfg, before, after)
    gancho.pyretro_diario = True
    library_mod.AFTER_SAVE_DIFF.append(gancho)
    return True


def publish_snapshots(cfg, store=None):
    """Envia as mudanças novas da Biblioteca (diário) e os arquivos novos dos Backups. O arquivo inteiro só
    vai como snapshot de compactação: o primeiro, a cada 24 h ou depois de muitas mudanças."""
    store = store or storage(cfg)
    result = publish_library(cfg, store)
    result['backups'] = snapshots_mod.publish_tree(store, Path(cfg['pc']['backups_root']).expanduser())
    return result


def publish_library(cfg, store=None):
    store = store or storage(cfg)
    from core import cloud_catalog
    cloud_catalog.publish_arcade(cfg,store)
    result = {}
    path = library_file(cfg)
    if path.is_file():
        diary = journal(cfg)
        result['journal'] = diary.publish(store)
        latest = snapshots_mod.latest(store, 'library')
        stale = latest is None or 'journal' not in latest or (time.time() - float(latest.get('at', 0))) > 24 * 3600 or diary.count() - int(latest.get('journal_count', 0)) > 2000
        if stale:
            with file_lock.exclusive(path):
                data = path.read_bytes()
                checkpoint = {'journal_count': diary.count(), 'journal': diary.export_state()}
            result['library'] = snapshots_mod.publish_bytes(store, 'library', data, keep=int((cfg.get('cloud') or {}).get('keep', 30)), extra=checkpoint)
    return result


def pull_library(cfg, store=None):
    """Junta na Biblioteca local as mudanças de outros dispositivos (por jogo e campo, vence a mais recente)."""
    from core import library as library_mod
    path = library_file(cfg)
    diary = journal(cfg)
    fetched = diary.fetch(store or storage(cfg))
    with file_lock.exclusive(path):
        flush_pending(cfg)  # o que é daqui e não entrou no diário vai antes das mudanças de fora
        _, applied = diary.pull(fetched, library_mod.load_library(path),
                                      save=lambda merged: library_mod.save_library(path, merged, hooks=False))
    return {'applied': applied, **({'unreadable': diary.unreadable} if diary.unreadable else {})}


LAST_LIBRARY = {}
_library_sync_lock = threading.Lock()


def sync_library(cfg, store=None):
    """Rotina leve: diário e compactação, sem varrer Backups nem transportar saves."""
    if not _library_sync_lock.acquire(blocking=False):
        return {'busy': True}
    try:
        store = store or storage(cfg)
        out = {**pull_library(cfg, store), **publish_library(cfg, store), 'at': time.time(), 'ok': True}
        LAST_LIBRARY.clear(); LAST_LIBRARY.update(out)
        return out
    except Exception as error:
        LAST_LIBRARY.clear(); LAST_LIBRARY.update(ok=False, error=str(error), at=time.time())
        raise
    finally:
        _library_sync_lock.release()


class LibraryPoller:
    """Uma rotina do servidor: início, pós-jogo e a cada cinco minutos; sem jobs do Codex."""
    def __init__(self, load_config, interval=300):
        self.load_config, self.interval = load_config, interval
        self.stopped, self.wake = threading.Event(), threading.Event()
        self.thread = None

    def start(self):
        if self.thread is not None:
            return
        def run():
            while not self.stopped.is_set():
                try:
                    cfg = self.load_config()
                    if enabled(cfg):
                        sync_library(cfg)
                except Exception as error:  # a próxima tentativa preserva a fila
                    LAST_LIBRARY.update(ok=False, error=str(error), at=time.time())
                    log.warning('sincronização da Biblioteca falhou; tenta de novo em %ss', self.interval, exc_info=True)
                self.wake.wait(self.interval); self.wake.clear()
        self.thread = threading.Thread(target=run, daemon=True, name='pyretro-library')
        self.thread.start()

    def trigger(self):
        self.wake.set()

    def stop(self):
        self.stopped.set(); self.wake.set()


def schedule_library_snapshot(load_config, delay=30):
    """Chamado a cada gravação da Biblioteca: junta várias gravações seguidas em um envio só."""
    global _timer

    def run():
        try:
            cfg = load_config()
            if enabled(cfg):
                LAST_SNAPSHOT.clear(); LAST_SNAPSHOT.update(sync_library(cfg), ok=True)
        except Exception as error:  # noqa: BLE001 - erro de rede não pode derrubar o servidor
            LAST_SNAPSHOT.clear(); LAST_SNAPSHOT.update(ok=False, error=str(error))
            log.warning('envio da Biblioteca para a nuvem falhou', exc_info=True)

    with _timer_lock:
        if _timer is not None:
            _timer.cancel()
        _timer = threading.Timer(delay, run); _timer.daemon = True; _timer.start()


if __name__ == '__main__':
    import argparse
    import json
    import retrosync
    parser = argparse.ArgumentParser(description='Nuvem: saves e snapshots.')
    parser.add_argument('command', choices=['status', 'sync', 'publish', 'versions', 'restore-library'])
    parser.add_argument('--version')
    args = parser.parse_args()
    cfg = retrosync.load_config()
    if args.command == 'status':
        print(json.dumps(status(cfg)['counts']))
    elif args.command == 'sync':
        out = sync(cfg); print(json.dumps({'errors': out['errors'], 'conflitos': len(out['conflicts'])}, ensure_ascii=False))
    elif args.command == 'publish':
        print(json.dumps(publish_snapshots(cfg), ensure_ascii=False))
    elif args.command == 'versions':
        for row in snapshots_mod.versions(storage(cfg), 'library'):
            print(row['stamp'], row['sha12'], row['size'])
    else:
        print(snapshots_mod.restore(storage(cfg), 'library', library_file(cfg), args.version))
