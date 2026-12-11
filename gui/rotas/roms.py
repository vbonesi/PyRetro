"""Rotas POST de roms (antes na cadeia de `if` de gui/server.py). A trava de cada rota está no decorador."""
from __future__ import annotations

from pathlib import Path
import subprocess
import threading

from core import covers as covers_mod
from core import heavy_roms as heavy_mod
from core import library as library_mod
from core import organize as organize_mod
from core import removal as removal_mod
from core import rom_rename as rom_rename_mod
from core import sanitize as sanitize_mod
from core import switch_upload as switch_upload_mod

from rotas import rota, srv


@rota("POST", "/api/storage/removal-apply")
def storage_removal_apply(h, parts, query):
    try:
        return h._json({'ok': True, **srv._removal_apply(srv.load_config(), h._read_json_body())})
    except removal_mod.Blocked as error:
        return h._json({'error': str(error)}, 409)
    except (ValueError, LookupError, OSError) as error:
        return h._json({'error': str(error)}, 400)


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
            emit({"type": "system_done", "result": {"ok": False, "message": str(e).strip("'")}})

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
        return h._json({"error": str(e)}, 400)
    return h._json({"ok": True})


@rota("POST", "/api/organize/move", se=lambda h: h._organize_v2_body())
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
        return h._json({"error": str(e).strip("'")}, 404)
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        return h._json({"error": str(e)}, 400)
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

    roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
    saves_dir = Path(cfg["pc"]["saves_root"]).expanduser()
    states_dir = Path(cfg["pc"]["states_root"]).expanduser()
    cascade = rom_rename_mod.delete_with_cascade(
        roms_root / code, None, saves_dir, states_dir, label, sysinfo.get("exts", []),
        skip_flat=srv._flat_save_shared(cfg, label),
    )
    return h._json({"ok": True, "cascade": cascade})
