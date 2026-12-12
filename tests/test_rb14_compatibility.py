import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
from game.world.economy import House, BuildSpec
from game.ui.production_sidebar import entries
from game.world.stock_setup import StockSetup
from game.map_menu import Lobby
from game.world.visibility import Visibility, line_visible
from game.world.map import IsometricMap
from game.world.bridges import BridgeDecks, BridgeSpan
from engine.map_diagnostics import record_failure


class CompatibilityTests(unittest.TestCase):
    def test_country_filters_shared_by_sidebar_and_enqueue(self):
        house=House('Allied',10000,'Americans')
        barracks=BuildSpec('GAPILE','building',0,1,factory='InfantryType')
        house.buildings=[NS(build_spec=barracks,health=100)]
        good=BuildSpec('E1','infantry',100,1,owners=('Americans',))
        forbidden=BuildSpec('DOG','infantry',100,1,forbidden_houses=('americans',))
        required=BuildSpec('SNIPER','infantry',100,1,required_houses=('British',))
        state=NS(player=house,stock_options=True,registry=None,specs={s.id:s for s in (good,forbidden,required)})
        self.assertEqual(entries(state,'infantry'),[good])
        self.assertEqual(house.enqueue(required),'Country restriction')
        self.assertEqual(house.enqueue(forbidden),'Country restriction')
        self.assertEqual(house.enqueue(good),'')

    def test_lobby_distinguishes_variants_and_searches_crc(self):
        def entry(ref,mode):
            return NS(name='Same Map',filename='',theater='SNOW',archive='multi.mix',
                      modes=(mode,),reference=ref,max_players=8,width=40,height=40)
        a=entry('mix:multi.mix:00000001','standard')
        b=entry('mix:multi.mix:00000002','navalwar')
        with patch.object(Lobby,'details',return_value=(None,{0:(0,0),1:(4,4)},'','')):
            lobby=Lobby([a,b],'ra2')
            self.assertNotEqual(lobby.display_name(a),lobby.display_name(b))
            lobby.query='00000002'
            self.assertEqual(lobby.filtered(),[b])
            lobby.query='';lobby.map_caps[a.reference]=1;lobby.refresh()
            self.assertIsNone(lobby.launch())

    def test_diagnostic_keeps_map_context(self):
        with tempfile.TemporaryDirectory() as folder:
            output=Path(folder)/'logs/errors.jsonl'
            exc=ValueError('missing tile')
            exc.add_note('ChronoStorm load stage: terrain')
            record_failure('mix:multi.mix:0A0F110D','ra2',StockSetup(),exc,'initialize',output)
            data=json.loads(output.read_text(encoding='utf-8'))
            self.assertEqual(data['reference'],'mix:multi.mix:0A0F110D')
            self.assertEqual(data['setup']['faction'],'Soviet')
            self.assertIn('terrain',data['notes'][0])

    def test_bridge_approach_draw_layer(self):
        m=IsometricMap(5,8,None)
        m.bridges=BridgeDecks([BridgeSpan('BRIDGE1',((2,2),(3,2)),((1,2),(4,2)),4)])
        mover=NS(cell=(1,2),x=1.5,y=2,path=[(2,2)],footprint=(1,1),bridge_mode='deck')
        u=NS(movement=mover)
        self.assertEqual(m.deck_draw_cells(u),((2,2),))
        mover.bridge_mode='ground'
        self.assertEqual(m.deck_draw_cells(u),())

    def test_visibility_does_not_share_explored_between_owners(self):
        m=NS(contains=lambda c:0<=c[0]<20 and 0<=c[1]<20,height_at=lambda x,y:0)
        unit=NS(grid_x=2,grid_y=2,owner='Allied',health=100,sight=2)
        w=NS(map=m,units=[unit],buildings=[])
        v=Visibility()
        v.update(w,'Allied')
        self.assertIn((2,2),v.explored)
        v.update(w,'Soviet')
        self.assertEqual(v.explored,set())

    def test_deck_height_can_clear_low_obstacle(self):
        m=NS(height_at=lambda x,y:2 if x==1 else 0)
        self.assertFalse(line_visible(m,(0,0),(2,0)))
        self.assertTrue(line_visible(m,(0,0),(2,0),4))


if __name__=='__main__': unittest.main()
