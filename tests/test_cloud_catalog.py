import tempfile
import unittest
import json
from pathlib import Path
from unittest import mock
from core import cloud,cloud_catalog
class TestCloudCatalog(unittest.TestCase):
    def test_only_cached_dependencies_are_published_without_rom_or_bios(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);folder=root/'BIOS/RetroArch/fbneo';folder.mkdir(parents=True)
            (folder/'Arcade only.dat').write_text('<game name="clone" romof="parent"><game name="parent"><game name="../invalid">')
            store=cloud.MemoryStorage();cloud_catalog.publish_arcade({'pc':{'roms_root':str(root/'ROMs')}},store)
            self.assertEqual(json.loads(store.get('catalog/arcade.json'))['parents'],{'clone':'parent','parent':''})
            self.assertEqual(len(store.files),1)
    def test_arcade_names_come_from_dat_descriptions(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);folder=root/'BIOS/RetroArch/fbneo';folder.mkdir(parents=True)
            (folder/'Arcade only.dat').write_text('<datafile><game name="kof97"><description>The King of Fighters &apos;97</description></game></datafile>')
            store=cloud.MemoryStorage();cloud_catalog.publish_arcade({'pc':{'roms_root':str(root/'ROMs')}},store)
            self.assertEqual(json.loads(store.get('catalog/arcade.json'))['names'],{'kof97':"The King of Fighters '97"})
    def test_unchanged_dats_are_not_reread_nor_downloaded_again(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);folder=root/'BIOS/RetroArch/fbneo';folder.mkdir(parents=True)
            dat=folder/'Arcade only.dat';dat.write_text('<datafile><game name="kof97"/></datafile>')
            cfg={'pc':{'roms_root':str(root/'ROMs')}};store=cloud.MemoryStorage();cloud_catalog.publish_arcade(cfg,store)
            with mock.patch.object(cloud_catalog.arcade,'load_dat') as load, mock.patch.object(store,'get') as get:
                cloud_catalog.publish_arcade(cfg,store)
            load.assert_not_called();get.assert_not_called()
            dat.write_text('<datafile><game name="kof97"/><game name="kof98"/></datafile>')
            cloud_catalog.publish_arcade(cfg,store)
            self.assertIn('kof98',json.loads(store.get('catalog/arcade.json'))['parents'])
    def test_remote_is_checked_again_once_a_day_with_same_dats(self):
        """Revisão da rodada 2, #3: catalog/arcade.json apagado no Drive volta em até um dia, sem reiniciar."""
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);folder=root/'BIOS/RetroArch/fbneo';folder.mkdir(parents=True)
            (folder/'Arcade only.dat').write_text('<datafile><game name="kof97"/></datafile>')
            cfg={'pc':{'roms_root':str(root/'ROMs')}};store=cloud.MemoryStorage();agora=[1000.0]
            cloud_catalog.publish_arcade(cfg,store,clock=lambda:agora[0])
            store.files.clear()
            agora[0]+=cloud_catalog.RECONFERIR-1;cloud_catalog.publish_arcade(cfg,store,clock=lambda:agora[0])
            self.assertFalse(store.files)
            agora[0]+=2;cloud_catalog.publish_arcade(cfg,store,clock=lambda:agora[0])
            self.assertIn('kof97',json.loads(store.get('catalog/arcade.json'))['parents'])
