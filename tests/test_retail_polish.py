import unittest
from types import SimpleNamespace
from unittest.mock import patch
import pygame

from engine.camera import CameraController
from game.entities.animation import AnimationTrack
from game.entities.building import Building
from game.entities.building_factory import BuildingFactory
from game.entities.unit_factory import UnitFactory
from game.entities.voxel_sprite import VoxelSprite, lit_rgb
from game.world.base_controller import BaseController
from game.world.economy import BuildSpec
from game.world.stock_art import StockArt, map_art_palettes
from game.world.world import World
from game.entities.unit import Unit
from parsers.ini_parser import IniParser


class RetailPolishTests(unittest.TestCase):
    def test_camera_screen_edge_and_sidebar_interior(self):
        cam=CameraController(speed=600,edge_margin=20)
        viewport=(0,0,800,600)
        opts=dict(screen_size=(968,600),ui_hovered=True)
        self.assertEqual(cam.scroll_delta((967,300),viewport,.1,**opts),(-60,0))
        self.assertEqual(cam.scroll_delta((865,300),viewport,.1,**opts),(0,0))
        self.assertEqual(cam.scroll_delta((967,300),viewport,.1,pointer_pressed=True,**opts),(0,0))
        self.assertEqual(cam.scroll_delta((0,300),viewport,.1,focused=False),(0,0))

    def test_palette_categories(self):
        rules=IniParser(data='[TIB01]\nTiberium=yes')
        registry=SimpleNamespace(rules=rules,art=IniParser(data=''))
        assets=SimpleNamespace(get_file=lambda n:b'fixture')
        stock=StockArt(assets,registry,[(1,2,3)],'urb',
                       terrain_palette=[(4,5,6)],ore_palette=[(7,8,9)])
        with patch('game.world.stock_art.ShpParser',return_value=SimpleNamespace(frames=[object()],rle_tail_pixels=0)) as parse:
            stock.sprite('TREE16')
            stock.sprite('BRIDGE1')
            stock.sprite('GEM01')
        self.assertEqual([c.args[1] for c in parse.call_args_list],
                         [[(4,5,6)],[(4,5,6)],[(7,8,9)]])
        iso=[(0,0,0)]*256
        assets=SimpleNamespace(get_file=lambda name:bytes([10]*768) if name=='urban.pal' else None)
        self.assertEqual(map_art_palettes(assets,'urb',iso),(iso,[(40,40,40)]*256))

    def test_voxel_uses_theater_palette_and_bright_ambient(self):
        model=SimpleNamespace(palette=[(2,2,2)]*256,limbs=[SimpleNamespace(voxels=[1])])
        pal=[(100,120,140)]*256
        with patch('game.entities.unit_factory.Vxl',return_value=model):
            self.assertEqual(UnitFactory._voxel_palette(b'vxl',None,pal),pal)
        self.assertEqual(lit_rgb((100,120,140),-1),(76,91,106))
        self.assertEqual(lit_rgb((100,120,140),1),(100,120,140))

    def test_voxel_shadow_has_transparent_dark_pixels(self):
        from test_expanded import fixture
        v,h=fixture()
        sprite=VoxelSprite(v,h,[(160,140,120)]*256)
        image=sprite.image(0,0,0)
        self.assertEqual(sprite.lighting.raster,'ordered')
        self.assertEqual(sprite.ordered_fallbacks,0)
        self.assertIs(image,sprite.image(0,0,0))
        pixels=[image.get_at((x,y)) for y in range(image.get_height()) for x in range(image.get_width())]
        self.assertTrue(any(p.a==128 and p.r==p.g==p.b==0 for p in pixels))
        self.assertTrue(any(p.a==255 and p.r>100 for p in pixels))
        body=sprite.image(0,0,0,shadow_enabled=False)
        self.assertFalse(any(0<body.get_at((x,y)).a<255 for y in range(body.get_height()) for x in range(body.get_width())))
        self.assertEqual(pygame.mask.from_surface(image,128).count(),pygame.mask.from_surface(body,128).count())

    def test_building_idle_production_and_damaged_exclusive(self):
        idle=AnimationTrack(('idle',),role='idle',
                            damaged=AnimationTrack(('broken idle',),role='idle'))
        prod=AnimationTrack(('moving',),role='production')
        b=Building(SimpleNamespace(frames=['intact','damaged']),0,0,
                   animation_layers=(idle,prod))
        b.simple_damage=True
        self.assertIs(b.animation_track(0),idle)
        self.assertIsNone(b.animation_track(1))
        self.assertEqual(b.current_image(),'intact')
        b.producing=True
        self.assertIsNone(b.animation_track(0))
        self.assertIs(b.animation_track(1),prod)
        b.producing=False
        b.health=100
        self.assertIs(b.animation_track(0),idle.damaged)
        self.assertEqual(b.current_image(),'damaged')

    def test_art_loop_end_exclusive_and_action_track_not_idle(self):
        rules=IniParser(data='[General]\nBuildupTime=.1')
        art=IniParser(data='[YARD]\nIdleAnim=IDLE\nProductionAnim=PROD\nSpecialAnim=FIRE\n[IDLE]\nLoopStart=0\nLoopEnd=1\nLoopCount=-1\nRate=200\n[PROD]\nLoopStart=0\nLoopEnd=2\nLoopCount=-1\nRate=200')
        factory=BuildingFactory(SimpleNamespace(rules=rules,art=art),None,[],{})
        factory._load_sprite=lambda *args:SimpleNamespace(frames=[0,1,2])
        tracks=factory._load_active_animations('YARD',art.section('YARD'),[],'Soviet')
        self.assertEqual([t.role for t in tracks],['idle','production'])
        self.assertEqual(tracks[0].frame_index(1.0),0)
        self.assertEqual(tracks[1].frame_index(.21),1)
        self.assertEqual(tracks[1].frame_index(.41),0)
        self.assertLessEqual(factory.buildup_duration,2.0)

    def test_refinery_retries_after_completion_and_blockage(self):
        world=World(12,12,None)
        world.player_owner='Soviet'
        b=Building(None,4,4,2,2)
        b.owner='Soviet'
        b.build_spec=BuildSpec('NAREFN','building',100,1,(2,2),refinery=True)
        b.is_constructing=True
        world.add_building(b)
        shp=SimpleNamespace(frames=[object()])
        def create_unit(identifier,x,y):
            u=Unit(shp,x,y)
            u.kind='HARVESTER'
            u.movement.footprint=(2,2)
            return u
        state=BaseController(world,{},None,create_unit)
        state.pending_harvesters[id(b)]=(state.player,b)
        state.update_refinery_harvesters(1)
        self.assertFalse(world.units)
        b.is_constructing=False
        world.map.terrain_blocked={(x,y) for x in range(12) for y in range(12)}
        state.update_refinery_harvesters(1)
        self.assertFalse(world.units)
        self.assertIn(id(b),state.pending_harvesters)
        world.map.terrain_blocked.clear()
        state.update_refinery_harvesters(1)
        self.assertEqual(len(world.units),1)
        self.assertFalse(state.pending_harvesters)
        state.update_refinery_harvesters(1)
        self.assertEqual(len(world.units),1)


if __name__=='__main__': unittest.main()
