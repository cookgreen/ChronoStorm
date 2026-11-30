import unittest
from types import SimpleNamespace
from unittest.mock import Mock
import pygame
from engine.radar import RadarRenderer
from game.world.base_controller import BaseController
from game.world.economy import BuildSpec
from game.world.world import World
from game.entities.building import Building

class BaseManagementTests(unittest.TestCase):
    def setUp(self):
        self.world = World(12,12,None)
        self.world.player_owner = 'Soviet'
        self.spec = BuildSpec('FACTORY','building',1000,1,(1,1),factory='UnitType')
        self.building = Building(None,3,3,1,1)
        self.building.owner = 'Soviet'
        self.building.build_spec = self.spec
        self.world.add_building(self.building)
        self.state = BaseController(self.world,{},None,None,credits=1000)

    def test_sale_refunds_once_and_removes_footprint(self):
        self.assertTrue(self.state.sell(self.building))
        self.assertEqual(self.state.player.credits,1500)
        self.assertNotIn((3,3),self.world.blocked_cells())
        self.assertFalse(self.state.sell(self.building))
        self.assertEqual(self.state.player.credits,1500)

    def test_enemy_cannot_be_sold_or_repaired(self):
        self.building.owner = 'Allied'
        self.building.health = 100
        self.assertFalse(self.state.sell(self.building))
        self.assertFalse(self.state.toggle_repair(self.building))

    def test_repair_uses_credits_and_stops_when_full(self):
        self.building.health = 360
        self.assertTrue(self.state.toggle_repair(self.building))
        self.state.update_repairs(.5)
        self.assertEqual(self.building.health,360)
        self.state.update_repairs(.5)
        self.assertEqual(self.building.health,400)
        self.assertEqual(self.state.player.credits,980)
        self.assertFalse(self.state.repairs)

    def test_repair_with_insufficient_credits(self):
        self.building.health = 200
        self.state.player.credits = 1
        self.state.toggle_repair(self.building)
        self.state.update_repairs(1)
        self.assertEqual(self.building.health,202)
        self.assertEqual(self.state.player.credits,0)
        self.state.update_repairs(1)
        self.assertEqual(self.building.health,202)

    def test_rally_rejects_blocked_or_outside_cells(self):
        self.assertFalse(self.state.set_rally(self.building,(3,3)))
        self.assertFalse(self.state.set_rally(self.building,(-1,0)))
        self.assertTrue(self.state.set_rally(self.building,(5,5)))
        self.assertEqual(self.state.rally_points[id(self.building)][1],(5,5))
        self.state.sell(self.building)
        self.assertFalse(self.state.rally_points)

    def test_construction_not_operational(self):
        self.building.is_constructing = True
        self.building.health = 100
        self.assertFalse(self.state.sell(self.building))
        self.assertFalse(self.state.toggle_repair(self.building))
        self.assertFalse(self.state.set_rally(self.building,(5,5)))

class RadarTests(unittest.TestCase):
    def test_cache_and_fog_revision(self):
        world = World(10,10,None)
        world.visibility = SimpleNamespace(version=1, explored={(1,1)}, visible={(1,1)})
        radar = RadarRenderer()
        first = radar.terrain((100,100),world)
        self.assertIs(first,radar.terrain((100,100),world))
        world.visibility.visible.clear()
        world.visibility.version += 1
        second = radar.terrain((100,100),world)
        self.assertIsNot(first,second)
        self.assertNotEqual(first.get_at((10,10)),second.get_at((10,10)))

    def test_unversioned_adapter_and_faction(self):
        world = World(10,10,None)
        world.visibility = SimpleNamespace(explored={(1,1)},visible={(1,1)})
        radar = RadarRenderer()
        first = radar.terrain((100,100),world)
        world.visibility.visible.clear()
        second = radar.terrain((100,100),world)
        self.assertIsNot(first,second)
        world.player_owner='Allied'
        self.assertNotEqual(second.get_at((0,0)),radar.terrain((100,100),world).get_at((0,0)))
