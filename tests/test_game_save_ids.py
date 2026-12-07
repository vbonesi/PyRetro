import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import quote
from core import game_save_ids as ids, library, serials
from test_api import BaseAPI


class SaveIdTests(unittest.TestCase):
    def test_psp_region_requires_exact_match_or_user_choice(self):
        game = library._blank_game('Game', 'Sony - PSP')
        index = {'PSP': {'ULUS-12345': 'Game (USA)', 'ULES-12345': 'Game (Europe)'}}
        result = ids.mapping({}, game, index)
        self.assertEqual(result['status'], 'needs-choice')
        self.assertEqual(result['titleIds'], [])
        self.assertEqual(result['filters'], [])
        self.assertEqual(len(result['candidates']), 2)
        game['nome'] = 'Game (USA)'
        result = ids.mapping({}, game, index)
        self.assertEqual(result['titleIds'], ['ULUS12345'])
        self.assertEqual(len(result['filters']), 2)
        game['plataforma'] = 'Super Nintendo'
        self.assertEqual(ids.mapping({}, game, index)['status'], 'unsupported')

    def test_alias_can_identify_but_multiple_exact_aliases_are_ambiguous(self):
        game = library._blank_game('Localized name', 'PSP')
        game['nomes_alt'] = ['Game (USA)']
        index = {'PSP': {'ULUS12345': 'Game (USA)', 'ULES12345': 'Game (Europe)'}}
        self.assertEqual(ids.mapping({}, game, index)['status'], 'identified')
        game['nomes_alt'].append('Game (Europe)')
        self.assertEqual(ids.mapping({}, game, index)['status'], 'needs-choice')

    def test_filters_do_not_cross_title_extdata_content_or_history(self):
        self.assertFalse(ids.matches('3ds-saves', 'Nintendo 3DS/' + '0'*32 + '/' + '1'*32 + '/title/00040000/00123400/data/main', '0004000000123400'))
        self.assertTrue(ids.matches('psp-saves', 'ULUS12345DATA00/DATA.BIN', 'ULUS12345'))
        self.assertTrue(ids.matches('psp-states', 'ULUS12345_1.00_0.ppst', 'ULUS12345'))
        self.assertFalse(ids.matches('psp-saves', 'ULES12345DATA00/DATA.BIN', 'ULUS12345'))
        self.assertFalse(ids.matches('psp-saves', 'ULUS12345DATA00/.pyretro-history/x', 'ULUS12345'))

    def test_missing_or_corrupt_cache_does_not_fetch(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(serials, 'INDEX_PATH', Path(temp)/'cache.json'), \
                patch.object(serials.urllib.request, 'urlopen', side_effect=AssertionError('no network')):
            self.assertEqual(serials.cached_index(), {})
            serials.INDEX_PATH.write_text('not json')
            self.assertEqual(serials.cached_index(), {})


class SaveIdRouteTests(BaseAPI):
    def setUp(self):
        self.game = library._blank_game('Game (USA)', 'PSP')
        self.gravar_biblioteca([self.game])

    def test_lookup_by_library_id_without_reading_saves_or_network(self):
        with patch.object(serials, 'cached_index', return_value={'PSP': {'ULUS-12345': 'Game (USA)'}}):
            status, result = self.pedir('/api/mobile/saves/game?id='+quote(self.game['id']))
        self.assertEqual(status, 200)
        self.assertEqual(result['id'], self.game['id'])
        self.assertEqual(result['titleIds'], ['ULUS12345'])
        self.assertEqual(self.pedir('/api/mobile/saves/game')[0], 400)
        self.assertEqual(self.pedir('/api/mobile/saves/game?id=missing')[0], 404)
