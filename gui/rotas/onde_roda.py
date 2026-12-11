"""Rotas de onde_roda (antes na cadeia de `if` de gui/server.py). A trava de cada rota está no decorador."""
from __future__ import annotations

from pathlib import Path
import copy

from core import library as library_mod
from core import onde_roda as onde_roda_mod

from rotas import rota, srv


@rota("POST", "/api/onde-roda/faltam-txt")
def onde_roda_faltam_txt(h, parts, query):
    # Grava as duas listas em TXT na pasta de downloads (~/Downloads), uma por loja.
    cfg = srv.load_config()
    library = library_mod.load_library(Path(cfg["pc"]["library_root"]).expanduser() / "library.json")
    destino = Path(cfg["pc"].get("downloads_dir", "~/Downloads")).expanduser()
    destino.mkdir(parents=True, exist_ok=True)
    arquivos = {}
    for loja in onde_roda_mod.LISTAS_PRECO:
        nomes = onde_roda_mod.faltam_na_wishlist(library, loja)
        alvo = destino / f"falta-na-wishlist-{loja}.txt"
        alvo.write_text(onde_roda_mod.texto_faltam(loja, nomes), encoding="utf-8")
        arquivos[loja] = {"arquivo": alvo.name, "total": len(nomes)}
    return h._json({"ok": True, "pasta": str(destino), "arquivos": arquivos})


@rota("POST", "/api/onde-roda", prefixo=True, partes=3, travas=("biblioteca",))
def onde_roda_x(h, parts, query):
    # Onde o jogo roda e onde o Victor o tem (core/onde_roda.py, plano de 27/11/2026).
    body = h._read_json_body()
    cfg = srv.load_config()
    library_path = Path(cfg["pc"]["library_root"]).expanduser() / "library.json"
    library = library_mod.load_library(library_path)
    acao = parts[2]
    try:
        if acao == "migrar":
            aplicar = bool(body.get("apply"))
            r = onde_roda_mod.migrar(library, aplicar)
            if aplicar:
                library_mod.save_library(library_path, library)
            return h._json({"ok": True, "aplicado": aplicar, **r})
        if acao == "unificar":
            # F2b: aplica (ou simula) grupos da proposta de unificação de edições (core/edicoes.py).
            from core import edicoes as edicoes_mod
            aplicar = bool(body.get("apply"))
            feitos = edicoes_mod.aplicar_proposta(library, body.get("grupos") or [], aplicar)
            if aplicar:
                library_mod.save_library(library_path, library)
            return h._json({"ok": True, "aplicado": aplicar, "grupos": feitos})
        if acao == "reparar-edicoes":
            # Corrige `edicoes` já gravadas (plataforma original, sem '#id' cru, sem repetidos): core/edicoes.reparar_edicoes.
            # Corpo: {"filhos": {id_do_card: [jogos do IGDB com release_dates]}, "apply": bool}.
            from core import edicoes as edicoes_mod
            aplicar = bool(body.get("apply"))
            filhos = body.get("filhos") or {}
            mudados = []
            for g in library["games"]:
                if g.get("edicoes") and edicoes_mod.reparar_edicoes(g if aplicar else copy.deepcopy(g), filhos.get(g["id"])):
                    mudados.append(g["nome"])
            if aplicar and mudados:
                library_mod.save_library(library_path, library)
            return h._json({"ok": True, "aplicado": aplicar, "mudados": mudados})
        if acao == "retro-moderno":
            # Retrô com versão moderna (28/11/2026): cria o card moderno que falta e une o retrô dentro dele
            # (core/edicoes.aplicar_retro_moderno). `ports`: nota "port de fã - única maneira" em cards retrô que ficam.
            from core import edicoes as edicoes_mod
            aplicar = bool(body.get("apply"))
            alvo = library if aplicar else copy.deepcopy(library)
            feitos = edicoes_mod.aplicar_retro_moderno(alvo, body.get("grupos") or [], False)
            if aplicar:
                feitos = edicoes_mod.aplicar_retro_moderno(library, body.get("grupos") or [], True)
            notas = 0
            for p in body.get("ports") or []:
                g = next((x for x in library["games"] if x["id"] == p.get("id")), None)
                if g is not None and aplicar:
                    g["port_de_fa"] = {k: p.get(k) for k in ("projeto", "url", "precisa_rom")}
                    notas += 1
            if aplicar:
                library_mod.save_library(library_path, library)
            return h._json({"ok": True, "aplicado": aplicar, "grupos": feitos, "notas_port": notas})
        if acao in ("limpar-roms", "ajustar"):
            # Reparos de dados da auditoria (28/11/2026). limpar-roms: zera `rom` de entradas de `edicoes` cujo arquivo
            # saiu do Drive ({"presentes": {código: [nomes]}}). ajustar: {"ajustes": [{"id","set","del"}]}, só campos de AJUSTAVEIS.
            from core import edicoes as edicoes_mod
            aplicar = bool(body.get("apply"))
            alvo = library if aplicar else copy.deepcopy(library)
            mudados = []
            if acao == "limpar-roms":
                for g in alvo["games"]:
                    if g.get("edicoes") and (m := edicoes_mod.limpar_roms_ausentes(g, body.get("presentes") or {})):
                        mudados.append({"card": g["nome"], "entradas": m})
            else:
                por = {g["id"]: g for g in alvo["games"]}
                for aj in body.get("ajustes") or []:
                    if aj.get("id") not in por:
                        raise ValueError(f"card desconhecido: {aj.get('id')}")
                    edicoes_mod.ajustar_card(por[aj["id"]], aj)
                    mudados.append({"card": por[aj["id"]]["nome"]})
            if aplicar and mudados:
                library_mod.save_library(library_path, library)
            return h._json({"ok": True, "aplicado": aplicar, "mudados": mudados})
        if acao == "rom-sem-arquivo":
            # 30/11/2026: ROM só é posse se o arquivo existe. Tira a fonte `rom:` (e a `rom` das edições) dos cards fora do
            # retrô sem arquivo no Drive/PC e reaplica a regra de situação. {"apply": bool}.
            aplicar = bool(body.get("apply"))
            alvo = library if aplicar else copy.deepcopy(library)
            mudados = onde_roda_mod.limpar_roms_sem_arquivo(alvo, incluir_sem_estado=bool(body.get("incluir_sem_estado")))
            # 1.19: a prévia diz de quando é o catálogo; com catálogo velho ou sistema vazio o apply só vai com "forcar".
            catalogo = onde_roda_mod.conferir_catalogo(mudados)
            if aplicar and mudados and catalogo["avisos"] and not body.get("forcar"):
                return h._json({"ok": False, "error": "catálogo do Drive pouco confiável para tirar ROMs; nada foi mudado",
                                "catalogo": catalogo, "mudados": mudados}, 409)
            if aplicar and mudados:
                library_mod.save_library(library_path, library)
            return h._json({"ok": True, "aplicado": aplicar, "mudados": mudados, "catalogo": catalogo})
        if acao == "apagar":
            # Retirada de cards de ROM já decidida pelo Victor (ex.: N64 com versão nativa no Switch). Só apaga
            # card cuja única fonte é `rom:` e que não tem progresso; o resto volta como recusado.
            from core.edicoes import CAMPOS_PROGRESSO
            apagados, recusados = [], []
            for gid in body.get("ids") or []:
                g = next((x for x in library["games"] if x["id"] == gid), None)
                if g is None or any(not str(f).startswith("rom:") for f in g.get("fontes") or []) \
                        or any(g.get(k) for k in CAMPOS_PROGRESSO if k not in ("iniciado", "fontes")):
                    # `fontes` entrou em CAMPOS_PROGRESSO (edições) e já é conferida na linha de cima.
                    recusados.append(gid)
                elif library_mod.remove_game(library, gid):
                    apagados.append(gid)
            if apagados:
                library_mod.save_library(library_path, library)
            return h._json({"ok": True, "apagados": apagados, "recusados": recusados})
        if acao == "pesquisa":
            # F2: lote de resultados do IGDB ({"resultados": [{"id": ..., "estado": ..., "plataformas": {...}}]}).
            por_id = {g["id"]: g for g in library["games"]}
            mudou = 0
            ausentes = []
            for res in body.get("resultados") or []:
                alvo = por_id.get(res.get("id"))
                if alvo is None:
                    ausentes.append(res.get("id"))
                    continue
                mudou += onde_roda_mod.aplicar_pesquisa(alvo, res)
            library_mod.save_library(library_path, library)
            return h._json({"ok": True, "atualizados": mudou, "ausentes": ausentes})
        if acao == "juntar":
            onde_roda_mod.juntar(library, body.get("manter"), body.get("descartar"))
            library_mod.save_library(library_path, library)
            return h._json({"ok": True})
        alvo = next((g for g in library["games"] if g["id"] == body.get("id")), None)
        if alvo is None:
            return h._json({"error": "jogo desconhecido"}, 404)
        if acao == "set":
            r = onde_roda_mod.definir(alvo, body.get("plataforma"), body.get("existe"), body.get("gb"))
        elif acao == "reset":
            onde_roda_mod.desmarcar_manual(alvo, body.get("plataforma"))
            r = alvo.get("onde_roda", {})
        elif acao == "jogar":
            estado = body.get("estado")
            if estado == "quero":
                r = onde_roda_mod.quero_jogar(alvo)
            elif estado == "tenho":
                r = onde_roda_mod.tenho_em(alvo, body.get("plataforma"), body.get("loja"))
            elif estado == "joguei":
                r = alvo["jogar"] = {"estado": "joguei", "plataforma": None, "loja": None}
            else:
                return h._json({"error": "estado deve ser quero, tenho ou joguei"}, 400)
        elif acao == "joguei-em":
            # "Joguei em…" sem ter o jogo ali: empréstimo, assinatura (Game Pass, PS Plus, Switch Online) ou demo.
            if body.get("remover"):
                r = onde_roda_mod.tirar_joguei(alvo, body.get("plataforma"), body.get("loja"))
            else:
                r = onde_roda_mod.marcar_joguei(alvo, body.get("plataforma"), body.get("via"), body.get("loja"), body.get("servico"))
        else:
            return h._json({"error": "rota desconhecida"}, 404)
    except (ValueError, TypeError) as e:
        return h._json({"error": str(e)}, 400)
    library_mod.save_library(library_path, library)
    return h._json({"ok": True, "resultado": r, "onde_roda": alvo.get("onde_roda", {}), "jogar": alvo.get("jogar"), "joguei_em": alvo.get("joguei_em", [])})


# --- GET ---

@rota("GET", "/api/onde-roda/faltam")
def onde_roda_faltam(h, parts, query):
    # F4: o que falta nas wishlists de preço (Steam e Xbox); o Victor adiciona à mão.
    cfg = srv.load_config()
    library = library_mod.load_library(Path(cfg["pc"]["library_root"]).expanduser() / "library.json")
    return h._json({loja: onde_roda_mod.faltam_na_wishlist(library, loja) for loja in onde_roda_mod.LISTAS_PRECO})
