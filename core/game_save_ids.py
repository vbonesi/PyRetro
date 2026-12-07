"""Identidade de saves por jogo (PSP), somente pelo DAT já em cache. O 3DS saiu em 07/12/2026, com o Azahar."""
import re
import unicodedata
from core import covers, library, save_paths, serials


def exact_name(value):
    return ' '.join(unicodedata.normalize('NFKC', value).casefold().split())


def mapping(cfg, game, index=None):
    code = library.rom_code_for_plataforma(game['plataforma'])
    out = {'schema': 1, 'id': game['id'], 'code': code, 'status': 'unknown',
           'titleIds': [], 'candidates': [], 'filters': [], 'extdataStatus': 'not-applicable'}
    names = [game['nome'], *game.get('nomes_alt', [])]
    if code == 'PSP':
        data = (serials.cached_index() if index is None else index).get('PSP', {})
        keys = {exact_name(n) for n in names}; norms = {covers.normalize(n) for n in names}
        exact, near = {}, {}
        for raw, title in data.items() if isinstance(data, dict) else []:
            if not isinstance(title, str) or not isinstance(raw, str) or not re.fullmatch(r'[A-Z]{4}-?\d{5}', raw): continue
            ident = raw.replace('-', '')
            record = {'titleId': ident, 'name': title, 'source': 'redump-psp'}
            if exact_name(title) in keys: exact[ident] = record
            elif covers.normalize(title) in norms: near[ident] = record
        out['candidates'] = sorted((exact or near).values(), key=lambda c: c['titleId'])
        if len(exact) == 1: out['titleIds'] = list(exact)
        out['source'] = serials.DAT_URLS['PSP']
    else:
        out['status'] = 'unsupported'
        return out
    out['status'] = 'identified' if out['titleIds'] else 'needs-choice' if out['candidates'] else 'unknown'
    for ident in out['titleIds']:
        out['filters'].extend({'group': group, 'kind': 'psp-serial', 'titleId': ident}
                              for group in ('psp-saves', 'psp-states'))
    return out


def matches(group, path, title_id):
    """Filtro após identificação/escolha explícita. Nunca seleciona extdata por chute."""
    if not save_paths.accepted(group, path) or not isinstance(title_id, str): return False
    if group in ('psp-saves', 'psp-states'):
        return bool(re.fullmatch(r'[A-Z]{4}\d{5}', title_id) and path[:9].upper() == title_id)
    return False
