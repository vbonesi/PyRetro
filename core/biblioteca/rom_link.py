"""Ligação entre ROM e Biblioteca: plataforma → código, índice por nome de ROM, títulos de Arcade e o card de cada ROM.

Saiu de core/library.py (4.2 da auditoria de 10/12/2026), que continua reexportando estes nomes."""
from __future__ import annotations

from core import covers as covers_mod
from core import plataformas as plataformas_mod
from core.biblioteca.registro import _blank_game, _unique_game_id


# Mapeia plataforma (texto livre gravado em library.json - planilha ou
# fonte de loja) pro código de sistema ROM equivalente, só quando dá
# pra afirmar isso com segurança - cobre os rótulos que
# core/heavy_roms.py e o config.toml usam pra cada sistema (ver
# `capas`/`nome` em [systems]/[heavy_systems], é o texto que
# `get_or_create_for_rom` grava em registro novo) mais os que já
# apareceram de verdade na planilha do usuário (SNES, "Game Boy
# Advanced" com "d" a mais, etc). Achado 27/08: cruzar ROM<->Biblioteca
# só por nome (sem checar isso) misturava jogos DIFERENTES que só têm
# o nome igual - "Celeste" comprado no Xbox e um "Celeste.gba" (quase
# certamente ROM-hack/demake amador) viraram um registro só, ou
# "Chrono Trigger"/"Final Fantasy VII"/"IX" catalogados como "Steam" na
# planilha "roubavam" o card da ROM de SNES/PS1 mesmo o usuário
# querendo ver os dois separados (pedido explícito do usuário: "por
# isso deve se separar jogo/plataforma"). Texto de plataforma que não
# aparece aqui simplesmente nunca cruza com ROM nenhuma - fica sempre
# separado, o oposto do fuzzy match (aqui o erro seguro é NÃO unir).
PLATAFORMA_ROM_CODES = plataformas_mod.TEXTO_CODIGO  # a tabela mora em core/plataformas.py (4.5)


def rom_code_for_plataforma(plataforma: str) -> str | None:
    return plataformas_mod.codigo(plataforma)


def index_by_rom_name(library: dict) -> dict:
    """{covers_mod.normalize(nome): [registros]} - TODOS os jogos com
    esse nome, não só um: pode haver mais de um jogo DIFERENTE com o
    mesmo nome em plataformas diferentes de verdade (ver
    PLATAFORMA_ROM_CODES acima) - quem usa filtra pelo código certo via
    find_for_rom, nunca assume que nome igual = mesmo jogo sozinho."""
    # Mesma prioridade de merge_owned: nome vigente antes de apelido.
    by_norm = {}
    for g in library["games"]:
        by_norm.setdefault(covers_mod.normalize(g["nome"]), []).append(g)
    for g in library["games"]:
        for apelido in g.get("nomes_alt", []):
            chave = covers_mod.normalize(apelido)
            if chave not in by_norm:
                by_norm[chave] = [g]
    return by_norm


_ARCADE_TITLES = {'stamp': None, 'data': {}}
_ARCADE_DIR = {'stamp': None, 'folder': None}


def _arcade_dat_dir():
    """Pasta dos DATs do FBNeo. O config.toml só é reinterpretado quando muda: eram centenas de leituras
    por montagem do catálogo (uma por ROM de arcade)."""
    import retrosync
    from core import arcade
    path = retrosync.CONFIG_PATH
    stamp = (str(path), path.stat().st_mtime_ns)
    if _ARCADE_DIR['stamp'] != stamp:
        _ARCADE_DIR.update(folder=arcade.dat_dir(retrosync.load_config()), stamp=stamp)
    return _ARCADE_DIR['folder']


def _arcade_titles() -> dict:
    """{código do set (minúsculo): [títulos completos]} só do que já está em disco (tabela do libretro
    em cache e DAT do FBNeo): nunca acessa a rede nem derruba quem chama. Memoizado pela data dos
    arquivos, porque `find_for_rom` roda para cada jogo de uma listagem."""
    try:
        from core import arcade
        folder = _arcade_dat_dir()
        libretro = covers_mod.TREE_CACHE_DIR / (covers_mod.ROMNAME_DATS['ARCADE'][1] + '.dat')
        files = [libretro, *(p for g in arcade.DAT_GLOBS for p in sorted(folder.glob(g)))]
        stamp = tuple((str(f), f.stat().st_mtime_ns) for f in files if f.is_file())
    except (Exception, SystemExit):  # sem config (testes) ou pasta ausente: só o nome do arquivo vale
        return {}
    if _ARCADE_TITLES['stamp'] != stamp:
        data = {}
        try:
            for short, name in covers_mod.load_romname_dat('', covers_mod.ROMNAME_DATS['ARCADE'][1]).items():
                data.setdefault(short, []).append(covers_mod._clean_dat_name(name))
        except Exception:  # sem a tabela em cache; o DAT do FBNeo abaixo ainda vale
            pass
        for short, name in arcade.load_titles(folder).items():
            data.setdefault(short.lower(), []).append(name)
        _ARCADE_TITLES.update(stamp=stamp, data=data)
    return _ARCADE_TITLES['data']


def rom_name_keys(nome: str, code: str) -> list:
    """Chaves normalizadas pelas quais uma ROM pode ser reconhecida na Biblioteca. Normalmente só o nome;
    no Arcade o arquivo é o código do set (`kof97`) e o jogo é o título completo, que o DAT traz com o
    código de revisão entre parênteses ("... '97 (NGM-2320)") - esse sufixo não faz parte do nome."""
    keys = [covers_mod.normalize(nome)]
    if code == 'ARCADE':
        for title in _arcade_titles().get(nome.lower(), []):
            keys += [covers_mod.normalize(title), covers_mod.normalize(title, loose=True)]
    return list(dict.fromkeys(k for k in keys if k))


def records_for_rom(rom_index: dict, nome: str, code: str) -> list:
    """Todos os registros que representam a MESMA ROM (ver find_for_rom), sem repetir."""
    out = []
    for key in rom_name_keys(nome, code):
        for g in rom_index.get(key, []):
            if rom_code_for_plataforma(g["plataforma"]) == code and g not in out:
                out.append(g)
    return out


def find_for_rom(rom_index: dict, nome: str, code: str) -> dict | None:
    """Acha, dentro de um índice já construído por index_by_rom_name,
    o registro que representa a MESMA ROM: nome normalizado igual E
    plataforma gravada mapeando pro mesmo `code` (via
    rom_code_for_plataforma) - nunca só nome (ver PLATAFORMA_ROM_CODES).
    No Arcade, o código do set também vale pelo título completo do DAT
    (ver rom_name_keys). Sem bater nenhum, devolve None."""
    found = records_for_rom(rom_index, nome, code)
    return found[0] if found else None


def rom_tracking_info(rom_index: dict, nome: str, code: str) -> dict | None:
    """Campos de acompanhamento de uma ROM (leve ou pesada) pra mostrar
    na tela - só leitura, a escrita é via /api/library/track. Extraído
    (11/09) porque gui/server.py tinha essa MESMA lógica copiada em dois
    lugares (leve e pesada) e uma delas nunca ganhou "tempo"/
    "observacoes" quando os outros campos foram adicionados - o popup de
    comentário e o "✎ Editar dados do jogo" de ROM sempre apareciam
    vazios mesmo pra jogo com tempo/comentário já salvo (achado pelo
    usuário: "os jogos de roms leves estão sem tempo e comentario, pelo
    menos no lapiszinho"). Um lugar só agora evita a mesma dessincronia
    de novo."""
    g = find_for_rom(rom_index, nome, code)
    if not g:
        return None
    return {"iniciado": g["iniciado"], "finalizado": g["finalizado"],
            "platinado": g["platinado"], "nota": g["nota"], "genero": g.get("genero"),
            "tempo": g.get("tempo"), "observacoes": g.get("observacoes"), "sinopse": g.get("sinopse"),
            # S3: o filtro único e `consoles` leem estes campos também nas linhas de ROM (DS, PS2, PSP…).
            **{k:g[k] for k in ('quem','port','favorite','_play_sessions','onde_roda','jogar','fontes','edicoes','tipo_card','joguei_em','plataforma') if k in g}}


def get_or_create_for_rom(library: dict, nome: str, code: str, plataforma: str, fonte: str) -> dict:
    """Acha (via find_for_rom - nome E plataforma compatível com
    `code`) ou cria um registro pra ROM leve/pesada. `plataforma` aqui
    é o rótulo que vai ser GRAVADO num registro novo (mesmo texto que
    `capas`/`nome` do sistema em config.toml, já coberto por
    PLATAFORMA_ROM_CODES, então um registro criado agora casa
    corretamente com uma edição futura na mesma ROM). Sempre garante
    `fonte` na lista de fontes do registro (novo ou já existente).
    Usado pelo tracking universal (iniciado/finalizado/platinado/nota)
    em ROM leve/pesada: a primeira edição feita na tela "cria" o
    registro sozinha, sem precisar de import de planilha nem de fonte
    de loja - por isso `fonte` aqui é sempre "rom:<CODIGO>", nunca uma
    loja de verdade. Diferente do antigo get_or_create_by_name (27/08):
    esse cruzava só por nome, misturando jogo diferente com nome igual
    em plataforma diferente - ver PLATAFORMA_ROM_CODES."""
    game = find_for_rom(index_by_rom_name(library), nome, code)
    if game is None:
        game = _blank_game(nome, plataforma, _unique_game_id(library, nome, plataforma))
        library["games"].append(game)
    if fonte not in game["fontes"]:
        game["fontes"].append(fonte)
    return game


class AmbiguousROM(ValueError):
    pass


def add_mobile_rom(library, cfg, body):
    """Cadastro explícito, sem exigir arquivo e sem editar progresso existente."""
    if not isinstance(body, dict) or set(body) != {'nome', 'code'}:
        raise ValueError('envie somente nome e code')
    nome, code = body['nome'], body['code']
    if (not isinstance(nome, str) or not nome.strip() or len(nome) > 240 or
            any(ord(c) < 32 or ord(c) == 127 or c in '/\\' for c in nome) or
            nome.strip() in ('.', '..') or not covers_mod.normalize(nome)):
        raise ValueError('nome de jogo inválido; envie título sem caminho')
    if not isinstance(code, str):
        raise ValueError('code inválido')
    info = {**cfg.get('systems', {}), **cfg.get('heavy_systems', {})}.get(code)
    if not info:
        raise ValueError('sistema não configurado')
    plataforma = info.get('nome') or info.get('capas') or code
    if rom_code_for_plataforma(plataforma) != code:
        raise ValueError('sistema sem plataforma de Biblioteca compatível')
    nome = nome.strip()
    candidates = [g for g in library['games'] if rom_code_for_plataforma(g['plataforma']) == code]
    keys = rom_name_keys(nome, code)
    matched = [g for g in candidates if covers_mod.normalize(g['nome']) in keys]
    if not matched:
        matched = [g for g in candidates if any(covers_mod.normalize(n) in keys for n in g.get('nomes_alt', []))]
    if len(matched) > 1:
        raise AmbiguousROM('mais de um cadastro compatível; resolva a duplicidade na Biblioteca')
    source = 'rom:' + code
    if matched:
        game = matched[0]
        if source not in game['fontes']: game['fontes'].append(source)
        return game, False
    return get_or_create_for_rom(library, nome, code, plataforma, source), True
