import unittest
from types import SimpleNamespace
from game.world.world import World

class ControlGroupTests(unittest.TestCase):
    def setUp(self):
        self.world=World(10,10,None)
        self.a=SimpleNamespace(owner='Player',health=100,selected=True,attack_target=object(),stop=lambda:None)
        self.b=SimpleNamespace(owner='Player',health=100,selected=False)
        self.enemy=SimpleNamespace(owner='Computer',health=100,selected=True)
        self.world.units=[self.a,self.b,self.enemy]

    def test_recall_excludes_enemies_and_dead_units(self):
        self.world.assign_group(1)
        self.a.selected=False
        self.b.selected=True
        self.assertTrue(self.world.recall_group(1))
        self.assertTrue(self.a.selected)
        self.assertFalse(self.b.selected)
        self.assertFalse(self.enemy.selected)
        self.a.health=0
        self.assertFalse(self.world.recall_group(1))

    def test_stop_clears_attack_target(self):
        self.world.stop_selected()
        self.assertIsNone(self.a.attack_target)

    def test_empty_group_preserves_selection(self):
        self.assertFalse(self.world.recall_group(8))
        self.assertTrue(self.a.selected)
