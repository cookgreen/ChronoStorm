import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock
import pygame
from game.entities.unit import Unit
from game.entities.building import Building
from game.world.world import World
from game.world.map import IsometricMap
from game.world.formation import footprint_cells
from game.ui.ui_manager import UIManager
from game.entities.sprite_geometry import body_pixel_at

class InteractionTests(unittest.TestCase):
    def setUp(self):
        self.map=IsometricMap(12,12,None,200,100)
        self.image=pygame.Surface((80,80),pygame.SRCALPHA)
        self.image.fill((220,50,30,255),(30,30,20,20))
        self.image.set_at((20,40),(0,0,0,112))
    def test_unit_body_pixel_not_shadow_or_padding(self):
        u=Unit(NS(frames=[self.image]),5,5)
        r=u.sprite_rect(self.map)
        for pt, expected in (((35,35),True),((20,40),False),((0,0),False)):
            self.assertEqual(u.hit_test((r.x+pt[0],r.y+pt[1]),self.map),expected)
    def test_colorkey(self):
        im=pygame.Surface((4,4))
        im.fill((255,0,255));im.set_colorkey((255,0,255))
        self.assertFalse(body_pixel_at(im,im.get_rect(),(1,1)))
        im.set_at((1,1),(0,255,0))
        self.assertTrue(body_pixel_at(im,im.get_rect(),(1,1)))
    def test_building_shadow_outside_foundation(self):
        b=Building(NS(frames=[self.image]),5,5,1,1)
        r=b.image_rect(self.map)
        self.assertFalse(b.hit_test((r.x+20,r.y+40),self.map))
        self.assertTrue(b.hit_test(self.map.grid_to_screen(5,5),self.map))
    def test_vehicle_heading_on_last_segment(self):
        u=Unit(NS(frames=[self.image],image=Mock(return_value=self.image)),5,5,speed=2)
        u.movement.turn_rate=360
        u.movement.order((5,6),12,12)
        u.update(2,self.map)
        self.assertEqual(u.movement.cell,(5,6))
        self.assertFalse(u.movement.path)
        self.assertEqual(u.hull_heading,12)
        self.assertEqual(u.turret_heading,12)
    def test_vehicle_heading_while_turning(self):
        u=Unit(NS(frames=[self.image],image=Mock(return_value=self.image)),5,5,speed=2)
        u.movement.turn_rate=90
        u.movement.order((5,6),12,12)
        u.update(.5,self.map)
        self.assertEqual(u.movement.cell,(5,5))
        self.assertEqual(u.movement.heading,45)
        self.assertEqual(u.hull_heading,8)
    def test_bib_precedes_units_even_at_later_depth(self):
        w=World(12,12,None)
        w.debug_markers=False
        order=[]
        b=Building(NS(frames=[self.image]),5,5)
        b.bib_image=self.image
        b.draw_bib=lambda *a:order.append('bib')
        b.draw_body=lambda *a:order.append('body')
        u=Unit(NS(frames=[self.image]),3,3)
        u.draw=lambda *a:order.append('unit')
        w.units=[u];w.buildings=[b]
        w.draw(pygame.Surface((400,300)))
        self.assertEqual(order,['bib','unit','body'])
    def test_multi_cell_goal_reserves_full_footprint(self):
        w=World(12,12,None)
        a=Unit(NS(frames=[self.image]),0,0);a.selected=True
        b=Unit(NS(frames=[self.image]),8,8);b.movement.footprint=(2,2);b.goal=(4,4)
        w.units=[a,b]
        self.assertTrue(w.move_selected(w.map.grid_to_screen(5,5)))
        self.assertNotIn(a.goal,footprint_cells(b.goal,b.movement.footprint))
    def test_cancel_pointer_recursive(self):
        child=NS(is_pressed=True,is_hovered=True,children=[])
        parent=NS(children=[child])
        manager=UIManager.__new__(UIManager);manager.root_widgets=[parent]
        manager.cancel_pointer()
        self.assertFalse(child.is_pressed);self.assertFalse(child.is_hovered)
    def test_player_initial_path_avoids_occupied_cells(self):
        w=World(12,12,None)
        a=Unit(NS(frames=[self.image]),2,2);a.selected=True
        b=Unit(NS(frames=[self.image]),3,2)
        w.units=[a,b]
        self.assertTrue(w.move_selected(w.map.grid_to_screen(5,2)))
        self.assertTrue(a.movement.path)
        self.assertNotIn(b.movement.cell,a.movement.path)
        self.assertEqual(a.goal,(5,2))
