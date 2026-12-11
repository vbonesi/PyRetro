"""Registro das rotas HTTP do servidor (gui/server.py), cada uma com as travas que pede.

Antes (4.1 da auditoria de 10/12/2026) a trava ficava longe da rota, em conjuntos à parte, e uma rota nova que
esquecesse de entrar neles gravava a Biblioteca sem trava. Agora quem declara a rota declara a trava:

    @rota("POST", "/api/library/edit", travas=("biblioteca",))
    def library_edit(h, parts, query): ...

`h` é o Handler da requisição. O servidor pega as travas sempre na ordem biblioteca → registry → config.
`srv` dá acesso ao módulo do servidor em execução (que roda como `__main__`, não como `server`): o que os testes
trocam nele (caminhos, `load_config`...) vale também aqui.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

TRAVAS = ("biblioteca", "registry", "config")


@dataclass(frozen=True)
class Rota:
    fn: Callable
    travas: tuple[str, ...] = ()
    se: Callable | None = None      # condição extra se(h, parts) (ex.: o corpo do Organizar novo); falsa, vale a próxima


_exatas: dict[tuple, list[Rota]] = {}
_prefixos: list[tuple[str, tuple, int | None, Rota]] = []


def rota(metodo: str, caminho: str, *, prefixo: bool = False, partes: int | None = None,
         travas: tuple[str, ...] = (), se: Callable | None = None):
    """Registra `fn` para `metodo` + `caminho`. `prefixo=True` casa qualquer caminho que comece assim (com
    exatamente `partes` pedaços, se dado)."""
    desconhecidas = set(travas) - set(TRAVAS)
    if desconhecidas:
        raise ValueError(f"trava desconhecida: {sorted(desconhecidas)}")
    chave = tuple(p for p in caminho.split("/") if p)

    def registrar(fn):
        r = Rota(fn, tuple(t for t in TRAVAS if t in travas), se)
        if prefixo:
            _prefixos.append((metodo, chave, partes, r))
        else:
            _exatas.setdefault((metodo, chave), []).append(r)
        return fn
    return registrar


def candidatas(metodo: str, parts) -> list[Rota]:
    """Rotas que podem atender, na ordem: exatas primeiro, depois prefixos na ordem de registro."""
    parts = tuple(parts)
    out = list(_exatas.get((metodo, parts), []))
    out += [r for (m, p, n, r) in _prefixos if m == metodo and parts[:len(p)] == p and (n is None or len(parts) == n)]
    return out


def achar(metodo: str, parts, h=None) -> Rota | None:
    """A rota que atende; `h` e `parts` vão às condições `se` (sem `h`, a primeira sem condição)."""
    for r in candidatas(metodo, parts):
        if r.se is None or (h is not None and r.se(h, list(parts))):
            return r
    return None


class _Servidor:
    """Atributos lidos na hora do módulo do servidor em execução."""
    modulo = None

    def __getattr__(self, nome):
        if _Servidor.modulo is None:
            raise RuntimeError("rotas usadas antes de ligar o servidor (rotas.ligar)")
        return getattr(_Servidor.modulo, nome)


srv = _Servidor()


def ligar(modulo) -> None:
    """Chamado pelo servidor ao carregar: aponta `srv` para ele e importa os módulos de rota."""
    _Servidor.modulo = modulo
    from rotas import biblioteca, capas, memcards, nuvem, onde_roda, paginas, roms, texturas, tv  # noqa: F401 - registram
