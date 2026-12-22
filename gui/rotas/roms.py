"""Rotas de roms (antes na cadeia de `if` de gui/server.py). A trava de cada rota está no decorador."""
from __future__ import annotations

from pathlib import Path
import json
import queue
import subprocess
import threading
import urllib.request

from core import adb as adb_mod
from core import covers as covers_mod
from core import heavy_roms as heavy_mod
from core import launchbox as launchbox_mod
from core import library as library_mod
from core import mobile_roms as mobile_roms_mod
from core import organize as organize_mod
from core import removal as removal_mod
from core import rom_rename as rom_rename_mod
from core import sanitize as sanitize_mod
from core import saude as saude_mod
from core import screenscraper as screenscraper_mod
from core import sortear as sortear_mod
from core import switch_upload as switch_upload_mod

from rotas import rota, srv


@rota("POST", "/api/storage/removal-apply")
def storage_removal_apply(h, parts, query):
    try:
        return h._json({'ok': True, **srv._removal_apply(srv.load_config(), h._read_json_body())})
    except removal_mod.Blocked as error:
        return h._json({'error': h._msg(error, "remover a ROM")}, 409)
    except (ValueError, LookupError, OSError) as error:
        return h._json({'error': h._msg(error, "remover a ROM")}, 400)


@rota("GET", "/api/saude")
def saude_get(h, parts, query):
    lib = library_mod.load_library(Path(srv.load_config()["pc"]["library_root"]).expanduser() / "library.json")
    return h._json(saude_mod.resumo(saude_mod.ultimo(srv.SAUDE_DIR), h._tv_catalog(), lib["games"]))


@rota("POST", "/api/saude")
def saude_conferir(h, parts, query):
    return h._json({"job": srv._start_job(srv.run_saude_job)})


@rota("POST", "/api/heavy_catalog")
def heavy_catalog(h, parts, query):
    job_id = srv._start_job(srv.run_heavy_catalog_job)
    return h._json({"job": job_id})


@rota("POST", "/api/sanitize_names")
def sanitize_names(h, parts, query):
    target = query.get("target", ["all"])[0]
    apply = query.get("apply", ["0"])[0] == "1"
    job_id = srv._start_job(lambda emit: srv.run_sanitize_names_job(emit, target, apply))
    return h._json({"job": job_id})


@rota("POST", "/api/rebuild_playlist", prefixo=True, partes=3)
def rebuild_playlist_x(h, parts, query):
    code = parts[2]
    target = query.get("target", ["all"])[0]
    apply = query.get("apply", ["0"])[0] == "1"
    job_id = srv._start_job(lambda emit: srv.run_rebuild_playlist_job(emit, code, target, apply))
    return h._json({"job": job_id})


@rota("POST", "/api/switch/upload")
def switch_upload(h, parts, query):
    body = h._read_json_body(); cfg = srv.load_config()
    entry, nome = str(body.get("entry", "")), str(body.get("nome", "")).strip()
    genero = (str(body.get("genero") or "").strip() or None)
    downloads = srv._organize_sources(cfg)["downloads"]
    if not entry or not switch_upload_mod.nome_do_jogo(nome or entry):
        return h._json({"error": "item ou nome inválido"}, 400)
    library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"

    def library_update(fn):
        with srv._library_transaction(library_path):
            library = library_mod.load_library(library_path)
            fn(library)
            library_mod.save_library(library_path, library)

    def worker(emit):
        try:
            r = switch_upload_mod.upload(downloads, entry, nome or entry, cfg, srv._organize_trash(cfg),
                                         library_update, genero=genero, emit=emit)
            emit({"type": "system_done", "result": {"ok": True, "message":
                  f"{r['pasta']}: {r['arquivos']} arquivo(s) no Drive; capa {'ok' if r.get('capa') else 'não achada'}; "
                  f"gênero {r.get('genero') or 'não achado (defina no ✎)'}"}})
        except (ValueError, LookupError, OSError, subprocess.SubprocessError) as e:
            emit({"type": "system_done", "result": {"ok": False, "message": h._msg(e, "enviar ao Switch")}})

    if not srv._transfer_lock.acquire(blocking=False):
        return h._json({"error": "já existe uma transferência/sincronização em andamento"}, 409)
    srv._transfer_lock.release()
    return h._json({"job": srv._start_job(worker)})


@rota("POST", "/api/organize/discard")
def organize_discard(h, parts, query):
    body = h._read_json_body(); cfg = srv.load_config()
    source, _, rest = str(body.get("id", "")).partition("/")
    name = rest.partition("::")[0]
    folder = srv._organize_sources(cfg).get(source)
    if folder is None or not name or "/" in name or name.startswith(".") or not (folder / name).is_file():
        return h._json({"error": "item desconhecido"}, 404)
    try:
        srv._organize_trash(cfg)(folder / name)
    except OSError as e:
        return h._json({"error": h._msg(e, "descartar")}, 400)
    return h._json({"ok": True})


@rota("POST", "/api/organize/move", se=lambda h, parts: h._organize_v2_body())
def organize_move_v2(h, parts, query):
    # Origem: pasta de organizar ou Downloads; sobrescreve no destino (o antigo vai para a
    # lixeira), tenta capa (imagem ao lado ou nome exato) e gênero. Compactado esvaziado e a
    # imagem usada vão para a lixeira.
    body = h._read_json_body(); cfg = srv.load_config()
    item_id, code = str(body.get("id", "")), body.get("code")
    if code not in cfg["systems"] and code not in cfg.get("heavy_systems", {}):
        return h._json({"error": "sistema desconhecido"}, 404)
    roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
    sources = srv._organize_sources(cfg)
    ext_index = organize_mod.build_ext_index(cfg["systems"], cfg.get("heavy_systems", {}))
    before = next((i for i in organize_mod.scan(roms_root, list(sources.items()), ext_index) if i["id"] == item_id), None)
    if before is None:
        return h._json({"error": "o item não está mais na pasta; atualize a lista"}, 404)
    if code not in [c["code"] for c in before["candidates"]]:
        return h._json({"error": "esse sistema não abre este formato"}, 400)
    trash = srv._organize_trash(cfg)
    try:
        result = organize_mod.organize(roms_root, sources, item_id, code, trash)
    except LookupError as e:
        return h._json({"error": h._msg(e, "organizar")}, 404)
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        return h._json({"error": h._msg(e, "organizar")}, 400)
    folder = sources[before["source"]]
    image = folder / before["cover_image"] if before.get("cover_image") else None
    cover = srv._organize_cover(cfg, code, result["label"], image)
    genero = srv._organize_genre(cfg, code, result["label"])
    if image is not None and cover == "imagem":
        trash(image)
    if before["member"]:
        left = [i for i in organize_mod.scan(roms_root, list(sources.items()), ext_index)
                if i["source"] == before["source"] and i["name"] == before["name"] and i["status"] == "pronto" and not i["exists_in"]]
        if not left and (folder / before["name"]).exists():
            trash(folder / before["name"])
    return h._json({"ok": True, "message": f"{code}/{Path(result['rom']).name}", "files": result["files"],
                       "cover": cover, "genero": genero})


@rota("POST", "/api/organize/move")
def organize_move(h, parts, query):
    body = h._read_json_body()
    name, code = body.get("name"), body.get("code")
    if not name or not code:
        return h._json({"error": "name e code obrigatorios"}, 400)
    cfg = srv.load_config()
    if code not in cfg["systems"] and code not in cfg.get("heavy_systems", {}):
        return h._json({"error": "sistema desconhecido"}, 404)
    roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
    staging = cfg["pc"].get("organizar_dir", "0-Organizar")
    ok, msg = organize_mod.move_to_system(roms_root, staging, name, code)
    if not ok:
        return h._json({"error": msg}, 409)

    # Tenta já sair capeado do organizar, em vez de esperar uma
    # rodada manual de "Buscar capas" depois - só pra sistemas
    # leves com capas (heavy_systems e PS/SDC não têm galeria de
    # capa, ver COVERS_EXCLUDED). Falha de rede aqui nunca
    # desfaz o move, que já aconteceu de verdade.
    cover_status = None
    info = cfg["systems"].get(code)
    if info and code not in covers_mod.COVERS_EXCLUDED:
        dest_name = organize_mod.clean_name(name)
        label = Path(dest_name).stem
        capas_root = Path(cfg["pc"]["capas_root"]).expanduser()
        capas_dir = capas_root / info["capas"] / "Named_Boxarts"
        try:
            names = covers_mod.load_tree(info["repo"])
            exact_idx = covers_mod.build_index(names, loose=False)
            loose_idx = covers_mod.build_index(names, loose=True)
            norm_keys = list(exact_idx.keys())
            romname_dat = srv.arcade_romname_dat(code)
            cover_status, _ = covers_mod.fetch_one(
                label, info["repo"], capas_dir, exact_idx, loose_idx, norm_keys, romname_dat
            )
        except Exception:
            cover_status = None

    return h._json({"ok": True, "message": msg, "cover": cover_status})


@rota("POST", "/api/heavy/send")
def heavy_send(h, parts, query):
    body = h._read_json_body()
    code, name = body.get("code"), body.get("name")
    overwrite = bool(body.get("overwrite"))
    if not code or not name:
        return h._json({"error": "code e name obrigatorios"}, 400)
    if heavy_mod.load_heavy_systems(srv.load_config()).get(code, {}).get("celular", True) is False:
        return h._json({"error": f"{code} não é usado no celular"}, 400)

    job_id = f"heavy-{code}-{threading.get_ident()}-{id(object())}"
    q: "queue.Queue" = srv._new_job_queue()
    with srv._jobs_lock:
        srv._jobs[job_id] = q

    t = threading.Thread(target=srv._run_exclusive_heavy_send,
                         args=(job_id, code, name, overwrite), daemon=True)
    t.start()
    return h._json({"job": job_id})


@rota("POST", "/api/heavy/download")
def heavy_download(h, parts, query):
    body = h._read_json_body()
    code, name = body.get("code"), body.get("name")
    if not code or not name:
        return h._json({"error": "code e name obrigatorios"}, 400)

    job_id = f"heavydl-{code}-{threading.get_ident()}-{id(object())}"
    q: "queue.Queue" = srv._new_job_queue()
    with srv._jobs_lock:
        srv._jobs[job_id] = q

    t = threading.Thread(target=srv.run_heavy_download_job, args=(job_id, code, name), daemon=True)
    t.start()
    return h._json({"job": job_id})


@rota("POST", "/api/heavy/rename", travas=("biblioteca",))
def heavy_rename(h, parts, query):
    body = h._read_json_body()
    code = body.get("code")
    old_label = body.get("old_label")
    new_label_raw = (body.get("new_label") or "").strip()
    cfg = srv.load_config()
    heavy = heavy_mod.load_heavy_systems(cfg)
    sysinfo = heavy.get(code)
    if not sysinfo:
        return h._json({"error": "sistema pesado desconhecido"}, 404)
    if not old_label or not new_label_raw:
        return h._json({"error": "nome novo/antigo vazio"}, 400)
    if not srv.nome_de_arquivo_seguro(old_label):
        return h._json({"error": "nome antigo inválido"}, 400)
    new_label = sanitize_mod.sanitize_name(new_label_raw)
    if new_label == old_label:
        return h._json({"error": "nome novo é igual ao atual"}, 400)

    roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
    saves_dir = Path(cfg["pc"]["saves_root"]).expanduser()
    states_dir = Path(cfg["pc"]["states_root"]).expanduser()
    cascade = rom_rename_mod.rename_with_cascade(
        roms_root / code, saves_dir, states_dir, old_label, new_label, sysinfo.get("exts", []),
        skip_flat=srv._flat_save_shared(cfg, old_label),
    )
    rom_status = cascade["rom"]["status"]
    if rom_status != "renomeado":
        msg = {
            "nao_encontrado": "ROM não encontrada",
            "conflito": "já existe um item com esse nome",
            "ambiguo": "mais de um arquivo bate com esse nome - resolva manualmente",
        }.get(rom_status, "falhou")
        status_code = 409 if rom_status == "conflito" else 404
        return h._json({"error": msg}, status_code)
    links = h._follow_rename(cfg, code, old_label, new_label)
    return h._json({"ok": True, "new_label": new_label, "cascade": cascade, "links": links})


@rota("POST", "/api/heavy/delete")
def heavy_delete(h, parts, query):
    body = h._read_json_body()
    code, label = body.get("code"), body.get("label")
    cfg = srv.load_config()
    heavy = heavy_mod.load_heavy_systems(cfg)
    sysinfo = heavy.get(code)
    if not sysinfo:
        return h._json({"error": "sistema pesado desconhecido"}, 404)
    if not label:
        return h._json({"error": "label vazio"}, 400)
    if not srv.nome_de_arquivo_seguro(label):
        return h._json({"error": "label inválido"}, 400)
    recusa = srv._recusa_protegido(cfg, code, label)
    if recusa:
        return h._json({"error": recusa}, 409)

    roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
    saves_dir = Path(cfg["pc"]["saves_root"]).expanduser()
    states_dir = Path(cfg["pc"]["states_root"]).expanduser()
    cascade = rom_rename_mod.delete_with_cascade(
        roms_root / code, None, saves_dir, states_dir, label, sysinfo.get("exts", []),
        skip_flat=srv._flat_save_shared(cfg, label),
    )
    return h._json({"ok": True, "cascade": cascade})


# --- GET ---

@rota("GET", "/api/mobile/rom", prefixo=True)
def mobile_rom_x(h, parts, query):
    # Download da ROM pelo celular: arquivo do acervo ou streaming do Drive (rclone).
    try:
        cfg = srv.load_config(); code = query.get('code',[''])[0]
        drive = {g['name'] for g in sortear_mod.load_heavy_catalog(srv.HEAVY_CATALOG_PATH).get(code, [])}
        if parts == ['api','mobile','rom','options']:
            return h._json({'files': mobile_roms_mod.options(cfg, code, query.get('name',[''])[0], drive)})
        if parts == ['api','mobile','rom','bundle']:
            return h._json(mobile_roms_mod.bundle(cfg, code, query.get('entry',[''])[0], drive))
        if parts == ['api','mobile','rom','removal-plan']:
            return h._json(mobile_roms_mod.removal_plan(cfg, code, query.get('entry',[''])[0]))
        if parts == ['api','mobile','rom','file']:
            if 'entry' in query:
                item = mobile_roms_mod.resolve_member(cfg, code, query['entry'][0], query.get('file',[''])[0],
                        query.get('bundle',[''])[0], query.get('etag',[''])[0], drive)
            else:
                item = mobile_roms_mod.resolve(cfg, code, query.get('file',[''])[0], query.get('etag',[''])[0], drive)
            try: span = mobile_roms_mod.parse_range(h.headers.get('Range'), item['size'])
            except IndexError:
                h.send_response(416); h.send_header('Content-Range', f"bytes */{item['size']}"); h.end_headers(); return
            start, end = span or (0, item['size'] - 1)
            h.send_response(206 if span else 200)
            h.send_header('Content-Type', 'application/octet-stream'); h.send_header('Accept-Ranges', 'bytes')
            h.send_header('Content-Length', str(end - start + 1)); h.send_header('ETag', '"' + item['etag'] + '"')
            if span: h.send_header('Content-Range', f"bytes {start}-{end}/{item['size']}")
            h.send_header('Cache-Control', 'no-store'); h._security_headers(); h.end_headers()
            try: mobile_roms_mod.send(item, start, end, h.wfile)
            except (OSError, ValueError): h.close_connection = True  # celular confere o tamanho e mantém o parcial
            return
    except LookupError as error: return h._json({'error': h._msg(error, "enviar a ROM ao celular")}, 409)
    except (ValueError, OSError) as error: return h._json({'error': h._msg(error, "enviar a ROM ao celular")}, 400)


@rota("GET", "/api/systems", prefixo=True)
def systems_x(h, parts, query):
    cfg = srv.load_config()
    capas_root = Path(cfg["pc"]["capas_root"]).expanduser()
    roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
    registry = srv.load_registry()
    out = []
    for code, info in cfg["systems"].items():
        if code in srv.COVERS_EXCLUDED:
            continue
        capas_dir = capas_root / info["capas"] / "Named_Boxarts"
        count = len(list(capas_dir.glob("*.png"))) + len(list(capas_dir.glob("*.jpg"))) if capas_dir.is_dir() else 0
        no_match = sum(1 for v in registry.get(code, {}).values() if v.get("status") == "no_match")
        missing = len(covers_mod.missing_cover_labels(roms_root, code, info.get("exts", []), capas_dir))
        out.append({
            "code": code, "capas": info["capas"], "count": count,
            "no_match": no_match, "missing": missing, "has_launchbox": code in launchbox_mod.PLATFORM_MAP,
            "has_screenscraper": code in screenscraper_mod.SYSTEM_MAP,
        })
    return h._json(out)


@rota("GET", "/api/storage/removal-plan")
def storage_removal_plan(h, parts, query):
    try:
        return h._json(srv._removal_plan(srv.load_config(), query.get("scope", [""])[0], query.get("code", [""])[0], query.get("entry", [""])[0]))
    except (ValueError, LookupError) as error:
        return h._json({"error": h._msg(error, "preparar a remoção")}, 400)


@rota("GET", "/api/switch/colecao")
def switch_colecao(h, parts, query):
    # Sugestão de quais jogos uma coletânea contém, lendo o que
    # existe DENTRO da pasta (ver core/library.
    # nomes_dentro_da_colecao). É chute pra pré-preencher a tela
    # de decompor - quem decide é o usuário.
    nome = query.get("nome", [""])[0].strip()
    if not nome:
        return h._json({"error": "nome obrigatório"}, 400)
    cfg = srv.load_config()
    roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
    mapa = {}
    if srv.SWITCH_PASTAS_PATH.exists():
        mapa = json.loads(srv.SWITCH_PASTAS_PATH.read_text())
    pasta_real = mapa.get(nome)
    if not pasta_real:
        # Sem cache ainda (ou pasta nova): tenta só o lado local,
        # que é barato. O Drive fica pro próximo "🔄 Switch".
        pasta_real = library_mod.mapa_pastas_switch(roms_root, None).get(nome)
    if not pasta_real:
        return h._json({"pasta": None, "sugestoes": [],
                           "aviso": "não achei a pasta desse jogo - rode \"🔄 Switch\" "
                                    "pra atualizar o mapa, ou digite os nomes na mão"})
    itens = library_mod.conteudo_da_pasta_switch(pasta_real, roms_root, cfg)
    return h._json({"pasta": pasta_real,
                       "sugestoes": library_mod.nomes_dentro_da_colecao(itens)})


@rota("GET", "/api/switch/upload/pending")
def switch_upload_pending(h, parts, query):
    # Dumps de Switch em Downloads esperando subir para o Drive (só PC).
    cfg = srv.load_config()
    downloads = srv._organize_sources(cfg)["downloads"]
    library = library_mod.load_library(Path(cfg["pc"]["library_root"]).expanduser() / "library.json")
    return h._json({"downloads_dir": str(downloads), "items": switch_upload_mod.scan(downloads),
                       "generos": sortear_mod.generos_disponiveis(library)})


@rota("GET", "/api/organize/pending")
def organize_pending(h, parts, query):
    # Pasta de organizar + Downloads; ROMs dentro de .zip/.7z/.rar viram linhas próprias.
    cfg = srv.load_config()
    roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
    staging = cfg["pc"].get("organizar_dir", "0-Organizar")
    sources = srv._organize_sources(cfg)
    ext_index = organize_mod.build_ext_index(cfg["systems"], cfg.get("heavy_systems", {}))
    items = organize_mod.scan(roms_root, list(sources.items()), ext_index)
    return h._json({"staging_dir": staging, "downloads_dir": str(sources["downloads"]), "items": items})


@rota("GET", "/api/heavy/systems")
def heavy_systems(h, parts, query):
    cfg = srv.load_config()
    heavy = heavy_mod.load_heavy_systems(cfg)
    return h._json([{"code": c, "nome": info.get("nome", c), "celular": info.get("celular", True)}
                       for c, info in heavy.items()])


@rota("GET", "/api/heavy/roms", prefixo=True, partes=4)
def heavy_roms_x(h, parts, query):
    code = parts[3]
    cfg = srv.load_config()
    heavy = heavy_mod.load_heavy_systems(cfg)
    sysinfo = heavy.get(code)
    if not sysinfo:
        return h._json({"error": "sistema pesado desconhecido"}, 404)
    roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
    local_items = heavy_mod.list_local(code, roms_root, sysinfo.get("exts", []))
    local_by_name = {i["name"]: i for i in local_items}

    # Lado Drive vem do catálogo cacheado (cache/heavy_catalog.json,
    # o mesmo que o sortear usa) em vez de rclone ao vivo - pedido
    # do usuário (27/08): "manter um banco de dados das ROMs
    # pesadas... acha uma boa?" - sim, e já existia parcialmente
    # (heavy-catalog, construído pro sortear); só faltava a aba
    # de ROMs Pesadas usar também. list_drive_items ao vivo pode
    # levar ~90s por sistema (ver core/heavy_roms.py) - inviável
    # numa aba que o usuário troca com frequência. Sem cache
    # ainda (1a vez) cai pra live + já grava, populando o cache
    # sozinho pra próxima.
    catalog = sortear_mod.load_heavy_catalog(srv.HEAVY_CATALOG_PATH)
    if code in catalog:
        drive_by_name = {item["name"]: item for item in catalog[code]}
    else:
        drive_items = heavy_mod.list_drive_items(code, cfg)
        drive_by_name = {i["name"]: i for i in drive_items}
        catalog[code] = sorted(drive_items, key=lambda i: i["name"])
        sortear_mod.save_heavy_catalog(srv.HEAVY_CATALOG_PATH, catalog)

    android_ok = False
    remote_names = set()
    usa_celular = sysinfo.get("celular", True)
    if usa_celular:
        try:
            serial = adb_mod.ensure_connected(cfg["android"].get("device_serial") or None)
            remote_names = heavy_mod.list_remote_names(code, cfg["android"]["jogos_root"], serial)
            android_ok = True
        except adb_mod.AdbError:
            pass

    # Confere no disco em vez de deixar o <img> da GUI tentar e
    # falhar (404 poluindo o console pra quem não tem match
    # exato ainda - PS1 nunca tem, ver COVERS_EXCLUDED) - mesma
    # checagem que /api/sortear já faz.
    capas_dir = None
    if sysinfo.get("capas"):
        capas_root = Path(cfg["pc"]["capas_root"]).expanduser()
        capas_dir = capas_root / sysinfo["capas"] / "Named_Boxarts"

    # Cruza com a Biblioteca (mesmo comparador de nome+
    # plataforma de sempre, ver /api/covers e
    # find_for_rom/PLATAFORMA_ROM_CODES) pra mostrar iniciado/
    # finalizado/platinado/nota direto na galeria de ROM pesada
    # também (pedido do usuário 27/08: tracking universal, não
    # só leve) - só leitura aqui, a escrita é via
    # /api/library/track.
    library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
    lib_by_norm = library_mod.index_by_rom_name(library_mod.load_library(library_path))

    def biblioteca_info(nome: str):
        return library_mod.rom_tracking_info(lib_by_norm, nome, code)

    out = []
    for name in sorted(set(local_by_name) | set(drive_by_name)):
        local = local_by_name.get(name)
        drive = drive_by_name.get(name)
        base = local or drive
        stem = name if base["is_dir"] else Path(name).stem
        capa = None
        if capas_dir:
            for ext in (".png", ".jpg"):
                if (capas_dir / f"{stem}{ext}").is_file():
                    capa = srv.com_versao(f"/images/{code}/{urllib.parse.quote(stem + ext)}",
                                      capas_dir / f"{stem}{ext}")
                    break
        out.append({
            "name": name, "size": base["size"], "is_dir": base["is_dir"],
            "in_pc": local is not None, "in_drive": drive is not None,
            "status": "no_celular" if (local and name in remote_names) else "so_pc",
            "capa": capa,
            # "label" = stem sem extensão (o `name` tem, pra
            # arquivo solto) - é o valor que casa com o nome do
            # arquivo de capa (ver `stem` acima), exposto aqui
            # pra tela poder abrir o editor de capa (✎ Editar,
            # pedido do usuário 01/09: "ROMs pesadas não tem
            # botão de editar") sem duplicar essa lógica no
            # cliente.
            "label": stem,
            "biblioteca": biblioteca_info(stem),
        })
    return h._json({"items": out, "android_ok": android_ok, "celular": usa_celular})
