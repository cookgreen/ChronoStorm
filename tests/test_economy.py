import unittest
from types import SimpleNamespace
from game.world.economy import BuildSpec, House, footprint, can_place, mine

YARD = BuildSpec('YARD','building',0,1,(3,3),factory='BuildingType')
POWER = BuildSpec('POWER','building',200,2,power=100)
BARRACKS = BuildSpec('BARRACKS','building',300,2,power=-20,factory='InfantryType')
RIFLE = BuildSpec('RIFLE','infantry',100,2,prerequisites=('BARRACKS',))
REFINERY = BuildSpec('REF','building',500,2,power=-30,refinery=True)


def building(spec,x=0,y=0):
    return SimpleNamespace(build_spec=spec,grid_x=x,grid_y=y)


class EconomyTests(unittest.TestCase):
    def setUp(self):
        self.house = House('Player',1000)
        self.house.buildings.append(building(YARD))

    def test_credits_and_refund(self):
        self.assertEqual(self.house.enqueue(POWER),'')
        self.assertEqual(self.house.credits,800)
        self.assertTrue(self.house.cancel('building'))
        self.assertEqual(self.house.credits,1000)

    def test_insufficient_funds(self):
        self.house.credits=10
        self.assertEqual(self.house.enqueue(POWER),'Insufficient credits')
        self.assertEqual(self.house.credits,10)

    def test_prerequisite_and_factory(self):
        self.assertEqual(self.house.enqueue(RIFLE),'Missing factory')
        self.house.buildings.append(building(BARRACKS))
        self.assertEqual(self.house.enqueue(RIFLE),'')

    def test_power_and_speed(self):
        self.house.buildings.append(building(BARRACKS))
        self.assertFalse(self.house.powered)
        self.house.enqueue(POWER)
        self.house.update(2,lambda spec: True)
        self.assertEqual(self.house.queues['building'][0].progress,.5)
        self.house.update(2,lambda spec: True)
        self.assertEqual(self.house.ready_building(),POWER)

    def test_building_waits_for_placement(self):
        self.house.enqueue(POWER)
        self.house.update(2,lambda spec: True)
        self.assertFalse(self.house.place(lambda spec: False))
        self.assertEqual(self.house.ready_building(),POWER)
        self.assertTrue(self.house.place(lambda spec: True))
        self.assertIsNone(self.house.ready_building())

    def test_blocked_spawn_retries(self):
        self.house.buildings.extend([building(POWER),building(BARRACKS)])
        self.house.enqueue(RIFLE)
        self.house.update(2,lambda spec: False)
        self.assertEqual(self.house.queues['infantry'][0].progress,1)
        self.house.update(.1,lambda spec: True)
        self.assertFalse(self.house.queues['infantry'])

    def test_country_and_tech(self):
        spec = BuildSpec('A','building',10,1,owners=('Russians',),tech_level=4)
        self.house.country='Americans'
        self.assertEqual(self.house.eligibility(spec),'Country restriction')
        self.house.country='Russians'
        self.house.tech_level=2
        self.assertEqual(self.house.eligibility(spec),'Tech level')

    def test_footprint(self):
        self.assertEqual(footprint((1,2),(2,2)),{(1,2),(2,2),(1,3),(2,3)})

    def test_placement(self):
        args = ((3,0),POWER,lambda c:0<=c[0]<8 and 0<=c[1]<8)
        own = footprint((0,0),(3,3))
        self.assertTrue(can_place(*args,set(),set(),{},own,lambda x,y:0))
        self.assertFalse(can_place(*args,{(3,0)},set(),{},own,lambda x,y:0))
        self.assertFalse(can_place(*args,set(),{(3,0)},{},own,lambda x,y:0))
        self.assertFalse(can_place(*args,set(),set(),{(3,0):50},own,lambda x,y:0))

    def test_mining_finite(self):
        self.house.buildings.extend([building(POWER),building(REFINERY)])
        ore={(1,1):70,(20,20):500}
        mine(self.house,ore,2)
        self.assertEqual(self.house.credits,1070)
        self.assertEqual(ore,{(20,20):500})

    def test_mining_low_power(self):
        self.house.buildings.append(building(REFINERY))
        ore={(1,1):50}
        mine(self.house,ore,2)
        self.assertEqual(self.house.credits,1000)
        self.assertEqual(ore,{(1,1):50})

    def test_cancel_last_job(self):
        self.house.enqueue(POWER)
        self.house.enqueue(BARRACKS)
        self.house.cancel('building')
        self.assertEqual(self.house.credits,800)
        self.assertEqual(self.house.queues['building'][0].spec,POWER)


if __name__ == '__main__':
    unittest.main()
