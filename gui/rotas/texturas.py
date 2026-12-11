"""Rotas de texturas (antes na cadeia de `if` de gui/server.py). A trava de cada rota está no decorador."""
from __future__ import annotations

from pathlib import Path
import shutil

from core import library as library_mod
from core import mobile_textures as mobile_textures_mod
from core import texturas as texturas_mod

from rotas import rota, srv


@rota("POST", "/api/texturas/upload")
def texturas_upload(h, parts, query):
    try:
        token=mobile_textures_mod.upload(h.rfile,int(h.headers.get('Content-Length',0)),query.get('filename',[''])[0])
        return h._json({'upload':token})
    except (ValueError,OSError) as error:return h._json({'error':h._msg(error, "instalar as texturas")},400)


@rota("POST", "/api/mobile/textures/prepare")
def mobile_textures_prepare(h, parts, query):
    body=h._read_json_body()
    if not isinstance(body,dict):return h._json({'error':'pacote inválido'},400)
    return h._json({'job':srv._start_job(lambda emit: mobile_textures_mod.prepare(body,emit))})


@rota("POST", "/api/texturas/instalar")
def texturas_instalar(h, parts, query):
    body = h._read_json_body()
    alvo = body.get("alvo", "pc")
    if alvo not in ("pc", "celular"):
        return h._json({"error": "alvo inválido"}, 400)
    try:
        cfg = srv.load_config()
        pacote = srv._texturas_pacote(body, cfg)
        if body.get("url") and body.get("arquivo"):
            raise texturas_mod.TexturaErro("informe o link ou o arquivo, não os dois")
        if body.get("url"):
            texturas_mod.validar_url(str(body["url"]))
        srv._texturas_arquivo_local(body, cfg)
        if pacote["sistema"] not in srv._texturas_sistemas(alvo):
            raise texturas_mod.TexturaErro(f"{pacote['sistema']} não tem suporte a texturas no {alvo}")
    except texturas_mod.TexturaErro as e:
        return h._json({"error": h._msg(e, "instalar as texturas")}, 400)
    chave = f"{alvo}:{pacote['id']}"
    with srv._texturas_lock:
        if chave in srv._texturas_em_andamento:
            return h._json({"error": "este pacote já está sendo instalado"}, 409)
        srv._texturas_em_andamento.add(chave)
    try:
        job_id = srv._start_job(lambda emit: srv.run_texturas_instalar_job(emit, chave, alvo, body))
    except Exception:
        with srv._texturas_lock:
            srv._texturas_em_andamento.discard(chave)
        raise
    return h._json({"job": job_id})


@rota("POST", "/api/texturas/remover")
def texturas_remover(h, parts, query):
    body = h._read_json_body()
    alvo = body.get("alvo", "pc")
    if alvo not in ("pc", "celular"):
        return h._json({"error": "alvo inválido"}, 400)
    try:
        cfg = srv.load_config()
        pacote = srv._texturas_pacote(body, cfg)
        if alvo == "celular":
            serial = srv._texturas_serial_celular(cfg)
            if not serial:
                raise texturas_mod.TexturaErro("celular não conectado por adb")
            n = texturas_mod.remover_celular(pacote, serial)
        else:
            n = texturas_mod.remover(pacote, cfg)
    except texturas_mod.TexturaErro as e:
        return h._json({"error": h._msg(e, "instalar as texturas")}, 400)
    return h._json({"ok": True, "removidos": n})


# --- GET ---

@rota("GET", "/api/mobile/textures")
def mobile_textures(h, parts, query):
    return h._json([p for p in texturas_mod.carregar_catalogo() if p['sistema']=='PSP'])


@rota("GET", "/api/mobile/textures/bundle", prefixo=True, partes=5)
def mobile_textures_bundle_x(h, parts, query):
    try:path=mobile_textures_mod.bundle(parts[4])
    except ValueError as error:return h._json({'error':h._msg(error, "instalar as texturas")},404)
    h.send_response(200);h.send_header('Content-Type','application/zip');h.send_header('Content-Length',str(path.stat().st_size));h._security_headers();h.end_headers()
    with path.open('rb') as source:shutil.copyfileobj(source,h.wfile,1024*1024)
    return


@rota("GET", "/api/texturas")
def texturas(h, parts, query):
    alvo = query.get("alvo", ["pc"])[0]
    if alvo not in ("pc", "celular"):
        return h._json({"error": "alvo inválido"}, 400)
    return h._json(srv._texturas_lista(alvo))


@rota("GET", "/api/texturas/fontes")
def texturas_fontes(h, parts, query):
    alvo = query.get("alvo", ["pc"])[0]
    if alvo not in ("pc", "celular"):
        return h._json({"error": "alvo inválido"}, 400)
    cfg = srv.load_config()
    library = library_mod.load_library(Path(cfg["pc"]["library_root"]).expanduser() / "library.json")
    return h._json({"fontes": texturas_mod.fontes_da_biblioteca(library["games"], srv._texturas_sistemas(alvo))})
