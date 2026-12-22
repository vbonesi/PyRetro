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
import ipaddress
import gzip
import json
import logging
import queue
import re
import secrets
import socket
import subprocess
from glob import escape as glob_escape
import sys
import threading
import time
import tomllib
import urllib.parse
import urllib.request
from contextlib import ExitStack, contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from core import adb as adb_mod
from core import arquivos as arquivos_mod
from core import catalog_cache
from core import config_backup as config_backup_mod
from core import covers as covers_mod
from core import emu_sync as emu_sync_mod
from core import erros as erros_mod
from core import falhas as falhas_mod
from core import file_lock as file_lock_mod
from core import generos as generos_mod
from core import heavy_roms as heavy_mod
from core import launchbox as launchbox_mod
from core import library as library_mod
from core import recomp as recomp_mod
from core import organize as organize_mod
from core import play as play_mod
from core import pc_games as pc_games_mod
from core import tv as tv_mod
from core import tv_apps as tv_apps_mod  # noqa: F401 - os testes de tests/test_tv.py o trocam por server.tv_apps_mod
from core import tv_home as tv_home_mod
from core import game_actions as game_actions_mod
from core import playtime as playtime_mod
from core import library_activity
from core import tv_media as tv_media_mod
from core import mobile_textures as mobile_textures_mod
from core import mobile_roms as mobile_roms_mod
from core import removal as removal_mod
from core import rom_bundles as rom_bundles_mod
from core import cloud_covers
from core import cloud_sync as cloud_sync_mod
from core import recent as recent_mod
from core import playlist as playlist_mod
from core import rom_rename as rom_rename_mod
from core import sanitize as sanitize_mod
from core import saude as saude_mod
from core import screenscraper as screenscraper_mod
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
SAUDE_DIR = ROOT / "cache" / "saude"  # listas de ROMs e resultado da conferência (core/saude.py)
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
    CATALOGO.invalidar()  # fim da sessão de jogo: tempo, saves e instalações mudaram (revisão da rodada 2, #2)
    cfg = load_config()
    try:
        if cloud_sync_mod.auto(cfg):
            LIBRARY_POLLER.trigger()  # o progresso não espera as novas tentativas dos saves
            _enviar_saves(cfg)
    finally:
        CATALOGO.invalidar()
        LIBRARY_POLLER.trigger()


def _enviar_saves(cfg, esperas=(0, 30, 120, 600), dormir=time.sleep):
    """Envia os saves e insiste se a rede falhar ou o emulador ainda estiver gravando: antes era uma tentativa só e o
    save ficava só neste PC até o próximo jogo. Com outro jogo aberto, para: o fechamento dele sincroniza tudo."""
    for espera in esperas:
        dormir(espera)
        if espera and PLAY_SESSIONS.status().get('status') == 'running':
            return False
        try:
            if not cloud_sync_mod.sync(cfg)['errors']:
                return True
        except Exception:  # noqa: BLE001 - registrado; a próxima volta tenta de novo
            logging.getLogger("pyretro").warning("envio dos saves falhou", exc_info=True)
    return False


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


def _registrar_falha_do_job(event: dict) -> None:
    """Falha de tarefa (download, envio, capas…) só aparecia na tela de quem a iniciou."""
    resultado = event.get("result")
    if event.get("type") == "error":
        mensagem = str(event.get("message") or "")
    elif isinstance(resultado, dict) and resultado.get("ok") is False:
        mensagem = str(resultado.get("message") or "terminou com erro")
    else:
        return
    if not mensagem.endswith("detalhes no log."):  # essa o core/erros.py já registrou
        logging.getLogger("pyretro").warning("tarefa: %s", mensagem)


def _emit_job(q: "queue.Queue", event: dict) -> None:
    """Fila limitada: cliente SSE abandonado não cresce memória sem fim. O fim de qualquer job (download,
    organizar, envio...) invalida o catálogo da TV: o que ele mudou nem sempre aparece na assinatura
    (revisão da rodada 2, #2)."""
    if event.get("type") == "job_done":
        CATALOGO.invalidar()
    _registrar_falha_do_job(event)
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
            emit({"type": "error", "message": erros_mod.para_tela(e, 'concluir a tarefa')})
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


def _pinned_rom(cfg: dict, code: str, names: list, index: dict | None = None) -> bool:
    """Jogo fixado no modo TV não é removido por nenhum caminho (auditoria 1.14)."""
    if index is None:
        lib_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
        index = library_mod.index_by_rom_name(library_mod.load_library(lib_path)) if lib_path.is_file() else {}
    info = heavy_mod.downloadable_systems(cfg).get(code) or cfg.get("systems", {}).get(code) or {}
    return tv_home_mod.rom_pinned(code, names, info.get("exts", []), index, tv_home_mod.load(TV_PREFS_PATH)["favorites"])


def _protecoes(cfg: dict, code: str, label: str, names: list) -> list:
    """Motivos que protegem uma ROM de sair do PC, pelo "Remover…" ou pelo "Apagar" da ficha: jogo iniciado e
    não finalizado, ou fixado (★ Favorito). `label` é o nome sem extensão; `names`, os arquivos considerados."""
    lib_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
    library = library_mod.load_library(lib_path) if lib_path.is_file() else {"games": []}
    index = library_mod.index_by_rom_name(library)
    motivos = [f"jogo iniciado e não finalizado: {record.get('nome')}"
               for record in library_mod.records_for_rom(index, label, code)
               if record.get("iniciado") and not record.get("finalizado")]
    # Item retrô unificado dentro de uma coleção (ex.: coleção de PS4): o progresso mora na entrada (revisão r3, B9).
    chaves = set(library_mod.rom_name_keys(label, code))
    for card in library.get("games", []):
        for e in card.get("edicoes") or []:
            if not isinstance(e, dict) or e.get("tipo") != "item" or e.get("rom") != f"rom:{code}":
                continue
            nomes = [e.get("nome") or ""] + list((e.get("registro") or {}).get("nomes_alt") or [])
            prog = e.get("progresso") or {}
            if chaves & {covers_mod.normalize(n) for n in nomes if n} and prog.get("iniciado") and not prog.get("finalizado"):
                motivos.append(f"jogo iniciado e não finalizado: {e.get('nome')} (em {card.get('nome')})")
    if _pinned_rom(cfg, code, names, index):
        motivos.append(tv_home_mod.PINNED_REASON)
    return motivos


def _recusa_protegido(cfg: dict, code: str, label: str):
    """Texto de recusa do "Apagar" (o mesmo do "Remover…"), ou None se a ROM pode sair."""
    motivos = _protecoes(cfg, code, label, [label])
    return "; ".join(f"protegido: {m}" for m in motivos) or None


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
    protected = _protecoes(cfg, code, Path(entry).stem, [entry, *(local["remove"] if local else [])])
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
        done = subprocess.run(["rclone", "deletefile", "--drive-use-trash=true", item["path"]], capture_output=True, text=True, timeout=120)
        if done.returncode != 0:
            raise OSError(done.stderr.strip() or "rclone falhou")
    return removal_mod.apply(current, body.get("token"), body.get("confirm"), trash=local_trash, drive_trash=drive_trash)


def _marcar_capa(code: str, label: str, marca: dict) -> None:
    """Grava a marca da capa no registry lendo e gravando sob a trava (1.11): "Buscar capas" rodando ao mesmo
    tempo não apaga a marca, nem esta apaga o que o job gravou."""
    with _registry_transaction():
        registry = load_registry()
        registry.setdefault(code, {})[label] = marca
        save_registry(registry)


def _organize_cover(cfg: dict, code: str, label: str, image: Path | None) -> str | None:
    """Capa do item recém-organizado: a imagem deixada ao lado (substitui a atual) ou um
    candidato com o mesmo nome (sem região/tags) nas bases de ROM. Nunca chuta parecido."""
    info = cfg["systems"].get(code) or heavy_mod.load_heavy_systems(cfg).get(code)
    if not info or not info.get("capas"):
        return None
    capas_dir = Path(cfg["pc"]["capas_root"]).expanduser() / info["capas"] / "Named_Boxarts"
    capas_dir.mkdir(parents=True, exist_ok=True)
    dest = capas_dir / f"{label}.png"
    if image is not None and image.is_file():
        tmp = capas_dir / f"{label}.dst.png.tmp"
        conv = subprocess.run(["convert", str(image), str(tmp)], capture_output=True, timeout=60)
        if conv.returncode == 0 and tmp.exists() and tmp.stat().st_size > 1000:
            tmp.replace(dest)
            _marcar_capa(code, label, {"status": "manual", "source": "imagem ao lado"})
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
            _marcar_capa(code, label, {"status": "manual", "matched": item["name"], "source": item["source"]})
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
    arquivos_mod.gravar_atomico(CONFIG_PATH, text)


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
    arquivos_mod.gravar_atomico(REGISTRY_PATH, json.dumps(registry, indent=1, ensure_ascii=False))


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
        emit({"type": "error", "message": erros_mod.para_tela(e, 'buscar as capas')})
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
            emit({"type": "error", "message": erros_mod.para_tela(e, 'conectar ao celular')})
            return

        emit({"type": "progress", "code": code, "label": name, "status": "enviando", "i": 0, "total": 1})
        ok, msg = heavy_mod.send_to_phone(
            code, name, roms_root, jogos_root, serial, sysinfo.get("exts", []), overwrite=overwrite,
        )
        emit({"type": "system_done", "code": code, "result": {"ok": ok, "message": msg}})
    except Exception as e:
        emit({"type": "error", "message": erros_mod.para_tela(e, 'enviar a ROM ao celular')})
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
                msg += f" Saves não sincronizados: {erros_mod.para_tela(error, 'sincronizar os saves')}"
        emit({"type": "system_done", "code": code, "result": {"ok": ok, "message": msg}})
    except Exception as e:
        emit({"type": "error", "message": erros_mod.para_tela(e, 'baixar a ROM')})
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
                    "nome_completo": texturas_mod.nome_completo(p["nome"]),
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
                aviso = f" Aviso: não consegui ligar a opção no emulador ({erros_mod.para_tela(e, 'ligar a opção')})."
        else:
            n = texturas_mod.instalar(pacote, cfg, emit, arquivo)
            aviso = ""
            try:
                texturas_mod.set_loading(pacote["sistema"])
            except texturas_mod.TexturaErro as e:
                aviso = f" Aviso: ligue a opção de texturas no emulador ({erros_mod.para_tela(e, 'ligar a opção')})."
        emit({"type": "system_done", "result": {"ok": True, "message": f"{n} arquivos instalados.{aviso}{sha1_link}"}})
    except (texturas_mod.TexturaErro, OSError) as e:
        emit({"type": "system_done", "result": {"ok": False, "message": erros_mod.para_tela(e, 'instalar as texturas')}})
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
            emit({"type": "log", "line": f"não consegui salvar o mapa de pastas: {erros_mod.para_tela(e, 'salvar o mapa de pastas')}"})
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


def publicar_capa(cfg: dict, library: dict, game_id: str, raiz: Path) -> None:
    """Capa de jogo recém-adicionado vai para a nuvem já (na fila de fundo): antes só ia quando o modo TV a exibia pela
    rota de capas, e o celular ficava sem ela (Inside e as coletâneas de 14/12)."""
    game = next((g for g in library.get("games", []) if g.get("id") == game_id), None)
    if not game or not game.get("capa"):
        return
    try:
        cloud_covers.displayed_library(cfg, game["capa"], raiz / game["capa"])
    except Exception:  # a capa não pode derrubar o "Adicionar"; a exibição no modo TV tenta de novo
        logging.getLogger("pyretro").warning("não deu para pôr na fila a capa de %s", game_id, exc_info=True)


def _completar_desejos_steam(emit, cfg: dict, library_path: Path, itens: list) -> None:
    """Data, desenvolvedora, gênero, sinopse, `onde_roda` e capa dos cards crus da lista da Steam (core/adicionar.py).
    A consulta roda fora da trava; falha num jogo não para os outros, e o card cru volta a tentar no próximo 🔄."""
    from core import adicionar as adicionar_mod, igdb as igdb_mod
    por_nome = {library_mod._wishlist_key(it["nome"]): it for it in itens}
    library = library_mod.load_library(library_path)
    crus = [(g, por_nome[k]) for g in library["games"] if adicionar_mod.card_cru(g)
            and (k := library_mod._wishlist_key(g["nome"])) in por_nome]
    if not crus:
        return
    emit({"type": "log", "line": f"completando {len(crus)} card(s) pelo IGDB e pela Steam..."})
    api_key = (cfg.get("steamgriddb") or {}).get("api_key")
    capas_dir = library_path.parent / "capas"
    for card, item in crus:
        try:
            # Sem o cache em disco: ele guardaria para sempre o "não achei" de um jogo que o IGDB ainda não tem.
            prep = adicionar_mod.preparar_desejo_steam(library, card, item["appid"], igdb_mod.consulta, adicionar_mod.http_json)
            genero = generos_mod._normalizar(item["genero"]) if item.get("genero") else None
            with _library_transaction(library_path):
                atual = library_mod.load_library(library_path)
                r = adicionar_mod.completar_desejo_steam(atual, card["id"], prep, genero, capas_dir, adicionar_mod.baixar, api_key)
                library_mod.save_library(library_path, atual)
        except (ValueError, TypeError, KeyError, OSError, RuntimeError) as e:
            emit({"type": "log", "line": f"  {card['nome']}: " + erros_mod.para_tela(e, "completar o card")})
            continue
        publicar_capa(cfg, atual, card["id"], library_path.parent)
        emit({"type": "log", "line": f"  {card['nome']}: " + (f"faltou {', '.join(r['faltando'])}" if r["faltando"] else "completo")})
        mesmo = prep["duplicata"]["mesmo"]
        if mesmo:
            emit({"type": "log", "line": f"    aviso: já existe card deste jogo: {mesmo['nome']} ({mesmo['plataforma']})"})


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
            emit({"type": "log", "line": "erro: " + erros_mod.para_tela(e, 'ler a lista de desejos')})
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

    if source == "steam":
        _completar_desejos_steam(emit, cfg, library_path, itens)
        ids = {g["id"] for g in novos}
        # Só falta capa para quem o IGDB não tinha arte (ou já existia sem ela).
        novos = [g for g in library_mod.load_library(library_path)["games"] if g["id"] in ids and not g.get("capa")]

    if novos:
        api_key = cfg.get("steamgriddb", {}).get("api_key")
        if api_key:
            emit({"type": "log", "line": f"buscando capa pra {len(novos)} jogo(s)..."})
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
                    for game_id in capas_por_id:
                        publicar_capa(cfg, atual, game_id, library_root)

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
            emit({"type": "log", "line": f"  {nome_fonte} falhou: {erros_mod.para_tela(e, 'buscar capas em ' + nome_fonte)}"})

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


_saude_lock = threading.Lock()


def run_saude_job(emit, baixar_discos=True) -> None:
    """Mais › Saúde: confere as ROMs e os discos do Drive. Só lê o acervo; grava em cache/saude."""
    if not _saude_lock.acquire(blocking=False):
        emit({"type": "error", "message": "já existe uma conferência em andamento"})
        return
    try:
        emit({"type": "log", "line": "lendo a lista de ROMs do Drive…"})
        r = saude_mod.conferir(load_config(), SAUDE_DIR, lambda feito, total: emit(
            {"type": "progress", "status": "Conferindo ROMs", "feito": feito, "total": total}), baixar_discos=baixar_discos)
        if r["listas_com_falha"]:
            emit({"type": "log", "line": f"{len(r['listas_com_falha'])} lista(s) não baixaram; tente de novo mais tarde"})
        emit({"type": "system_done", "result": {"ok": True, "message": f"{len(r['roms'])} ROMs conferidas."}})
        publicar_saude()
    finally:
        _saude_lock.release()


# Só o serviço de verdade (main) liga: um teste que abre Sistemas não pode sair consultando o Drive.
SAUDE_AUTOMATICA = False
SAUDE_INTERVALO = 24 * 3600
SAUDE_ESPERA_FALHA = 3600
_saude_tentativa = {"quando": 0.0}


def saude_em_segundo_plano(forcar=False, agora=time.time) -> bool:
    """Confere o acervo sem ninguém pedir: ao abrir Sistemas (uma vez por dia) e depois de atualizar o catálogo do Drive.
    Com jogo aberto não roda: a rede e o disco são do jogo. Devolve se começou."""
    if not SAUDE_AUTOMATICA or PLAY_SESSIONS.status().get("status") in ("running", "starting"):
        return False
    if not forcar:
        ultimo = saude_mod.ultimo(SAUDE_DIR)
        if ultimo and agora() - ultimo["quando"] < SAUDE_INTERVALO:
            return False
        if agora() - _saude_tentativa["quando"] < SAUDE_ESPERA_FALHA:
            return False
    _saude_tentativa["quando"] = agora()
    # Sem baixar disco: são centenas de MB que ninguém pediu. Erro entra no registro de falhas por _emit_job.
    _start_job(lambda emit: run_saude_job(emit, baixar_discos=False))
    return True


_saude_publicar = threading.Lock()
SAUDE_RONDA = 15 * 60


def publicar_saude() -> bool:
    """Manda o resumo da Saúde para o celular, se mudou. Sem rede fica para a próxima ronda."""
    cfg = load_config()
    if not SAUDE_AUTOMATICA or not cloud_sync_mod.enabled(cfg):
        return False
    try:
        with _saude_publicar:
            lib = library_mod.load_library(Path(cfg["pc"]["library_root"]).expanduser() / "library.json")
            dados = saude_mod.resumo(saude_mod.ultimo(SAUDE_DIR), catalogo_tv(), lib["games"])
            return saude_mod.publicar(cloud_sync_mod.storage(cfg), SAUDE_DIR, dados)
    except Exception:
        logging.getLogger("pyretro").warning("não deu para publicar a Saúde do acervo", exc_info=True)
        return False


def ronda_da_saude(esperar=time.sleep) -> None:
    """Serviço ligado: a conferência diária não depende de abrir Sistemas, e o celular recebe o que mudou na Biblioteca."""
    esperar(60)
    while True:
        try:
            saude_em_segundo_plano()
        except Exception:
            logging.getLogger("pyretro").warning("a ronda da Saúde do acervo falhou", exc_info=True)
        publicar_saude()
        esperar(SAUDE_RONDA)


def run_heavy_catalog_job(emit) -> None:
    cfg = load_config()
    emit({"type": "log", "line": "consultando o Google Drive (pode demorar - ~90s por sistema)..."})
    catalog = sortear_mod.refresh_heavy_catalog(cfg)
    for code, names in catalog.items():
        emit({"type": "log", "line": f"{code}: {len(names)} jogo(s)"})
    sortear_mod.save_heavy_catalog(HEAVY_CATALOG_PATH, catalog)
    total = sum(len(n) for n in catalog.values())
    emit({"type": "log", "line": f"catálogo salvo - {total} jogo(s) no total"})
    saude_em_segundo_plano(forcar=True)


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
            emit({"type": "log", "line": f"[Android] erro de adb: {erros_mod.para_tela(e, 'conectar ao celular')}"})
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
            emit({"type": "log", "line": f"[Android] erro de adb: {erros_mod.para_tela(e, 'conectar ao celular')}"})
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
            emit({"type": "log", "line": f"erro de adb: {erros_mod.para_tela(e, 'conectar ao celular')}"})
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


def catalogo_tv():
    """Catálogo do modo TV, pelo cache; também fora de um pedido HTTP (publicação da Saúde)."""
    cfg = load_config()
    library_path = Path(cfg['pc']['library_root']).expanduser() / 'library.json'

    def montar():
        lib = library_mod.load_library(library_path)
        # RL1 (08/12/2026): port de fã do RecompLauncher por cartão, só leitura dos arquivos dele.
        return recomp_mod.anotar(tv_mod.catalog(cfg, lib, sortear_mod.load_heavy_catalog(HEAVY_CATALOG_PATH), arcade_romname_dat('ARCADE')), lib)
    return CATALOGO.obter(_assinatura_catalogo(cfg, library_path), montar)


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


class CorpoInvalido(ValueError):
    """Corpo de POST que não é um objeto JSON: 400, não 500."""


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
        return catalogo_tv()

    def _follow_rename(self, cfg, code, old_label, new_label):
        """Depois da ROM renomeada: vínculo da Biblioteca e dados do modo TV/Android
        seguem o nome novo. Roda dentro de _library_transaction (as rotas de renomear
        declaram a trava "biblioteca" em gui/rotas)."""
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
            try:
                corpo = json.loads(self.rfile.read(length)) if length else {}
            except ValueError:
                corpo = None
            if not isinstance(corpo, dict):  # 3.3: JSON inválido ou lista/texto viravam 500 "erro interno"
                raise CorpoInvalido("corpo da requisição não é um objeto JSON válido")
            self._cached_body = corpo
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

    def _msg(self, e: BaseException, acao: str = "concluir a ação") -> str:
        """Texto de erro para o cliente: o do projeto, limpo; o inesperado, genérico e no log (core/erros.py)."""
        if acao in ("abrir o jogo", "abrir o app") and erros_mod.exibivel(e):  # jogo ou app que não abriu: a inesperada já é registrada lá
            logging.getLogger("pyretro").warning("falhou ao %s: %s", acao, e)
        return erros_mod.para_tela(e, acao)

    def _responder_erro(self, e: Exception) -> None:
        """Qualquer exceção não prevista vira 500 com mensagem, em vez
        de derrubar a conexão sem resposta nenhuma - achado 28/08 numa
        auditoria: um label inválido levantava FileNotFoundError e o
        cliente só via "conexão fechada", sem pista do que houve (no
        celular, isso aparecia como "bugou"). O traceback vai pro
        journal, que é onde o dono do servidor consegue ler."""
        logging.getLogger("pyretro").error("erro interno em %s", urllib.parse.urlparse(self.path).path, exc_info=e)
        try:
            self._json({"error": "erro interno; consulte o log do serviço"}, 500)
        except Exception:
            pass  # conexão já morreu do outro lado; nada a fazer

    def do_GET(self):
        try:
            if self._host_recusado():
                return
            parts = [p for p in urllib.parse.urlparse(self.path).path.split("/") if p]
            return self._atender(rotas.achar("GET", parts, self))
        except Exception as e:
            return self._responder_erro(e)

    def _organize_v2_body(self) -> bool:
        """Pedido novo do Organizar (com "id"); o antigo manda só "name"."""
        body = self._read_json_body()
        return isinstance(body, dict) and "id" in body

    def do_POST(self):
        # Cada rota (gui/rotas) declara as travas que pede; o resto (disparo de job, memory card...) segue em paralelo.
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
            achada = rotas.achar("POST", rota, self)
            with self._travas(achada.travas if achada else ()):
                return self._atender(achada)
        except CorpoInvalido as e:
            return self._json({"error": self._msg(e)}, 400)
        except Exception as e:
            return self._responder_erro(e)

    @contextmanager
    def _travas(self, travas):
        """Pega as travas pedidas pela rota, sempre na ordem biblioteca → registry → config (gui/rotas)."""
        with ExitStack() as pilha:
            if "biblioteca" in travas:
                cfg = load_config()
                pilha.enter_context(_library_transaction(Path(cfg["pc"]["library_root"]).expanduser() / "library.json"))
            if "registry" in travas:
                pilha.enter_context(_registry_transaction())
            if "config" in travas:
                pilha.enter_context(_config_transaction())
            yield

    def _atender(self, achada):
        """Chama a rota; sem rota (ou se ela não respondeu nada), 404."""
        if achada is not None:
            parsed = urllib.parse.urlparse(self.path)
            parts = [p for p in parsed.path.split("/") if p]
            self._respondido = False
            achada.fn(self, parts, urllib.parse.parse_qs(parsed.query))
            if self._respondido:
                return
        self.send_response(404)
        self.end_headers()

    def send_response(self, code, message=None):
        self._respondido = True
        super().send_response(code, message)



import rotas  # noqa: E402 - as rotas usam o que está acima (gui/rotas/__init__.py)
rotas.ligar(sys.modules[__name__])


def pasta_de_logs() -> Path | None:
    """`Logs` ao lado da Biblioteca (~/Games/PyRetro/Logs); sem configuração legível, não há registro em arquivo."""
    try:
        return Path(load_config()["pc"]["library_root"]).expanduser().parent / "Logs"
    except (OSError, ValueError, KeyError, TypeError):
        return None


def main() -> None:
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--host", default="127.0.0.1",
                   help="endereço de escuta (padrão seguro: somente localhost)")
    args = p.parse_args()
    logging.basicConfig(format="%(levelname)s %(name)s: %(message)s")  # sai no journal do systemd
    pasta_logs = pasta_de_logs()
    if pasta_logs:
        falhas_mod.instalar(pasta_logs)

    global SAUDE_AUTOMATICA
    SAUDE_AUTOMATICA = True
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    registrar_ganchos()
    LIBRARY_POLLER.start()
    threading.Thread(target=ronda_da_saude, daemon=True, name="pyretro-saude").start()
    print(f"PyRetro GUI rodando em http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        LIBRARY_POLLER.stop()


if __name__ == "__main__":
    main()
