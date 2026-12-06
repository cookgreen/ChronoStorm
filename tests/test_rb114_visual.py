import unittest
from types import SimpleNamespace as NS
import pygame
from game.world.shroud import feather_known
from game.world.map import IsometricMap
from engine.radar import RadarRenderer
from game.world.terrain import TerrainAtlas

class VisualTests(unittest.TestCase):
    def test_shroud_keeps_hidden_alpha(self):
        layer=pygame.Surface((160,100),pygame.SRCALPHA)
        layer.fill((200,180,160,255),(30,20,100,60))
        feather_known(layer)
        self.assertEqual(layer.get_at((0,50)).a,0)
        self.assertEqual(layer.get_at((30,50)).a,255)
        self.assertLess(layer.get_at((30,50)).r,layer.get_at((80,50)).r)
        self.assertEqual(layer.get_at((80,50)).r,200)
    def test_full_viewport_not_darkened(self):
        layer=pygame.Surface((90,45),pygame.SRCALPHA); layer.fill((200,180,160,255))
        feather_known(layer)
        self.assertEqual(tuple(layer.get_at((0,0))),(200,180,160,255))
    def test_shroud_cache_flag(self):
        m=IsometricMap(1,1,None,60,60)
        m.tiles={(0,0):NS(index=0,subtile=0,height=0)}
        base=pygame.Surface((60,30),pygame.SRCALPHA);base.fill((255,255,255))
        m.atlas=NS(images=lambda i,j:(base,None,(0,0)))
        out=pygame.Surface((120,120))
        fog=NS(visible={(0,0)},explored={(0,0)})
        m.draw_terrain(out,fog);key=m._terrain_cache_key
        m.soft_shroud=True;m.draw_terrain(out,fog)
        self.assertNotEqual(key,m._terrain_cache_key)
    def test_sampled_radar_does_not_read_hidden_cell(self):
        calls=[]
        def color(i,j):
            calls.append(i);return (100,150,200)
        m=NS(cols=3,rows=1,tiles={(i,0):NS(index=i,subtile=0) for i in range(3)},atlas=NS(radar_color=color))
        w=NS(map=m,visibility=NS(explored={(0,0),(1,0)},visible={(1,0)}),player_owner='Soviet')
        r=RadarRenderer(); surf=r.terrain((30,10),w)
        self.assertEqual(tuple(surf.get_at((5,5)))[:3],(36,54,72))
        self.assertEqual(tuple(surf.get_at((15,5)))[:3],(100,150,200))
        self.assertNotIn(2,calls)
        self.assertEqual(tuple(surf.get_at((25,5)))[:3],(8,20,14))
    def test_radar_sample_cache(self):
        a=TerrainAtlas.__new__(TerrainAtlas)
        a.radar_colors={};a.palette=[(i,i,255-i) for i in range(256)]
        calls=[];a.cell=lambda i,j:(calls.append((i,j)) or NS(pixels=bytes([100]*900)))
        self.assertEqual(a.radar_color(0,0),(100,100,155))
        self.assertEqual(a.radar_color(0,0),(100,100,155))
        self.assertEqual(len(calls),1)

    def test_fractional_radar_cells_fill_without_stripes(self):
        surf=pygame.Surface((17,11));surf.fill((0,0,0))
        for x in range(7):
            for y in range(5):
                RadarRenderer.dot(surf,(x,y),(100,100,100),7,5)
        self.assertTrue(all(surf.get_at((x,y)).r==100 for x in range(17) for y in range(11)))
