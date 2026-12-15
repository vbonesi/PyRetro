"""Listas de desejos (Steam, PSN, Xbox, Switch): acrescentar, sincronizar a da Steam, tirar e marcar comprado.

Saiu de core/library.py (4.2 da auditoria de 10/12/2026), que continua reexportando estes nomes."""
from __future__ import annotations

from core import nomes as nomes_mod
from core.biblioteca.registro import _blank_game, _unique_game_id, remove_game


# Fonte de posse equivalente a cada lista de desejos: "✅ Comprado"
# (botão do ✎ na aba Desejados, pedido do usuário 21/09) troca a marca
# de desejo por essa, e o jogo passa a contar como Biblioteca de
# verdade. É de propósito a MESMA fonte que a sincronização de posse de
# cada loja grava (ver read_steam_owned/read_psn_owned e `merge_owned`),
# pra próxima sincronização só confirmar o que já está lá em vez de
# criar um registro paralelo.
WISHLIST_FONTE_POSSE = {
    "wishlist:steam": "steam",
    "wishlist:psn": "psn",
    "wishlist:xbox": "xbox",
    # Switch (24/11/2026): "comprado" aqui é ter o dump na pasta do Drive, a mesma fonte que a leitura
    # das pastas NSW/NSW2 grava (`read_switch_library`/`read_switch2_library`).
    "wishlist:switch": "switch",
    "wishlist:switch2": "switch2",
}

WISHLIST_PLATAFORMA_POSSE = {
    "wishlist:steam": "Steam",
    "wishlist:psn": "PlayStation 4",
    "wishlist:xbox": "Xbox",
    "wishlist:switch": "Nintendo Switch",
    "wishlist:switch2": "Nintendo Switch 2",
}

# Listas digitadas à mão (só acrescentam) e a plataforma de cada registro novo. As do Switch vêm do bot
# de lançamentos que o Victor usa: jogos ainda por sair, às vezes já lançados.
WISHLIST_MANUAIS = {"psn": "PlayStation 4", "xbox": "Xbox", "switch": "Nintendo Switch", "switch2": "Nintendo Switch 2"}
WISHLIST_FONTES = ("steam", *WISHLIST_MANUAIS)
# Nas listas do Switch o nome casa só com registro da mesma plataforma: "Star Fox" do Switch 2 não é o do SNES.
WISHLIST_SO_DA_PLATAFORMA = {"wishlist:switch", "wishlist:switch2"}


def _wishlist_key(nome: str) -> str:
    """Edições e números ficam; "Standard Edition" sai do fim (core/nomes.py)."""
    return nomes_mod.chave_desejo(nome)


def add_to_wishlist(library: dict, fonte: str, plataforma: str, nomes: list) -> dict:
    """Acrescenta nomes a uma lista de desejos (`fonte` tipo
    "wishlist:steam"/"wishlist:psn"/"wishlist:xbox") sem NUNCA tirar
    nada: nome que já tem registro só ganha a marca da fonte, nome novo
    vira registro novo. Casa por nome normalizado, igual `merge_owned`
    (nome vigente antes de apelido, senão a lista recriaria um card já
    unificado) - lista de desejos não tem o problema de "nome igual,
    plataforma diferente" que ROM tem, então não precisa checar
    plataforma aqui (exceto Switch). Card tocado ganha `onde_roda` e,
    se ainda não tinha, `jogar`.

    É o caminho de PSN/Xbox, onde a lista é DIGITADA à mão: lá tratar o
    texto colado como "minha lista inteira agora é essa" apagou a lista
    duas vezes de verdade (incidente de 21/09: 3 nomes colados na PSN e
    1 no Xbox apagaram 154 registros; antes disso, 12/09, 125 do Xbox) -
    tirar da lista virou ação item a item, por `remove_from_wishlist` e
    `mark_wishlist_owned`. `sync_wishlist` (Steam, lista que vem da API
    e é confiavelmente completa) reaproveita isso aqui pra parte de
    adicionar."""
    from core import onde_roda as orr
    by_norm = {}
    for g in library["games"]:
        by_norm.setdefault(_wishlist_key(g["nome"]), []).append(g)
    for g in library["games"]:
        for apelido in g.get("nomes_alt", []):
            chave = _wishlist_key(apelido)
            if chave and chave not in by_norm:
                by_norm[chave] = [g]

    def plataformas(g):
        # A edição absorvida continua valendo como plataforma do card (o Switch que virou entrada de outro card).
        return {g["plataforma"], *((e.get("registro") or {}).get("plataforma") for e in g.get("edicoes") or [])}

    resultado = {"adicionados": 0, "ja_tinha": 0, "removidos": 0, "apagados": 0,
                 "novos_ids": []}

    for nome in nomes:
        norm = _wishlist_key(nome)
        existentes = by_norm.get(norm)
        if existentes and fonte in WISHLIST_SO_DA_PLATAFORMA:
            existentes = [g for g in existentes if plataforma in plataformas(g)]
        if existentes and fonte in ("wishlist:psn", "wishlist:steam"):
            # Desejo de PS4/Steam não entra num registro de ROM de outro console (Shadow of the Colossus do PS2 não é o remake
            # do PS4; o Battletoads da Steam, de 2020, não é a ROM de NES).
            existentes = [g for g in existentes if not any(f.startswith("rom:") for f in g["fontes"])]
        if existentes:
            alvo = existentes[0]
            if fonte not in alvo["fontes"]:
                alvo["fontes"].append(fonte)
                orr.migrar_game(alvo)
                resultado["adicionados"] += 1
                resultado["novos_ids"].append(alvo["id"])
            else:
                resultado["ja_tinha"] += 1
            continue
        novo = _blank_game(nome, plataforma, _unique_game_id(library, nome, plataforma))
        novo["fontes"].append(fonte)
        orr.migrar_game(novo)
        library["games"].append(novo)
        by_norm.setdefault(norm, []).append(novo)
        resultado["adicionados"] += 1
        resultado["novos_ids"].append(novo["id"])

    return resultado


def sync_wishlist(library: dict, fonte: str, plataforma: str, nomes_atuais: list) -> dict:
    """Sincroniza uma lista de desejos contra `nomes_atuais` (só a
    Steam, cuja lista vem da API ao vivo): acrescenta o que falta (ver
    `add_to_wishlist`) e **nunca apaga card nem tira marca**. Desde
    27/11/2026 o card é do Victor (nota, tempo, "onde jogar"): jogo que
    saiu da wishlist da Steam só entra em `saiu`, para o job avisar."""
    resultado = add_to_wishlist(library, fonte, plataforma, nomes_atuais)
    atuais_norm = {_wishlist_key(n) for n in nomes_atuais}
    vigentes: dict = {}
    for g in library["games"]:
        vigentes.setdefault(_wishlist_key(g["nome"]), set()).add(g["id"])

    def na_lista(g):
        # O apelido só segura o card se o nome não é o nome vigente de outro card: aí o desejo é daquele (revisão #7).
        if _wishlist_key(g["nome"]) in atuais_norm:
            return True
        return any(k in atuais_norm and not vigentes.get(k, set()) - {g["id"]}
                   for k in (_wishlist_key(n) for n in g.get("nomes_alt", [])))
    resultado["saiu"] = [{"id": g["id"], "nome": g["nome"]} for g in library["games"] if fonte in g["fontes"] and not na_lista(g)]
    return resultado


def remove_from_wishlist(library: dict, fonte: str, game_id: str) -> dict | None:
    """Tira UM jogo de UMA lista de desejos (botão "🗑 Tirar da lista"
    do ✎, na aba Desejados). Devolve None se o id não existe.

    Mesma regra de sempre: o registro só é apagado de verdade se não
    sobrar nenhuma outra fonte nele - jogo que também é posse real em
    outro lugar (ROM, Heroic, físico) sobrevive, só sem a marca de
    desejo."""
    alvo = next((g for g in library["games"] if g["id"] == game_id), None)
    if alvo is None:
        return None
    if fonte not in alvo["fontes"]:
        return {"removido": False, "apagado": False}
    alvo["fontes"].remove(fonte)
    apagado = False
    if not alvo["fontes"]:
        remove_game(library, game_id)
        apagado = True
    return {"removido": True, "apagado": apagado}


def mark_wishlist_owned(library: dict, fonte: str, game_id: str) -> dict | None:
    """"✅ Comprado": troca a marca de desejo pela fonte de posse
    equivalente (ver `WISHLIST_FONTE_POSSE`), então o jogo sai de
    Desejados e entra na Biblioteca guardando tudo que já tinha (capa,
    gênero, observações). Devolve None se o id não existe.

    Nunca apaga registro. Uma ação atrasada ou com ID errado não pode
    promover um jogo que não está na lista pedida."""
    alvo = next((g for g in library["games"] if g["id"] == game_id), None)
    if alvo is None:
        return None
    if fonte not in alvo["fontes"]:
        return None
    posse = WISHLIST_FONTE_POSSE.get(fonte)
    if not posse:
        raise ValueError(f"lista de desejos desconhecida: {fonte}")
    somente_desejos = all(f.startswith("wishlist:") for f in alvo["fontes"])
    alvo["fontes"].remove(fonte)
    ja_tinha = posse in alvo["fontes"]
    if not ja_tinha:
        alvo["fontes"].append(posse)
    # Desejos PSN usam plataforma genérica; compras manuais são de PS4.
    # Uma plataforma específica já registrada conserva sua identidade.
    if (somente_desejos and alvo["plataforma"] in ("PSN", "Steam", "Xbox")) or (
            fonte == "wishlist:psn" and alvo["plataforma"] == "PSN"):
        alvo["plataforma"] = WISHLIST_PLATAFORMA_POSSE[fonte]
    alinhar_jogar_com_posse(alvo)
    return {"fonte_posse": posse, "ja_tinha_posse": ja_tinha}


def alinhar_jogar_com_posse(game: dict) -> bool:
    """Quem tem fonte de posse não está mais em "quero": passa `jogar` para "tenho" na plataforma da posse
    (só quando o desejo era genérico ou da mesma plataforma). Devolve True se mudou."""
    from core import onde_roda as orr
    j = game.get("jogar") or {}
    if j.get("estado") != "quero":
        return False
    for t in orr.tenhos(game):
        if j.get("plataforma") in (None, t["plataforma"]):
            orr.tenho_em(game, t["plataforma"], t["loja"])
            return True
    return False
