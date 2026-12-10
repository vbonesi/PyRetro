"""Catálogo da TV montado uma vez e reaproveitado enquanto nada mudou (S6).

Várias telas pedem a mesma montagem em paralelo. Aqui a montagem é única (quem chega junto espera) e vale
enquanto a assinatura dos arquivos for a mesma. Duas redes de segurança para o que um `stat` não vê (jogo
instalado pela Steam/Heroic, mudança dentro da pasta de um jogo): toda resposta de POST invalida, e há um prazo curto.
"""
import os
import pickle
import threading
import time


class Cache:
    def __init__(self, ttl=30, clock=time.monotonic):
        self.ttl, self.clock = ttl, clock
        self._lock = threading.Lock()
        self._generation = 0
        self._entry = None  # (assinatura, geração, quando, bytes)

    def invalidar(self):
        """Sem trava: nunca espera uma montagem em curso, e ela já nasce vencida."""
        self._generation += 1

    def obter(self, assinatura, montar):
        """Sempre uma cópia nova: quem recebe pode anotar os itens à vontade."""
        with self._lock:
            entry = self._entry
            if entry and entry[0] == assinatura and entry[1] == self._generation and self.clock() - entry[2] < self.ttl:
                return pickle.loads(entry[3])
            generation, started = self._generation, self.clock()
            value = montar()
            self._entry = (assinatura, generation, started, pickle.dumps(value, pickle.HIGHEST_PROTOCOL))
            return value


def assinatura(paths):
    """Identidade barata de arquivos e pastas; o que não existe também conta (passar a existir muda)."""
    out = []
    for path in paths:
        try:
            stat = path.stat()
        except OSError:
            out.append((str(path), None))
            continue
        out.append((str(path), stat.st_mtime_ns, stat.st_size, stat.st_ino))
    return tuple(out)


def assinatura_pasta(folder):
    """Nomes e datas dos arquivos: percebe também o sobrescrito no lugar, que não muda a data da pasta."""
    total = 0
    try:
        with os.scandir(folder) as entries:
            for entry in entries:
                total += hash((entry.name, entry.stat(follow_symlinks=False).st_mtime_ns))
    except OSError:
        return str(folder), None
    return str(folder), total
