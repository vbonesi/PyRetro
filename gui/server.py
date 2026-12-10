#!/usr/bin/env python3
"""
PyRetro GUI - Fase 1: galeria de capas + disparo de fetch-covers com
progresso ao vivo. Servidor local, stdlib só (http.server), sem
dependência nova - mesma filosofia do resto do projeto.

Uso:
    python3 gui/server.py [--port 8000]

Abre http://localhost:8000 no navegador. Se quiser acessar do celular,
use o IP da máquina na rede local em vez de localhost (as duas pontas
precisam estar na mesma rede).
"""
import base64
import bisect
import copy
import ipaddress
import gzip
import json
import logging
import queue
import re
import secrets
import shutil
import socket
import subprocess
from glob import escape as glob_escape
import sys
import threading
import tomllib
import traceback
import unicodedata
import urllib.parse
import urllib.request
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from core import adb as adb_mod
from core import catalog_cache
from core import config_backup as config_backup_mod
from core import covers as covers_mod
from core import desktop_env as desktop_env_mod
from core import emu_saves as emu_saves_mod
from core import emu_sync as emu_sync_mod
from core import file_lock as file_lock_mod
from core import generos as generos_mod
from core import heavy_roms as heavy_mod
from core import launchbox as launchbox_mod
from core import library as library_mod
from core import recomp as recomp_mod
from core import onde_roda as onde_roda_mod
from core import memcard as memcard_mod
from core import organize as organize_mod
from core import switch_upload as switch_upload_mod
from core import play as play_mod
from core import pc_games as pc_games_mod
from core import tv as tv_mod
from core import tv_apps as tv_apps_mod
from core import tv_home as tv_home_mod
from core import game_actions as game_actions_mod
from core import playtime as playtime_mod
from core import library_activity
from core import cloud_covers
from core import tv_media as tv_media_mod
from core import tv_saves as tv_saves_mod
from core import mobile_textures as mobile_textures_mod
from core import mobile_roms as mobile_roms_mod
from core import removal as removal_mod
from core import rom_bundles as rom_bundles_mod
from core import cloud_sync as cloud_sync_mod
from core import diagnostics as diagnostics_mod
from core import firstrun as firstrun_mod
from core import recent as recent_mod
from core import playlist as playlist_mod
from core import rom_rename as rom_rename_mod
from core import sanitize as sanitize_mod
from core import screenscraper as screenscraper_mod
from core import serials as serials_mod
from core import game_save_ids
from core import filtro as filtro_mod
from core import sistemas as sistemas_mod
from core import logos as logos_mod
from core import sortear as sortear_mod
from core import storage as storage_mod
from core import rename_links as rename_links_mod
from core import texturas as texturas_mod
from core import capas_emuladores as capas_emu_mod

CONFIG_PATH = ROOT / "config.toml"
EXAMPLE_CONFIG_PATH = ROOT / "config.example.toml"
REGISTRY_PATH = ROOT / "cache" / "covers_registry.json"
HEAVY_CATALOG_PATH = ROOT / "cache" / "heavy_catalog.json"
LOGOS_CACHE = ROOT / "cache" / "logos"
LAST_PLAYED_PATH = ROOT / "cache" / "last_played.json"
TV_PREFS_PATH = ROOT / "cache" / "tv_preferences.json"
PLAYTIME_PATH = ROOT / 'cache' / 'playtime.json'
TV_MEDIA_ROOT = ROOT / 'cache' / 'tv_media'
KEY_ALIASES_PATH = ROOT / 'cache' / 'key_aliases.json'
STEAM_DETAILS_PATH = ROOT / "cache" / "steam_appdetails.json"  # S8: appdetails por appid
# {nome limpo: nome real da pasta} do Switch - listar a NSW inteira via
# rclone leva minutos, inviável num clique da tela, então o mapa fica
# cacheado e é atualizado junto com "🔄 Switch"/library-refresh switch.
SWITCH_PASTAS_PATH = ROOT / "cache" / "switch_pastas.json"
STATIC_DIR = Path(__file__).parent / "static"
TRANSFER_LOCK_KEY = ROOT / "cache" / "transferencias"
def _record_emulator_time(session, seconds):
    if seconds >= 1:
        playtime_mod.record(PLAYTIME_PATH, recent_mod.rom_key(session['code'], session['name']), seconds,
                            source='emulator', event=session['session'])
        cfg=load_config();path=cloud_sync_mod.library_file(cfg)
        lib=library_mod.load_library(path)
        game=library_mod.find_for_rom(library_mod.index_by_rom_name(lib), session['name'], session['code'])
        if game:
            library_activity.update(cfg, game['id'],event=session['session'],seconds=seconds)


def _cloud_after_download(cfg):
    """Ao terminar o download de um jogo: traz da nuvem os saves de outros dispositivos (pulls e pushes;
    conflito fica para a tela). Antes isso rodava ao abrir o jogo e segurava o Jogar por até 30 s
    (07/11/2026). Com um jogo aberto não mexe nos saves: a sincronização ao fechar cuida disso."""
    if not cloud_sync_mod.auto(cfg) or PLAY_SESSIONS.status().get('status') == 'running':
        return None
    return cloud_sync_mod.sync(cfg)


def _cloud_after_play():
    cfg = load_config()
    try:
        if cloud_sync_mod.auto(cfg):
            cloud_sync_mod.sync(cfg)
    finally:
        LIBRARY_POLLER.trigger()


PLAY_SESSIONS = play_mod.Sessions(record=_record_emulator_time, after=_cloud_after_play)
LIBRARY_POLLER = cloud_sync_mod.LibraryPoller(lambda: load_config())

COVERS_EXCLUDED = covers_mod.COVERS_EXCLUDED
CSRF_TOKEN = secrets.token_urlsafe(32)

_jobs: dict[str, "queue.Queue"] = {}
_jobs_lock = threading.Lock()

# Serializa TODO ciclo ler-modificar-gravar do library.json. A GUI é
# multi-thread (ThreadingHTTPServer) e ainda pode ter job de fundo
# mexendo no mesmo arquivo (library-refresh, fetch-covers) enquanto o
# usuário clica na tela pelo celular - sem isso, duas escritas
# simultâneas viram "lost update": as duas carregam a mesma versão, e a
# última a gravar apaga a alteração da outra (ex: marcar "finalizado"
# some sozinho). A gravação em si já é atômica (ver
# core/library.save_library); esta trava cuida do outro lado, que é a
# leitura ficar consistente com a escrita que vem depois.
_library_lock = threading.RLock()
_registry_lock = threading.RLock()
_config_lock = threading.RLock()
_transfer_lock = threading.Lock()
_sgdb_urls_lock = threading.Lock()
_ss_cache_lock = threading.Lock()
_sgdb_candidate_urls: set[str] = set()
MAX_COVER_DOWNLOAD = 15 * 1024 * 1024
MAX_JSON_BODY = 22 * 1024 * 1024  # comporta uma capa de 15 MB em base64 + JSON
JOB_QUEUE_SIZE = 1000


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Uma URL aprovada não pode redirecionar o downloader para a rede interna."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


SSE_KEEPALIVE_SECONDS = 15


def _new_job_queue() -> "queue.Queue":
    return queue.Queue(maxsize=JOB_QUEUE_SIZE)


def _emit_job(q: "queue.Queue", event: dict) -> None:
    """Fila limitada: cliente SSE abandonado não cresce memória sem fim."""
    try:
        q.put_nowait(event)
    except queue.Full:
        try:
            q.get_nowait()
        except queue.Empty:
            pass
        q.put_nowait(event)


@contextmanager
def _library_transaction(path: Path):
    """Lock reentrante da GUI + flock compartilhado com CLI/helpers."""
    with _library_lock:
        with file_lock_mod.exclusive(path):
            yield


@contextmanager
def _registry_transaction():
    """Serializa o registry entre jobs, rotas HTTP e a CLI."""
    with _registry_lock:
        with file_lock_mod.exclusive(REGISTRY_PATH):
            yield


@contextmanager
def _config_transaction():
    with _config_lock:
        with file_lock_mod.exclusive(CONFIG_PATH):
            yield


def _run_registry_job(worker, *args):
    with _registry_transaction():
        return worker(*args)


def _run_exclusive_log_job(worker, emit, *args):
    if not _transfer_lock.acquire(blocking=False):
        emit({"type": "log", "line": "já existe uma transferência/sincronização em andamento"})
        return
    try:
        with file_lock_mod.exclusive(TRANSFER_LOCK_KEY):
            return worker(emit, *args)
    finally:
        _transfer_lock.release()


def _run_exclusive_heavy_send(job_id: str, code: str, name: str, overwrite: bool):
    if not _transfer_lock.acquire(blocking=False):
        q = _jobs[job_id]
        _emit_job(q, {"type": "error", "message": "já existe uma transferência/sincronização em andamento"})
        _emit_job(q, {"type": "job_done"})
        return
    try:
        with file_lock_mod.exclusive(TRANSFER_LOCK_KEY):
            return run_heavy_send_job(job_id, code, name, overwrite)
    finally:
        _transfer_lock.release()


def _start_job(worker) -> str:
    """Cria um job genérico rodando `worker(emit)` em thread separada -
    `emit(dict)` empilha um evento na mesma fila/stream SSE que
    /api/fetch/stream já serve (genérico por job_id, não olha o tipo).
    Qualquer exceção não tratada dentro de `worker` vira um evento
    "error" em vez de derrubar o servidor; "job_done" sempre é emitido
    por último, mesmo em erro, pra quem está ouvindo saber que acabou."""
    job_id = f"job-{threading.get_ident()}-{id(object())}"
    q: "queue.Queue" = _new_job_queue()
    with _jobs_lock:
        _jobs[job_id] = q

    def emit(event: dict) -> None:
        _emit_job(q, event)

    def run():
        try:
            worker(emit)
        except Exception as e:
            emit({"type": "error", "message": str(e)})
        finally:
            emit({"type": "job_done"})

    threading.Thread(target=run, daemon=True).start()
    return job_id

# "code:ss_id" -> media_url real do ScreenScraper (com credenciais
# embutidas) - NUNCA mandado pro cliente, só usado pelo proxy de
# preview e pelo download final. Em memória, por processo - some ao
# reiniciar o servidor, o que é aceitável (busca de novo re-popula).
_ss_media_cache: dict[str, str] = {}


# arcade_romname_dat/light_rom_display_names moradas em core/covers.py
# desde 31/08 (o preenchimento de gênero, core/generos.py, precisava
# delas sem depender de gui/) - importadas no topo do arquivo.
arcade_romname_dat = covers_mod.arcade_romname_dat
light_rom_display_names = covers_mod.light_rom_display_names


def nome_de_arquivo_seguro(nome: str) -> bool:
    """True se `nome` pode virar nome de arquivo sem escapar da pasta
    de destino. Achado 28/08 numa auditoria: os endpoints de capa
    montavam o caminho com `capas_dir / f"{label}.png"` usando o label
    que veio da requisição, sem nenhuma checagem - um label com "../"
    escrevia FORA da pasta de capas (o servidor escuta em 0.0.0.0, ou
    seja, qualquer um na rede local conseguiria). Só falhou no teste
    por acaso, porque a contagem de "../" caiu numa pasta inexistente.
    Recusa separador de diretório, "..", nome vazio e caminho absoluto."""
    if not nome or nome in (".", ".."):
        return False
    if "/" in nome or "\\" in nome or "\x00" in nome:
        return False
    return True


def dentro_de(base: Path, alvo: Path) -> bool:
    """True se `alvo` (depois de resolvido) está dentro de `base` -
    segunda linha de defesa pra caminho montado a partir de entrada do
    usuário, ver nome_de_arquivo_seguro. Usa resolve() nos dois lados
    pra não ser enganado por symlink ou "..".."""
    try:
        base_r, alvo_r = base.resolve(), alvo.resolve()
    except OSError:
        return False
    return base_r == alvo_r or base_r in alvo_r.parents


def _flat_save_shared(cfg: dict, label: str) -> bool:
    """saves_root/states_root são achatados: se o label existe em 2+
    sistemas, o .srm/.state é do outro jogo também - cascata não toca."""
    codes = list(cfg.get("systems", {})) + list(heavy_mod.load_heavy_systems(cfg))
    roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
    return len(rom_rename_mod.systems_with_label(roms_root, codes, label)) > 1


def com_versao(url: str, arquivo: Path) -> str:
    """`url` + "?v=<mtime>" - achado 28/08: trocar a capa de um jogo
    parecia não funcionar ("não é possível substituir capa"). O arquivo
    ERA substituído no disco, mas /images e /library-images servem sem
    nenhum header de cache, então o navegador continuava mostrando a
    imagem antiga (cache heurístico) - a URL era idêntica, ele não
    tinha motivo pra buscar de novo. Com o mtime na query, trocar o
    arquivo troca a URL e o navegador busca; arquivo que não mudou
    mantém a URL e segue cacheado (importante: a galeria tem centenas
    de imagens, desligar cache pra todas seria pior)."""
    try:
        return f"{url}?v={int(arquivo.stat().st_mtime)}"
    except OSError:
        return url


def rom_normalized_names_by_code(cfg: dict) -> dict:
    """{codigo: {nomes normalizados}} de TODA ROM que existe de verdade
    - leve (arquivo local, todo sistema) + pesada (catálogo cacheado).
    Por código (não um set achatado) porque cruzar com a Biblioteca
    exige nome E plataforma batendo (ver core.library.
    rom_code_for_plataforma e is_rom_backed abaixo) - nome igual em
    sistemas diferentes pode ser jogo DIFERENTE de verdade (achado
    27/08: "Celeste" comprado no Xbox e um "Celeste.gba" - quase
    certamente ROM-hack/demake amador - são jogos diferentes que só
    têm o nome igual; cruzar só por nome misturava os dois, contra o
    pedido explícito do usuário de separar por plataforma)."""
    roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
    by_code = {}

    for code, info in cfg["systems"].items():
        by_code[code] = {covers_mod.normalize(d) for d in light_rom_display_names(code, info, roms_root)}
        if code == "ARCADE":
            # Sem a tabela de nomes em cache, o display cai no código do set; os títulos do DAT local cobrem.
            from core import playlist as playlist_mod
            for n in playlist_mod.list_local_names(code, roms_root, info.get("exts", [])):
                by_code[code].update(library_mod.rom_name_keys(Path(n).stem, code))

    heavy = heavy_mod.load_heavy_systems(cfg)
    catalog = sortear_mod.load_heavy_catalog(HEAVY_CATALOG_PATH)
    for code in heavy:
        names = set()
        for item in catalog.get(code, []):
            stem = item["name"] if item["is_dir"] else Path(item["name"]).stem
            names.add(covers_mod.normalize(stem))
        by_code[code] = names

    return by_code


def is_rom_backed(game: dict, rom_names_by_code: dict) -> bool:
    """True quando `game` (registro da Biblioteca) é, na verdade, uma
    ROM que já mora numa aba de sistema - plataforma gravada mapeia pra
    um código ROM conhecido (`core.library.rom_code_for_plataforma`,
    nunca um fuzzy guess) E o nome bate com um item real desse mesmo
    código. Plataforma não mapeada (Steam/Xbox/GOG/etc, ou qualquer
    texto não reconhecido) nunca retorna True, mesmo que o nome
    coincida com alguma ROM de outro sistema - ver docstring de
    PLATAFORMA_ROM_CODES em core/library.py."""
    code = library_mod.rom_code_for_plataforma(game["plataforma"])
    if not code:
        return False
    return covers_mod.normalize(game["nome"]) in rom_names_by_code.get(code, set())


def load_config() -> dict:
    # Exceção comum (não sys.exit): o servidor responde 500 em JSON e o assistente de primeiros
    # passos (/api/setup) ainda funciona numa instalação sem config.toml.
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"config.toml não encontrado - abra o PyRetro (modo TV) para criar, ou copie config.example.toml para {CONFIG_PATH}")
    with open(CONFIG_PATH, "rb") as f:
        return heavy_mod.with_defaults(storage_mod.apply_config(tomllib.load(f)))


def search_cover_candidates(code: str, query: str, cfg: dict) -> list:
    """Busca por substring (não exata, não fuzzy com trava - aqui quem
    decide é o humano olhando a prévia) nas três fontes integradas.
    Usado pela tela de "capa errada, buscar outra opção".

    Ordem = prioridade: ScreenScraper primeiro (curadoria melhor,
    pedido do usuário), depois LaunchBox, libretro-thumbnails por
    último. Importa de verdade porque o resultado final é truncado em
    40 itens (results[:40]) - achado real: uma busca por título comum
    já enche as 40 vagas só com libretro-thumbnails (o índice inteiro
    do repo, substring solta acha muita coisa), o que antes fazia o
    ScreenScraper (adicionado por último) nunca aparecer."""
    # Leve OU pesado (mesmo critério de _cover_path) - pedido do
    # usuário 01/09: "ROMs pesadas não tem botão de editar". O resto da
    # função já cobre pesado nas 3 fontes (screenscraper_mod.SYSTEM_MAP
    # e launchbox_mod.PLATFORM_MAP foram estendidos com os 5 sistemas
    # pesados em 28/08, e "repo" existe tanto em [systems] quanto em
    # [heavy_systems]) - só faltava não devolver vazio de cara aqui.
    sysinfo = cfg["systems"].get(code) or heavy_mod.load_heavy_systems(cfg).get(code)
    if not sysinfo:
        return []
    q_norm = covers_mod.normalize(query)
    if not q_norm:
        return []
    results = []

    if code in screenscraper_mod.SYSTEM_MAP:
        try:
            ss_results = screenscraper_mod.search_game(code, query, cfg)
        except NotImplementedError:
            ss_results = []
        for r in ss_results:
            ss_id = r["id"]
            with _ss_cache_lock:
                if len(_ss_media_cache) >= 1000:
                    _ss_media_cache.pop(next(iter(_ss_media_cache)))
                _ss_media_cache[f"{code}:{ss_id}"] = r["media_url"]
            results.append({
                "source": "screenscraper", "name": r["name"], "ss_id": ss_id,
                "preview": f"/api/cover/ss_preview?code={urllib.parse.quote(code)}&id={urllib.parse.quote(str(ss_id))}",
            })

    if code in launchbox_mod.PLATFORM_MAP:
        index = launchbox_mod.build_index()
        for norm_name, entry in index.get(code, {}).items():
            # index[code][nome] = [filename_ou_None, nome_original,
            # genero_en_ou_None] desde 31/08 (extensão pra cobrir
            # gênero, ver core/launchbox.build_index) - achado ao
            # reproduzir o "Erro na busca (HTTP 500)" relatado: esse
            # desempacote continuava esperando o par antigo
            # [filename, nome], e agora quebrava em TODA busca que
            # passasse pelo LaunchBox (a maioria). filename None
            # (entrada só de gênero, sem imagem catalogada) não vira
            # resultado de capa - não tem o que mostrar.
            filename, orig_name = entry[0], entry[1]
            if filename and q_norm in norm_name:
                results.append({
                    "source": "launchbox", "name": orig_name, "filename": filename,
                    "preview": launchbox_mod.IMAGE_BASE_URL + filename,
                })

    repo = sysinfo["repo"]
    base_url = f"https://raw.githubusercontent.com/libretro-thumbnails/{repo}/master/Named_Boxarts/"
    for name in covers_mod.load_tree(repo):
        if q_norm in covers_mod.normalize(name):
            results.append({
                "source": "libretro", "name": name,
                "preview": base_url + urllib.parse.quote(name + ".png"),
            })

    return results[:40]


def _organize_sources(cfg: dict) -> dict:
    """Origens do Organizar: a pasta de entrada dentro das ROMs e a pasta de downloads."""
    roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
    return {"organizar": roms_root / cfg["pc"].get("organizar_dir", "0-Organizar"),
            "downloads": Path(cfg["pc"].get("downloads_dir", "~/Downloads")).expanduser().resolve()}


def _organize_trash(cfg: dict):
    fallback = Path(cfg["pc"]["backups_root"]).expanduser() / "Organizar substituídos"
    return lambda path: organize_mod._trash(path, fallback=fallback)


# Cada gravação da Biblioteca agenda um snapshot na nuvem (se [cloud] estiver configurado).
# Só a Biblioteca real entra no diário/nuvem: testes que gravam outro library.json (ex.: id "a", nome "A") não podem poluí-lo.
def _is_real_library(path):
    try:
        return Path(path).resolve() == cloud_sync_mod.library_file(load_config()).resolve()
    except Exception:
        logging.getLogger("pyretro").exception("não deu para saber se %s é a Biblioteca; fora do diário", path)
        return False
def registrar_ganchos():
    """Liga o diário e o envio à nuvem às gravações da Biblioteca. Chamado só pelo main(): importar este módulo
    (testes) não pode agendar um Timer que dispara depois, já com o config.toml real (auditoria T1)."""
    def agendar(path):
        if _is_real_library(path):
            cloud_sync_mod.schedule_library_snapshot(lambda: load_config())

    def anotar(path, before, after):
        if _is_real_library(path):
            cloud_sync_mod.record_library_change(load_config(), before, after)
    anotar.pyretro_diario = True  # instalar_diario() não duplica o gancho neste processo
    if any(getattr(h, "pyretro_diario", False) for h in library_mod.AFTER_SAVE_DIFF):
        return
    library_mod.AFTER_SAVE.append(agendar)
    library_mod.AFTER_SAVE_DIFF.append(anotar)


def _removal_entry(cfg: dict, code: str, entry: str) -> str:
    """O catálogo identifica a ROM pelo nome sem extensão; a remoção precisa do arquivo. Resolve o
    arquivo no PC (descritor de disco primeiro); sem arquivo local devolve `entry` como veio."""
    info = heavy_mod.downloadable_systems(cfg).get(code) or {}
    root = Path(cfg["pc"]["roms_root"]).expanduser() / code
    if (root / entry).is_file():
        return entry
    exts = {"." + e.lower().lstrip(".") for e in info.get("exts", [])}
    matches = sorted((p for p in root.glob(glob_escape(entry) + ".*") if p.is_file() and p.suffix.lower() in exts),
                     key=lambda p: (p.suffix.lower() not in (".cue", ".m3u", ".gdi"), p.name))
    return matches[0].name if matches else entry


def _drive_files_for(cfg: dict, code: str, entry: str, local: dict | None) -> list:
    """Analisa o grafo do próprio Drive; dados compartilhados nunca entram na remoção."""
    remote=mobile_roms_mod._drive_remote(cfg,code,'').rstrip('/')
    rows=mobile_roms_mod._rclone_json(['lsjson','-R','--hash','--files-only',remote])
    if not isinstance(rows,list) or len(rows)>20000:raise ValueError('índice remoto inválido ou grande demais')
    inventory={}
    for row in rows:
        path=row.get('Path','');rom_bundles_mod.relative(path)
        if path in inventory:raise ValueError('caminho duplicado no Drive')
        inventory[path]={'path':remote+'/'+path,'id':row.get('ID',''),'size':row.get('Size',0),'hash':row.get('Hashes',{}),'mtime':row.get('ModTime','')}
    if entry not in inventory:return []
    if code=='ARCADE':
        from core import arcade
        parents=arcade.load_dat(arcade.dat_dir(cfg))
        others=[name for name in inventory if name!=entry and Path(name).suffix.lower() in ('.zip','.7z')]
        if any(Path(name).stem not in parents for name in others):raise removal_mod.Blocked('DAT de Arcade incompleto; dependências não verificadas no Drive')
        if arcade.dependents(entry,others,parents):raise removal_mod.Blocked('arquivo usado por outros jogos de Arcade; cópia do Drive preservada')
    def read(path):
        done=subprocess.run(['rclone','cat',remote+'/'+path],capture_output=True,timeout=120)
        if done.returncode or len(done.stdout)>1024*1024:raise ValueError('descritor indisponível no Drive')
        return done.stdout.decode('utf-8-sig')
    members,_=removal_mod.remote_members(entry,inventory,read)
    return [inventory[path] for path in members]


def _removal_plan(cfg: dict, scope: str, code: str, entry: str) -> dict:
    """Prévia de remover um jogo (core/removal.py): arquivos exclusivos no PC, cópias no Drive,
    proteções e permissões. A escrita no Drive só vale com `[rclone] can_write = true` (o rclone
    deste PC foi configurado somente leitura)."""
    if not isinstance(code,str) or not re.fullmatch(r'[A-Z0-9]{1,12}',code):raise ValueError('sistema inválido')
    mobile_roms_mod._system(cfg,code)
    rom_bundles_mod.relative(entry)
    entry = _removal_entry(cfg, code, entry)
    try:
        local = mobile_roms_mod.removal_plan(cfg, code, entry)
    except (ValueError, LookupError, OSError):
        local = None
    if code == "ARCADE" and local and entry in local["remove"]:
        # Um zip "pai" que outro jogo local ainda usa não sai: o clone deixaria de rodar.
        from core import arcade
        root = Path(cfg["pc"]["roms_root"]).expanduser() / code
        users = arcade.dependents(entry, [p.name for p in root.glob("*.zip")], arcade.load_dat(arcade.dat_dir(cfg)))
        if users:
            local = {**local, "remove": [f for f in local["remove"] if f != entry], "preserve": [*local["preserve"], entry]}
    protected = []
    lib_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
    if lib_path.is_file():
        index = library_mod.index_by_rom_name(library_mod.load_library(lib_path))
        for record in library_mod.records_for_rom(index, Path(entry).stem, code):
            if record.get("iniciado") and not record.get("finalizado"):
                protected.append(f"jogo iniciado e não finalizado: {record.get('nome')}")
    can_write = bool(cfg.get("rclone", {}).get("can_write"))
    drive_list = _drive_files_for(cfg, code, entry, local) if scope in ("drive", "both") and can_write else None
    return removal_mod.plan(scope, code, entry, local_plan=local, drive_list=drive_list, protected=protected,
                            can_write_drive=can_write, running=PLAY_SESSIONS.status().get("status") == "running")


def _removal_apply(cfg: dict, body: dict) -> dict:
    scope, code, entry = body.get("scope"), body.get("code", ""), body.get("entry", "")
    current = _removal_plan(cfg, scope, code, entry)
    root = Path(cfg["pc"]["roms_root"]).expanduser() / code
    trash = _organize_trash(cfg)
    def local_trash(relative):
        path = (root / relative).resolve()
        if not path.is_relative_to(root.resolve()) or not path.is_file():
            raise ValueError("arquivo fora da pasta do sistema ou já removido")
        trash(path)
    def drive_trash(item):
        done = subprocess.run(["rclone", "deletefile", item["path"]], capture_output=True, text=True, timeout=120)
        if done.returncode != 0:
            raise OSError(done.stderr.strip() or "rclone falhou")
    return removal_mod.apply(current, body.get("token"), body.get("confirm"), trash=local_trash, drive_trash=drive_trash)


def _organize_cover(cfg: dict, code: str, label: str, image: Path | None) -> str | None:
    """Capa do item recém-organizado: a imagem deixada ao lado (substitui a atual) ou um
    candidato com o mesmo nome (sem região/tags) nas bases de ROM. Nunca chuta parecido."""
    info = cfg["systems"].get(code) or heavy_mod.load_heavy_systems(cfg).get(code)
    if not info or not info.get("capas"):
        return None
    capas_dir = Path(cfg["pc"]["capas_root"]).expanduser() / info["capas"] / "Named_Boxarts"
    capas_dir.mkdir(parents=True, exist_ok=True)
    dest = capas_dir / f"{label}.png"
    registry = load_registry()
    if image is not None and image.is_file():
        tmp = capas_dir / f"{label}.dst.png.tmp"
        conv = subprocess.run(["convert", str(image), str(tmp)], capture_output=True, timeout=60)
        if conv.returncode == 0 and tmp.exists() and tmp.stat().st_size > 1000:
            tmp.replace(dest)
            registry.setdefault(code, {})[label] = {"status": "manual", "source": "imagem ao lado"}
            save_registry(registry)
            return "imagem"
        tmp.unlink(missing_ok=True)
    want = organize_mod._norm(re.sub(r"\(.*?\)|\[.*?\]", "", label))
    try:
        candidates = search_cover_candidates(code, label, cfg)
    except Exception:
        return None
    for item in candidates:
        if organize_mod._norm(re.sub(r"\(.*?\)|\[.*?\]", "", item.get("name", ""))) != want:
            continue
        try:  # uma fonte fora do ar não impede a próxima
            if item["source"] == "screenscraper":
                media_url = _ss_media_cache.get(f"{code}:{item.get('ss_id', '')}")
                ok = screenscraper_mod.download_cover(media_url, dest) if media_url else False
            else:
                ok = download_selected_cover(item["source"], item["name"], info.get("repo", ""), item.get("filename", ""), dest)
        except Exception:
            ok = False
        if ok:
            registry.setdefault(code, {})[label] = {"status": "manual", "matched": item["name"], "source": item["source"]}
            save_registry(registry)
            return item["source"]
    return None


def _organize_genre(cfg: dict, code: str, label: str) -> str | None:
    """Gênero pelo ScreenScraper e, sem resposta, pelo LaunchBox; grava no cadastro da ROM."""
    genero = None
    try:
        genero = screenscraper_mod.buscar_genero(code, label, cfg)
    except Exception:
        genero = None
    if not genero:
        try:
            genero = launchbox_mod.find_genero(code, label, launchbox_mod.build_index())
        except Exception:
            genero = None
    if not genero:
        return None
    genero = generos_mod._normalizar(genero)
    info = cfg["systems"].get(code) or heavy_mod.load_heavy_systems(cfg).get(code) or {}
    plataforma = info.get("capas") if code in cfg["systems"] else info.get("nome", code)
    library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
    with _library_transaction(library_path):
        library = library_mod.load_library(library_path)
        game = library_mod.get_or_create_for_rom(library, label, code, plataforma or code, f"rom:{code}")
        library_mod.update_game(library, game["id"], "genero", genero)
        library_mod.save_library(library_path, library)
    return genero


def download_selected_cover(source: str, name: str, repo: str, filename: str, dest: Path) -> bool:
    """Baixa o candidato que o usuário escolheu na tela de busca manual
    e grava em dest (sempre .png - RetroArch só exibe thumbnail nesse
    formato). Reaproveita o fallback via API do GitHub que já existe
    pro libretro-thumbnails (cache do raw.githubusercontent.com às
    vezes serve resposta velha/truncada).

    Sempre converte via `convert`, mesmo quando a extensão declarada já
    é ".png" - achado em 02/08 que confiar na extensão (do nome do
    arquivo do LaunchBox, ou assumir que libretro-thumbnails sempre
    serve PNG de verdade) deixou capas reais da coleção com bytes JPEG
    dentro de um arquivo .png. `convert` detecta o formato pelo
    conteúdo, não pelo nome - idempotente pra um PNG de verdade."""
    src_ext = ".png"
    if source == "libretro":
        url = f"https://raw.githubusercontent.com/libretro-thumbnails/{repo}/master/Named_Boxarts/{urllib.parse.quote(name + '.png')}"
    else:
        src_ext = Path(filename).suffix or ".jpg"
        url = launchbox_mod.IMAGE_BASE_URL + filename
    tmp = dest.with_suffix(src_ext + ".tmp")

    r = subprocess.run(
        ["curl", "-sL", "--max-time", "20", "-o", str(tmp), "-w", "%{http_code}", url],
        capture_output=True, text=True,
    )
    ok = r.stdout.strip() == "200" and tmp.exists() and tmp.stat().st_size > 1000

    if not ok and source == "libretro":
        tmp.unlink(missing_ok=True)
        try:
            data = covers_mod._download_via_api(repo, name)
        except covers_mod.RateLimited:
            data = None
        if data and len(data) > 1000:
            tmp.write_bytes(data)
            ok = True

    if not ok:
        tmp.unlink(missing_ok=True)
        return False

    conv = subprocess.run(["convert", str(tmp), str(dest)], capture_output=True, text=True)
    tmp.unlink(missing_ok=True)
    return conv.returncode == 0 and dest.exists() and dest.stat().st_size > 1000


def write_settings_paths(updates: dict) -> None:
    """Atualiza só as chaves de caminho dentro de [pc]/[android] no
    config.toml, preservando o resto do arquivo (comentários, [systems],
    [cores]) intacto - regex linha a linha em vez de reescrever o TOML
    inteiro (tomllib da stdlib só lê, não escreve)."""
    with _config_transaction():
        text = CONFIG_PATH.read_text()
        lines = text.splitlines(keepends=True)
        section = None
        for i, line in enumerate(lines):
            stripped = line.strip()
            if stripped.startswith("[") and stripped.endswith("]"):
                section = stripped.strip("[]")
                continue
            if section in updates:
                m = re.match(r'^(\s*)([A-Za-z0-9_]+)(\s*=\s*)"([^"]*)"(.*?)(\r?\n?)$', line)
                if m and m.group(2) in updates[section]:
                    indent, key, eq, _old_val, rest, newline = m.groups()
                    new_val = updates[section][key].replace("\\", "\\\\").replace('"', '\\"')
                    lines[i] = f'{indent}{key}{eq}"{new_val}"{rest}{newline}'
        _save_config_text("".join(lines))


def _save_config_text(text: str) -> None:
    tmp = CONFIG_PATH.with_name(CONFIG_PATH.name + ".tmp")
    tmp.write_text(text)
    tmp.replace(CONFIG_PATH)


def validar_settings_paths(updates: dict) -> str | None:
    """Devolve a mensagem de erro, ou None para um lote seguro."""
    if not isinstance(updates, dict) or not updates:
        return "configuração vazia"
    home = Path.home().resolve()
    for section, values in updates.items():
        if section not in ("pc", "android") or not isinstance(values, dict):
            return "seção de configuração inválida"
        for key, value in values.items():
            if not isinstance(key, str) or not isinstance(value, str):
                return "caminho inválido"
            value = value.strip()
            if section == "android" and key == "device_serial":
                # Serial do adb, não caminho; vazio = detectar o aparelho conectado.
                if value and not re.fullmatch(r"[A-Za-z0-9._:-]{1,64}", value):
                    return f"serial do celular inválido: {section}.{key}"
                continue
            if not value or "\x00" in value or "\n" in value or "\r" in value:
                return f"caminho inválido em {section}.{key}"
            if section == "pc" and key == "organizar_dir":
                # Nome da pasta de entrada dentro de roms_root (ex.: "0-Organizar"), não um caminho.
                if "/" in value or "\\" in value or value in (".", ".."):
                    return f"pasta de organizar deve ser só um nome dentro das ROMs: {section}.{key}"
            elif section == "pc":
                path = Path(value).expanduser()
                if not path.is_absolute() or path.resolve() in (Path("/"), home):
                    return f"caminho do PC precisa ser absoluto e específico: {section}.{key}"
            elif not value.startswith("/") or value == "/":
                return f"caminho do Android precisa ser absoluto e específico: {section}.{key}"
    return None


def add_memcard_entry(console: str, label: str, path: str) -> None:
    """Adiciona uma entrada nova em [memcards.<console>] preservando o
    resto do config.toml, mesmo espírito de write_settings_paths mas
    pra chave citada ("Slot 1" = "...") em vez de chave = valor simples
    - insere logo após o cabeçalho da seção (cria a seção se ainda não
    existir, ex: usuário nunca configurou nenhum card de PS2)."""
    with _config_transaction():
        text = CONFIG_PATH.read_text()
        lines = text.splitlines(keepends=True)
        header = f"[memcards.{console}]"
        esc_label = label.replace("\\", "\\\\").replace('"', '\\"')
        esc_path = path.replace("\\", "\\\\").replace('"', '\\"')
        new_line = f'"{esc_label}" = "{esc_path}"\n'
        for i, line in enumerate(lines):
            if line.strip() == header:
                j = i + 1
                while j < len(lines) and not lines[j].strip().startswith("["):
                    j += 1
                lines.insert(j, new_line)
                _save_config_text("".join(lines))
                return
        if lines and not lines[-1].endswith("\n"):
            lines[-1] += "\n"
        lines.append(f"\n{header}\n{new_line}")
        _save_config_text("".join(lines))


def remove_memcard_entry(console: str, label: str) -> bool:
    """Remove a linha da entrada em [memcards.<console>] - só
    desregistra do config.toml, nunca apaga o arquivo do card (mesmo
    princípio de "nunca apaga nada sozinho" do resto do projeto)."""
    with _config_transaction():
        text = CONFIG_PATH.read_text()
        lines = text.splitlines(keepends=True)
        header = f"[memcards.{console}]"
        esc_label = label.replace("\\", "\\\\").replace('"', '\\"')
        key_re = re.compile(rf'^\s*"{re.escape(esc_label)}"\s*=')
        in_section = False
        for i, line in enumerate(lines):
            stripped = line.strip()
            if stripped.startswith("[") and stripped.endswith("]"):
                in_section = (stripped == header)
                continue
            if in_section and key_re.match(line):
                del lines[i]
                _save_config_text("".join(lines))
                return True
        return False


def load_registry() -> dict:
    return json.loads(REGISTRY_PATH.read_text()) if REGISTRY_PATH.exists() else {}


def save_registry(registry: dict) -> None:
    REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = REGISTRY_PATH.with_name(REGISTRY_PATH.name + ".tmp")
    tmp.write_text(json.dumps(registry, indent=1, ensure_ascii=False))
    tmp.replace(REGISTRY_PATH)


def run_fetch_job(job_id: str, code: str, apply: bool, fallback_source: str) -> None:
    """fallback_source: "" (busca normal, libretro-thumbnails), "launchbox"
    ou "screenscraper" (segunda passada só nos no_match, um botão por
    fonte na GUI - "🔍 Buscar no LaunchBox"/"🔍 Buscar no ScreenScraper")."""
    q = _jobs[job_id]

    def emit(event: dict) -> None:
        _emit_job(q, event)

    try:
        cfg = load_config()
        capas_root = Path(cfg["pc"]["capas_root"]).expanduser()
        systems = cfg["systems"]
        registry = load_registry()

        targets = list(systems.keys()) if code == "all" else [code]

        for sys_code in targets:
            sysinfo = systems.get(sys_code)
            if not sysinfo:
                continue

            if not fallback_source:
                def on_progress(label, status, i, total, _code=sys_code):
                    emit({"type": "progress", "code": _code, "label": label, "status": status, "i": i, "total": total})

                result = covers_mod.process_system(
                    sys_code, sysinfo["capas"], sysinfo["repo"], capas_root, registry, apply=apply,
                    on_progress=on_progress,
                )
                emit({"type": "system_done", "code": sys_code, "result": {
                    "exact": result["exact"], "fuzzy": len(result["fuzzy"]),
                    "no_match": result["no_match"], "cached": result["cached"],
                }})
            elif fallback_source == "launchbox":
                if sys_code not in launchbox_mod.PLATFORM_MAP:
                    continue
                index = launchbox_mod.build_index()

                def on_progress(label, status, i, total, _code=sys_code):
                    emit({"type": "progress", "code": _code, "label": label, "status": status, "i": i, "total": total})

                found = launchbox_mod.process_system_fallback(
                    sys_code, sysinfo["capas"], capas_root, registry, index, apply=apply, on_progress=on_progress,
                )
                emit({"type": "system_done", "code": sys_code, "result": {"found": found}})
            elif fallback_source == "screenscraper":
                if sys_code not in screenscraper_mod.SYSTEM_MAP:
                    continue

                def on_progress(label, status, i, total, _code=sys_code):
                    emit({"type": "progress", "code": _code, "label": label, "status": status, "i": i, "total": total})

                found = screenscraper_mod.process_system_fallback(
                    sys_code, sysinfo["capas"], capas_root, registry, cfg, apply=apply, on_progress=on_progress,
                )
                emit({"type": "system_done", "code": sys_code, "result": {"found": found}})

            save_registry(registry)
    except Exception as e:
        emit({"type": "error", "message": str(e)})
    finally:
        emit({"type": "job_done"})


def run_heavy_send_job(job_id: str, code: str, name: str, overwrite: bool) -> None:
    """Envia UM item de console pesado pro celular via adb - pode
    demorar (arquivos de GB), roda em thread separada. Reaproveita a
    mesma fila/stream SSE do run_fetch_job (genérica por job_id, não
    importa o tipo de job)."""
    q = _jobs[job_id]

    def emit(event: dict) -> None:
        _emit_job(q, event)

    try:
        cfg = load_config()
        heavy = heavy_mod.load_heavy_systems(cfg)
        sysinfo = heavy.get(code)
        if not sysinfo:
            emit({"type": "error", "message": f"sistema pesado desconhecido: {code}"})
            return

        roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
        jogos_root = cfg["android"]["jogos_root"]
        serial = cfg["android"].get("device_serial") or None

        emit({"type": "progress", "code": code, "label": name, "status": "conectando", "i": 0, "total": 1})
        try:
            serial = adb_mod.ensure_connected(serial)
        except adb_mod.AdbError as e:
            emit({"type": "error", "message": str(e)})
            return

        emit({"type": "progress", "code": code, "label": name, "status": "enviando", "i": 0, "total": 1})
        ok, msg = heavy_mod.send_to_phone(
            code, name, roms_root, jogos_root, serial, sysinfo.get("exts", []), overwrite=overwrite,
        )
        emit({"type": "system_done", "code": code, "result": {"ok": ok, "message": msg}})
    except Exception as e:
        emit({"type": "error", "message": str(e)})
    finally:
        emit({"type": "job_done"})


def run_heavy_download_job(job_id: str, code: str, name: str) -> None:
    """Baixa UM item do Google Drive pro PC via rclone - pode demorar
    (arquivos de GB), roda em thread separada. Reaproveita a mesma
    fila/stream SSE genérica por job_id."""
    q = _jobs[job_id]

    def emit(event: dict) -> None:
        _emit_job(q, event)

    try:
        cfg = load_config()
        if code not in heavy_mod.downloadable_systems(cfg):
            emit({"type": "error", "message": f"sistema desconhecido: {code}"})
            return
        roms_root = Path(cfg["pc"]["roms_root"]).expanduser()

        emit({"type": "progress", "code": code, "label": name, "status": "baixando", "i": 0, "total": 1})
        ok, msg = heavy_mod.download_from_drive(code, name, roms_root, cfg)
        if ok:
            try:
                emit({"type": "progress", "code": code, "label": name, "status": "baixando saves", "i": 1, "total": 1})
                synced = _cloud_after_download(cfg)
                if synced and (synced["errors"] or synced["conflicts"]):
                    msg += f" Saves: {len(synced['conflicts'])} conflito(s) e {len(synced['errors'])} erro(s); veja em Saves."
            except Exception as error:  # noqa: BLE001 - o jogo já baixou; save fica para a próxima sincronização
                msg += f" Saves não sincronizados: {error}"
        emit({"type": "system_done", "code": code, "result": {"ok": ok, "message": msg}})
    except Exception as e:
        emit({"type": "error", "message": str(e)})
    finally:
        emit({"type": "job_done"})



# Pacotes de textura em instalação ("alvo:id") - impede dois cliques/abas
# baixando o mesmo pacote de GB ao mesmo tempo.
_texturas_em_andamento: set = set()
_texturas_lock = threading.Lock()
_TEXTURAS_PASTA_ROM = {"PS2": "PS2", "PSP": "PSP"}
_TEXTURAS_EXTS = (".zip", ".7z", ".rar")


def _texturas_serial_celular(cfg: dict):
    """Serial adb do celular, ou None se não houver aparelho conectado."""
    try:
        return adb_mod.ensure_connected(cfg["android"].get("device_serial") or None)
    except adb_mod.AdbError:
        return None


def _texturas_sistemas(alvo: str) -> list:
    return texturas_mod.sistemas_celular() if alvo == "celular" else texturas_mod.sistemas_suportados()


def _texturas_lista(alvo: str = "pc") -> dict:
    cfg = load_config()
    roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
    serial = _texturas_serial_celular(cfg) if alvo == "celular" else None
    nomes = {}
    out = []
    for p in texturas_mod.carregar_catalogo():
        sis = p["sistema"]
        if sis not in _texturas_sistemas(alvo):
            continue
        if sis not in nomes:
            pasta = roms_root / _TEXTURAS_PASTA_ROM[sis]
            nomes[sis] = [f.name for f in pasta.iterdir()] if pasta.is_dir() else []
        with _texturas_lock:
            andamento = f"{alvo}:{p['id']}" in _texturas_em_andamento
        if alvo == "celular":
            est = texturas_mod.estado_celular(p, serial) if serial else {"instalado": False, "arquivos": 0}
        else:
            est = texturas_mod.estado(p, cfg)
        out.append({**{k: p[k] for k in ("id", "sistema", "id_jogo", "nome", "tamanho", "origem")},
                    **est, "tem_rom": texturas_mod.tem_rom(p, nomes[sis]), "em_andamento": andamento})
    return {"pacotes": out, "alvo": alvo, "celular_ok": serial is not None if alvo == "celular" else None,
            "sistemas": _texturas_sistemas(alvo),
            "importar_dir": str(_texturas_importar_dir(cfg))}


def _texturas_importar_dir(cfg: dict) -> Path:
    return Path((cfg.get("texturas") or {}).get("importar_dir") or "~/Downloads").expanduser()


def _texturas_pacote(body: dict, cfg: dict) -> dict:
    """Pacote do catálogo (body.id) ou um pacote local (body.sistema + body.id_jogo): o
    arquivo local só pode vir da pasta de importação, por nome, nunca por caminho."""
    if body.get("id"):
        return texturas_mod.achar_pacote(str(body["id"]))
    sistema, id_jogo = str(body.get("sistema", "")), str(body.get("id_jogo", ""))
    if sistema not in texturas_mod.sistemas_suportados() + texturas_mod.sistemas_celular():
        raise texturas_mod.TexturaErro(f"sistema desconhecido: {sistema!r}")
    return {"id": f"local-{sistema.lower()}-{id_jogo.lower()}", "sistema": sistema, "id_jogo": id_jogo,
            "nome": f"Importado ({id_jogo})", "arquivo": "local"}


def _texturas_arquivo_local(body: dict, cfg: dict):
    if body.get('upload'):
        try:return mobile_textures_mod.uploaded(body['upload'])
        except ValueError as error:raise texturas_mod.TexturaErro(str(error)) from None
    nome = body.get("arquivo")
    if not nome:
        return None
    if not isinstance(nome, str) or "/" in nome or "\\" in nome or nome.startswith(".") or "\x00" in nome:
        raise texturas_mod.TexturaErro("informe só o nome do arquivo, que deve estar na pasta de importação")
    pasta = _texturas_importar_dir(cfg).resolve()
    f = (pasta / nome).resolve()
    if f.parent != pasta or not f.is_file() or f.suffix.lower() not in _TEXTURAS_EXTS:
        raise texturas_mod.TexturaErro(f"arquivo .zip/.7z/.rar não encontrado em {pasta}")
    return f


def run_texturas_instalar_job(emit, chave: str, alvo: str, body: dict) -> None:
    baixado_do_link = None
    try:
        cfg = load_config()
        pacote = _texturas_pacote(body, cfg)
        arquivo = _texturas_arquivo_local(body, cfg)
        sha1_link = ""
        if body.get("url"):
            # Link escolhido pelo usuário: sem hash de referência, então o SHA-1 calculado vai na mensagem final.
            limite = int(float((cfg.get("texturas") or {}).get("limite_gb", 12)) * 1024 ** 3)
            arquivo, sha1 = texturas_mod.baixar_url(str(body["url"]), emit, limite=limite)
            baixado_do_link = arquivo
            sha1_link = f" SHA-1 do arquivo baixado: {sha1}."
        if alvo == "celular":
            serial = _texturas_serial_celular(cfg)
            if not serial:
                raise texturas_mod.TexturaErro("celular não conectado por adb")
            n = texturas_mod.instalar_celular(pacote, serial, emit, arquivo)
            aviso = ""
            try:
                texturas_mod.set_loading_celular(pacote["sistema"], pacote["id_jogo"], serial)
            except texturas_mod.TexturaErro as e:
                aviso = f" Aviso: não consegui ligar a opção no emulador ({e})."
        else:
            n = texturas_mod.instalar(pacote, cfg, emit, arquivo)
            aviso = ""
            try:
                texturas_mod.set_loading(pacote["sistema"])
            except texturas_mod.TexturaErro as e:
                aviso = f" Aviso: ligue a opção de texturas no emulador ({e})."
        emit({"type": "system_done", "result": {"ok": True, "message": f"{n} arquivos instalados.{aviso}{sha1_link}"}})
    except (texturas_mod.TexturaErro, OSError) as e:
        emit({"type": "system_done", "result": {"ok": False, "message": str(e)}})
    finally:
        if baixado_do_link is not None:
            baixado_do_link.unlink(missing_ok=True)  # cache/ fica no Drive sincronizado
        with _texturas_lock:
            _texturas_em_andamento.discard(chave)


# A partir daqui: jobs que usam o helper genérico _start_job (evento
# {"type": "log", "line": ...} - texto livre, mesmo conteúdo que a CLI
# já printava) em vez do formato progress/system_done específico de
# capas acima - operações administrativas não têm "por item" natural
# que valha a pena estruturar (backup, sync, sanitize são por lote).

def run_library_refresh_job(emit, source: str, apply: bool) -> None:
    """heroic/steam/switch via core/library.py - psn/xbox de propósito
    não entram aqui (decisão do usuário, ver docs/changelog.md 27/08).
    Mesmo princípio de sempre (nunca escreve sem apply explícito):
    calcula e mostra o merge de qualquer jeito (só em memória), só
    grava em disco se `apply`."""
    cfg = load_config()
    library_root = Path(cfg["pc"]["library_root"]).expanduser()
    library_path = library_root / "library.json"
    if source == "heroic":
        owned = library_mod.read_heroic_libraries(cfg.get("heroic", {}))
        label = "Heroic (Epic+GOG+Amazon)"
    elif source == "steam":
        owned = library_mod.read_steam_library(cfg.get("steam", {}))
        label = "Steam"
    elif source == "switch":
        roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
        owned = library_mod.read_switch_library(roms_root, cfg) + library_mod.read_switch2_library(roms_root, cfg)
        label = "Nintendo Switch e Switch 2 (pastas NSW/ e NSW2/)"
        # Aproveita a varredura (que já pagou o custo do rclone) pra
        # guardar o mapa nome-limpo -> pasta real, usado pela tela de
        # decompor coletânea.
        try:
            mapa = library_mod.mapa_pastas_switch(roms_root, cfg)
            SWITCH_PASTAS_PATH.parent.mkdir(parents=True, exist_ok=True)
            SWITCH_PASTAS_PATH.write_text(json.dumps(mapa, indent=1, ensure_ascii=False))
            emit({"type": "log", "line": f"mapa de pastas do Switch atualizado ({len(mapa)})"})
        except OSError as e:
            emit({"type": "log", "line": f"não consegui salvar o mapa de pastas: {e}"})
    else:
        emit({"type": "log", "line": f"fonte desconhecida: {source}"})
        return

    def merge_and_maybe_save():
        library = library_mod.load_library(library_path)
        result = library_mod.merge_owned(library, owned)
        if apply:
            library_mod.save_library(library_path, library)
        return library, result

    if apply:
        with _library_transaction(library_path):
            library, result = merge_and_maybe_save()
    else:
        library, result = merge_and_maybe_save()

    emit({"type": "log", "line": f"{label}: {len(owned)} jogo(s) possuído(s)"})
    emit({"type": "log", "line": f"novo(s): {result['added']}   já rastreado(s): {result['merged']}"})
    for a, b in result["possible_dupes"]:
        emit({"type": "log", "line": f"possível duplicata: '{a}' ~ '{b}' (não mesclado)"})
    if apply:
        emit({"type": "log", "line": f"salvo - {len(library['games'])} jogo(s) no total"})
    else:
        emit({"type": "log", "line": "(modo simulação - nada foi salvo, marque \"aplicar\")"})


def run_wishlist_sync_job(emit, source: str, texto: str, apply: bool) -> None:
    """Lista de desejos (pedido do usuário 11/09: "sincronizar com a
    Wishlist da Steam ... PSN e Xbox eu gerenciaria manualmente").
    Steam via API pública (só precisa do steamid64 já em [steam],
    perfil/lista têm que estar públicos); PSN/Xbox não têm API de
    wishlist confiável, então o usuário digita a lista aqui mesmo -
    mesma decisão de sempre pra essas duas fontes (ver
    run_library_refresh_job).

    Steam continua sendo sincronização de verdade (`sync_wishlist`): a
    lista vem da API ao vivo, então "não veio" significa mesmo "saiu da
    wishlist" e o registro pode perder a marca. PSN/Xbox são SÓ adição
    (`add_to_wishlist`) desde 21/09 - tratar o texto digitado como a
    lista completa apagou a lista duas vezes (154 registros em 21/09,
    125 em 12/09). Lá, tirar da lista é ação item a item pelo ✎ da aba
    Desejados (/api/wishlist/remove e /api/wishlist/comprado)."""
    cfg = load_config()
    library_root = Path(cfg["pc"]["library_root"]).expanduser()
    library_path = library_root / "library.json"
    capas_dir = library_root / "capas"
    fonte = f"wishlist:{source}"
    wishlist_appids, generos_por_nome = {}, {}

    if source == "steam":
        try:
            emit({"type": "log", "line": "consultando a lista da Steam (a primeira vez leva alguns minutos)..."})

            def progresso(feitos, total):
                if total and (feitos % 10 == 0 or feitos == total):
                    emit({"type": "log", "line": f"Steam: {feitos} de {total} jogos"})

            itens = library_mod.read_steam_wishlist(cfg.get("steam", {}), progress=progresso,
                                                   cache_path=STEAM_DETAILS_PATH)
        except (ValueError, RuntimeError) as e:
            emit({"type": "log", "line": f"erro: {e}"})
            return
        nomes = [it["nome"] for it in itens]
        plataforma = "Steam"
        generos_por_nome = {it["nome"]: it["genero"] for it in itens if it.get("genero")}
        wishlist_appids = {covers_mod.normalize(it["nome"]): it["appid"] for it in itens}
    elif source in library_mod.WISHLIST_MANUAIS:
        nomes = [linha.strip() for linha in (texto or "").splitlines()
                 if linha.strip() and not linha.strip().startswith("#")]
        plataforma = library_mod.WISHLIST_MANUAIS[source]
    else:
        emit({"type": "log", "line": f"fonte desconhecida: {source}"})
        return

    if not nomes:
        emit({"type": "log", "line": "lista vazia"})
        return

    # Só a Steam pode remover; PSN/Xbox/Switch só acrescentam (ver docstring).
    sincronizar = library_mod.sync_wishlist if source == "steam" else library_mod.add_to_wishlist

    def sync_and_maybe_save():
        library = library_mod.load_library(library_path)
        result = sincronizar(library, fonte, plataforma, nomes)
        novos = [g for g in library["games"] if g["id"] in result["novos_ids"]]
        for game in novos:
            genero = generos_por_nome.get(game["nome"])
            if genero and not game.get("genero"):
                game["genero"] = generos_mod._normalizar(genero)
        if apply:
            library_mod.save_library(library_path, library)
        return library, result, novos

    if apply:
        with _library_transaction(library_path):
            library, result, novos = sync_and_maybe_save()
    else:
        library, result, novos = sync_and_maybe_save()

    rotulo = "jogo(s) na lista atual" if source == "steam" else "jogo(s) recebido(s)"
    emit({"type": "log", "line": f"{fonte}: {len(nomes)} {rotulo}"})
    emit({"type": "log", "line": f"  novo(s): {result['adicionados']}   já tinha: {result['ja_tinha']}"})
    if source == "steam":
        saiu = result.get("saiu", [])
        emit({"type": "log", "line": f"  saiu da wishlist da Steam: {len(saiu)} (os cards ficam; nada foi apagado)"})
        for g in saiu[:30]:
            emit({"type": "log", "line": f"    aviso: {g['nome']}"})
    else:
        emit({"type": "log", "line": "  (nada é removido aqui - pra tirar da lista use o ✎ do jogo)"})

    if not apply:
        emit({"type": "log", "line": "(modo simulação - nada foi salvo, marque \"aplicar\")"})
        return

    emit({"type": "log", "line": f"salvo - {len(library['games'])} jogo(s) no total"})

    if novos:
        api_key = cfg.get("steamgriddb", {}).get("api_key")
        if api_key:
            emit({"type": "log", "line": f"buscando capa pro(s) {len(novos)} novo(s)..."})
            steam_appids = dict(library_mod.steam_appid_index(cfg.get("steam", {})))
            steam_appids.update(wishlist_appids)
            r = library_mod.fetch_covers({"games": novos}, capas_dir, api_key,
                                          steam_appids=steam_appids, cfg=cfg)
            emit({"type": "log", "line": f"  {r}"})
            capas_por_id = {g["id"]: g.get("capa") for g in novos if g.get("capa")}
            if capas_por_id:
                with _library_transaction(library_path):
                    atual = library_mod.load_library(library_path)
                    for game in atual["games"]:
                        if not game.get("capa") and game["id"] in capas_por_id:
                            game["capa"] = capas_por_id[game["id"]]
                    library_mod.save_library(library_path, atual)

        if source != "steam":
            emit({"type": "log", "line": "buscando gênero pro(s) novo(s)..."})
            r2 = generos_mod.preencher_generos_biblioteca(cfg, apply=True)
            emit({"type": "log", "line": f"  {r2}"})


def run_library_add_job(emit, games_text: str, plataforma: str, fonte: str, apply: bool) -> None:
    cfg = load_config()
    library_root = Path(cfg["pc"]["library_root"]).expanduser()
    library_path = library_root / "library.json"
    owned = [
        {"nome": line.strip(), "plataforma": plataforma, "fonte": fonte}
        for line in games_text.splitlines() if line.strip() and not line.strip().startswith("#")
    ]
    if not owned:
        emit({"type": "log", "line": "lista vazia"})
        return

    def merge_and_maybe_save():
        library = library_mod.load_library(library_path)
        result = library_mod.merge_owned(library, owned)
        if apply:
            library_mod.save_library(library_path, library)
        return library, result

    if apply:
        with _library_transaction(library_path):
            library, result = merge_and_maybe_save()
    else:
        library, result = merge_and_maybe_save()
    emit({"type": "log", "line": f"{len(owned)} jogo(s) na lista - novo(s): {result['added']}   "
                                  f"já rastreado(s): {result['merged']}"})
    for a, b in result["possible_dupes"]:
        emit({"type": "log", "line": f"possível duplicata: '{a}' ~ '{b}' (não mesclado)"})

    if apply:
        emit({"type": "log", "line": f"salvo - {len(library['games'])} jogo(s) no total"})
    else:
        emit({"type": "log", "line": "(modo simulação - nada foi salvo)"})


def run_library_fetch_covers_job(emit, apply: bool) -> None:
    cfg = load_config()
    api_key = cfg.get("steamgriddb", {}).get("api_key")
    if not api_key:
        emit({"type": "log", "line": "faltando api_key em [steamgriddb] no config.toml"})
        return

    library_root = Path(cfg["pc"]["library_root"]).expanduser()
    library_path = library_root / "library.json"
    library = library_mod.load_library(library_path)
    capas_dir = library_root / "capas"

    total = sum(1 for g in library["games"] if not g["capa"])
    if total == 0:
        emit({"type": "log", "line": "todo jogo já tem capa"})
        return
    emit({"type": "log", "line": f"{total} jogo(s) sem capa"})

    if not apply:
        emit({"type": "log", "line": "(modo simulação - marque \"aplicar\" pra baixar de verdade)"})
        return
    emit({"type": "log", "line": "montando índice de appid da Steam (capa oficial)..."})
    steam_appids = library_mod.steam_appid_index(cfg.get("steam", {}))
    emit({"type": "log", "line": f"{len(steam_appids)} jogo(s) da Steam com capa oficial disponível"})
    emit({"type": "log", "line": "buscando capas (Steam + SteamGridDB, pode demorar)..."})

    counter = {"i": 0}

    def persistir_capas():
        capas_por_id = {g["id"]: g.get("capa") for g in library["games"] if g.get("capa")}
        if not capas_por_id:
            return
        with _library_transaction(library_path):
            atual = library_mod.load_library(library_path)
            mudou = False
            for game in atual["games"]:
                if not game.get("capa") and game["id"] in capas_por_id:
                    game["capa"] = capas_por_id[game["id"]]
                    mudou = True
            if mudou:
                library_mod.save_library(library_path, atual)

    def on_progress(nome, status):
        counter["i"] += 1
        emit({"type": "progress", "code": "biblioteca", "label": nome, "status": status,
              "i": counter["i"], "total": total})
        if counter["i"] % 20 == 0:
            persistir_capas()

    result = library_mod.fetch_covers(library, capas_dir, api_key, on_progress=on_progress,
                                      steam_appids=steam_appids, cfg=cfg)
    persistir_capas()
    emit({"type": "log", "line": f"baixado(s): {result['baixado']} ({result['via_steam']} Steam, {result['via_ss']} ScreenScraper)   "
                                  f"sem_match: {result['sem_match']}   erro: {result['erro']}"})


def run_heavy_fetch_covers_job(emit, code: str, apply: bool) -> None:
    """Capa pra ROM pesada usando TODAS as fontes do projeto, em
    cascata - cada passada só tenta o que a anterior não resolveu
    (pedido do usuário 28/08: "e as outras fontes que usamos, não é
    melhor? faz ele procurar em todas"). Ordem = qualidade de
    curadoria, do melhor pro mais genérico:
    1. libretro-thumbnails (`covers.process_system_cloud`) - mesma
       lógica/match do `fetch-covers-cloud` da CLI, só que lendo a
       lista de jogos do catálogo CACHEADO em vez de chamar rclone ao
       vivo (~90s por sistema, inviável num botão). Pulado no PS1, que
       está em COVERS_EXCLUDED (repo grande demais pra API do GitHub).
    2. ScreenScraper - a fonte de melhor curadoria segundo o usuário
       (ver ordem em search_cover_candidates). Passou a cobrir os
       sistemas pesados em 28/08 (ids conferidos contra a API real,
       ver SYSTEM_MAP).
    3. LaunchBox - idem, cobertura nova pros pesados (PLATFORM_MAP).
    4. SteamGridDB pro que ainda sobrou - o mais genérico, mas o único
       que pega jogo obscuro/fan-art.
    As passadas 2 e 3 reaproveitam `process_system_fallback` dos
    módulos, que já lê o registry pra saber quem ficou sem match."""
    cfg = load_config()
    heavy = heavy_mod.load_heavy_systems(cfg)
    sysinfo = heavy.get(code)
    if not sysinfo:
        emit({"type": "log", "line": f"sistema pesado desconhecido: {code}"})
        return

    capas_root = Path(cfg["pc"]["capas_root"]).expanduser()
    capas_dir = capas_root / sysinfo["capas"] / "Named_Boxarts"
    catalog = sortear_mod.load_heavy_catalog(HEAVY_CATALOG_PATH)
    items = catalog.get(code, [])
    if not items:
        emit({"type": "log", "line": f"catálogo de {code} vazio - rode \"🔄 Atualizar catálogo\" antes"})
        return
    labels = sorted({(i["name"] if i["is_dir"] else Path(i["name"]).stem) for i in items})
    emit({"type": "log", "line": f"{len(labels)} jogo(s) no catálogo de {code}"})

    faltando = [lb for lb in labels if not any((capas_dir / f"{lb}{e}").is_file() for e in (".png", ".jpg"))]
    emit({"type": "log", "line": f"{len(faltando)} sem capa ainda"})
    if not faltando:
        return
    if not apply:
        emit({"type": "log", "line": "(modo simulação - marque \"aplicar\" pra baixar de verdade)"})
        return

    def ainda_sem_capa():
        return [lb for lb in faltando
                if not any((capas_dir / f"{lb}{e}").is_file() for e in (".png", ".jpg"))]

    registry = load_registry()
    if code not in COVERS_EXCLUDED:
        emit({"type": "log", "line": "1/4 libretro-thumbnails..."})
        result = covers_mod.process_system_cloud(
            code, sysinfo["capas"], sysinfo["repo"], capas_root, faltando, registry, apply=True,
        )
        save_registry(registry)
        emit({"type": "log", "line": f"  exato: {result['exact']}   fuzzy (não aplicado): {len(result['fuzzy'])}   "
                                      f"sem_match: {result['no_match']}"})
    else:
        emit({"type": "log", "line": f"1/4 libretro-thumbnails pulado ({code} está em COVERS_EXCLUDED)"})

    # ScreenScraper e LaunchBox trabalham em cima do registry (só
    # reprocessam quem ficou "no_match"), então quem nunca passou pelo
    # libretro (PS1) precisa ser marcado antes, senão as duas não têm o
    # que reprocessar.
    reg_sys = registry.setdefault(code, {})
    for label in ainda_sem_capa():
        if label not in reg_sys:
            reg_sys[label] = {"status": "no_match"}
    save_registry(registry)

    for passo, (nome_fonte, mod, suportado) in enumerate([
        ("ScreenScraper", screenscraper_mod, code in screenscraper_mod.SYSTEM_MAP),
        ("LaunchBox", launchbox_mod, code in launchbox_mod.PLATFORM_MAP),
    ], start=2):
        restam = len(ainda_sem_capa())
        if not restam:
            break
        if not suportado:
            emit({"type": "log", "line": f"{passo}/4 {nome_fonte} pulado ({code} não mapeado)"})
            continue
        emit({"type": "log", "line": f"{passo}/4 {nome_fonte} pros {restam} restantes..."})
        try:
            if mod is screenscraper_mod:
                achou = mod.process_system_fallback(
                    code, sysinfo["capas"], capas_root, registry, cfg, apply=True)
            else:
                achou = mod.process_system_fallback(
                    code, sysinfo["capas"], capas_root, registry, mod.build_index(), apply=True)
            save_registry(registry)
            emit({"type": "log", "line": f"  achou: {achou}"})
        except Exception as e:
            emit({"type": "log", "line": f"  {nome_fonte} falhou: {type(e).__name__}: {str(e)[:120]}"})

    api_key = cfg.get("steamgriddb", {}).get("api_key")
    if not api_key:
        emit({"type": "log", "line": "4/4 SteamGridDB pulado (faltando api_key em [steamgriddb])"})
        return

    ainda_faltando = ainda_sem_capa()
    emit({"type": "log", "line": f"4/4 SteamGridDB pros {len(ainda_faltando)} restantes..."})
    baixado = sem_match = erro = 0
    for i, label in enumerate(ainda_faltando, 1):
        try:
            url = library_mod.find_cover_steamgriddb(label, api_key)
        except Exception:
            erro += 1
            continue
        if not url:
            sem_match += 1
            emit({"type": "progress", "code": code, "label": label, "status": "sem_match",
                  "i": i, "total": len(ainda_faltando)})
            continue
        capas_dir.mkdir(parents=True, exist_ok=True)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": library_mod._BROWSER_USER_AGENT})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = r.read()
        except Exception:
            erro += 1
            continue
        # Mesmo cuidado do upload manual: grava num temporário e só
        # converte pro .png final (o formato que o RetroArch exibe).
        tmp = capas_dir / f"{label}.sgdb.tmp"
        tmp.write_bytes(data)
        conv = subprocess.run(["convert", str(tmp), str(capas_dir / f"{label}.png")],
                              capture_output=True, text=True)
        tmp.unlink(missing_ok=True)
        if conv.returncode == 0:
            baixado += 1
            registry.setdefault(code, {})[label] = {"status": "manual", "source": "steamgriddb"}
            emit({"type": "progress", "code": code, "label": label, "status": "baixado",
                  "i": i, "total": len(ainda_faltando)})
        else:
            erro += 1
    save_registry(registry)
    emit({"type": "log", "line": f"  baixado: {baixado}   sem_match: {sem_match}   erro: {erro}"})


def run_heavy_catalog_job(emit) -> None:
    cfg = load_config()
    emit({"type": "log", "line": "consultando o Google Drive (pode demorar - ~90s por sistema)..."})
    catalog = sortear_mod.refresh_heavy_catalog(cfg)
    for code, names in catalog.items():
        emit({"type": "log", "line": f"{code}: {len(names)} jogo(s)"})
    sortear_mod.save_heavy_catalog(HEAVY_CATALOG_PATH, catalog)
    total = sum(len(n) for n in catalog.values())
    emit({"type": "log", "line": f"catálogo salvo - {total} jogo(s) no total"})


def run_capas_emuladores_job(emit, apply: bool) -> None:
    """Liga as capas do PyRetro ao PCSX2 (symlinks)."""
    contagem: dict = {}
    for a in capas_emu_mod.plano(load_config(), apply):
        contagem[a["estado"]] = contagem.get(a["estado"], 0) + 1
        if a["estado"] not in ("ok", "sem capa"):
            motivo = f" ({a['motivo']})" if a.get("motivo") else ""
            emit({"type": "log", "line": f"[{a['alvo']}] {a['estado']}: {a.get('destino', '')}{motivo}"})
    emit({"type": "log", "line": "resumo: " + ", ".join(f"{k} {v}" for k, v in sorted(contagem.items()))})
    if not apply:
        emit({"type": "log", "line": "(modo simulação - nada foi criado)"})


def run_backup_config_job(emit, target: str, apply: bool) -> None:
    cfg = load_config()
    backups_root = Path(cfg["pc"]["backups_root"]).expanduser()
    targets = ["pc", "android"] if target == "all" else [target]

    if "pc" in targets:
        plan = config_backup_mod.backup_pc(cfg, backups_root, apply=apply)
        emit({"type": "log", "line": f"[PC] -> {plan['dest']}"})
        if apply:
            for k, v in plan["counts"].items():
                emit({"type": "log", "line": f"  {k}: {v} arquivo(s) copiado(s)"})

    if "android" in targets:
        try:
            serial = adb_mod.ensure_connected(cfg["android"].get("device_serial") or None)
        except adb_mod.AdbError as e:
            emit({"type": "log", "line": f"[Android] erro de adb: {e}"})
            serial = None
        if serial:
            plan = config_backup_mod.backup_android(cfg, backups_root, serial, apply=apply)
            emit({"type": "log", "line": f"[Android] -> {plan['dest']}"})
            if apply:
                for k, v in plan["counts"].items():
                    ok = plan["ok"][k]
                    emit({"type": "log", "line": f"  {k}: {v} arquivo(s)" + ("" if ok else "  FALHOU")})

    if not apply:
        emit({"type": "log", "line": "(modo simulação - nada foi copiado)"})


def run_sanitize_names_job(emit, target: str, apply: bool) -> None:
    cfg = load_config()
    capas_root = Path(cfg["pc"]["capas_root"]).expanduser()
    roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
    roots = []
    if target in ("all", "capas"):
        roots.append(("Capas", capas_root))
    if target in ("all", "roms"):
        roots.append(("ROMs", roms_root))

    for label, root in roots:
        results = sanitize_mod.scan_and_rename(root, apply=apply)
        if not results:
            emit({"type": "log", "line": f"{label}: nada pra renomear"})
            continue
        for r in results:
            old_name, new_name = Path(r["old"]).name, Path(r["new"]).name
            emit({"type": "log", "line": f"[{label}] {r['status']}: {old_name} -> {new_name}"})

    if not apply:
        emit({"type": "log", "line": "(modo simulação - nada foi renomeado)"})


def run_rebuild_playlist_job(emit, code: str, target: str, apply: bool) -> None:
    cfg = load_config()
    sysinfo = cfg["systems"].get(code)
    if not sysinfo:
        emit({"type": "log", "line": f"sistema desconhecido em [systems]: '{code}'"})
        return
    db_name = f"{sysinfo['capas']}.lpl"
    exts = sysinfo.get("exts", [])
    targets = ["pc", "android"] if target == "all" else [target]

    if "pc" in targets:
        roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
        content_dir = roms_root / code
        dest = Path(cfg["pc"]["retroarch_root"]).expanduser() / "playlists" / db_name
        names = playlist_mod.list_local_names(code, roms_root, exts)
        emit({"type": "log", "line": f"[PC] {len(names)} jogo(s) em {content_dir}"})
        if apply and names:
            items = [(str(content_dir / n), Path(n).stem) for n in names]
            pl = playlist_mod.make_playlist(items, str(content_dir), exts, db_name)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(json.dumps(pl, indent=1, ensure_ascii=False))
            emit({"type": "log", "line": f"[PC] gravado em {dest}"})

    if "android" in targets:
        jogos_root = cfg["android"]["jogos_root"]
        remote_content_dir = f"{jogos_root.rstrip('/')}/{code}"
        remote_dest = f"{cfg['android']['retroarch_root'].rstrip('/')}/playlists/{db_name}"
        try:
            serial = adb_mod.ensure_connected(cfg["android"].get("device_serial") or None)
        except adb_mod.AdbError as e:
            emit({"type": "log", "line": f"[Android] erro de adb: {e}"})
            return
        names = playlist_mod.list_remote_names(code, jogos_root, exts, serial)
        emit({"type": "log", "line": f"[Android] {len(names)} jogo(s) em {remote_content_dir}"})
        if apply and names:
            items = [(f"{remote_content_dir}/{n}", Path(n).stem) for n in names]
            pl = playlist_mod.make_playlist(items, remote_content_dir, exts, db_name)
            tmp_dir = ROOT / "cache" / "playlists_tmp"
            ok = playlist_mod.push_playlist(pl, remote_dest, serial, tmp_dir)
            emit({"type": "log", "line": f"[Android] {'enviado' if ok else 'FALHOU'}"})

    if not apply:
        emit({"type": "log", "line": "(modo simulação - nada foi escrito)"})


def run_emu_sync_job(emit, source: str, apply: bool) -> None:
    cfg = load_config()
    sources = list(emu_sync_mod.SOURCES) if source == "all" else [source]
    local_mode = emu_sync_mod.running_in_termux()
    serial = None
    if not local_mode:
        try:
            serial = adb_mod.ensure_connected(cfg["android"].get("device_serial") or None)
        except adb_mod.AdbError as e:
            emit({"type": "log", "line": f"erro de adb: {e}"})
            return

    all_actions, all_conflicts = [], []
    for src in sources:
        result = emu_sync_mod.plan(src, cfg, serial=serial, local_mode=local_mode)
        all_actions += result["actions"]
        all_conflicts += result["conflicts"]

    if not all_actions and not all_conflicts:
        emit({"type": "log", "line": "nada pra sincronizar (tudo já igual nas três pontas)"})
        return
    for a in all_actions:
        emit({"type": "log", "line": f"[{a['source']}] {a['direction']}: {a['rel_path']}"})
    for c in all_conflicts:
        emit({"type": "log", "line": f"CONFLITO [{c['source']}] {c['rel_path']} "
                                      f"(pc={c['pc_mtime']}, android={c['android_mtime']})"})

    if apply:
        results = emu_sync_mod.apply(all_actions, cfg, serial=serial, local_mode=local_mode)
        erros = [r for r in results if not r["ok"]]
        emit({"type": "log", "line": f"aplicado: {len(results) - len(erros)}/{len(results)}"})
        for r in erros:
            emit({"type": "log", "line": f"erro: {r['source']}/{r['rel_path']}: {r['erro']}"})
    else:
        emit({"type": "log", "line": f"total: {len(all_actions)} ação(ões) (modo simulação)"})


def host_permitido(host: str) -> bool:
    """Contra DNS rebinding: um site que aponta o próprio domínio para 127.0.0.1 viraria "mesma origem", leria o token
    CSRF e faria qualquer POST. Passam: endereço IP, localhost, o nome desta máquina e nomes do Tailscale (`*.ts.net`,
    cujo DNS só o Tailscale controla). Sem `Host` não é navegador."""
    if not host:
        return True
    try:
        nome = (urllib.parse.urlsplit("//" + host.strip()).hostname or "").rstrip(".")
    except ValueError:
        return False
    maquina = socket.gethostname().lower().split(".")[0]
    if nome in ("localhost", maquina, maquina + ".local") or nome.endswith((".localhost", ".ts.net")):
        return True
    try:
        ipaddress.ip_address(nome)
        return True
    except ValueError:
        return False


CATALOGO = catalog_cache.Cache(ttl=30)
GZIP_MINIMO = 32 * 1024  # abaixo disso a compressão não paga o custo


def _assinatura_catalogo(cfg, library_path):
    """Tudo de que o catálogo da TV depende e que um `stat` percebe (ver core/catalog_cache.py)."""
    pc = cfg["pc"]
    roms, capas = Path(pc["roms_root"]).expanduser(), Path(pc["capas_root"]).expanduser()
    paths = [library_path, HEAVY_CATALOG_PATH, recomp_mod.PASTA / "cache/pc-catalog.json", recomp_mod.PASTA / "library.json"]
    covers = [library_path.parent / "capas"]  # a URL da capa leva o mtime do arquivo (?v=)
    for code, info in {**cfg.get("systems", {}), **cfg.get("heavy_systems", {})}.items():
        paths.append(roms / code)
        covers.append(capas / info.get("capas", "") / "Named_Boxarts")
    return repr(cfg), catalog_cache.assinatura(paths), tuple(map(catalog_cache.assinatura_pasta, covers))


class Handler(BaseHTTPRequestHandler):
    def _host_recusado(self) -> bool:
        if host_permitido(self.headers.get("Host", "")):
            return False
        self._json({"error": "host não permitido"}, 403)
        return True

    def log_message(self, fmt, *args):
        pass  # silencioso - o terminal já mostra o suficiente sem isso

    def _json(self, obj, status=200):
        if self.command == "POST":
            CATALOGO.invalidar()  # antes de responder: o próximo GET já vê o que o POST fez
        body = json.dumps(obj).encode()
        grande = len(body) > GZIP_MINIMO
        compactar = grande and "gzip" in self.headers.get("Accept-Encoding", "")
        if compactar:
            body = gzip.compress(body, 1)
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        if grande:
            self.send_header("Vary", "Accept-Encoding")
        if compactar:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(body)))
        self._security_headers()
        self.end_headers()
        self.wfile.write(body)

    def _security_headers(self, allow_inline_script: bool = False):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        script_src = "'self' 'unsafe-inline'" if allow_inline_script else "'self'"
        # img-src precisa liberar as fontes de prévia de capa usadas no
        # popup de busca (openCapa/buscarCapa em app.js) - SteamGridDB
        # (Biblioteca e ROM), LaunchBox e libretro-thumbnails (ROM). O
        # ScreenScraper não entra aqui porque já é proxied same-origin
        # (/api/cover/ss_preview) de propósito. Sem isso a CSP bloqueia
        # silenciosamente o <img> (sem erro visível pro usuário, só
        # ícone quebrado) mesmo com a busca funcionando normalmente.
        img_src = (
            "'self' data: https://*.steamgriddb.com "
            "https://images.launchbox-app.com https://raw.githubusercontent.com"
        )
        self.send_header(
            "Content-Security-Policy",
            f"default-src 'self'; img-src {img_src}; style-src 'self' 'unsafe-inline'; "
            f"script-src {script_src}; object-src 'none'; frame-ancestors 'none'; base-uri 'none'",
        )
        if self.headers.get("X-Forwarded-Proto", "").lower() == "https":
            self.send_header("Strict-Transport-Security", "max-age=31536000")

    def _pc_found(self, game_id):
        """Como abrir o jogo de PC `game_id` da Biblioteca, ou None se não instalado."""
        cfg, game = self._library_game(game_id)
        return pc_games_mod.find(cfg, game)

    def _library_game(self, game_id):
        if not isinstance(game_id, str) or not game_id:
            raise ValueError("id do jogo inválido")
        cfg = load_config()
        library = library_mod.load_library(Path(cfg["pc"]["library_root"]).expanduser() / "library.json")
        game = next((g for g in library["games"] if g["id"] == game_id), None)
        if not game:
            raise ValueError("jogo não encontrado na Biblioteca")
        return cfg, game

    def _draw_response(self, response, game, cfg):
        self._tv_annotate([game])
        suggestion = game_actions_mod.suggest(cfg, game)
        if suggestion['kind'] == 'pc':
            game['local'] = True
        return self._json({**response, 'game': game, 'suggestion': suggestion})

    def _tv_catalog(self):
        cfg = load_config()
        library_path = Path(cfg['pc']['library_root']).expanduser() / 'library.json'

        def montar():
            lib = library_mod.load_library(library_path)
            # RL1 (08/12/2026): port de fã do RecompLauncher por cartão, só leitura dos arquivos dele.
            return recomp_mod.anotar(tv_mod.catalog(cfg, lib, sortear_mod.load_heavy_catalog(HEAVY_CATALOG_PATH), arcade_romname_dat('ARCADE')), lib)
        return CATALOGO.obter(_assinatura_catalogo(cfg, library_path), montar)

    def _follow_rename(self, cfg, code, old_label, new_label):
        """Depois da ROM renomeada: vínculo da Biblioteca e dados do modo TV/Android
        seguem o nome novo. Roda dentro de _library_transaction (rota listada em
        _ESCRITA_BIBLIOTECA)."""
        library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
        library = library_mod.load_library(library_path)
        linked = rename_links_mod.link_library(library, code, old_label, new_label)
        if linked:
            library_mod.save_library(library_path, library)
        moved = rename_links_mod.move_tv_data(
            rename_links_mod.rom_key(code, old_label), rename_links_mod.rom_key(code, new_label),
            prefs_path=TV_PREFS_PATH, recent_path=LAST_PLAYED_PATH, playtime_path=PLAYTIME_PATH,
            media_root=TV_MEDIA_ROOT, aliases_path=KEY_ALIASES_PATH)
        return {"biblioteca": bool(linked), **moved}

    def _tv_annotate(self, games):
        return tv_home_mod.annotate(games, tv_home_mod.load(TV_PREFS_PATH), recent_mod.load(LAST_PLAYED_PATH),
                                    playtime_mod.load(PLAYTIME_PATH), TV_MEDIA_ROOT)

    def _tv_key(self, key):
        if not isinstance(key, str) or not key or len(key) > 512 or not any(tv_home_mod.item_key(game) == key for game in self._tv_catalog()):
            raise ValueError('jogo não encontrado no catálogo')
        return key

    def _tv_media_file(self, path):
        if not path.is_file():
            return self._json({'error': 'mídia não encontrada'}, 404)
        size = path.stat().st_size; start, end = 0, size - 1
        requested = self.headers.get('Range')
        if requested:
            match = re.fullmatch(r'bytes=(\d+)-(\d*)', requested)
            if not match or int(match[1]) >= size:
                self.send_response(416); self.send_header('Content-Range', f'bytes */{size}'); self.end_headers(); return
            start = int(match[1]); end = min(int(match[2]) if match[2] else end, end)
            if end < start:
                self.send_response(416); self.end_headers(); return
        self.send_response(206 if requested else 200)
        self.send_header('Content-Type', {'.png':'image/png','.mp4':'video/mp4','.webm':'video/webm'}[path.suffix])
        self.send_header('Accept-Ranges', 'bytes'); self.send_header('Content-Length', str(end-start+1))
        if requested: self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
        self._security_headers(); self.end_headers()
        with path.open('rb') as source:
            source.seek(start); remaining = end-start+1
            while remaining:
                data = source.read(min(65536, remaining))
                if not data: break
                self.wfile.write(data); remaining -= len(data)

    def _read_json_body(self) -> dict:
        # Guardado: uma rota pode olhar o corpo para decidir o formato e outra lê de novo.
        if "_cached_body" not in self.__dict__:
            length = int(self.headers.get("Content-Length", 0))
            self._cached_body = json.loads(self.rfile.read(length)) if length else {}
        return self._cached_body

    def _cover_path(self, code: str, label: str):
        """Resolve o caminho da capa (código do sistema + label) e o
        diretório Named_Boxarts dela - leve OU pesado (pedido do
        usuário 27/08: upload/renomear/apagar capa manual também pra
        ROMs pesadas, não só leve). Retorna (None, None) se o sistema
        não existir em nenhum dos dois, não tiver "capas" configurado,
        OU se o label não puder virar nome de arquivo com segurança -
        este é o funil por onde passam todos os endpoints que escrevem
        capa, então validar aqui cobre todos de uma vez (ver
        nome_de_arquivo_seguro)."""
        if not nome_de_arquivo_seguro(label or ""):
            return None, None
        cfg = load_config()
        info = cfg["systems"].get(code) or heavy_mod.load_heavy_systems(cfg).get(code)
        if not info or not info.get("capas"):
            return None, None
        capas_root = Path(cfg["pc"]["capas_root"]).expanduser()
        capas_dir = capas_root / info["capas"] / "Named_Boxarts"
        return capas_dir, info

    def _memcard_path(self, key: str):
        """Resolve uma "key" tipo "ps1:Slot 1" pro (caminho do arquivo,
        console em maiúsculo) configurados em config.toml [memcards].
        Retorna (None, None) se a key não bater com nenhum card."""
        console, _, label = key.partition(":")
        cfg = load_config()
        path = cfg.get("memcards", {}).get(console, {}).get(label)
        if not path:
            return None, None
        return Path(path).expanduser(), console.upper()

    def _file(self, path: Path, content_type: str, no_cache: bool = False,
              allow_inline_script: bool = False, max_age: int = 0):
        if not path.is_file():
            self.send_response(404)
            self.end_headers()
            return
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self._security_headers(allow_inline_script=allow_inline_script)
        if no_cache:
            # o JS do modo TV muda com frequência durante o
            # desenvolvimento (sem Last-Modified/ETag o navegador é
            # livre pra usar cache heurístico) - sem isso, um F5 normal
            # pode continuar servindo JS velho do disk cache e uma
            # correção parece "não ter feito efeito" até um hard
            # refresh. Não se aplica a /images (capas já usam
            # cache-bust por query param, ver buildCoverCard).
            self.send_header("Cache-Control", "no-store")
        elif max_age:
            self.send_header("Cache-Control", f"private, max-age={max_age}")
        self.end_headers()
        self.wfile.write(data)

    def _responder_erro(self, e: Exception) -> None:
        """Qualquer exceção não prevista vira 500 com mensagem, em vez
        de derrubar a conexão sem resposta nenhuma - achado 28/08 numa
        auditoria: um label inválido levantava FileNotFoundError e o
        cliente só via "conexão fechada", sem pista do que houve (no
        celular, isso aparecia como "bugou"). O traceback vai pro
        terminal, que é onde o dono do servidor consegue ler."""
        traceback.print_exc()
        try:
            self._json({"error": "erro interno; consulte o log do serviço"}, 500)
        except Exception:
            pass  # conexão já morreu do outro lado; nada a fazer

    def do_GET(self):
        try:
            if self._host_recusado():
                return
            return self._do_GET()
        except Exception as e:
            return self._responder_erro(e)

    def _do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        parts = [p for p in parsed.path.split("/") if p]
        query = urllib.parse.parse_qs(parsed.query)

        if parsed.path == "/":
            # A web antiga foi desligada (N8): a entrada é o modo TV. O diagnóstico (/diagnostics) continua.
            self.send_response(302)
            self.send_header("Location", "/tv")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        if parsed.path in ("/tv", "/tv/"):
            return self._file(STATIC_DIR / "tv.html", "text/html; charset=utf-8", no_cache=True)

        if parsed.path in ('/diagnostics', '/diagnostics/'):
            return self._file(STATIC_DIR / 'diagnostics.html', 'text/html; charset=utf-8', no_cache=True)

        if parts == ["api", "csrf"]:
            return self._json({"token": CSRF_TOKEN})

        if parts == ['api', 'mobile', 'saves', 'game']:
            game_id = query.get('id', [''])[0]
            if not game_id:
                return self._json({'error': 'id obrigatório'}, 400)
            cfg = load_config()
            lib = library_mod.load_library(Path(cfg['pc']['library_root']).expanduser() / 'library.json')
            game = next((g for g in lib['games'] if g['id'] == game_id), None)
            if game is None:
                return self._json({'error': 'jogo não encontrado'}, 404)
            return self._json(game_save_ids.mapping(cfg, game))

        if parts == ['api', 'setup', 'apply']:
            return self._json(firstrun_mod.apply(CONFIG_PATH, EXAMPLE_CONFIG_PATH))

        if parts[:3] == ['api','mobile','sync']:
            return self._json({'error':'Protocolo de saves encerrado. Atualize o app e use Saves na nuvem.'},410)

        if parts == ["api", "play", "status"]:
            return self._json({**PLAY_SESSIONS.status(), 'apps': tv_apps_mod.running()})

        if parts == ['api', 'setup', 'status']:
            return self._json(firstrun_mod.status(CONFIG_PATH, EXAMPLE_CONFIG_PATH))

        if parts == ['api', 'diagnostics']:
            try:
                cfg = load_config()
            except (OSError, ValueError):
                # Nunca devolver a exceção: parsers podem incluir trechos privados.
                return self._json({'error': 'Não foi possível ler a configuração do PC.'}, 400)
            return self._json(diagnostics_mod.report(cfg, PLAY_SESSIONS.status().get('status')))

        if len(parts) == 3 and parts[0] == 'tv-media':
            try: return self._tv_media_file(tv_media_mod.resolve(TV_MEDIA_ROOT, parts[1], parts[2]))
            except ValueError as error: return self._json({'error':str(error)}, 400)

        if parts == ['api', 'tv', 'key_aliases']:
            # ROMs renomeadas no PC: o app Android migra favoritos/tempo/fixados.
            return self._json(rename_links_mod.load_aliases(KEY_ALIASES_PATH))

        if parts == ['api', 'tv', 'saves']:
            # Ficha do modo TV: saves/estados do RetroArch deste jogo no PC. Só leitura.
            cfg = load_config(); code = query.get('code', [''])[0]; label = query.get('label', [''])[0]
            if not (cfg['systems'].get(code) or heavy_mod.load_heavy_systems(cfg).get(code)):
                return self._json({'error': 'sistema desconhecido'}, 404)
            if not label or '/' in label or '\\' in label or label.startswith('.'):
                return self._json({'error': 'nome inválido'}, 400)
            return self._json({'items': rom_rename_mod.game_saves(Path(cfg['pc']['saves_root']).expanduser(),
                                                                  Path(cfg['pc']['states_root']).expanduser(), code, label)})

        if parts == ['api', 'tv', 'saves', 'backups']:
            cfg = load_config(); code = query.get('code', [''])[0]; label = query.get('label', [''])[0]
            try:
                return self._json({'items': tv_saves_mod.list_backups(cfg['pc']['backups_root'], code, label)})
            except ValueError as error:
                return self._json({'error': str(error)}, 400)

        if parts == ['api', 'tv', 'playtime']:
            return self._json({key:playtime_mod.public(value) for key,value in playtime_mod.load(PLAYTIME_PATH).items()})

        if parts[:3] == ['api','mobile','rom']:
            # Download da ROM pelo celular: arquivo do acervo ou streaming do Drive (rclone).
            try:
                cfg = load_config(); code = query.get('code',[''])[0]
                drive = {g['name'] for g in sortear_mod.load_heavy_catalog(HEAVY_CATALOG_PATH).get(code, [])}
                if parts == ['api','mobile','rom','options']:
                    return self._json({'files': mobile_roms_mod.options(cfg, code, query.get('name',[''])[0], drive)})
                if parts == ['api','mobile','rom','bundle']:
                    return self._json(mobile_roms_mod.bundle(cfg, code, query.get('entry',[''])[0], drive))
                if parts == ['api','mobile','rom','removal-plan']:
                    return self._json(mobile_roms_mod.removal_plan(cfg, code, query.get('entry',[''])[0]))
                if parts == ['api','mobile','rom','file']:
                    if 'entry' in query:
                        item = mobile_roms_mod.resolve_member(cfg, code, query['entry'][0], query.get('file',[''])[0],
                                query.get('bundle',[''])[0], query.get('etag',[''])[0], drive)
                    else:
                        item = mobile_roms_mod.resolve(cfg, code, query.get('file',[''])[0], query.get('etag',[''])[0], drive)
                    try: span = mobile_roms_mod.parse_range(self.headers.get('Range'), item['size'])
                    except IndexError:
                        self.send_response(416); self.send_header('Content-Range', f"bytes */{item['size']}"); self.end_headers(); return
                    start, end = span or (0, item['size'] - 1)
                    self.send_response(206 if span else 200)
                    self.send_header('Content-Type', 'application/octet-stream'); self.send_header('Accept-Ranges', 'bytes')
                    self.send_header('Content-Length', str(end - start + 1)); self.send_header('ETag', '"' + item['etag'] + '"')
                    if span: self.send_header('Content-Range', f"bytes {start}-{end}/{item['size']}")
                    self.send_header('Cache-Control', 'no-store'); self._security_headers(); self.end_headers()
                    try: mobile_roms_mod.send(item, start, end, self.wfile)
                    except (OSError, ValueError): self.close_connection = True  # celular confere o tamanho e mantém o parcial
                    return
            except LookupError as error: return self._json({'error': str(error)}, 409)
            except (ValueError, OSError) as error: return self._json({'error': str(error)}, 400)

        if parts == ['api','mobile','textures']:
            return self._json([p for p in texturas_mod.carregar_catalogo() if p['sistema']=='PSP'])

        if len(parts)==5 and parts[:4]==['api','mobile','textures','bundle']:
            try:path=mobile_textures_mod.bundle(parts[4])
            except ValueError as error:return self._json({'error':str(error)},404)
            self.send_response(200);self.send_header('Content-Type','application/zip');self.send_header('Content-Length',str(path.stat().st_size));self._security_headers();self.end_headers()
            with path.open('rb') as source:shutil.copyfileobj(source,self.wfile,1024*1024)
            return

        if parts == ["api", "tv", "local"]:
            cfg = load_config()
            lib = library_mod.load_library(Path(cfg["pc"]["library_root"]).expanduser() / "library.json")
            items = tv_mod.local_pc(cfg, lib) + tv_mod.local_roms(cfg, lib, arcade_romname_dat('ARCADE'))
            return self._json(self._tv_annotate(sorted(items, key=lambda g: g['name'].lower())))

        if parts == ["api", "recomp", "revisao"]:
            # RL2 (08/12/2026): ports do RecompLauncher a confirmar (IGDB) e dúvidas (nome); só leitura.
            cfg = load_config()
            lib = library_mod.load_library(Path(cfg["pc"]["library_root"]).expanduser() / "library.json")
            return self._json(recomp_mod.revisao(lib))
        if parts == ["api", "tv", "catalog"]:
            return self._json(self._tv_annotate(self._tv_catalog()))

        if parts == ["api", "tv", "systems"]:
            # R1 (plano de 07/12/2026): cartões da tela Sistemas (core/sistemas.py). ?code=X devolve os ids do cartão (testes/app).
            cfg = load_config()
            lib = library_mod.load_library(Path(cfg["pc"]["library_root"]).expanduser() / "library.json")
            lista = sistemas_mod.itens(self._tv_catalog(), lib)
            code = query.get("code", [""])[0]
            if code:
                try:
                    membros = sistemas_mod.do_sistema(lista, code)
                except ValueError as error:
                    return self._json({"error": str(error)}, 400)
                return self._json({"code": code, "contagem": len(membros), "ids": sorted(g["id"] for g in membros if g.get("id"))})
            logos_mod.sincronizar_em_segundo_plano(cfg, LOGOS_CACHE)
            dados = sistemas_mod.sistemas(lista)
            com_logo = logos_mod.disponiveis(LOGOS_CACHE)
            for grupo in dados["grupos"]:
                for cartao in grupo["cartoes"]:
                    cartao["temLogo"] = cartao["logo"] in com_logo
            return self._json(dados)

        if len(parts) == 4 and parts[:3] == ["api", "tv", "logos"] and parts[3].endswith(".svg"):
            # R6: logo oficial do cartão, do cache do Drive (fora do Git); sem ele, 404 e a tela usa a silhueta.
            path = logos_mod.caminho(LOGOS_CACHE, parts[3][:-4])
            return self._file(path or Path("/nonexistent"), "image/svg+xml")

        if parts == ["api", "tv", "home"]:
            return self._json(tv_home_mod.home(self._tv_catalog(), tv_apps_mod.catalog(load_config()),
                                               tv_home_mod.load(TV_PREFS_PATH), recent_mod.load(LAST_PLAYED_PATH),
                                               playtime_mod.load(PLAYTIME_PATH), TV_MEDIA_ROOT))

        if parts == ["api", "tv", "preferences"]:
            return self._json(tv_home_mod.load(TV_PREFS_PATH))

        if parts == ["api", "tv", "apps"]:
            return self._json(tv_apps_mod.catalog(load_config()))

        if parts == ["api", "play", "options"]:
            try:
                code = query.get("code", [""])[0]
                name = query.get("name", [""])[0]
                options = play_mod.candidates(load_config(), code, name)
                launcher = play_mod.LAUNCHER
                return self._json({"options": options, "launcher": launcher.is_file(), "emulators": play_mod.emulators(code)})
            except (OSError, ValueError) as e:
                return self._json({"error": str(e)}, 400)

        if parts == ["api", "pc", "options"]:
            try:
                cfg, game = self._library_game(query.get("id", [""])[0])
                found = pc_games_mod.find(cfg, game)
            except ValueError as e:
                return self._json({"error": str(e)}, 400)
            result = {"available": bool(found), "store": found["store"] if found else None}
            if not found and game['plataforma'] in (game_actions_mod.REMOTE_PLATFORMS | game_actions_mod.STORE_PLATFORMS):
                apps = tv_apps_mod.catalog(cfg)
                remote = game_actions_mod.remote_option(game['plataforma'], apps)
                if remote:
                    result['remote'] = remote
                store = game_actions_mod.store_option(game['plataforma'], apps)
                if store:
                    result['store_app'] = store
            return self._json(result)

        if parts == ["tests", "test_app.html"]:
            # Página de teste do JS (ver tests/test_app.html) - servida
            # pelo próprio servidor porque ela carrega /static/logic.js,
            # e abrir por file:// esbarraria na política de origem.
            if (self.client_address[0] not in ("127.0.0.1", "::1") or
                    self.headers.get("X-Forwarded-For")):
                return self._file(Path("/nonexistent"), "text/html")
            return self._file(ROOT / "tests" / "test_app.html",
                              "text/html; charset=utf-8", no_cache=True,
                              allow_inline_script=True)

        if parts == ["tests", "fixtures", "sistemas_casos.json"]:
            # Casos compartilhados da regra dos cartões (R1): o teste JS confere os mesmos que o Python e o Kotlin.
            if self.client_address[0] not in ("127.0.0.1", "::1") or self.headers.get("X-Forwarded-For"):
                return self._file(Path("/nonexistent"), "application/json")
            return self._file(ROOT / "tests" / "fixtures" / "sistemas_casos.json", "application/json", no_cache=True)

        if parts[:1] == ["static"] and (len(parts) == 2 or (len(parts) == 3 and parts[1] in ("brand", "tv"))):
            ext = parts[-1].rsplit(".", 1)[-1]
            ctype = {"js": "application/javascript", "css": "text/css", "svg": "image/svg+xml",
                     "png": "image/png", "ico": "image/x-icon"}.get(ext, "application/octet-stream")
            return self._file(STATIC_DIR.joinpath(*parts[1:]), ctype, no_cache=True)

        if parts[:2] == ["api", "systems"]:
            cfg = load_config()
            capas_root = Path(cfg["pc"]["capas_root"]).expanduser()
            roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
            registry = load_registry()
            out = []
            for code, info in cfg["systems"].items():
                if code in COVERS_EXCLUDED:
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
            return self._json(out)

        if parts == ["api", "search_library"]:
            # Busca geral - pedido do usuário pra achar um jogo sem
            # precisar já saber em qual sistema/aba ele está, e depois
            # (27/08) unificada pra cobrir TUDO (leve + pesada +
            # Biblioteca) num só lugar - antes só leve tinha essa busca,
            # Biblioteca tinha a própria (removida do #library-controls,
            # ver index.html). Substring simples (case/acento-
            # insensitive), não a normalização "agressiva" de
            # covers.normalize (que tira tag/artigo/parênteses - certa
            # pra decidir se dois resultados são o mesmo jogo, errada pra
            # busca livre onde o usuário pode digitar exatamente uma tag
            # tipo "usa"). code_filter (leve, do <select> ao lado da
            # busca) só faz sentido restrito a "leve" - com ele marcado,
            # pesada/Biblioteca não entram no resultado.
            q = query.get("q", [""])[0].strip()
            code_filter = query.get("code", [""])[0]
            if len(q) < 2:
                return self._json([])
            q_norm = unicodedata.normalize("NFKD", q).encode("ascii", "ignore").decode().lower()
            cfg = load_config()
            capas_root = Path(cfg["pc"]["capas_root"]).expanduser()
            out = []
            for code, info in cfg["systems"].items():
                if code in COVERS_EXCLUDED:
                    continue
                if code_filter and code_filter != code:
                    continue
                capas_dir = capas_root / info["capas"] / "Named_Boxarts"
                if not capas_dir.is_dir():
                    continue
                romname_dat = arcade_romname_dat(code)
                for p in capas_dir.iterdir():
                    if p.suffix.lower() not in (".png", ".jpg"):
                        continue
                    label = p.stem
                    display_name = covers_mod.arcade_display_name(label, romname_dat) if romname_dat else None
                    # Arcade: também bate pelo nome de exibição (ex:
                    # "metal slug" acha "mslug2") - sem isso a busca só
                    # funcionaria digitando o código curto do romset.
                    haystack = label + (" " + display_name if display_name else "")
                    haystack_norm = unicodedata.normalize("NFKD", haystack).encode("ascii", "ignore").decode().lower()
                    if q_norm in haystack_norm:
                        out.append({"kind": "leve", "code": code, "label": label, "file": p.name, "display_name": display_name})

            if not code_filter:
                heavy = heavy_mod.load_heavy_systems(cfg)
                catalog = sortear_mod.load_heavy_catalog(HEAVY_CATALOG_PATH)
                for code, items in catalog.items():
                    sysinfo = heavy.get(code, {})
                    for item in items:
                        haystack_norm = unicodedata.normalize("NFKD", item["name"]).encode("ascii", "ignore").decode().lower()
                        if q_norm in haystack_norm:
                            out.append({"kind": "pesado", "code": code, "label": item["name"],
                                        "display_name": None, "system_label": sysinfo.get("nome", code)})

                library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
                library = library_mod.load_library(library_path)
                rom_names_by_code = rom_normalized_names_by_code(cfg)
                for g in library["games"]:
                    if is_rom_backed(g, rom_names_by_code):
                        continue  # já mora numa aba de ROM - ver GET /api/library
                    haystack_norm = unicodedata.normalize("NFKD", g["nome"]).encode("ascii", "ignore").decode().lower()
                    if q_norm in haystack_norm:
                        out.append({"kind": "biblioteca", "code": None, "label": g["id"],
                                    "display_name": g["nome"], "fontes": g["fontes"],
                                    "plataforma": g["plataforma"]})

            out.sort(key=lambda x: (x["display_name"] or x["label"]).lower())
            return self._json(out[:100])

        if parts[:2] == ["api", "covers"] and len(parts) == 3:
            code = parts[2]
            cfg = load_config()
            info = cfg["systems"].get(code)
            if not info:
                return self._json({"error": "sistema desconhecido"}, 404)
            capas_root = Path(cfg["pc"]["capas_root"]).expanduser()
            capas_dir = capas_root / info["capas"] / "Named_Boxarts"
            registry = load_registry()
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
            romname_dat = arcade_romname_dat(code)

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
            return self._json(out)

        if parts[:1] == ["images"] and len(parts) >= 3:
            code = parts[1]
            filename = urllib.parse.unquote("/".join(parts[2:]))
            cfg = load_config()
            info = cfg["systems"].get(code) or heavy_mod.load_heavy_systems(cfg).get(code)
            if not info or not info.get("capas"):
                return self._file(Path("/nonexistent"), "image/png")
            capas_root = Path(cfg["pc"]["capas_root"]).expanduser()
            capas_dir = capas_root / info["capas"] / "Named_Boxarts"
            path = capas_dir / filename
            if not dentro_de(capas_dir, path):
                return self._file(Path("/nonexistent"), "image/png")
            ctype = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
            cloud_covers.displayed_rom(cfg,code,path.stem,path)
            # URL com ?v=<mtime> muda junto com a capa; um dia (e não para sempre) para a publicação poder repetir.
            return self._file(path, ctype, max_age=86400 if "v" in query else 0)

        if parts[:1] == ["library-images"] and len(parts) >= 2:
            # g.capa em library.json já guarda o caminho relativo
            # ("capas/<id>.png") - serve direto a partir daí, mesmo
            # padrão do /images/<code>/<arquivo> das ROMs.
            rel_path = urllib.parse.unquote("/".join(parts[1:]))
            cfg = load_config()
            library_root = Path(cfg["pc"]["library_root"]).expanduser().resolve()
            path = (library_root / rel_path).resolve()
            if library_root not in path.parents:
                return self._file(Path("/nonexistent"), "image/png")
            cloud_covers.displayed_library(cfg,rel_path,path)
            return self._file(path, "image/png", max_age=86400 if "v" in query else 0)

        if parts == ["api", "settings"]:
            cfg = load_config()
            return self._json({"pc": cfg.get("pc", {}), "android": cfg.get("android", {})})

        if parts == ["api", "emu_sync", "sources"]:
            return self._json([{"code": k, "nome": v["nome"]} for k, v in emu_sync_mod.SOURCES.items()])

        if parts == ["api", "cloud", "snapshots"]:
            cfg = load_config()
            if not cloud_sync_mod.enabled(cfg):
                return self._json({"enabled": False})
            try:
                store = cloud_sync_mod.storage(cfg)
                return self._json({"enabled": True, "latest": cloud_sync_mod.snapshots_mod.latest(store, "library"),
                                   "versions": cloud_sync_mod.snapshots_mod.versions(store, "library")[:30],
                                   "last_run": dict(cloud_sync_mod.LAST_SNAPSHOT),"library_sync":dict(cloud_sync_mod.LAST_LIBRARY),"covers":dict(cloud_covers.LAST)})
            except (ValueError, OSError) as error:
                return self._json({"error": str(error)}, 400)

        if parts == ["api", "cloud", "saves", "status"]:
            cfg = load_config()
            if not cloud_sync_mod.enabled(cfg):
                return self._json({"enabled": False})
            try:
                return self._json({"enabled": True, **cloud_sync_mod.status(cfg,include_same=query.get('all',[''])[0]=='1')})
            except (ValueError, OSError) as error:
                return self._json({"error": str(error)}, 400)

        if parts == ["api", "storage", "removal-plan"]:
            try:
                return self._json(_removal_plan(load_config(), query.get("scope", [""])[0], query.get("code", [""])[0], query.get("entry", [""])[0]))
            except (ValueError, LookupError) as error:
                return self._json({"error": str(error)}, 400)

        if parts == ["api", "sortear", "systems"]:
            # Lista pra popular o <select> - leve (sempre local), pesado
            # (do catálogo cacheado, mesmo que a CLI usa) e os 3 grupos
            # (leve/pesado/biblioteca inteiros, pedido do usuário
            # 31/08 - "permitir sorteio por grupos"). "(leve)"/"(pesado)"
            # não vai mais no label de cada sistema individual - o
            # `kind` continua no JSON pra quem quiser, só não aparece
            # mais concatenado no texto do rótulo.
            cfg = load_config()
            out = [{"code": c, "label": info["capas"], "kind": "leve"} for c, info in cfg["systems"].items()]
            for c, info in heavy_mod.load_heavy_systems(cfg).items():
                out.append({"code": c, "label": info.get("nome", c), "kind": "pesado"})
            out.sort(key=lambda x: x["label"])
            grupos = [{"code": "retro", "label": "🕹 Retrô (no Drive)", "kind": "grupo"},
                      {"code": "geracoes", "label": "💿 Entre gerações (PS1, PS2, PSP, DS, 3DS, GameCube, Wii)", "kind": "grupo"},
                      {"code": "quero", "label": "♡ Quero jogar (existe no Switch ou PS4)", "kind": "grupo"},
                      {"code": "tenho", "label": "🎮 Já tenho (PS4, Xbox, PC)", "kind": "grupo"},
                      {"code": "celular", "label": "📱 Dá para jogar no celular", "kind": "grupo"},
                      {"code": "todos", "label": "🎲 Todos", "kind": "grupo"}]
            library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
            library = library_mod.load_library(library_path)
            generos = sortear_mod.generos_disponiveis(library)
            return self._json({"grupos": grupos, "sistemas": out, "generos": generos})

        if parts in (["api", "filtro"], ["api", "filtro", "sortear"], ["api", "filtro", "atalhos"]):
            # S3: filtro único (core/filtro.py). /api/filtro → total e contagens por opção; /sortear → um card da seleção; /atalhos → atalhos prontos.
            if parts[-1] == "atalhos":
                return self._json({"atalhos": filtro_mod.ATALHOS})
            params = {k: v[0] for k, v in query.items()}
            try:
                f = filtro_mod.normalizar(params)
                cfg = load_config()
                lib = library_mod.load_library(Path(cfg["pc"]["library_root"]).expanduser() / "library.json")
                itens = filtro_mod.lista(params.get("lista", ""), self._tv_catalog(), lib)
            except ValueError as error:
                return self._json({"error": str(error)}, 400)
            if parts[-1] == "sortear":
                total = len(filtro_mod.aplicar(itens, f))
                escolhido = filtro_mod.sortear(itens, f)
                if not escolhido:
                    return self._json({"error": "nenhum jogo nesta seleção", "total": 0}, 404)
                return self._json({"total": total, "game": escolhido})
            extra = {"ids": sorted(g["id"] for g in filtro_mod.aplicar(itens, f) if g.get("id"))} if params.get("ids") == "1" else {}   # para comparar com o app
            if params.get("itens") == "1":   # tela Sistemas: os desejos já com `consoles` (core/consoles.de_card), iguais ao servidor
                extra["itens"] = filtro_mod.aplicar(itens, f)
            return self._json({"filtro": f, **filtro_mod.contagens(itens, f), **extra})

        if parts == ["api", "sortear", "celular"]:
            # S1: a regra do grupo "Dá para jogar no celular" para o Android usar igual (core/sortear._pool_celular).
            cfg = load_config()
            catalog = sortear_mod.load_heavy_catalog(HEAVY_CATALOG_PATH)
            library = library_mod.load_library(Path(cfg["pc"]["library_root"]).expanduser() / "library.json")
            pool = sortear_mod._pool_celular(cfg, catalog, library)
            return self._json({"regra": "ROM retrô no Drive (sistemas " + ", ".join(sorted(sortear_mod.RETRO_CODES)) + ") e jogo Android nativo com posse",
                               "total": len(pool), "jogos": [{"code": c, "name": n, "kind": k} for c, n, k in pool]})

        if parts == ["api", "sortear"]:
            cfg = load_config()
            roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
            catalog = sortear_mod.load_heavy_catalog(HEAVY_CATALOG_PATH)
            system = query.get("system", [""])[0].strip() or None
            genero = query.get("genero", [""])[0].strip() or None

            library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
            library = library_mod.load_library(library_path)
            rom_names_by_code = rom_normalized_names_by_code(cfg)
            rom_index = library_mod.index_by_rom_name(library)

            try:
                pool = sortear_mod.build_pool(cfg, roms_root, catalog, system,
                                              library=library, rom_names_by_code=rom_names_by_code,
                                              rom_index=rom_index, genero=genero)
            except ValueError:
                return self._json({"error": f"sistema desconhecido: '{system}'"}, 400)
            if not pool:
                return self._json({"error": "nenhum jogo encontrado pra sortear"}, 404)

            code, nome, kind = sortear_mod.draw(pool)
            heavy = heavy_mod.load_heavy_systems(cfg)
            if kind == "biblioteca":
                label = "Biblioteca"
            else:
                sysinfo = cfg["systems"][code] if kind == "leve" else heavy[code]
                label = sysinfo["capas"] if kind == "leve" else sysinfo.get("nome", code)
            resp = {"nome": nome, "codigo": code if kind != 'biblioteca' else None, "label": label, "kind": kind, "pool_size": len(pool)}

            if kind == "biblioteca":
                # Capa/progresso do jogo de Biblioteca sorteado - mesma
                # resolução que /api/ranking e /api/iniciados já fazem.
                jogo = next((g for g in library["games"] if g['id'] == code), None)
                resp["plataforma"] = jogo.get("plataforma") if jogo else None
                if jogo and jogo.get("capa"):
                    resp["capa"] = com_versao(f"/library-images/{urllib.parse.quote(jogo['capa'])}",
                                              Path(cfg["pc"]["library_root"]).expanduser() / jogo["capa"])
                game = {'id': jogo['id'], 'name': jogo['nome'], 'platform': jogo['plataforma'],
                        'cover': resp.get('capa'), 'tracking': jogo, 'local': False}
                return self._draw_response(resp, game, cfg)

            # Capa: mesmo nome (sem extensão de ROM) que o resto do
            # projeto já usa - só existe pra sistema com "capas"
            # configurado (todo leve; pesado só os 5 com fetch-covers-
            # cloud rodado, PS1 fica sem por decisão de sempre).
            if sysinfo.get("capas"):
                capas_root = Path(cfg["pc"]["capas_root"]).expanduser()
                capas_dir = capas_root / sysinfo["capas"] / "Named_Boxarts"
                stem = Path(nome).stem
                for ext in (".png", ".jpg"):
                    if (capas_dir / f"{stem}{ext}").is_file():
                        resp["capa"] = f"/images/{code}/{urllib.parse.quote(stem + ext)}"
                        break

            if kind == "pesado":
                local_names = {i["name"] for i in heavy_mod.list_local(code, roms_root, sysinfo.get("exts", []))}
                resp["local"] = nome in local_names

            catalog_items = tv_mod.catalog(cfg, library, catalog, arcade_romname_dat('ARCADE'))
            stem = Path(nome).stem
            game = next((g for g in catalog_items if g.get('code') == code and g.get('romName') in (nome, stem)), None)
            if game is None:
                game = {'name': stem, 'platform': label, 'code': code, 'romName': nome,
                        'cover': resp.get('capa'), 'tracking': {}, 'local': False,
                        'downloadName': nome if kind == 'pesado' else None}
            return self._draw_response(resp, game, cfg)

        if parts == ["api", "library"]:
            # library_root já é a mesma pasta sincronizada pelo Google
            # Drive que ROMs/Capas, então isso funciona igual rodando em
            # modo Android (Termux) - nunca gera o arquivo sozinho, só lê
            # o que já existe. Cadastro de fonte nova (loja) continua via
            # CLI (library-import-sheet/library-refresh/library-add);
            # tracking (nota/iniciado/etc) é editável na tela pra
            # qualquer jogo, ver /api/library/update e /api/library/track.
            #
            # Exclui jogo que na verdade é ROM (nome E plataforma
            # batendo com uma ROM leve local ou do catálogo pesado
            # cacheado, ver is_rom_backed/PLATAFORMA_ROM_CODES - nome
            # igual sozinho NÃO basta, ver achado 27/08 sobre Celeste
            # Xbox vs Celeste GBA) - pedido do usuário 27/08: "na
            # biblioteca ainda tem jogos das ROMs, mudar os dados desses
            # jogos para lá". O dado nunca é apagado (continua no
            # library.json), só some da listagem aqui porque agora
            # "mora" na aba do sistema correspondente (ver
            # biblioteca_info em /api/covers e /api/heavy/roms).
            cfg = load_config()
            library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
            library = library_mod.load_library(library_path)
            rom_names_by_code = rom_normalized_names_by_code(cfg)
            games = [g for g in library["games"]
                     if not is_rom_backed(g, rom_names_by_code)
                     and not (g["fontes"] and all(f.startswith("wishlist:") for f in g["fontes"]))]
            # capa_url já vem pronta e versionada (ver com_versao) - o
            # cliente não monta mais a URL na mão, senão perderia o
            # cache-bust e a troca de capa não apareceria.
            library_root = Path(cfg["pc"]["library_root"]).expanduser()
            out = []
            for g in games:
                capa_url = None
                if g["capa"]:
                    capa_url = com_versao(f"/library-images/{urllib.parse.quote(g['capa'])}",
                                          library_root / g["capa"])
                out.append({**g, "capa_url": capa_url})
            return self._json(out)

        if parts in (["api", "ranking"], ["api", "iniciados"]):
            # Duas visões que cruzam TODA a coleção de uma vez (pedido
            # do usuário 28/08: botões próprios ao lado de Sortear) -
            # ROM leve, pesada e Biblioteca juntas, porque desde o
            # tracking universal (27/08) o library.json é a fonte única
            # de progresso pra qualquer tipo de jogo. Diferente da aba
            # Biblioteca, aqui NÃO exclui o que é ROM: o objetivo é
            # justamente ver tudo junto. Jogo oculto fica de fora.
            #
            # `ranking`: quem tem nota, maior primeiro.
            # `iniciados`: começou e ainda não terminou (o que está "em
            # andamento" de verdade) - sem nota não desempata nada, então
            # ordena por nome.
            cfg = load_config()
            library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
            library = library_mod.load_library(library_path)
            visiveis = [g for g in library["games"] if not g.get("oculto")]

            if parts[1] == "ranking":
                sel = [g for g in visiveis if g["nota"] is not None]
                sel.sort(key=lambda g: (-g["nota"], g["nome"].lower()))
            else:
                sel = [g for g in visiveis if g["iniciado"] and not g["finalizado"]]
                sel.sort(key=lambda g: g["nome"].lower())
                recentes = recent_mod.load(LAST_PLAYED_PATH)

            # Capa: jogo que é ROM tem a capa na pasta do sistema, não
            # em library_root/capas - resolve os dois casos aqui pra
            # tela não precisar saber a diferença.
            rom_names_by_code = rom_normalized_names_by_code(cfg)
            capas_root = Path(cfg["pc"]["capas_root"]).expanduser()
            heavy = heavy_mod.load_heavy_systems(cfg)
            out = []
            for g in sel:
                capa = None
                if g["capa"]:
                    capa = com_versao(f"/library-images/{urllib.parse.quote(g['capa'])}",
                                      Path(cfg["pc"]["library_root"]).expanduser() / g["capa"])
                code = library_mod.rom_code_for_plataforma(g["plataforma"])
                if not capa and code and covers_mod.normalize(g["nome"]) in rom_names_by_code.get(code, set()):
                    info = cfg["systems"].get(code) or heavy.get(code)
                    if info and info.get("capas"):
                        capas_dir = capas_root / info["capas"] / "Named_Boxarts"
                        for ext in (".png", ".jpg"):
                            if (capas_dir / f"{g['nome']}{ext}").is_file():
                                capa = com_versao(f"/images/{code}/{urllib.parse.quote(g['nome'] + ext)}",
                                                  capas_dir / f"{g['nome']}{ext}")
                                break
                extra = {}
                if parts[1] == "iniciados":
                    is_rom = bool(code and covers_mod.normalize(g["nome"]) in rom_names_by_code.get(code, set()))
                    quando = recentes.get(recent_mod.pc_key(g["id"]))
                    if is_rom:
                        extra["rom_code"] = code
                        quando = max(filter(None, [quando, recentes.get(recent_mod.rom_key(code, g["nome"]))]), default=None)
                    extra["ultimo_jogado"] = quando
                out.append({**g, "capa_url": capa, **extra})
            if parts[1] == "iniciados":
                # Mais recente primeiro; quem nunca foi aberto por aqui fica depois, por nome.
                abertos = sorted((g for g in out if g["ultimo_jogado"]), key=lambda g: g["ultimo_jogado"], reverse=True)
                out = abertos + [g for g in out if not g["ultimo_jogado"]]
            return self._json(out)

        if parts == ["api", "estatisticas"]:
            # Visão agregada da coleção inteira - pedido do usuário
            # 31/08 ("estatísticas que mostram jogos zerados, platinados
            # e tempo de jogo total"). Mesma base do Ranking/Iniciados:
            # todo jogo com progresso mora no library.json, oculto fica
            # de fora. `tempo_total_horas` sai cru pro front formatar
            # (anos/meses/dias/horas é decisão de exibição, mora em
            # logic.js - mesmo padrão de notaColor/notaTexto).
            cfg = load_config()
            library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
            library = library_mod.load_library(library_path)
            visiveis = [g for g in library["games"] if not g.get("oculto")]
            com_nota = [g["nota"] for g in visiveis if g["nota"] is not None]
            from core import colecao as colecao_mod
            itens = colecao_mod.estatisticas(visiveis)  # cada jogo de dentro de uma coleção conta como um jogo
            com_nota += itens["notas"]

            return self._json({
                "total": len(visiveis),
                "zerados": sum(1 for g in visiveis if g["finalizado"]) + itens["finalizados"],
                "platinados": sum(1 for g in visiveis if g["platinado"]) + itens["platinados"],
                "jogando": sum(1 for g in visiveis if g["iniciado"] and not g["finalizado"]) + itens["jogando"],
                "com_nota": len(com_nota),
                "nota_media": round(sum(com_nota) / len(com_nota), 2) if com_nota else None,
                "tempo_total_horas": round(sum(library_mod.tempo_para_horas(g["tempo"])+sum(g.get('_play_sessions',{}).values())/3600 for g in visiveis) + itens["horas"], 2),
                "com_genero": sum(1 for g in visiveis if g.get("genero")),
            })

        if parts == ["api", "wishlist"]:
            # Lista de desejos (pedido do usuário 11/09) - Steam/PSN/
            # Xbox juntos, cada um na sua fonte "wishlist:<source>" (ver
            # core.library.sync_wishlist). Jogo que também é posse de
            # verdade (ganhou uma fonte real, tipo "heroic:epic")
            # continua aparecendo aqui enquanto a marca de desejo não
            # sair - Steam se autocorrige sozinho na próxima
            # sincronização (a wishlist ao vivo já não traz mais o jogo
            # comprado); PSN/Xbox o usuário tira pelo ✎ do jogo, em
            # "🗑 Tirar da lista" ou "✅ Comprado" (ver as rotas
            # /api/wishlist/remove e /api/wishlist/comprado).
            cfg = load_config()
            library_root = Path(cfg["pc"]["library_root"]).expanduser()
            library = library_mod.load_library(library_root / "library.json")

            out = {source: [] for source in library_mod.WISHLIST_FONTES}
            for g in library["games"]:
                for source in out:
                    if f"wishlist:{source}" not in g["fontes"]:
                        continue
                    capa = None
                    if g["capa"]:
                        capa = com_versao(f"/library-images/{urllib.parse.quote(g['capa'])}",
                                          library_root / g["capa"])
                    out[source].append({**g, "capa_url": capa})
            for source in out:
                out[source].sort(key=lambda g: g["nome"].lower())
            return self._json(out)

        if parts == ["api", "onde-roda", "faltam"]:
            # F4: o que falta nas wishlists de preço (Steam e Xbox); o Victor adiciona à mão.
            cfg = load_config()
            library = library_mod.load_library(Path(cfg["pc"]["library_root"]).expanduser() / "library.json")
            return self._json({loja: onde_roda_mod.faltam_na_wishlist(library, loja) for loja in onde_roda_mod.LISTAS_PRECO})

        if parts == ["api", "switch", "colecao"]:
            # Sugestão de quais jogos uma coletânea contém, lendo o que
            # existe DENTRO da pasta (ver core/library.
            # nomes_dentro_da_colecao). É chute pra pré-preencher a tela
            # de decompor - quem decide é o usuário.
            nome = query.get("nome", [""])[0].strip()
            if not nome:
                return self._json({"error": "nome obrigatório"}, 400)
            cfg = load_config()
            roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
            mapa = {}
            if SWITCH_PASTAS_PATH.exists():
                mapa = json.loads(SWITCH_PASTAS_PATH.read_text())
            pasta_real = mapa.get(nome)
            if not pasta_real:
                # Sem cache ainda (ou pasta nova): tenta só o lado local,
                # que é barato. O Drive fica pro próximo "🔄 Switch".
                pasta_real = library_mod.mapa_pastas_switch(roms_root, None).get(nome)
            if not pasta_real:
                return self._json({"pasta": None, "sugestoes": [],
                                   "aviso": "não achei a pasta desse jogo - rode \"🔄 Switch\" "
                                            "pra atualizar o mapa, ou digite os nomes na mão"})
            itens = library_mod.conteudo_da_pasta_switch(pasta_real, roms_root, cfg)
            return self._json({"pasta": pasta_real,
                               "sugestoes": library_mod.nomes_dentro_da_colecao(itens)})

        if parts == ["api", "cover", "search"]:
            code = query.get("code", [""])[0]
            q = query.get("q", [""])[0]
            cfg = load_config()
            results = search_cover_candidates(code, q, cfg)
            return self._json(results)

        if parts == ["api", "cover", "search_sgdb"]:
            # Busca de capa no SteamGridDB pra escolha MANUAL - serve
            # Biblioteca e ROM pesada, que não têm as fontes dos
            # sistemas leves (libretro-thumbnails/LaunchBox/
            # ScreenScraper só cobrem leve + PS1, ver PLATFORM_MAP).
            # Pedido do usuário 28/08 pra poder "ir capeando todos os
            # jogos de todas as abas" na mão.
            q = query.get("q", [""])[0].strip()
            if len(q) < 2:
                return self._json([])
            cfg = load_config()
            api_key = cfg.get("steamgriddb", {}).get("api_key")
            if not api_key:
                return self._json({"error": "faltando api_key em [steamgriddb] no config.toml"}, 400)
            try:
                results = library_mod.search_covers_steamgriddb(q, api_key)
                with _sgdb_urls_lock:
                    if len(_sgdb_candidate_urls) > 1000:
                        _sgdb_candidate_urls.clear()
                    _sgdb_candidate_urls.update(r["url"] for r in results)
                return self._json(results)
            except (OSError, json.JSONDecodeError, KeyError) as e:
                return self._json({"error": f"falha na busca: {e}"}, 502)

        if parts == ["api", "cover", "ss_preview"]:
            # Proxy da imagem do ScreenScraper - a media_url real (com
            # senha embutida) nunca sai do backend, só os bytes da
            # imagem em si. Ver docstring de core/screenscraper.py.
            code = query.get("code", [""])[0]
            ss_id = query.get("id", [""])[0]
            media_url = _ss_media_cache.get(f"{code}:{ss_id}")
            if not media_url:
                self.send_response(404)
                self.end_headers()
                return
            data = screenscraper_mod.fetch_media_bytes(media_url)
            if not data:
                self.send_response(502)
                self.end_headers()
                return
            ctype = "image/png" if data.startswith(b"\x89PNG\r\n\x1a\n") else "image/jpeg"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if parts == ["api", "switch", "upload", "pending"]:
            # Dumps de Switch em Downloads esperando subir para o Drive (só PC).
            cfg = load_config()
            downloads = _organize_sources(cfg)["downloads"]
            library = library_mod.load_library(Path(cfg["pc"]["library_root"]).expanduser() / "library.json")
            return self._json({"downloads_dir": str(downloads), "items": switch_upload_mod.scan(downloads),
                               "generos": sortear_mod.generos_disponiveis(library)})

        if parts == ["api", "organize", "pending"]:
            # Pasta de organizar + Downloads; ROMs dentro de .zip/.7z/.rar viram linhas próprias.
            cfg = load_config()
            roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
            staging = cfg["pc"].get("organizar_dir", "0-Organizar")
            sources = _organize_sources(cfg)
            ext_index = organize_mod.build_ext_index(cfg["systems"], cfg.get("heavy_systems", {}))
            items = organize_mod.scan(roms_root, list(sources.items()), ext_index)
            return self._json({"staging_dir": staging, "downloads_dir": str(sources["downloads"]), "items": items})

        if parts == ["api", "heavy", "systems"]:
            cfg = load_config()
            heavy = heavy_mod.load_heavy_systems(cfg)
            return self._json([{"code": c, "nome": info.get("nome", c), "celular": info.get("celular", True)}
                               for c, info in heavy.items()])

        if parts[:3] == ["api", "heavy", "roms"] and len(parts) == 4:
            code = parts[3]
            cfg = load_config()
            heavy = heavy_mod.load_heavy_systems(cfg)
            sysinfo = heavy.get(code)
            if not sysinfo:
                return self._json({"error": "sistema pesado desconhecido"}, 404)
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
            catalog = sortear_mod.load_heavy_catalog(HEAVY_CATALOG_PATH)
            if code in catalog:
                drive_by_name = {item["name"]: item for item in catalog[code]}
            else:
                drive_items = heavy_mod.list_drive_items(code, cfg)
                drive_by_name = {i["name"]: i for i in drive_items}
                catalog[code] = sorted(drive_items, key=lambda i: i["name"])
                sortear_mod.save_heavy_catalog(HEAVY_CATALOG_PATH, catalog)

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
                            capa = com_versao(f"/images/{code}/{urllib.parse.quote(stem + ext)}",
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
            return self._json({"items": out, "android_ok": android_ok, "celular": usa_celular})

        if parts == ["api", "texturas"]:
            alvo = query.get("alvo", ["pc"])[0]
            if alvo not in ("pc", "celular"):
                return self._json({"error": "alvo inválido"}, 400)
            return self._json(_texturas_lista(alvo))

        if parts == ["api", "texturas", "fontes"]:
            alvo = query.get("alvo", ["pc"])[0]
            if alvo not in ("pc", "celular"):
                return self._json({"error": "alvo inválido"}, 400)
            cfg = load_config()
            library = library_mod.load_library(Path(cfg["pc"]["library_root"]).expanduser() / "library.json")
            return self._json({"fontes": texturas_mod.fontes_da_biblioteca(library["games"], _texturas_sistemas(alvo))})

        if parts == ["api", "memcards"]:
            cfg = load_config()
            mc_cfg = cfg.get("memcards", {})
            out = []
            for console in ("ps1", "ps2"):
                for label, path in mc_cfg.get(console, {}).items():
                    out.append({
                        "console": console.upper(), "label": label, "key": f"{console}:{label}",
                        "tool_ok": memcard_mod.tool_available(console.upper()),
                    })
            return self._json(out)

        if parts[:3] == ["api", "memcards", "list"] and len(parts) == 4:
            key = urllib.parse.unquote(parts[3])
            path, console = self._memcard_path(key)
            if not path:
                return self._json({"error": "card desconhecido"}, 404)
            index = serials_mod.build_index()
            try:
                items = memcard_mod.list_card(console, path, index)
            except memcard_mod.MemcardError as e:
                return self._json({"error": str(e)}, 502)
            return self._json({"items": items})

        if parts[:3] == ["api", "emu_saves", "list"] and len(parts) == 4:
            emu = parts[3]
            if emu not in emu_saves_mod.EMULATORS:
                return self._json({"error": "emulador desconhecido"}, 404)
            cfg = load_config()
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
            return self._json({"items": remote_items, "android_ok": android_ok})

        if parts == ["api", "fetch", "stream"]:
            job_id = query.get("job", [""])[0]
            with _jobs_lock:
                q = _jobs.get(job_id)
            if not q:
                return self._json({"error": "job desconhecido"}, 404)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            while True:
                # Comentário SSE a cada 15 s sem evento: job longo e calado
                # (wishlist da Steam, ~3 min) tinha a conexão cortada no
                # caminho e a tela dizia que caiu, embora o job terminasse.
                try:
                    event = q.get(timeout=SSE_KEEPALIVE_SECONDS)
                except queue.Empty:
                    try:
                        self.wfile.write(b": ping\n\n")
                        self.wfile.flush()
                    except (BrokenPipeError, ConnectionResetError):
                        return
                    continue
                chunk = f"data: {json.dumps(event)}\n\n".encode()
                try:
                    self.wfile.write(chunk)
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):
                    return
                if event.get("type") == "job_done":
                    with _jobs_lock:
                        _jobs.pop(job_id, None)
                    return

        self.send_response(404)
        self.end_headers()

    # Caminhos que fazem ler-modificar-gravar no library.json - todos
    # rodam sob _library_lock (ver comentário na declaração dela).
    _ESCRITA_BIBLIOTECA = {
        ("api", "library", "add-rom"),
        ("api", "library", "update"), ("api", "library", "track"),
        ("api", "library", "edit"), ("api", "library", "cover_upload"),
        ("api", "library", "decompor"),
        ("api", "cover", "apply_url"),
        ("api", "wishlist", "remove"), ("api", "wishlist", "comprado"),
        ("api", "colecao", "progresso"), ("api", "library", "zerar-estatisticas"), ("api", "mesmo-jogo", "aplicar"),
        ("api", "adicionar", "buscar"), ("api", "adicionar", "preparar"), ("api", "adicionar", "aplicar"),
        ("api", "onde-roda", "set"), ("api", "onde-roda", "reset"), ("api", "onde-roda", "jogar"), ("api", "onde-roda", "joguei-em"),
        ("api", "onde-roda", "juntar"), ("api", "onde-roda", "migrar"), ("api", "onde-roda", "pesquisa"), ("api", "onde-roda", "unificar"), ("api", "onde-roda", "apagar"), ("api", "onde-roda", "reparar-edicoes"), ("api", "onde-roda", "retro-moderno"), ("api", "onde-roda", "limpar-roms"), ("api", "onde-roda", "rom-sem-arquivo"), ("api", "onde-roda", "ajustar"),
        # Renomear ROM grava o nome novo em nomes_alt (core/rename_links.py).
        ("api", "cover", "rename"), ("api", "heavy", "rename"),
        ("api", "recomp", "marcar"),
    }
    _ESCRITA_REGISTRY = {
        ("api", "cover", "apply_url"), ("api", "cover", "flag"),
        ("api", "cover", "unflag"), ("api", "cover", "duplicate"),
        ("api", "cover", "unduplicate"), ("api", "cover", "rename"),
        ("api", "cover", "delete"), ("api", "cover", "upload"),
        ("api", "cover", "select"),
    }

    def _organize_v2_body(self) -> bool:
        """Pedido novo do Organizar (com "id"); o antigo manda só "name"."""
        body = self._read_json_body()
        return isinstance(body, dict) and "id" in body

    def do_POST(self):
        # Trava só o que mexe na biblioteca - o resto (disparo de job,
        # memory card, organize) segue em paralelo como sempre.
        self.__dict__.pop("_cached_body", None)  # corpo é por requisição
        rota = tuple(p for p in urllib.parse.urlparse(self.path).path.split("/") if p)
        try:
            if self._host_recusado():
                return
            try:
                content_length = int(self.headers.get("Content-Length", 0))
            except ValueError:
                return self._json({"error": "Content-Length inválido"}, 400)
            if content_length < 0:
                return self._json({"error": "Content-Length inválido"}, 400)
            limit = mobile_textures_mod.MAX_BYTES if rota == ('api','texturas','upload') else tv_media_mod.MAX_BYTES if rota == ('api','tv','media') else MAX_JSON_BODY
            if content_length > limit:
                return self._json({"error": "requisição grande demais"}, 413)
            recebido = self.headers.get("X-PyRetro-CSRF", "")
            if not secrets.compare_digest(recebido, CSRF_TOKEN):
                return self._json({"error": "token CSRF ausente ou inválido"}, 403)
            library_path = None
            if rota in self._ESCRITA_BIBLIOTECA:
                cfg = load_config()
                library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
            if library_path and rota in self._ESCRITA_REGISTRY:
                with _library_transaction(library_path), _registry_transaction():
                    return self._do_POST()
            if library_path:
                with _library_transaction(library_path):
                    return self._do_POST()
            if rota in self._ESCRITA_REGISTRY:
                with _registry_transaction():
                    return self._do_POST()
            return self._do_POST()
        except Exception as e:
            return self._responder_erro(e)

    def _do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        parts = [p for p in parsed.path.split("/") if p]
        query = urllib.parse.parse_qs(parsed.query)

        if parts[:3] == ['api','mobile','sync']:
            return self._json({'error':'Protocolo de saves encerrado. Atualize o app e use Saves na nuvem.'},410)

        if parts == ['api','texturas','upload']:
            try:
                token=mobile_textures_mod.upload(self.rfile,int(self.headers.get('Content-Length',0)),query.get('filename',[''])[0])
                return self._json({'upload':token})
            except (ValueError,OSError) as error:return self._json({'error':str(error)},400)

        if parts == ['api','mobile','textures','prepare']:
            body=self._read_json_body()
            if not isinstance(body,dict):return self._json({'error':'pacote inválido'},400)
            return self._json({'job':_start_job(lambda emit: mobile_textures_mod.prepare(body,emit))})

        if parts == ['api', 'tv', 'playtime']:
            body = self._read_json_body()
            try:
                key = self._tv_key(body.get('key'))
                minutes = body.get('minutes')
                if type(minutes) not in (int,float) or not 1 <= minutes <= 1440:
                    raise ValueError('informe entre 1 e 1440 minutos')
                result = playtime_mod.record(PLAYTIME_PATH, key, minutes * 60, source='manual', event=body.get('event'))
                selected=next((g for g in self._tv_catalog() if tv_home_mod.item_key(g)==key),None)
                if selected:
                    library_activity.update(load_config(),selected.get('id'),event=result['_events'][-1] if not body.get('event') else body['event'],seconds=minutes*60)
                return self._json(playtime_mod.public(result))
            except (ValueError, OSError) as error: return self._json({'error':str(error)}, 400)

        if parts == ['api', 'cloud', 'snapshots', 'publish']:
            cfg = load_config()
            if not cloud_sync_mod.enabled(cfg):
                return self._json({'error': 'nuvem não configurada'}, 400)
            try:
                return self._json({'ok': True, **cloud_sync_mod.publish_snapshots(cfg)})
            except (ValueError, OSError) as error:
                return self._json({'error': str(error)}, 400)

        if parts in (['api', 'cloud', 'saves', 'sync'], ['api', 'cloud', 'saves', 'resolve'], ['api','cloud','saves','forget']):
            cfg = load_config(); body = self._read_json_body()
            if not cloud_sync_mod.enabled(cfg):
                return self._json({'error': 'nuvem não configurada'}, 400)
            if PLAY_SESSIONS.status().get('status') == 'running':
                return self._json({'error': 'feche o jogo aberto antes de sincronizar os saves'}, 409)
            try:
                if parts[-1] == 'sync':
                    return self._json({'ok': True, **cloud_sync_mod.sync(cfg)})
                if parts[-1]=='forget':
                    if body.get('confirm')!='Esquecer este save: '+str(body.get('path')):raise ValueError('confirmação diferente da exibida')
                    return self._json(cloud_sync_mod.forget(cfg,body.get('path'),body.get('expectedLocal'),body.get('expectedHeads',[]),group=body.get('group','saves')))
                return self._json({'ok': True, **cloud_sync_mod.resolve(cfg, body.get('path'), body.get('choice'), body.get('sha'), group=body.get('group','saves'))})
            except (ValueError, OSError) as error:
                return self._json({'error': str(error)}, 400)

        if parts == ['api', 'storage', 'removal-apply']:
            try:
                return self._json({'ok': True, **_removal_apply(load_config(), self._read_json_body())})
            except removal_mod.Blocked as error:
                return self._json({'error': str(error)}, 409)
            except (ValueError, LookupError, OSError) as error:
                return self._json({'error': str(error)}, 400)

        if parts[:3] == ['api', 'tv', 'saves'] and len(parts) == 4:
            # Escrita de saves pela ficha do modo TV: sempre guarda cópia antes
            # (core/tv_saves.py). Com jogo aberto o emulador regravaria por cima.
            body = self._read_json_body(); cfg = load_config()
            code, label = body.get('code', ''), body.get('label', '')
            if not (cfg['systems'].get(code) or heavy_mod.load_heavy_systems(cfg).get(code)):
                return self._json({'error': 'sistema desconhecido'}, 404)
            if PLAY_SESSIONS.status().get('status') == 'running':
                return self._json({'error': 'feche o jogo aberto antes de mexer nos saves'}, 409)
            dirs = (Path(cfg['pc']['saves_root']).expanduser(), Path(cfg['pc']['states_root']).expanduser(), cfg['pc']['backups_root'])
            try:
                if parts[3] == 'backup':
                    return self._json(tv_saves_mod.backup(*dirs, code, label))
                if parts[3] == 'remove':
                    return self._json(tv_saves_mod.remove(*dirs, code, label, body.get('name', ''), body.get('kind', ''), bool(body.get('legado'))))
                if parts[3] == 'restore':
                    return self._json(tv_saves_mod.restore(*dirs, code, label, body.get('stamp', '')))
            except LookupError as error:
                return self._json({'error': str(error).strip("'")}, 404)
            except (ValueError, OSError) as error:
                return self._json({'error': str(error)}, 400)
            return self._json({'error': 'ação desconhecida'}, 404)

        if parts == ['api', 'tv', 'media']:
            try:
                key = self._tv_key(query.get('key',[''])[0])
                kind = query.get('kind',[''])[0]
                data = self.rfile.read(int(self.headers.get('Content-Length',0)))
                return self._json(tv_media_mod.install(TV_MEDIA_ROOT, key, kind, data))
            except (ValueError,OSError) as error: return self._json({'error':str(error)}, 400)

        if parts == ["api", "tv", "favorite"]:
            body = self._read_json_body()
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

                selected = next((game for game in self._tv_catalog() if matches(game)), None)
                if selected is None:
                    raise ValueError('jogo não encontrado no catálogo')
                key = tv_home_mod.item_key(selected)
                data = tv_home_mod.update(TV_PREFS_PATH, key=key, favorite=body.get('favorite'))
                library_activity.update(load_config(),selected.get('id'),favorite=body.get('favorite'))
            except ValueError as e:
                return self._json({'error': str(e)}, 400)
            return self._json({**data, 'key': key})

        if parts == ["api", "tv", "preferences"]:
            body = self._read_json_body()
            try:
                if 'theme' not in body:
                    raise ValueError('tema não informado')
                data = tv_home_mod.update(TV_PREFS_PATH, theme=body['theme'])
            except ValueError as e:
                return self._json({'error': str(e)}, 400)
            return self._json(data)

        if parts == ["api", "tv", "apps", "launch"]:
            try:
                result = tv_apps_mod.launch(load_config(), self._read_json_body().get('id'))
            except (OSError, ValueError) as e:
                return self._json({"error": str(e)}, 400)
            return self._json({"ok": True, **result})

        if parts == ["api", "play", "stop"]:
            # Fecha o jogo aberto (sessão do PyRetro e emuladores da tela de Apps): botão "Encerrar jogo" do
            # modo TV e atalho do Guide. Sem nada aberto responde normalmente (idempotente).
            session = PLAY_SESSIONS.stop()
            failed = tv_apps_mod.stop()
            if session.get('stopError') or failed:
                return self._json({**session, 'apps': tv_apps_mod.running(),
                                   'error': 'o emulador não respondeu ao pedido para fechar'}, 500)
            return self._json({**session, 'apps': tv_apps_mod.running()})

        if parts == ["api", "play", "focus"]:
            play_mod.focus_emulator()
            return self._json({'ok': True})

        if parts == ["api", "play", "start"]:
            body = self._read_json_body()
            try:
                args = (body.get('emulator'),) if body.get('emulator') else ()
                session = PLAY_SESSIONS.start(load_config(), body.get("code"), body.get("name"), *args)
            except (OSError, ValueError) as e:
                return self._json({"error": str(e)}, 400)
            try:
                recent_mod.touch(LAST_PLAYED_PATH, recent_mod.rom_key(body["code"], body["name"]))
            except OSError:
                pass
            return self._json(session)

        if parts == ["api", "pc", "launch"]:
            body = self._read_json_body()
            try:
                found = self._pc_found(body.get("id"))
                if not found:
                    return self._json({"error": "este jogo não está instalado na Steam/Heroic"}, 400)
                pc_games_mod.launch(found)
            except (OSError, ValueError) as e:
                return self._json({"error": str(e)}, 400)
            try:
                recent_mod.touch(LAST_PLAYED_PATH, recent_mod.pc_key(body["id"]))
            except OSError:
                pass
            return self._json({"status": "launched", "store": found["store"]})

        if parts == ["api", "settings"]:
            body = self._read_json_body()
            erro = validar_settings_paths(body)
            if erro:
                return self._json({"error": erro}, 400)
            try:
                write_settings_paths(body)
            except Exception as e:
                return self._json({"error": str(e)}, 500)
            return self._json({"ok": True})

        if parts == ["api", "library", "decompor"]:
            # Decompõe uma coletânea nos jogos que ela contém (pedido do
            # usuário 29/08: "muitos jogos são collections, eventualmente
            # vou decompondo eles").
            #
            # O ponto crítico é o VÍNCULO: a pasta continua se chamando
            # "Portal Companion Collection" pra sempre, e a varredura
            # casa por nome - sem guardar esse nome como apelido de um
            # dos jogos resultantes, o próximo "🔄 Switch" recria a
            # coletânea do zero (foi exatamente o que aconteceu com o
            # Portal). Por isso o nome da coletânea vira `nomes_alt` do
            # primeiro jogo da lista.
            #
            # Jogo da lista que JÁ existe é reaproveitado, não duplicado
            # - é o caso comum: "Portal" já vinha da planilha, com nota
            # e finalizado, e não pode virar um registro novo vazio.
            body = self._read_json_body()
            game_id = body.get("id")
            nomes = [n.strip() for n in (body.get("nomes") or []) if n and n.strip()]
            if not nomes:
                return self._json({"error": "informe ao menos um jogo"}, 400)

            cfg = load_config()
            library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
            library = library_mod.load_library(library_path)
            original = next((g for g in library["games"] if g["id"] == game_id), None)
            if not original:
                return self._json({"error": "jogo desconhecido"}, 404)

            plataforma, fontes = original["plataforma"], list(original["fontes"])
            # Todo nome que a coletânea já respondia por (o nome dela e
            # os apelidos que ela tinha) precisa continuar sendo
            # reconhecido depois que ela sumir.
            a_preservar = [original["nome"], *original.get("nomes_alt", [])]

            # Reaproveitamento é restrito à MESMA plataforma (29/08).
            # Antes olhava a biblioteca inteira só pelo nome, e isso
            # repetia o erro do Celeste: decompor "Final Fantasy 1-6
            # Bundle" do Switch encontraria o "Final Fantasy VI" que já
            # existe como ROM de SNES e enfiaria a fonte do Switch
            # dentro do registro do SNES - dois jogos diferentes virando
            # um. Nome só é identidade DENTRO de uma plataforma.
            por_nome = {}
            mesma_plataforma = [g for g in library["games"]
                                if g is not original and g["plataforma"] == plataforma]
            for g in mesma_plataforma:
                por_nome.setdefault(library_mod._normalize(g["nome"]), g)
            # Apelido só vale se o nome atual de ninguém já ocupou a
            # chave - mesma precedência de library.index_by_rom_name.
            for g in mesma_plataforma:
                for apelido in g.get("nomes_alt", []):
                    por_nome.setdefault(library_mod._normalize(apelido), g)

            resultantes, criados = [], 0
            for nome in nomes:
                existente = por_nome.get(library_mod._normalize(nome))
                if existente:
                    for f in fontes:
                        if f not in existente["fontes"]:
                            existente["fontes"].append(f)
                    resultantes.append(existente)
                    continue
                novo = library_mod._blank_game(nome, plataforma)
                novo["fontes"] = list(fontes)
                library["games"].append(novo)
                resultantes.append(novo)
                criados += 1

            principal = resultantes[0]
            conhecidos = {library_mod._normalize(n) for n in
                          [principal["nome"], *principal.get("nomes_alt", [])]}
            for nome in a_preservar:
                if library_mod._normalize(nome) not in conhecidos:
                    principal.setdefault("nomes_alt", []).append(nome)
                    conhecidos.add(library_mod._normalize(nome))

            # A coletânea some, a menos que ela mesma esteja na lista
            # (caso de "decompor" só pra renomear/anexar apelido).
            if original not in resultantes:
                library["games"].remove(original)

            library_mod.save_library(library_path, library)
            return self._json({"ok": True, "criados": criados,
                               "reaproveitados": len(resultantes) - criados,
                               "vinculo_em": principal["nome"],
                               "apelidos": principal.get("nomes_alt", [])})

        if parts == ["api", "recomp", "jogar"]:
            # RL3 (08/12/2026): abre o port instalado (`--play <id>`) ou, sem id, o próprio RecompLauncher para instalar.
            # A ROM o modo TV garante antes (baixa do Drive como no Jogar); o RecompLauncher a acha nas pastas dele.
            body = self._read_json_body()
            dados = recomp_mod.carregar()
            port_id = None
            if body.get("id") is not None:
                cfg = load_config()
                lib = library_mod.load_library(Path(cfg["pc"]["library_root"]).expanduser() / "library.json")
                item = recomp_mod.anotar([{"id": body.get("id")}], lib, dados)[0].get("recomp")
                if not item or not item.get("instalado"):
                    return self._json({"error": "port não instalado no RecompLauncher"}, 400)
                port_id = item["id"]
            try:
                command = recomp_mod.comando(port_id, dados)
            except ValueError as e:
                return self._json({"error": str(e)}, 400)
            subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             close_fds=True, start_new_session=True, env=desktop_env_mod.session_env())
            return self._json({"ok": True, "port": port_id})

        if parts == ["api", "recomp", "marcar"]:
            # RL2: confirmar liga `port` e grava `port_recomp` (vai ao celular pelo diário); desfazer tira os dois.
            body = self._read_json_body()
            cfg = load_config()
            library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
            library = library_mod.load_library(library_path)
            try:
                mudou = recomp_mod.marcar(library, body.get("cartoes"), bool(body.get("ligar")))
            except ValueError as e:
                return self._json({"error": str(e)}, 400)
            if mudou:
                library_mod.save_library(library_path, library)
            return self._json({"ok": True, "mudou": mudou})

        if parts == ["api", "library", "edit"]:
            # Edição de VÁRIOS campos de uma vez (popup "✎ Editar" da
            # Biblioteca) - o /update irmão grava um campo por vez, que
            # é o certo pra edição inline do card, mas ruim pra um
            # formulário inteiro (uma requisição por campo, e um erro no
            # meio deixaria metade salva). Aqui é tudo-ou-nada: valida
            # todos antes de gravar qualquer coisa.
            body = self._read_json_body()
            game_id, campos = body.get("id"), body.get("campos") or {}
            cfg = load_config()
            library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
            library = library_mod.load_library(library_path)
            if not any(g["id"] == game_id for g in library["games"]):
                return self._json({"error": "jogo desconhecido"}, 404)

            # O cliente offline envia o valor que viu antes de editar. A comparação
            # ocorre dentro da mesma transação/lock da escrita, inclusive no retry.
            expected = body.get('expected')
            if expected is not None:
                # Progresso é booleano; a nota (0-11) pode ser número ou vazia (None).
                def comparavel(c, v):
                    return type(v) is bool if c in ('iniciado','finalizado','platinado') else c == 'nota' and (v is None or (type(v) in (int, float)))
                if not isinstance(expected, dict) or not isinstance(campos, dict) or set(expected) != set(campos) or not all(comparavel(c, v) for c,v in expected.items()):
                    return self._json({'error':'comparação de progresso inválida'}, 400)
                current = next(g for g in library['games'] if g['id'] == game_id)
                atual = lambda c: current.get(c) if c == 'nota' else current.get(c, False)
                if any(atual(c) != old and atual(c) != campos[c] for c,old in expected.items()):
                    return self._json({'error':'progresso mudou no notebook; alteração do celular preservada para conferir'}, 409)

            desconhecidos = [c for c in campos if c not in library_mod.EDITABLE_FIELDS]
            if desconhecidos:
                return self._json({"error": f"campo(s) não editável(is): {', '.join(desconhecidos)}"}, 400)

            # Valida numa cópia primeiro - assim um valor ruim no meio
            # não deixa o arquivo pela metade.
            ensaio = copy.deepcopy(library)
            try:
                for campo, valor in campos.items():
                    library_mod.update_game(ensaio, game_id, campo, valor)
            except (TypeError, ValueError) as e:
                return self._json({"error": str(e)}, 400)

            for campo, valor in campos.items():
                library_mod.update_game(library, game_id, campo, valor)
            library_mod.save_library(library_path, library)
            return self._json({"ok": True})

        if parts == ["api", "library", "update"]:
            # Edição inline (nota/tempo/iniciado/finalizado/platinado)
            # da aba Biblioteca - só esses campos, ver
            # core/library.EDITABLE_FIELDS. Funciona igual em modo
            # Android (leitura+escrita de arquivo local só).
            body = self._read_json_body()
            cfg = load_config()
            library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
            library = library_mod.load_library(library_path)
            try:
                ok = library_mod.update_game(library, body.get("id"), body.get("field"), body.get("value"))
            except (TypeError, ValueError):
                return self._json({"error": "valor inválido"}, 400)
            if not ok:
                return self._json({"error": "jogo ou campo desconhecido"}, 400)
            library_mod.save_library(library_path, library)
            return self._json({"ok": True})

        if parts == ["api", "library", "add-rom"]:
            body = self._read_json_body()
            cfg = load_config()
            library_path = Path(cfg['pc']['library_root']).expanduser() / 'library.json'
            library = library_mod.load_library(library_path)
            try:
                game, created = library_mod.add_mobile_rom(library, cfg, body)
            except library_mod.AmbiguousROM as e:
                return self._json({'error': str(e)}, 409)
            except ValueError as e:
                return self._json({'error': str(e)}, 400)
            library_mod.save_library(library_path, library)
            return self._json({'ok': True, 'id': game['id'], 'created': created,
                               'code': body['code'], 'romName': body['nome'].strip(),
                               'nome': game['nome'], 'plataforma': game['plataforma'],
                               'fontes': game['fontes']}, 201 if created else 200)

        if parts == ["api", "library", "track"]:
            # Tracking universal (iniciado/finalizado/platinado/nota) pra
            # ROM leve ou pesada - pedido do usuário 27/08. Diferente de
            # /api/library/update (que já espera um "id" de jogo já
            # cadastrado), aqui a primeira edição feita na tela CRIA o
            # registro sozinha via get_or_create_for_rom - acha por nome
            # E plataforma compatível com `code` (nunca só nome: jogo
            # com nome igual em plataforma diferente é jogo DIFERENTE de
            # verdade, achado 27/08 sobre Celeste Xbox vs Celeste GBA -
            # ver core.library.PLATAFORMA_ROM_CODES); sem bater, cria um
            # registro novo com plataforma/fonte "rom:<CODIGO>". Plataforma e
            # fonte saem do `code` configurado, nunca do cliente: texto livre
            # criava um card novo a cada edição (ou fingia posse de loja).
            body = self._read_json_body()
            nome = (body.get("nome") or "").strip()
            code = (body.get("code") or "").strip()
            if not nome or not code:
                return self._json({"error": "nome/code obrigatorios"}, 400)
            cfg = load_config()
            info = heavy_mod.downloadable_systems(cfg).get(code)
            if not info:
                return self._json({"error": "sistema não configurado"}, 400)
            plataforma = info.get("nome") or info.get("capas") or code
            if library_mod.rom_code_for_plataforma(plataforma) != code:
                return self._json({"error": "sistema sem plataforma de Biblioteca compatível"}, 400)
            fonte = f"rom:{code}"
            library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
            library = library_mod.load_library(library_path)
            game = library_mod.get_or_create_for_rom(library, nome, code, plataforma, fonte)
            # O modo TV envia o progresso inteiro numa única gravação, para
            # não deixar a cascata iniciado/finalizado/platinado pela metade.
            # Clientes antigos continuam enviando field/value.
            campos = body.get("campos", {body.get("field"): body.get("value")})
            if not isinstance(campos, dict) or not campos or any(
                    c not in library_mod.EDITABLE_FIELDS for c in campos):
                return self._json({"error": "campo desconhecido"}, 400)
            try:
                for campo, valor in campos.items():
                    library_mod.update_game(library, game["id"], campo, valor)
            except (TypeError, ValueError):
                return self._json({"error": "valor inválido"}, 400)
            library_mod.save_library(library_path, library)
            return self._json({"ok": True, "id": game["id"]})

        if parts == ["api", "cover", "apply_url"]:
            # Aplica uma capa escolhida na busca manual (ver
            # /api/cover/search_sgdb). Um endpoint só pros dois
            # destinos possíveis, porque a diferença é só ONDE grava:
            # ROM (leve ou pesada) vai pra capas_root/<sistema>/
            # Named_Boxarts/<label>.png; Biblioteca vai pra
            # library_root/capas/<id>.png. Mesmo cuidado do upload
            # manual: baixa e converte num temporário, só troca o
            # arquivo final depois de validar (ver /api/cover/upload).
            body = self._read_json_body()
            url = (body.get("url") or "").strip()
            if not url.startswith("https://"):
                return self._json({"error": "url inválida"}, 400)
            with _sgdb_urls_lock:
                url_permitida = url in _sgdb_candidate_urls
            if not url_permitida:
                return self._json({"error": "url não veio da busca atual do SteamGridDB"}, 400)
            cfg = load_config()

            if body.get("kind") == "biblioteca":
                library_root = Path(cfg["pc"]["library_root"]).expanduser()
                library_path = library_root / "library.json"
                library = library_mod.load_library(library_path)
                game = next((g for g in library["games"] if g["id"] == body.get("id")), None)
                if not game:
                    return self._json({"error": "jogo desconhecido"}, 404)
                capas_dir, nome_base = library_root / "capas", game["id"]
            else:
                code, label = body.get("code"), body.get("label")
                capas_dir, info = self._cover_path(code, label)
                if not info:
                    return self._json({"error": "sistema desconhecido"}, 404)
                library, library_path, game = None, None, None
                nome_base = label

            try:
                req = urllib.request.Request(url, headers={"User-Agent": library_mod._BROWSER_USER_AGENT})
                opener = urllib.request.build_opener(_NoRedirect)
                with opener.open(req, timeout=30) as r:
                    tamanho = r.headers.get("Content-Length")
                    if tamanho:
                        try:
                            if int(tamanho) > MAX_COVER_DOWNLOAD:
                                return self._json({"error": "imagem excede o limite de 15 MB"}, 413)
                        except ValueError:
                            return self._json({"error": "servidor retornou tamanho inválido"}, 502)
                    data = r.read(MAX_COVER_DOWNLOAD + 1)
            except OSError as e:
                return self._json({"error": f"falha ao baixar: {e}"}, 502)
            if len(data) > MAX_COVER_DOWNLOAD:
                return self._json({"error": "imagem excede o limite de 15 MB"}, 413)
            if len(data) < 100:
                return self._json({"error": "imagem vazia"}, 502)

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
                return self._json({"error": "conversão da imagem excedeu 30 segundos"}, 504)
            src_tmp.unlink(missing_ok=True)
            if conv.returncode != 0 or not dest_tmp.exists() or dest_tmp.stat().st_size < 1000:
                dest_tmp.unlink(missing_ok=True)
                return self._json({"error": f"falha ao converter: {conv.stderr.strip()[:200]}"}, 500)
            dest_tmp.replace(dest)

            if game is not None:
                game["capa"] = f"capas/{nome_base}.png"
                library_mod.save_library(library_path, library)
                return self._json({"ok": True, "file": game["capa"]})

            old_jpg = capas_dir / f"{nome_base}.jpg"
            if old_jpg.exists():
                old_jpg.unlink()
            registry = load_registry()
            registry.setdefault(body.get("code"), {})[nome_base] = {"status": "manual", "source": "steamgriddb"}
            save_registry(registry)
            return self._json({"ok": True, "file": f"{nome_base}.png"})

        if parts == ["api", "library", "cover_upload"]:
            # Upload manual de capa pra jogo da Biblioteca - mesmo
            # tratamento de sempre (convert detecta o formato real pelo
            # conteúdo, não confia na extensão, ver /api/cover/upload),
            # só que gravando em library_root/capas/ em vez de
            # capas_root/<sistema>/Named_Boxarts/ (Biblioteca tem sua
            # própria pasta de capas, ver core/library.fetch_covers).
            body = self._read_json_body()
            game_id = body.get("id")
            filename, data_b64 = body.get("filename", ""), body.get("data", "")
            cfg = load_config()
            library_root = Path(cfg["pc"]["library_root"]).expanduser()
            library_path = library_root / "library.json"
            library = library_mod.load_library(library_path)
            game = next((g for g in library["games"] if g["id"] == game_id), None)
            if not game:
                return self._json({"error": "jogo desconhecido"}, 404)
            try:
                data = base64.b64decode(data_b64)
            except Exception as e:
                return self._json({"error": f"base64 inválido: {e}"}, 400)
            if len(data) < 100:
                return self._json({"error": "arquivo vazio ou pequeno demais"}, 400)

            capas_dir = library_root / "capas"
            capas_dir.mkdir(parents=True, exist_ok=True)
            dest = capas_dir / f"{game_id}.png"
            ext = Path(filename).suffix.lower() or ".png"
            tmp = capas_dir / f"{game_id}{ext}.tmp"
            tmp.write_bytes(data)
            conv = subprocess.run(["convert", str(tmp), str(dest)], capture_output=True, text=True)
            tmp.unlink(missing_ok=True)
            if conv.returncode != 0 or not dest.exists() or dest.stat().st_size < 1000:
                return self._json({"error": f"falha ao converter pra png: {conv.stderr.strip()[:200]}"}, 500)
            game["capa"] = f"capas/{game_id}.png"
            library_mod.save_library(library_path, library)
            return self._json({"ok": True, "file": game["capa"]})

        if parts == ["api", "cover", "flag"]:
            body = self._read_json_body()
            code, label = body.get("code"), body.get("label")
            registry = load_registry()
            registry.setdefault(code, {})[label] = {"status": "flagged_wrong"}
            save_registry(registry)
            return self._json({"ok": True})

        if parts == ["api", "cover", "unflag"]:
            # tira do registro por completo - volta a ser "nunca processado",
            # pra próxima rodada de fetch-covers/fetch-covers-fallback poder
            # tentar achar uma correspondência de novo (nunca sobrescreve
            # sozinho, só limpa o estado - a decisão de baixar continua sendo
            # do usuário, rodando o fetch depois).
            body = self._read_json_body()
            code, label = body.get("code"), body.get("label")
            registry = load_registry()
            registry.get(code, {}).pop(label, None)
            save_registry(registry)
            return self._json({"ok": True})

        if parts == ["api", "cover", "duplicate"]:
            body = self._read_json_body()
            code, label = body.get("code"), body.get("label")
            registry = load_registry()
            registry.setdefault(code, {})[label] = {"status": "duplicate"}
            save_registry(registry)
            return self._json({"ok": True})

        if parts == ["api", "cover", "unduplicate"]:
            # mesma lógica do unflag - limpa o registro por completo, não
            # decide nada sozinho, só volta ao estado "não processado".
            body = self._read_json_body()
            code, label = body.get("code"), body.get("label")
            registry = load_registry()
            registry.get(code, {}).pop(label, None)
            save_registry(registry)
            return self._json({"ok": True})

        if parts == ["api", "cover", "rename"]:
            # Renomeia a capa E tenta a cascata (ROM + save/state) na
            # hora via core.rom_rename. Se a ROM não for encontrada (ou
            # tiver mais de uma batendo, ou já existir uma com o nome
            # novo), a capa ainda é renomeada mas o registro guarda
            # "renamed_pending" - mesmo mecanismo de antes, agora só
            # como fallback pro que a cascata não resolveu sozinha.
            body = self._read_json_body()
            code, label = body.get("code"), body.get("label")
            new_label_raw = (body.get("new_label") or "").strip()
            capas_dir, info = self._cover_path(code, label)
            if not info:
                return self._json({"error": "sistema desconhecido"}, 404)
            if not new_label_raw:
                return self._json({"error": "nome novo vazio"}, 400)
            new_label = sanitize_mod.sanitize_name(new_label_raw)
            if new_label == label:
                return self._json({"error": "nome novo é igual ao atual"}, 400)

            src = None
            for ext in (".png", ".jpg", ".jpeg"):
                candidate = capas_dir / (label + ext)
                if candidate.exists():
                    src = candidate
                    break
            if not src:
                return self._json({"error": "capa atual não encontrada"}, 404)

            dest = capas_dir / (new_label + src.suffix)
            if dest.exists():
                return self._json({"error": f"já existe uma capa chamada '{new_label}'"}, 409)

            src.rename(dest)

            cfg = load_config()
            roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
            saves_dir = Path(cfg["pc"]["saves_root"]).expanduser()
            states_dir = Path(cfg["pc"]["states_root"]).expanduser()
            cascade = rom_rename_mod.rename_with_cascade(
                roms_root / code, saves_dir, states_dir, label, new_label, info.get("exts", []),
                skip_flat=_flat_save_shared(cfg, label),
            )

            registry = load_registry()
            reg_sys = registry.setdefault(code, {})
            reg_sys.pop(label, None)
            if cascade["rom"]["status"] != "renomeado":
                reg_sys[new_label] = {
                    "status": "renamed_pending", "old_label": label,
                    "rom_status": cascade["rom"]["status"],
                }
            save_registry(registry)
            links = self._follow_rename(cfg, code, label, new_label) if cascade["rom"]["status"] == "renomeado" else {}
            return self._json({
                "ok": True, "new_label": new_label, "file": new_label + src.suffix,
                "cascade": cascade, "links": links,
            })

        if parts == ["api", "cover", "delete"]:
            # Apaga ROM + capa + save/state - usado pelo botão "🗑 Apagar"
            # de qualquer capa, e pra processar as marcadas como
            # duplicada. Sempre tenta apagar tudo, mesmo que algum lado
            # já não exista (limpa o que sobrou).
            body = self._read_json_body()
            code, label = body.get("code"), body.get("label")
            capas_dir, info = self._cover_path(code, label)
            if not info:
                return self._json({"error": "sistema desconhecido"}, 404)

            cfg = load_config()
            roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
            saves_dir = Path(cfg["pc"]["saves_root"]).expanduser()
            states_dir = Path(cfg["pc"]["states_root"]).expanduser()
            cascade = rom_rename_mod.delete_with_cascade(
                roms_root / code, capas_dir, saves_dir, states_dir, label, info.get("exts", []),
                skip_flat=_flat_save_shared(cfg, label),
            )

            registry = load_registry()
            registry.get(code, {}).pop(label, None)
            save_registry(registry)
            return self._json({"ok": True, "cascade": cascade})

        if parts == ["api", "cover", "delete_save"]:
            # Apaga só o save OU state de um jogo (não a ROM/capa) -
            # botão 💾/⏱ na própria capa, pra sistemas RetroArch com
            # save/state achatado (saves_root/states_root, sem
            # subpasta por sistema - por isso não precisa do "code").
            body = self._read_json_body()
            label, kind = body.get("label"), body.get("kind")
            if kind not in ("save", "state"):
                return self._json({"error": "kind precisa ser 'save' ou 'state'"}, 400)
            if not isinstance(label, str) or not nome_de_arquivo_seguro(label):
                return self._json({"error": "label inválido"}, 400)
            code = body.get("code")
            if code is not None and (not isinstance(code, str) or not nome_de_arquivo_seguro(code)):
                return self._json({"error": "sistema inválido"}, 400)
            cfg = load_config()
            root = Path(cfg["pc"]["saves_root" if kind == "save" else "states_root"]).expanduser()
            # Pasta do sistema primeiro (não é compartilhada); a raiz achatada
            # legada só se o label não existir em outro sistema.
            deleted = rom_rename_mod.delete_flat_matches(root / code, label) if code else []
            if not deleted:
                legacy = rom_rename_mod.find_flat_matches(root, label)
                if legacy and _flat_save_shared(cfg, label):
                    return self._json({"error": f"'{label}' existe em mais de um sistema e divide o mesmo {kind}; apague pelo gerenciador de arquivos depois de conferir"}, 409)
                deleted = rom_rename_mod.delete_flat_matches(root, label)
            return self._json({"ok": True, "deleted": deleted})

        if parts == ["api", "cover", "upload"]:
            body = self._read_json_body()
            code, label = body.get("code"), body.get("label")
            filename, data_b64 = body.get("filename", ""), body.get("data", "")
            capas_dir, info = self._cover_path(code, label)
            if not info:
                return self._json({"error": "sistema desconhecido"}, 404)
            capas_dir.mkdir(parents=True, exist_ok=True)
            ext = Path(filename).suffix.lower()
            if ext not in (".png", ".jpg", ".jpeg"):
                return self._json({"error": f"extensão não suportada: {ext}"}, 400)
            try:
                data = base64.b64decode(data_b64)
            except Exception as e:
                return self._json({"error": f"base64 inválido: {e}"}, 400)
            if len(data) < 100:
                return self._json({"error": "arquivo vazio ou pequeno demais"}, 400)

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
                return self._json({"error": f"falha ao converter pra png: {conv.stderr.strip()[:200]}"}, 500)
            dest_tmp.replace(dest)
            old_jpg = capas_dir / (label + ".jpg")
            if old_jpg.exists():
                old_jpg.unlink()
            registry = load_registry()
            registry.setdefault(code, {})[label] = {"status": "manual"}
            save_registry(registry)
            return self._json({"ok": True, "file": label + ".png"})

        if parts == ["api", "cover", "select"]:
            body = self._read_json_body()
            code, label = body.get("code"), body.get("label")
            source, name = body.get("source"), body.get("name")
            filename = body.get("filename", "")
            capas_dir, info = self._cover_path(code, label)
            if not info:
                return self._json({"error": "sistema desconhecido"}, 404)
            capas_dir.mkdir(parents=True, exist_ok=True)
            dest = capas_dir / (label + ".png")
            if source == "screenscraper":
                ss_id = body.get("ss_id", "")
                media_url = _ss_media_cache.get(f"{code}:{ss_id}")
                ok = screenscraper_mod.download_cover(media_url, dest) if media_url else False
            else:
                ok = download_selected_cover(source, name, info["repo"], filename, dest)
            if not ok:
                return self._json({"error": "download falhou"}, 502)
            old_jpg = capas_dir / (label + ".jpg")
            if old_jpg.exists():
                old_jpg.unlink()
            registry = load_registry()
            registry.setdefault(code, {})[label] = {"status": "manual", "matched": name, "source": source}
            save_registry(registry)
            return self._json({"ok": True})

        if parts[:2] == ["api", "fetch"] and len(parts) == 3:
            code = parts[2]
            apply = query.get("apply", ["0"])[0] == "1"
            fallback = query.get("fallback", [""])[0]
            if fallback == "0":
                fallback = ""

            job_id = f"{code}-{threading.get_ident()}-{id(object())}"
            q: "queue.Queue" = _new_job_queue()
            with _jobs_lock:
                _jobs[job_id] = q

            t = threading.Thread(
                target=_run_registry_job,
                args=(run_fetch_job, job_id, code, apply, fallback), daemon=True)
            t.start()
            return self._json({"job": job_id})

        if parts == ["api", "library", "refresh"]:
            source = query.get("source", [""])[0]
            apply = query.get("apply", ["0"])[0] == "1"
            job_id = _start_job(lambda emit: run_library_refresh_job(emit, source, apply))
            return self._json({"job": job_id})

        if parts == ["api", "library", "add"]:
            body = self._read_json_body()
            games, plataforma, fonte = body.get("games", ""), body.get("plataforma", ""), body.get("fonte", "")
            apply = bool(body.get("apply"))
            job_id = _start_job(lambda emit: run_library_add_job(emit, games, plataforma, fonte, apply))
            return self._json({"job": job_id})

        if parts == ["api", "wishlist", "sync"]:
            body = self._read_json_body()
            source = body.get("source")
            if source not in library_mod.WISHLIST_FONTES:
                return self._json({"error": "fonte desconhecida"}, 400)
            texto = body.get("texto", "")
            apply = bool(body.get("apply"))
            job_id = _start_job(lambda emit: run_wishlist_sync_job(emit, source, texto, apply))
            return self._json({"job": job_id})

        if parts in (["api", "wishlist", "remove"], ["api", "wishlist", "comprado"]):
            # Sair da lista de desejos, um jogo por vez, pelo ✎ da aba
            # Desejados (pedido do usuário 21/09: "eu possa apagar, no
            # lapizinho, ou marcar como comprado e ele vai para minha
            # biblioteca"). Substitui o jeito antigo de tirar da lista
            # em PSN/Xbox, que era recolar a lista inteira sem o nome -
            # e que, colada incompleta, apagava tudo (ver
            # run_wishlist_sync_job).
            body = self._read_json_body()
            source = body.get("source")
            if source not in library_mod.WISHLIST_FONTES:
                return self._json({"error": "fonte desconhecida"}, 400)
            game_id = body.get("id")
            if not game_id:
                return self._json({"error": "id obrigatório"}, 400)
            fonte = f"wishlist:{source}"
            cfg = load_config()
            library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
            library = library_mod.load_library(library_path)

            if parts[-1] == "comprado":
                r = library_mod.mark_wishlist_owned(library, fonte, game_id)
            else:
                r = library_mod.remove_from_wishlist(library, fonte, game_id)
            if r is None:
                return self._json({"error": "jogo desconhecido ou fora desta lista"}, 404)
            library_mod.save_library(library_path, library)
            return self._json({"ok": True, **r})

        if parts == ["api", "onde-roda", "faltam-txt"]:
            # Grava as duas listas em TXT na pasta de downloads (~/Downloads), uma por loja.
            cfg = load_config()
            library = library_mod.load_library(Path(cfg["pc"]["library_root"]).expanduser() / "library.json")
            destino = Path(cfg["pc"].get("downloads_dir", "~/Downloads")).expanduser()
            destino.mkdir(parents=True, exist_ok=True)
            arquivos = {}
            for loja in onde_roda_mod.LISTAS_PRECO:
                nomes = onde_roda_mod.faltam_na_wishlist(library, loja)
                alvo = destino / f"falta-na-wishlist-{loja}.txt"
                alvo.write_text(onde_roda_mod.texto_faltam(loja, nomes), encoding="utf-8")
                arquivos[loja] = {"arquivo": alvo.name, "total": len(nomes)}
            return self._json({"ok": True, "pasta": str(destino), "arquivos": arquivos})

        if parts == ["api", "mesmo-jogo", "previa"] or parts == ["api", "mesmo-jogo", "aplicar"]:
            # Mesmo jogo em mais de uma plataforma/loja (core/mesmo_jogo.py): prévia lista claros e duvidosos; aplicar funde só os claros.
            from core import mesmo_jogo as mesmo_mod
            cfg = load_config()
            library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
            if parts[2] == "previa":
                return self._json({"ok": True, **mesmo_mod.previa(library_mod.load_library(library_path))})
            try:
                with _library_transaction(library_path):
                    library = library_mod.load_library(library_path)
                    feitos = mesmo_mod.aplicar_claros(library)
                    library_mod.save_library(library_path, library)
            except ValueError as e:
                return self._json({"error": str(e)}, 400)
            return self._json({"ok": True, "fundidos": feitos})

        if parts == ["api", "library", "zerar-estatisticas"]:
            # Zera sessões, tempo local e último jogado de um card (core/estatisticas.py); pela API para entrar no diário.
            from core import estatisticas as estatisticas_mod
            body = self._read_json_body()
            cfg = load_config()
            library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
            try:
                with _library_transaction(library_path):
                    library = library_mod.load_library(library_path)
                    card = next((g for g in library["games"] if g["id"] == body.get("id")), None)
                    if card is None:
                        return self._json({"error": "jogo desconhecido"}, 404)
                    achou = estatisticas_mod.zerar(card, LAST_PLAYED_PATH, PLAYTIME_PATH)
                    library_mod.save_library(library_path, library)
            except ValueError as e:
                return self._json({"error": str(e)}, 400)
            return self._json({"ok": True, **achou})

        if parts == ["api", "colecao", "progresso"]:
            # Progresso de um jogo de dentro de uma coleção (core/colecao.py): {id, entrada, campos: {nota, finalizado, tempo...}}.
            from core import colecao as colecao_mod
            body = self._read_json_body()
            cfg = load_config()
            library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
            try:
                with _library_transaction(library_path):
                    library = library_mod.load_library(library_path)
                    card = next((g for g in library["games"] if g["id"] == body.get("id")), None)
                    if card is None:
                        return self._json({"error": "jogo desconhecido"}, 404)
                    prog = colecao_mod.definir(card, str(body.get("entrada") or ""), body.get("campos") or {})
                    library_mod.save_library(library_path, library)
            except (ValueError, TypeError) as e:
                return self._json({"error": str(e)}, 400)
            return self._json({"ok": True, "progresso": prog})

        if len(parts) == 3 and parts[:2] == ["api", "adicionar"]:
            # Adicionar jogo com preenchimento automático (core/adicionar.py): buscar -> preparar (simula) -> aplicar.
            from core import adicionar as adicionar_mod, igdb as igdb_mod
            body = self._read_json_body()
            cfg = load_config()
            q = lambda endpoint, corpo: igdb_mod.com_cache(ROOT / "cache" / "igdb", "", endpoint, corpo)
            try:
                esc = adicionar_mod.escolha(str(body.get("plataforma") or ""), body.get("loja"))
                nome = str(body.get("nome") or "").strip()
                if parts[2] == "buscar":
                    return self._json({"ok": True, "candidatos": adicionar_mod.buscar(nome, esc, q)})
                library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
                igdb_id = int(body.get("igdb_id"))
                situacao = str(body.get("situacao") or "")
                if parts[2] == "preparar":
                    library = library_mod.load_library(library_path)
                    return self._json({"ok": True, **adicionar_mod.preparar(library, nome, esc, situacao, igdb_id, q, adicionar_mod.http_json)})
                with _library_transaction(library_path):
                    library = library_mod.load_library(library_path)
                    prep = adicionar_mod.preparar(library, nome, esc, situacao, igdb_id, q, adicionar_mod.http_json)
                    r = adicionar_mod.aplicar(library, prep, esc, str(body.get("modo") or "criar"), body.get("alvo_id"),
                                              library_path.parent / "capas", adicionar_mod.baixar, (cfg.get("steamgriddb") or {}).get("api_key"))
                    library_mod.save_library(library_path, library)
                return self._json({"ok": True, **r})
            except (ValueError, TypeError) as e:
                return self._json({"error": str(e)}, 400)
            except (OSError, RuntimeError) as e:
                return self._json({"error": f"IGDB indisponível: {e}"}, 502)

        if len(parts) == 3 and parts[:2] == ["api", "onde-roda"]:
            # Onde o jogo roda e onde o Victor o tem (core/onde_roda.py, plano de 27/11/2026).
            body = self._read_json_body()
            cfg = load_config()
            library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
            library = library_mod.load_library(library_path)
            acao = parts[2]
            try:
                if acao == "migrar":
                    aplicar = bool(body.get("apply"))
                    r = onde_roda_mod.migrar(library, aplicar)
                    if aplicar:
                        library_mod.save_library(library_path, library)
                    return self._json({"ok": True, "aplicado": aplicar, **r})
                if acao == "unificar":
                    # F2b: aplica (ou simula) grupos da proposta de unificação de edições (core/edicoes.py).
                    from core import edicoes as edicoes_mod
                    aplicar = bool(body.get("apply"))
                    feitos = edicoes_mod.aplicar_proposta(library, body.get("grupos") or [], aplicar)
                    if aplicar:
                        library_mod.save_library(library_path, library)
                    return self._json({"ok": True, "aplicado": aplicar, "grupos": feitos})
                if acao == "reparar-edicoes":
                    # Corrige `edicoes` já gravadas (plataforma original, sem '#id' cru, sem repetidos): core/edicoes.reparar_edicoes.
                    # Corpo: {"filhos": {id_do_card: [jogos do IGDB com release_dates]}, "apply": bool}.
                    from core import edicoes as edicoes_mod
                    aplicar = bool(body.get("apply"))
                    filhos = body.get("filhos") or {}
                    mudados = []
                    for g in library["games"]:
                        if g.get("edicoes") and edicoes_mod.reparar_edicoes(g if aplicar else copy.deepcopy(g), filhos.get(g["id"])):
                            mudados.append(g["nome"])
                    if aplicar and mudados:
                        library_mod.save_library(library_path, library)
                    return self._json({"ok": True, "aplicado": aplicar, "mudados": mudados})
                if acao == "retro-moderno":
                    # Retrô com versão moderna (28/11/2026): cria o card moderno que falta e une o retrô dentro dele
                    # (core/edicoes.aplicar_retro_moderno). `ports`: nota "port de fã - única maneira" em cards retrô que ficam.
                    from core import edicoes as edicoes_mod
                    aplicar = bool(body.get("apply"))
                    alvo = library if aplicar else copy.deepcopy(library)
                    feitos = edicoes_mod.aplicar_retro_moderno(alvo, body.get("grupos") or [], False)
                    if aplicar:
                        feitos = edicoes_mod.aplicar_retro_moderno(library, body.get("grupos") or [], True)
                    notas = 0
                    for p in body.get("ports") or []:
                        g = next((x for x in library["games"] if x["id"] == p.get("id")), None)
                        if g is not None and aplicar:
                            g["port_de_fa"] = {k: p.get(k) for k in ("projeto", "url", "precisa_rom")}
                            notas += 1
                    if aplicar:
                        library_mod.save_library(library_path, library)
                    return self._json({"ok": True, "aplicado": aplicar, "grupos": feitos, "notas_port": notas})
                if acao in ("limpar-roms", "ajustar"):
                    # Reparos de dados da auditoria (28/11/2026). limpar-roms: zera `rom` de entradas de `edicoes` cujo arquivo
                    # saiu do Drive ({"presentes": {código: [nomes]}}). ajustar: {"ajustes": [{"id","set","del"}]}, só campos de AJUSTAVEIS.
                    from core import edicoes as edicoes_mod
                    aplicar = bool(body.get("apply"))
                    alvo = library if aplicar else copy.deepcopy(library)
                    mudados = []
                    if acao == "limpar-roms":
                        for g in alvo["games"]:
                            if g.get("edicoes") and (m := edicoes_mod.limpar_roms_ausentes(g, body.get("presentes") or {})):
                                mudados.append({"card": g["nome"], "entradas": m})
                    else:
                        por = {g["id"]: g for g in alvo["games"]}
                        for aj in body.get("ajustes") or []:
                            if aj.get("id") not in por:
                                raise ValueError(f"card desconhecido: {aj.get('id')}")
                            edicoes_mod.ajustar_card(por[aj["id"]], aj)
                            mudados.append({"card": por[aj["id"]]["nome"]})
                    if aplicar and mudados:
                        library_mod.save_library(library_path, library)
                    return self._json({"ok": True, "aplicado": aplicar, "mudados": mudados})
                if acao == "rom-sem-arquivo":
                    # 30/11/2026: ROM só é posse se o arquivo existe. Tira a fonte `rom:` (e a `rom` das edições) dos cards fora do
                    # retrô sem arquivo no Drive/PC e reaplica a regra de situação. {"apply": bool}.
                    aplicar = bool(body.get("apply"))
                    alvo = library if aplicar else copy.deepcopy(library)
                    mudados = onde_roda_mod.limpar_roms_sem_arquivo(alvo, incluir_sem_estado=bool(body.get("incluir_sem_estado")))
                    if aplicar and mudados:
                        library_mod.save_library(library_path, library)
                    return self._json({"ok": True, "aplicado": aplicar, "mudados": mudados})
                if acao == "apagar":
                    # Retirada de cards de ROM já decidida pelo Victor (ex.: N64 com versão nativa no Switch). Só apaga
                    # card cuja única fonte é `rom:` e que não tem progresso; o resto volta como recusado.
                    from core.edicoes import CAMPOS_PROGRESSO
                    apagados, recusados = [], []
                    for gid in body.get("ids") or []:
                        g = next((x for x in library["games"] if x["id"] == gid), None)
                        if g is None or any(not str(f).startswith("rom:") for f in g.get("fontes") or []) \
                                or any(g.get(k) for k in CAMPOS_PROGRESSO if k not in ("iniciado", "fontes")):
                            # `fontes` entrou em CAMPOS_PROGRESSO (edições) e já é conferida na linha de cima.
                            recusados.append(gid)
                        elif library_mod.remove_game(library, gid):
                            apagados.append(gid)
                    if apagados:
                        library_mod.save_library(library_path, library)
                    return self._json({"ok": True, "apagados": apagados, "recusados": recusados})
                if acao == "pesquisa":
                    # F2: lote de resultados do IGDB ({"resultados": [{"id": ..., "estado": ..., "plataformas": {...}}]}).
                    por_id = {g["id"]: g for g in library["games"]}
                    mudou = 0
                    ausentes = []
                    for res in body.get("resultados") or []:
                        alvo = por_id.get(res.get("id"))
                        if alvo is None:
                            ausentes.append(res.get("id"))
                            continue
                        mudou += onde_roda_mod.aplicar_pesquisa(alvo, res)
                    library_mod.save_library(library_path, library)
                    return self._json({"ok": True, "atualizados": mudou, "ausentes": ausentes})
                if acao == "juntar":
                    onde_roda_mod.juntar(library, body.get("manter"), body.get("descartar"))
                    library_mod.save_library(library_path, library)
                    return self._json({"ok": True})
                alvo = next((g for g in library["games"] if g["id"] == body.get("id")), None)
                if alvo is None:
                    return self._json({"error": "jogo desconhecido"}, 404)
                if acao == "set":
                    r = onde_roda_mod.definir(alvo, body.get("plataforma"), body.get("existe"), body.get("gb"))
                elif acao == "reset":
                    onde_roda_mod.desmarcar_manual(alvo, body.get("plataforma"))
                    r = alvo.get("onde_roda", {})
                elif acao == "jogar":
                    estado = body.get("estado")
                    if estado == "quero":
                        r = onde_roda_mod.quero_jogar(alvo)
                    elif estado == "tenho":
                        r = onde_roda_mod.tenho_em(alvo, body.get("plataforma"), body.get("loja"))
                    elif estado == "joguei":
                        r = alvo["jogar"] = {"estado": "joguei", "plataforma": None, "loja": None}
                    else:
                        return self._json({"error": "estado deve ser quero, tenho ou joguei"}, 400)
                elif acao == "joguei-em":
                    # "Joguei em…" sem ter o jogo ali: empréstimo, assinatura (Game Pass, PS Plus, Switch Online) ou demo.
                    if body.get("remover"):
                        r = onde_roda_mod.tirar_joguei(alvo, body.get("plataforma"), body.get("loja"))
                    else:
                        r = onde_roda_mod.marcar_joguei(alvo, body.get("plataforma"), body.get("via"), body.get("loja"), body.get("servico"))
                else:
                    return self._json({"error": "rota desconhecida"}, 404)
            except (ValueError, TypeError) as e:
                return self._json({"error": str(e)}, 400)
            library_mod.save_library(library_path, library)
            return self._json({"ok": True, "resultado": r, "onde_roda": alvo.get("onde_roda", {}), "jogar": alvo.get("jogar"), "joguei_em": alvo.get("joguei_em", [])})

        if parts == ["api", "library", "fetch_covers"]:
            apply = query.get("apply", ["0"])[0] == "1"
            job_id = _start_job(lambda emit: run_library_fetch_covers_job(emit, apply))
            return self._json({"job": job_id})

        if parts == ["api", "heavy_catalog"]:
            job_id = _start_job(run_heavy_catalog_job)
            return self._json({"job": job_id})

        if parts == ["api", "heavy", "fetch_covers"]:
            code = query.get("code", [""])[0]
            apply = query.get("apply", ["0"])[0] == "1"
            job_id = _start_job(
                lambda emit: _run_registry_job(run_heavy_fetch_covers_job, emit, code, apply))
            return self._json({"job": job_id})

        if parts == ["api", "backup_config"]:
            target = query.get("target", ["all"])[0]
            apply = query.get("apply", ["0"])[0] == "1"
            job_id = _start_job(lambda emit: run_backup_config_job(emit, target, apply))
            return self._json({"job": job_id})

        if parts == ["api", "capas_emuladores"]:
            apply = query.get("apply", ["0"])[0] == "1"
            job_id = _start_job(lambda emit: run_capas_emuladores_job(emit, apply))
            return self._json({"job": job_id})

        if parts == ["api", "sanitize_names"]:
            target = query.get("target", ["all"])[0]
            apply = query.get("apply", ["0"])[0] == "1"
            job_id = _start_job(lambda emit: run_sanitize_names_job(emit, target, apply))
            return self._json({"job": job_id})

        if parts[:2] == ["api", "rebuild_playlist"] and len(parts) == 3:
            code = parts[2]
            target = query.get("target", ["all"])[0]
            apply = query.get("apply", ["0"])[0] == "1"
            job_id = _start_job(lambda emit: run_rebuild_playlist_job(emit, code, target, apply))
            return self._json({"job": job_id})

        if parts == ["api", "emu_sync"]:
            source = query.get("source", ["all"])[0]
            apply = query.get("apply", ["0"])[0] == "1"
            worker = run_emu_sync_job if not apply else _run_exclusive_log_job
            if apply:
                job_id = _start_job(lambda emit: worker(run_emu_sync_job, emit, source, apply))
            else:
                job_id = _start_job(lambda emit: worker(emit, source, apply))
            return self._json({"job": job_id})

        if parts == ["api", "switch", "upload"]:
            body = self._read_json_body(); cfg = load_config()
            entry, nome = str(body.get("entry", "")), str(body.get("nome", "")).strip()
            genero = (str(body.get("genero") or "").strip() or None)
            downloads = _organize_sources(cfg)["downloads"]
            if not entry or not switch_upload_mod.nome_do_jogo(nome or entry):
                return self._json({"error": "item ou nome inválido"}, 400)
            library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"

            def library_update(fn):
                with _library_transaction(library_path):
                    library = library_mod.load_library(library_path)
                    fn(library)
                    library_mod.save_library(library_path, library)

            def worker(emit):
                try:
                    r = switch_upload_mod.upload(downloads, entry, nome or entry, cfg, _organize_trash(cfg),
                                                 library_update, genero=genero, emit=emit)
                    emit({"type": "system_done", "result": {"ok": True, "message":
                          f"{r['pasta']}: {r['arquivos']} arquivo(s) no Drive; capa {'ok' if r.get('capa') else 'não achada'}; "
                          f"gênero {r.get('genero') or 'não achado (defina no ✎)'}"}})
                except (ValueError, LookupError, OSError, subprocess.SubprocessError) as e:
                    emit({"type": "system_done", "result": {"ok": False, "message": str(e).strip("'")}})

            if not _transfer_lock.acquire(blocking=False):
                return self._json({"error": "já existe uma transferência/sincronização em andamento"}, 409)
            _transfer_lock.release()
            return self._json({"job": _start_job(worker)})

        if parts == ["api", "organize", "discard"]:
            body = self._read_json_body(); cfg = load_config()
            source, _, rest = str(body.get("id", "")).partition("/")
            name = rest.partition("::")[0]
            folder = _organize_sources(cfg).get(source)
            if folder is None or not name or "/" in name or name.startswith(".") or not (folder / name).is_file():
                return self._json({"error": "item desconhecido"}, 404)
            try:
                _organize_trash(cfg)(folder / name)
            except OSError as e:
                return self._json({"error": str(e)}, 400)
            return self._json({"ok": True})

        if parts == ["api", "organize", "move"] and self._organize_v2_body():
            # Origem: pasta de organizar ou Downloads; sobrescreve no destino (o antigo vai para a
            # lixeira), tenta capa (imagem ao lado ou nome exato) e gênero. Compactado esvaziado e a
            # imagem usada vão para a lixeira.
            body = self._read_json_body(); cfg = load_config()
            item_id, code = str(body.get("id", "")), body.get("code")
            if code not in cfg["systems"] and code not in cfg.get("heavy_systems", {}):
                return self._json({"error": "sistema desconhecido"}, 404)
            roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
            sources = _organize_sources(cfg)
            ext_index = organize_mod.build_ext_index(cfg["systems"], cfg.get("heavy_systems", {}))
            before = next((i for i in organize_mod.scan(roms_root, list(sources.items()), ext_index) if i["id"] == item_id), None)
            if before is None:
                return self._json({"error": "o item não está mais na pasta; atualize a lista"}, 404)
            if code not in [c["code"] for c in before["candidates"]]:
                return self._json({"error": "esse sistema não abre este formato"}, 400)
            trash = _organize_trash(cfg)
            try:
                result = organize_mod.organize(roms_root, sources, item_id, code, trash)
            except LookupError as e:
                return self._json({"error": str(e).strip("'")}, 404)
            except (ValueError, OSError, subprocess.SubprocessError) as e:
                return self._json({"error": str(e)}, 400)
            folder = sources[before["source"]]
            image = folder / before["cover_image"] if before.get("cover_image") else None
            cover = _organize_cover(cfg, code, result["label"], image)
            genero = _organize_genre(cfg, code, result["label"])
            if image is not None and cover == "imagem":
                trash(image)
            if before["member"]:
                left = [i for i in organize_mod.scan(roms_root, list(sources.items()), ext_index)
                        if i["source"] == before["source"] and i["name"] == before["name"] and i["status"] == "pronto" and not i["exists_in"]]
                if not left and (folder / before["name"]).exists():
                    trash(folder / before["name"])
            return self._json({"ok": True, "message": f"{code}/{Path(result['rom']).name}", "files": result["files"],
                               "cover": cover, "genero": genero})

        if parts == ["api", "organize", "move"]:
            body = self._read_json_body()
            name, code = body.get("name"), body.get("code")
            if not name or not code:
                return self._json({"error": "name e code obrigatorios"}, 400)
            cfg = load_config()
            if code not in cfg["systems"] and code not in cfg.get("heavy_systems", {}):
                return self._json({"error": "sistema desconhecido"}, 404)
            roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
            staging = cfg["pc"].get("organizar_dir", "0-Organizar")
            ok, msg = organize_mod.move_to_system(roms_root, staging, name, code)
            if not ok:
                return self._json({"error": msg}, 409)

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
                    romname_dat = arcade_romname_dat(code)
                    cover_status, _ = covers_mod.fetch_one(
                        label, info["repo"], capas_dir, exact_idx, loose_idx, norm_keys, romname_dat
                    )
                except Exception:
                    cover_status = None

            return self._json({"ok": True, "message": msg, "cover": cover_status})

        if parts == ["api", "heavy", "send"]:
            body = self._read_json_body()
            code, name = body.get("code"), body.get("name")
            overwrite = bool(body.get("overwrite"))
            if not code or not name:
                return self._json({"error": "code e name obrigatorios"}, 400)
            if heavy_mod.load_heavy_systems(load_config()).get(code, {}).get("celular", True) is False:
                return self._json({"error": f"{code} não é usado no celular"}, 400)

            job_id = f"heavy-{code}-{threading.get_ident()}-{id(object())}"
            q: "queue.Queue" = _new_job_queue()
            with _jobs_lock:
                _jobs[job_id] = q

            t = threading.Thread(target=_run_exclusive_heavy_send,
                                 args=(job_id, code, name, overwrite), daemon=True)
            t.start()
            return self._json({"job": job_id})

        if parts == ["api", "heavy", "download"]:
            body = self._read_json_body()
            code, name = body.get("code"), body.get("name")
            if not code or not name:
                return self._json({"error": "code e name obrigatorios"}, 400)

            job_id = f"heavydl-{code}-{threading.get_ident()}-{id(object())}"
            q: "queue.Queue" = _new_job_queue()
            with _jobs_lock:
                _jobs[job_id] = q

            t = threading.Thread(target=run_heavy_download_job, args=(job_id, code, name), daemon=True)
            t.start()
            return self._json({"job": job_id})

        if parts == ["api", "heavy", "rename"]:
            body = self._read_json_body()
            code = body.get("code")
            old_label = body.get("old_label")
            new_label_raw = (body.get("new_label") or "").strip()
            cfg = load_config()
            heavy = heavy_mod.load_heavy_systems(cfg)
            sysinfo = heavy.get(code)
            if not sysinfo:
                return self._json({"error": "sistema pesado desconhecido"}, 404)
            if not old_label or not new_label_raw:
                return self._json({"error": "nome novo/antigo vazio"}, 400)
            if not nome_de_arquivo_seguro(old_label):
                return self._json({"error": "nome antigo inválido"}, 400)
            new_label = sanitize_mod.sanitize_name(new_label_raw)
            if new_label == old_label:
                return self._json({"error": "nome novo é igual ao atual"}, 400)

            roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
            saves_dir = Path(cfg["pc"]["saves_root"]).expanduser()
            states_dir = Path(cfg["pc"]["states_root"]).expanduser()
            cascade = rom_rename_mod.rename_with_cascade(
                roms_root / code, saves_dir, states_dir, old_label, new_label, sysinfo.get("exts", []),
                skip_flat=_flat_save_shared(cfg, old_label),
            )
            rom_status = cascade["rom"]["status"]
            if rom_status != "renomeado":
                msg = {
                    "nao_encontrado": "ROM não encontrada",
                    "conflito": "já existe um item com esse nome",
                    "ambiguo": "mais de um arquivo bate com esse nome - resolva manualmente",
                }.get(rom_status, "falhou")
                status_code = 409 if rom_status == "conflito" else 404
                return self._json({"error": msg}, status_code)
            links = self._follow_rename(cfg, code, old_label, new_label)
            return self._json({"ok": True, "new_label": new_label, "cascade": cascade, "links": links})

        if parts == ["api", "heavy", "delete"]:
            body = self._read_json_body()
            code, label = body.get("code"), body.get("label")
            cfg = load_config()
            heavy = heavy_mod.load_heavy_systems(cfg)
            sysinfo = heavy.get(code)
            if not sysinfo:
                return self._json({"error": "sistema pesado desconhecido"}, 404)
            if not label:
                return self._json({"error": "label vazio"}, 400)
            if not nome_de_arquivo_seguro(label):
                return self._json({"error": "label inválido"}, 400)

            roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
            saves_dir = Path(cfg["pc"]["saves_root"]).expanduser()
            states_dir = Path(cfg["pc"]["states_root"]).expanduser()
            cascade = rom_rename_mod.delete_with_cascade(
                roms_root / code, None, saves_dir, states_dir, label, sysinfo.get("exts", []),
                skip_flat=_flat_save_shared(cfg, label),
            )
            return self._json({"ok": True, "cascade": cascade})

        if parts == ["api", "texturas", "instalar"]:
            body = self._read_json_body()
            alvo = body.get("alvo", "pc")
            if alvo not in ("pc", "celular"):
                return self._json({"error": "alvo inválido"}, 400)
            try:
                cfg = load_config()
                pacote = _texturas_pacote(body, cfg)
                if body.get("url") and body.get("arquivo"):
                    raise texturas_mod.TexturaErro("informe o link ou o arquivo, não os dois")
                if body.get("url"):
                    texturas_mod.validar_url(str(body["url"]))
                _texturas_arquivo_local(body, cfg)
                if pacote["sistema"] not in _texturas_sistemas(alvo):
                    raise texturas_mod.TexturaErro(f"{pacote['sistema']} não tem suporte a texturas no {alvo}")
            except texturas_mod.TexturaErro as e:
                return self._json({"error": str(e)}, 400)
            chave = f"{alvo}:{pacote['id']}"
            with _texturas_lock:
                if chave in _texturas_em_andamento:
                    return self._json({"error": "este pacote já está sendo instalado"}, 409)
                _texturas_em_andamento.add(chave)
            try:
                job_id = _start_job(lambda emit: run_texturas_instalar_job(emit, chave, alvo, body))
            except Exception:
                with _texturas_lock:
                    _texturas_em_andamento.discard(chave)
                raise
            return self._json({"job": job_id})

        if parts == ["api", "texturas", "remover"]:
            body = self._read_json_body()
            alvo = body.get("alvo", "pc")
            if alvo not in ("pc", "celular"):
                return self._json({"error": "alvo inválido"}, 400)
            try:
                cfg = load_config()
                pacote = _texturas_pacote(body, cfg)
                if alvo == "celular":
                    serial = _texturas_serial_celular(cfg)
                    if not serial:
                        raise texturas_mod.TexturaErro("celular não conectado por adb")
                    n = texturas_mod.remover_celular(pacote, serial)
                else:
                    n = texturas_mod.remover(pacote, cfg)
            except texturas_mod.TexturaErro as e:
                return self._json({"error": str(e)}, 400)
            return self._json({"ok": True, "removidos": n})

        if parts == ["api", "memcards", "add"]:
            body = self._read_json_body()
            console = (body.get("console") or "").lower()
            label = (body.get("label") or "").strip()
            raw_path = (body.get("path") or "").strip()
            mode = body.get("mode")  # "create" (card em branco novo) ou "open" (card já existente)
            if console not in ("ps1", "ps2"):
                return self._json({"error": "console inválido"}, 400)
            if not label or not raw_path:
                return self._json({"error": "nome e caminho são obrigatórios"}, 400)
            cfg = load_config()
            existing = cfg.get("memcards", {}).get(console, {})
            if label in existing:
                return self._json({"error": f'já existe um card chamado "{label}"'}, 409)
            dest = Path(raw_path).expanduser()
            if mode == "create":
                if not existing:
                    return self._json({
                        "error": "precisa de pelo menos um card desse console já configurado "
                                 "pra servir de molde"
                    }, 400)
                template_path = Path(next(iter(existing.values()))).expanduser()
                try:
                    memcard_mod.create_card(console.upper(), template_path, dest)
                except (memcard_mod.MemcardError, OSError) as e:
                    return self._json({"error": str(e)}, 502)
            else:
                if not dest.exists():
                    return self._json({"error": "arquivo não encontrado"}, 404)
                try:
                    memcard_mod.mc_info(console.upper(), dest)
                except memcard_mod.MemcardError as e:
                    return self._json({"error": f"não parece ser um card válido: {e}"}, 502)
            add_memcard_entry(console, label, raw_path)
            return self._json({"ok": True, "key": f"{console}:{label}"})

        if parts == ["api", "memcards", "remove"]:
            body = self._read_json_body()
            console = (body.get("console") or "").lower()
            label = body.get("label") or ""
            if not remove_memcard_entry(console, label):
                return self._json({"error": "card não encontrado em config.toml"}, 404)
            return self._json({"ok": True})

        if parts == ["api", "memcards", "export"]:
            body = self._read_json_body()
            key, item = body.get("key", ""), body.get("item")
            path, console = self._memcard_path(key)
            if not item:
                return self._json({"error": "item vazio"}, 400)
            if not path:
                return self._json({"error": "card desconhecido"}, 404)
            cfg = load_config()
            export_dir = Path(cfg.get("memcards", {}).get("export_dir", "~/Downloads")).expanduser()
            try:
                dest = memcard_mod.export_save(console, path, item, export_dir)
            except memcard_mod.MemcardError as e:
                return self._json({"error": str(e)}, 502)
            return self._json({"ok": True, "file": str(dest)})

        if parts == ["api", "memcards", "delete"]:
            body = self._read_json_body()
            key, item = body.get("key", ""), body.get("item")
            path, console = self._memcard_path(key)
            if not item:
                return self._json({"error": "item vazio"}, 400)
            if not path:
                return self._json({"error": "card desconhecido"}, 404)
            try:
                memcard_mod.delete_save(console, path, item)
            except memcard_mod.MemcardError as e:
                return self._json({"error": str(e)}, 502)
            return self._json({"ok": True})

        if parts == ["api", "memcards", "import"]:
            body = self._read_json_body()
            key = body.get("key", "")
            filename, data_b64 = body.get("filename", ""), body.get("data", "")
            path, console = self._memcard_path(key)
            if not path:
                return self._json({"error": "card desconhecido"}, 404)
            try:
                data = base64.b64decode(data_b64)
            except Exception as e:
                return self._json({"error": f"base64 inválido: {e}"}, 400)
            if len(data) < 100:
                return self._json({"error": "arquivo vazio ou pequeno demais"}, 400)
            ext = Path(filename).suffix or ".mcs"
            # import_save() decide o formato pela extensão do arquivo
            # (src_file.suffix) - ela tem que ficar por último no nome,
            # não pode ter ".tmp" depois ou ele lê ".tmp" como formato.
            tmp = path.with_name(path.name + f".import.tmp{ext}")
            tmp.write_bytes(data)
            try:
                memcard_mod.import_save(console, path, tmp)
            except memcard_mod.MemcardError as e:
                return self._json({"error": str(e)}, 502)
            finally:
                tmp.unlink(missing_ok=True)
            return self._json({"ok": True})

        if parts == ["api", "memcards", "transfer"]:
            body = self._read_json_body()
            src_key, dest_key, item = body.get("src_key", ""), body.get("dest_key", ""), body.get("item")
            src_path, src_console = self._memcard_path(src_key)
            dest_path, dest_console = self._memcard_path(dest_key)
            if not item:
                return self._json({"error": "item vazio"}, 400)
            if not src_path or not dest_path:
                return self._json({"error": "card desconhecido"}, 404)
            if src_console != dest_console:
                return self._json({"error": "só é possível transferir entre cards do mesmo console"}, 400)
            cfg = load_config()
            tmp_dir = Path(cfg.get("memcards", {}).get("export_dir", "~/Downloads")).expanduser()
            try:
                memcard_mod.transfer_save(src_console, src_path, dest_path, item, tmp_dir)
            except memcard_mod.MemcardError as e:
                return self._json({"error": str(e)}, 502)
            return self._json({"ok": True})

        if parts == ["api", "emu_saves", "pull"]:
            body = self._read_json_body()
            emu, item = body.get("emu", ""), body.get("item")
            if emu not in emu_saves_mod.EMULATORS:
                return self._json({"error": "emulador desconhecido"}, 404)
            if not item:
                return self._json({"error": "item vazio"}, 400)
            cfg = load_config()
            try:
                dest = emu_saves_mod.pull_item(emu, item, cfg)
            except adb_mod.AdbError as e:
                return self._json({"error": str(e)}, 502)
            return self._json({"ok": True, "file": str(dest)})

        self.send_response(404)
        self.end_headers()


def main() -> None:
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--host", default="127.0.0.1",
                   help="endereço de escuta (padrão seguro: somente localhost)")
    args = p.parse_args()
    logging.basicConfig(format="%(levelname)s %(name)s: %(message)s")  # sai no journal do systemd

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    registrar_ganchos()
    LIBRARY_POLLER.start()
    print(f"PyRetro GUI rodando em http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        LIBRARY_POLLER.stop()


if __name__ == "__main__":
    main()
