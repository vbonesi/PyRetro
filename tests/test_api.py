"""Testes de integração da GUI: sobe o servidor de verdade contra um
acervo de mentira e conversa com ele por HTTP.

Diferente de tests/test_server.py (que chama função solta), aqui o
caminho é o mesmo do uso real - roteamento, leitura do config, JSON de
ida e volta, gravação em disco. É o que pega regressão de endpoint:
rota que sumiu, contrato de resposta que mudou, escrita que não
persiste, validação que deixou passar.

Nada de rede externa: nenhum teste aqui fala com Steam/SteamGridDB/
ScreenScraper/rclone/adb - só com o acervo temporário criado no setUp.

    python3 -m unittest discover -s tests -v
"""
import json
import sys
import tempfile
import threading
import unittest
from unittest import mock
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import isolamento  # noqa: F401 - HOME, config e caches de teste (antes de core/server)
sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "gui"))
import server as srv
from core import library as lm

CONFIG_MODELO = """
[pc]
roms_root       = "{raiz}/ROMs"
capas_root      = "{raiz}/Capas"
saves_root      = "{raiz}/Saves/saves"
states_root     = "{raiz}/Saves/states"
backups_root    = "{raiz}/Backups"
retroarch_root  = "{raiz}/RetroArch"
library_root    = "{raiz}/Biblioteca"
organizar_dir   = "0-Organizar"
downloads_dir   = "{raiz}/Downloads"

[android]
device_serial     = ""
jogos_root        = "/storage/emulated/0/Jogos"
thumbnails_root   = "/storage/emulated/0/RetroArch/thumbnails"
saves_root        = "/storage/emulated/0/RetroArch/saves"
states_root       = "/storage/emulated/0/RetroArch/states"
runtime_logs_root = "/storage/emulated/0/RetroArch/logs"
retroarch_root    = "/storage/emulated/0/RetroArch"
retroarch_cfg_path = "/data/data/com.retroarch/retroarch.cfg"
library_root      = "/storage/emulated/0/Jogos/Biblioteca"

[texturas]
ps2 = "{raiz}/tex/ps2"
importar_dir = "{raiz}/Importar"

[systems.SFC]
capas = "Nintendo - Super Nintendo Entertainment System"
repo  = "Nintendo_-_Super_Nintendo_Entertainment_System"
exts  = ["sfc", "smc"]

[heavy_systems.PS2]
nome  = "Sony - PlayStation 2"
capas = "Sony - PlayStation 2"
repo  = "Sony_-_PlayStation_2"
exts  = ["iso", "chd"]
"""


class BaseAPI(unittest.TestCase):
    """Sobe um servidor por classe de teste, apontando pra um acervo
    temporário - config, ROMs, capas e biblioteca são todos de mentira,
    então nada aqui toca no acervo real do usuário."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.raiz = Path(cls._tmp.name)

        (cls.raiz / "ROMs" / "SFC").mkdir(parents=True)
        (cls.raiz / "ROMs" / "SFC" / "Chrono Trigger.sfc").write_bytes(b"rom")
        (cls.raiz / "ROMs" / "SFC" / "Final Fantasy VI.sfc").write_bytes(b"rom")
        capas = cls.raiz / "Capas" / "Nintendo - Super Nintendo Entertainment System" / "Named_Boxarts"
        capas.mkdir(parents=True)
        (capas / "Chrono Trigger.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"x" * 2000)
        cls.capas_dir = capas
        for sub in ("Saves/saves", "Saves/states", "Biblioteca", "cache"):
            (cls.raiz / sub).mkdir(parents=True, exist_ok=True)

        cfg_path = cls.raiz / "config.toml"
        cfg_path.write_text(CONFIG_MODELO.format(raiz=cls.raiz))

        # Aponta o módulo pro acervo falso (são constantes de módulo).
        cls._orig = (srv.CONFIG_PATH, srv.REGISTRY_PATH, srv.HEAVY_CATALOG_PATH, srv.LAST_PLAYED_PATH, srv.TV_PREFS_PATH, srv.PLAYTIME_PATH, srv.TV_MEDIA_ROOT, srv.KEY_ALIASES_PATH)
        srv.KEY_ALIASES_PATH = cls.raiz / 'cache/key_aliases.json'
        srv.PLAYTIME_PATH = cls.raiz / 'cache/playtime.json'; srv.TV_MEDIA_ROOT = cls.raiz / 'cache/tv_media'
        srv.TV_PREFS_PATH = cls.raiz / 'cache/tv_preferences.json'
        srv.LAST_PLAYED_PATH = cls.raiz / "cache" / "last_played.json"
        srv.CONFIG_PATH = cfg_path
        srv.REGISTRY_PATH = cls.raiz / "cache" / "covers_registry.json"
        srv.HEAVY_CATALOG_PATH = cls.raiz / "cache" / "heavy_catalog.json"
        srv.HEAVY_CATALOG_PATH.write_text(json.dumps({"systems": {"PS2": [
            {"name": "Bomba Patch.iso", "size": 123, "is_dir": False}]}}))

        cls.lib_path = cls.raiz / "Biblioteca" / "library.json"
        cls.servidor = ThreadingHTTPServer(("127.0.0.1", 0), srv.Handler)
        cls.url = f"http://127.0.0.1:{cls.servidor.server_address[1]}"
        threading.Thread(target=cls.servidor.serve_forever, args=(0.02,), daemon=True).start()  # shutdown() espera 1 ciclo
        with urllib.request.urlopen(cls.url + "/api/csrf", timeout=30) as r:
            cls.csrf_token = json.loads(r.read())["token"]

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()
        cls.servidor.server_close()
        srv.CONFIG_PATH, srv.REGISTRY_PATH, srv.HEAVY_CATALOG_PATH, srv.LAST_PLAYED_PATH, srv.TV_PREFS_PATH, srv.PLAYTIME_PATH, srv.TV_MEDIA_ROOT, srv.KEY_ALIASES_PATH = cls._orig
        cls._tmp.cleanup()

    def gravar_biblioteca(self, jogos):
        lm.save_library(self.lib_path, {"games": jogos})

    def pedir(self, rota, corpo=None):
        """(status, json) - não levanta em erro HTTP, pra poder testar
        os caminhos de recusa."""
        dados = json.dumps(corpo).encode() if corpo is not None else None
        headers = {"Content-Type": "application/json", "X-PyRetro-CSRF": self.csrf_token} \
            if dados else {}
        req = urllib.request.Request(self.url + rota, data=dados, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            with e:                      # fecha o socket (senão vaza ResourceWarning)
                corpo_erro = e.read()
            try:
                return e.code, json.loads(corpo_erro or b"null")
            except json.JSONDecodeError:
                return e.code, corpo_erro


class TestLeitura(BaseAPI):
    def test_csp_permite_previas_de_capa_sem_liberar_scripts_externos(self):
        with urllib.request.urlopen(self.url + "/api/csrf", timeout=30) as resposta:
            csp = resposta.headers["Content-Security-Policy"]
        for origem in ("https://*.steamgriddb.com", "https://images.launchbox-app.com",
                       "https://raw.githubusercontent.com"):
            self.assertIn(origem, csp)
        self.assertIn("script-src 'self'", csp)

    def test_systems_lista_o_sistema_configurado(self):
        status, dados = self.pedir("/api/systems")
        self.assertEqual(status, 200)
        self.assertEqual([s["code"] for s in dados], ["SFC"])
        self.assertEqual(dados[0]["count"], 1, "contou capas errado")
        self.assertEqual(dados[0]["missing"], 1, "Final Fantasy VI não tem capa e devia contar")

    def test_covers_traz_rom_com_e_sem_capa(self):
        status, dados = self.pedir("/api/covers/SFC")
        self.assertEqual(status, 200)
        por_label = {i["label"]: i for i in dados}
        self.assertIn("Chrono Trigger", por_label)
        self.assertEqual(por_label["Final Fantasy VI"]["status"], "no_cover")

    def test_sistema_desconhecido_devolve_404(self):
        status, _ = self.pedir("/api/covers/NAOEXISTE")
        self.assertEqual(status, 404)

    def test_rota_inexistente_devolve_404(self):
        status, _ = self.pedir("/api/nao/existe")
        self.assertEqual(status, 404)


class TestBibliotecaHTTP(BaseAPI):
    def setUp(self):
        self.gravar_biblioteca([
            lm._blank_game("Hollow Knight", "Steam"),
            lm._blank_game("Black Desert", "Steam"),
            lm._blank_game("Chrono Trigger", "Nintendo - Super Nintendo Entertainment System"),
        ])

    def test_desejos_so_aparecem_na_wishlist_e_compra_vai_para_plataforma(self):
        for source, plataforma in (("psn", "PlayStation 4"), ("steam", "Steam"), ("xbox", "Xbox")):
            with self.subTest(source=source):
                g = lm._blank_game("Jogo de teste", "PSN")
                g["fontes"] = [f"wishlist:{source}"]
                self.gravar_biblioteca([g])
                self.assertEqual(self.pedir("/api/library")[1], [])
                self.assertEqual(self.pedir("/api/sortear?system=biblioteca")[0], 404)
                self.assertEqual(len(self.pedir("/api/wishlist")[1][source]), 1)
                status, _ = self.pedir("/api/wishlist/comprado", {"source": source, "id": g["id"]})
                self.assertEqual(status, 200)
                games = self.pedir("/api/library")[1]
                self.assertEqual(len(games), 1)
                self.assertEqual(games[0]["plataforma"], plataforma)
                self.assertEqual(games[0]["fontes"], [source])
                self.assertEqual(self.pedir("/api/wishlist")[1][source], [])

    def test_posse_com_desejo_em_outra_loja_permanece_na_biblioteca(self):
        g = lm._blank_game("Jogo de teste", "Steam")
        g["fontes"] = ["steam", "wishlist:psn"]
        self.gravar_biblioteca([g])
        self.assertEqual(len(self.pedir("/api/library")[1]), 1)

    def test_sorteio_da_biblioteca_informa_plataforma(self):
        g = lm._blank_game("Jogo de teste", "PlayStation 4")
        g["fontes"] = ["psn"]
        self.gravar_biblioteca([g])
        status, data = self.pedir("/api/sortear?system=biblioteca")
        self.assertEqual(status, 200)
        self.assertEqual(data["plataforma"], "PlayStation 4")

    def test_jogo_que_e_rom_nao_aparece_na_biblioteca(self):
        # "Chrono Trigger" existe como ROM de SFC: o dado dele mora na
        # aba do sistema, não na Biblioteca.
        _, dados = self.pedir("/api/library")
        nomes = [g["nome"] for g in dados]
        self.assertIn("Hollow Knight", nomes)
        self.assertNotIn("Chrono Trigger", nomes)

    def test_update_persiste_em_disco(self):
        _, dados = self.pedir("/api/library")
        gid = next(g["id"] for g in dados if g["nome"] == "Hollow Knight")
        status, _ = self.pedir("/api/library/update", {"id": gid, "field": "nota", "value": 9.5})
        self.assertEqual(status, 200)
        salvo = json.loads(self.lib_path.read_text())
        self.assertEqual(next(g["nota"] for g in salvo["games"] if g["id"] == gid), 9.5)

    def test_comprado_nao_promove_id_de_outra_lista(self):
        jogo = lm._blank_game("Ainda desejado no Xbox", "Xbox")
        jogo["fontes"] = ["wishlist:xbox"]
        self.gravar_biblioteca([jogo])
        status, _ = self.pedir("/api/wishlist/comprado", {"source": "psn", "id": jogo["id"]})
        self.assertEqual(status, 404)
        salvo = json.loads(self.lib_path.read_text())
        self.assertEqual(salvo["games"][0]["fontes"], ["wishlist:xbox"])

    def test_comprado_troca_somente_a_marca_pedida(self):
        jogo = lm._blank_game("Jogo desejado", "PSN")
        jogo["fontes"] = ["wishlist:psn", "wishlist:steam"]
        self.gravar_biblioteca([jogo])
        status, dados = self.pedir("/api/wishlist/comprado", {"source": "psn", "id": jogo["id"]})
        self.assertEqual(status, 200)
        self.assertEqual(dados["fonte_posse"], "psn")
        salvo = json.loads(self.lib_path.read_text())
        self.assertEqual(salvo["games"][0]["fontes"], ["wishlist:steam", "psn"])

    def test_update_recusa_campo_protegido(self):
        _, dados = self.pedir("/api/library")
        gid = dados[0]["id"]
        status, _ = self.pedir("/api/library/update", {"id": gid, "field": "fontes", "value": ["x"]})
        self.assertEqual(status, 400)

    def test_edit_e_tudo_ou_nada(self):
        _, dados = self.pedir("/api/library")
        gid = next(g["id"] for g in dados if g["nome"] == "Hollow Knight")
        # nome válido + data inválida: NADA pode ser gravado
        status, _ = self.pedir("/api/library/edit",
                               {"id": gid, "campos": {"nome": "Novo Nome", "lancamento": "banana"}})
        self.assertEqual(status, 400)
        salvo = json.loads(self.lib_path.read_text())
        self.assertEqual(next(g["nome"] for g in salvo["games"] if g["id"] == gid), "Hollow Knight",
                         "gravou parte da edição mesmo com um campo inválido")

    def test_ocultar_some_do_ranking_e_iniciados(self):
        _, dados = self.pedir("/api/library")
        gid = next(g["id"] for g in dados if g["nome"] == "Black Desert")
        self.pedir("/api/library/update", {"id": gid, "field": "nota", "value": 8})
        self.pedir("/api/library/update", {"id": gid, "field": "iniciado", "value": True})
        _, ranking = self.pedir("/api/ranking")
        self.assertIn("Black Desert", [g["nome"] for g in ranking])

        self.pedir("/api/library/update", {"id": gid, "field": "oculto", "value": True})
        _, ranking = self.pedir("/api/ranking")
        _, iniciados = self.pedir("/api/iniciados")
        self.assertNotIn("Black Desert", [g["nome"] for g in ranking])
        self.assertNotIn("Black Desert", [g["nome"] for g in iniciados])


class TestTrackingDeROM(BaseAPI):
    """A primeira edição numa ROM cria o registro sozinha."""

    def setUp(self):
        self.gravar_biblioteca([])

    def _track(self, nome, code, plataforma, campo, valor):
        return self.pedir("/api/library/track", {
            "nome": nome, "code": code, "plataforma": plataforma,
            "fonte": f"rom:{code}", "field": campo, "value": valor})

    def test_cria_registro_na_primeira_edicao(self):
        status, r = self._track("Final Fantasy VI", "SFC",
                                "Nintendo - Super Nintendo Entertainment System", "iniciado", True)
        self.assertEqual(status, 200)
        salvo = json.loads(self.lib_path.read_text())
        self.assertEqual(len(salvo["games"]), 1)
        self.assertEqual(salvo["games"][0]["fontes"], ["rom:SFC"])

    def test_segunda_edicao_nao_duplica(self):
        self._track("Final Fantasy VI", "SFC", "Nintendo - Super Nintendo Entertainment System",
                    "iniciado", True)
        self._track("Final Fantasy VI", "SFC", "Nintendo - Super Nintendo Entertainment System",
                    "nota", 9)
        salvo = json.loads(self.lib_path.read_text())
        self.assertEqual(len(salvo["games"]), 1)
        self.assertEqual(salvo["games"][0]["nota"], 9)

    def test_rom_marcada_aparece_em_iniciados_com_capa(self):
        self._track("Chrono Trigger", "SFC", "Nintendo - Super Nintendo Entertainment System",
                    "iniciado", True)
        _, iniciados = self.pedir("/api/iniciados")
        self.assertEqual([g["nome"] for g in iniciados], ["Chrono Trigger"])
        self.assertIsNotNone(iniciados[0]["capa_url"], "não resolveu a capa da pasta do sistema")

    def test_plataforma_e_fonte_do_cliente_sao_ignoradas(self):
        for campo, valor in (("iniciado", True), ("nota", 9)):
            status, _ = self.pedir("/api/library/track", {
                "nome": "Chrono Trigger", "code": "SFC", "plataforma": "Qualquer coisa", "fonte": "steam",
                "field": campo, "value": valor})
            self.assertEqual(status, 200)
        jogos = json.loads(self.lib_path.read_text())["games"]
        self.assertEqual([(g["plataforma"], g["fontes"]) for g in jogos],
                         [("Nintendo - Super Nintendo Entertainment System", ["rom:SFC"])])

    def test_recusa_sistema_nao_configurado(self):
        status, _ = self._track("Jogo", "XYZ", "Nintendo - Super Nintendo Entertainment System", "iniciado", True)
        self.assertEqual(status, 400)
        self.assertEqual(json.loads(self.lib_path.read_text())["games"], [])

    def test_exige_code(self):
        status, _ = self.pedir("/api/library/track", {
            "nome": "X", "plataforma": "Y", "fonte": "rom:SFC", "field": "iniciado", "value": True})
        self.assertEqual(status, 400)


class TestHost(BaseAPI):
    def _status(self, host, rota="/api/csrf", corpo=None):
        req = urllib.request.Request(self.url + rota, data=corpo, headers={"Host": host, "X-PyRetro-CSRF": self.csrf_token})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status
        except urllib.error.HTTPError as e:
            e.close()
            return e.code

    def test_nome_de_fora_nao_le_o_token_nem_faz_post(self):
        for host in ("mal.exemplo:8000", "ts.net.mal.exemplo", "127.0.0.1.mal.exemplo"):
            self.assertEqual(self._status(host), 403, host)
            self.assertEqual(self._status(host, "/api/library/track", b"{}"), 403, host)

    def test_enderecos_de_uso_real_passam(self):
        import socket
        for host in ("127.0.0.1:8000", "localhost:8000", "[::1]:8000", "192.168.1.10:8000",
                     "maquina.tailnet.ts.net:8443", socket.gethostname() + ":8000"):
            self.assertEqual(self._status(host), 200, host)


class TestDecomporColecao(BaseAPI):
    """Coletânea decomposta não pode voltar na próxima varredura - o
    nome da PASTA continua existindo pra sempre, e a varredura casa por
    nome. Foi exatamente o que aconteceu com "Portal Companion
    Collection" (29/08): o usuário separou em Portal e Portal 2, e a
    varredura seguinte recriou a coletânea."""

    def setUp(self):
        self.gravar_biblioteca([
            # "Portal" já vinha da planilha, COM progresso - decompor
            # não pode duplicar nem zerar isso.
            dict(lm._blank_game("Portal", "Nintendo Switch"), nota=9.4,
                 iniciado=True, finalizado=True),
            dict(lm._blank_game("Portal Companion Collection", "Nintendo Switch"),
                 fontes=["switch"]),
        ])

    def _colecao_id(self):
        _, dados = self.pedir("/api/library")
        return next(g["id"] for g in dados if g["nome"] == "Portal Companion Collection")

    def test_decompoe_reaproveitando_o_que_ja_existe(self):
        status, r = self.pedir("/api/library/decompor",
                               {"id": self._colecao_id(), "nomes": ["Portal", "Portal 2"]})
        self.assertEqual(status, 200)
        self.assertEqual((r["criados"], r["reaproveitados"]), (1, 1))

        salvo = json.loads(self.lib_path.read_text())["games"]
        nomes = sorted(g["nome"] for g in salvo)
        self.assertEqual(nomes, ["Portal", "Portal 2"], "a coletânea devia ter sumido")
        portal = next(g for g in salvo if g["nome"] == "Portal")
        self.assertEqual(portal["nota"], 9.4, "zerou o progresso que veio da planilha")

    def test_pasta_original_nao_recria_a_colecao(self):
        self.pedir("/api/library/decompor",
                   {"id": self._colecao_id(), "nomes": ["Portal", "Portal 2"]})
        biblioteca = lm.load_library(self.lib_path)
        # A varredura do Switch continua devolvendo o nome da PASTA:
        r = lm.merge_owned(biblioteca, [{"nome": "Portal Companion Collection",
                                         "plataforma": "Nintendo Switch", "fonte": "switch"}])
        self.assertEqual(r["added"], 0, "a coletânea voltou como registro novo")
        self.assertEqual(len(biblioteca["games"]), 2)

    def test_apelidos_antigos_da_colecao_sao_preservados(self):
        # Se a coletânea já respondia por outro nome, esse vínculo não
        # pode se perder na decomposição.
        biblioteca = lm.load_library(self.lib_path)
        col = next(g for g in biblioteca["games"] if g["nome"] == "Portal Companion Collection")
        col["nomes_alt"] = ["Portal Collection"]
        lm.save_library(self.lib_path, biblioteca)

        self.pedir("/api/library/decompor",
                   {"id": self._colecao_id(), "nomes": ["Portal", "Portal 2"]})
        biblioteca = lm.load_library(self.lib_path)
        r = lm.merge_owned(biblioteca, [{"nome": "Portal Collection",
                                         "plataforma": "Nintendo Switch", "fonte": "switch"}])
        self.assertEqual(r["added"], 0, "perdeu um apelido que a coletânea já tinha")

    def test_lista_vazia_e_recusada(self):
        status, _ = self.pedir("/api/library/decompor", {"id": self._colecao_id(), "nomes": []})
        self.assertEqual(status, 400)

    def test_nao_reaproveita_jogo_de_OUTRA_plataforma(self):
        # Achado 29/08 ao decompor "Final Fantasy 1-6 Bundle" do Switch:
        # o "Final Fantasy VI" que já existe é ROM de SNES. Casar por
        # nome sem olhar plataforma juntaria os dois num registro só -
        # o mesmo erro do Celeste (GBA x Xbox).
        self.gravar_biblioteca([
            dict(lm._blank_game("Final Fantasy VI",
                                "Nintendo - Super Nintendo Entertainment System"),
                 nota=10.0, finalizado=True),
            dict(lm._blank_game("Final Fantasy 1-6 Bundle Remastered", "Nintendo Switch"),
                 fontes=["switch"]),
        ])
        _, dados = self.pedir("/api/library")
        bundle = next(g["id"] for g in dados if g["nome"].startswith("Final Fantasy 1-6"))
        _, r = self.pedir("/api/library/decompor",
                          {"id": bundle, "nomes": ["Final Fantasy V", "Final Fantasy VI"]})
        self.assertEqual((r["criados"], r["reaproveitados"]), (2, 0))

        salvo = json.loads(self.lib_path.read_text())["games"]
        ff6 = [g for g in salvo if g["nome"] == "Final Fantasy VI"]
        self.assertEqual(len(ff6), 2, "o do Switch e o do SNES viraram um só")
        snes = next(g for g in ff6 if g["plataforma"].startswith("Nintendo - Super"))
        self.assertEqual(snes["fontes"], [], "contaminou a ROM de SNES com a fonte do Switch")
        self.assertEqual(snes["nota"], 10.0)

    def test_reaproveita_por_apelido_na_mesma_plataforma(self):
        # Jogo renomeado antes continua sendo o mesmo jogo.
        biblioteca = lm.load_library(self.lib_path)
        portal = next(g for g in biblioteca["games"] if g["nome"] == "Portal")
        portal["nome"], portal["nomes_alt"] = "Portal (Switch)", ["Portal"]
        lm.save_library(self.lib_path, biblioteca)

        _, r = self.pedir("/api/library/decompor",
                          {"id": self._colecao_id(), "nomes": ["Portal", "Portal 2"]})
        self.assertEqual(r["reaproveitados"], 1, "não achou o jogo pelo apelido")


class TestSegurancaHTTP(BaseAPI):
    """Travessia de caminho pelos endpoints de verdade - o servidor
    escuta na rede, então isso não é hipotético."""

    def test_upload_de_capa_com_travessia_e_bloqueado(self):
        import base64
        payload = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"x" * 2000).decode()
        for label in ("../../../../PWNED", "/tmp/PWNED", "..", "", "sub/dir"):
            status, _ = self.pedir("/api/cover/upload", {
                "code": "SFC", "label": label, "filename": "x.png", "data": payload})
            self.assertEqual(status, 404, f"aceitou label perigoso {label!r}")
        self.assertFalse(list(self.raiz.glob("PWNED*")), "gravou fora da pasta de capas")

    def test_apagar_rom_fixada_no_modo_tv_e_recusado(self):
        """1.14: os botões "apagar" da ficha (leve e pesada) também respeitam o ★."""
        from core import tv_home
        ps2 = self.raiz / "ROMs" / "PS2"
        ps2.mkdir(exist_ok=True)
        (ps2 / "Fixado.iso").write_bytes(b"rom")
        leve = self.raiz / "ROMs" / "SFC" / "Fixado.sfc"
        leve.write_bytes(b"rom")
        tv_home.update(srv.TV_PREFS_PATH, key="rom:PS2:fixado", favorite=True)
        tv_home.update(srv.TV_PREFS_PATH, key="rom:SFC:fixado", favorite=True)
        self.addCleanup(srv.TV_PREFS_PATH.unlink, missing_ok=True)
        self.addCleanup(leve.unlink, missing_ok=True)
        self.addCleanup((ps2 / "Fixado.iso").unlink, missing_ok=True)
        for rota, code in (("/api/heavy/delete", "PS2"), ("/api/cover/delete", "SFC")):
            status, resposta = self.pedir(rota, {"code": code, "label": "Fixado"})
            self.assertEqual(status, 409, rota)
            self.assertIn("fixado no Início", resposta["error"])
        self.assertTrue(leve.is_file() and (ps2 / "Fixado.iso").is_file())

    def test_apagar_rom_de_jogo_iniciado_e_nao_finalizado_e_recusado(self):
        """O "Apagar" da ficha protege como o "Remover…": iniciado e não finalizado não sai (rodada 3)."""
        ps2 = self.raiz / "ROMs" / "PS2"
        ps2.mkdir(exist_ok=True)
        pesada, leve = ps2 / "Iniciado.iso", self.raiz / "ROMs" / "SFC" / "Iniciado.sfc"
        for f in (pesada, leve):
            f.write_bytes(b"rom")
            self.addCleanup(f.unlink, missing_ok=True)
        cards = []
        for code, plat in (("PS2", "Sony - PlayStation 2"), ("SFC", "Nintendo - Super Nintendo Entertainment System")):
            card = lm._blank_game("Iniciado", plat, f"iniciado-{code.lower()}")
            card["fontes"] = [f"rom:{code}"]
            card["iniciado"] = True
            cards.append(card)
        self.gravar_biblioteca(cards)
        self.addCleanup(self.gravar_biblioteca, [])
        for rota, code in (("/api/heavy/delete", "PS2"), ("/api/cover/delete", "SFC")):
            status, resposta = self.pedir(rota, {"code": code, "label": "Iniciado"})
            self.assertEqual(status, 409, rota)
            self.assertEqual(resposta["error"], "protegido: jogo iniciado e não finalizado: Iniciado")
        self.assertTrue(leve.is_file() and pesada.is_file())
        for card in cards:
            card["finalizado"] = True
        self.gravar_biblioteca(cards)
        status, _ = self.pedir("/api/heavy/delete", {"code": "PS2", "label": "Iniciado"})
        self.assertEqual(status, 200)
        self.assertFalse(pesada.exists())

    def test_apagar_rom_de_item_iniciado_dentro_de_colecao_e_recusado(self):
        """Revisão r3, B9: o progresso de um retrô unificado numa coleção mora na entrada; ele também protege a ROM."""
        sfc = self.raiz / "ROMs" / "SFC"
        leve = sfc / "Dentro.sfc"
        leve.write_bytes(b"rom")
        self.addCleanup(leve.unlink, missing_ok=True)
        col = lm._blank_game("Coleção", "PlayStation 4", "colecao-ps4")
        col["tipo_card"] = "colecao"
        col["edicoes"] = [{"id": "dentro-sfc", "nome": "Dentro", "plataforma": "SNES", "tipo": "item",
                           "fontes": ["rom:SFC"], "rom": "rom:SFC", "progresso": {"iniciado": True}, "registro": None}]
        self.gravar_biblioteca([col])
        self.addCleanup(self.gravar_biblioteca, [])
        status, resposta = self.pedir("/api/cover/delete", {"code": "SFC", "label": "Dentro"})
        self.assertEqual(status, 409)
        self.assertEqual(resposta["error"], "protegido: jogo iniciado e não finalizado: Dentro (em Coleção)")
        col["edicoes"][0]["progresso"]["finalizado"] = True
        self.gravar_biblioteca([col])
        status, _ = self.pedir("/api/cover/delete", {"code": "SFC", "label": "Dentro"})
        self.assertEqual(status, 200)
        self.assertFalse(leve.exists())

    def test_post_sem_csrf_e_bloqueado(self):
        dados = json.dumps({"code": "PS2", "label": "Jogo"}).encode()
        req = urllib.request.Request(
            self.url + "/api/heavy/delete", data=dados,
            headers={"Content-Type": "application/json"})
        with self.assertRaises(urllib.error.HTTPError) as erro:
            urllib.request.urlopen(req, timeout=30)
        with erro.exception:
            self.assertEqual(erro.exception.code, 403)

    def test_corpo_que_nao_e_objeto_json_da_400(self):
        """3.3: JSON inválido, lista ou texto viravam 500 "erro interno"."""
        for dados in (b"{quebrado", b"[1, 2]", b'"texto"'):
            req = urllib.request.Request(self.url + "/api/library/update", data=dados,
                                         headers={"Content-Type": "application/json", "X-PyRetro-CSRF": self.csrf_token})
            with self.assertRaises(urllib.error.HTTPError) as erro:
                urllib.request.urlopen(req, timeout=30)
            with erro.exception:
                self.assertEqual(erro.exception.code, 400, dados)

    def test_setup_apply_so_por_post(self):
        """2.2: grava em disco, então GET não existe mais (um <img src> de outro site disparava)."""
        self.assertEqual(self.pedir("/api/setup/apply")[0], 404)
        with mock.patch("core.firstrun.apply", return_value={"created": []}):
            self.assertEqual(self.pedir("/api/setup/apply", {}), (200, {"created": []}))

    def test_cabecalhos_de_seguranca(self):
        req = urllib.request.Request(
            self.url + "/", headers={"X-Forwarded-Proto": "https"})
        with urllib.request.urlopen(req, timeout=30) as r:
            self.assertEqual(r.headers["X-Frame-Options"], "DENY")
            self.assertEqual(r.headers["X-Content-Type-Options"], "nosniff")
            self.assertEqual(r.headers["Strict-Transport-Security"], "max-age=31536000")

    def test_apply_url_recusa_endereco_que_nao_veio_da_busca(self):
        status, resposta = self.pedir("/api/cover/apply_url", {
            "kind": "rom", "code": "SFC", "label": "Chrono Trigger",
            "url": "https://example.com/capa.png",
        })
        self.assertEqual(status, 400)
        self.assertIn("SteamGridDB", resposta["error"])

    def test_settings_recusa_raiz_e_caminho_relativo(self):
        for body in ({"pc": {"roms_root": "/"}},
                     {"pc": {"roms_root": "relativo"}},
                     {"android": {"jogos_root": "/"}}):
            status, _ = self.pedir("/api/settings", body)
            self.assertEqual(status, 400)

    def test_imagem_com_travessia_nao_vaza_arquivo(self):
        # Segmentos ../ crus podem ser normalizados pelo cliente HTTP antes
        # de chegar ao servidor. O bypass real codifica as barras: depois do
        # unquote(), Path descarta capas_dir ao receber um caminho absoluto.
        segredo = self.raiz / "segredo-fora-das-capas.json"
        segredo.write_text('{"vazou": true}')
        caminho_codificado = urllib.parse.quote(str(segredo), safe="")
        status, _ = self.pedir(f"/images/SFC/{caminho_codificado}")
        self.assertEqual(status, 404)

    def test_library_images_com_travessia_nao_vaza_arquivo(self):
        status, _ = self.pedir("/library-images/../../../../etc/passwd")
        self.assertEqual(status, 404)

    def test_library_images_serve_so_capas(self):
        """2.3: o banco (library.json, diário) ficava legível pela rota de capas."""
        bib = self.raiz / "Biblioteca"
        (bib / "capas").mkdir(parents=True, exist_ok=True)
        (bib / "capas" / "x.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"x" * 100)
        (bib / "capas" / "nota.txt").write_text("não é capa")
        with urllib.request.urlopen(self.url + "/library-images/capas/x.png", timeout=30) as r:
            self.assertEqual(r.status, 200)
        for rota in ("/library-images/library.json", "/library-images/capas/nota.txt", "/library-images/capas/../library.json"):
            self.assertEqual(self.pedir(rota)[0], 404, rota)

    def test_rom_pesada_recusa_label_que_escapa_da_pasta(self):
        ps2 = self.raiz / "ROMs" / "PS2"
        ps2.mkdir(exist_ok=True)
        (ps2 / "Jogo.iso").write_bytes(b"rom")

        for label in ("..", "../Saves", "/tmp/fora", "sub/pasta"):
            status, _ = self.pedir("/api/heavy/delete", {"code": "PS2", "label": label})
            self.assertEqual(status, 400, f"delete aceitou label perigoso {label!r}")
            status, _ = self.pedir("/api/heavy/rename", {
                "code": "PS2", "old_label": label, "new_label": "Novo Nome"})
            self.assertEqual(status, 400, f"rename aceitou label perigoso {label!r}")

        self.assertTrue((ps2 / "Jogo.iso").is_file(), "endpoint mexeu na ROM legítima")


class TexturasAPI(BaseAPI):
    def _stream(self, job):
        eventos = []
        with urllib.request.urlopen(self.url + "/api/fetch/stream?job=" + job, timeout=30) as r:
            for linha in r:
                linha = linha.decode().strip()
                if linha.startswith("data:"):
                    e = json.loads(linha[5:])
                    eventos.append(e)
                    if e["type"] == "job_done":
                        break
        return eventos

    def test_lista_pc_e_celular_sem_aparelho(self):
        from core import adb as adb_mod
        status, d = self.pedir("/api/texturas")
        self.assertEqual(status, 200)
        self.assertTrue(d["pacotes"])
        self.assertIn("PS2", d["sistemas"])
        with mock.patch.object(adb_mod, "ensure_connected", side_effect=adb_mod.AdbError("sem aparelho")):
            status, d = self.pedir("/api/texturas?alvo=celular")
        self.assertEqual(status, 200)
        self.assertIs(d["celular_ok"], False)
        self.assertTrue(d["pacotes"])  # catálogo de PSP; sem aparelho nada aparece como instalado
        self.assertTrue(all(p["sistema"] in ("PS1", "PSP") and not p["instalado"] for p in d["pacotes"]))
        self.assertEqual(self.pedir("/api/texturas?alvo=xx")[0], 400)

    def test_importa_pacote_local_e_remove(self):
        import zipfile
        from core import texturas as tx
        (self.raiz / "Importar").mkdir(exist_ok=True)
        with zipfile.ZipFile(self.raiz / "Importar" / "pack.zip", "w") as z:
            z.writestr("SLUS-21065/replacements/a.png", "1")
        corpo = {"alvo": "pc", "sistema": "PS2", "id_jogo": "SLUS-21065", "arquivo": "pack.zip"}
        with mock.patch.object(tx, "set_loading", return_value="ligado"), \
                mock.patch.object(tx, "CACHE_DIR", self.raiz / "cache" / "texturas"):
            status, d = self.pedir("/api/texturas/instalar", corpo)
            self.assertEqual(status, 200)
            eventos = self._stream(d["job"])
        feito = [e for e in eventos if e["type"] == "system_done"][0]
        self.assertTrue(feito["result"]["ok"], feito)
        self.assertTrue((self.raiz / "tex/ps2/SLUS-21065/replacements/a.png").is_file())
        status, d = self.pedir("/api/texturas/remover", {k: corpo[k] for k in ("alvo", "sistema", "id_jogo")})
        self.assertEqual((status, d["removidos"]), (200, 1))
        self.assertFalse((self.raiz / "tex/ps2/SLUS-21065/replacements/a.png").exists())

    def test_importa_por_link(self):
        import zipfile
        from core import texturas as tx
        z = self.raiz / "cache" / "baixado.zip"
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("SLUS-21065/replacements/b.png", "1")
        corpo = {"alvo": "pc", "sistema": "PS2", "id_jogo": "SLUS-21065", "url": "https://exemplo.org/p.zip"}
        with mock.patch.object(tx, "baixar_url", return_value=(z, "abc123")), \
                mock.patch.object(tx, "validar_url", return_value="exemplo.org") as validar, \
                mock.patch.object(tx, "set_loading", return_value="ligado"), \
                mock.patch.object(tx, "CACHE_DIR", self.raiz / "cache" / "texturas"):
            status, d = self.pedir("/api/texturas/instalar", corpo)
            self.assertEqual(status, 200)
            eventos = self._stream(d["job"])
        validar.assert_called_once_with(corpo["url"])  # DNS externo não pertence à fixture HTTP.
        feito = [e for e in eventos if e["type"] == "system_done"][0]["result"]
        self.assertTrue(feito["ok"], feito)
        self.assertIn("abc123", feito["message"])
        self.assertTrue((self.raiz / "tex/ps2/SLUS-21065/replacements/b.png").is_file())
        self.assertFalse(z.exists())  # o arquivo baixado é apagado depois de instalar
        self.pedir("/api/texturas/remover", {k: corpo[k] for k in ("alvo", "sistema", "id_jogo")})

    def test_link_recusado_na_rota(self):
        base = {"alvo": "pc", "sistema": "PS2", "id_jogo": "SLUS-21065"}
        for url in ("http://exemplo.org/a.zip", "https://127.0.0.1/a.zip", "file:///etc/passwd"):
            self.assertEqual(self.pedir("/api/texturas/instalar", {**base, "url": url})[0], 400, url)
        self.assertEqual(self.pedir("/api/texturas/instalar", {**base, "url": "https://archive.org/a.zip", "arquivo": "x.zip"})[0], 400)

    def test_recusas(self):
        base = {"alvo": "pc", "sistema": "PS2", "id_jogo": "SLUS-21065"}
        for ruim in ("../fora.zip", "/etc/passwd", ".oculto.zip", "a\\b.zip", "nao-existe.zip", "pack.txt"):
            self.assertEqual(self.pedir("/api/texturas/instalar", {**base, "arquivo": ruim})[0], 400, ruim)
        self.assertEqual(self.pedir("/api/texturas/instalar", {**base, "sistema": "N64", "arquivo": "x.zip"})[0], 400)
        self.assertEqual(self.pedir("/api/texturas/instalar", {**base, "alvo": "celular", "arquivo": "x.zip"})[0], 400)
        self.assertEqual(self.pedir("/api/texturas/instalar", {"alvo": "pc", "id": "nao-existe"})[0], 400)


if __name__ == "__main__":
    unittest.main()
