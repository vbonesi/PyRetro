"""TV: presença local real, sem inferir instalação por uma capa/descritor órfão."""
from pathlib import Path
from unittest.mock import patch
import isolamento  # noqa: F401 - HOME, config e caches de teste (antes de core/server)
from test_api import BaseAPI
from core import pc_games, tv_apps
from core import tv
from core import library


class TestTVCatalog(BaseAPI):
    def setUp(self):
        self.gravar_biblioteca([])

    def test_multi_disc_rom_is_one_catalog_item_with_its_discs(self):
        itens = [
            {'name': 'Aconcagua (Disc 2)', 'code': 'PS', 'romName': 'Aconcagua (Disc 2).chd', 'platform': 'PS1', 'local': False,
             'downloadName': 'Aconcagua (Disc 2).chd', 'driveName': 'Aconcagua (Disc 2).chd', 'tracking': {}},
            {'name': 'Aconcagua (Disc 1)', 'code': 'PS', 'romName': 'Aconcagua (Disc 1).chd', 'platform': 'PS1', 'local': True,
             'downloadName': None, 'driveName': 'Aconcagua (Disc 1).chd', 'tracking': {}},
            {'name': 'Outro', 'code': 'PS', 'romName': 'Outro.chd', 'platform': 'PS1', 'local': False, 'tracking': {}},
            {'name': 'Aconcagua', 'platform': 'PC', 'id': 'pc', 'tracking': {}},
        ]
        grupo = tv.group_discs(itens)
        self.assertEqual(len(grupo), 3)
        jogo = next(g for g in grupo if g.get('discs'))
        self.assertEqual(jogo['name'], 'Aconcagua')
        self.assertEqual([d['romName'] for d in jogo['discs']], ['Aconcagua (Disc 1).chd', 'Aconcagua (Disc 2).chd'])
        self.assertTrue(jogo['local'])  # algum disco está no PC
        self.assertEqual(jogo['downloadName'], 'Aconcagua (Disc 2).chd')  # baixa o primeiro disco que falta
        self.assertNotIn('discs', next(g for g in grupo if g['name'] == 'Outro'))

    def test_catalog_keys_are_unique(self):
        from core import tv_home
        (self.capas_dir / 'Jogo (Disc 1).png').write_bytes(b'x')
        (self.capas_dir / 'Jogo (Disc 2).png').write_bytes(b'x')
        with patch.object(pc_games, 'installed_indexes', return_value={k: {} for k in ('steam', 'legendary', 'gog', 'nile')}):
            status, items = self.pedir('/api/tv/catalog')
        self.assertEqual(status, 200)
        chaves = [g['key'] for g in items]
        self.assertEqual(len(chaves), len(set(chaves)), 'chave repetida no catálogo')

    def test_local_only_complete_roms_and_no_network_refresh(self):
        folder = self.raiz / 'ROMs/PS2'
        folder.mkdir(exist_ok=True)
        (folder / 'Vazia.iso').write_bytes(b'')
        (folder / 'Completa.iso').write_bytes(b'jogo')
        (folder / 'Parcial.iso.part').write_bytes(b'parcial')
        with patch.object(pc_games, 'installed_indexes', return_value={k: {} for k in ('steam', 'legendary', 'gog', 'nile')}):
            status, items = self.pedir('/api/tv/local')
        self.assertEqual(status, 200)
        names = [g['name'] for g in items]
        self.assertIn('Chrono Trigger', names)
        self.assertIn('Final Fantasy VI', names)  # sem capa também aparece
        self.assertIn('Completa', names)
        self.assertNotIn('Vazia', names)
        self.assertFalse(any('Parcial' in n for n in names))

    def test_catalog_includes_cloud_cache_and_cover_without_claiming_installed(self):
        (self.capas_dir / 'Só capa.png').write_bytes(b'imagem')
        self.gravar_biblioteca([library._blank_game('Só capa', "Nintendo - Super Nintendo Entertainment System")])
        with patch.object(pc_games, 'installed_indexes', return_value={k: {} for k in ('steam', 'legendary', 'gog', 'nile')}):
            status, items = self.pedir('/api/tv/catalog')
        self.assertEqual(status, 200)
        cloud = next(g for g in items if g['name'] == 'Bomba Patch')
        self.assertFalse(cloud['local'])
        self.assertEqual(cloud['downloadName'], 'Bomba Patch.iso')
        self.assertFalse(next(g for g in items if g['name'] == 'Só capa')['local'])

    def test_light_system_games_in_the_drive_cache_are_downloadable_without_a_local_rom(self):
        import json as _json
        from test_api import srv as _srv
        catalog = _json.loads(_srv.HEAVY_CATALOG_PATH.read_text())
        original = _json.dumps(catalog)
        catalog['systems']['SFC'] = [{'name': 'Só no Drive.sfc', 'size': 10, 'is_dir': False},
                                     {'name': 'Chrono Trigger.sfc', 'size': 3, 'is_dir': False}]
        _srv.HEAVY_CATALOG_PATH.write_text(_json.dumps(catalog))
        self.addCleanup(_srv.HEAVY_CATALOG_PATH.write_text, original)
        with patch.object(pc_games, 'installed_indexes', return_value={k: {} for k in ('steam', 'legendary', 'gog', 'nile')}):
            status, items = self.pedir('/api/tv/catalog')
        self.assertEqual(status, 200)
        remote = next(g for g in items if g['name'] == 'Só no Drive')
        self.assertEqual((remote['local'], remote['downloadName'], remote['code']), (False, 'Só no Drive.sfc', 'SFC'))
        chrono = next(g for g in items if g['name'] == 'Chrono Trigger' and g['code'] == 'SFC')
        self.assertTrue(chrono['local'])

    def test_catalog_cover_url_changes_when_cover_file_changes(self):
        import os
        capa = self.capas_dir / 'Só capa.png'
        capa.write_bytes(b'imagem')
        self.gravar_biblioteca([library._blank_game('Só capa', "Nintendo - Super Nintendo Entertainment System")])
        os.utime(capa, (1_000_000, 1_000_000))
        with patch.object(pc_games, 'installed_indexes', return_value={k: {} for k in ('steam', 'legendary', 'gog', 'nile')}):
            first = next(g for g in self.pedir('/api/tv/catalog')[1] if g['name'] == 'Só capa')['cover']
            os.utime(capa, (2_000_000, 2_000_000))
            second = next(g for g in self.pedir('/api/tv/catalog')[1] if g['name'] == 'Só capa')['cover']
        self.assertTrue(first.endswith('?v=1000000'))
        self.assertNotEqual(first, second)
        import urllib.request
        with urllib.request.urlopen(self.url + second, timeout=30) as r:  # a query não atrapalha a rota /images
            self.assertEqual(r.read(), b'imagem')

    def test_cover_without_rom_or_card_does_not_appear(self):
        (self.capas_dir / 'Fantasma.png').write_bytes(b'imagem')
        with patch.object(pc_games, 'installed_indexes', return_value={k: {} for k in ('steam', 'legendary', 'gog', 'nile')}):
            items = self.pedir('/api/tv/catalog')[1]
        self.assertFalse([g for g in items if g['name'] == 'Fantasma'])

    def test_apps_launch_only_registered_id_and_fixed_argv(self):
        apps = {'exemplo': {'nome': 'Exemplo', 'comando': ['/usr/bin/exemplo', '--tv']}}
        with patch.object(tv_apps, 'entries', return_value=apps), patch.object(tv_apps, 'session_env', return_value={}), \
                patch.object(tv_apps.subprocess, 'Popen') as launch:
            self.assertEqual(self.pedir('/api/tv/apps')[1], [{'id': 'exemplo', 'name': 'Exemplo', 'icon': '▣'}])
            self.assertEqual(self.pedir('/api/tv/apps/launch', {'id': 'exemplo', 'command': 'ignored'})[0], 200)
            self.assertEqual(launch.call_args.args[0], ['/usr/bin/exemplo', '--tv'])
            self.assertNotIn('shell', launch.call_args.kwargs)
            launch.reset_mock()
            self.assertEqual(self.pedir('/api/tv/apps/launch', {'id': 'exemplo;whoami'})[0], 400)
            launch.assert_not_called()

    def test_arcade_unknown_display_name_falls_back_to_romset(self):
        folder = self.raiz / 'ROMs/ARCADE'; folder.mkdir(exist_ok=True)
        (folder / 'unknown.zip').write_bytes(b'rom')
        cfg = {'pc': {'roms_root': str(self.raiz / 'ROMs'), 'capas_root': str(self.raiz / 'Capas')},
               'systems': {'ARCADE': {'exts': ['zip'], 'capas': 'Arcade'}}}
        result = tv.local_roms(cfg, {'games': []}, {'outro': 'Outro'})
        self.assertEqual(result[0]['name'], 'unknown')

    def test_catalog_does_not_promote_wishlist_to_owned(self):
        wish = library._blank_game('Só desejo', 'Steam'); wish['fontes'] = ['wishlist:steam']
        owned = library._blank_game('Possuído e desejado', 'Steam'); owned['fontes'] = ['steam', 'wishlist:xbox']
        self.gravar_biblioteca([wish, owned])
        with patch.object(pc_games, 'installed_indexes', return_value={k: {} for k in ('steam', 'legendary', 'gog', 'nile')}):
            status, items = self.pedir('/api/tv/catalog')
        self.assertEqual(status, 200)
        names = [g['name'] for g in items]
        self.assertNotIn('Só desejo', names)
        self.assertIn('Possuído e desejado', names)

    def test_catalog_traz_o_estado_da_regra_em_jogar(self):
        """A7: card gravado como "quero" mas com posse na Steam aparece como "tenho" no catálogo (sem gravar)."""
        g = library._blank_game('Comprado depois', 'Steam'); g['fontes'] = ['steam']
        g['jogar'] = {'estado': 'quero', 'plataforma': None, 'loja': None}
        self.gravar_biblioteca([g])
        with patch.object(pc_games, 'installed_indexes', return_value={k: {} for k in ('steam', 'legendary', 'gog', 'nile')}):
            status, items = self.pedir('/api/tv/catalog')
        self.assertEqual(status, 200)
        item = next(x for x in items if x['name'] == 'Comprado depois')
        self.assertEqual(item['tracking']['jogar']['estado'], 'tenho')
