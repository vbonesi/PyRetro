"""Ponte local do modo TV para o lançador de emuladores do setup.

Não escolhe jogo por aproximação nem aceita comandos do cliente. Apenas ROMs
com extensão configurada e contidas no diretório do sistema podem ser abertas.
"""
import logging
import os
from pathlib import Path
import re
import shlex
import signal
import subprocess
import threading
import time

from core.desktop_env import session_env

log = logging.getLogger("pyretro")

SYSTEMS = {
    'FC': 'nes', 'SFC': 'snes', 'GB': 'gb', 'GBC': 'gbc', 'GBA': 'gba',
    'MD': 'megadrive', 'SMS': 'mastersystem', 'GG': 'gamegear', 'N64': 'n64',
    'ARCADE': 'arcade', 'PCE': 'pcengine', 'PCECD': 'pcenginecd',
    'PS': 'psx', 'PS2': 'ps2', 'PSP': 'psp',
    'NDS': 'nds', 'NSW2': 'switch2',
}
LAUNCHER = Path.home() / '.local/bin/bonisarch-emulator'
CORE_ROOT = Path.home() / '.var/app/org.libretro.RetroArch/config/retroarch/cores'
# Somente alternativas compatíveis conhecidas, se o core já estiver instalado. O PS1 abre só no
# SwanStation (RetroArch), como no celular: o DuckStation saiu do PC em 08/11/2026.
ALTERNATIVES = {'MD': {'picodrive': 'PicoDrive'}, 'SMS': {'picodrive': 'PicoDrive'},
                'GG': {'picodrive': 'PicoDrive'}}


def emulators(code):
    return [{'id': '', 'name': 'Padrão do sistema'}, *[
        {'id': key, 'name': name} for key, name in ALTERNATIVES.get(code, {}).items()
        if (CORE_ROOT / (key + '_libretro.so')).is_file()]]


# Aplicativo Flatpak de cada sistema aberto pelo `bonisarch-emulator`. O Flatpak pode manter o emulador vivo
# mesmo depois de o lançador morrer; por isso o encerramento também pede `flatpak kill` deste ID.
FLATPAK_APPS = {
    'PS2': 'net.pcsx2.PCSX2', 'PSP': 'org.ppsspp.PPSSPP',
}
RETROARCH_APP = 'org.libretro.RetroArch'
EMULATOR_CLASSES = ('retroarch', 'pcsx2', 'ppsspp', 'duckstation', 'lichii')


def raise_emulator_window():
    """O PyRetro fica em tela cheia e ativo: sem isso o emulador novo abria atrás dele (achado em 29/10)."""
    helper = Path(__file__).resolve().parent.parent / 'tools/raise-new-window.sh'
    if os.environ.get('DBUS_SESSION_BUS_ADDRESS') and helper.is_file():
        try:
            subprocess.Popen([str(helper), '40', *EMULATOR_CLASSES], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError:
            pass


def restore_tv_focus():
    helper = Path(__file__).resolve().parent.parent / 'tools/raise-window.sh'
    if os.environ.get('DBUS_SESSION_BUS_ADDRESS') and helper.is_file():
        for pattern in ('pyretro-tv', 'chrome-127.0.0.1__tv'):
            try:
                subprocess.Popen([str(helper), pattern, '2'], stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            except OSError:
                pass


def flatpak_app(code, emulator=''):
    """ID do Flatpak que o sistema usa, ou '' (AppImage do Switch 2)."""
    if code == 'NSW2':
        return ''
    return RETROARCH_APP if emulator or code not in FLATPAK_APPS else FLATPAK_APPS[code]


def terminate_tree(process, app='', grace=4.0, kill=None):
    """Encerra o lançador e tudo o que ele abriu (powerprofilesctl, flatpak, AppImage).

    O lançador roda em sessão própria (`start_new_session`), então o grupo de processos é só dele.
    SIGTERM primeiro, para o emulador fechar direito; SIGKILL se passar do prazo. Devolve True se
    o processo morreu. Nunca levanta: a tela precisa saber o resultado, não receber um traceback."""
    def signal_group(sig):
        try:
            os.killpg(process.pid, sig)
        except (ProcessLookupError, PermissionError, OSError):
            pass

    signal_group(signal.SIGTERM)
    deadline = time.monotonic() + grace
    while time.monotonic() < deadline and process.poll() is None:
        time.sleep(.1)
    if process.poll() is None:
        signal_group(signal.SIGKILL)
        for _ in range(30):
            if process.poll() is not None:
                break
            time.sleep(.1)
    if app:
        try:
            (kill or subprocess.run)(['flatpak', 'kill', app], stdin=subprocess.DEVNULL, capture_output=True, timeout=10)
        except (OSError, subprocess.SubprocessError):
            pass
    return process.poll() is not None


def focus_emulator():
    """Traz de volta a janela do emulador (o botão "Voltar ao jogo")."""
    helper = Path(__file__).resolve().parent.parent / 'tools/raise-window.sh'
    if os.environ.get('DBUS_SESSION_BUS_ADDRESS') and helper.is_file():
        for pattern in EMULATOR_CLASSES:
            try:
                subprocess.Popen([str(helper), pattern, '1'], stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            except OSError:
                pass


def safe_relative(value):
    if not isinstance(value, str) or not value or '\\' in value or '\x00' in value:
        raise ValueError('nome de ROM inválido')
    path = Path(value)
    if path.is_absolute() or any(p in ('.', '..') for p in value.split('/')):
        raise ValueError('nome de ROM inválido')
    return path


def checked_file(root, name):
    path = root / safe_relative(name)
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError('ROM ou arquivo associado fora da pasta do sistema')
    if not path.is_file() or path.stat().st_size == 0:
        raise ValueError('arquivo ausente ou vazio: ' + str(name))
    return path


def references(path):
    """Referências explícitas; nunca adivinha faixas pelo nome do jogo."""
    suffix = path.suffix.lower()
    if suffix == '.ccd':
        raise ValueError('CCD ainda sem validação de IMG/SUB; use outro formato completo')
    if suffix not in ('.cue', '.gdi', '.m3u'):
        return []
    text = path.read_text(encoding='utf-8-sig', errors='replace')
    refs = []
    if suffix == '.cue':
        for line in text.splitlines():
            if re.match(r'^\s*FILE\s', line, re.I):
                fields = shlex.split(line.strip())
                if len(fields) < 3:
                    raise ValueError('referência FILE inválida no CUE')
                refs.append(fields[1])
    elif suffix == '.gdi':
        lines = [line for line in text.splitlines() if line.strip()]
        try:
            count = int(lines[0])
            for line in lines[1:]:
                fields = shlex.split(line)
                if len(fields) < 6:
                    raise ValueError('faixa GDI inválida')
                refs.append(fields[4])
            if count != len(refs):
                raise ValueError('número de faixas GDI inválido')
        except (IndexError, TypeError):
            raise ValueError('GDI inválido') from None
    else:
        refs = [line.strip() for line in text.splitlines() if line.strip() and not line.lstrip().startswith('#')]
    if not refs:
        raise ValueError('descritor de disco sem arquivos associados')
    for ref in refs:
        safe_relative(ref)
    return refs


def validate_bundle(root, name, seen=None):
    seen = set() if seen is None else seen
    path = checked_file(root, name)
    resolved = path.resolve()
    if resolved in seen:
        raise ValueError('referência circular no conjunto de discos')
    if len(seen) >= 100:
        raise ValueError('conjunto de discos excessivamente profundo')
    branch = seen | {resolved}
    for ref in references(path):
        relative = (path.parent / ref).relative_to(root)
        validate_bundle(root, str(relative), branch)
    return path


def system_info(cfg, code):
    info = cfg.get('systems', {}).get(code) or cfg.get('heavy_systems', {}).get(code)
    if code not in SYSTEMS or not info:
        raise ValueError('sistema ainda sem lançador configurado: ' + str(code))
    return info


def candidates(cfg, code, name):
    info = system_info(cfg, code)
    root = Path(cfg['pc']['roms_root']).expanduser() / code
    # Impede que uma pasta de sistema inteira seja um symlink para fora do acervo.
    if not root.resolve().is_relative_to(root.parent.resolve()):
        raise ValueError('pasta do sistema fora do acervo')
    rel = safe_relative(name)
    item = root / rel
    if not item.resolve().is_relative_to(root.resolve()):
        raise ValueError('ROM fora da pasta do sistema')
    exts = {'.' + e.lower().lstrip('.') for e in info.get('exts', [])}
    if item.is_file():
        options = [item]
    elif item.is_dir():
        options = sorted(p for p in item.rglob('*') if p.is_file() and p.suffix.lower() in exts)
    elif item.parent.is_dir():
        options = sorted(p for p in item.parent.iterdir() if p.is_file() and p.stem == item.name and p.suffix.lower() in exts)
    else:
        options = []
    out = []
    for path in options:
        if path.suffix.lower() not in exts:
            continue
        # Faixas BIN não viram opções extras ao lado de seu descritor CUE.
        if path.suffix.lower() == '.bin' and path.with_suffix('.cue').is_file():
            continue
        relative = str(path.relative_to(root))
        try:
            validate_bundle(root, relative)
            error = None
        except (OSError, ValueError) as e:
            error = str(e)
        out.append({'name': relative, 'error': error})
    return out


def prepare(cfg, code, name, emulator=''):
    info = system_info(cfg, code)
    root = Path(cfg['pc']['roms_root']).expanduser() / code
    if not root.resolve().is_relative_to(root.parent.resolve()):
        raise ValueError('pasta do sistema fora do acervo')
    if Path(safe_relative(name)).suffix.lower().lstrip('.') not in {e.lower().lstrip('.') for e in info.get('exts', [])}:
        raise ValueError('extensão não configurada para este sistema')
    rom = validate_bundle(root, name)
    if emulator:
        if not isinstance(emulator, str) or emulator not in {g['id'] for g in emulators(code)}:
            raise ValueError('emulador alternativo não disponível neste sistema')
        return ['flatpak', 'run', 'org.libretro.RetroArch', '-f', '-L',
                str(CORE_ROOT / (emulator + '_libretro.so')), str(rom.resolve())]
    if not LAUNCHER.is_file() or not os.access(LAUNCHER, os.X_OK):
        raise ValueError('lançador bonisarch-emulator não instalado')
    return [str(LAUNCHER), SYSTEMS[code], str(rom.resolve())]


class Sessions:
    """Uma sessão por servidor. O estado pode ser retomado após recarregar a TV."""
    def __init__(self, record=None, before=None, after=None):
        # before(cfg, code, name): roda antes de abrir o jogo (ex.: baixar o save mais recente da nuvem);
        # after(): roda numa thread quando o jogo fecha (ex.: enviar os saves). Falha neles nunca impede
        # de jogar nem derruba o servidor.
        self.before, self.after = before, after
        self.lock = threading.Lock()
        self.process = None
        self.state = {'status': 'idle'}
        self.record = record
        self.started = None
        self.app = ''
        self.stopping = False

    def _poll(self):
        if self.process is not None:
            code = self.process.poll()
            if code is not None:
                # Fechado a pedido do Victor (SIGTERM/SIGKILL): é fim normal de sessão, não erro do emulador.
                self.state.update(status='finished' if code == 0 or self.stopping else 'error', returncode=code)
                if self.state['status'] == 'error':
                    log.warning('o emulador fechou com erro (código %s): %s', code, self.state.get('name'))
                if self.stopping:
                    self.state['stopped'] = True
                self.stopping = False
                self.process = None
                if self.record:
                    try:
                        self.record(self.state, max(0, time.monotonic() - self.started))
                    except (OSError, ValueError) as error:
                        self.state['timeError'] = str(error)
                restore_tv_focus()
                if self.after:
                    threading.Thread(target=self._safe, args=(self.after,), daemon=True).start()
        return dict(self.state)

    @staticmethod
    def _safe(function, *args):
        try:
            function(*args)
        except Exception:  # noqa: BLE001
            log.warning('falhou a rotina de antes ou depois do jogo', exc_info=True)

    def status(self):
        with self.lock:
            return self._poll()

    def start(self, cfg, code, name, emulator=''):
        with self.lock:
            if self._poll()['status'] == 'running':
                raise ValueError('já existe um jogo aberto pelo PyRetro')
            cmd = prepare(cfg, code, name, emulator)
            if self.before:
                self._safe(self.before, cfg, code, name)
            # Sem shell e sem herdar stdin; os erros do lançador vão para o journal.
            raise_emulator_window()
            # Sessão própria: encerrar o jogo derruba o lançador e os filhos (terminate_tree), nunca o PyRetro.
            process = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, close_fds=True, env=session_env(),
                                       start_new_session=True)
            self.process = process
            self.app = flatpak_app(code, emulator)
            self.started = time.monotonic()
            self.state = {'status': 'running', 'code': code, 'name': name,
                          'session': time.time_ns()}
            if self.record:
                threading.Thread(target=self._watch, args=(process,), daemon=True).start()
            return dict(self.state)

    def stop(self, grace=4.0):
        """Fecha o jogo aberto pelo PyRetro. O tempo jogado e o envio dos saves seguem o caminho normal
        do fim de sessão (`_poll`). Sem jogo aberto, devolve o estado atual sem erro."""
        with self.lock:
            process = self.process
            if process is None or self._poll()['status'] != 'running':
                return dict(self.state)
            self.stopping = True
            app = self.app
            # O lock fica solto durante a espera: o status da tela continua respondendo.
        ended = terminate_tree(process, app, grace)
        with self.lock:
            state = self._poll()
            if state['status'] == 'running' or not ended:
                self.stopping = False
                state['stopError'] = 'o emulador não respondeu ao pedido para fechar'
            return state

    def _watch(self, process):
        while True:
            time.sleep(.25)
            with self.lock:
                if self.process is not process:
                    return
                self._poll()
