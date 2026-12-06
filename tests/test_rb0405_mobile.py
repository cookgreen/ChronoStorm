import unittest
from types import SimpleNamespace as NS
from game.entities.mobile_art import *
from game.entities.type_registry import TypeRegistry
from game.world.movement import GridMovement
from game.world.transport import Transport, dock_anchors, HarvesterRules
from parsers.ini_parser import IniParser

class MobileTests(unittest.TestCase):
    def test_facing_roundtrip(self):
        for x in range(256):
            self.assertEqual(facing16_to_map(map_to_facing16(x)),x)
        self.assertEqual(facing16_to_map(65535),0)
        self.assertEqual(facing16_to_map(128),1)
        with self.assertRaises(ValueError): map_to_facing16(256)
    def test_facing_all_values(self):
        for x in range(65536):
            self.assertEqual(facing16_to_map(x),(((x>>7)+1)>>1)&255)
    def test_placement_fields(self):
        self.assertEqual(placement_orientation('Infantry',('A','E',256,8,9,3,128,'Guard')),(3,128))
        self.assertEqual(placement_orientation('Units',('A','T',256,8,9,0,192,'Guard')),(None,192))
        self.assertEqual(placement_orientation('Infantry',('A','E',256,8,9,3,256)),(3,None))
    def test_all_sequences(self):
        self.assertEqual(len(SEQUENCE_NAMES),38)
        records=sequence_records({n.casefold():'0,1,1,NE' for n in SEQUENCE_NAMES})
        self.assertEqual(len(records),38)
        self.assertEqual(records[0].direction,'NE')
        self.assertIsNotNone(resolve_sequence(records,'Prone',8))
        self.assertIsNone(resolve_sequence(records,'Prone',7))
    def test_invalid_sequence(self):
        self.assertEqual(sequence_records({'ready':'0,0,1','walk':'1,2,3,invalid'}),())
    def test_states(self):
        self.assertEqual(infantry_state(True,False,True),'Crawl')
        self.assertEqual(infantry_state(False,True,True),'FireProne')
        self.assertEqual(infantry_state(False,False,True),'Prone')
        self.assertEqual(infantry_state(False,True),'FireUp')
    def test_vehicle_frame(self):
        art=VehicleArt(8,1,0,3,8)
        self.assertEqual(art.frame(7,0,False,32),7)
        self.assertEqual(art.frame(7,.2,True,32),31)
        self.assertIsNone(art.frame(7,.2,True,31))
        self.assertIsNone(VehicleArt().frame(0,0,True,100))
    def test_registry(self):
        reg=TypeRegistry(IniParser(data='[InfantryTypes]\n0=E\n[VehicleTypes]\n0=H\n[E]\nStrength=100\n[H]\nHarvester=yes\nLocomotor={abc}'),IniParser(data='[E]\nSequence=SEQ\n[SEQ]\nReady=0,1,1,N\nProne=8,1,1,N\n[H]\nFacings=8\nStandingFrames=1'))
        self.assertEqual(len(reg.get('E').mobile_art.sequences),2)
        self.assertTrue(reg.get('H').mobile_art.harvester)
        self.assertEqual(reg.get('H').mobile_art.locomotor,'{abc}')
        self.assertEqual(reg.get('H').mobile_art.vehicle_art.facings,8)
    def test_movement_invalid_dt(self):
        m=GridMovement(0,0)
        self.assertTrue(m.order((2,0),3,3))
        m.update(float('inf'));m.update(float('nan'))
        self.assertEqual(m.cell,(0,0))
        m.update(1)
        self.assertEqual(m.cell,(2,0))
        with self.assertRaises(ValueError): GridMovement(0,0,float('nan'))
    def test_movement_reorder(self):
        m=GridMovement(0,0)
        m.x=.2
        self.assertFalse(m.order((2,0),3,3))

class FakeMap:
    cols=rows=20
    def contains(self,c): return 0<=c[0]<20 and 0<=c[1]<20
    def can_reach_static(self,u,s,g): return True

class Unit:
    def __init__(self,cell,cargo=0,size=(1,1)):
        self.kind='HARVESTER';self.health=100;self.owner='Player';self.cargo=cargo
        self.movement=GridMovement(*cell); self.movement.footprint=size
        self.goal=None;self.wait_time=0.;self.transport_retry=0.
        self.harvest_time=0.;self.dock_time=0.;self.docking=False
    def move_to(self,goal,m,blocked):
        from game.world.formation import anchor_blocked
        ok=self.movement.order(goal,m.cols,m.rows,anchor_blocked(blocked,m.cols,m.rows,self.movement.footprint))
        if ok: self.goal=goal
        return ok
    def stop(self): self.movement.path.clear();self.goal=None

class Economy:
    def __init__(self,units,ore):
        self.ore=dict(ore)
        self.ref=NS(build_spec=NS(refinery=True,foundation=(2,2)),grid_x=5,grid_y=5,health=100)
        self.h=NS(buildings=[self.ref],credits=0)
        self.world=NS(units=units,map=FakeMap(),blocked_cells=lambda u:{(5,5),(5,6),(6,5),(6,6)},occupied_by_others=lambda u:set())
    def house(self,owner): return self.h

class TransportTests(unittest.TestCase):
    def test_docks_exclude_building(self):
        from game.world.economy import footprint
        for size in ((1,1),(2,2),(3,2)):
            docks=dock_anchors((5,5),(2,2),size)
            self.assertTrue(docks)
            self.assertTrue(all(not footprint(c,size)&footprint((5,5),(2,2)) for c in docks))
        self.assertNotIn((6,5),dock_anchors((5,5),(2,2),(1,1)))
    def test_unload(self):
        u=Unit((7,5),100); e=Economy([u],{}); tr=Transport(e)
        tr.update(.5)
        self.assertEqual((u.cargo,e.h.credits),(0,100))
    def test_large_dt_mining(self):
        u=Unit((2,2));e=Economy([u],{(2,2):150});tr=Transport(e)
        tr.update(1.5)
        self.assertEqual(u.cargo,150);self.assertEqual(e.ore,{})
    def test_no_cross_tile_timer(self):
        u=Unit((2,2));e=Economy([u],{(2,2):100,(3,2):100});tr=Transport(e)
        tr.update(.4);u.movement=GridMovement(3,2);tr.update(.2)
        self.assertEqual(u.cargo,0)
    def test_incomplete_refinery(self):
        u=Unit((7,5),100);e=Economy([u],{});e.ref.is_constructing=True
        tr=Transport(e);tr.update(1)
        self.assertEqual((u.cargo,e.h.credits,u.harvest_state),(100,0,'no_refinery'))
    def test_full_cycle_conserves_ore(self):
        u=Unit((1,1));e=Economy([u],{(2,2):125});tr=Transport(e)
        for _ in range(300):
            tr.update(.1);u.movement.update(.1)
        self.assertEqual(e.h.credits,125)
        self.assertEqual(u.cargo,0);self.assertEqual(e.ore,{})
    def test_reservation_conflict(self):
        a=Unit((1,1),200,(2,2));b=Unit((12,12),200,(2,2))
        e=Economy([a,b],{});tr=Transport(e);tr.update(.1)
        from game.world.economy import footprint
        self.assertEqual(len(tr.reservations),2)
        x,y=tr.reservations
        self.assertFalse(footprint(x,(2,2))&footprint(y,(2,2)))
    def test_raw_rules(self):
        reg=NS(rules=IniParser(data='[General]\nHarvesterLoadRate=3\nHarvesterDumpRate=0.25\nHarvestersPerRefinery=2\nHarvesterTooFarDistance=bad'))
        self.assertEqual(HarvesterRules.from_registry(reg),HarvesterRules(3,.25,2,None))
    def test_invalid_dt(self):
        u=Unit((7,5),100);e=Economy([u],{});tr=Transport(e)
        tr.update(float('inf'));tr.update(-1)
        self.assertEqual(e.h.credits,0)

if __name__=='__main__': unittest.main()
