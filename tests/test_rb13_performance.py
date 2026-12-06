"""Regression gates for on-demand poses and local terrain invalidation."""
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch
import pygame
from game.entities.voxel_sprite import VoxelSprite
from game.entities.unit import Unit
from game.world.map import IsometricMap
from game.world.economy import House,BuildSpec
from game.ui.production_sidebar import entries
from parsers.ini_parser import IniParser
from test_expanded import fixture

class RB13Performance(unittest.TestCase):
    def test_no_eager_voxel_raster(self):
        v,h=fixture()
        with patch.object(VoxelSprite,'image',side_effect=AssertionError('eager pose')):
            s=VoxelSprite(v,h)
            u=Unit(s,0,0)
            self.assertEqual(len(s.frames),8)
            self.assertIs(u.sprite_probe(),s.bounds_probe)
        self.assertFalse(s.cache)
        self.assertIs(s.frames[0],s.image(0,0,0))
        self.assertIs(s.frames[-1],s.image(0,28,28))
        self.assertEqual(len(s.frames[2:4]),2)
        with self.assertRaises(IndexError):
            _=s.frames[8]

    def test_pose_eviction_does_not_pin_base_images(self):
        v,h=fixture();s=VoxelSprite(v,h);s.cache_limit=2
        original=s.frames[0].copy()
        for i in range(1,4): _=s.frames[i]
        self.assertEqual(len(s.cache),2)
        self.assertEqual(pygame.image.tobytes(original,'RGBA'),
                         pygame.image.tobytes(s.frames[0],'RGBA'))

    def test_remote_fog_does_not_rebuild_local_terrain(self):
        m=IsometricMap(100,100,None,60,60)
        m.tiles={(0,0):NS(index=0,subtile=0,height=0),
                 (99,99):NS(index=0,subtile=0,height=0)}
        base=pygame.Surface((60,30),pygame.SRCALPHA)
        base.fill((200,180,160,255))
        m.atlas=NS(images=lambda i,j:(base,None,(0,0)))
        target=pygame.Surface((120,120))
        fog=NS(visible={(0,0)},explored={(0,0)},version=0)
        with patch.object(m,'_draw_terrain',wraps=m._draw_terrain) as render:
            m.draw_terrain(target,fog)
            fog.visible.add((99,99));fog.explored.add((99,99));fog.version+=1
            m.draw_terrain(target,fog)
            self.assertEqual(render.call_count,1)
            fog.visible.remove((0,0));fog.version+=1
            m.draw_terrain(target,fog)
            self.assertEqual(render.call_count,2)
            m.offset_y-=2970
            m.draw_terrain(target,fog)
            self.assertEqual(render.call_count,3)

    def test_candidate_cache_invalidation(self):
        m=IsometricMap(20,20,None)
        m.tiles={(i,i):NS(height=0) for i in range(20)}
        view=NS(left=0,top=0,right=100,bottom=100)
        first=m._visible_cells(view,margin=0)
        self.assertIs(first,m._visible_cells(view,margin=0))
        m.offset_y-=300
        self.assertNotEqual(first,m._visible_cells(view,margin=0))

    def test_sidebar_defense_classification_and_queue(self):
        h=House('A')
        yard=BuildSpec('Y','building',0,1,factory='BuildingType',tech_level=-1)
        gun=BuildSpec('G','building',10,1)
        locked=BuildSpec('L','building',10,1,tech_level=-1)
        h.buildings=[NS(build_spec=yard,health=100)]
        rules=IniParser(data='[G]\nBuildCat=Combat\n[L]\nIsBaseDefense=yes')
        state=NS(player=h,registry=NS(rules=rules),stock_options=True,
                 specs={s.id:s for s in (yard,gun,locked)})
        with patch.object(rules,'section',wraps=rules.section) as lookup:
            self.assertEqual(entries(state,'defense'),[gun])
            self.assertEqual(lookup.call_count,1)
        self.assertEqual(h.enqueue(gun),'')
        h.buildings.clear()
        self.assertEqual(entries(state,'defense'),[gun])
        self.assertEqual(entries(state,'building'),[])

if __name__=='__main__':unittest.main()
