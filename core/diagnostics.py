"""Relatório compartilhável por lista permitida; não inclui logs nem inventário.

Só verifica presença de diretórios e executáveis. Não lê biblioteca, credenciais,
ROMs ou saves, não consulta rede nem executa os programas encontrados.
"""
import shutil
import sys
from pathlib import Path

ROOTS = {
    'roms_root': ('roms', 'Confira a pasta de ROMs nas configurações do PC.'),
    'saves_root': ('saves', 'Confira a pasta de saves nas configurações do PC.'),
    'states_root': ('states', 'Confira a pasta de estados nas configurações do PC.'),
    'backups_root': ('backups', 'Confira a pasta de backups antes de restaurar saves.'),
}


def nuvem(cfg, last_library=None, last_saves=None):
    """O que a nuvem não conseguiu ler (revisão da rodada 1, #3 e #4). Antes só ia para o log.

    - `journal`: última rotina da Biblioteca. `unreadable` = segmentos do diário de outro aparelho que não deram
      para ler; enquanto houver, aquele aparelho para de ser recebido (o recibo não avança).
    - `saves`: última prévia ou sincronização de saves. `unreadable` = manifestos de aparelhos que existem na
      nuvem e não deram para ler; com eles, baixar e esquecer ficam bloqueados.
    Só nome do aparelho, grupo e nome do segmento: sem caminho local nem mensagem de erro."""
    last_library, last_saves = last_library or {}, last_saves or {}
    segmentos = []
    for path in last_library.get('unreadable') or []:
        partes = str(path).split('/')
        if len(partes) >= 3:
            segmentos.append({'device': partes[1], 'segment': partes[-1]})
    return {
        'enabled': bool((cfg.get('cloud') or {}).get('remote')),
        'journal': {'checked_at': last_library.get('at'), 'ok': last_library.get('ok'), 'unreadable': segmentos},
        'saves': {'checked_at': last_saves.get('at'),
                  'unreadable': [{'group': i['group'], 'device': i['device']} for i in last_saves.get('unreadable') or []]},
    }


def report(cfg, play_state=None, which=shutil.which, cloud=None):
    checks = []
    for key, (label, action) in ROOTS.items():
        value = cfg.get('pc', {}).get(key)
        try:
            present = isinstance(value, str) and bool(value) and Path(value).expanduser().is_dir()
            status = 'present' if present else 'missing'
        except (OSError, ValueError, RuntimeError):
            status = 'unavailable'
        checks.append({'id': label, 'status': status, 'action': '' if status == 'present' else action})
    for binary, action in [('rclone', 'Instale o rclone para acessar ROMs que estão somente na nuvem.'),
                           ('bonisarch-emulator', 'Instale o lançador do setup para abrir jogos no PC.'),
                           ('7z', 'Instale o p7zip (comando 7z) para abrir arquivos compactados em Organizar e Texturas.')]:
        present = bool(which(binary))
        checks.append({'id': binary, 'status': 'present' if present else 'missing',
                       'action': '' if present else action})
    state = play_state if play_state in ('idle', 'running', 'starting', 'error') else 'unknown'
    return {'schema': 1, 'application': 'PyRetro', 'python': f'{sys.version_info.major}.{sys.version_info.minor}',
            'play_state': state, 'checks': checks, 'cloud': cloud if cloud is not None else nuvem(cfg),
            'limits': ['Presença não comprova permissão de escrita, login, conexão ou funcionamento.',
                       'Rede, Android, controle e consoles não foram testados por este relatório.'],
            'privacy': 'Sem caminhos, nomes de jogos, contas, endereços de rede, tokens ou logs.'}
