"""Rotas POST de biblioteca (antes na cadeia de `if` de gui/server.py). A trava de cada rota está no decorador."""
from __future__ import annotations

from pathlib import Path
import copy
import subprocess

from core import desktop_env as desktop_env_mod
from core import heavy_roms as heavy_mod
from core import library as library_mod
from core import recomp as recomp_mod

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
        return h._json({"error": str(e)}, 400)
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
        return h._json({"error": str(e)}, 400)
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
        return h._json({"error": str(e)}, 400)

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
        return h._json({'error': str(e)}, 409)
    except ValueError as e:
        return h._json({'error': str(e)}, 400)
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
        return h._json({"error": "sistema sem plataforma de Biblioteca compatível"}, 400)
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
        return h._json({"error": str(e)}, 400)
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
        return h._json({"error": str(e)}, 400)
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
        return h._json({"error": str(e)}, 400)
    return h._json({"ok": True, "progresso": prog})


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
        return h._json({"ok": True, **r})
    except (ValueError, TypeError) as e:
        return h._json({"error": str(e)}, 400)
    except (OSError, RuntimeError) as e:
        return h._json({"error": f"IGDB indisponível: {e}"}, 502)
