#!/usr/bin/env python3
"""Perfil Xbox do notebook; simula por padrão, aplica com cópia anterior e apps fechados.

Somente configurações de entrada/hotkeys: nunca acessa ROMs, memory cards ou estados.
"""
import argparse
from datetime import datetime
from pathlib import Path
import re
import shutil
import subprocess
import json
import fcntl


def edit(text, section, values, append=False):
    """Altera apenas chaves solicitadas; lista significa bindings INI repetidos."""
    lines = text.splitlines(keepends=True)
    start = next((i + 1 for i, line in enumerate(lines) if line.strip().lstrip('\ufeff') == '[' + section + ']'), None) if section else 0
    if start is None:
        if lines and not lines[-1].endswith('\n'):
            lines[-1] += '\n'
        if lines and lines[-1].strip():
            lines += ['\n']
        lines += ['[' + section + ']\n']; start = len(lines)
    end = next((i for i in range(start, len(lines)) if lines[i].lstrip().startswith('[')), len(lines))
    block = lines[start:end]
    for key, value in values.items():
        old = [line.split('=', 1)[1].strip() for line in block if '=' in line and line.split('=', 1)[0].strip() == key]
        new = value if isinstance(value, list) else [value]
        if append:
            new = old + [v for v in new if v not in old]
        if old == new:
            continue  # já igual: não reordena nem reformata (simulação repetida = sem mudança)
        positions = [i for i, line in enumerate(block) if '=' in line and line.split('=', 1)[0].strip() == key]
        if len(positions) == 1 and len(new) == 1:
            block[positions[0]] = key + ' = ' + new[0] + '\n'
            continue
        block = [line for line in block if not ('=' in line and line.split('=', 1)[0].strip() == key)]
        while block and not block[-1].strip():
            block.pop()
        block += [key + ' = ' + v + '\n' for v in new]
    if section and end < len(lines):
        while block and not block[-1].strip():
            block.pop()
        block.append('\n')
    return ''.join(lines[:start] + block + lines[end:])


REGISTRY = Path(__file__).resolve().parent.parent / 'assets/controllers/controllers.json'


def load_registry(path=REGISTRY):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def pick_controller(registry, controller_id=None):
    wanted = controller_id or registry['primary']
    for entry in registry['controllers']:
        if entry['id'] == wanted:
            return entry
    raise SystemExit('Controle desconhecido: ' + wanted + '. Opções: ' + ', '.join(c['id'] for c in registry['controllers']))


def probe_pads(timeout=60):
    """Controles como o SDL do sandbox do Azahar os vê (ver tools/sdl_probe.py). Sem o Azahar (saiu em 07/12/2026) o
    flatpak falha e a lista vem vazia: --auto preserva tudo e --learn/--detect pedem o controle de novo."""
    probe = Path(__file__).with_name('sdl_probe.py')
    result = subprocess.run(['flatpak', 'run', '--filesystem=' + str(probe.parent) + ':ro', '--command=python3',
                             'org.azahar_emu.Azahar', str(probe)], capture_output=True, text=True, timeout=timeout)
    return [json.loads(line) for line in result.stdout.splitlines() if line.startswith('{')]


def choose_pad(pads, controller):
    """Controle do SDL que corresponde ao perfil: pelo nome medido ou, sem medida, o primeiro Xbox."""
    usable = [pad for pad in pads if pad['controller']]
    if controller.get('sdl_name'):
        usable = [pad for pad in usable if pad['name'] == controller['sdl_name']]
    else:
        usable = [pad for pad in usable if 'xbox' in pad['name'].lower()]
    guid = usable[0]['guid'] if usable else ''
    return guid if len(guid) == 32 else None


EMULATORS=('retroarch','pcsx2-qt','duckstation-qt','PPSSPPSDL')


def connected_profile(registry,pads):
    """Só um controle físico e medido; GUID e nome devem concordar com o registro."""
    usable=[p for p in pads if p.get('controller')]
    if len(usable)!=1:return None
    pad=usable[0]
    matches=[c for c in registry['controllers'] if c.get('guid') and c.get('guid')==pad.get('guid') and c.get('sdl_name')==pad.get('name')]
    return matches[0] if len(matches)==1 else None


# Só bindings dependentes do modelo; não reaplica vídeo, cores ou preferências gerais. O Dolphin saiu em 06/12/2026 e o Azahar
# (o único que dependia do modelo) em 07/12/2026: hoje o modo automático não tem arquivo a trocar.
AUTO_FILES=set()


def auto_profile(home,registry,pads,apply=False,running=None):
    home=Path(home);controller=connected_profile(registry,pads)
    if controller is None:return {'state':'preservado','reason':'nenhum controle único e medido'}
    running=running or (lambda:any(subprocess.run(['pgrep','-x',name],capture_output=True).returncode==0 for name in EMULATORS))
    lock=home/'.local/state/pyretro/controller.lock';lock.parent.mkdir(parents=True,exist_ok=True)
    with lock.open('a') as handle:
        fcntl.flock(handle,fcntl.LOCK_EX)
        if running():return {'state':'preservado','reason':'emulador em execução'}
        changes={p:text for p,text in planned(home,controller,model_only=True).items() if p.name in AUTO_FILES and p.read_text(encoding='utf-8')!=text}
        originals={p:p.read_text(encoding='utf-8') for p in changes}
        if running():return {'state':'preservado','reason':'emulador em execução'}
        backup=home/'.local/state/pyretro/controller-backups'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        for i,(path,text) in enumerate(changes.items()):
            if apply:
                if path.read_text(encoding='utf-8')!=originals[path]:raise ValueError('configuração mudou durante a análise')
                backup.mkdir(parents=True,exist_ok=True);shutil.copy2(path,backup/f'{i}-{path.name}')
                temporary=path.with_name(path.name+'.pyretro-new');temporary.write_text(text,encoding='utf-8');temporary.replace(path)
        return {'state':'aplicado' if apply else 'simulado','controller':controller['id'],'changed':len(changes)}


def learn(registry, controller_id, pads, today):
    """Grava no registro o nome SDL e o GUID do único controle conectado."""
    entry = pick_controller(registry, controller_id)
    usable = [pad for pad in pads if pad['controller']]
    if len(usable) != 1:
        raise SystemExit(f'Conecte somente o {entry["label"]} (o SDL vê {len(usable)} controles) e rode de novo.')
    entry.update(sdl_name=usable[0]['name'], guid=usable[0]['guid'], measured=today)
    return entry




# RetroArch (driver udev) numera os botões pela ordem dos códigos evdev presentes, então o índice
# depende do driver do kernel. xpad/Xbox: A B X Y LB RB Back Start = 0..7. hid-playstation (DS4 e
# controles em modo PS4, como o GameSir Nova 2 Lite): X/Y trocados (BTN_WEST=3, BTN_NORTH=2),
# LT/RT digitais em 6/7 e Back/Start em 8/9. Com os índices do Xbox num DS4, LT virava o "Back"
# dos atalhos e LT+RB carregava o estado no meio do jogo (achado em 07/11/2026).
RA_BUTTONS = {
    'xpad': dict(A='0', B='1', X='2', Y='3', LB='4', RB='5', Back='6', Start='7'),
    'ds4': dict(A='0', B='1', X='3', Y='2', LB='4', RB='5', Back='8', Start='9'),
}


def retroarch_hotkeys(controller):
    index = RA_BUTTONS[(controller or {}).get('retroarch', 'xpad')]
    values = {'input_enable_hotkey_btn': index['Back'], 'input_save_state_btn': index['LB'],
              'input_load_state_btn': index['RB'], 'input_state_slot_increase_btn': 'h0up',
              'input_state_slot_decrease_btn': 'h0down', 'input_exit_emulator_btn': index['Start'],
              'input_menu_toggle_btn': index['Y'], 'input_pause_toggle_btn': index['B'],
              'input_screenshot_btn': index['X'], 'input_toggle_fast_forward_btn': 'h0right',
              'input_rewind_btn': 'nul', 'input_toggle_slowmotion_btn': 'nul'}
    return {k: '"' + v + '"' for k, v in values.items()}


PAD = dict(Up='DPadUp', Down='DPadDown', Left='DPadLeft', Right='DPadRight',
           Cross='A', Circle='B', Square='X', Triangle='Y', Select='Back', Start='Start',
           L1='LeftShoulder', R1='RightShoulder', L2='+LeftTrigger', R2='+RightTrigger',
           L3='LeftStick', R3='RightStick', LUp='-LeftY', LDown='+LeftY',
           LLeft='-LeftX', LRight='+LeftX', RUp='-RightY', RDown='+RightY',
           RLeft='-RightX', RRight='+RightX')


def planned(home, controller=None,model_only=False):
    out = {}
    def change(path, section, values, append=False):
        path = path.resolve()
        text = out.get(path, path.read_text(encoding='utf-8') if path.is_file() else '')
        out[path] = edit(text, section, values, append)
    pcsx = home / '.var/app/net.pcsx2.PCSX2/config/PCSX2/inis/PCSX2.ini'
    duck = home / '.local/share/duckstation/settings.ini'
    for path, section in ((pcsx, 'Pad1'), (duck, 'Controller1')):
        if not path.is_file():
            continue
        change(path, 'InputSources', {'SDL': 'true'})
        buttons = {'A': 'FaceSouth', 'B': 'FaceEast', 'X': 'FaceWest', 'Y': 'FaceNorth'} if path == pcsx else {}
        change(path, section, {key: 'SDL-0/' + buttons.get(value, value) for key, value in PAD.items()}, True)
        if path == duck:
            change(path, section, {'Type': 'AnalogController'})
        change(path, section, {'LargeMotor': 'SDL-0/LargeMotor', 'SmallMotor': 'SDL-0/SmallMotor'})
        names = dict(save='SaveStateToSlot', load='LoadStateFromSlot', next='NextSaveStateSlot', previous='PreviousSaveStateSlot', exit='ShutdownVM', speed='ToggleTurbo') if path == pcsx else dict(save='SaveSelectedSaveState', load='LoadSelectedSaveState', next='SelectNextSaveStateSlot', previous='SelectPreviousSaveStateSlot', exit='PowerOff', speed='ToggleFastForward')
        bindings = {names['save']: 'LeftShoulder', names['load']: 'RightShoulder',
                    names['next']: 'DPadUp', names['previous']: 'DPadDown',
                    names['exit']: 'Start', names['speed']: 'DPadRight',
                    'TogglePause': 'B', 'OpenPauseMenu': 'Y', 'Screenshot': 'X'}
        change(path, 'Hotkeys', {key: 'SDL-0/Back & SDL-0/' + buttons.get(value, value) for key, value in bindings.items()}, True)
    ra = home / '.var/app/org.libretro.RetroArch/config/retroarch/retroarch.cfg'
    if ra.is_file():
        change(ra, '', retroarch_hotkeys(controller or pick_controller(load_registry())))
    psp = home / '.var/app/org.ppsspp.PPSSPP/config/ppsspp/PSP/SYSTEM/controls.ini'
    if psp.is_file():
        controls = {'Save State': '194', 'Load State': '195', 'Next Slot': '19',
                    'Previous Slot': '20', 'Pause': '188', 'Pause (no menu)': '190',
                    'Screenshot': '191', 'SpeedToggle': '22', 'Exit App': '197'}
        text = psp.read_text(encoding='utf-8')
        values = {}
        for key, value in controls.items():
            match = re.search(r'^' + re.escape(key) + r'\s*=\s*(.*)$', text, re.M)
            old = match[1].split(',') if match else []
            combo = '10-196:10-' + value
            values[key] = ','.join(old + ([combo] if combo not in old else []))
        change(psp, 'ControlMapping', values)
    nds = home / '.var/app/org.libretro.RetroArch/config/retroarch/config/melonDS/NDS.opt'
    if nds.is_file():
        # Mouse faz a caneta (cursor desenhado pelo core, clique esquerdo toca); RT troca as
        # telas (Toggle); Hybrid Top = tela de cima grande + a outra menor (as duas cabem).
        change(nds, '', {'melonds_touch_mode': '"Mouse"', 'melonds_swapscreen_mode': '"Toggle"',
                         'melonds_screen_layout': '"Hybrid Top"'})
        # Escala inteira global deixava o DS em 2x (512x768) numa tela 1080p.
        change(nds.with_suffix('.cfg'), '', {'video_scale_integer': '"false"'})
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--auto', action='store_true', help='seleciona só o controle único medido, sem alterar configurações com emulador em execução')
    parser.add_argument('--controller', help='id do controle no registro (padrão: o principal do registro)')
    parser.add_argument('--learn', metavar='ID', help='mede o controle conectado e grava no registro')
    parser.add_argument('--detect', action='store_true', help='lista os controles que o SDL vê e o que já está medido')
    args = parser.parse_args()
    registry = load_registry()
    if args.auto:
        try:
            result=auto_profile(Path.home(),registry,probe_pads(timeout=8),apply=args.apply)
        except (OSError,ValueError,subprocess.SubprocessError) as error:
            result={'state':'preservado','reason':str(error)}
        print(json.dumps(result,ensure_ascii=False));return
    if args.detect or args.learn:
        pads = probe_pads()
        if args.detect:
            known = {c['sdl_name']: c['id'] for c in registry['controllers'] if c.get('sdl_name')}
            for pad in pads:
                print(f"{pad['index']}: {pad['name']} guid={pad['guid']} -> {known.get(pad['name'], 'não medido')}")
            return
        entry = learn(registry, args.learn, pads, datetime.now().strftime('%Y-%m-%d'))
        REGISTRY.write_text(json.dumps(registry, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        print(f"Medido: {entry['label']} = {entry['sdl_name']} ({entry['guid']})")
        return
    for name in EMULATORS:
        if subprocess.run(['pgrep', '-x', name], capture_output=True).returncode == 0:
            raise SystemExit('Feche o emulador antes de configurar: ' + name)
    changes = planned(Path.home(), pick_controller(registry, args.controller))
    backup = Path(__file__).resolve().parent.parent / 'auditoria' / ('controle-xbox-' + datetime.now().strftime('%Y%m%d-%H%M%S'))
    for index, (path, text) in enumerate(changes.items()):
        old = path.read_text(encoding='utf-8') if path.is_file() else ''
        if old == text:
            continue
        print(path)
        if args.apply:
            backup.mkdir(parents=True, exist_ok=True)
            if path.is_file():
                shutil.copy2(path, backup / (str(index) + '-' + path.name))
            if (path.read_text(encoding='utf-8') if path.is_file() else '') != old:
                raise SystemExit('Arquivo mudou; aplicação interrompida: ' + str(path))
            path.write_text(text, encoding='utf-8')
    print('Aplicado. Cópias anteriores em ' + str(backup) if args.apply else 'Simulação. Use --apply.')


if __name__ == '__main__':
    main()
