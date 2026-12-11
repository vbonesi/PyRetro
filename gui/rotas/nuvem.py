"""Rotas POST de nuvem (antes na cadeia de `if` de gui/server.py). A trava de cada rota está no decorador."""
from __future__ import annotations

from core import adb as adb_mod
from core import cloud_sync as cloud_sync_mod
from core import emu_saves as emu_saves_mod

from rotas import rota, srv


@rota("POST", "/api/mobile/sync", prefixo=True)
def mobile_sync_x(h, parts, query):
    return h._json({'error':'Protocolo de saves encerrado. Atualize o app e use Saves na nuvem.'},410)


@rota("POST", "/api/cloud/snapshots/publish")
def cloud_snapshots_publish(h, parts, query):
    cfg = srv.load_config()
    if not cloud_sync_mod.enabled(cfg):
        return h._json({'error': 'nuvem não configurada'}, 400)
    try:
        return h._json({'ok': True, **cloud_sync_mod.publish_snapshots(cfg)})
    except (ValueError, OSError) as error:
        return h._json({'error': str(error)}, 400)


@rota("POST", "/api/cloud/saves/sync")
@rota("POST", "/api/cloud/saves/resolve")
@rota("POST", "/api/cloud/saves/forget")
def cloud_saves(h, parts, query):
    cfg = srv.load_config(); body = h._read_json_body()
    if not cloud_sync_mod.enabled(cfg):
        return h._json({'error': 'nuvem não configurada'}, 400)
    if srv.PLAY_SESSIONS.status().get('status') == 'running':
        return h._json({'error': 'feche o jogo aberto antes de sincronizar os saves'}, 409)
    try:
        if parts[-1] == 'sync':
            return h._json({'ok': True, **cloud_sync_mod.sync(cfg)})
        if parts[-1]=='forget':
            if body.get('confirm')!='Esquecer este save: '+str(body.get('path')):raise ValueError('confirmação diferente da exibida')
            return h._json(cloud_sync_mod.forget(cfg,body.get('path'),body.get('expectedLocal'),body.get('expectedHeads',[]),group=body.get('group','saves')))
        return h._json({'ok': True, **cloud_sync_mod.resolve(cfg, body.get('path'), body.get('choice'), body.get('sha'), group=body.get('group','saves'))})
    except (ValueError, OSError) as error:
        return h._json({'error': str(error)}, 400)


@rota("POST", "/api/backup_config")
def backup_config(h, parts, query):
    target = query.get("target", ["all"])[0]
    apply = query.get("apply", ["0"])[0] == "1"
    job_id = srv._start_job(lambda emit: srv.run_backup_config_job(emit, target, apply))
    return h._json({"job": job_id})


@rota("POST", "/api/emu_sync")
def emu_sync(h, parts, query):
    source = query.get("source", ["all"])[0]
    apply = query.get("apply", ["0"])[0] == "1"
    worker = srv.run_emu_sync_job if not apply else srv._run_exclusive_log_job
    if apply:
        job_id = srv._start_job(lambda emit: worker(srv.run_emu_sync_job, emit, source, apply))
    else:
        job_id = srv._start_job(lambda emit: worker(emit, source, apply))
    return h._json({"job": job_id})


@rota("POST", "/api/emu_saves/pull")
def emu_saves_pull(h, parts, query):
    body = h._read_json_body()
    emu, item = body.get("emu", ""), body.get("item")
    if emu not in emu_saves_mod.EMULATORS:
        return h._json({"error": "emulador desconhecido"}, 404)
    if not item:
        return h._json({"error": "item vazio"}, 400)
    cfg = srv.load_config()
    try:
        dest = emu_saves_mod.pull_item(emu, item, cfg)
    except adb_mod.AdbError as e:
        return h._json({"error": str(e)}, 502)
    return h._json({"ok": True, "file": str(dest)})
