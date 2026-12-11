"""Rotas de memcards (antes na cadeia de `if` de gui/server.py). A trava de cada rota está no decorador."""
from __future__ import annotations

from pathlib import Path
import base64
import urllib.request

from core import memcard as memcard_mod
from core import serials as serials_mod

from rotas import rota, srv


@rota("POST", "/api/memcards/add")
def memcards_add(h, parts, query):
    body = h._read_json_body()
    console = (body.get("console") or "").lower()
    label = (body.get("label") or "").strip()
    raw_path = (body.get("path") or "").strip()
    mode = body.get("mode")  # "create" (card em branco novo) ou "open" (card já existente)
    if console not in ("ps1", "ps2"):
        return h._json({"error": "console inválido"}, 400)
    if not label or not raw_path:
        return h._json({"error": "nome e caminho são obrigatórios"}, 400)
    cfg = srv.load_config()
    existing = cfg.get("memcards", {}).get(console, {})
    if label in existing:
        return h._json({"error": f'já existe um card chamado "{label}"'}, 409)
    dest = Path(raw_path).expanduser()
    if mode == "create":
        if not existing:
            return h._json({
                "error": "precisa de pelo menos um card desse console já configurado "
                         "pra servir de molde"
            }, 400)
        template_path = Path(next(iter(existing.values()))).expanduser()
        try:
            memcard_mod.create_card(console.upper(), template_path, dest)
        except (memcard_mod.MemcardError, OSError) as e:
            return h._json({"error": h._msg(e, "mexer no memory card")}, 502)
    else:
        if not dest.exists():
            return h._json({"error": "arquivo não encontrado"}, 404)
        try:
            memcard_mod.mc_info(console.upper(), dest)
        except memcard_mod.MemcardError as e:
            return h._json({"error": "não parece ser um card válido: " + h._msg(e, "ler o memory card")}, 502)
    srv.add_memcard_entry(console, label, raw_path)
    return h._json({"ok": True, "key": f"{console}:{label}"})


@rota("POST", "/api/memcards/remove")
def memcards_remove(h, parts, query):
    body = h._read_json_body()
    console = (body.get("console") or "").lower()
    label = body.get("label") or ""
    if not srv.remove_memcard_entry(console, label):
        return h._json({"error": "card não encontrado em config.toml"}, 404)
    return h._json({"ok": True})


@rota("POST", "/api/memcards/export")
def memcards_export(h, parts, query):
    body = h._read_json_body()
    key, item = body.get("key", ""), body.get("item")
    path, console = h._memcard_path(key)
    if not item:
        return h._json({"error": "item vazio"}, 400)
    if not path:
        return h._json({"error": "card desconhecido"}, 404)
    cfg = srv.load_config()
    export_dir = Path(cfg.get("memcards", {}).get("export_dir", "~/Downloads")).expanduser()
    try:
        dest = memcard_mod.export_save(console, path, item, export_dir)
    except memcard_mod.MemcardError as e:
        return h._json({"error": h._msg(e, "mexer no memory card")}, 502)
    return h._json({"ok": True, "file": str(dest)})


@rota("POST", "/api/memcards/delete")
def memcards_delete(h, parts, query):
    body = h._read_json_body()
    key, item = body.get("key", ""), body.get("item")
    path, console = h._memcard_path(key)
    if not item:
        return h._json({"error": "item vazio"}, 400)
    if not path:
        return h._json({"error": "card desconhecido"}, 404)
    try:
        memcard_mod.delete_save(console, path, item)
    except memcard_mod.MemcardError as e:
        return h._json({"error": h._msg(e, "mexer no memory card")}, 502)
    return h._json({"ok": True})


@rota("POST", "/api/memcards/import")
def memcards_import(h, parts, query):
    body = h._read_json_body()
    key = body.get("key", "")
    filename, data_b64 = body.get("filename", ""), body.get("data", "")
    path, console = h._memcard_path(key)
    if not path:
        return h._json({"error": "card desconhecido"}, 404)
    try:
        data = base64.b64decode(data_b64)
    except Exception as e:
        return h._json({"error": "base64 inválido"}, 400)
    if len(data) < 100:
        return h._json({"error": "arquivo vazio ou pequeno demais"}, 400)
    ext = Path(filename).suffix or ".mcs"
    # import_save() decide o formato pela extensão do arquivo
    # (src_file.suffix) - ela tem que ficar por último no nome,
    # não pode ter ".tmp" depois ou ele lê ".tmp" como formato.
    tmp = path.with_name(path.name + f".import.tmp{ext}")
    tmp.write_bytes(data)
    try:
        memcard_mod.import_save(console, path, tmp)
    except memcard_mod.MemcardError as e:
        return h._json({"error": h._msg(e, "mexer no memory card")}, 502)
    finally:
        tmp.unlink(missing_ok=True)
    return h._json({"ok": True})


@rota("POST", "/api/memcards/transfer")
def memcards_transfer(h, parts, query):
    body = h._read_json_body()
    src_key, dest_key, item = body.get("src_key", ""), body.get("dest_key", ""), body.get("item")
    src_path, src_console = h._memcard_path(src_key)
    dest_path, dest_console = h._memcard_path(dest_key)
    if not item:
        return h._json({"error": "item vazio"}, 400)
    if not src_path or not dest_path:
        return h._json({"error": "card desconhecido"}, 404)
    if src_console != dest_console:
        return h._json({"error": "só é possível transferir entre cards do mesmo console"}, 400)
    cfg = srv.load_config()
    tmp_dir = Path(cfg.get("memcards", {}).get("export_dir", "~/Downloads")).expanduser()
    try:
        memcard_mod.transfer_save(src_console, src_path, dest_path, item, tmp_dir)
    except memcard_mod.MemcardError as e:
        return h._json({"error": h._msg(e, "mexer no memory card")}, 502)
    return h._json({"ok": True})


# --- GET ---

@rota("GET", "/api/memcards")
def memcards(h, parts, query):
    cfg = srv.load_config()
    mc_cfg = cfg.get("memcards", {})
    out = []
    for console in ("ps1", "ps2"):
        for label, path in mc_cfg.get(console, {}).items():
            out.append({
                "console": console.upper(), "label": label, "key": f"{console}:{label}",
                "tool_ok": memcard_mod.tool_available(console.upper()),
            })
    return h._json(out)


@rota("GET", "/api/memcards/list", prefixo=True, partes=4)
def memcards_list_x(h, parts, query):
    key = urllib.parse.unquote(parts[3])
    path, console = h._memcard_path(key)
    if not path:
        return h._json({"error": "card desconhecido"}, 404)
    index = serials_mod.build_index()
    try:
        items = memcard_mod.list_card(console, path, index)
    except memcard_mod.MemcardError as e:
        return h._json({"error": h._msg(e, "mexer no memory card")}, 502)
    return h._json({"items": items})
