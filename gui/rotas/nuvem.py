"""Rotas de nuvem (antes na cadeia de `if` de gui/server.py). A trava de cada rota está no decorador."""
from __future__ import annotations

from pathlib import Path

from core import adb as adb_mod
from core import cloud_covers
from core import cloud_sync as cloud_sync_mod
from core import emu_saves as emu_saves_mod
from core import emu_sync as emu_sync_mod
from core import game_save_ids
from core import library as library_mod
from core import saves_conjunto as saves_conjunto_mod
from core import saves_painel as saves_painel_mod
from core import serials as serials_mod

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
        return h._json({'error': h._msg(error, "publicar na nuvem")}, 400)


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
        if body.get('pasta'):
            return h._json(cloud_sync_mod.resolve_pasta(cfg, body['pasta'], body.get('choice'), body.get('versoes'), group=body.get('group','saves')))
        return h._json({'ok': True, **cloud_sync_mod.resolve(cfg, body.get('path'), body.get('choice'), body.get('sha'), group=body.get('group','saves'))})
    except (ValueError, OSError) as error:
        return h._json({'error': h._msg(error, "sincronizar os saves")}, 400)


@rota("GET", "/api/saves/painel")
def saves_painel(h, parts, query):
    # Mais › Saves: sem nuvem, ou com ela fora do ar, ainda mostra (e deixa restaurar) o que está neste PC.
    cfg = srv.load_config()
    ligada, erro = cloud_sync_mod.enabled(cfg), None
    if ligada:
        try:
            return h._json({"enabled": True, "erro": None, **saves_painel_mod.painel(cfg)})
        except (ValueError, OSError) as error:
            erro = h._msg(error, "comparar os saves com a nuvem")
    try:
        return h._json({"enabled": ligada, "erro": erro, **saves_painel_mod.painel(cfg, nuvem=False)})
    except (ValueError, OSError) as error:
        return h._json({"error": h._msg(error, "ler os saves deste PC")}, 400)


@rota("GET", "/api/saves/versoes")
def saves_versoes(h, parts, query):
    try:
        motor = cloud_sync_mod.motor_local(srv.load_config(), query.get("group", ["saves"])[0])
        if query.get("pasta"):
            return h._json({"versoes": saves_conjunto_mod.listar(motor, query["pasta"][0])})
        return h._json({"versoes": motor.versoes(query.get("path", [""])[0])})
    except (ValueError, OSError) as error:
        return h._json({"error": h._msg(error, "listar as versões do save")}, 400)


@rota("POST", "/api/saves/fixar")
@rota("POST", "/api/saves/restaurar")
def saves_versao(h, parts, query):
    body = h._read_json_body()
    if srv.PLAY_SESSIONS.status().get("status") == "running":
        return h._json({"error": "feche o jogo aberto antes de mexer nos saves"}, 409)
    try:
        motor = cloud_sync_mod.motor_local(srv.load_config(), body.get("group", "saves"))
        if body.get("pasta"):
            if parts[-1] == "restaurar":
                return h._json(saves_conjunto_mod.restaurar(motor, body["pasta"], body.get("id")))
            ident = saves_conjunto_mod.fixar(motor, body["pasta"], body.get("id"), body.get("fixada") is not False)
            return h._json({"ok": True, "id": ident})
        if parts[-1] == "restaurar":
            return h._json(motor.restaurar(body.get("path"), body.get("id")))
        return h._json({"ok": True, "id": motor.fixar(body.get("path"), body.get("id"), body.get("fixada") is not False)})
    except LookupError as error:
        return h._json({"error": h._msg(error, "mexer nas versões do save")}, 404)
    except (ValueError, OSError) as error:
        return h._json({"error": h._msg(error, "mexer nas versões do save")}, 400)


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
        return h._json({"error": h._msg(e, "baixar os saves")}, 502)
    return h._json({"ok": True, "file": str(dest)})


# --- GET ---

@rota("GET", "/api/mobile/saves/game")
def mobile_saves_game(h, parts, query):
    game_id = query.get('id', [''])[0]
    if not game_id:
        return h._json({'error': 'id obrigatório'}, 400)
    cfg = srv.load_config()
    lib = library_mod.load_library(Path(cfg['pc']['library_root']).expanduser() / 'library.json')
    game = next((g for g in lib['games'] if g['id'] == game_id), None)
    if game is None:
        return h._json({'error': 'jogo não encontrado'}, 404)
    return h._json(game_save_ids.mapping(cfg, game))


@rota("GET", "/api/mobile/sync", prefixo=True)
def mobile_sync_x_get(h, parts, query):
    return h._json({'error':'Protocolo de saves encerrado. Atualize o app e use Saves na nuvem.'},410)


@rota("GET", "/api/emu_sync/sources")
def emu_sync_sources(h, parts, query):
    return h._json([{"code": k, "nome": v["nome"]} for k, v in emu_sync_mod.SOURCES.items()])


@rota("GET", "/api/cloud/snapshots")
def cloud_snapshots(h, parts, query):
    cfg = srv.load_config()
    if not cloud_sync_mod.enabled(cfg):
        return h._json({"enabled": False})
    try:
        store = cloud_sync_mod.storage(cfg)
        return h._json({"enabled": True, "latest": cloud_sync_mod.snapshots_mod.latest(store, "library"),
                           "versions": cloud_sync_mod.snapshots_mod.versions(store, "library")[:30],
                           "last_run": dict(cloud_sync_mod.LAST_SNAPSHOT),"library_sync":dict(cloud_sync_mod.LAST_LIBRARY),"covers":dict(cloud_covers.LAST)})
    except (ValueError, OSError) as error:
        return h._json({"error": h._msg(error, "sincronizar com a nuvem")}, 400)


@rota("GET", "/api/cloud/saves/status")
def cloud_saves_status(h, parts, query):
    cfg = srv.load_config()
    if not cloud_sync_mod.enabled(cfg):
        return h._json({"enabled": False})
    try:
        return h._json({"enabled": True, **cloud_sync_mod.status(cfg,include_same=query.get('all',[''])[0]=='1')})
    except (ValueError, OSError) as error:
        return h._json({"error": h._msg(error, "sincronizar com a nuvem")}, 400)


@rota("GET", "/api/emu_saves/list", prefixo=True, partes=4)
def emu_saves_list_x(h, parts, query):
    emu = parts[3]
    if emu not in emu_saves_mod.EMULATORS:
        return h._json({"error": "emulador desconhecido"}, 404)
    cfg = srv.load_config()
    index = serials_mod.build_index()
    local_names = emu_saves_mod.list_local(emu, cfg)
    android_ok = True
    try:
        remote_items = emu_saves_mod.list_remote(emu, cfg, index)
    except adb_mod.AdbError:
        remote_items = []
        android_ok = False
    for item in remote_items:
        item["in_pc"] = item["raw_name"] in local_names
    return h._json({"items": remote_items, "android_ok": android_ok})
