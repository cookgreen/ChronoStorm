"""Retail visual regressions: full TMP fog and nested cameo archives."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path
from engine.resource_layout import mount_install

class CameoMountTests(unittest.TestCase):
    def test_nested_localized_cameos(self):
        class Assets:
            def __init__(self):
                self.file_index={}
                self.names=[]
                self.root=''
            def mount_from_filepath(self,path,name):
                self.root=name
            def get_file(self,name):
                if (self.root,name) in (('language.mix','cameo.mix'),('langmd.mix','cameomd.mix')):
                    return b'archive'
                return None
            def mount_from_bytes(self,data,name):
                self.names.append(name)
        assets=Assets()
        with patch('engine.resource_layout.archive_paths',return_value=[Path('language.mix'),Path('langmd.mix')]),patch('engine.resource_layout._crc',return_value=1):
            mount_install(assets,'.','yr')
        self.assertEqual(assets.names,['cameo.mix','cameomd.mix'])

try:
    import pygame
except ImportError:
    pygame=None

@unittest.skipIf(pygame is None,'Pygame required')
class TerrainFogTests(unittest.TestCase):
    def test_hidden_cliff_does_not_leak_and_explored_is_dim(self):
        from game.world.map import IsometricMap
        m=IsometricMap(1,1,None,60,60)
        m.tiles={(0,0):SimpleNamespace(index=0,subtile=0,height=0)}
        m.draw_order=[(0,0)]
        base=pygame.Surface((60,30),pygame.SRCALPHA)
        base.fill((200,180,160,255))
        extra=pygame.Surface((12,70),pygame.SRCALPHA)
        extra.fill((240,150,80,255))
        m.atlas=SimpleNamespace(images=lambda i,j:(base,extra,(24,0)))
        out=pygame.Surface((120,140))
        fog=SimpleNamespace(visible=set(),explored=set())
        out.fill((20,20,20));m.draw_terrain(out,fog)
        self.assertEqual(tuple(out.get_at((58,100)))[:3],(20,20,20))
        fog.explored.add((0,0))
        m.draw_terrain(out,fog)
        self.assertTrue(20<out.get_at((58,100)).r<240)
        fog.visible.add((0,0))
        m.draw_terrain(out,fog)
        self.assertEqual(tuple(out.get_at((58,100)))[:3],(240,150,80))
        self.assertEqual(tuple(extra.get_at((0,0)))[:3],(240,150,80))

if __name__=='__main__': unittest.main()
