import unittest,struct
import pygame
from parsers.vpl import Vpl
from parsers.ini_parser import IniParser
from engine.rendering.voxel_lighting import VoxelLighting
from engine.rendering.ordered_scene import camera_for_heading,project_offset,flat_pages,pitched_matrix
from game.entities.voxel_sprite import VoxelSprite
from test_expanded import fixture
from parsers.voxel import Vxl
from parsers.voxel_pose import transform

def vpl():
    return Vpl(struct.pack('<4I',16,31,32,0)+bytes(768)+bytes(range(256))*32)

class OrderedRuntimeTests(unittest.TestCase):
    def make(self,**kwargs):
        v,h=fixture()
        return VoxelSprite(v,h,[(i,i,i) for i in range(256)],vpl=vpl(),lighting=VoxelLighting(raster='ordered'),**kwargs)
    def test_heading_phase(self):
        self.assertGreater(camera_for_heading(0)[0],.99)
        self.assertLess(camera_for_heading(8)[4],-.49)
        self.assertGreater(project_offset(camera_for_heading(0),100)[0],0)
        self.assertGreater(project_offset(camera_for_heading(8),100)[1],0)
    def test_palette_independent_geometry_cache(self):
        s=self.make()
        a=s.image(0,0,0,shadow_enabled=False)
        b=s.image(0,0,0,factors=(128,128,128),shadow_enabled=False)
        self.assertGreater(a.get_bounding_rect().width,0)
        self.assertEqual(a.get_bounding_rect(),b.get_bounding_rect())
        self.assertNotEqual(pygame.image.tostring(a,'RGBA'),pygame.image.tostring(b,'RGBA'))
        self.assertEqual(s.ordered_scene.misses,1)
        self.assertEqual(s.ordered_scene.hits,1)
        self.assertEqual(s.ordered_fallbacks,0)
    def test_pose_anchor_and_parts(self):
        v,h=fixture();s=self.make(turret=(v,h),barrel=(v,h),turret_offset=40)
        for frame in (0,1):
            for hull in (0,8,16,24):
                im=s.image(frame,hull,(hull+8)%32,1)
                self.assertEqual(im.get_size(),s.canvas_size)
                self.assertGreater(im.get_bounding_rect(min_alpha=255).width,0)
        self.assertEqual(s.ordered_fallbacks,0)
        self.assertEqual(s.ordered_scene.misses,8)
    def test_missing_vpl_keeps_ordered_geometry(self):
        v,h=fixture();s=VoxelSprite(v,h,[(i,i,i) for i in range(256)],lighting=VoxelLighting(raster='ordered'))
        im=s.image(0,0,0)
        self.assertEqual(s.ordered_fallbacks,0)
        self.assertIsNotNone(s.ordered_scene)
        self.assertGreater(im.get_bounding_rect(min_alpha=128).width,0)
        self.assertIs(im,s.image(0,0,0))
        self.assertIs(im,s.image(0,0,0,raster='splat'))
    def test_geometry_failure_falls_back_to_fixed(self):
        from unittest.mock import patch
        s=self.make()
        with patch('engine.rendering.ordered_scene.OrderedScene.pose',side_effect=ValueError('test failure')):
            im=s.image(0,0,0)
        self.assertEqual(s.ordered_fallbacks,1)
        self.assertEqual(s.ordered_last_error,'test failure')
        self.assertIs(im,s.image(0,0,0,raster='fixed'))
    def test_pitch_keeps_pivot(self):
        v,h=fixture();l=Vxl(v).limbs[0];m=l.matrix
        p=(l.minimum[0],(l.minimum[1]+l.maximum[1])/2,(l.minimum[2]+l.maximum[2])/2)
        for a,b in zip(transform(m,p),transform(pitched_matrix(m,l,2),p)):
            self.assertAlmostEqual(a,b)
    def test_rules_and_lut(self):
        self.assertEqual(VoxelLighting.from_rules(IniParser(data='[AudioVisual]\nChronoStormVoxelRaster=ordered')).raster,'ordered')
        self.assertEqual(flat_pages(4,0,32)[253:],bytes([16]*3))
        self.assertEqual(VoxelLighting().raster,'ordered')
        self.assertEqual(VoxelLighting(raster='splat').raster,'ordered')
        self.assertTrue(VoxelLighting.from_rules(IniParser(data='')).native_remap)
        self.assertEqual(VoxelLighting.from_rules(IniParser(data='[AudioVisual]\nChronoStormVoxelRaster=splat')).raster,'ordered')

if __name__=='__main__': unittest.main()
