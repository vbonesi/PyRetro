"""Registro de um jogo da Biblioteca: id, nome normalizado, conversões de campo e tempo de jogo.

Saiu de core/library.py (4.2 da auditoria de 10/12/2026), que continua reexportando estes nomes."""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime

from core import nomes as nomes_mod


def _slug(nome: str, plataforma: str) -> str:
    base = unicodedata.normalize("NFKD", f"{nome} {plataforma}").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", base.lower()).strip("-")


def _normalize(nome: str) -> str:
    """Chave de loja (core/nomes.py): ™®©℠ saem antes do NFKD, senão o jogo duplicaria entre lojas."""
    return nomes_mod.palavras(nome)


def _or_none(v: str | None):
    v = (v or "").strip()
    return v or None


def _to_bool(v: str | None) -> bool:
    return (v or "").strip().upper() == "SIM"


def _to_float(v: str | None):
    v = (v or "").strip().replace(",", ".")
    try:
        return float(v)
    except ValueError:
        return None


def _to_iso_date(v: str | None):
    v = (v or "").strip()
    if not v:
        return None
    try:
        return datetime.strptime(v, "%d/%m/%Y").date().isoformat()
    except ValueError:
        return None


_TEMPO_RE = re.compile(r"^(\d+):(\d{2})(?::(\d{2}))?$")


def tempo_para_horas(valor: str | None) -> float:
    """`tempo` é texto livre digitado na tela ("31:40:00", HH:MM:SS) -
    converte pra horas (float) pra dar pra somar. Aceita também HH:MM
    sem segundos (achado 31/08 ao somar o campo pra estatística: 93 dos
    94 preenchidos eram HH:MM:SS exato, 1 só tinha HH:MM). Formato que
    não bate nenhum dos dois vira 0 - preferível a travar a soma inteira
    por um valor digitado errado."""
    if not valor:
        return 0.0
    m = _TEMPO_RE.match(valor.strip())
    if not m:
        return 0.0
    h, mi, s = m.group(1), m.group(2), m.group(3) or "0"
    return int(h) + int(mi) / 60 + int(s) / 3600


def segundos_de_tempo(valor) -> int:
    """`tempo` ("HH:MM:SS" ou "HH:MM") -> segundos; número conta como segundos; o que não se lê vale 0."""
    if isinstance(valor, (int, float)):
        return int(valor)
    try:
        h, m, *s = [int(float(x)) for x in str(valor).split(":")]
        return h * 3600 + m * 60 + (s[0] if s else 0)
    except (ValueError, TypeError):
        return 0


def segundos_para_tempo(seg: int) -> str:
    return f"{seg // 3600:02d}:{seg % 3600 // 60:02d}:{seg % 60:02d}"


def somar_tempos(a, b) -> str | None:
    """Soma dois valores do campo `tempo` como duração (nunca como texto). Sem nada legível, preserva o que houver."""
    total = segundos_de_tempo(a) + segundos_de_tempo(b)
    return segundos_para_tempo(total) if total else (a or b or None)


def normalizar_tempo(valor) -> str | None:
    """Valor digitado para `tempo` -> "HH:MM:SS" (vazio ou zero -> None). Recusa o que não for HH:MM ou HH:MM:SS
    (1.18: "31h" ou "abc" eram gravados e viravam 0 h nas estatísticas sem aviso)."""
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return segundos_para_tempo(int(valor)) if valor > 0 else None   # número conta como segundos
    texto = "" if valor is None else str(valor).strip()
    if not texto or texto == "0":
        return None
    m = _TEMPO_RE.match(texto)
    if not m or int(m.group(2)) > 59 or int(m.group(3) or 0) > 59:
        raise ValueError(f"tempo inválido: {texto!r} (use horas:minutos ou horas:minutos:segundos)")
    return segundos_para_tempo(segundos_de_tempo(texto)) if segundos_de_tempo(texto) else None


def minutos_para_tempo(minutos: int) -> str | None:
    """Inversa de tempo_para_horas - minutos (inteiro, como a Steam
    manda em playtime_forever) -> "HH:MM:00" no mesmo formato que o
    campo `tempo` já usa. None pra 0/negativo (jogo possuído mas nunca
    aberto - nada pra registrar, ver read_steam_library)."""
    if not minutos or minutos <= 0:
        return None
    h, m = divmod(int(minutos), 60)
    return f"{h:02d}:{m:02d}:00"


def _blank_game(nome: str, plataforma: str, game_id: str | None = None) -> dict:
    return {
        "id": game_id or _slug(nome, plataforma),
        "nome": nome,
        "plataforma": plataforma,
        "subgenero": None,
        "genero": None,
        "iniciado": False,
        "finalizado": False,
        "platinado": False,
        "nota": None,
        "savestate": False,
        "data_final": None,
        "tempo": None,
        "meta": None,
        "observacoes": None,
        "sinopse": None,
        "lancamento": None,
        "desenvolvedora": None,
        "capa": None,
        "fontes": [],
        # Nomes que este jogo JÁ TEVE (ver update_game) - a fonte
        # externa continua mandando o nome antigo, e o merge casa por
        # nome, então sem isso renomear pela tela faria o jogo voltar
        # como registro NOVO na próxima sincronização (achado do
        # usuário 28/08: "tem que manter de alguma maneira que o jogo
        # foi renomeado, para ele não aparecer de novo em novas
        # verificações").
        "nomes_alt": [],
        # Esconder da listagem sem apagar o registro (pedido do usuário
        # 28/08: jogo online tipo Black Desert, que está na conta mas
        # não faz sentido acompanhar). Nunca some do arquivo - mesmo
        # princípio de "nunca apaga nada sozinho" do resto do projeto.
        "oculto": False,
        # Onde o jogo existe entre as plataformas do Victor e o que ele "tem"
        # (ver core/onde_roda.py).
        "onde_roda": {},
        "jogar": None,
    }


def _unique_game_id(library: dict, nome: str, plataforma: str) -> str:
    """ID estável para um registro novo, sem colidir com a Biblioteca.

    Normalizar acentos/pontuação no slug é útil para URLs e nomes de capa,
    mas pode transformar dois títulos distintos na mesma chave. O sufixo só
    entra nesse caso raro; o id original continua legível e estável.
    """
    base = _slug(nome, plataforma) or "jogo"
    # ID de card absorvido (`ids_antigos`) continua ocupado: reusá-lo deixaria o alias ambíguo.
    existing = {i for g in library.get("games", []) for i in (g.get("id"), *(g.get("ids_antigos") or []))}
    if base not in existing:
        return base
    number = 2
    while f"{base}-{number}" in existing:
        number += 1
    return f"{base}-{number}"


def nomes_para_match(game: dict) -> list:
    """Nome atual + todos os nomes anteriores (`nomes_alt`) - é por
    esses que uma fonte externa pode reconhecer o registro. Ver
    update_game/merge_owned."""
    return [game["nome"], *game.get("nomes_alt", [])]


def remove_game(library: dict, game_id: str) -> bool:
    """Apaga um registro inteiro (diferente de `oculto`, que só some da
    listagem - aqui some do arquivo mesmo). Só faz sentido pra registro
    sem histórico de progresso pra perder de verdade: usado pelas
    rotinas de lista de desejos (`sync_wishlist` na Steam,
    `remove_from_wishlist` no botão do ✎) quando um item sai da lista e
    não sobra nenhuma outra fonte nele (pedido do usuário 11/09:
    "apagar da lista mesmo, ele já vai estar em outra fonte, logo não
    precisa desse histórico") - nunca chame isso pra jogo rastreado
    (ROM ou Biblioteca de posse de verdade)."""
    antes = len(library["games"])
    library["games"] = [g for g in library["games"] if g["id"] != game_id]
    return len(library["games"]) < antes


# Mesmo user-agent "de navegador" do read_xbox_library - o Cloudflare
# na frente do steamgriddb.com bloqueia a assinatura padrão do urllib
# (403 "error code: 1010") do mesmo jeito que faz com o xbl.io.
_BROWSER_USER_AGENT = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36")
