"""Normalização de nomes de jogo num lugar só (4.4 da auditoria de 10/12/2026).

Antes havia oito variantes espalhadas (`library._normalize`, `library._wishlist_key`, `covers.normalize`,
`launchbox.normalize`, `mesmo_jogo.chave_forte`, `onde_igdb.norm`, `organize._norm`, `pc_games._norm`), cada uma
refazendo à sua maneira "sem acento, minúsculo, sem pontuação". Agora todas partem de `base` e só acrescentam o que é
delas. Os módulos antigos continuam com os mesmos nomes de função, chamando estas.

Cuidado: cada chave casa nomes guardados por ela (índices, apelidos, cache de capas). Mudar o que uma chave faz muda
o que casa. As diferenças que existiam entre elas (abaixo) foram mantidas de propósito e conferidas sobre todos os
nomes da Biblioteca e do catálogo em 11/12/2026:

- ™ e ℠: `base` troca por espaço (uma marca não separa nem junta palavras). `covers.normalize`, `launchbox` e
  `organize` faziam NFKD direto, que vira "tm"/"sm" grudado: `marcas=None` mantém isso para eles.
- `chave_forte` usava NFD, não NFKD (ligaduras e números sobrescritos somem em vez de virar letras): `forma="NFD"`.
- `chave_igdb` tira parênteses e colchetes e lê "&" como "and"; `chave_capa` tira só as etiquetas de região/disco
  conhecidas (ou qualquer parêntese, com `solta=True`), colchetes e artigos.
"""
from __future__ import annotations

import re
import unicodedata

MARCAS = re.compile("[™®©℠]")
_NAO_ALNUM = re.compile(r"[^a-z0-9]+")
ETIQUETAS_ROM = re.compile(
    r"\((usa|europe|japan|world|en|fr|de|es|it|nl|pt|rev\s*\d+|beta|proto"
    r"|virtual console|sample|disc\s*\d+|disk\s*\d+|track\s*\d+)[^)]*\)",
    re.IGNORECASE,
)
_COLCHETES = re.compile(r"\[[^\]]*\]")
_ARTIGOS = re.compile(r"\b(the|a|an|of|and|de|da|do|le|la)\b")
_SUFIXOS_EDICAO = re.compile(r"\b(complete|game of the year|goty|definitive|enhanced|premium|deluxe|ultimate|standard|"
                             r"special|gold|legacy|remastered|remaster|wild hunt|director s cut|edition|the)\b")


def sem_acento(texto: str, forma: str = "NFKD") -> str:
    """Só ASCII: acentos saem, letras compostas viram as simples ("ﬁ" → "fi" em NFKD)."""
    return unicodedata.normalize(forma, texto).encode("ascii", "ignore").decode()


def base(nome: str, marcas: str | None = " ", forma: str = "NFKD") -> str:
    """Minúsculo, sem acento; ™®©℠ trocados por `marcas` (None = deixar para a normalização, que faz ™ → "tm")."""
    nome = nome or ""
    if marcas is not None:
        nome = MARCAS.sub(marcas, nome)
    return sem_acento(nome, forma).lower()


def palavras(nome: str) -> str:
    """Chave de loja: palavras separadas por um espaço ("The Sims™ 4" → "the sims 4"). Casa compras e desejos."""
    return _NAO_ALNUM.sub(" ", base(nome)).strip()


def chave_desejo(nome: str) -> str:
    """Chave de lista de desejos: a de loja sem "Standard Edition" no fim (Steam e Xbox escrevem diferente)."""
    return re.sub(r"\s+standard edition$", "", palavras(nome))


def compacta(nome: str, marcas: str | None = None) -> str:
    """Só letras e números, tudo junto ("Super Mario-Bros." → "supermariobros")."""
    return _NAO_ALNUM.sub("", base(nome, marcas))


def chave_capa(nome: str, solta: bool = False, marcas: str | None = None) -> str:
    """Chave de ROM/capa: sem etiquetas de região/disco (ou qualquer parêntese, `solta`), colchetes, artigos e
    pontuação. É a do índice de ROMs da Biblioteca e do registro de capas."""
    s = base(nome, marcas)
    s = re.sub(r"\([^)]*\)", "", s) if solta else ETIQUETAS_ROM.sub("", s)
    s = _COLCHETES.sub("", s)
    s = _ARTIGOS.sub("", s)
    return _NAO_ALNUM.sub("", s)


def chave_launchbox(nome: str) -> str:
    """Chave do índice do LaunchBox: sem etiquetas de região/disco e sem pontuação (artigos ficam)."""
    return _NAO_ALNUM.sub("", ETIQUETAS_ROM.sub("", base(nome, None)))


def chave_forte(nome: str) -> str:
    """Mesmo jogo entre lojas: sem pontuação e sem sufixos de edição ('The Witcher 3: Wild Hunt — Remastered' →
    'witcher 3'); "GTA" vira "grand theft auto"."""
    s = base(nome, "", forma="NFD")
    s = re.sub(r"\bgta\b", "grand theft auto", s)
    s = _NAO_ALNUM.sub(" ", s)
    return re.sub(r"\s+", " ", _SUFIXOS_EDICAO.sub(" ", s)).strip()


def sem_etiquetas(nome: str) -> str:
    """Tira etiquetas de ROM/loja: (USA), [PT-BR], ™, ®, ©."""
    n = re.sub(r"[\(\[][^\)\]]*[\)\]]", " ", nome)
    n = n.replace("™", "").replace("®", "").replace("©", "")
    return re.sub(r"\s+", " ", n).strip()


def sem_diacriticos(texto: str) -> str:
    """Tira só os acentos (NFKD sem as marcas combinantes); letras fora do ASCII ficam ("ø" continua "ø")."""
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


def chave_igdb(nome: str) -> str:
    """Comparação com o IGDB: sem etiquetas, "&" como "and", palavras separadas por um espaço. Letra fora do ASCII
    separa palavras ("Bjørn" → "bj rn"), diferente das outras chaves, que a tiram."""
    n = sem_diacriticos(sem_etiquetas(nome)).lower().replace("&", " and ")
    return _NAO_ALNUM.sub(" ", n).strip()
