import unittest
from types import SimpleNamespace as NS
from game.world.economy import House, BuildSpec, mine
from game.world.production import ProductionPolicy
from game.world.transport import Transport
from game.world.movement import GridMovement
from game.world.formation import anchor_blocked
from game.world.match_session import MatchSession

YARD=BuildSpec('YARD','building',0,1,factory='BuildingType')
REF=BuildSpec('REF','building',500,2,foundation=(2,2),refinery=True)
POWER=BuildSpec('POWER','building',100,2,power=100)
FACTORY=BuildSpec('FACTORY','building',500,2,factory='UnitType')
VEHICLE=BuildSpec('T','vehicle',120,4)
def building(spec,health=100,constructing=False,x=5,y=5):
    return NS(build_spec=spec,health=health,is_constructing=constructing,grid_x=x,grid_y=y)

class HardeningTests(unittest.TestCase):
    def test_inactive_refinery_cannot_mine(self):
        h=House('Player',0,buildings=[building(REF,0),building(REF,constructing=True)])
        ore={(5,4):100}
        mine(h,ore,2)
        self.assertEqual((h.credits,ore),(0,{(5,4):100}))
    def test_legacy_mine_nonfinite_dt(self):
        h=House('Player',0,buildings=[building(REF)])
        ore={(5,4):100}
        for dt in (float('inf'),float('nan'),-1):
            mine(h,ore,dt)
        self.assertEqual((h.credits,h.mining_time,ore),(0,0,{(5,4):100}))
    def test_legacy_mine_long_idle(self):
        h=House('Player',0,buildings=[building(REF)])
        ore={(100,100):100}
        mine(h,ore,10**9)
        self.assertEqual((h.credits,ore),(0,{(100,100):100}))
    def test_legacy_mine_resources_finite(self):
        h=House('Player',0,buildings=[building(REF)])
        ore={(5,4):125}
        mine(h,ore,10**9)
        self.assertEqual((h.credits,ore),(125,{}))
    def test_invalid_dt_no_job_advance(self):
        for policy in (None,ProductionPolicy()):
            h=House('Player',1000,buildings=[building(YARD)],production_policy=policy)
            self.assertEqual(h.enqueue(POWER),'')
            for dt in (float('inf'),float('nan'),-1):h.update(dt,lambda s:True)
            self.assertEqual(h.queues['building'][0].progress,0)

class Map:
    cols=rows=20
    def contains(self,c):return all(0<=n<20 for n in c)
    def can_reach_static(self,*args):return True

class Harvester:
    def __init__(self):
        self.kind='HARVESTER';self.health=100;self.owner='Player'
        self.cargo=0;self.goal=None;self.wait_time=0.;self.transport_retry=0.
        self.movement=GridMovement(1,1)
    def move_to(self,goal,m,blocked):
        accepted=self.movement.order(goal,m.cols,m.rows,anchor_blocked(blocked,m.cols,m.rows,self.movement.footprint))
        if accepted:self.goal=goal
        return accepted
    def stop(self):
        self.movement.path.clear();self.goal=None

class CrossSystemTests(unittest.TestCase):
    def test_ore_income_restarts_stalled_production(self):
        # Real transport, movement, pathfinder, House and production modules;
        # deliberately synthetic world/map adapter; no renderer or retail assets.
        h=House('Player',0,buildings=[building(REF),building(FACTORY)],
                production_policy=ProductionPolicy())
        u=Harvester()
        world=NS(units=[u],map=Map(),blocked_cells=lambda unit:{(5,5),(5,6),(6,5),(6,6)},
                 occupied_by_others=lambda unit:set())
        e=NS(world=world,ore={(2,2):125},house=lambda owner:h)
        t=Transport(e)
        self.assertEqual(h.enqueue(VEHICLE),'')
        h.update(1,lambda s:False)
        self.assertEqual(h.queues['vehicle'][0].status,'funds')
        completed=[]
        def complete(spec):
            completed.append(spec.id);return True
        for _ in range(600):
            t.update(.1);u.movement.update(.1);h.update(.1,complete)
        self.assertEqual(completed,['T'])
        self.assertFalse(h.queues['vehicle'])
        self.assertEqual((h.credits,u.cargo,e.ore),(5,0,{}))

if __name__=='__main__':unittest.main()
