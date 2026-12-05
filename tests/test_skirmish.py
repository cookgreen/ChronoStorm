import unittest
from types import SimpleNamespace
from game.world.skirmish import scenario_specs, match_result, SkirmishAI
from game.world.economy import footprint
from game.world.base_controller import BaseController
from game.world.combat import combat_step, demo_weapon, target_distance


class Actor:
    def __init__(self,owner,x,y):
        self.owner=owner
        self.grid_x,self.grid_y=x,y
        self.health=100
        self.armor='none'
        self.weapons=[demo_weapon()]
        self.movement=SimpleNamespace(cell=(x,y),x=x,y=y,path=[])
        self.attack_target=None
        self.cooldown=0
        self.fire_sequence=None
        self.chase_retry=0

    def stop(self):
        self.movement.path.clear()

    def face_target(self,target):
        pass


class Factory:
    def __init__(self,specs):
        self.specs=specs

    def create(self,identifier,x,y,owner):
        spec=self.specs[identifier.casefold()]
        return SimpleNamespace(owner=owner,grid_x=x,grid_y=y,health=500,
            armor='wood',width_tiles=spec.foundation[0],height_tiles=spec.foundation[1],build_spec=spec)


class WorldFixture:
    def __init__(self):
        self.player_owner='Player'
        self.allies=set()
        self.units=[]
        self.buildings=[]
        self.map=SimpleNamespace(contains=lambda c:0<=c[0]<18 and 0<=c[1]<18,height_at=lambda x,y:0)

    def add_building(self,b):
        self.buildings.append(b)

    def add_unit(self,u):
        self.units.append(u)

    def blocked_cells(self, unit=None):
        return set().union(*(footprint((b.grid_x,b.grid_y),b.build_spec.foundation) for b in self.buildings))


class SkirmishTests(unittest.TestCase):
    def setUp(self):
        self.world=WorldFixture()
        specs=scenario_specs()
        factory=Factory(specs)
        self.world.add_building(factory.create('YARD',2,2,'Player'))
        self.world.add_building(factory.create('YARD',13,13,'Computer'))
        self.economy=BaseController(self.world,specs,factory,lambda i,x,y:Actor('',x,y),credits=2500)
        self.ai=SkirmishAI(self.economy,'Computer',attack_size=2)
        self.ai.house.credits=2500

    def test_outcomes(self):
        self.assertEqual(match_result(self.world,'Player','Computer'),'playing')
        self.world.buildings[1].health=0
        self.assertEqual(match_result(self.world,'Player','Computer'),'victory')
        self.world.buildings[0].health=0
        self.assertEqual(match_result(self.world,'Player','Computer'),'draw')
        self.world.buildings[1].health=1
        self.assertEqual(match_result(self.world,'Player','Computer'),'defeat')

    def test_ai_pays_for_construction(self):
        self.ai.update(1)
        self.assertEqual(self.ai.house.credits,2200)
        self.assertEqual(self.economy.player.credits,2500)
        self.assertEqual(self.ai.house.queues['building'][0].spec.id,'POWER')

    def test_ai_builds_and_produces(self):
        for _ in range(22):
            self.economy.update(1)
            self.ai.update(1)
        ids={b.build_spec.id for b in self.ai.house.buildings}
        self.assertTrue({'YARD','POWER','BARRACKS','REFINERY'}<=ids)
        units=[u for u in self.world.units if u.owner=='Computer']
        self.assertGreaterEqual(len(units),2)
        self.assertTrue(self.ai.raid_started)
        self.assertTrue(all(u.attack_target is not None for u in units[:2]))
        self.assertEqual(len({u.movement.cell for u in units}),len(units))
        self.assertTrue(all(u.movement.cell not in self.world.blocked_cells() for u in units))

    def test_defend_base_before_raid(self):
        guard=Actor('Computer',12,12)
        intruder=Actor('Player',12,11)
        self.world.units.extend([guard,intruder])
        self.ai.update(1)
        self.assertFalse(self.ai.raid_started)
        self.assertIs(guard.attack_target,intruder)

    def test_building_range(self):
        b=self.world.buildings[1]
        self.assertEqual(target_distance(16,15,b),1)
        self.assertEqual(target_distance(14,14,b),0)

    def test_building_damage_and_death(self):
        b=self.world.buildings[1]
        b.health=12
        a=Actor('Player',16,15)
        a.attack_target=b
        self.assertEqual(len(combat_step([a],.05,buildings=[b])),1)
        self.assertEqual(b.health,0)
        self.assertEqual(match_result(self.world,'Player','Computer'),'victory')
        self.assertFalse(combat_step([a],1,buildings=[b]))
        self.assertIsNone(a.attack_target)

    def test_destroyed_factory_loses_production(self):
        self.ai.update(1)
        self.world.buildings.pop()
        self.economy.update(10)
        self.assertEqual(self.ai.house.queues['building'][0].progress,0)
        self.assertFalse(self.ai.house.has_factory('building'))

    def test_allied_building_not_attacked(self):
        a=Actor('Player',16,15)
        b=self.world.buildings[1]
        self.assertFalse(combat_step([a],1,{('player','computer')},[b]))
        self.assertEqual(b.health,500)


if __name__=='__main__':
    unittest.main()
