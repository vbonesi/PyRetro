import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import isolamento  # noqa: F401 - HOME, config e caches de teste (antes de core/server)

from core import cloud, saude

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "gui"))
import server  # noqa: E402

CFG = {"systems": {"FC": {"exts": ["nes"]}, "GBA": {"exts": ["gba"]}, "SFC": {"exts": ["smc"]}}}


def md5(b):
    return hashlib.md5(b).hexdigest()


def dat(*itens):
    return "".join(
        f'game (\n\tname "{n}"\n\trom ( name "{n}.bin" size {len(b)} crc 0 md5 {md5(b).upper()} sha1 0 )\n)\n'
        for n, b in itens
    )


def gba(fim):
    b = bytearray(2048)
    b[0], b[0xB2], b[-1] = 1, 0x96, fim
    return bytes(b)


NES = b"NES\x1a" + bytes([1, 1, 0, 0]) + bytes(8) + b"\x07" * (16384 + 8192)


class TestAnalise(unittest.TestCase):
    def test_variantes_tiram_cabecalho_e_acertam_a_ordem(self):
        self.assertEqual(saude.variantes("FC", NES), [NES[16:]])
        self.assertEqual(saude.variantes("SFC", b"h" * 512 + b"r" * 1024), [b"r" * 1024])
        certa = b"\x80\x37\x12\x40ABCD"
        self.assertEqual(saude.variantes("N64", certa), [])
        self.assertEqual(saude.variantes("N64", b"\x37\x80\x40\x12BADC"), [certa])
        self.assertEqual(saude.variantes("N64", b"\x40\x12\x37\x80DCBA"), [certa])
        plana = bytes(i % 251 for i in range(16384))
        self.assertIn(plana, saude.variantes("MD", b"\0" * 512 + plana[1::2] + plana[0::2]))

    def test_problema_so_com_prova_na_propria_rom(self):
        self.assertIsNone(saude.problema("FC", len(NES), NES))
        self.assertIn("cortada", saude.problema("FC", len(NES) - 100, NES[:-100]))
        self.assertIn("zerado", saude.problema("GBA", 2048, bytes(1024)))
        self.assertIsNone(saude.problema("GBA", 2048, gba(1)))
        self.assertIn("assinatura", saude.problema("GBA", 2048, b"x" * 1024))
        self.assertIsNone(saude.problema("SFC", 2048, b"x" * 1024))  # SNES não tem assinatura fixa: sem palpite


class TestConferir(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pasta = Path(tmp.name)
        self.arquivos = {
            ("FC", "Jogo.nes"): NES,
            ("GBA", "A.gba"): gba(1),
            ("GBA", "B.gba"): gba(2),
            ("GBA", "Quebrada.gba"): b"x" * 2048,
            ("SFC", "Trocada.smc"): gba(3),
        }
        (self.pasta / "no-intro-FC.dat").write_text(dat(("Jogo (USA)", NES[16:])))
        (self.pasta / "no-intro-GBA.dat").write_text(dat(("A (USA)", gba(1)), ("C (USA)", gba(3))))
        (self.pasta / "tosec-GBA.dat").write_text(dat(("A (2001)[tr pt]", gba(2))))
        self.lidas = []
        self.bios = lambda codes, zips: []

    def conferir(self, ler=None):
        def ler_padrao(cfg, rom, tudo):
            self.lidas.append(rom["name"])
            dados = self.arquivos[rom["code"], rom["name"]]
            return dados if tudo else dados[:1024]

        listar = lambda cfg: [
            {"code": c, "name": n, "size": len(b), "md5": md5(b)}  # noqa: E731
            for (c, n), b in self.arquivos.items()
        ]
        r = saude.conferir(
            CFG,
            self.pasta,
            listar=listar,
            ler=ler or ler_padrao,
            baixar=lambda pasta: [],
            bios=lambda cfg, codes, zips, lista: self.bios(codes, zips),
        )
        return {x["name"]: x for x in r["roms"]}

    def test_reconhece_e_aponta(self):
        r = self.conferir()
        self.assertEqual((r["Jogo.nes"]["tipo"], r["Jogo.nes"]["nome"]), ("original", "Jogo (USA)"))
        self.assertEqual(r["B.gba"]["tipo"], "variante")
        self.assertEqual((r["Quebrada.gba"]["tipo"], bool(r["Quebrada.gba"]["problema"])), (None, True))
        self.assertEqual(r["Trocada.smc"]["sistema"], "GBA")

    def test_rom_de_console_fora_de_uso_e_apontada_e_a_da_familia_nao(self):
        (self.pasta / "no-intro-32X.dat").write_text(dat(("Doom (USA)", b"32x" * 512)))
        (self.pasta / "no-intro-Satellaview.dat").write_text(dat(("BS Zelda (Japan)", b"bsx" * 512)))
        self.arquivos = {("GBA", "Doom.gba"): b"32x" * 512, ("SFC", "BS Zelda.smc"): b"bsx" * 512}
        r = self.conferir()
        self.assertEqual((r["Doom.gba"]["sistema"], r["Doom.gba"]["nome"]), ("32X", "Doom (USA)"))
        self.assertEqual((r["BS Zelda.smc"]["sistema"], r["BS Zelda.smc"]["tipo"]), (None, "original"))
        secoes = {s["id"]: s["itens"] for s in saude.resumo(saude.ultimo(self.pasta), [], [])["secoes"]}
        self.assertEqual([i["detalhe"] for i in secoes["sistema"]], ["é de 32X: Doom (USA)"])

    def test_bios_entra_no_resumo_do_pc_e_nao_vai_para_o_celular(self):
        pedidos = []

        def bios(codes, zips):
            pedidos.append((codes, zips))
            return [{"code": "ARCADE", "nome": "neogeo.zip", "detalhe": "ausente"}]

        self.bios = bios
        self.arquivos = {("GBA", "A.gba"): gba(1), ("ARCADE", "kof97.zip"): b"zip"}
        self.assertEqual(list(self.conferir()), ["A.gba"])  # zip de Arcade não é ROM para reconhecer
        self.assertEqual(pedidos, [(["GBA"], ["kof97.zip"])])
        dados = saude.resumo(saude.ultimo(self.pasta), [], [])
        selo = saude.selos(dados)["ARCADE"]
        self.assertEqual((selo["estado"], selo["texto"]), ("problema", "1 BIOS com problema"))
        self.assertNotIn("ARCADE", json.loads(saude.para_celular(dados))["selos"])
        self.bios = lambda codes, zips: None  # sem lista de BIOS: não diz que está tudo certo
        self.conferir()
        self.assertNotIn("bios", [s["id"] for s in saude.resumo(saude.ultimo(self.pasta), [], [])["secoes"]])

    def test_segunda_rodada_so_le_o_que_mudou_e_falha_nao_fica_guardada(self):
        def cai(cfg, rom, tudo):
            raise OSError("sem rede")

        self.conferir(ler=cai)
        self.assertEqual(saude.ultimo(self.pasta)["ilegiveis"], 2)
        self.conferir()
        self.assertEqual(sorted(self.lidas), ["Jogo.nes", "Quebrada.gba"])  # as de MD5 conhecido nem são lidas
        self.arquivos["GBA", "Nova.gba"] = gba(9)
        self.conferir()
        self.assertEqual(self.lidas[2:], ["Nova.gba"])

    def test_sem_nenhuma_lista_e_erro_e_nao_acervo_desconhecido(self):
        for f in self.pasta.glob("*.dat"):
            f.unlink()
        with self.assertRaises(OSError):
            self.conferir()

    def test_resumo_junta_conferencia_e_cadastro(self):
        self.conferir()
        (self.pasta / "resultado.json").write_text(json.dumps(saude.ultimo(self.pasta)))
        catalogo = [
            {"name": "A", "code": "GBA", "driveName": "A.gba", "id": "a", "cover": "/x"},
            {"name": "Solta", "code": "GBA", "driveName": "Solta.gba", "cover": None},
            {"name": "Sumida", "code": "GBA", "id": "s", "local": False, "tracking": {"fontes": ["rom:GBA"]}},
            {"name": "De Dentro", "code": "GBA", "driveName": "De Dentro.gba", "cover": "/x"},
            {"name": "De PC", "id": "p"},
        ]
        biblioteca = [
            {"nome": "Coletânea", "edicoes": [{"nome": "De dentro", "rom": "rom:GBA"}, {"nome": "Solta", "rom": None}]}
        ]
        s = {
            x["id"]: [i["nome"] for i in x["itens"]]
            for x in saude.resumo(saude.ultimo(self.pasta), catalogo, biblioteca)["secoes"]
        }
        self.assertEqual(s["suspeitas"], ["Quebrada.gba"])
        self.assertEqual(s["sistema"], ["Trocada.smc"])
        self.assertEqual((s["sem_rom"], s["sem_card"], s["sem_capa"]), (["Sumida"], ["Solta"], ["Solta"]))
        self.assertEqual(
            [x["id"] for x in saude.resumo(None, catalogo, biblioteca)["secoes"]], ["sem_rom", "sem_card", "sem_capa"]
        )

    def test_selos_vermelho_so_para_arquivo_e_verde_so_para_conferido(self):
        self.conferir()
        catalogo = [{"name": "Solta", "code": "PS", "local": True, "cover": "/x"}]
        s = saude.selos(saude.resumo(saude.ultimo(self.pasta), catalogo, []))
        self.assertEqual(
            {c: x["estado"] for c, x in s.items()}, {"FC": "ok", "GBA": "problema", "SFC": "problema", "PS": "atencao"}
        )
        self.assertEqual((s["PS"]["texto"], s["GBA"]["texto"]), ("1 ROM sem cartão", "1 ROM com suspeita de defeito"))
        secao = s["PS"]["secoes"][0]
        self.assertEqual((secao["itens"][0]["nome"], bool(secao["fazer"])), ("Solta", True))
        self.assertEqual(s["FC"]["secoes"], [])
        self.assertEqual(saude.selos(saude.resumo(None, [], [])), {})

    def test_celular_recebe_os_selos_so_quando_mudam(self):
        self.conferir()
        nuvem = cloud.MemoryStorage()
        catalogo = [{"name": "Solta", "code": "PS", "local": True, "cover": "/x"}]
        dados = saude.resumo(saude.ultimo(self.pasta), catalogo, [])
        self.assertTrue(saude.publicar(nuvem, self.pasta, dados))
        self.assertFalse(saude.publicar(nuvem, self.pasta, dados))
        lido = json.loads(nuvem.get(saude.NUVEM))
        self.assertEqual((lido["versao"], lido["quando"]), (1, dados["quando"]))
        self.assertIn("Adicionar à Biblioteca", lido["selos"]["PS"]["secoes"][0]["fazer"])
        self.assertTrue(saude.publicar(nuvem, self.pasta, saude.resumo(saude.ultimo(self.pasta), [], [])))
        self.assertNotIn("PS", json.loads(nuvem.get(saude.NUVEM))["selos"])

    def test_envio_que_falha_e_repetido_depois(self):
        nuvem = cloud.MemoryStorage()
        dados = saude.resumo(None, [], [])
        with patch.object(nuvem, "put", side_effect=OSError("sem rede")), self.assertRaises(OSError):
            saude.publicar(nuvem, self.pasta, dados)
        self.assertTrue(saude.publicar(nuvem, self.pasta, dados))


class TestDiscos(unittest.TestCase):
    def iso(self, setores=20):
        b = bytearray(20 * 2048)
        b[0], b[16 * 2048 + 1 : 16 * 2048 + 6] = 1, b"CD001"
        b[16 * 2048 + 80 : 16 * 2048 + 84] = setores.to_bytes(4, "little")
        return bytes(b)

    def test_iso_cortado_se_denuncia_pelo_descritor(self):
        inicio = lambda b: b[: saude.COMECO_DISCO]  # noqa: E731
        self.assertIsNone(saude.problema("PS2", 20 * 2048, inicio(self.iso())))
        self.assertIn("cortado", saude.problema("PS2", 20 * 2048, inicio(self.iso(30))))
        self.assertIn("índice", saude.problema("PS2", 20 * 2048, b"x" * saude.COMECO_DISCO))

    def test_chd_reconhecido_pela_trilha_e_disco_ausente_fica_aberto_sem_ser_guardado(self):
        trilha = b"trilha de dados"
        roms = [
            {"code": "PS", "name": f"{n}.chd", "size": 9, "md5": md5(n.encode())}
            for n in ("Certo", "Ruim", "Longe", "Trocado", "Falha")
        ]
        lidos = {
            "Certo.chd": {"trilhas": [md5(trilha)], "sistema": "PS"},
            "Ruim.chd": {"defeito": "bloco 3 de 9 corrompido"},
            "Longe.chd": None,
            "Trocado.chd": {"trilhas": ["0" * 32], "sistema": "PCECD"},
        }
        pedidos = []

        def ler_chd(cfg, rom, baixar):
            pedidos.append((rom["name"], baixar))
            if rom["name"] == "Falha.chd":
                raise OSError("sem rede")
            return lidos[rom["name"]]

        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            (pasta / "redump-PS.dat").write_text(dat(("Certo (USA) (Track 02)", trilha)))

            def rodar(baixar):
                pedidos.clear()
                args = {"listar": lambda cfg: roms, "baixar": lambda p: [], "ler_chd": ler_chd, "bios": lambda *a: []}
                r = saude.conferir(CFG, pasta, baixar_discos=baixar, **args)
                return r, {x["name"]: x for x in r["roms"]}

            r, por_nome = rodar(False)
            self.assertEqual(
                (por_nome["Certo.chd"]["tipo"], por_nome["Certo.chd"]["nome"]), ("original", "Certo (USA)")
            )
            self.assertIn("bloco 3", por_nome["Ruim.chd"]["problema"])
            self.assertIn("é de PCECD", por_nome["Trocado.chd"]["problema"])
            self.assertEqual(r["ilegiveis"], 1)
            secoes = {s["id"]: [i["nome"] for i in s["itens"]] for s in saude.resumo(r, [], [])["secoes"]}
            self.assertEqual(secoes["abertos"], ["Falha.chd", "Longe.chd"])
            self.assertEqual(secoes["suspeitas"], ["Ruim.chd", "Trocado.chd"])
            lidos["Longe.chd"] = {"trilhas": [], "sistema": "PS"}
            _, por_nome = rodar(True)
            self.assertEqual(pedidos, [("Longe.chd", True), ("Falha.chd", True)])  # os outros já estão guardados
            self.assertFalse(por_nome["Longe.chd"]["aberto"])

    def test_trilha_igual_em_varios_consoles_nao_acusa_disco_trocado(self):
        rom = {"code": "PCECD", "name": "A.chd", "size": 9, "md5": "f" * 32}
        saturn, dreamcast = ("redump", "Saturn", "X"), ("redump", "Dreamcast", "Y")
        analise = {"alternativos": ["a" * 32, "b" * 32], "problema": None}
        r = saude.avaliar(rom, analise, {"a" * 32: [saturn, dreamcast]})
        self.assertEqual((r["sistema"], r["tipo"]), (None, None))
        r = saude.avaliar(rom, analise, {"b" * 32: [saturn]})
        self.assertEqual(r["sistema"], "Saturn")
        r = saude.avaliar(rom, analise, {"a" * 32: [saturn], "b" * 32: [("redump", "PCECD", "Certo")]})
        self.assertEqual((r["sistema"], r["nome"]), (None, "Certo"))

    def test_copia_deste_pc_so_vale_se_for_a_mesma_do_drive(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(saude, "_abrir_chd", return_value={"ok": 1}) as abrir:
            (Path(tmp) / "PS").mkdir()
            (Path(tmp) / "PS" / "A.chd").write_bytes(b"igual")
            cfg = {"pc": {"roms_root": tmp}}
            rom = {"code": "PS", "name": "A.chd", "size": 5, "md5": md5(b"igual")}
            self.assertEqual(saude.ler_chd(cfg, rom, False), {"ok": 1})
            self.assertIsNone(saude.ler_chd(cfg, {**rom, "md5": md5(b"outro")}, False))
            self.assertEqual(abrir.call_count, 1)


class TestAutomatica(unittest.TestCase):
    def test_uma_vez_por_dia_sem_jogo_aberto_e_so_no_servico(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(server, "SAUDE_DIR", Path(tmp)),
            patch.object(server, "_start_job") as job,
            patch.object(server, "_saude_tentativa", {"quando": 0.0}),
            patch.object(server.PLAY_SESSIONS, "status", return_value={"status": "idle"}) as sessao,
        ):
            self.assertFalse(server.saude_em_segundo_plano())  # desligada fora do main()
            with patch.object(server, "SAUDE_AUTOMATICA", True):
                dia = 10 * 86400.0
                sessao.return_value = {"status": "running"}
                self.assertFalse(server.saude_em_segundo_plano(forcar=True, agora=lambda: dia))
                sessao.return_value = {"status": "idle"}
                self.assertTrue(server.saude_em_segundo_plano(agora=lambda: dia))
                self.assertFalse(server.saude_em_segundo_plano(agora=lambda: dia + 60))  # falhou agora há pouco: espera
                (Path(tmp) / "resultado.json").write_text(json.dumps({"quando": dia, "roms": []}))
                self.assertFalse(server.saude_em_segundo_plano(agora=lambda: dia + 7200))
                self.assertTrue(server.saude_em_segundo_plano(forcar=True, agora=lambda: dia + 7200))
                self.assertTrue(server.saude_em_segundo_plano(agora=lambda: dia + 90000 + 7200))
            self.assertEqual(job.call_count, 3)

    def test_ronda_continua_depois_de_falhar(self):
        class Fim(Exception):
            pass

        esperas = iter([None, None, None, Fim])

        def esperar(_segundos):
            if next(esperas) is Fim:
                raise Fim

        with (
            patch.object(server, "SAUDE_AUTOMATICA", True),
            patch.object(server, "saude_em_segundo_plano", side_effect=OSError("disco")) as conferir,
            patch.object(server, "publicar_falhas") as falhas,
            patch.object(server, "load_config", return_value={"cloud": {"remote": "x:"}, "pc": {}}) as cfg,
            self.assertLogs("pyretro", "WARNING"),
            self.assertRaises(Fim),
        ):
            server.ronda_da_saude(esperar)
        self.assertEqual(falhas.call_count, 3)
        self.assertEqual((conferir.call_count, cfg.call_count), (3, 3))  # sem library_root a publicação também falha


if __name__ == "__main__":
    unittest.main()
