import random
import unittest
from types import SimpleNamespace as NS
from game.world.pathfinding import find_path
from game.world.region_path import routed_path, region_route
from game.world.movement import GridMovement
from game.world.ai_teams import TeamCatalog, TeamDirector
from game.world.combat import combat_step, demo_weapon, Weapon, Projectile, Warhead, available_weapons
from game.world.formation import footprint_cells
from parsers.ini_parser import IniParser

CONFIG = """[TaskForces]
0=TF
[TF]
0=2,E2
6=99,BAD
[ScriptTypes]
0=SC
[SC]
0=90,1
1=91,2
50=99,0
[TeamTypes]
0=TEAM
[TEAM]
TaskForce=TF
Script=SC
Priority=5
Recruiter=yes
[AITriggerTypes]
ABC=uninterpreted,record
[AITriggerTypesEnable]
ABC=yes
[ChronoStormAI]
Teams=TEAM
[ChronoStormScriptActions]
90=move
91=wait
[ChronoStormWaypoints]
1=8,8
"""
class Unit:
    def __init__(self,x,y,owner='AI',kind='E2',size=(1,1)):
        self.owner=owner; self.kind=kind;self.health=100;self.armor='none'
        self.movement=GridMovement(x,y,2);self.movement.footprint=size
        self.weapons=[demo_weapon()];self.attack_target=None;self.chase_retry=0
        self.cooldown=0;self.fire_sequence=None;self.fire_time=0
    @property
    def grid_x(self):return self.movement.x
    @property
    def grid_y(self):return self.movement.y
    def move_to(self,goal,m,blocked):
        from game.world.formation import anchor_blocked
        return self.movement.order(goal,m.cols,m.rows,anchor_blocked(blocked,m.cols,m.rows,self.movement.footprint))
    def stop(self):self.movement.path.clear()
    def face_target(self,target):pass

class World:
    def __init__(self,units):
        self.units=units;self.buildings=[];self.allies=set();self.intelligence=None
        self.map=NS(cols=16,rows=16,contains=lambda c:0<=c[0]<16 and 0<=c[1]<16)
    def blocked_cells(self,u):return set()
    def occupied_by_others(self,u):
        return set().union(*(footprint_cells(v.movement.cell,v.movement.footprint)
                              for v in self.units if v is not u and v.health>0))

class PathTests(unittest.TestCase):
    def test_region_corridor(self):
        stats={}
        path=routed_path((1,1),(100,1),128,128,stats=stats)
        self.assertEqual(path[-1],(100,1))
        self.assertEqual(stats.get('corridor_success'),1)
    def test_disconnected(self):
        wall={(32,y) for y in range(64)}
        self.assertIsNone(region_route((1,1),(60,1),64,64,wall))
        self.assertIsNone(routed_path((1,1),(60,1),64,64,wall))
    def test_false_coarse_connectivity_fallback(self):
        # The coarse route crosses a wall inside a region. The actual gap
        # is beyond the expanded corridor, forcing full A*.
        wall={(35,y) for y in range(63)}
        stats={}
        route=routed_path((1,1),(70,1),80,80,wall,stats=stats)
        self.assertEqual(route[-1],(70,1))
        self.assertEqual(stats.get('fallback'),1)
    def test_random_reachability_and_legal_steps(self):
        rng=random.Random(809)
        for i in range(60):
            cols=40;rows=36
            blocked={(x,y) for x in range(cols) for y in range(rows) if rng.random()<.24}
            start=(1,1);goal=(38,34);blocked.discard(start);blocked.discard(goal)
            baseline=find_path(start,goal,cols,rows,blocked)
            route=routed_path(start,goal,cols,rows,blocked,span=6)
            self.assertEqual(route is None,baseline is None)
            if route is not None:
                self.assertEqual(route[-1],goal)
                a=start
                for b in route:
                    dx,dy=b[0]-a[0],b[1]-a[1]
                    self.assertEqual(max(abs(dx),abs(dy)),1)
                    self.assertNotIn(b,blocked)
                    if dx and dy:
                        self.assertNotIn((a[0]+dx,a[1]),blocked)
                        self.assertNotIn((a[0],a[1]+dy),blocked)
                    a=b
    def test_movement_integration(self):
        m=GridMovement(1,1,3)
        self.assertTrue(m.order((70,1),80,80))
        m.update(30)
        self.assertEqual(m.cell,(70,1))
    def test_bad_goal(self):
        self.assertIsNone(routed_path((0,0),(-1,0),80,80))
        self.assertEqual(routed_path((0,0),(0,0),80,80),[])
    def test_cardinal_only(self):
        route=routed_path((0,0),(35,35),80,80,diagonal=False)
        self.assertEqual(len(route),70)

class TeamTests(unittest.TestCase):
    def test_native_caps_and_raw_trigger(self):
        c=TeamCatalog(IniParser(data=CONFIG))
        self.assertEqual(c.taskforces['tf'].members,((2,'e2'),))
        self.assertEqual(c.scripts['sc'].steps,((90,1),(91,2)))
        self.assertTrue(c.triggers['abc'].enabled)
        self.assertEqual(c.triggers['abc'].raw,'uninterpreted,record')
        self.assertFalse(c.errors)
    def test_missing_references(self):
        c=TeamCatalog(IniParser(data=CONFIG.replace('TaskForce=TF','TaskForce=MISSING')))
        self.assertNotIn('team',c.teams)
        self.assertTrue(c.errors)
    def test_unknown_opcode_fail_closed(self):
        with self.assertRaises(ValueError):
            TeamDirector.from_ini(IniParser(data=CONFIG.replace('90=move','90=unknown')))
    def test_no_explicit_activation(self):
        self.assertIsNone(TeamDirector.from_ini(IniParser(data=CONFIG.replace('Teams=TEAM','Teams='))))
    def test_separate_definition_source(self):
        d=TeamDirector.from_ini(IniParser(data=CONFIG[CONFIG.index('[ChronoStormAI]'):]),IniParser(data=CONFIG))
        self.assertEqual(d.definitions[0].id,'team')
    def test_recruitment_owner_and_unique_destinations(self):
        d=TeamDirector.from_ini(IniParser(data=CONFIG))
        a,b,c=Unit(1,1),Unit(2,1),Unit(3,1,'Enemy')
        w=World([a,b,c]);h=NS(name='AI')
        self.assertEqual(d.update(1,w,h),{id(a),id(b)})
        t=d.active['team']
        self.assertEqual(len(set(t.destinations.values())),2)
        for i in range(30):
            for u in (a,b):u.movement.update(1)
            d.update(1,w,h)
        self.assertIn('team',d.finished)
        self.assertFalse(d.active)
    def test_footprint_destinations_do_not_overlap(self):
        d=TeamDirector.from_ini(IniParser(data=CONFIG))
        a,b=Unit(1,1,size=(2,2)),Unit(4,1,size=(2,2))
        d.update(1,World([a,b]),NS(name='AI'))
        dest=d.active['team'].destinations
        self.assertFalse(footprint_cells(dest[id(a)],(2,2))&footprint_cells(dest[id(b)],(2,2)))
    def test_casualty_cleanup(self):
        d=TeamDirector.from_ini(IniParser(data=CONFIG))
        a,b=Unit(1,1),Unit(2,1)
        w=World([a,b]);h=NS(name='AI')
        d.update(1,w,h);a.health=b.health=0
        self.assertEqual(d.update(1,w,h),set())
        self.assertIn('team',d.finished)
    def test_partial_team_not_recruited(self):
        d=TeamDirector.from_ini(IniParser(data=CONFIG))
        self.assertFalse(d.update(1,World([Unit(1,1)]),NS(name='AI')))
    def test_harvester_excluded(self):
        d=TeamDirector.from_ini(IniParser(data=CONFIG.replace('2,E2','2,HARVESTER')))
        self.assertFalse(d.update(1,World([Unit(1,1,kind='HARVESTER'),Unit(2,1,kind='HARVESTER')]),NS(name='AI')))

class CombatTests(unittest.TestCase):
    def test_nonfinite_time(self):
        a,b=Unit(1,1),Unit(2,1,'Enemy')
        self.assertEqual(combat_step([a,b],float('nan')),[])
        self.assertEqual(combat_step([a,b],-1),[])
        self.assertEqual((a.health,b.health),(100,100))
    def test_air_flag(self):
        a,b=Unit(1,1),Unit(2,1,'Enemy');b.is_airborne=True
        aa=Weapon('AA',10,5,1,Warhead('H'),Projectile('P',ground=False,air=True))
        a.weapons.append(aa)
        self.assertEqual(available_weapons(a,b),[aa])
        self.assertEqual(available_weapons(a,Unit(3,1)),[a.weapons[0]])
    def test_mutual_simultaneous(self):
        a,b=Unit(1,1),Unit(2,1,'Enemy')
        a.health=b.health=12
        self.assertEqual(len(combat_step([a,b],.1)),2)
        self.assertEqual((a.health,b.health),(0,0))
    def test_target_identity(self):
        a,b,c=Unit(1,1),Unit(2,1,'Enemy'),Unit(3,1,'Enemy')
        a.attack_target=c
        combat_step([a,b],.1)
        self.assertIsNone(a.attack_target)
        self.assertEqual(c.health,100)


class IntegrationTests(unittest.TestCase):
    def economy(self,config):
        from game.world.economy import House
        h=House('Soviet',1000)
        a,b=Unit(1,1,'Soviet'),Unit(2,1,'Soviet')
        w=World([a,b])
        e=NS(world=w,house=lambda *args:h,registry=NS(rules=IniParser(data=config)),
             sync=lambda:None,specs={},ore={})
        return e,h,a,b
    def test_stock_ai_opt_in_and_update(self):
        from game.world.stock_scenario import StockAI
        e,h,a,b=self.economy(CONFIG)
        ai=StockAI(e,'Soviet')
        ai.update(1)
        self.assertEqual(len(ai.team_director.active['team'].members),2)
        self.assertTrue(a.movement.path)
        self.assertEqual(h.credits,1000)
    def test_stock_ai_default_unchanged(self):
        from game.world.stock_scenario import StockAI
        e,h,a,b=self.economy(CONFIG.replace('Teams=TEAM','Teams='))
        ai=StockAI(e,'Soviet')
        self.assertIsNone(ai.team_director)
        ai.update(1)
    def test_invalid_waypoint_fails_team(self):
        d=TeamDirector.from_ini(IniParser(data=CONFIG.replace('1=8,8','1=99,99')))
        d.update(1,World([Unit(1,1),Unit(2,1)]),NS(name='AI'))
        self.assertEqual(d.failed['team'],'invalid waypoint')
        self.assertFalse(d.active)
    def test_script_attack_requires_visible_enemy(self):
        d=TeamDirector.from_ini(IniParser(data=CONFIG.replace('90=move','90=attack')))
        a,b,c=Unit(1,1),Unit(2,1),Unit(3,1,'Enemy')
        w=World([a,b,c]);w.intelligence=NS(sees=lambda owner,v:False)
        d.update(.5,w,NS(name='AI'))
        self.assertIsNone(a.attack_target)
        w.intelligence.sees=lambda owner,v:True
        d.update(.5,w,NS(name='AI'))
        self.assertIs(a.attack_target,c)

if __name__=='__main__':unittest.main()

