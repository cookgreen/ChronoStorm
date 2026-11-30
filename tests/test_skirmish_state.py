import copy
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from game.world.skirmish import SkirmishAI, scenario_specs
from game.world.base_controller import BaseController
from game.world.skirmish_state import MatchSettings, snapshot, save, load, restore
from test_skirmish import WorldFixture, Factory, Actor


def make_match(settings):
    world = WorldFixture()
    world.casualties = world.destroyed_buildings = 0
    specs = scenario_specs()
    class TestFactory(Factory):
        def create(self,*args):
            b = super().create(*args)
            b.max_health = b.health
            return b
    factory = TestFactory(specs)
    def unit(identifier,x,y):
        u = Actor('',x,y)
        u.max_health = 100
        u.movement.direction = (0,0)
        u.goal = None
        u.wait_time = 0
        u.facing = 0
        u.selected = False
        return u
    for name,xy in [('Player',(2,2)),('Computer',(13,13))]:
        world.add_building(factory.create('YARD',*xy,name))
    economy = BaseController(world,specs,factory,unit,credits=settings.credits)
    economy.house('Computer').credits = settings.credits
    economy.ore = {(1,7):settings.ore_per_cell} if settings.ore_per_cell else {}
    return world,economy


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.settings = MatchSettings(4000,3,200)
        self.world,self.economy = make_match(self.settings)
        self.ai = SkirmishAI(self.economy,'Computer',3)
        u = self.economy.create_unit('RIFLE',5,5)
        u.owner = 'Player'
        u.health = 81
        u.movement.path = [(6,5),(7,5)]
        u.movement.x = 5.25
        u.goal = (7,5)
        u.attack_target = self.world.buildings[1]
        u.selected = True
        self.world.add_unit(u)
        self.economy.enqueue('POWER')
        self.economy.update(1)
        self.ai.elapsed = .25
        self.ai.raid_started = True
        self.data = json.loads(json.dumps(snapshot(self.world,self.economy,self.ai,self.settings)))

    def test_settings_bounds(self):
        for args in [(499,5,400),(2500,13,400),(2500,5,-1),(True,5,400)]:
            with self.assertRaises(ValueError):
                MatchSettings(*args)

    def test_round_trip(self):
        w,e,a,s = restore(self.data,make_match,SkirmishAI)
        self.assertEqual(s,self.settings)
        self.assertEqual(w.units[0].movement.x,5.25)
        self.assertIs(w.units[0].attack_target,w.buildings[1])
        self.assertEqual(e.player.credits,3700)
        self.assertEqual(e.player.queues['building'][0].elapsed,1)
        self.assertEqual(json.loads(json.dumps(snapshot(w,e,a,s))),self.data)

    def test_file_and_version(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'checkpoint.json'
            save(path,self.data)
            self.assertEqual(load(path),self.data)
            self.assertEqual(list(Path(d).iterdir()),[path])
            save(path,{'version':99})
            with self.assertRaises(ValueError):
                load(path)

    def test_bad_movement(self):
        for key,value in [('pos',[5.25,5.5]),('path',[[8,5]]),('target',99)]:
            data = copy.deepcopy(self.data)
            data['units'][0][key] = value
            with self.assertRaises(ValueError):
                restore(data,make_match,SkirmishAI)

    def test_bad_credits(self):
        self.data['houses']['player']['credits'] = -1
        with self.assertRaises(ValueError):
            restore(self.data,make_match,SkirmishAI)

    def test_overlap(self):
        self.data['units'].append(copy.deepcopy(self.data['units'][0]))
        with self.assertRaises(ValueError):
            restore(self.data,make_match,SkirmishAI)

    def test_size_limit(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'big.json'
            path.write_bytes(b' '*2_000_001)
            with self.assertRaises(ValueError):
                load(path)


if __name__ == '__main__':
    unittest.main()
