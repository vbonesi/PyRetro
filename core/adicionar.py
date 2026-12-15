"""Adicionar jogo com preenchimento automático (pedido do Victor em 28/11/2026).

Fluxo: nome + plataforma + situação -> busca no IGDB (até 5 candidatos) -> o Victor escolhe -> o card nasce (ou é
atualizado/unido) com capa, gênero, desenvolvedora, lançamento, sinopse e `onde_roda`. O que não foi achado vai em
`faltando`, para uma análise com IA completar depois. Sem rede aqui: quem chama passa `q` (consulta ao IGDB),
`http_json`/`baixar` (Steam e imagens) e a chave do SteamGridDB; os testes passam falsos.
"""
from __future__ import annotations

import datetime
import html
import json
import urllib.parse
import urllib.request

from core import library as library_mod
from core import onde_igdb as ig
from core import onde_roda as orr

# Escolhas da tela -> como o card nasce. `fonte` é a fonte de posse (tenho/joguei).
PLATAFORMAS = {
    "switch": {"rotulo": "Switch", "plataforma": "Nintendo Switch", "fonte": "switch", "igdb": (130,), "onde": "switch"},
    "switch2": {"rotulo": "Switch 2", "plataforma": "Nintendo Switch 2", "fonte": "switch2", "igdb": (508,), "onde": "switch2"},
    "ps4": {"rotulo": "PS4", "plataforma": "PlayStation 4", "fonte": "psn", "igdb": (48,), "onde": "ps4"},
    "xbox": {"rotulo": "Xbox Series S", "plataforma": "Xbox Series S", "fonte": "xbox", "igdb": (169, 49), "onde": "xbox"},
    "pc": {"rotulo": "PC", "plataforma": None, "fonte": None, "igdb": (6,), "onde": "pc"},
}
# Loja do PC -> (plataforma do card, fonte).
LOJAS_PC = {"Steam": ("Steam", "steam"), "Epic": ("Epic Games Store", "heroic:epic"),
            "GOG": ("GOG", "heroic:gog"), "Amazon": ("Amazon Games", "heroic:amazon")}
# Retrô (só joguei/tenho; a ROM entra por Organizar): código -> (plataforma do card, ids do IGDB).
RETRO = {
    "FC": ("Nintendo - Nintendo Entertainment System", (18, 99)), "SFC": ("Nintendo - Super Nintendo Entertainment System", (19, 58)),
    "MD": ("Sega - Mega Drive - Genesis", (29,)), "SMS": ("Sega - Master System - Mark III", (64,)),
    "GG": ("Sega - Game Gear", (35,)), "GB": ("Nintendo - Game Boy", (33,)), "GBC": ("Nintendo - Game Boy Color", (22,)),
    "GBA": ("Nintendo - Game Boy Advance", (24,)), "N64": ("Nintendo - Nintendo 64", (4,)),
    "PCE": ("NEC - PC Engine - TurboGrafx 16", (86,)), "PCECD": ("NEC - PC Engine CD - TurboGrafx-CD", (150,)),
}
SITUACOES = ("joguei", "tenho", "quero")

# Gêneros do IGDB -> categorias que o acervo já usa (core/generos.py). Em ordem de preferência.
GENERO_IGDB = [
    ("visual novel", "Visual Novel"), ("pinball", "Pinball"), ("quiz/trivia", "Quiz"), ("music", "Ritmo"),
    ("card & board game", "Jogo de cartas"), ("racing", "Corrida"), ("sport", "Esporte"), ("fighting", "Luta"),
    ("platform", "Plataforma"), ("puzzle", "Quebra-cabeças"),
    ("shooter", "Tiro"), ("role-playing (rpg)", "RPG"), ("real time strategy (rts)", "Estratégia"),
    ("turn-based strategy (tbs)", "Estratégia"), ("strategy", "Estratégia"), ("tactical", "Estratégia"),
    ("simulator", "Simulação"), ("point-and-click", "Aventura"), ("adventure", "Aventura"),
    # "Hack and slash/Beat 'em up" do IGDB cobre Hades e Devil May Cry tanto quanto Streets of Rage: Ação por padrão
    # (Briga de rua é decisão do Victor, a análise com IA refina).
    ("hack and slash/beat 'em up", "Ação"), ("arcade", "Ação"), ("indie", "Indie"),
]
CAMPOS = ("name,alternative_names.name,platforms,game_type,first_release_date,remakes,remasters,ports,bundles,"
          "version_parent,total_rating_count,genres.name,summary,cover.image_id,involved_companies.developer,"
          "involved_companies.company.name")


def escolha(plataforma: str, loja: str | None = None) -> dict:
    """Normaliza a escolha da tela. `plataforma` é switch|switch2|ps4|xbox|pc ou o código retrô (FC, GBA...)."""
    if plataforma in RETRO:
        nome, ids = RETRO[plataforma]
        return {"chave": plataforma, "rotulo": plataforma, "plataforma": nome, "fonte": f"rom:{plataforma}", "igdb": ids, "onde": None}
    if plataforma not in PLATAFORMAS:
        raise ValueError(f"plataforma desconhecida: {plataforma}")
    e = dict(PLATAFORMAS[plataforma], chave=plataforma)
    if plataforma == "pc":
        if loja not in LOJAS_PC:
            raise ValueError("no PC informe a loja (Steam, Epic, GOG ou Amazon)")
        e["plataforma"], e["fonte"] = LOJAS_PC[loja]
        e["loja"] = loja
    return e


def _esc(texto: str) -> str:
    return texto.replace("\\", " ").replace('"', " ").strip()


def _ano(ts) -> int | None:
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).year if ts else None


def _imagem(cover: dict | None, tamanho: str = "t_cover_big_2x") -> str | None:
    return f"https://images.igdb.com/igdb/image/upload/{tamanho}/{cover['image_id']}.jpg" if cover and cover.get("image_id") else None


def buscar(nome: str, esc: dict, q) -> list[dict]:
    """Até 5 candidatos do IGDB para `nome` na plataforma escolhida (sem DLC/expansão/mod)."""
    nome = _esc(nome)
    if len(nome) < 2:
        raise ValueError("informe o nome do jogo")
    campos = "name,first_release_date,platforms,game_type,cover.image_id,total_rating_count"
    vistos: dict[int, dict] = {}
    ids = "(" + ",".join(map(str, esc["igdb"])) + ")"
    for filtro in (f"where platforms = {ids}; ", ""):
        for c in q("games", f'search "{nome}"; fields {campos}; {filtro}limit 15;'):
            if c.get("game_type") in ig.TIPOS_BASE_RUINS:
                continue
            vistos.setdefault(c["id"], c)
        if vistos:
            break
    ordem = sorted(vistos.values(), key=lambda c: (-ig.similaridade(nome, c.get("name") or ""), -(c.get("total_rating_count") or 0)))
    return [{"igdb_id": c["id"], "nome": c.get("name"), "ano": _ano(c.get("first_release_date")),
             "plataformas": [ig.ID_ROTULO[p] for p in c.get("platforms") or [] if p in ig.ID_ROTULO],
             "capa": _imagem(c.get("cover"), "t_cover_big")} for c in ordem[:5]]


def genero_de(generos: list[dict] | None) -> str | None:
    nomes = {(g.get("name") or "").lower() for g in generos or []}
    for chave, categoria in GENERO_IGDB:
        if chave in nomes:
            return categoria
    return None


def desenvolvedora_de(base: dict) -> str | None:
    emp = base.get("involved_companies") or []
    for c in sorted(emp, key=lambda x: not x.get("developer")):
        nome = (c.get("company") or {}).get("name")
        if nome and c.get("developer"):
            return nome
    return None


def lancamento_de(ts) -> str | None:
    """Data do primeiro lançamento (ISO). Só o ano conhecido = `aaaa-01-01` fica por conta de quem corrigir à mão."""
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).date().isoformat() if ts else None


def steam_appid(igdb_id: int, q) -> str | None:
    for e in q("external_games", f"fields uid,external_game_source; where game = {igdb_id} & external_game_source = 1; limit 5;"):
        if e.get("uid"):
            return str(e["uid"])
    return None


def sinopse_steam(appid: str, http_json) -> str | None:
    d = http_json(f"https://store.steampowered.com/api/appdetails?appids={appid}&l=brazilian") or {}
    texto = ((d.get(str(appid)) or {}).get("data") or {}).get("short_description")
    return html.unescape(texto).strip() or None if texto else None


def relacionados(base: dict, q) -> tuple[dict[int, dict], dict[int, str]]:
    tipos = ig.ids_relacionados(base)
    if not tipos:
        return {}, {}
    achados = q("games", f'fields {CAMPOS}; where id = ({",".join(map(str, tipos))}); limit 100;')
    return {c["id"]: c for c in achados}, tipos


def detalhar(igdb_id: int, q, http_json, esc: dict) -> dict:
    """Tudo que o IGDB (e a Steam) sabem do jogo, já no formato do card, mais o que não foi achado."""
    achado = q("games", f"fields {CAMPOS}; where id = {igdb_id};")
    if not achado:
        raise ValueError("jogo não encontrado no IGDB")
    base = achado[0]
    rel, tipos = relacionados(base, q)
    evs = ig.evidencias(base, rel, tipos, [])
    onde = ig.montar(base.get("name") or "", esc["plataforma"], base, 1.0, evs)
    appid = steam_appid(igdb_id, q)
    sinopse, lingua = None, None
    if appid:
        try:
            sinopse = sinopse_steam(appid, http_json)
        except (OSError, ValueError):
            sinopse = None
        lingua = "pt" if sinopse else None
    if not sinopse and base.get("summary"):
        sinopse, lingua = base["summary"].strip(), "en"
    campos = {"nome": base.get("name"), "genero": genero_de(base.get("genres")), "desenvolvedora": desenvolvedora_de(base),
              "lancamento": lancamento_de(base.get("first_release_date")), "sinopse": sinopse, "sinopse_lingua": lingua}
    return {"igdb_id": igdb_id, "campos": campos, "capa_url": _imagem(base.get("cover")), "onde": onde, "steam_appid": appid,
            "relacionados": [{"igdb_id": i, "nome": c.get("name"), "relacao": tipos.get(i)} for i, c in rel.items()],
            "base": base}


def faltando(campos: dict, capa: bool) -> list[str]:
    out = [k for k in ("genero", "desenvolvedora", "lancamento") if not campos.get(k)]
    if not capa:
        out.insert(0, "capa")
    if not campos.get("sinopse"):
        out.append("sinopse")
    elif campos.get("sinopse_lingua") == "en":
        out.append("sinopse_pt")
    return out


def achar_duplicatas(library: dict, igdb_id: int, nome: str, plataforma: str, rel_ids: dict[int, str]) -> dict:
    """{"mesmo": card|None, "relacionados": [{id, nome, relacao}]}: o mesmo jogo (id do IGDB, ou nome e plataforma)
    ou versões relacionadas (remake, remaster, port, coleção) que já têm card."""
    alvo = (library_mod._normalize(nome), library_mod._normalize(plataforma))
    mesmo, parentes = None, []
    for g in library["games"]:
        pid = (g.get("pesquisa") or {}).get("igdb_id")
        nomes = [g.get("nome"), *(g.get("nomes_alt") or [])]
        if pid == igdb_id or any((library_mod._normalize(n or ""), library_mod._normalize(g.get("plataforma") or "")) == alvo for n in nomes):
            mesmo = mesmo or g
        elif pid in rel_ids:
            parentes.append({"id": g["id"], "nome": g["nome"], "relacao": rel_ids[pid]})
    return {"mesmo": {"id": mesmo["id"], "nome": mesmo["nome"], "plataforma": mesmo.get("plataforma")} if mesmo else None,
            "relacionados": parentes}


def preparar(library: dict, nome: str, esc: dict, situacao: str, igdb_id: int, q, http_json) -> dict:
    """Simulação: o que seria gravado e se já existe card (nada é escrito)."""
    if situacao not in SITUACOES:
        raise ValueError("situação deve ser joguei, tenho ou quero")
    if situacao == "quero" and esc["onde"] is None:
        raise ValueError("jogo retrô só entra como joguei ou tenho")
    d = detalhar(igdb_id, q, http_json, esc)
    nome_final = d["campos"]["nome"] or nome
    rel_ids = {r["igdb_id"]: r["relacao"] for r in d["relacionados"]}
    dup = achar_duplicatas(library, igdb_id, nome_final, esc["plataforma"], rel_ids)
    d.pop("base")
    return {**d, "nome": nome_final, "plataforma": esc["plataforma"], "situacao": situacao, "duplicata": dup,
            "faltando": faltando(d["campos"], bool(d["capa_url"]))}


def _baixar_capa(game: dict, url: str | None, capas_dir, baixar, api_key: str | None) -> bool:
    candidatos = [url] if url else []
    if not url and api_key:
        try:
            achada = library_mod.find_cover_steamgriddb(game["nome"], api_key)
        except (OSError, ValueError, KeyError):
            achada = None
        if achada:
            candidatos.append(achada)
    for u in candidatos:
        try:
            dados = baixar(u)
        except OSError:
            continue
        destino = capas_dir / f"{game['id']}.png"
        capas_dir.mkdir(parents=True, exist_ok=True)
        if library_mod.gravar_png(dados, destino):
            game["capa"] = f"capas/{game['id']}.png"
            return True
    return False


def aplicar(library: dict, prep: dict, esc: dict, modo: str, alvo_id: str | None, capas_dir, baixar, api_key: str | None = None) -> dict:
    """Cria o card (`criar`), atualiza o que já existe (`atualizar`) ou cria e une às versões relacionadas (`unir`).
    `prep` é a saída de `preparar`. Só preenche o que está vazio no card existente."""
    campos = prep["campos"]
    situacao = prep["situacao"]
    if modo == "criar" or (modo == "unir" and not alvo_id):
        if prep["duplicata"]["mesmo"]:
            raise ValueError("já existe card deste jogo: escolha atualizar")
        game = library_mod._blank_game(prep["nome"], prep["plataforma"], library_mod._unique_game_id(library, prep["nome"], prep["plataforma"]))
        library["games"].append(game)
    elif modo in ("atualizar", "unir"):
        game = next((g for g in library["games"] if g["id"] == alvo_id), None)
        if game is None:
            raise ValueError("card de destino não encontrado")
    else:
        raise ValueError("modo deve ser criar, atualizar ou unir")
    # O card achado pode ser de OUTRO jogo do IGDB (ex.: a coleção cujo nome alternativo é o jogo pedido): aí só a
    # posse muda; dados, capa e a pesquisa do IGDB ficam os do card, senão a coleção passa a se passar pelo item.
    id_do_card = (game.get("pesquisa") or {}).get("igdb_id")
    outro_jogo = modo == "atualizar" and id_do_card is not None and id_do_card != prep["igdb_id"]
    for k in ("genero", "desenvolvedora", "lancamento", "sinopse"):
        if not outro_jogo and campos.get(k) and not game.get(k):
            game[k] = campos[k]
            if k == "sinopse":
                game["sinopse_lingua"] = campos.get("sinopse_lingua")
    if not game.get("capa") and not outro_jogo:
        _baixar_capa(game, prep.get("capa_url"), capas_dir, baixar, api_key)
    fonte = esc["fonte"]
    if situacao != "quero" and fonte not in game["fontes"]:
        game["fontes"].append(fonte)
    if esc["onde"]:
        if not outro_jogo:
            orr.aplicar_pesquisa(game, {**prep["onde"], "estado": "igdb"})
        if situacao == "quero":
            orr.quero_jogar(game)
        else:
            orr.tenho_em(game, esc["onde"], esc.get("loja"))
    elif not outro_jogo:  # retrô
        game["pesquisa"] = {"fonte": "igdb", "estado": "igdb", "igdb_id": prep["igdb_id"], "igdb_nome": prep["nome"], "confianca": 1.0}
    if situacao == "joguei":
        game["iniciado"] = True
    game["faltando"] = faltando({**campos, **{k: game.get(k) for k in ("genero", "desenvolvedora", "lancamento", "sinopse")},
                                 "sinopse_lingua": game.get("sinopse_lingua")}, bool(game.get("capa")))
    unidos = []
    if modo == "unir":
        from core import edicoes as edicoes_mod
        entram = [r["id"] for r in prep["duplicata"]["relacionados"] if r["id"] != game["id"]]
        if entram:
            edicoes_mod.unificar(library, game["id"], entram)
            unidos = entram
    return {"id": game["id"], "nome": game["nome"], "criado": modo != "atualizar" and not alvo_id, "faltando": game["faltando"], "unidos": unidos,
            "jogar": game.get("jogar"), "capa": game.get("capa")}


# --- Desejos da Steam: o 🔄 cria o card só com nome e gênero; aqui ele ganha o resto (15/12/2026) ---

def card_cru(game: dict) -> bool:
    """Card que só a lista da Steam criou e ainda está sem data, desenvolvedora e sinopse. Vale também para o que ficou
    pela metade numa rodada anterior (IGDB fora do ar): o próximo 🔄 completa."""
    return (game.get("fontes") == ["wishlist:steam"] and not game.get("oculto")
            and not any(game.get(k) for k in ("desenvolvedora", "lancamento", "sinopse")))


def igdb_do_steam(appid, nome: str, q) -> int | None:
    """Id do IGDB pelo número da loja; sem ele, pelo nome, só se um único candidato de PC tiver o mesmo nome."""
    for e in q("external_games", f'fields game; where uid = "{int(appid)}" & external_game_source = 1; limit 5;'):
        if e.get("game"):
            return int(e["game"])
    chave = library_mod._wishlist_key(nome)
    iguais = [c["igdb_id"] for c in buscar(nome, escolha("pc", "Steam"), q)
              if "PC" in c["plataformas"] and library_mod._wishlist_key(c["nome"] or "") == chave]
    return iguais[0] if len(iguais) == 1 else None


def _data_steam(texto: str | None) -> str | None:
    """"30 Nov, 2023" -> ISO. Data vaga ("Q3 2026", "Coming soon") fica sem preencher."""
    for formato in ("%d %b, %Y", "%b %d, %Y"):
        try:
            return datetime.datetime.strptime((texto or "").strip(), formato).date().isoformat()
        except ValueError:
            continue
    return None


def dados_steam(appid, http_json) -> dict:
    """Desenvolvedora, data e sinopse da página da Steam. Sem texto em português a loja devolve o inglês: a língua sai
    da comparação dos dois."""
    def pagina(lingua):
        d = http_json(f"https://store.steampowered.com/api/appdetails?appids={int(appid)}&l={lingua}") or {}
        return (d.get(str(appid)) or {}).get("data") or {}
    en, pt = pagina("english"), pagina("brazilian")
    ingles = html.unescape(en.get("short_description") or "").strip()
    sinopse = html.unescape(pt.get("short_description") or "").strip() or ingles or None
    return {"desenvolvedora": ", ".join(en.get("developers") or []) or None,
            "lancamento": _data_steam((en.get("release_date") or {}).get("date")), "sinopse": sinopse,
            "sinopse_lingua": None if not sinopse else "en" if sinopse == ingles else "pt"}


def preparar_desejo_steam(library: dict, game: dict, appid, q, http_json) -> dict:
    """Só consulta: os dados do IGDB, com a página da Steam cobrindo o que ele não tem. Jogo fora do IGDB fica com
    `igdb_id` nulo. `duplicata` olha os outros cards, não o próprio."""
    esc = escolha("pc", "Steam")
    igdb_id = igdb_do_steam(appid, game["nome"], q)
    if igdb_id:
        outros = {**library, "games": [g for g in library["games"] if g["id"] != game["id"]]}
        prep = preparar(outros, game["nome"], esc, "quero", igdb_id, q, http_json)
    else:
        prep = {"igdb_id": None, "nome": game["nome"], "campos": {}, "capa_url": None, "situacao": "quero",
                "duplicata": {"mesmo": None, "relacionados": []}}
    try:
        loja = dados_steam(appid, http_json)
    except (OSError, ValueError):
        loja = {}
    campos = prep["campos"]
    for k in ("desenvolvedora", "lancamento"):
        campos[k] = campos.get(k) or loja.get(k)
    if loja.get("sinopse"):
        campos["sinopse"], campos["sinopse_lingua"] = loja["sinopse"], loja["sinopse_lingua"]
    return prep


def completar_desejo_steam(library: dict, game_id: str, prep: dict, genero_loja: str | None, capas_dir, baixar,
                           api_key: str | None = None) -> dict:
    """Grava `prep` no card: só o que está vazio, exceto o gênero que veio da própria Steam (o dela é genérico,
    "Ação" ou "Indie"), que cede ao do IGDB."""
    game = next((g for g in library["games"] if g["id"] == game_id), None)
    if game is None:
        raise ValueError("card de destino não encontrado")
    campos = prep["campos"]
    if campos.get("genero") and game.get("genero") == genero_loja:
        game["genero"] = campos["genero"]
    if prep["igdb_id"]:
        return aplicar(library, prep, escolha("pc", "Steam"), "atualizar", game_id, capas_dir, baixar, api_key)
    for k in ("desenvolvedora", "lancamento", "sinopse"):
        if campos.get(k) and not game.get(k):
            game[k] = campos[k]
            if k == "sinopse":
                game["sinopse_lingua"] = campos.get("sinopse_lingua")
    game["faltando"] = faltando(game, bool(game.get("capa")))
    return {"id": game_id, "nome": game["nome"], "faltando": game["faltando"], "capa": game.get("capa")}


def http_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 PyRetro"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def baixar(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 PyRetro"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()
