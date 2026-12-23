import json
import tempfile
import unittest
from unittest.mock import patch

from core import diagnostics
from test_api import BaseAPI


class TestDiagnostics(unittest.TestCase):
    def test_allowlist_does_not_leak_configuration_or_exception(self):
        with tempfile.TemporaryDirectory(prefix='private-user-') as root:
            cfg = {'pc': {'roms_root': root, 'saves_root': '/private/account/save',
                          'states_root': '\x00private', 'backups_root': root},
                   'token': 'SECRET_TOKEN', 'host': '192.0.2.77', 'library': ['PRIVATE_GAME']}
            report = diagnostics.report(cfg, 'PRIVATE_GAME', which=lambda _: '/private/bin/executable')
            text = json.dumps(report)
            for secret in (root, '/private', 'SECRET_TOKEN', '192.0.2.77', 'PRIVATE_GAME'):
                self.assertNotIn(secret, text)
            self.assertEqual(report['play_state'], 'unknown')
            self.assertEqual(report['checks'][0]['status'], 'present')
            self.assertEqual(report['checks'][1]['status'], 'missing')

    def test_missing_programs_have_action_and_no_process_runs(self):
        with patch('subprocess.run', side_effect=AssertionError('must not run')):
            result = diagnostics.report({}, 'idle', which=lambda _: None)
        self.assertTrue(all(c['action'] for c in result['checks']))


class TestDiagnosticRoute(BaseAPI):
    def test_report_contains_no_fixture_paths_or_inventory(self):
        status, report = self.pedir('/api/diagnostics')
        self.assertEqual(status, 200)
        self.assertEqual(report['application'], 'PyRetro')
        self.assertNotIn(str(self.raiz), json.dumps(report))
        self.assertNotIn('Chrono Trigger', json.dumps(report))


class TestNuvemIlegivel(unittest.TestCase):
    """Revisão da rodada 1, #3 e #4: segmento do diário e manifesto de saves ilegíveis aparecem no Diagnóstico."""

    def test_sem_rodada_ainda(self):
        self.assertEqual(diagnostics.nuvem({}), {'enabled': False,
                                                 'journal': {'checked_at': None, 'ok': None, 'unreadable': []},
                                                 'saves': {'checked_at': None, 'unreadable': []}})

    def test_ilegiveis_sem_caminho_nem_erro(self):
        cloud = diagnostics.nuvem({'cloud': {'remote': 'drive:PyRetro-Nuvem'}},
                                  {'ok': True, 'at': 10.0, 'unreadable': ['journal/celular/00001-00034.json'],
                                   'error': '/home/privado/x'},
                                  {'at': 20.0, 'unreadable': [{'group': 'saves', 'device': 'celular'}]})
        self.assertEqual(cloud, {'enabled': True,
                                 'journal': {'checked_at': 10.0, 'ok': True,
                                             'unreadable': [{'device': 'celular', 'segment': '00001-00034.json'}]},
                                 'saves': {'checked_at': 20.0, 'unreadable': [{'group': 'saves', 'device': 'celular'}]}})
        self.assertNotIn('privado', json.dumps(diagnostics.report({}, cloud=cloud)))
        self.assertNotIn('PyRetro-Nuvem', json.dumps(cloud))


class TestDiagnosticoNuvemRota(BaseAPI):
    def test_rota_traz_o_ultimo_estado_da_nuvem(self):
        import test_api
        sync = test_api.srv.cloud_sync_mod
        with patch.dict(sync.LAST_LIBRARY, {'ok': True, 'at': 5.0, 'unreadable': ['journal/tablet/00002-00003.json']}, clear=True), \
                patch.dict(sync.LAST_SAVES, {'at': 6.0, 'unreadable': [{'group': 'saves', 'device': 'tablet'}]}, clear=True):
            status, report = self.pedir('/api/diagnostics')
        self.assertEqual(status, 200)
        self.assertEqual(report['cloud']['journal']['unreadable'], [{'device': 'tablet', 'segment': '00002-00003.json'}])
        self.assertEqual(report['cloud']['saves']['unreadable'], [{'group': 'saves', 'device': 'tablet'}])


class TestDiagnosticoProtecaoRota(BaseAPI):
    def test_avisa_com_a_nuvem_ligada_e_sem_caminhos(self):
        import test_api
        cfg = test_api.srv.load_config()
        cfg['cloud'] = {'remote': 'drive:Privado', 'device': 'pc'}
        with patch.object(test_api.srv, 'load_config', return_value=cfg):
            status, report = self.pedir('/api/diagnostics')
        self.assertEqual(status, 200)
        self.assertEqual(report['protection']['pending'], {'biblioteca': 0, 'saves': 0})
        self.assertIn('Nenhum ensaio', report['protection']['warnings'][0])
        self.assertNotIn(str(self.raiz), json.dumps(report))
        self.assertNotIn('Privado', json.dumps(report))
