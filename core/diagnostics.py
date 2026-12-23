"""Relatório compartilhável por lista permitida; não inclui logs nem inventário.

Verifica presença de diretórios e executáveis e recebe contagens da nuvem (ensaio e pendências). Do
relatório não saem nomes, caminhos nem conteúdo; não consulta rede nem executa os programas encontrados.
"""
import shutil
import sys
import time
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


def protecao(ensaio, pendencias, now=time.time):
    """Idade do último ensaio de restauração e o que está parado há mais de 24 h, com os avisos.

    `ensaio`: registro de `core.ensaio.ultimo` (None = nunca passou). `pendencias`: {'biblioteca': n, 'saves': n}
    de `cloud_sync.pendencias`, ou None se não deu para conferir."""
    avisos = []
    idade = None
    if ensaio:
        idade = max(0, int((now() - ensaio['ok_at']) // 86400))
        if now() - ensaio['ok_at'] > 30 * 86400:
            avisos.append(f'O último ensaio de restauração passou há {idade} dias (mais de 30). '
                          'Rode: python3 retrosync.py ensaio-restauracao --apply')
    else:
        avisos.append('Nenhum ensaio de restauração passou ainda. '
                      'Rode: python3 retrosync.py ensaio-restauracao --apply')
    if pendencias is None:
        avisos.append('Não foi possível conferir o que falta enviar para a nuvem.')
    else:
        if pendencias['biblioteca']:
            avisos.append(f'Mudanças da Biblioteca sem envio há mais de 24 h: {pendencias["biblioteca"]}.')
        if pendencias['saves']:
            avisos.append(f'Saves ou estados sem sincronizar há mais de 24 h: {pendencias["saves"]}. '
                          'Sincronize e resolva os conflitos.')
    return {'drill_age_days': idade, 'pending': pendencias, 'warnings': avisos}


def report(cfg, play_state=None, which=shutil.which, cloud=None, protection=None):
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
            'protection': protection,
            'limits': ['Presença não comprova permissão de escrita, login, conexão ou funcionamento.',
                       'Rede, Android, controle e consoles não foram testados por este relatório.'],
            'privacy': 'Sem caminhos, nomes de jogos, contas, endereços de rede, tokens ou logs.'}
