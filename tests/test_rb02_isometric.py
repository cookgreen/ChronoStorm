"""RB02 geometry and adapter regression tests.

Without Pygame, only import the actual map class with a temporary empty
module; no drawing is mocked or claimed tested. The raster test skips.
"""
import importlib.util
import math
import random
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace as NS

from game.world.isometric import (project_ground,inverse_ground,original_world_planar,
    nearest_cell,pick_ground,extend_art_bounds,candidate_box,ground_bounds,clamp_camera,depth_key)
from engine.camera import CameraController,screen_to_map_float,minimap_view_polygon
try:
    import pygame
except ImportError:
    pygame = None

if pygame is not None:
    from game.world.map import IsometricMap
else:
    spec=importlib.util.spec_from_file_location('_rb02_map_geometry_only',
        Path(__file__).resolve().parents[1]/'game/world/map.py')
    module=importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules,{'pygame':types.ModuleType('pygame')}):
        spec.loader.exec_module(module)
    IsometricMap=module.IsometricMap


def tile(x,y,h=0,i=0,s=0):
    return NS(x=x,y=y,height=h,index=i,subtile=s)


def attach(m,tiles,infos=None,origin=(0,0)):
    ox,oy=origin
    data=NS(rows=max(y for x,y in tiles)-oy+1,cols=max(x for x,y in tiles)-ox+1,
        tiles=tiles,normalize=lambda x,y:(x-ox,y-oy),terrain_objects={})
    atlas=NS(cell=lambda i,s:(infos or {}).get((i,s),NS(land=0)))
    m.attach_terrain(data,atlas)
    return atlas


class GeometryTests(unittest.TestCase):
    def test_ground_projection(self):
        self.assertEqual(project_ground(3,2,4,(100,200)),(130,215))

    def test_fractional_inverse(self):
        for h in (0,1,4,14):
            for x,y in ((0,0),(100,150),(-2.25,7.125),(3.99,4.01)):
                got=inverse_ground(*project_ground(x,y,h,(101.25,-230.5)),h,(101.25,-230.5))
                self.assertAlmostEqual(got[0],x);self.assertAlmostEqual(got[1],y)

    def test_original_integer_truncation(self):
        self.assertEqual(original_world_planar(0,255),(-29,14))
        self.assertEqual(original_world_planar(-255,0),(-29,-14))
        self.assertEqual(original_world_planar(128,128),(0,15))
        self.assertEqual(original_world_planar(256,0),(30,15))

    def test_shared_edge_selects_existing_tile(self):
        tiles={(0,0):tile(0,0)}
        self.assertEqual(pick_ground(tiles,(0,),*project_ground(.5,0)).cell,(0,0))

    def test_shared_edge_frontmost(self):
        tiles={(0,0):tile(0,0),(1,0):tile(1,0)}
        self.assertEqual(pick_ground(tiles,(0,),*project_ground(.5,0)).cell,(1,0))

    def test_overlapping_levels_choose_draw_order(self):
        tiles={(0,0):tile(0,0),(1,1):tile(1,1,2)}
        hit=pick_ground(tiles,(0,2),0,0)
        self.assertEqual(hit.cell,(1,1))
        self.assertEqual(hit.level,2)

    def test_void_and_nan(self):
        self.assertIsNone(pick_ground({},(0,),0,0))
        self.assertIsNone(pick_ground({},(0,),float('nan'),0))

    def test_extra_bounds(self):
        bounds=extend_art_bounds((-30,-15,30,15),
            NS(extra=b'x',extra_offset=(-10,-600),extra_size=(120,800)))
        self.assertEqual(bounds,(-40,-615,80,185))

    def test_no_extra_metadata(self):
        self.assertEqual(extend_art_bounds((-30,-15,30,15),NS(land=0)),(-30,-15,30,15))

    def test_candidate_culling_conservative_random(self):
        rng=random.Random(902)
        # Exhaustive reference over each generated small map, exact rectangle overlap.
        for _ in range(50):
            off=(rng.uniform(-200,200),rng.uniform(-200,200))
            view=(rng.randint(-250,250),rng.randint(-250,250),0,0)
            view=(*view[:2],view[0]+rng.randint(10,180),view[1]+rng.randint(10,180))
            art=(-rng.randint(30,450),-rng.randint(15,700),
                  rng.randint(30,350),rng.randint(15,500))
            levels=(0,2,8,15)
            box=candidate_box(view,24,21,levels,off,art)
            for x in range(24):
                for y in range(21):
                    h=rng.choice(levels)
                    sx,sy=project_ground(x,y,h,off)
                    if sx+art[2]>view[0] and sx+art[0]<view[2] and sy+art[3]>view[1] and sy+art[1]<view[3]:
                        self.assertTrue(box[0]<=x<=box[2] and box[1]<=y<=box[3])

    def test_ground_bounds_camera_policy(self):
        bounds=ground_bounds({(0,0):tile(0,0),(2,0):tile(2,0,3)})
        self.assertEqual(bounds,(-30,-30,90,15))
        self.assertEqual(clamp_camera((0,0),(10000,10000),(200,100),bounds),(130,80))
        self.assertEqual(clamp_camera((0,0),(-10000,-10000),(200,100),bounds),(10,35))


class AdapterTests(unittest.TestCase):
    def test_legacy_flat_grid(self):
        m=IsometricMap(40,40,None,100,200)
        self.assertEqual(m.screen_to_grid(*m.grid_to_screen(3,8)),(3,8))
        m.pan(4,-3,(800,600))
        self.assertEqual((m.offset_x,m.offset_y),(104,197))

    def test_raised_tile_inverse_for_radar(self):
        m=IsometricMap(20,20,None,101.5,99.25)
        attach(m,{(10,10):tile(10,10,8)})
        point=m.grid_to_screen(10,10)
        self.assertEqual(m.screen_to_grid(*point),(10,10))
        self.assertEqual(screen_to_map_float(m,*point),(10,10))

    def test_raw_normalized_coordinates_preserved(self):
        m=IsometricMap(1,1,None)
        attach(m,{(101,200):tile(101,200,2),(102,200):tile(102,200)},origin=(101,200))
        self.assertEqual(m.tiles[0,0].x,101)
        self.assertEqual(m.grid_to_screen(0,0),(0,70))
        self.assertEqual(m.screen_to_grid(0,70),(0,0))

    def test_large_tmp_extra_is_not_culled(self):
        m=IsometricMap(100,100,None,0,0)
        tiles={(30,30):tile(30,30,0,7)}
        attach(m,tiles,{(7,0):NS(land=0,extra=b'x',extra_offset=(0,-900),extra_size=(60,900))})
        view=NS(left=-20,top=0,right=20,bottom=50)
        self.assertIn((30,30),m._visible_cells(view,margin=0))

    def test_small_view_culls_far_tiles(self):
        m=IsometricMap(100,100,None,0,0)
        m.tiles={(x,y):tile(x,y) for x in range(100) for y in range(100)}
        m.heights=(0,)
        cells=m._visible_cells(NS(left=-100,top=-100,right=100,bottom=100),margin=0)
        self.assertIn((0,0),cells)
        self.assertNotIn((99,99),cells)
        self.assertEqual(cells,sorted(cells,key=depth_key))

    def test_reattach_resets_extent_and_cache(self):
        m=IsometricMap(1,1,None)
        attach(m,{(0,0):tile(0,0)}, {(0,0):NS(land=0,extra=b'x',extra_offset=(0,-900),extra_size=(60,900))})
        m.pan(0,0,(800,600))
        self.assertTrue(hasattr(m,'_bounds'))
        attach(m,{(0,0):tile(0,0)})
        self.assertEqual(m._art_bounds,(-30,-15,30,15))
        self.assertFalse(hasattr(m,'_bounds'))
        self.assertIsNone(m._terrain_cache)

    def test_center_and_clamp(self):
        m=IsometricMap(1,1,None)
        attach(m,{(0,0):tile(0,0,3)})
        m.center_on((0,0),(800,600))
        self.assertEqual(m.grid_to_screen(0,0),(400,300))
        before=(m.offset_x,m.offset_y)
        m.pan(float('nan'),1,(800,600))
        self.assertEqual((m.offset_x,m.offset_y),before)

    def test_camera_inputs(self):
        c=CameraController(speed=600)
        for dt in (float('nan'),float('inf'),-1,0):
            self.assertEqual(c.scroll_delta((0,300),(0,0,800,600),dt),(0,0))
        self.assertEqual(c.scroll_delta((400,300),(0,0,800,600),.1,key_vector=(float('nan'),0)),(0,0))
        self.assertEqual(c.scroll_delta((0,300),(0,0,800,600),.1),(60,0))

    def test_camera_drag_and_minimap(self):
        m=IsometricMap(30,40,None,300,200)
        c=CameraController()
        c.begin_drag((10,10));self.assertTrue(c.drag((30,5),m,(800,600)));c.end_drag()
        self.assertEqual((m.offset_x,m.offset_y),(320,195))
        poly=minimap_view_polygon(m,(0,0,800,600),NS(x=0,y=0,width=100,height=100))
        self.assertEqual(len(poly),4)

    @unittest.skipIf(pygame is None,'Pygame unavailable: real raster test not executed')
    def test_raster_extra_visible_and_fog(self):
        m=IsometricMap(100,100,None,0,0)
        atlas=attach(m,{(30,30):tile(30,30,0,7)},
            {(7,0):NS(land=0,extra=b'x',extra_offset=(0,-900),extra_size=(60,900))})
        base=pygame.Surface((60,30),pygame.SRCALPHA)
        extra=pygame.Surface((60,900),pygame.SRCALPHA);extra.fill((255,0,0,255))
        atlas.images=lambda i,s:(base,extra,(0,-900))
        surf=pygame.Surface((40,40),pygame.SRCALPHA)
        m.draw_terrain(surf)
        self.assertEqual(tuple(surf.get_at((1,1))),(255,0,0,255))
        surf.fill((0,0,0,0))
        m.draw_terrain(surf,NS(visible=set(),explored=set()))
        self.assertEqual(tuple(surf.get_at((1,1))),(0,0,0,0))


if __name__=='__main__': unittest.main()
