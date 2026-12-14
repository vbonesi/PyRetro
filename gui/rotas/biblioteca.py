"""Rotas de biblioteca (antes na cadeia de `if` de gui/server.py). A trava de cada rota está no decorador."""
from __future__ import annotations

from pathlib import Path
import copy
import logging
import subprocess
import unicodedata
import urllib.request

from core import cloud_covers
from core import covers as covers_mod
from core import desktop_env as desktop_env_mod
from core import filtro as filtro_mod
from core import heavy_roms as heavy_mod
from core import library as library_mod
from core import recent as recent_mod
from core import recomp as recomp_mod
from core import sortear as sortear_mod
from core import tv as tv_mod

from rotas import rota, srv


@rota("POST", "/api/library/decompor", travas=("biblioteca",))
def library_decompor(h, parts, query):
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
    body = h._read_json_body()
    game_id = body.get("id")
    nomes = [n.strip() for n in (body.get("nomes") or []) if n and n.strip()]
    if not nomes:
        return h._json({"error": "informe ao menos um jogo"}, 400)

    cfg = srv.load_config()
    library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
    library = library_mod.load_library(library_path)
    original = next((g for g in library["games"] if g["id"] == game_id), None)
    if not original:
        return h._json({"error": "jogo desconhecido"}, 404)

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
    return h._json({"ok": True, "criados": criados,
                       "reaproveitados": len(resultantes) - criados,
                       "vinculo_em": principal["nome"],
                       "apelidos": principal.get("nomes_alt", [])})


@rota("POST", "/api/recomp/jogar")
def recomp_jogar(h, parts, query):
    # RL3 (08/12/2026): abre o port instalado (`--play <id>`) ou, sem id, o próprio RecompLauncher para instalar.
    # A ROM o modo TV garante antes (baixa do Drive como no Jogar); o RecompLauncher a acha nas pastas dele.
    body = h._read_json_body()
    dados = recomp_mod.carregar()
    port_id = None
    if body.get("id") is not None:
        cfg = srv.load_config()
        lib = library_mod.load_library(Path(cfg["pc"]["library_root"]).expanduser() / "library.json")
        item = recomp_mod.anotar([{"id": body.get("id")}], lib, dados)[0].get("recomp")
        if not item or not item.get("instalado"):
            return h._json({"error": "port não instalado no RecompLauncher"}, 400)
        port_id = item["id"]
    try:
        command = recomp_mod.comando(port_id, dados)
    except ValueError as e:
        return h._json({"error": h._msg(e, "atualizar a Biblioteca")}, 400)
    subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     close_fds=True, start_new_session=True, env=desktop_env_mod.session_env())
    return h._json({"ok": True, "port": port_id})


@rota("POST", "/api/recomp/marcar", travas=("biblioteca",))
def recomp_marcar(h, parts, query):
    # RL2: confirmar liga `port` e grava `port_recomp` (vai ao celular pelo diário); desfazer tira os dois.
    body = h._read_json_body()
    cfg = srv.load_config()
    library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
    library = library_mod.load_library(library_path)
    try:
        mudou = recomp_mod.marcar(library, body.get("cartoes"), bool(body.get("ligar")))
    except ValueError as e:
        return h._json({"error": h._msg(e, "atualizar a Biblioteca")}, 400)
    if mudou:
        library_mod.save_library(library_path, library)
    return h._json({"ok": True, "mudou": mudou})


@rota("POST", "/api/library/edit", travas=("biblioteca",))
def library_edit(h, parts, query):
    # Edição de VÁRIOS campos de uma vez (popup "✎ Editar" da
    # Biblioteca) - o /update irmão grava um campo por vez, que
    # é o certo pra edição inline do card, mas ruim pra um
    # formulário inteiro (uma requisição por campo, e um erro no
    # meio deixaria metade salva). Aqui é tudo-ou-nada: valida
    # todos antes de gravar qualquer coisa.
    body = h._read_json_body()
    game_id, campos = body.get("id"), body.get("campos") or {}
    cfg = srv.load_config()
    library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
    library = library_mod.load_library(library_path)
    if not any(g["id"] == game_id for g in library["games"]):
        return h._json({"error": "jogo desconhecido"}, 404)

    # O cliente offline envia o valor que viu antes de editar. A comparação
    # ocorre dentro da mesma transação/lock da escrita, inclusive no retry.
    expected = body.get('expected')
    if expected is not None:
        # Progresso é booleano; a nota (0-11) pode ser número ou vazia (None).
        def comparavel(c, v):
            return type(v) is bool if c in ('iniciado','finalizado','platinado') else c == 'nota' and (v is None or (type(v) in (int, float)))
        if not isinstance(expected, dict) or not isinstance(campos, dict) or set(expected) != set(campos) or not all(comparavel(c, v) for c,v in expected.items()):
            return h._json({'error':'comparação de progresso inválida'}, 400)
        current = next(g for g in library['games'] if g['id'] == game_id)
        atual = lambda c: current.get(c) if c == 'nota' else current.get(c, False)
        if any(atual(c) != old and atual(c) != campos[c] for c,old in expected.items()):
            return h._json({'error':'progresso mudou no notebook; alteração do celular preservada para conferir'}, 409)

    desconhecidos = [c for c in campos if c not in library_mod.EDITABLE_FIELDS]
    if desconhecidos:
        return h._json({"error": f"campo(s) não editável(is): {', '.join(desconhecidos)}"}, 400)

    # Valida numa cópia primeiro - assim um valor ruim no meio
    # não deixa o arquivo pela metade.
    ensaio = copy.deepcopy(library)
    try:
        for campo, valor in campos.items():
            library_mod.update_game(ensaio, game_id, campo, valor)
    except (TypeError, ValueError) as e:
        return h._json({"error": h._msg(e, "atualizar a Biblioteca")}, 400)

    for campo, valor in campos.items():
        library_mod.update_game(library, game_id, campo, valor)
    library_mod.save_library(library_path, library)
    return h._json({"ok": True})


@rota("POST", "/api/library/update", travas=("biblioteca",))
def library_update(h, parts, query):
    # Edição inline (nota/tempo/iniciado/finalizado/platinado)
    # da aba Biblioteca - só esses campos, ver
    # core/library.EDITABLE_FIELDS. Funciona igual em modo
    # Android (leitura+escrita de arquivo local só).
    body = h._read_json_body()
    cfg = srv.load_config()
    library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
    library = library_mod.load_library(library_path)
    try:
        ok = library_mod.update_game(library, body.get("id"), body.get("field"), body.get("value"))
    except (TypeError, ValueError):
        return h._json({"error": "valor inválido"}, 400)
    if not ok:
        return h._json({"error": "jogo ou campo desconhecido"}, 400)
    library_mod.save_library(library_path, library)
    return h._json({"ok": True})


@rota("POST", "/api/library/add-rom", travas=("biblioteca",))
def library_add_rom(h, parts, query):
    body = h._read_json_body()
    cfg = srv.load_config()
    library_path = Path(cfg['pc']['library_root']).expanduser() / 'library.json'
    library = library_mod.load_library(library_path)
    try:
        game, created = library_mod.add_mobile_rom(library, cfg, body)
    except library_mod.AmbiguousROM as e:
        return h._json({'error': h._msg(e, "atualizar a Biblioteca")}, 409)
    except ValueError as e:
        return h._json({'error': h._msg(e, "atualizar a Biblioteca")}, 400)
    library_mod.save_library(library_path, library)
    return h._json({'ok': True, 'id': game['id'], 'created': created,
                       'code': body['code'], 'romName': body['nome'].strip(),
                       'nome': game['nome'], 'plataforma': game['plataforma'],
                       'fontes': game['fontes']}, 201 if created else 200)


@rota("POST", "/api/library/track", travas=("biblioteca",))
def library_track(h, parts, query):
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
    body = h._read_json_body()
    nome = (body.get("nome") or "").strip()
    code = (body.get("code") or "").strip()
    if not nome or not code:
        return h._json({"error": "nome/code obrigatorios"}, 400)
    cfg = srv.load_config()
    info = heavy_mod.downloadable_systems(cfg).get(code)
    if not info:
        return h._json({"error": "sistema não configurado"}, 400)
    plataforma = info.get("nome") or info.get("capas") or code
    if library_mod.rom_code_for_plataforma(plataforma) != code:
        # Aceitar daria um card que find_for_rom nunca acha (um card novo a cada edição): o rótulo tem de entrar
        # na tabela PLATAFORMA_ROM_CODES ao configurar o sistema (revisão #6; tests/test_library.py confere os de exemplo).
        return h._json({"error": f"o sistema {code} ({plataforma}) ainda não tem plataforma de Biblioteca: "
                                 "acrescente o rótulo em PLATAFORMA_ROM_CODES (core/library.py)"}, 400)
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
        return h._json({"error": "campo desconhecido"}, 400)
    try:
        for campo, valor in campos.items():
            library_mod.update_game(library, game["id"], campo, valor)
    except (TypeError, ValueError):
        return h._json({"error": "valor inválido"}, 400)
    library_mod.save_library(library_path, library)
    return h._json({"ok": True, "id": game["id"]})


@rota("POST", "/api/library/refresh")
def library_refresh(h, parts, query):
    source = query.get("source", [""])[0]
    apply = query.get("apply", ["0"])[0] == "1"
    job_id = srv._start_job(lambda emit: srv.run_library_refresh_job(emit, source, apply))
    return h._json({"job": job_id})


@rota("POST", "/api/library/add")
def library_add(h, parts, query):
    body = h._read_json_body()
    games, plataforma, fonte = body.get("games", ""), body.get("plataforma", ""), body.get("fonte", "")
    apply = bool(body.get("apply"))
    job_id = srv._start_job(lambda emit: srv.run_library_add_job(emit, games, plataforma, fonte, apply))
    return h._json({"job": job_id})


@rota("POST", "/api/wishlist/sync")
def wishlist_sync(h, parts, query):
    body = h._read_json_body()
    source = body.get("source")
    if source not in library_mod.WISHLIST_FONTES:
        return h._json({"error": "fonte desconhecida"}, 400)
    texto = body.get("texto", "")
    apply = bool(body.get("apply"))
    job_id = srv._start_job(lambda emit: srv.run_wishlist_sync_job(emit, source, texto, apply))
    return h._json({"job": job_id})


@rota("POST", "/api/wishlist/remove", travas=("biblioteca",))
@rota("POST", "/api/wishlist/comprado", travas=("biblioteca",))
def wishlist_sair(h, parts, query):
    # Sair da lista de desejos, um jogo por vez, pelo ✎ da aba
    # Desejados (pedido do usuário 21/09: "eu possa apagar, no
    # lapizinho, ou marcar como comprado e ele vai para minha
    # biblioteca"). Substitui o jeito antigo de tirar da lista
    # em PSN/Xbox, que era recolar a lista inteira sem o nome -
    # e que, colada incompleta, apagava tudo (ver
    # run_wishlist_sync_job).
    body = h._read_json_body()
    source = body.get("source")
    if source not in library_mod.WISHLIST_FONTES:
        return h._json({"error": "fonte desconhecida"}, 400)
    game_id = body.get("id")
    if not game_id:
        return h._json({"error": "id obrigatório"}, 400)
    fonte = f"wishlist:{source}"
    cfg = srv.load_config()
    library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
    library = library_mod.load_library(library_path)

    if parts[-1] == "comprado":
        r = library_mod.mark_wishlist_owned(library, fonte, game_id)
    else:
        r = library_mod.remove_from_wishlist(library, fonte, game_id)
    if r is None:
        return h._json({"error": "jogo desconhecido ou fora desta lista"}, 404)
    library_mod.save_library(library_path, library)
    return h._json({"ok": True, **r})


@rota("POST", "/api/mesmo-jogo/previa")
@rota("POST", "/api/mesmo-jogo/aplicar", travas=("biblioteca",))
def mesmo_jogo(h, parts, query):
    # Mesmo jogo em mais de uma plataforma/loja (core/mesmo_jogo.py): prévia lista claros e duvidosos; aplicar funde só os claros.
    from core import mesmo_jogo as mesmo_mod
    cfg = srv.load_config()
    library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
    if parts[2] == "previa":
        return h._json({"ok": True, **mesmo_mod.previa(library_mod.load_library(library_path))})
    try:
        with srv._library_transaction(library_path):
            library = library_mod.load_library(library_path)
            feitos = mesmo_mod.aplicar_claros(library)
            library_mod.save_library(library_path, library)
    except ValueError as e:
        return h._json({"error": h._msg(e, "atualizar a Biblioteca")}, 400)
    return h._json({"ok": True, "fundidos": feitos})


@rota("POST", "/api/library/zerar-estatisticas", travas=("biblioteca",))
def library_zerar_estatisticas(h, parts, query):
    # Zera sessões, tempo local e último jogado de um card (core/estatisticas.py); pela API para entrar no diário.
    from core import estatisticas as estatisticas_mod
    body = h._read_json_body()
    cfg = srv.load_config()
    library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
    try:
        with srv._library_transaction(library_path):
            library = library_mod.load_library(library_path)
            card = next((g for g in library["games"] if g["id"] == body.get("id")), None)
            if card is None:
                return h._json({"error": "jogo desconhecido"}, 404)
            achou = estatisticas_mod.zerar(card, srv.LAST_PLAYED_PATH, srv.PLAYTIME_PATH)
            library_mod.save_library(library_path, library)
    except ValueError as e:
        return h._json({"error": h._msg(e, "atualizar a Biblioteca")}, 400)
    return h._json({"ok": True, **achou})


@rota("POST", "/api/colecao/progresso", travas=("biblioteca",))
def colecao_progresso(h, parts, query):
    # Progresso de um jogo de dentro de uma coleção (core/colecao.py): {id, entrada, campos: {nota, finalizado, tempo...}}.
    from core import colecao as colecao_mod
    body = h._read_json_body()
    cfg = srv.load_config()
    library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
    try:
        with srv._library_transaction(library_path):
            library = library_mod.load_library(library_path)
            card = next((g for g in library["games"] if g["id"] == body.get("id")), None)
            if card is None:
                return h._json({"error": "jogo desconhecido"}, 404)
            prog = colecao_mod.definir(card, str(body.get("entrada") or ""), body.get("campos") or {})
            library_mod.save_library(library_path, library)
    except (ValueError, TypeError) as e:
        return h._json({"error": h._msg(e, "gravar o progresso")}, 400)
    return h._json({"ok": True, "progresso": prog})


@rota("POST", "/api/colecao/separar", travas=("biblioteca",))
def colecao_separar(h, parts, query):
    # Tira um jogo de dentro de uma coleção e devolve o card dele (core/edicoes.py:separar): {id, entrada: id da entrada}.
    from core import edicoes as edicoes_mod
    body = h._read_json_body()
    cfg = srv.load_config()
    library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
    try:
        with srv._library_transaction(library_path):
            library = library_mod.load_library(library_path)
            card = edicoes_mod.separar(library, str(body.get("id") or ""), str(body.get("entrada") or ""))
            library_mod.save_library(library_path, library)
    except (ValueError, TypeError) as e:
        return h._json({"error": h._msg(e, "tirar o jogo da coleção")}, 400)
    return h._json({"ok": True, "card": card["id"], "nome": card["nome"]})


def _publicar_capa(cfg, library, game_id, raiz):
    """Capa de jogo recém-adicionado vai para a nuvem já (na fila de fundo): antes só ia quando o modo TV a exibia pela
    rota de capas, e o celular ficava sem ela (Inside e as coletâneas de 14/12)."""
    game = next((g for g in library.get("games", []) if g.get("id") == game_id), None)
    if not game or not game.get("capa"):
        return
    try:
        cloud_covers.displayed_library(cfg, game["capa"], raiz / game["capa"])
    except Exception:  # a capa não pode derrubar o "Adicionar"; a exibição no modo TV tenta de novo
        logging.getLogger("pyretro").warning("não deu para pôr na fila a capa de %s", game_id, exc_info=True)


@rota("POST", "/api/adicionar", prefixo=True, partes=3, travas=("biblioteca",))
def adicionar_x(h, parts, query):
    # Adicionar jogo com preenchimento automático (core/adicionar.py): buscar -> preparar (simula) -> aplicar.
    from core import adicionar as adicionar_mod, igdb as igdb_mod
    body = h._read_json_body()
    cfg = srv.load_config()
    q = lambda endpoint, corpo: igdb_mod.com_cache(srv.ROOT / "cache" / "igdb", "", endpoint, corpo)
    try:
        esc = adicionar_mod.escolha(str(body.get("plataforma") or ""), body.get("loja"))
        nome = str(body.get("nome") or "").strip()
        if parts[2] == "buscar":
            return h._json({"ok": True, "candidatos": adicionar_mod.buscar(nome, esc, q)})
        library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
        igdb_id = int(body.get("igdb_id"))
        situacao = str(body.get("situacao") or "")
        if parts[2] == "preparar":
            library = library_mod.load_library(library_path)
            return h._json({"ok": True, **adicionar_mod.preparar(library, nome, esc, situacao, igdb_id, q, adicionar_mod.http_json)})
        with srv._library_transaction(library_path):
            library = library_mod.load_library(library_path)
            prep = adicionar_mod.preparar(library, nome, esc, situacao, igdb_id, q, adicionar_mod.http_json)
            r = adicionar_mod.aplicar(library, prep, esc, str(body.get("modo") or "criar"), body.get("alvo_id"),
                                      library_path.parent / "capas", adicionar_mod.baixar, (cfg.get("steamgriddb") or {}).get("api_key"))
            library_mod.save_library(library_path, library)
        _publicar_capa(cfg, library, r.get("id"), library_path.parent)
        return h._json({"ok": True, **r})
    except (ValueError, TypeError) as e:
        return h._json({"error": h._msg(e, "adicionar o jogo")}, 400)
    except (OSError, RuntimeError) as e:
        return h._json({"error": h._msg(e, "consultar o IGDB")}, 502)


# --- GET ---

@rota("GET", "/api/recomp/revisao")
def recomp_revisao(h, parts, query):
    # RL2 (08/12/2026): ports do RecompLauncher a confirmar (IGDB) e dúvidas (nome); só leitura.
    cfg = srv.load_config()
    lib = library_mod.load_library(Path(cfg["pc"]["library_root"]).expanduser() / "library.json")
    return h._json(recomp_mod.revisao(lib))


@rota("GET", "/api/search_library")
def search_library(h, parts, query):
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
        return h._json([])
    q_norm = unicodedata.normalize("NFKD", q).encode("ascii", "ignore").decode().lower()
    cfg = srv.load_config()
    capas_root = Path(cfg["pc"]["capas_root"]).expanduser()
    out = []
    for code, info in cfg["systems"].items():
        if code in srv.COVERS_EXCLUDED:
            continue
        if code_filter and code_filter != code:
            continue
        capas_dir = capas_root / info["capas"] / "Named_Boxarts"
        if not capas_dir.is_dir():
            continue
        romname_dat = srv.arcade_romname_dat(code)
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
        catalog = sortear_mod.load_heavy_catalog(srv.HEAVY_CATALOG_PATH)
        for code, items in catalog.items():
            sysinfo = heavy.get(code, {})
            for item in items:
                haystack_norm = unicodedata.normalize("NFKD", item["name"]).encode("ascii", "ignore").decode().lower()
                if q_norm in haystack_norm:
                    out.append({"kind": "pesado", "code": code, "label": item["name"],
                                "display_name": None, "system_label": sysinfo.get("nome", code)})

        library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
        library = library_mod.load_library(library_path)
        rom_names_by_code = srv.rom_normalized_names_by_code(cfg)
        for g in library["games"]:
            if srv.is_rom_backed(g, rom_names_by_code):
                continue  # já mora numa aba de ROM - ver GET /api/library
            haystack_norm = unicodedata.normalize("NFKD", g["nome"]).encode("ascii", "ignore").decode().lower()
            if q_norm in haystack_norm:
                out.append({"kind": "biblioteca", "code": None, "label": g["id"],
                            "display_name": g["nome"], "fontes": g["fontes"],
                            "plataforma": g["plataforma"]})

    out.sort(key=lambda x: (x["display_name"] or x["label"]).lower())
    return h._json(out[:100])


@rota("GET", "/api/sortear/systems")
def sortear_systems(h, parts, query):
    # Lista pra popular o <select> - leve (sempre local), pesado
    # (do catálogo cacheado, mesmo que a CLI usa) e os 3 grupos
    # (leve/pesado/biblioteca inteiros, pedido do usuário
    # 31/08 - "permitir sorteio por grupos"). "(leve)"/"(pesado)"
    # não vai mais no label de cada sistema individual - o
    # `kind` continua no JSON pra quem quiser, só não aparece
    # mais concatenado no texto do rótulo.
    cfg = srv.load_config()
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
    return h._json({"grupos": grupos, "sistemas": out, "generos": generos})


@rota("GET", "/api/filtro")
@rota("GET", "/api/filtro/sortear")
@rota("GET", "/api/filtro/atalhos")
def filtro(h, parts, query):
    # S3: filtro único (core/filtro.py). /api/filtro → total e contagens por opção; /sortear → um card da seleção; /atalhos → atalhos prontos.
    if parts[-1] == "atalhos":
        return h._json({"atalhos": filtro_mod.ATALHOS})
    params = {k: v[0] for k, v in query.items()}
    try:
        f = filtro_mod.normalizar(params)
        cfg = srv.load_config()
        lib = library_mod.load_library(Path(cfg["pc"]["library_root"]).expanduser() / "library.json")
        itens = filtro_mod.lista(params.get("lista", ""), h._tv_catalog(), lib)
    except ValueError as error:
        return h._json({"error": h._msg(error, "atualizar a Biblioteca")}, 400)
    if parts[-1] == "sortear":
        total = len(filtro_mod.aplicar(itens, f))
        escolhido = filtro_mod.sortear(itens, f)
        if not escolhido:
            return h._json({"error": "nenhum jogo nesta seleção", "total": 0}, 404)
        return h._json({"total": total, "game": escolhido})
    extra = {"ids": sorted(g["id"] for g in filtro_mod.aplicar(itens, f) if g.get("id"))} if params.get("ids") == "1" else {}   # para comparar com o app
    if params.get("itens") == "1":   # tela Sistemas: os desejos já com `consoles` (core/consoles.de_card), iguais ao servidor
        extra["itens"] = filtro_mod.aplicar(itens, f)
    return h._json({"filtro": f, **filtro_mod.contagens(itens, f), **extra})


@rota("GET", "/api/sortear/celular")
def sortear_celular(h, parts, query):
    # S1: a regra do grupo "Dá para jogar no celular" para o Android usar igual (core/sortear._pool_celular).
    cfg = srv.load_config()
    catalog = sortear_mod.load_heavy_catalog(srv.HEAVY_CATALOG_PATH)
    library = library_mod.load_library(Path(cfg["pc"]["library_root"]).expanduser() / "library.json")
    pool = sortear_mod._pool_celular(cfg, catalog, library)
    return h._json({"regra": "ROM retrô no Drive (sistemas " + ", ".join(sorted(sortear_mod.RETRO_CODES)) + ") e jogo Android nativo com posse",
                       "total": len(pool), "jogos": [{"code": c, "name": n, "kind": k} for c, n, k in pool]})


@rota("GET", "/api/sortear")
def sortear(h, parts, query):
    cfg = srv.load_config()
    roms_root = Path(cfg["pc"]["roms_root"]).expanduser()
    catalog = sortear_mod.load_heavy_catalog(srv.HEAVY_CATALOG_PATH)
    system = query.get("system", [""])[0].strip() or None
    genero = query.get("genero", [""])[0].strip() or None

    library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
    library = library_mod.load_library(library_path)
    rom_names_by_code = srv.rom_normalized_names_by_code(cfg)
    rom_index = library_mod.index_by_rom_name(library)

    try:
        pool = sortear_mod.build_pool(cfg, roms_root, catalog, system,
                                      library=library, rom_names_by_code=rom_names_by_code,
                                      rom_index=rom_index, genero=genero)
    except ValueError:
        return h._json({"error": f"sistema desconhecido: '{system}'"}, 400)
    if not pool:
        return h._json({"error": "nenhum jogo encontrado pra sortear"}, 404)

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
            resp["capa"] = srv.com_versao(f"/library-images/{urllib.parse.quote(jogo['capa'])}",
                                      Path(cfg["pc"]["library_root"]).expanduser() / jogo["capa"])
        game = {'id': jogo['id'], 'name': jogo['nome'], 'platform': jogo['plataforma'],
                'cover': resp.get('capa'), 'tracking': jogo, 'local': False}
        return h._draw_response(resp, game, cfg)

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

    catalog_items = tv_mod.catalog(cfg, library, catalog, srv.arcade_romname_dat('ARCADE'))
    stem = Path(nome).stem
    game = next((g for g in catalog_items if g.get('code') == code and g.get('romName') in (nome, stem)), None)
    if game is None:
        game = {'name': stem, 'platform': label, 'code': code, 'romName': nome,
                'cover': resp.get('capa'), 'tracking': {}, 'local': False,
                'downloadName': nome if kind == 'pesado' else None}
    return h._draw_response(resp, game, cfg)


@rota("GET", "/api/library")
def library(h, parts, query):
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
    cfg = srv.load_config()
    library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
    library = library_mod.load_library(library_path)
    rom_names_by_code = srv.rom_normalized_names_by_code(cfg)
    games = [g for g in library["games"]
             if not srv.is_rom_backed(g, rom_names_by_code)
             and not (g["fontes"] and all(f.startswith("wishlist:") for f in g["fontes"]))]
    # capa_url já vem pronta e versionada (ver com_versao) - o
    # cliente não monta mais a URL na mão, senão perderia o
    # cache-bust e a troca de capa não apareceria.
    library_root = Path(cfg["pc"]["library_root"]).expanduser()
    out = []
    for g in games:
        capa_url = None
        if g["capa"]:
            capa_url = srv.com_versao(f"/library-images/{urllib.parse.quote(g['capa'])}",
                                  library_root / g["capa"])
        out.append({**g, "capa_url": capa_url})
    return h._json(out)


@rota("GET", "/api/ranking")
@rota("GET", "/api/iniciados")
def ranking(h, parts, query):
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
    cfg = srv.load_config()
    library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
    library = library_mod.load_library(library_path)
    visiveis = [g for g in library["games"] if not g.get("oculto")]

    if parts[1] == "ranking":
        sel = [g for g in visiveis if g["nota"] is not None]
        sel.sort(key=lambda g: (-g["nota"], g["nome"].lower()))
    else:
        sel = [g for g in visiveis if g["iniciado"] and not g["finalizado"]]
        sel.sort(key=lambda g: g["nome"].lower())
        recentes = recent_mod.load(srv.LAST_PLAYED_PATH)

    # Capa: jogo que é ROM tem a capa na pasta do sistema, não
    # em library_root/capas - resolve os dois casos aqui pra
    # tela não precisar saber a diferença.
    rom_names_by_code = srv.rom_normalized_names_by_code(cfg)
    capas_root = Path(cfg["pc"]["capas_root"]).expanduser()
    heavy = heavy_mod.load_heavy_systems(cfg)
    out = []
    for g in sel:
        capa = None
        if g["capa"]:
            capa = srv.com_versao(f"/library-images/{urllib.parse.quote(g['capa'])}",
                              Path(cfg["pc"]["library_root"]).expanduser() / g["capa"])
        code = library_mod.rom_code_for_plataforma(g["plataforma"])
        if not capa and code and covers_mod.normalize(g["nome"]) in rom_names_by_code.get(code, set()):
            info = cfg["systems"].get(code) or heavy.get(code)
            if info and info.get("capas"):
                capas_dir = capas_root / info["capas"] / "Named_Boxarts"
                for ext in (".png", ".jpg"):
                    if (capas_dir / f"{g['nome']}{ext}").is_file():
                        capa = srv.com_versao(f"/images/{code}/{urllib.parse.quote(g['nome'] + ext)}",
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
    return h._json(out)


@rota("GET", "/api/estatisticas")
def estatisticas(h, parts, query):
    # Visão agregada da coleção inteira - pedido do usuário
    # 31/08 ("estatísticas que mostram jogos zerados, platinados
    # e tempo de jogo total"). Mesma base do Ranking/Iniciados:
    # todo jogo com progresso mora no library.json, oculto fica
    # de fora. `tempo_total_horas` sai cru pro front formatar
    # (anos/meses/dias/horas é decisão de exibição, mora em
    # logic.js - mesmo padrão de notaColor/notaTexto).
    cfg = srv.load_config()
    library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
    library = library_mod.load_library(library_path)
    visiveis = [g for g in library["games"] if not g.get("oculto")]
    com_nota = [g["nota"] for g in visiveis if g["nota"] is not None]
    from core import colecao as colecao_mod
    itens = colecao_mod.estatisticas(visiveis)  # cada jogo de dentro de uma coleção conta como um jogo
    com_nota += itens["notas"]

    return h._json({
        "total": len(visiveis),
        "zerados": sum(1 for g in visiveis if g["finalizado"]) + itens["finalizados"],
        "platinados": sum(1 for g in visiveis if g["platinado"]) + itens["platinados"],
        "jogando": sum(1 for g in visiveis if g["iniciado"] and not g["finalizado"]) + itens["jogando"],
        "com_nota": len(com_nota),
        "nota_media": round(sum(com_nota) / len(com_nota), 2) if com_nota else None,
        "tempo_total_horas": round(sum(library_mod.tempo_para_horas(g["tempo"])+sum(g.get('_play_sessions',{}).values())/3600 for g in visiveis) + itens["horas"], 2),
        "com_genero": sum(1 for g in visiveis if g.get("genero")),
    })


@rota("GET", "/api/wishlist")
def wishlist(h, parts, query):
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
    cfg = srv.load_config()
    library_root = Path(cfg["pc"]["library_root"]).expanduser()
    library = library_mod.load_library(library_root / "library.json")

    out = {source: [] for source in library_mod.WISHLIST_FONTES}
    for g in library["games"]:
        for source in out:
            if f"wishlist:{source}" not in g["fontes"]:
                continue
            capa = None
            if g["capa"]:
                capa = srv.com_versao(f"/library-images/{urllib.parse.quote(g['capa'])}",
                                  library_root / g["capa"])
            out[source].append({**g, "capa_url": capa})
    for source in out:
        out[source].sort(key=lambda g: g["nome"].lower())
    return h._json(out)
