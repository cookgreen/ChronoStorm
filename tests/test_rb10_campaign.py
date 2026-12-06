import unittest
from types import SimpleNamespace as NS
from parsers.ini_parser import IniParser
from game.world.campaign import ScenarioData, create_campaign_session, CampaignSession
from game.world.match_session import MatchSession

BASE = """[Basic]
Name=RB10 Test
NextScenario=next.map
AltNextScenario=alternate.map
CarryOverMoney=50
IgnoreGlobalAITriggers=yes
[Waypoints]
0=10010
100=12012
101=10010
1=0
2=999999
[Tags]
tag1=0,Name,NativeTrigger
[CellTags]
11011=tag1
[VariableNames]
0=Ready,0
1=Done,0
[Triggers]
NativeTrigger=raw,native,definition
[Events]
NativeTrigger=1,9999,0
[Actions]
NativeTrigger=1,9999,0
"""
def map_data(extra=''):
    tiles={(x,y):None for x in range(10,13) for y in range(10,13)}
    return NS(ini=IniParser(data=BASE+extra),tiles=tiles,
              normalize=lambda x,y:(x-10,y-10),name='Test')

def mission(triggers,events,actions):
    return ('\n[ChronoStormScenario]\nEnabled=yes\n[ChronoStormTriggers]\n'+triggers+
            '\n[ChronoStormEvents]\n'+events+'\n[ChronoStormActions]\n'+actions+'\n')

def actor(owner,cell=(0,0)):
    return NS(owner=owner,health=100,movement=NS(cell=cell))

def economy():
    player=NS(name='Player',credits=100)
    enemy=NS(name='Enemy',credits=0)
    world=NS(units=[actor('Player'),actor('Enemy',(2,2))],buildings=[])
    return NS(player=player,houses={'player':player,'enemy':enemy},world=world,message='')

def session(t,e,a):
    eco=economy()
    s=create_campaign_session(map_data(mission(t,e,a)),eco)
    return s,eco.world,eco

class ScenarioTests(unittest.TestCase):
    def test_real_mapdata_interface(self):
        from parsers.map_parser import MapData
        from test_rb01_map_cells import fixture
        records=[(10,10,0,0,0,0),(11,11,0,0,0,0),(12,12,0,0,0,0)]
        data=MapData(fixture(records=records,extra=BASE+mission(
            'a=once','a=waypoint,Player,100','a=win')))
        eco=economy()
        s=create_campaign_session(data,eco)
        eco.world.units[0].movement.cell=(2,2)
        self.assertEqual(s.advance(eco.world,1),'victory')

    def test_raw_native_is_not_executed(self):
        m=map_data()
        d=ScenarioData(m)
        self.assertEqual(d.raw['Events']['nativetrigger'],'1,9999,0')
        self.assertEqual(d.triggers,{})
        self.assertIsNone(create_campaign_session(m,economy()))

    def test_waypoints_raw_to_normalized(self):
        d=ScenarioData(map_data())
        self.assertEqual(d.waypoints,{0:(0,0),100:(2,2)})
        self.assertEqual(len([x for x in d.diagnostics if x.startswith('Waypoint')]),3)

    def test_celltag(self):
        d=ScenarioData(map_data())
        self.assertEqual(d.cell_tags,{(1,1):'tag1'})

    def test_metadata_and_variables(self):
        d=ScenarioData(map_data())
        self.assertEqual((d.next_scenario,d.alt_next_scenario,d.carry_over_money),('next.map','alternate.map','50'))
        self.assertTrue(d.ignore_global_ai_triggers)
        self.assertFalse(d.variables[0].initial)

    def test_variable_limit(self):
        d=ScenarioData(map_data('\n[VariableNames]\n'+''.join(f'{i}=V{i},1\n' for i in range(2,55))))
        self.assertEqual(len(d.variables),50)
        self.assertTrue(any('exceeds 50' in x for x in d.diagnostics))

    def test_unknown_opcode_rejected(self):
        with self.assertRaisesRegex(ValueError,'Unsupported'):
            session('a=once','a=999,1','a=win')

    def test_missing_reference_rejected(self):
        with self.assertRaisesRegex(ValueError,'Undefined waypoint'):
            session('a=once','a=waypoint,Player,99','a=win')

    def test_unknown_house_rejected(self):
        with self.assertRaisesRegex(ValueError,'Unknown mission house'):
            session('a=once','a=house_empty,Wrong','a=win')

    def test_section_mismatch_rejected(self):
        with self.assertRaisesRegex(ValueError,'IDs must match'):
            session('a=once','b=always','a=win')

    def test_invalid_variable_rejected(self):
        with self.assertRaisesRegex(ValueError,'Undefined mission variable'):
            session('a=once','a=always','a=set,49,1')

    def test_nonfinite_time_rejected(self):
        for value in ('nan','inf','-1'):
            with self.subTest(value=value),self.assertRaises(ValueError):
                session('a=once','a=elapsed,'+value,'a=win')

class RuntimeTests(unittest.TestCase):
    def test_time_and_variable_chain(self):
        s,w,e=session('a=once\nb=once','a=elapsed,2\nb=variable,0,1',
                      'a=set,0,1|message,Ready\nb=win')
        self.assertEqual(s.advance(w,1),'playing')
        self.assertFalse(s.variables[0])
        self.assertEqual(s.advance(w,1),'playing')
        self.assertTrue(s.variables[0])
        self.assertEqual(e.message,'Ready')
        self.assertEqual(s.advance(w,0),'playing')
        self.assertEqual(s.advance(w,.1),'victory')
        self.assertEqual(s.next_mission,'next.map')

    def test_waypoint_and_tag_and(self):
        s,w,e=session('a=once','a=waypoint,Player,100|variable,0,0','a=set,0,1')
        s.advance(w,1)
        self.assertFalse(s.variables[0])
        w.units[0].movement.cell=(2,2)
        s.advance(w,1)
        self.assertTrue(s.variables[0])

    def test_celltag_and_owner(self):
        s,w,e=session('a=once','a=celltag,Player,tag1','a=win')
        w.units[1].movement.cell=(1,1)
        s.advance(w,1)
        self.assertEqual(s.result,'playing')
        w.units[0].movement.cell=(1,1)
        self.assertEqual(s.advance(w,1),'victory')

    def test_edge_trigger_rearms_after_leaving(self):
        s,w,e=session('a=edge','a=celltag,Player,tag1','a=message,Entered')
        w.units[0].movement.cell=(1,1)
        for _ in range(3):s.advance(w,.1)
        self.assertEqual(len(s.log),1)
        w.units[0].movement.cell=(0,0);s.advance(w,.1)
        w.units[0].movement.cell=(1,1);s.advance(w,.1)
        self.assertEqual(len(s.log),2)

    def test_once_does_not_rearm(self):
        s,w,e=session('a=once','a=celltag,Player,tag1','a=message,Entered')
        for c in ((1,1),(0,0),(1,1)):
            w.units[0].movement.cell=c;s.advance(w,.1)
        self.assertEqual(len(s.log),1)

    def test_enable_delayed(self):
        s,w,e=session('a=once\nb=disabled','a=always\nb=always','a=enable,b\nb=win')
        self.assertEqual(s.advance(w,.1),'playing')
        self.assertEqual(s.advance(w,.1),'victory')

    def test_disable_before_execution(self):
        s,w,e=session('a=once\nb=once','a=always\nb=always','a=disable,b\nb=win')
        self.assertEqual(s.advance(w,.1),'playing')
        self.assertEqual([k for _,k in s.log],['a'])

    def test_first_terminal_action_wins(self):
        s,w,e=session('a=once\nb=once','a=always\nb=always','a=lose|set,0,1\nb=win')
        self.assertEqual(s.advance(w,1),'defeat')
        self.assertFalse(s.variables[0])
        self.assertEqual(s.next_mission,'')
        self.assertEqual(len(s.log),1)

    def test_house_empty_checks_living_buildings(self):
        s,w,e=session('a=once','a=house_empty,Enemy','a=win')
        w.units[1].health=0
        w.buildings.append(actor('Enemy'))
        self.assertEqual(s.advance(w,1),'playing')
        w.buildings[0].health=0
        self.assertEqual(s.advance(w,1),'victory')

    def test_pause_stops_time_and_surrender(self):
        s,w,e=session('a=once','a=elapsed,1','a=win')
        s.toggle_pause()
        self.assertEqual(s.advance(w,5),'playing')
        self.assertEqual(s.elapsed,0)
        self.assertTrue(s.choose('resume'))
        s.toggle_pause()
        self.assertTrue(s.choose('surrender'))
        self.assertEqual(s.advance(w,5),'defeat')

    def test_skirmish_session_unchanged(self):
        e=economy();w=e.world
        s=MatchSession('Player',('Enemy',))
        self.assertEqual(s.advance(w,1),'playing')
        w.units[1].health=0
        self.assertEqual(s.advance(w,1),'victory')

    def test_no_auto_elimination_in_mission(self):
        s,w,e=session('a=once','a=elapsed,10','a=win')
        w.units[1].health=0
        self.assertEqual(s.advance(w,1),'playing')

    def test_scoreboard_and_ui_choices(self):
        s,w,e=session('a=once','a=always','a=win')
        s.advance(w,1)
        self.assertEqual(s.choices(),('rematch','lobby','quit'))
        self.assertEqual(s.scoreboard(w,e)[0],('Player',1,0,100))

    def test_invalid_runtime_dt_does_not_corrupt_time(self):
        s,w,e=session('a=once','a=elapsed,1','a=win')
        with self.assertRaises(ValueError):s.advance(w,float('nan'))
        self.assertEqual(s.elapsed,0)

if __name__=='__main__':
    unittest.main()
