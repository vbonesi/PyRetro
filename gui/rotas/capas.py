"""Rotas de capas (antes na cadeia de `if` de gui/server.py). A trava de cada rota está no decorador."""
from __future__ import annotations

from pathlib import Path
import base64
import bisect
import json
import queue
import subprocess
import threading
import urllib.request

from core import cloud_covers
from core import covers as covers_mod
from core import heavy_roms as heavy_mod
from core import library as library_mod
from core import rom_rename as rom_rename_mod
from core import sanitize as sanitize_mod
from core import screenscraper as screenscraper_mod
from core import tv_home as tv_home_mod

from rotas import rota, srv


@rota("POST", "/api/cover/apply_url", travas=("biblioteca", "registry"))
def cover_apply_url(h, parts, query):
    # Aplica uma capa escolhida na busca manual (ver
    # /api/cover/search_sgdb). Um endpoint só pros dois
    # destinos possíveis, porque a diferença é só ONDE grava:
    # ROM (leve ou pesada) vai pra capas_root/<sistema>/
    # Named_Boxarts/<label>.png; Biblioteca vai pra
    # library_root/capas/<id>.png. Mesmo cuidado do upload
    # manual: baixa e converte num temporário, só troca o
    # arquivo final depois de validar (ver /api/cover/upload).
    body = h._read_json_body()
    url = (body.get("url") or "").strip()
    if not url.startswith("https://"):
        return h._json({"error": "url inválida"}, 400)
    with srv._sgdb_urls_lock:
        url_permitida = url in srv._sgdb_candidate_urls
    if not url_permitida:
        return h._json({"error": "url não veio da busca atual do SteamGridDB"}, 400)
    cfg = srv.load_config()

    if body.get("kind") == "biblioteca":
        library_root = Path(cfg["pc"]["library_root"]).expanduser()
        library_path = library_root / "library.json"
        library = library_mod.load_library(library_path)
        game = next((g for g in library["games"] if g["id"] == body.get("id")), None)
        if not game:
            return h._json({"error": "jogo desconhecido"}, 404)
        capas_dir, nome_base = library_root / "capas", game["id"]
    else:
        code, label = body.get("code"), body.get("label")
        capas_dir, info = h._cover_path(code, label)
        if not info:
            return h._json({"error": "sistema desconhecido"}, 404)
        library, library_path, game = None, None, None
        nome_base = label

    try:
        req = urllib.request.Request(url, headers={"User-Agent": library_mod._BROWSER_USER_AGENT})
        opener = urllib.request.build_opener(srv._NoRedirect)
        with opener.open(req, timeout=30) as r:
            tamanho = r.headers.get("Content-Length")
            if tamanho:
                try:
                    if int(tamanho) > srv.MAX_COVER_DOWNLOAD:
                        return h._json({"error": "imagem excede o limite de 15 MB"}, 413)
                except ValueError:
                    return h._json({"error": "servidor retornou tamanho inválido"}, 502)
            data = r.read(srv.MAX_COVER_DOWNLOAD + 1)
    except OSError as e:
        return h._json({"error": f"falha ao baixar: {e}"}, 502)
    if len(data) > srv.MAX_COVER_DOWNLOAD:
        return h._json({"error": "imagem excede o limite de 15 MB"}, 413)
    if len(data) < 100:
        return h._json({"error": "imagem vazia"}, 502)

    capas_dir.mkdir(parents=True, exist_ok=True)
    dest = capas_dir / f"{nome_base}.png"
    src_tmp = capas_dir / f"{nome_base}.src.tmp"
    dest_tmp = capas_dir / f"{nome_base}.dst.png.tmp"
    src_tmp.write_bytes(data)
    try:
        conv = subprocess.run(["convert", str(src_tmp), str(dest_tmp)],
                              capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        src_tmp.unlink(missing_ok=True)
        dest_tmp.unlink(missing_ok=True)
        return h._json({"error": "conversão da imagem excedeu 30 segundos"}, 504)
    src_tmp.unlink(missing_ok=True)
    if conv.returncode != 0 or not dest_tmp.exists() or dest_tmp.stat().st_size < 1000:
        dest_tmp.unlink(missing_ok=True)
        return h._json({"error": f"falha ao converter: {conv.stderr.strip()[:200]}"}, 500)
    dest_tmp.replace(dest)

    if game is not None:
        game["capa"] = f"capas/{nome_base}.png"
        library_mod.save_library(library_path, library)
        return h._json({"ok": True, "file": game["capa"]})

    old_jpg = capas_dir / f"{nome_base}.jpg"
    if old_jpg.exists():
        old_jpg.unlink()
    registry = srv.load_registry()
    registry.setdefault(body.get("code"), {})[nome_base] = {"status": "manual", "source": "steamgriddb"}
    srv.save_registry(registry)
    return h._json({"ok": True, "file": f"{nome_base}.png"})


@rota("POST", "/api/library/cover_upload", travas=("biblioteca",))
def library_cover_upload(h, parts, query):
    # Upload manual de capa pra jogo da Biblioteca - mesmo
    # tratamento de sempre (convert detecta o formato real pelo
    # conteúdo, não confia na extensão, ver /api/cover/upload),
    # só que gravando em library_root/capas/ em vez de
    # capas_root/<sistema>/Named_Boxarts/ (Biblioteca tem sua
    # própria pasta de capas, ver core/library.fetch_covers).
    body = h._read_json_body()
    game_id = body.get("id")
    filename, data_b64 = body.get("filename", ""), body.get("data", "")
    cfg = srv.load_config()
    library_root = Path(cfg["pc"]["library_root"]).expanduser()
    library_path = library_root / "library.json"
    library = library_mod.load_library(library_path)
    game = next((g for g in library["games"] if g["id"] == game_id), None)
    if not game:
        return h._json({"error": "jogo desconhecido"}, 404)
    try:
        data = base64.b64decode(data_b64)
    except Exception as e:
        return h._json({"error": f"base64 inválido: {e}"}, 400)
    if len(data) < 100:
        return h._json({"error": "arquivo vazio ou pequeno demais"}, 400)

    capas_dir = library_root / "capas"
    capas_dir.mkdir(parents=True, exist_ok=True)
    dest = capas_dir / f"{game_id}.png"
    ext = Path(filename).suffix.lower() or ".png"
    tmp = capas_dir / f"{game_id}{ext}.tmp"
    tmp.write_bytes(data)
    conv = subprocess.run(["convert", str(tmp), str(dest)], capture_output=True, text=True)
    tmp.unlink(missing_ok=True)
    if conv.returncode != 0 or not dest.exists() or dest.stat().st_size < 1000:
        return h._json({"error": f"falha ao converter pra png: {conv.stderr.strip()[:200]}"}, 500)
    game["capa"] = f"capas/{game_id}.png"
    library_mod.save_library(library_path, library)
    return h._json({"ok": True, "file": game["capa"]})


@rota("POST", "/api/cover/flag", travas=("registry",))
def cover_flag(h, parts, query):
    body = h._read_json_body()
    code, label = body.get("code"), body.get("label")
    registry = srv.load_registry()
    registry.setdefault(code, {})[label] = {"status": "flagged_wrong"}
    srv.save_registry(registry)
    return h._json({"ok": True})


@rota("POST", "/api/cover/unflag", travas=("registry",))
def cover_unflag(h, parts, query):
    # tira do registro por completo - volta a ser "nunca processado",
    # pra próxima rodada de fetch-covers/fetch-covers-fallback poder
    # tentar achar uma correspondência de novo (nunca sobrescreve
    # sozinho, só limpa o estado - a decisão de baixar continua sendo
    # do usuário, rodando o fetch depois).
    body = h._read_json_body()
    code, label = body.get("code"), body.get("label")
    registry = srv.load_registry()
    registry.get(code, {}).pop(label, None)
    srv.save_registry(registry)
    return h._json({"ok": True})


@rota("POST", "/api/cover/duplicate", travas=("registry",))
def cover_duplicate(h, parts, query):
    body = h._read_json_body()
    code, label = body.get("code"), body.get("label")
    registry = srv.load_registry()
    registry.setdefault(code, {})[label] = {"status": "duplicate"}
    srv.save_registry(registry)
    return h._json({"ok": True})


@rota("POST", "/api/cover/unduplicate", travas=("registry",))
def cover_unduplicate(h, parts, query):
    # mesma lógica do unflag - limpa o registro por completo, não
    # decide nada sozinho, só volta ao estado "não processado".
    body = h._read_json_body()
    code, label = body.get("code"), body.get("label")
    registry = srv.load_registry()
    registry.get(code, {}).pop(label, None)
    srv.save_registry(registry)
    return h._json({"ok": True})


@rota("POST", "/api/cover/rename", travas=("biblioteca", "registry"))
def cover_rename(h, parts, query):
    # Renomeia a capa E tenta a cascata (ROM + save/state) na
    # hora via core.rom_rename. Se a ROM não for encontrada (ou
    # tiver mais de uma batendo, ou já existir uma com o nome
    # novo), a capa ainda é renomeada mas o registro guarda
    # "renamed_pending" - mesmo mecanismo de antes, agora só
    # como fallback pro que a cascata não resolveu sozinha.
    body = h._read_json_body()
    code, label = body.get("code"), body.get("label")
    new_label_raw = (body.get("new_label") or "").strip()
    capas_dir, info = h._cover_path(code, label)
    if not info:
        return h._json({"error": "sistema desconhecido"}, 404)
    if not new_label_raw:
        return h._json({"error": "nome novo vazio"}, 400)
    new_label = sanitize_mod.sanitize_name(new_label_raw)
    if new_label == label:
        return h._json({"error": "nome novo é igual ao atual"}, 400)

    src = None
    for ext in (".png", ".jpg", ".jpeg"):
        candidate = capas_dir / (label + ext)
        if candidate.exists():
            src = candidate
            break
    if not src:
        return h._json({"error": "capa atual não encontrada"}, 404)

    dest = capas_dir / (new_label + src.suffix)
    if dest.exists():
        return h._json({"error": f"já existe uma capa chamada '{new_label}'"}, 409)

    src.rename(dest)

    cfg = srv.load_config()
    roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
    saves_dir = Path(cfg["pc"]["saves_root"]).expanduser()
    states_dir = Path(cfg["pc"]["states_root"]).expanduser()
    cascade = rom_rename_mod.rename_with_cascade(
        roms_root / code, saves_dir, states_dir, label, new_label, info.get("exts", []),
        skip_flat=srv._flat_save_shared(cfg, label),
    )

    registry = srv.load_registry()
    reg_sys = registry.setdefault(code, {})
    reg_sys.pop(label, None)
    if cascade["rom"]["status"] != "renomeado":
        reg_sys[new_label] = {
            "status": "renamed_pending", "old_label": label,
            "rom_status": cascade["rom"]["status"],
        }
    srv.save_registry(registry)
    links = h._follow_rename(cfg, code, label, new_label) if cascade["rom"]["status"] == "renomeado" else {}
    return h._json({
        "ok": True, "new_label": new_label, "file": new_label + src.suffix,
        "cascade": cascade, "links": links,
    })


@rota("POST", "/api/cover/delete", travas=("registry",))
def cover_delete(h, parts, query):
    # Apaga ROM + capa + save/state - usado pelo botão "🗑 Apagar"
    # de qualquer capa, e pra processar as marcadas como
    # duplicada. Sempre tenta apagar tudo, mesmo que algum lado
    # já não exista (limpa o que sobrou).
    body = h._read_json_body()
    code, label = body.get("code"), body.get("label")
    capas_dir, info = h._cover_path(code, label)
    if not info:
        return h._json({"error": "sistema desconhecido"}, 404)

    cfg = srv.load_config()
    if srv._pinned_rom(cfg, code, [label]):
        return h._json({"error": "protegido: " + tv_home_mod.PINNED_REASON}, 409)
    roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
    saves_dir = Path(cfg["pc"]["saves_root"]).expanduser()
    states_dir = Path(cfg["pc"]["states_root"]).expanduser()
    cascade = rom_rename_mod.delete_with_cascade(
        roms_root / code, capas_dir, saves_dir, states_dir, label, info.get("exts", []),
        skip_flat=srv._flat_save_shared(cfg, label),
    )

    registry = srv.load_registry()
    registry.get(code, {}).pop(label, None)
    srv.save_registry(registry)
    return h._json({"ok": True, "cascade": cascade})


@rota("POST", "/api/cover/delete_save")
def cover_delete_save(h, parts, query):
    # Apaga só o save OU state de um jogo (não a ROM/capa) -
    # botão 💾/⏱ na própria capa, pra sistemas RetroArch com
    # save/state achatado (saves_root/states_root, sem
    # subpasta por sistema - por isso não precisa do "code").
    body = h._read_json_body()
    label, kind = body.get("label"), body.get("kind")
    if kind not in ("save", "state"):
        return h._json({"error": "kind precisa ser 'save' ou 'state'"}, 400)
    if not isinstance(label, str) or not srv.nome_de_arquivo_seguro(label):
        return h._json({"error": "label inválido"}, 400)
    code = body.get("code")
    if code is not None and (not isinstance(code, str) or not srv.nome_de_arquivo_seguro(code)):
        return h._json({"error": "sistema inválido"}, 400)
    cfg = srv.load_config()
    root = Path(cfg["pc"]["saves_root" if kind == "save" else "states_root"]).expanduser()
    # Pasta do sistema primeiro (não é compartilhada); a raiz achatada
    # legada só se o label não existir em outro sistema.
    deleted = rom_rename_mod.delete_flat_matches(root / code, label) if code else []
    if not deleted:
        legacy = rom_rename_mod.find_flat_matches(root, label)
        if legacy and srv._flat_save_shared(cfg, label):
            return h._json({"error": f"'{label}' existe em mais de um sistema e divide o mesmo {kind}; apague pelo gerenciador de arquivos depois de conferir"}, 409)
        deleted = rom_rename_mod.delete_flat_matches(root, label)
    return h._json({"ok": True, "deleted": deleted})


@rota("POST", "/api/cover/upload", travas=("registry",))
def cover_upload(h, parts, query):
    body = h._read_json_body()
    code, label = body.get("code"), body.get("label")
    filename, data_b64 = body.get("filename", ""), body.get("data", "")
    capas_dir, info = h._cover_path(code, label)
    if not info:
        return h._json({"error": "sistema desconhecido"}, 404)
    capas_dir.mkdir(parents=True, exist_ok=True)
    ext = Path(filename).suffix.lower()
    if ext not in (".png", ".jpg", ".jpeg"):
        return h._json({"error": f"extensão não suportada: {ext}"}, 400)
    try:
        data = base64.b64decode(data_b64)
    except Exception as e:
        return h._json({"error": f"base64 inválido: {e}"}, 400)
    if len(data) < 100:
        return h._json({"error": "arquivo vazio ou pequeno demais"}, 400)

    dest = capas_dir / (label + ".png")
    # Nunca confia na extensão que o navegador mandou pra decidir se
    # converte - achado em 02/08: várias capas da coleção real
    # tinham bytes JPEG de verdade salvos com nome .png (imagem
    # baixada do Google com extensão errada, por ex.), porque o
    # código antigo só convertia quando ext != ".png". Sempre passa
    # pelo `convert` do ImageMagick, que detecta o formato real pelo
    # conteúdo do arquivo, não pelo nome - idempotente e barato pra
    # um PNG de verdade.
    #
    # Converte pra um destino TEMPORÁRIO, não pro `dest` final -
    # achado 27/08 (bug sinalizado, corrigido agora): antes
    # convertia direto em cima de `dest`, e se a checagem de
    # tamanho abaixo falhasse (conversão "deu certo" mas resultou
    # num PNG minúsculo/corrompido), a capa antiga (ou a
    # inexistência de uma) ficava substituída pelo arquivo ruim
    # mesmo com o endpoint respondendo erro - só um PNG de origem
    # degenerado dispara isso na prática, mas sem aviso nenhum
    # pro usuário de que o disco mudou. Agora só troca pra `dest`
    # de verdade (rename atômico) depois de validar - falha nunca
    # mais mexe no que já existia.
    src_tmp = capas_dir / (label + ".src" + ext + ".tmp")
    dest_tmp = capas_dir / (label + ".dst.png.tmp")
    src_tmp.write_bytes(data)
    conv = subprocess.run(["convert", str(src_tmp), str(dest_tmp)], capture_output=True, text=True)
    src_tmp.unlink(missing_ok=True)
    if conv.returncode != 0 or not dest_tmp.exists() or dest_tmp.stat().st_size < 1000:
        dest_tmp.unlink(missing_ok=True)
        return h._json({"error": f"falha ao converter pra png: {conv.stderr.strip()[:200]}"}, 500)
    dest_tmp.replace(dest)
    old_jpg = capas_dir / (label + ".jpg")
    if old_jpg.exists():
        old_jpg.unlink()
    registry = srv.load_registry()
    registry.setdefault(code, {})[label] = {"status": "manual"}
    srv.save_registry(registry)
    return h._json({"ok": True, "file": label + ".png"})


@rota("POST", "/api/cover/select", travas=("registry",))
def cover_select(h, parts, query):
    body = h._read_json_body()
    code, label = body.get("code"), body.get("label")
    source, name = body.get("source"), body.get("name")
    filename = body.get("filename", "")
    capas_dir, info = h._cover_path(code, label)
    if not info:
        return h._json({"error": "sistema desconhecido"}, 404)
    capas_dir.mkdir(parents=True, exist_ok=True)
    dest = capas_dir / (label + ".png")
    if source == "screenscraper":
        ss_id = body.get("ss_id", "")
        media_url = srv._ss_media_cache.get(f"{code}:{ss_id}")
        ok = screenscraper_mod.download_cover(media_url, dest) if media_url else False
    else:
        ok = srv.download_selected_cover(source, name, info["repo"], filename, dest)
    if not ok:
        return h._json({"error": "download falhou"}, 502)
    old_jpg = capas_dir / (label + ".jpg")
    if old_jpg.exists():
        old_jpg.unlink()
    registry = srv.load_registry()
    registry.setdefault(code, {})[label] = {"status": "manual", "matched": name, "source": source}
    srv.save_registry(registry)
    return h._json({"ok": True})


@rota("POST", "/api/fetch", prefixo=True, partes=3)
def fetch_x(h, parts, query):
    code = parts[2]
    apply = query.get("apply", ["0"])[0] == "1"
    fallback = query.get("fallback", [""])[0]
    if fallback == "0":
        fallback = ""

    job_id = f"{code}-{threading.get_ident()}-{id(object())}"
    q: "queue.Queue" = srv._new_job_queue()
    with srv._jobs_lock:
        srv._jobs[job_id] = q

    t = threading.Thread(
        target=srv._run_registry_job,
        args=(srv.run_fetch_job, job_id, code, apply, fallback), daemon=True)
    t.start()
    return h._json({"job": job_id})


@rota("POST", "/api/library/fetch_covers")
def library_fetch_covers(h, parts, query):
    apply = query.get("apply", ["0"])[0] == "1"
    job_id = srv._start_job(lambda emit: srv.run_library_fetch_covers_job(emit, apply))
    return h._json({"job": job_id})


@rota("POST", "/api/heavy/fetch_covers")
def heavy_fetch_covers(h, parts, query):
    code = query.get("code", [""])[0]
    apply = query.get("apply", ["0"])[0] == "1"
    job_id = srv._start_job(
        lambda emit: srv._run_registry_job(srv.run_heavy_fetch_covers_job, emit, code, apply))
    return h._json({"job": job_id})


@rota("POST", "/api/capas_emuladores")
def capas_emuladores(h, parts, query):
    apply = query.get("apply", ["0"])[0] == "1"
    job_id = srv._start_job(lambda emit: srv.run_capas_emuladores_job(emit, apply))
    return h._json({"job": job_id})


# --- GET ---

@rota("GET", "/api/covers", prefixo=True, partes=3)
def covers_x(h, parts, query):
    code = parts[2]
    cfg = srv.load_config()
    info = cfg["systems"].get(code)
    if not info:
        return h._json({"error": "sistema desconhecido"}, 404)
    capas_root = Path(cfg["pc"]["capas_root"]).expanduser()
    capas_dir = capas_root / info["capas"] / "Named_Boxarts"
    registry = srv.load_registry()
    reg_sys = registry.get(code, {})
    files = sorted(p.name for p in capas_dir.iterdir() if p.suffix.lower() in (".png", ".jpg")) if capas_dir.is_dir() else []
    # saves_root/states_root: pasta do sistema (<root>/<code>/, RetroArch
    # com sort por diretório de conteúdo) + raiz achatada legada
    # (ver core/rom_rename.save_folders). Lista cada pasta UMA vez e
    # faz busca por prefixo via bisect, em vez de escanear a pasta
    # inteira pra cada capa (centenas de capas).
    saves_dir = Path(cfg["pc"]["saves_root"]).expanduser()
    states_dir = Path(cfg["pc"]["states_root"]).expanduser()

    def listed(root):
        return sorted(p.name for d in rom_rename_mod.save_folders(root, code) if d.is_dir() for p in d.iterdir() if p.is_file())
    saves_names, states_names = listed(saves_dir), listed(states_dir)

    def has_flat_match(sorted_names: list, label: str) -> bool:
        prefix = label + "."
        i = bisect.bisect_left(sorted_names, prefix)
        while i < len(sorted_names) and sorted_names[i].startswith(prefix):
            if rom_rename_mod.is_save_of(sorted_names[i], label):
                return True
            i += 1
        return False

    # Arcade: o arquivo/label é o nome curto do romset (ex:
    # "mslug2") - display_name é só pra GUI mostrar "Metal Slug
    # 2" na tela, nunca usado pra rename/apagar (esses sempre
    # operam no label curto de verdade, ver core/rom_rename.py).
    romname_dat = srv.arcade_romname_dat(code)

    # Cruza com a Biblioteca (nome normalizado igual ao
    # matching de capa - tags de região/artigo não devem
    # impedir "Sonic the Hedgehog (USA)" de achar "Sonic the
    # Hedgehog" na planilha - E plataforma mapeando pra este
    # `code`, ver find_for_rom/PLATAFORMA_ROM_CODES; nome igual
    # sozinho não basta, achado 27/08 sobre Celeste Xbox vs
    # Celeste GBA) pra mostrar iniciado/finalizado/platinado/
    # nota direto na galeria - só leitura, não decide nada
    # sozinho.
    library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
    lib_by_norm = library_mod.index_by_rom_name(library_mod.load_library(library_path))

    def biblioteca_info(shown_name: str):
        return library_mod.rom_tracking_info(lib_by_norm, shown_name, code)

    out = []
    for f in files:
        label = Path(f).stem
        status = reg_sys.get(label, {}).get("status")
        display_name = covers_mod.arcade_display_name(label, romname_dat) if romname_dat else None
        out.append({
        "file": f, "label": label, "status": status,
        "flagged": status == "flagged_wrong", "duplicated": status == "duplicate",
        "has_save": has_flat_match(saves_names, label), "has_state": has_flat_match(states_names, label),
        "display_name": display_name,
        "biblioteca": biblioteca_info(display_name or label),
    })

    # ROMs já organizadas mas sem capa nenhuma ainda (nem
    # tentativa registrada) - sem isso ficam invisíveis pra
    # sempre, já que a busca em massa só revê capas que já
    # existem (ver core/covers.py missing_cover_labels).
    if code not in covers_mod.COVERS_EXCLUDED:
        roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
        for label in covers_mod.missing_cover_labels(roms_root, code, info.get("exts", []), capas_dir):
            display_name = covers_mod.arcade_display_name(label, romname_dat) if romname_dat else None
            out.append({
                "file": None, "label": label, "status": "no_cover",
                "flagged": False, "duplicated": False,
                "has_save": has_flat_match(saves_names, label), "has_state": has_flat_match(states_names, label),
                "display_name": display_name,
                "biblioteca": biblioteca_info(display_name or label),
            })

    out.sort(key=lambda item: (item["display_name"] or item["label"]).lower())
    return h._json(out)


@rota("GET", "/images", prefixo=True, se=lambda h, parts: len(parts) >= 3)
def images_x(h, parts, query):
    code = parts[1]
    filename = urllib.parse.unquote("/".join(parts[2:]))
    cfg = srv.load_config()
    info = cfg["systems"].get(code) or heavy_mod.load_heavy_systems(cfg).get(code)
    if not info or not info.get("capas"):
        return h._file(Path("/nonexistent"), "image/png")
    capas_root = Path(cfg["pc"]["capas_root"]).expanduser()
    capas_dir = capas_root / info["capas"] / "Named_Boxarts"
    path = capas_dir / filename
    if not srv.dentro_de(capas_dir, path):
        return h._file(Path("/nonexistent"), "image/png")
    ctype = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    cloud_covers.displayed_rom(cfg,code,path.stem,path)
    # URL com ?v=<mtime> muda junto com a capa; um dia (e não para sempre) para a publicação poder repetir.
    return h._file(path, ctype, max_age=86400 if "v" in query else 0)


@rota("GET", "/library-images", prefixo=True, se=lambda h, parts: len(parts) >= 2)
def library_images_x(h, parts, query):
    # g.capa em library.json já guarda o caminho relativo
    # ("capas/<id>.png") - serve direto a partir daí, mesmo
    # padrão do /images/<code>/<arquivo> das ROMs.
    # Só imagens de capas/ (2.3): antes servia qualquer arquivo da pasta, library.json e o diário inclusive.
    rel_path = urllib.parse.unquote("/".join(parts[1:]))
    cfg = srv.load_config()
    capas_root = (Path(cfg["pc"]["library_root"]).expanduser() / "capas").resolve()
    path = (capas_root.parent / rel_path).resolve()
    if capas_root not in path.parents or path.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
        return h._file(Path("/nonexistent"), "image/png")
    cloud_covers.displayed_library(cfg,rel_path,path)
    return h._file(path, "image/png", max_age=86400 if "v" in query else 0)


@rota("GET", "/api/cover/search")
def cover_search(h, parts, query):
    code = query.get("code", [""])[0]
    q = query.get("q", [""])[0]
    cfg = srv.load_config()
    results = srv.search_cover_candidates(code, q, cfg)
    return h._json(results)


@rota("GET", "/api/cover/search_sgdb")
def cover_search_sgdb(h, parts, query):
    # Busca de capa no SteamGridDB pra escolha MANUAL - serve
    # Biblioteca e ROM pesada, que não têm as fontes dos
    # sistemas leves (libretro-thumbnails/LaunchBox/
    # ScreenScraper só cobrem leve + PS1, ver PLATFORM_MAP).
    # Pedido do usuário 28/08 pra poder "ir capeando todos os
    # jogos de todas as abas" na mão.
    q = query.get("q", [""])[0].strip()
    if len(q) < 2:
        return h._json([])
    cfg = srv.load_config()
    api_key = cfg.get("steamgriddb", {}).get("api_key")
    if not api_key:
        return h._json({"error": "faltando api_key em [steamgriddb] no config.toml"}, 400)
    try:
        results = library_mod.search_covers_steamgriddb(q, api_key)
        with srv._sgdb_urls_lock:
            if len(srv._sgdb_candidate_urls) > 1000:
                srv._sgdb_candidate_urls.clear()
            srv._sgdb_candidate_urls.update(r["url"] for r in results)
        return h._json(results)
    except (OSError, json.JSONDecodeError, KeyError) as e:
        return h._json({"error": f"falha na busca: {e}"}, 502)


@rota("GET", "/api/cover/ss_preview")
def cover_ss_preview(h, parts, query):
    # Proxy da imagem do ScreenScraper - a media_url real (com
    # senha embutida) nunca sai do backend, só os bytes da
    # imagem em si. Ver docstring de core/screenscraper.py.
    code = query.get("code", [""])[0]
    ss_id = query.get("id", [""])[0]
    media_url = srv._ss_media_cache.get(f"{code}:{ss_id}")
    if not media_url:
        h.send_response(404)
        h.end_headers()
        return
    data = screenscraper_mod.fetch_media_bytes(media_url)
    if not data:
        h.send_response(502)
        h.end_headers()
        return
    ctype = "image/png" if data.startswith(b"\x89PNG\r\n\x1a\n") else "image/jpeg"
    h.send_response(200)
    h.send_header("Content-Type", ctype)
    h.send_header("Content-Length", str(len(data)))
    h.end_headers()
    h.wfile.write(data)
    return


@rota("GET", "/api/fetch/stream")
def fetch_stream(h, parts, query):
    job_id = query.get("job", [""])[0]
    with srv._jobs_lock:
        q = srv._jobs.get(job_id)
    if not q:
        return h._json({"error": "job desconhecido"}, 404)
    h.send_response(200)
    h.send_header("Content-Type", "text/event-stream")
    h.send_header("Cache-Control", "no-cache")
    h.end_headers()
    while True:
        # Comentário SSE a cada 15 s sem evento: job longo e calado
        # (wishlist da Steam, ~3 min) tinha a conexão cortada no
        # caminho e a tela dizia que caiu, embora o job terminasse.
        try:
            event = q.get(timeout=srv.SSE_KEEPALIVE_SECONDS)
        except queue.Empty:
            try:
                h.wfile.write(b": ping\n\n")
                h.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                return
            continue
        chunk = f"data: {json.dumps(event)}\n\n".encode()
        try:
            h.wfile.write(chunk)
            h.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            return
        if event.get("type") == "job_done":
            with srv._jobs_lock:
                srv._jobs.pop(job_id, None)
            return
