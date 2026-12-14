import unittest
from types import SimpleNamespace as NS
from collections import deque
import pygame
from test_expanded import fixture
from game.entities.voxel_sprite import VoxelSprite
from game.entities.unit import Unit
from game.world.map import IsometricMap
from engine.rendering.terrain_pose import unit_gradient
from engine.rendering.ordered_scene import pose_camera,camera_for_heading
from engine.rendering.map_lighting import MapLighting
from engine.rendering.native_remap import rules_house_hsv
from engine.rendering.native_palette import scene_palette
from parsers.ini_parser import IniParser

class OrderedTerrainTests(unittest.TestCase):
    def test_ramp_only_and_bridge_exclusion(self):
        w=IsometricMap(5,5,None);w.tiles={(x,y):NS(height=int(x>=3)) for x in range(5) for y in range(5)}
        u=NS(unit_type=NS(category='vehicle',speed_type='track'),movement=NS(cell=(2,2),x=2.,y=2.,path=deque(),footprint=(1,1),bridge_mode='auto'))
        self.assertEqual(unit_gradient(w,u),(0,0))
        w.ramp_cells.add((2,2))
        self.assertEqual(unit_gradient(w,u),(4,0))
        u.movement.path.append((3,2));u.movement.x=2.5
        self.assertEqual(unit_gradient(w,u),(2,0))
        u.unit_type.speed_type='hover'
        self.assertEqual(unit_gradient(w,u),(0,0))
    def test_flat_camera_exact_and_ramp_attitude(self):
        self.assertEqual(pose_camera(7),camera_for_heading(7))
        self.assertNotEqual(pose_camera(7,(4,0)),camera_for_heading(7))
        v,h=fixture();s=VoxelSprite(v,h,[(100,100,100)]*256)
        for g in ((4,0),(0,-4),(0,0)):
            self.assertGreater(s.image(0,0,0,gradient=g).get_bounding_rect(min_alpha=255).width,0)
        self.assertEqual(s.ordered_fallbacks,0)
        self.assertEqual(s.ordered_scene.misses,3)
    def test_shadow_only_not_pickable(self):
        v,h=fixture();s=VoxelSprite(v,h,[(160,140,120)]*256);u=Unit(s,1,1)
        w=IsometricMap(5,5,None)
        image=s.image(0,0,0);rect=s.rect_at(image,u.screen_position(w))
        shadow=[(x,y) for y in range(image.get_height()) for x in range(image.get_width()) if image.get_at((x,y)).a==128]
        self.assertTrue(shadow)
        for x,y in shadow: self.assertFalse(u.hit_test((rect.x+x,rect.y+y),w))
    def test_rules_hsv_and_flat_extra(self):
        rules=IniParser(data='[Colors]\nDarkBlue=153,214,212\nDarkRed=0,230,255\n[AudioVisual]\nExtraUnitLight=.2')
        self.assertEqual(rules_house_hsv(rules,'Allied'),(153,214,212))
        self.assertEqual(rules_house_hsv(rules,'Soviet'),(0,230,255))
        self.assertIsNone(rules_house_hsv(rules,'Neutral'))
        env=MapLighting.from_map(None,rules)
        self.assertEqual(env.sample(0,0,category='vehicle'),(304,304,304))
        factors,profile=env.components(0,0,category='vehicle')
        self.assertEqual(profile[1],(1000,1000,1000))
        pal=tuple((i,i,i) for i in range(256))
        self.assertIs(scene_palette(pal,profile),scene_palette(pal,profile))

if __name__=='__main__': unittest.main()
