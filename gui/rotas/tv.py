"""Rotas de tv (antes na cadeia de `if` de gui/server.py). A trava de cada rota está no decorador."""
from __future__ import annotations

from pathlib import Path

from core import game_actions as game_actions_mod
from core import heavy_roms as heavy_mod
from core import library as library_mod
from core import library_activity
from core import logos as logos_mod
from core import pc_games as pc_games_mod
from core import play as play_mod
from core import playtime as playtime_mod
from core import recent as recent_mod
from core import rename_links as rename_links_mod
from core import rom_rename as rom_rename_mod
from core import saude as saude_mod
from core import sistemas as sistemas_mod
from core import tv as tv_mod
from core import tv_apps as tv_apps_mod
from core import tv_home as tv_home_mod
from core import tv_media as tv_media_mod
from core import tv_saves as tv_saves_mod

from rotas import rota, srv


@rota("POST", "/api/tv/playtime")
def tv_playtime(h, parts, query):
    body = h._read_json_body()
    try:
        key = h._tv_key(body.get('key'))
        minutes = body.get('minutes')
        if type(minutes) not in (int,float) or not 1 <= minutes <= 1440:
            raise ValueError('informe entre 1 e 1440 minutos')
        result = playtime_mod.record(srv.PLAYTIME_PATH, key, minutes * 60, source='manual', event=body.get('event'))
        selected=next((g for g in h._tv_catalog() if tv_home_mod.item_key(g)==key),None)
        if selected:
            library_activity.update(srv.load_config(),selected.get('id'),event=result['_events'][-1] if not body.get('event') else body['event'],seconds=minutes*60)
        return h._json(playtime_mod.public(result))
    except (ValueError, OSError) as error: return h._json({'error':h._msg(error, "registrar o tempo")}, 400)


@rota("POST", "/api/tv/saves", prefixo=True, partes=4)
def tv_saves_x(h, parts, query):
    # Escrita de saves pela ficha do modo TV: sempre guarda cópia antes
    # (core/tv_saves.py). Com jogo aberto o emulador regravaria por cima.
    body = h._read_json_body(); cfg = srv.load_config()
    code, label = body.get('code', ''), body.get('label', '')
    if not (cfg['systems'].get(code) or heavy_mod.load_heavy_systems(cfg).get(code)):
        return h._json({'error': 'sistema desconhecido'}, 404)
    if srv.PLAY_SESSIONS.status().get('status') == 'running':
        return h._json({'error': 'feche o jogo aberto antes de mexer nos saves'}, 409)
    dirs = (Path(cfg['pc']['saves_root']).expanduser(), Path(cfg['pc']['states_root']).expanduser(), cfg['pc']['backups_root'])
    try:
        if parts[3] == 'backup':
            return h._json(tv_saves_mod.backup(*dirs, code, label))
        if parts[3] == 'remove':
            return h._json(tv_saves_mod.remove(*dirs, code, label, body.get('name', ''), body.get('kind', ''), bool(body.get('legado'))))
        if parts[3] == 'restore':
            return h._json(tv_saves_mod.restore(*dirs, code, label, body.get('stamp', '')))
    except LookupError as error:
        return h._json({'error': h._msg(error, "mexer nos saves")}, 404)
    except (ValueError, OSError) as error:
        return h._json({'error': h._msg(error, "mexer nos saves")}, 400)
    return h._json({'error': 'ação desconhecida'}, 404)


@rota("POST", "/api/tv/media")
def tv_media(h, parts, query):
    try:
        key = h._tv_key(query.get('key',[''])[0])
        kind = query.get('kind',[''])[0]
        data = h.rfile.read(int(h.headers.get('Content-Length',0)))
        return h._json(tv_media_mod.install(srv.TV_MEDIA_ROOT, key, kind, data))
    except (ValueError,OSError) as error: return h._json({'error':h._msg(error, "salvar a mídia")}, 400)


@rota("POST", "/api/tv/favorite")
def tv_favorite(h, parts, query):
    body = h._read_json_body()
    try:
        if not (isinstance(body.get('key'), str) and body['key'] or
                isinstance(body.get('id'), str) and body['id'] or
                isinstance(body.get('code'), str) and body['code'] and isinstance(body.get('name'), str) and body['name']):
            raise ValueError('jogo não informado')
        def matches(game):
            if body.get('key'):
                return body['key'] == tv_home_mod.item_key(game)
            if body.get('id'):
                return game.get('id') == body['id'] and game.get('code') == body.get('code')
            return game.get('code') == body['code'] and game.get('romName') == body['name']

        selected = next((game for game in h._tv_catalog() if matches(game)), None)
        if selected is None:
            raise ValueError('jogo não encontrado no catálogo')
        key = tv_home_mod.item_key(selected)
        data = tv_home_mod.update(srv.TV_PREFS_PATH, key=key, favorite=body.get('favorite'))
        library_activity.update(srv.load_config(),selected.get('id'),favorite=body.get('favorite'))
    except ValueError as e:
        return h._json({'error': h._msg(e, "concluir a ação")}, 400)
    return h._json({**data, 'key': key})


@rota("POST", "/api/tv/preferences")
def tv_preferences(h, parts, query):
    body = h._read_json_body()
    try:
        if 'theme' not in body:
            raise ValueError('tema não informado')
        data = tv_home_mod.update(srv.TV_PREFS_PATH, theme=body['theme'])
    except ValueError as e:
        return h._json({'error': h._msg(e, "concluir a ação")}, 400)
    return h._json(data)


@rota("POST", "/api/tv/apps/launch")
def tv_apps_launch(h, parts, query):
    try:
        result = tv_apps_mod.launch(srv.load_config(), h._read_json_body().get('id'))
    except (OSError, ValueError) as e:
        return h._json({"error": h._msg(e, "abrir o app")}, 400)
    return h._json({"ok": True, **result})


@rota("POST", "/api/play/stop")
def play_stop(h, parts, query):
    # Fecha o jogo aberto (sessão do PyRetro e emuladores da tela de Apps): botão "Encerrar jogo" do
    # modo TV e atalho do Guide. Sem nada aberto responde normalmente (idempotente).
    session = srv.PLAY_SESSIONS.stop()
    failed = tv_apps_mod.stop()
    if session.get('stopError') or failed:
        return h._json({**session, 'apps': tv_apps_mod.running(),
                           'error': 'o emulador não respondeu ao pedido para fechar'}, 500)
    return h._json({**session, 'apps': tv_apps_mod.running()})


@rota("POST", "/api/play/focus")
def play_focus(h, parts, query):
    play_mod.focus_emulator()
    return h._json({'ok': True})


@rota("POST", "/api/play/start")
def play_start(h, parts, query):
    body = h._read_json_body()
    try:
        args = (body.get('emulator'),) if body.get('emulator') else ()
        session = srv.PLAY_SESSIONS.start(srv.load_config(), body.get("code"), body.get("name"), *args)
    except (OSError, ValueError) as e:
        return h._json({"error": h._msg(e, "abrir o jogo")}, 400)
    try:
        recent_mod.touch(srv.LAST_PLAYED_PATH, recent_mod.rom_key(body["code"], body["name"]))
    except OSError:
        pass
    return h._json(session)


@rota("POST", "/api/pc/launch")
def pc_launch(h, parts, query):
    body = h._read_json_body()
    try:
        found = h._pc_found(body.get("id"))
        if not found:
            return h._json({"error": "este jogo não está instalado na Steam/Heroic"}, 400)
        pc_games_mod.launch(found)
    except (OSError, ValueError) as e:
        return h._json({"error": h._msg(e, "abrir o jogo")}, 400)
    try:
        recent_mod.touch(srv.LAST_PLAYED_PATH, recent_mod.pc_key(body["id"]))
    except OSError:
        pass
    return h._json({"status": "launched", "store": found["store"]})


@rota("POST", "/api/settings")
def settings(h, parts, query):
    body = h._read_json_body()
    erro = srv.validar_settings_paths(body)
    if erro:
        return h._json({"error": erro}, 400)
    try:
        srv.write_settings_paths(body)
    except Exception as e:
        return h._json({"error": h._msg(e, "salvar as configurações")}, 500)
    return h._json({"ok": True})


# --- GET ---

@rota("GET", "/api/play/status")
def play_status(h, parts, query):
    return h._json({**srv.PLAY_SESSIONS.status(), 'apps': tv_apps_mod.running()})


@rota("GET", "/tv-media", prefixo=True, partes=3)
def tv_media_x(h, parts, query):
    try: return h._tv_media_file(tv_media_mod.resolve(srv.TV_MEDIA_ROOT, parts[1], parts[2]))
    except ValueError as error: return h._json({'error':h._msg(error, "abrir a mídia")}, 400)


@rota("GET", "/api/tv/key_aliases")
def tv_key_aliases(h, parts, query):
    # ROMs renomeadas no PC: o app Android migra favoritos/tempo/fixados.
    return h._json(rename_links_mod.load_aliases(srv.KEY_ALIASES_PATH))


@rota("GET", "/api/tv/saves")
def tv_saves(h, parts, query):
    # Ficha do modo TV: saves/estados do RetroArch deste jogo no PC. Só leitura.
    cfg = srv.load_config(); code = query.get('code', [''])[0]; label = query.get('label', [''])[0]
    if not (cfg['systems'].get(code) or heavy_mod.load_heavy_systems(cfg).get(code)):
        return h._json({'error': 'sistema desconhecido'}, 404)
    if not label or '/' in label or '\\' in label or label.startswith('.'):
        return h._json({'error': 'nome inválido'}, 400)
    return h._json({'items': rom_rename_mod.game_saves(Path(cfg['pc']['saves_root']).expanduser(),
                                                          Path(cfg['pc']['states_root']).expanduser(), code, label)})


@rota("GET", "/api/tv/saves/backups")
def tv_saves_backups(h, parts, query):
    cfg = srv.load_config(); code = query.get('code', [''])[0]; label = query.get('label', [''])[0]
    try:
        return h._json({'items': tv_saves_mod.list_backups(cfg['pc']['backups_root'], code, label)})
    except ValueError as error:
        return h._json({'error': h._msg(error, "listar as cópias de saves")}, 400)


@rota("GET", "/api/tv/playtime")
def tv_playtime_get(h, parts, query):
    return h._json({key:playtime_mod.public(value) for key,value in playtime_mod.load(srv.PLAYTIME_PATH).items()})


@rota("GET", "/api/tv/local")
def tv_local(h, parts, query):
    cfg = srv.load_config()
    lib = library_mod.load_library(Path(cfg["pc"]["library_root"]).expanduser() / "library.json")
    items = tv_mod.local_pc(cfg, lib) + tv_mod.local_roms(cfg, lib, srv.arcade_romname_dat('ARCADE'))
    return h._json(h._tv_annotate(sorted(items, key=lambda g: g['name'].lower())))


@rota("GET", "/api/tv/catalog")
def tv_catalog(h, parts, query):
    return h._json(h._tv_annotate(h._tv_catalog()))


@rota("GET", "/api/tv/systems")
def tv_systems(h, parts, query):
    # R1 (plano de 07/12/2026): cartões da tela Sistemas (core/sistemas.py). ?code=X devolve os ids do cartão (testes/app).
    cfg = srv.load_config()
    lib = library_mod.load_library(Path(cfg["pc"]["library_root"]).expanduser() / "library.json")
    lista = sistemas_mod.itens(h._tv_catalog(), lib)
    code = query.get("code", [""])[0]
    if code:
        try:
            membros = sistemas_mod.do_sistema(lista, code)
        except ValueError as error:
            return h._json({"error": h._msg(error, "concluir a ação")}, 400)
        return h._json({"code": code, "contagem": len(membros), "ids": sorted(g["id"] for g in membros if g.get("id"))})
    logos_mod.sincronizar_em_segundo_plano(cfg, srv.LOGOS_CACHE)
    srv.saude_em_segundo_plano()
    dados = sistemas_mod.sistemas(lista)
    selos = saude_mod.selos(saude_mod.resumo(saude_mod.ultimo(srv.SAUDE_DIR), h._tv_catalog(), lib["games"]))
    com_logo = logos_mod.disponiveis(srv.LOGOS_CACHE)
    for grupo in dados["grupos"]:
        for cartao in grupo["cartoes"]:
            cartao["temLogo"] = cartao["logo"] in com_logo
            if cartao["code"] in selos:
                cartao["saude"] = selos[cartao["code"]]
    return h._json(dados)


@rota("GET", "/api/tv/logos", prefixo=True, partes=4, se=lambda h, parts: parts[3].endswith('.svg'))
def tv_logos_x(h, parts, query):
    # R6: logo oficial do cartão, do cache do Drive (fora do Git); sem ele, 404 e a tela usa a silhueta.
    path = logos_mod.caminho(srv.LOGOS_CACHE, parts[3][:-4])
    return h._file(path or Path("/nonexistent"), "image/svg+xml")


@rota("GET", "/api/tv/home")
def tv_home(h, parts, query):
    return h._json(tv_home_mod.home(h._tv_catalog(), tv_apps_mod.catalog(srv.load_config()),
                                       tv_home_mod.load(srv.TV_PREFS_PATH), recent_mod.load(srv.LAST_PLAYED_PATH),
                                       playtime_mod.load(srv.PLAYTIME_PATH), srv.TV_MEDIA_ROOT))


@rota("GET", "/api/tv/preferences")
def tv_preferences_get(h, parts, query):
    return h._json(tv_home_mod.load(srv.TV_PREFS_PATH))


@rota("GET", "/api/tv/apps")
def tv_apps(h, parts, query):
    return h._json(tv_apps_mod.catalog(srv.load_config()))


@rota("GET", "/api/play/options")
def play_options(h, parts, query):
    try:
        code = query.get("code", [""])[0]
        name = query.get("name", [""])[0]
        options = play_mod.candidates(srv.load_config(), code, name)
        launcher = play_mod.LAUNCHER
        return h._json({"options": options, "launcher": launcher.is_file(), "emulators": play_mod.emulators(code)})
    except (OSError, ValueError) as e:
        return h._json({"error": h._msg(e, "ler as opções do jogo")}, 400)


@rota("GET", "/api/pc/options")
def pc_options(h, parts, query):
    try:
        cfg, game = h._library_game(query.get("id", [""])[0])
        found = pc_games_mod.find(cfg, game)
    except ValueError as e:
        return h._json({"error": h._msg(e, "ler as opções do jogo")}, 400)
    result = {"available": bool(found), "store": found["store"] if found else None}
    if not found and game['plataforma'] in (game_actions_mod.REMOTE_PLATFORMS | game_actions_mod.STORE_PLATFORMS):
        apps = tv_apps_mod.catalog(cfg)
        remote = game_actions_mod.remote_option(game['plataforma'], apps)
        if remote:
            result['remote'] = remote
        store = game_actions_mod.store_option(game['plataforma'], apps)
        if store:
            result['store_app'] = store
    return h._json(result)


@rota("GET", "/api/settings")
def settings_get(h, parts, query):
    cfg = srv.load_config()
    return h._json({"pc": cfg.get("pc", {}), "android": cfg.get("android", {})})
