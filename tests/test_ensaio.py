"""Ensaio de restauração e avisos do Diagnóstico, só com nuvem em memória e pastas temporárias."""

import contextlib
import io
import json
import os
import shutil
import tempfile
import time
import unittest
from argparse import Namespace
from pathlib import Path
from unittest import mock

import isolamento  # noqa: F401 - antes de `retrosync` e `core`

import retrosync
from core import cloud, cloud_sync, diagnostics, ensaio

DIA = 86400


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.saves = self.tmp / 'saves'
        (self.saves / 'SFC').mkdir(parents=True)
        for nome in ('A', 'B', 'C'):
            (self.saves / f'SFC/{nome}.srm').write_bytes(nome.encode() * 4)
        (self.tmp / 'lib').mkdir()
        (self.tmp / 'lib/library.json').write_text(json.dumps({'games': [{'id': '1'}, {'id': '2'}]}))
        self.cfg = {
            'pc': {
                'library_root': str(self.tmp / 'lib'),
                'saves_root': str(self.saves),
                'backups_root': str(self.tmp / 'backups'),
            },
            'cloud': {'remote': 'x', 'device': 'pc', 'saves_dir': str(self.saves)},
        }
        self.store = cloud.MemoryStorage()

    def publicar(self):
        cloud_sync.snapshots_mod.publish(self.store, 'library', self.tmp / 'lib/library.json')
        cloud_sync.sync(self.cfg, self.store)

    def blob(self, dados):
        import hashlib

        return f'saves/blobs/{hashlib.sha256(dados).hexdigest()}'


class TestEnsaio(Base):
    def test_restaura_confere_e_registra_sem_tocar_no_que_esta_em_uso(self):
        self.publicar()
        antes = dict(self.store.files)
        (self.saves / 'SFC/A.srm').write_bytes(b'progresso de agora')
        r = ensaio.ensaiar(self.cfg, self.store, amostra=2, now=lambda: 1000.0)
        self.assertEqual((r['jogos'], r['saves_na_nuvem'], r['saves_conferidos']), (2, 3, 2))
        self.assertEqual(ensaio.ultimo(self.cfg), r)
        self.assertEqual(self.store.files, antes)  # da nuvem só lê
        self.assertEqual((self.saves / 'SFC/A.srm').read_bytes(), b'progresso de agora')
        self.assertNotIn('A.srm', ensaio.arquivo_do_registro(self.cfg).read_text())

    def test_temporarios_somem(self):
        self.publicar()
        criados = []
        real = tempfile.TemporaryDirectory

        def espiar(*a, **k):
            d = real(*a, **k)
            criados.append(d.name)
            return d

        with mock.patch.object(ensaio.tempfile, 'TemporaryDirectory', espiar):
            ensaio.ensaiar(self.cfg, self.store)
        self.assertTrue(criados)
        self.assertFalse(any(os.path.exists(d) for d in criados))

    def test_falha_mantem_o_registro_anterior(self):
        self.publicar()
        ensaio.ensaiar(self.cfg, self.store, now=lambda: 1000.0)
        pointer = json.loads(self.store.files['snapshots/library/latest.json'])
        casos = {
            'blob corrompido': (self.blob(b'AAAA'), b'outra coisa'),
            'blob sumido': (self.blob(b'BBBB'), None),
            'snapshot corrompido': (f"snapshots/library/{pointer['file']}", b'{"games": []}'),
            'hash do ponteiro diverge': (
                'snapshots/library/latest.json',
                json.dumps({**pointer, 'sha256': '0' * 64}).encode(),
            ),
            'sem snapshot': ('snapshots/library/latest.json', None),
            'manifesto ilegivel': ('saves/devices/celular.json', b'{'),
        }
        bons = dict(self.store.files)
        for nome, (path, dados) in casos.items():
            with self.subTest(nome):
                self.store.files = dict(bons)
                if dados is None:
                    del self.store.files[path]
                else:
                    self.store.files[path] = dados
                with self.assertRaises((ValueError, OSError)):
                    ensaio.ensaiar(self.cfg, self.store, now=lambda: 9999.0)
                self.assertEqual(ensaio.ultimo(self.cfg)['ok_at'], 1000.0)

    def test_conflito_confere_as_duas_versoes_e_esquecido_fica_fora(self):
        self.publicar()
        outro = {**self.cfg, 'cloud': {**self.cfg['cloud'], 'device': 'celular', 'saves_dir': str(self.tmp / 'cel')}}
        (self.tmp / 'cel/SFC').mkdir(parents=True)
        (self.tmp / 'cel/SFC/A.srm').write_bytes(b'do celular')
        cloud_sync.saves(outro, self.store).apply(
            [
                {
                    'path': 'SFC/A.srm',
                    'action': 'push',
                    'heads': {},
                    'baseline': None,
                    'local': self.blob(b'do celular').rsplit('/', 1)[1],
                }
            ]
        )
        engine = cloud_sync.saves(self.cfg, self.store)
        previa = next(i for i in engine.plan(True) if i['path'] == 'SFC/B.srm')
        engine.forget('SFC/B.srm', previa['local'], list(previa['heads']))
        r = ensaio.ensaiar(self.cfg, self.store)
        self.assertEqual((r['saves_na_nuvem'], r['saves_conferidos'], r['versoes_conferidas']), (2, 2, 3))

    def test_sem_saves_nao_passa(self):
        cloud_sync.snapshots_mod.publish(self.store, 'library', self.tmp / 'lib/library.json')
        with self.assertRaises(ensaio.Falhou):
            ensaio.ensaiar(self.cfg, self.store)
        self.assertIsNone(ensaio.ultimo(self.cfg))

    def test_cli_sem_apply_nao_grava(self):
        self.publicar()

        def rodar(apply):
            saida = io.StringIO()
            with (
                mock.patch.object(retrosync, 'load_config', return_value=self.cfg),
                mock.patch.object(cloud_sync, 'storage', return_value=self.store),
                contextlib.redirect_stdout(saida),
            ):
                retrosync.cmd_ensaio_restauracao(Namespace(apply=apply, amostra=10))
            return saida.getvalue()

        self.assertIn('[simulação]', rodar(False))
        self.assertIsNone(ensaio.ultimo(self.cfg))
        self.assertIn('Ensaio passou', rodar(True))
        self.assertIsNotNone(ensaio.ultimo(self.cfg))


class TestProtecao(Base):
    def test_pendencias_so_contam_depois_de_24h_e_nao_gravam(self):
        self.assertEqual(cloud_sync.pendencias(self.cfg), {'biblioteca': 0, 'saves': 0})
        self.assertFalse((self.tmp / 'lib/library-journal.db').exists())
        self.assertFalse((self.saves / '.pyretro-cloud').exists())
        cloud_sync.sync(self.cfg, self.store)
        (self.saves / 'SFC/A.srm').write_bytes(b'novo')
        cloud_sync.journal(self.cfg).record({'games': []}, {'games': [{'id': '1'}]})
        self.assertEqual(cloud_sync.pendencias(self.cfg), {'biblioteca': 0, 'saves': 0})
        amanha = lambda: time.time() + 2 * DIA
        self.assertEqual(cloud_sync.pendencias(self.cfg, now=amanha), {'biblioteca': 1, 'saves': 1})
        cloud_sync.journal(self.cfg).publish(self.store)
        cloud_sync.sync(self.cfg, self.store)
        self.assertEqual(cloud_sync.pendencias(self.cfg, now=amanha), {'biblioteca': 0, 'saves': 0})

    def test_mudanca_fora_do_diario_conta(self):
        pendente = self.tmp / 'lib/library-journal-pendente.json'
        pendente.write_text('{}')
        os.utime(pendente, (time.time() - 2 * DIA,) * 2)
        self.assertEqual(cloud_sync.pendencias(self.cfg)['biblioteca'], 1)

    def test_avisos(self):
        em_dia = {'biblioteca': 0, 'saves': 0}
        now = lambda: 100 * DIA
        self.assertEqual(diagnostics.protecao({'ok_at': 70 * DIA}, em_dia, now)['warnings'], [])
        self.assertIn('mais de 30', diagnostics.protecao({'ok_at': 69 * DIA}, em_dia, now)['warnings'][0])
        self.assertIn('Nenhum ensaio', diagnostics.protecao(None, em_dia, now)['warnings'][0])
        self.assertEqual(
            len(diagnostics.protecao({'ok_at': 99 * DIA}, {'biblioteca': 2, 'saves': 3}, now)['warnings']), 2
        )
        self.assertIn('conferir', diagnostics.protecao({'ok_at': 99 * DIA}, None, now)['warnings'][0])


if __name__ == '__main__':
    unittest.main()
