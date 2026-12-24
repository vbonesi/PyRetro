"""Rotas GET de paginas (saídas de gui/server.py). A trava de cada rota está no decorador."""
from __future__ import annotations

import sqlite3
import subprocess
from pathlib import Path

from core import cloud_sync as cloud_sync_mod
from core import diagnostics as diagnostics_mod
from core import ensaio as ensaio_mod
from core import falhas as falhas_mod
from core import firstrun as firstrun_mod

from rotas import rota, srv


@rota("GET", "/")
def raiz(h, parts, query):
    # A web antiga foi desligada (N8): a entrada é o modo TV. O diagnóstico (/diagnostics) continua.
    h.send_response(302)
    h.send_header("Location", "/tv")
    h.send_header("Content-Length", "0")
    h.end_headers()
    return


@rota("GET", "/tv")
def tv(h, parts, query):
    return h._file(srv.STATIC_DIR / "tv.html", "text/html; charset=utf-8", no_cache=True)


@rota("GET", "/diagnostics")
def diagnostics(h, parts, query):
    return h._file(srv.STATIC_DIR / 'diagnostics.html', 'text/html; charset=utf-8', no_cache=True)


@rota("GET", "/api/csrf")
def csrf(h, parts, query):
    return h._json({"token": srv.CSRF_TOKEN})


# Cria config.toml (se faltar) e pastas: grava em disco, então é POST com CSRF (2.2; um <img src> de outro site disparava).
@rota("POST", "/api/setup/apply", travas=("config",))
def setup_apply(h, parts, query):
    return h._json(firstrun_mod.apply(srv.CONFIG_PATH, srv.EXAMPLE_CONFIG_PATH))


@rota("GET", "/api/setup/status")
def setup_status(h, parts, query):
    return h._json(firstrun_mod.status(srv.CONFIG_PATH, srv.EXAMPLE_CONFIG_PATH))


# Fora do /api/diagnostics de propósito: aquele relatório é para copiar e enviar, e a falha pode citar o nome de um jogo.
@rota("GET", "/api/falhas")
def falhas_get(h, parts, query):
    pasta = srv.pasta_de_logs()
    return h._json({"falhas": falhas_mod.ultimas(pasta) if pasta else []})


# Lê a nuvem na hora (alguns segundos): a tela mostra o resto sem esperar por esta.
@rota("GET", "/api/falhas/aparelhos")
def falhas_aparelhos(h, parts, query):
    cfg = srv.load_config()
    if not cloud_sync_mod.enabled(cfg):
        return h._json({"aparelhos": []})
    try:
        return h._json({"aparelhos": falhas_mod.dos_outros(cloud_sync_mod.storage(cfg), cloud_sync_mod.aparelho(cfg))})
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return h._json({"error": "Não consegui ler as falhas dos outros aparelhos na nuvem."}, 502)


@rota("GET", "/api/diagnostics")
def diagnostics_get(h, parts, query):
    try:
        cfg = srv.load_config()
    except (OSError, ValueError):
        # Nunca devolver a exceção: parsers podem incluir trechos privados.
        return h._json({'error': 'Não foi possível ler a configuração do PC.'}, 400)
    cloud = diagnostics_mod.nuvem(cfg, srv.cloud_sync_mod.LAST_LIBRARY, srv.cloud_sync_mod.LAST_SAVES)
    return h._json(diagnostics_mod.report(cfg, srv.PLAY_SESSIONS.status().get('status'), cloud=cloud,
                                          protection=_protecao(cfg)))


def _protecao(cfg):
    if not srv.cloud_sync_mod.enabled(cfg):
        return None
    try:
        pendencias = srv.cloud_sync_mod.pendencias(cfg)
    except (OSError, ValueError, KeyError, sqlite3.Error):
        pendencias = None  # sem a mensagem: pode trazer caminho
    return diagnostics_mod.protecao(ensaio_mod.ultimo(cfg), pendencias)


@rota("GET", "/tests/test_app.html")
def tests_test_app_html(h, parts, query):
    # Página de teste do JS (ver tests/test_app.html) - servida
    # pelo próprio servidor porque ela carrega /static/logic.js,
    # e abrir por file:// esbarraria na política de origem.
    if (h.client_address[0] not in ("127.0.0.1", "::1") or
            h.headers.get("X-Forwarded-For")):
        return h._file(Path("/nonexistent"), "text/html")
    return h._file(srv.ROOT / "tests" / "test_app.html",
                      "text/html; charset=utf-8", no_cache=True,
                      allow_inline_script=True)


@rota("GET", "/tests/fixtures/sistemas_casos.json")
def tests_fixtures_sistemas_casos_json(h, parts, query):
    # Casos compartilhados da regra dos cartões (R1): o teste JS confere os mesmos que o Python e o Kotlin.
    if h.client_address[0] not in ("127.0.0.1", "::1") or h.headers.get("X-Forwarded-For"):
        return h._file(Path("/nonexistent"), "application/json")
    return h._file(srv.ROOT / "tests" / "fixtures" / "sistemas_casos.json", "application/json", no_cache=True)


@rota("GET", "/static", prefixo=True, se=lambda h, parts: len(parts) == 2 or (len(parts) == 3 and parts[1] in ('brand', 'tv')))
def static_x(h, parts, query):
    ext = parts[-1].rsplit(".", 1)[-1]
    ctype = {"js": "application/javascript", "css": "text/css", "svg": "image/svg+xml",
             "png": "image/png", "ico": "image/x-icon"}.get(ext, "application/octet-stream")
    return h._file(srv.STATIC_DIR.joinpath(*parts[1:]), ctype, no_cache=True)
