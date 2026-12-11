"""Onde cada jogo existe entre as plataformas do Victor (plano de 27/11/2026).

Fora do retrô o card não carrega mais ROM: ele diz em que plataforma o jogo
roda (Switch, PS4, Xbox Series S, PC, Switch 2 emulado) e, quando o Victor
baixa ou compra, em qual ele tem. Guardado no próprio registro:

    onde_roda = {"ps4": {"existe": True, "gb": 40, "manual": False}, ...}
    jogar     = {"estado": "quero"|"tenho", "plataforma": "ps4", "loja": None}

`manual=True` é correção do Victor e **vence qualquer pesquisa ou inferência**.
Tamanho em GB é ordem de grandeza, sem fonte.
"""
from __future__ import annotations

import copy

import logging

# Ordem de prioridade do card: Switch e PS4 primeiro.
PLATAFORMAS = ("switch", "ps4", "xbox", "pc", "switch2")
ROTULOS = {"switch": "Switch", "ps4": "PS4", "xbox": "Xbox Series S", "pc": "PC", "switch2": "Switch 2"}
ESTADOS = ("quero", "tenho", "joguei")
# Celular (Android/iOS) fica fora de `onde_roda` e da pesquisa do IGDB: só entra como posse (fonte `celular`, compra na loja do
# celular) e em "joguei em". Xbox 360 só em "joguei em" (11/12/2026).
CELULAR = "celular"
EXTRAS_JOGUEI = {"xbox360": "Xbox 360", CELULAR: "Celular"}

# Fonte do registro -> plataforma em que ela prova que o jogo existe.
_FONTE_PLATAFORMA = {
    "wishlist:switch": "switch", "switch": "switch",
    "wishlist:psn": "ps4", "psn": "ps4",
    "wishlist:xbox": "xbox", "xbox": "xbox",
    "wishlist:steam": "pc", "steam": "pc",
    "wishlist:switch2": "switch2", "switch2": "switch2",
}
_LOJAS_PC = {"steam": "Steam", "heroic:epic": "Epic", "heroic:gog": "GOG", "heroic:amazon": "Amazon"}


def _checa_posse(plat: str) -> str:
    """Plataforma do "tenho em…": as de `onde_roda` e o celular (compra na loja do celular)."""
    if plat != CELULAR:
        _checa_plataforma(plat)
    return plat


def plataforma_da_fonte(fonte: str) -> str | None:
    if fonte in _FONTE_PLATAFORMA:
        return _FONTE_PLATAFORMA[fonte]
    return "pc" if fonte in _LOJAS_PC or fonte.startswith("heroic:") else None


def _checa_plataforma(plat: str) -> str:
    if plat not in PLATAFORMAS:
        raise ValueError(f"plataforma desconhecida: {plat}")
    return plat


def _entrada(game: dict, plat: str) -> dict:
    mapa = game.setdefault("onde_roda", {})
    return mapa.setdefault(plat, {"existe": None, "gb": None, "manual": False})


def _gb(valor):
    if valor is None or valor == "":
        return None
    gb = float(valor)
    if gb < 0:
        raise ValueError("tamanho negativo")
    return round(gb, 1)


def definir(game: dict, plat: str, existe=None, gb=None) -> dict:
    """Correção manual do Victor: grava e trava (`manual`)."""
    e = _entrada(game, _checa_plataforma(plat))
    if existe is not None:
        e["existe"] = bool(existe)
    if gb is not None:
        e["gb"] = _gb(gb)
    e["manual"] = True
    return e


def desmarcar_manual(game: dict, plat: str) -> None:
    """Devolve a plataforma à pesquisa/inferência (apaga a correção)."""
    game.get("onde_roda", {}).pop(_checa_plataforma(plat), None)


def pesquisa(game: dict, plat: str, existe=None, gb=None, **extra) -> bool:
    """Resultado de pesquisa (IGDB, lojas): grava só se o Victor não corrigiu à mão.

    `extra` (edicao, lojas) guarda a edição que prova a plataforma e as lojas de PC."""
    e = _entrada(game, _checa_plataforma(plat))
    if e["manual"]:
        return False
    if existe is not None:
        e["existe"] = bool(existe)
    if gb is not None:
        e["gb"] = _gb(gb)
    for k in ("edicao", "lojas"):
        if k in extra:
            if extra[k]:
                e[k] = extra[k]
            else:
                e.pop(k, None)
    return True


def aplicar_pesquisa(game: dict, resultado: dict) -> int:
    """Grava no card o resultado da pesquisa do F2 (IGDB). Nunca toca no manual; nunca derruba
    uma plataforma que a fonte do próprio card prova. Devolve quantas plataformas mudaram."""
    provadas = {plataforma_da_fonte(f) for f in game.get("fontes", [])} - {None}
    antes = repr(game.get("onde_roda"))
    game["pesquisa"] = {"fonte": "igdb", "estado": resultado.get("estado"), "igdb_id": resultado.get("igdb_id"),
                        "igdb_nome": resultado.get("igdb_nome"), "confianca": resultado.get("confianca")}
    if resultado.get("estado") == "igdb":
        for plat, dados in (resultado.get("plataformas") or {}).items():
            existe = bool(dados.get("existe"))
            if plat in provadas and not existe:
                existe = True
            pesquisa(game, plat, existe=existe, gb=dados.get("gb"),
                     edicao=dados.get("edicao"), lojas=dados.get("lojas"))
    inferir(game)
    return int(antes != repr(game.get("onde_roda")))


def inferir(game: dict) -> int:
    """Marca como existente as plataformas provadas pelas fontes do card (sem tocar no manual)."""
    n = 0
    for f in game.get("fontes", []):
        plat = plataforma_da_fonte(f)
        if not plat:
            continue
        e = _entrada(game, plat)
        if not e["manual"] and e["existe"] is not True:
            e["existe"] = True
            n += 1
    return n


def quero_jogar(game: dict) -> dict:
    game["jogar"] = {"estado": "quero", "plataforma": None, "loja": None}
    return game["jogar"]


def tenho_em(game: dict, plat: str, loja: str | None = None) -> dict:
    """"Baixei/comprei em…": no PC a loja é obrigatória. No celular grava a fonte de posse `celular` (compra na loja do
    celular), que é o que a regra de situação conta como "tenho"; `onde_roda` não muda."""
    _checa_posse(plat)
    loja = (loja or "").strip() or None
    if plat == "pc" and not loja:
        raise ValueError("no PC informe a loja (Steam, Epic, GOG...)")
    if plat != "pc":
        loja = None
    if plat == CELULAR:
        fontes = game.setdefault("fontes", [])
        if CELULAR not in fontes:
            fontes.append(CELULAR)
    else:
        e = _entrada(game, plat)
        if not e["manual"]:
            e["existe"] = True
    game["jogar"] = {"estado": "tenho", "plataforma": plat, "loja": loja}
    return game["jogar"]


def estado(game: dict) -> dict:
    return game.get("jogar") or {"estado": None, "plataforma": None, "loja": None}


def tem_posse_oficial(game: dict) -> bool:
    """Fonte de posse em loja oficial (Steam, Xbox, PSN, Switch, Heroic = GOG/Epic/Amazon…): qualquer fonte que
    não seja `wishlist:*` nem `rom:*`."""
    return any(not f.startswith(("wishlist:", "rom:")) for f in game.get("fontes", []))


# --- ROM só conta como posse se o arquivo existe (30/11/2026) ----------------------------------------------
# Índice {código do sistema: {chaves normalizadas}} do que existe no Drive (cache/heavy_catalog.json) e no PC
# (roms_root/<sistema>). `None` = ainda não carregado; carregado sob demanda e renovado quando os arquivos mudam.
_INDICE_ROMS: dict | None = None
_INDICE_ASSINATURA: tuple | None = None
_INDICE_ERRO: str | None = None  # o índice é pedido card a card: o mesmo erro vai ao log uma vez só


def indice_de_roms(catalogo: dict, locais: dict[str, list[str]] | None = None) -> dict[str, set[str]]:
    """Monta o índice a partir do catálogo do Drive ({código: [{"name","is_dir"}]}) e de nomes locais ({código: [arquivos]})."""
    from pathlib import Path
    from core import library as library_mod
    idx: dict[str, set[str]] = {}
    for code, itens in (catalogo or {}).items():
        for i in itens:
            stem = i["name"] if i.get("is_dir") else Path(i["name"]).stem
            idx.setdefault(code, set()).update(library_mod.rom_name_keys(stem, code))
    for code, nomes in (locais or {}).items():
        for n in nomes:
            idx.setdefault(code, set()).update(library_mod.rom_name_keys(Path(n).stem, code))
    return idx


def usar_indice_roms(indice: dict | None) -> None:
    """Fixa o índice (testes e jobs que já o têm). `None` volta ao carregamento sob demanda."""
    global _INDICE_ROMS, _INDICE_ASSINATURA
    _INDICE_ROMS, _INDICE_ASSINATURA = indice, None


def _carregar_indice() -> dict | None:
    """Índice real (catálogo do Drive + ROMs do PC); None se não der para saber (sem catálogo): aí todas contam como presentes."""
    global _INDICE_ROMS, _INDICE_ASSINATURA, _INDICE_ERRO
    from pathlib import Path
    if _INDICE_ROMS is not None and _INDICE_ASSINATURA is None:
        return _INDICE_ROMS  # índice fixado por `usar_indice_roms`
    cat = Path(__file__).parent.parent / "cache" / "heavy_catalog.json"
    try:
        import retrosync
        from core import heavy_roms as heavy_mod, playlist as playlist_mod, sortear as sortear_mod
        cfg = retrosync.load_config()
        raiz = Path(cfg["pc"]["roms_root"]).expanduser()
        assinatura = (cat.stat().st_mtime_ns, tuple(sorted((d.name, d.stat().st_mtime_ns) for d in raiz.iterdir() if d.is_dir())))
        if _INDICE_ROMS is not None and _INDICE_ASSINATURA == assinatura:
            return _INDICE_ROMS
        locais = {c: playlist_mod.list_local_names(c, raiz, i.get("exts", [])) for c, i in cfg["systems"].items()}
        for c, i in heavy_mod.load_heavy_systems(cfg).items():
            locais.setdefault(c, playlist_mod.list_local_names(c, raiz, i.get("exts", [])))
        _INDICE_ROMS = indice_de_roms(sortear_mod.load_heavy_catalog(cat), locais)
        _INDICE_ASSINATURA = assinatura
        return _INDICE_ROMS
    except Exception as error:
        if repr(error) != _INDICE_ERRO:
            _INDICE_ERRO = repr(error)
            logging.getLogger("pyretro").warning("índice de ROMs não atualizado; vale o anterior", exc_info=True)
        return _INDICE_ROMS


def _chaves_do_card(game: dict) -> set[str]:
    from core import covers as covers_mod
    nomes = [game.get("nome"), *(game.get("nomes_alt") or [])]
    for e in game.get("edicoes") or []:
        reg = e.get("registro") or {}
        nomes += [e.get("nome"), reg.get("nome"), *(reg.get("nomes_alt") or [])]
    return {covers_mod.normalize(n) for n in nomes if n}


def roms_sem_arquivo(game: dict, indice: dict | None = None) -> list[str]:
    """Fontes `rom:<sistema>` de sistema **fora do retrô** cujo arquivo não existe no Drive nem no PC.
    Retrô nunca entra aqui (fica no Drive). Sem índice disponível devolve [] (não dá para provar a falta)."""
    indice = indice if indice is not None else _carregar_indice()
    if indice is None:
        return []
    chaves = _chaves_do_card(game)
    return [f for f in game.get("fontes", []) if f.startswith("rom:") and f[4:] not in SISTEMAS_RETRO
            and not (chaves & indice.get(f[4:], set()))]


def limpar_roms_sem_arquivo(library: dict, indice: dict | None = None, incluir_sem_estado: bool = False) -> list[dict]:
    """Retira a fonte `rom:<sistema>` (e a `rom` das edições) de todo card fora do retrô cujo arquivo não existe,
    e reaplica a regra de situação. Devolve [{"id","nome","de","para"}] dos cards mudados. Idempotente. Cards sem estado gravado ficam como estão, salvo `incluir_sem_estado` (decisão do Victor, 30/11/2026: viram quero)."""
    indice = indice if indice is not None else _carregar_indice()
    feitos = []
    if indice is None:
        return feitos
    for g in library.get("games", []):
        if eh_retro(g) or (estado(g)["estado"] is None and not incluir_sem_estado):
            continue  # sem estado gravado = ROM antiga fora de Biblioteca e Desejados: não mexer (virar quero inundaria os Desejados)
        faltam = roms_sem_arquivo(g, indice)
        edicoes_sem = []
        for e in g.get("edicoes") or []:
            rom = e.get("rom")
            if rom and str(rom).startswith("rom:") and rom[4:] not in SISTEMAS_RETRO:
                reg = e.get("registro") or {}
                nomes = {n for n in [e.get("nome"), reg.get("nome"), *(reg.get("nomes_alt") or [])] if n}
                from core import covers as covers_mod
                if not ({covers_mod.normalize(n) for n in nomes} & indice.get(rom[4:], set())):
                    edicoes_sem.append(e)
        if not faltam and not edicoes_sem:
            continue
        de = estado(g)["estado"]
        sistemas = sorted({f[4:] for f in faltam} | {e["rom"][4:] for e in edicoes_sem})
        g["fontes"] = [f for f in g.get("fontes", []) if f not in faltam]
        for e in edicoes_sem:
            e["rom"] = None
            e["fontes"] = [f for f in e.get("fontes", []) if not str(f).startswith("rom:") or f[4:] in SISTEMAS_RETRO]
        aplicar_regra(g)
        feitos.append({"id": g.get("id"), "nome": g.get("nome"), "de": de, "para": estado(g)["estado"], "sistemas": sistemas})
    return feitos


CATALOGO_PATH = None  # None = cache/heavy_catalog.json do projeto (os testes trocam)
CATALOGO_VELHO_DIAS = 7


def conferir_catalogo(mudados: list[dict], indice: dict | None = None, agora: float | None = None) -> dict:
    """Antes de tirar `rom:` em lote (1.19): de quando é o catálogo do Drive e o que dele parece não confiável.
    Um catálogo velho, ou um sistema sem nada no Drive nem no PC (job que falhou no meio, Drive fora do ar),
    faria dezenas de cards perderem a ROM de uma vez. Devolve {"data", "dias", "avisos"}; avisos vazios = pode aplicar."""
    import time
    from datetime import datetime
    from pathlib import Path
    caminho = Path(CATALOGO_PATH) if CATALOGO_PATH else Path(__file__).parent.parent / "cache" / "heavy_catalog.json"
    indice = indice if indice is not None else (_carregar_indice() or {})
    avisos, data, dias = [], None, None
    try:
        mtime = caminho.stat().st_mtime
    except OSError:
        avisos.append("o catálogo do Drive nunca foi gerado: atualize o catálogo antes")
    else:
        data = datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M")
        dias = round(((agora or time.time()) - mtime) / 86400, 1)
        if dias > CATALOGO_VELHO_DIAS:
            avisos.append(f"o catálogo do Drive é de {data} ({dias:g} dias): atualize o catálogo antes")
    for code in sorted({s for m in mudados for s in m.get("sistemas", [])}):
        if not indice.get(code):
            avisos.append(f"{code}: nada no catálogo do Drive nem no PC; um catálogo que falhou no meio daria o mesmo resultado")
    return {"data": data, "dias": dias, "avisos": avisos}


def tem_rom_com_arquivo(game: dict) -> bool:
    """Alguma fonte `rom:*` que conta como posse: retrô, ou outro sistema com o arquivo no Drive/PC."""
    roms = [f for f in game.get("fontes", []) if f.startswith("rom:")]
    return bool(roms) and len(roms_sem_arquivo(game)) < len(roms)


def estado_regra(game: dict) -> tuple[str, str]:
    """Regra do Victor (29/11/2026): ("tenho"|"quero"|"joguei", motivo).

    tenho = (1) fonte de posse em loja oficial, (2) ROM (`rom:*`) **com o arquivo existindo** no Drive ou no PC, ou (3) Jogando (iniciado e não finalizado).
    joguei = finalizado sem posse e sem ROM: situação própria, fora de "Quero" e dos Desejados; aparece só em "Finalizado".
    quero = todo o resto (só `wishlist:*` ou nenhuma fonte), inclusive cards criados nas unificações."""
    if tem_posse_oficial(game):
        return "tenho", "loja oficial"
    if tem_rom_com_arquivo(game):
        return "tenho", "ROM (arquivo no Drive ou no PC)"
    if game.get("iniciado") and not game.get("finalizado"):
        return "tenho", "jogando"
    if game.get("finalizado"):
        return "joguei", "finalizado sem posse e sem ROM (emprestado, Game Pass…): nem tenho nem quero"
    return "quero", "sem posse, sem ROM e fora de Jogando"


def plataforma_da_posse(game: dict) -> str | None:
    """Plataforma moderna de um card que passa a ser "tenho" (fonte de posse; senão a do jogar/única existente)."""
    for f in game.get("fontes", []):
        if not f.startswith(("wishlist:", "rom:")):
            plat = plataforma_da_fonte(f) or ("ps4" if f.startswith("psn") else None)
            if plat:
                return plat
    j = game.get("jogar") or {}
    if j.get("plataforma") in PLATAFORMAS:
        return j["plataforma"]
    ex = existentes(game)
    if ex:
        return ex[0]
    return CELULAR if CELULAR in game.get("fontes", []) else None


def mudanca_regra(game: dict) -> tuple[str, str] | None:
    """(novo estado, motivo) se o card muda de lado pela regra; None se já está certo ou é retrô (sem `jogar`).
    Sem exceção manual: "tenho" sem loja oficial, ROM nem Jogando vira quero (decisão do Victor, 29/11/2026)."""
    if eh_retro(game):
        return None
    novo, motivo = estado_regra(game)
    atual = estado(game)["estado"]
    if novo == atual:
        return None
    if atual is None and novo == "quero" and roms_sem_arquivo(game) and all(f.startswith("rom:") for f in game.get("fontes", [])):
        return None  # ROM antiga sem arquivo e sem estado gravado (nunca esteve em Biblioteca nem Desejados): não vira desejo sozinha
    if novo == "tenho" and plataforma_da_posse(game) is None:
        return None
    return novo, motivo


def estado_efetivo(game: dict) -> str | None:
    """Estado pela regra: o novo se o card muda de lado, senão o gravado."""
    m = mudanca_regra(game)
    return m[0] if m else estado(game)["estado"]


def jogar_efetivo(game: dict) -> dict | None:
    """O `jogar` que a regra daria ao card, sem mexer nele; None se nada muda (vale o gravado)."""
    if not mudanca_regra(game):
        return None
    copia = {**game, "jogar": dict(estado(game)), "onde_roda": copy.deepcopy(game.get("onde_roda") or {})}
    aplicar_regra(copia)
    return copia["jogar"]


def aplicar_regra(game: dict) -> str | None:
    """Aplica `mudanca_regra` no card (usado pela migração); devolve o novo estado ou None."""
    m = mudanca_regra(game)
    if not m:
        return None
    novo = m[0]
    if novo == "quero":
        quero_jogar(game)
    elif novo == "joguei":
        game["jogar"] = {"estado": "joguei", "plataforma": None, "loja": None}
    else:
        plat = plataforma_da_posse(game)
        posse = _fonte_de_posse(game)
        tenho_em(game, plat, (posse[1] if posse and posse[0] == "pc" else None) or ("Steam" if plat == "pc" else None))
    return novo


def existentes(game: dict) -> list[str]:
    """Plataformas em que o jogo existe, na ordem de prioridade."""
    mapa = game.get("onde_roda") or {}
    return [p for p in PLATAFORMAS if (mapa.get(p) or {}).get("existe") is True]


def tenhos(game: dict) -> list[dict]:
    """Onde o Victor tem o jogo, a partir das fontes de posse (e do "tenho em…" marcado):
    [{"plataforma": "switch"|"ps4"|"xbox"|"pc"|"switch2"|"celular", "loja": "Steam"|None, "rotulo": "Switch"|"Steam"|...}]."""
    achados: list[tuple] = []
    for f in game.get("fontes", []):
        if f.startswith("wishlist:") or f.startswith("rom:"):
            continue
        plat = CELULAR if f == CELULAR else plataforma_da_fonte(f)
        if plat:
            achados.append((plat, (_LOJAS_PC.get(f) or f.split(":", 1)[-1].title()) if plat == "pc" else None))
    j = game.get("jogar") or {}
    if j.get("estado") == "tenho" and (j.get("plataforma") in PLATAFORMAS or j.get("plataforma") == CELULAR):
        achados.append((j["plataforma"], j.get("loja") if j["plataforma"] == "pc" else None))
    ordem = (*PLATAFORMAS, CELULAR)
    vistos, out = set(), []
    for plat, loja in sorted(achados, key=lambda a: ordem.index(a[0])):
        if (plat, loja) in vistos:
            continue
        vistos.add((plat, loja))
        out.append({"plataforma": plat, "loja": loja, "rotulo": loja if plat == "pc" and loja else rotulo_plataforma(plat)})
    return out


# Vias do "joguei em…" (11/12/2026: pirata, grátis e emulação). Mesma lista em tv/state.js e OndeRoda.kt.
VIAS = ("emprestimo", "assinatura", "demo", "pirata", "gratis", "emulacao")
VIAS_ROTULO = {"emprestimo": "empréstimo", "assinatura": "assinatura", "demo": "demo", "pirata": "pirata", "gratis": "grátis",
               "emulacao": "emulação"}


def plataformas_joguei() -> tuple[str, ...]:
    """Onde dá para ter jogado: as plataformas de `onde_roda`, Xbox 360, celular e os sistemas da tela Sistemas
    (core/consoles.FILTRO_CODES: PS, PS2, PSP, NDS e os retrô SFC, GB, ARCADE…)."""
    from core import consoles as consoles_mod
    return (*PLATAFORMAS, *EXTRAS_JOGUEI, *(c for c, _ in consoles_mod.SISTEMAS), *(c for c, _ in consoles_mod.RETRO))


def rotulo_plataforma(plat: str) -> str:
    """Rótulo de uma plataforma de `tenho em`/`joguei em` ("Xbox Series S", "Celular", "Master System"…); desconhecida = o código."""
    if plat in ROTULOS:
        return ROTULOS[plat]
    if plat in EXTRAS_JOGUEI:
        return EXTRAS_JOGUEI[plat]
    from core import consoles as consoles_mod
    return dict(consoles_mod.SISTEMAS + consoles_mod.RETRO).get(plat, str(plat))


def joguei_em(game: dict) -> list[dict]:
    """Onde o Victor jogou sem ter o jogo ali: [{plataforma, loja, via, servico}] (via: uma de `VIAS`)."""
    return [dict(e) for e in game.get("joguei_em") or []]


def marcar_joguei(game: dict, plat: str, via: str, loja: str | None = None, servico: str | None = None) -> list[dict]:
    """"Joguei em…" sem posse: empréstimo, assinatura (Game Pass, PS Plus, Switch Online, Play Pass…), demo, cópia pirata,
    jogo grátis da loja ou ROM emulada (sem ROM no acervo). A plataforma vem de `plataformas_joguei`. O progresso fica no card."""
    if plat not in plataformas_joguei():
        raise ValueError(f"plataforma desconhecida: {plat}")
    if via not in VIAS:
        raise ValueError("via deve ser " + ", ".join(VIAS))
    loja = (loja or "").strip() or None if plat == "pc" else None
    servico = (servico or "").strip() or None
    lista = [e for e in game.get("joguei_em") or [] if (e["plataforma"], e.get("loja")) != (plat, loja)]
    lista.append({"plataforma": plat, "loja": loja, "via": via, "servico": servico})
    game["joguei_em"] = lista
    return lista


def tirar_joguei(game: dict, plat: str, loja: str | None = None) -> list[dict]:
    loja = (loja or "").strip() or None if plat == "pc" else None
    game["joguei_em"] = [e for e in game.get("joguei_em") or [] if (e["plataforma"], e.get("loja")) != (plat, loja)]
    return game["joguei_em"]


def rotulo_joguei(e: dict) -> str:
    base = e.get("loja") if e["plataforma"] == "pc" and e.get("loja") else rotulo_plataforma(e["plataforma"])
    detalhe = e.get("servico") or VIAS_ROTULO.get(e.get("via"), "")
    return f"{base} ({detalhe})" if detalhe else base


def _fonte_de_posse(game: dict):
    """(plataforma, loja) da primeira fonte de posse não retrô, ou None."""
    for f in game.get("fontes", []):
        if f.startswith("wishlist:") or f.startswith("rom:"):
            continue
        plat = plataforma_da_fonte(f)
        if plat:
            return plat, (_LOJAS_PC.get(f) or f.split(":", 1)[-1].title()) if plat == "pc" else None
    return None


# Sistemas que ficam no Drive (plano de 27/11/2026). PS1, PS2, PSP, DS, 3DS, GameCube e Wii têm ROM,
# mas saem do Drive e entram na lista "onde jogar".
SISTEMAS_RETRO = {"FC", "SFC", "MD", "SMS", "GG", "GB", "GBC", "GBA", "N64", "PCE", "PCECD", "ARCADE"}


def eh_retro(game: dict) -> bool:
    return any(f.startswith("rom:") and f[4:] in SISTEMAS_RETRO for f in game.get("fontes", []))


def migrar_game(game: dict) -> bool:
    """Preenche `onde_roda`/`jogar` de um card antigo. Idempotente; nunca sobrescreve o manual."""
    antes = (repr(game.get("onde_roda")), repr(game.get("jogar")))
    if eh_retro(game):
        return False
    inferir(game)
    if not game.get("jogar"):
        posse = _fonte_de_posse(game)
        if posse:
            game["jogar"] = {"estado": "tenho", "plataforma": posse[0], "loja": posse[1]}
        elif game.get("fontes") and all(f.startswith("wishlist:") for f in game["fontes"]):
            quero_jogar(game)
    return antes != (repr(game.get("onde_roda")), repr(game.get("jogar")))


def _norm(nome: str) -> str:
    from core.library import _wishlist_key
    return _wishlist_key(nome)


def _so_desejo(g: dict) -> bool:
    f = g.get("fontes") or []
    return bool(f) and all(x.startswith("wishlist:") for x in f)


def grupos_repetidos(library: dict) -> list[list[dict]]:
    """Cards só de desejo com o mesmo nome em listas diferentes.

    Switch × Switch 2 nunca juntam (pode ser remake/edição à parte)."""
    por_nome: dict[str, list[dict]] = {}
    for g in library.get("games", []):
        if _so_desejo(g):
            por_nome.setdefault(_norm(g["nome"]), []).append(g)
    out = []
    for lista in por_nome.values():
        if len(lista) < 2:
            continue
        fontes = [set(g["fontes"]) for g in lista]
        if any("wishlist:switch" in a and "wishlist:switch2" in b for a in fontes for b in fontes):
            continue
        out.append(lista)
    return out


_CAMPOS_VAZIOS = ("genero", "subgenero", "sinopse", "lancamento", "desenvolvedora", "capa", "observacoes",
                  "tempo", "nota", "data_final", "meta")


def juntar(library: dict, manter_id: str, descartar_id: str) -> dict:
    """Funde `descartar` em `manter`: une fontes/apelidos/onde_roda, herda sessões e marcas (core/fusao.py), completa
    campos vazios e reaplica a regra de situação. Não absorve card já unificado (edições ou coleção)."""
    from core import fusao
    jogos = library["games"]
    a = next((g for g in jogos if g["id"] == manter_id), None)
    b = next((g for g in jogos if g["id"] == descartar_id), None)
    if a is None or b is None or a is b:
        raise ValueError("ids inválidos para juntar")
    if fusao.unificado(b):
        raise ValueError(f"'{b['nome']}' é coleção ou versão unificada: ele tem que ser o card que fica")
    fusao.herdar(a, b)
    if not a.get("sinopse") and b.get("sinopse") and b.get("sinopse_lingua"):
        a["sinopse_lingua"] = b["sinopse_lingua"]
    for f in b.get("fontes", []):
        if f not in a["fontes"]:
            a["fontes"].append(f)
    alt = a.setdefault("nomes_alt", [])
    for n in [b["nome"], *b.get("nomes_alt", [])]:
        if n != a["nome"] and n not in alt:
            alt.append(n)
    fusao.completar(a, b, _CAMPOS_VAZIOS)
    fusao.unir_marcas(a, b)
    for plat, eb in (b.get("onde_roda") or {}).items():
        ea = _entrada(a, plat)
        if eb.get("manual") and not ea["manual"]:
            ea.update(eb)
        elif not ea["manual"]:
            if ea["existe"] is None:
                ea["existe"] = eb.get("existe")
            if ea["gb"] is None:
                ea["gb"] = eb.get("gb")
    if not a.get("jogar") and b.get("jogar"):
        a["jogar"] = b["jogar"]
    jogos.remove(b)
    aplicar_regra(a)
    return a


def juntar_repetidos(library: dict, aplicar: bool = True) -> list[dict]:
    """Junta os grupos de `grupos_repetidos`; devolve o que foi (ou seria) fundido."""
    from core import fusao
    feitos = []
    for lista in grupos_repetidos(library):
        # Mantém o card que tem mais campos preenchidos (nota/capa/sinopse), depois o primeiro.
        # Card já unificado é sempre o que fica; um segundo unificado no grupo não é absorvido.
        lista = sorted(lista, key=lambda g: (not fusao.unificado(g), -sum(1 for c in _CAMPOS_VAZIOS if g.get(c) not in (None, "", False))))
        base = lista[0]
        for outro in (g for g in lista[1:] if not fusao.unificado(g)):
            feitos.append({"manteve": base["id"], "juntou": outro["id"], "nome": base["nome"]})
            if aplicar:
                juntar(library, base["id"], outro["id"])
    return feitos


def migrar(library: dict, aplicar: bool = True) -> dict:
    """Migração única (e repetível): junta repetidos, infere plataformas, define quero/tenho."""
    juntados = juntar_repetidos(library, aplicar)
    tocados = 0
    if aplicar:
        for g in library["games"]:
            if migrar_game(g):
                tocados += 1
    return {"juntados": juntados, "atualizados": tocados}


# --- F4: o que falta nas wishlists de preço (Steam e Xbox) -----------------------------------------
# Não há API para escrever wishlist: o PyRetro só lista, o Victor adiciona à mão.
LISTAS_PRECO = {"steam": ("pc", "wishlist:steam", ("steam",), "Steam"), "xbox": ("xbox", "wishlist:xbox", ("xbox",), "Xbox")}


_PREFIXOS_RETRO = ("acaneogeo", "arcadearchives")   # comparados sem espaço nem hífen


def _colecao_so_retro(g: dict) -> bool:
    """Coleção (`tipo_card == "colecao"`) cujas entradas são todas de ROM (retrô ou sistemas antigos)."""
    if g.get("tipo_card") != "colecao":
        return False
    itens = [e for e in g.get("edicoes") or [] if e.get("tipo") == "item"]
    return bool(itens) and all(str(e.get("rom") or "").startswith("rom:") for e in itens)


def fora_da_lista_moderna(g: dict) -> bool:
    """Regra de 29/11/2026: "falta na wishlist" é só de jogo moderno. Fora: ACA Neo Geo / Arcade Archives,
    cards com fonte `rom:*` (PS1, PS2, retrô…), coleções só de retrô e jogos que já existem no PS4 ou no Switch."""
    if "".join(c for c in g.get("nome", "").lower() if c.isalnum()).startswith(_PREFIXOS_RETRO):
        return True
    if any(f.startswith("rom:") for f in g.get("fontes") or []) or _colecao_so_retro(g):
        return True
    onde = g.get("onde_roda") or {}
    return any((onde.get(p) or {}).get("existe") is True for p in ("ps4", "switch"))


def faltam_na_wishlist(library: dict, loja: str) -> list[str]:
    """Nomes dos cards que existem na plataforma da loja, ainda não são dele e não estão na wishlist dela."""
    if loja not in LISTAS_PRECO:
        raise ValueError(f"loja desconhecida: {loja}")
    plat, marca, posse, _ = LISTAS_PRECO[loja]
    nomes = []
    for g in library.get("games", []):
        if g.get("oculto") or eh_retro(g) or fora_da_lista_moderna(g):
            continue
        fontes = g.get("fontes") or []
        if marca in fontes or any(f in fontes for f in posse):
            continue
        if estado(g)["estado"] == "tenho":
            continue
        if (g.get("onde_roda") or {}).get(plat, {}).get("existe") is True:
            nomes.append(g["nome"])
    return sorted(set(nomes), key=str.lower)


def texto_faltam(loja: str, nomes: list[str]) -> str:
    return f"# Falta na wishlist da {LISTAS_PRECO[loja][3]} ({len(nomes)} jogos): adicione à mão\n" + "".join(n + "\n" for n in nomes)
