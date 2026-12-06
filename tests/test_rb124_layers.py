import unittest
from types import SimpleNamespace as NS
import pygame
from game.world.world import World
from game.entities.unit import Unit
from game.world.pathfinding import find_path
from game.world.campaign import ScenarioData, CampaignSession
from test_rb10_campaign import map_data, mission, economy

def fixture():
    w=World(5,8,None)
    m=w.map
    m.tiles={(x,y):NS(height=4 if (x,y) in ((1,2),(6,2)) else 0)
             for x in range(8) for y in range(5)}
    m.heights=(0,4)
    m.land_types={c:11 if t.height==4 else 13 for c,t in m.tiles.items()}
    m.land_types[2,2]=15
    m.terrain_blocked={(2,2)}
    m.configure_bridges({(x,2):('BRIDGE1',0) for x in range(2,6)})
    return w,m

def actor(w,cell,mode='auto'):
    sprite=NS(frames=[pygame.Surface((8,8),pygame.SRCALPHA)])
    u=Unit(sprite,*cell,speed=2)
    u.movement.bridge_mode=mode
    w.add_unit(u)
    return u

class LayerTests(unittest.TestCase):
    def test_layer_occupancy_projection(self):
        w,m=fixture()
        upper=actor(w,(3,2));lower=actor(w,(3,2),'ground')
        self.assertEqual(w.occupied_keys(upper),{(3,2,1)})
        self.assertEqual(w.occupied_keys(lower),{(3,2,0)})
        self.assertNotIn((3,2),w.occupied_by_others(upper))
        self.assertNotIn((3,2),w.occupied_by_others(lower))
        self.assertEqual(lower.screen_position(m)[1]-upper.screen_position(m)[1],60)
        same=actor(w,(3,2),'ground')
        self.assertIn((3,2),w.occupied_by_others(lower))

    def test_crossing_routes_and_independent_reservations(self):
        w,m=fixture()
        upper=actor(w,(1,2));lower=actor(w,(3,1),'ground')
        a={(x,2) for x in range(1,7)}
        b={(3,y) for y in range(1,4)}
        allcells=set(m.tiles)
        self.assertTrue(upper.move_to((6,2),m,allcells-a))
        self.assertTrue(lower.move_to((3,3),m,allcells-b))
        # Same shared coordinate at the same tick: lower path has no conflict.
        for _ in range(30): w.update((0,0),True,.1)
        self.assertEqual(upper.movement.cell,(6,2))
        self.assertEqual(lower.movement.cell,(3,3))

    def test_layer_switch_only_off_bridge(self):
        w,m=fixture()
        u=actor(w,(3,2))
        self.assertFalse(u.move_to((3,3),m,set(),bridge_mode='ground'))
        self.assertEqual(u.movement.bridge_mode,'auto')
        u=actor(w,(3,1))
        self.assertTrue(u.move_to((3,2),m,set(),bridge_mode='ground'))
        self.assertEqual(u.movement.bridge_mode,'ground')
        u.update(.1,m)
        self.assertFalse(u.move_to((6,2),m,set(),bridge_mode='deck'))

    def test_underlying_blocking_and_cliff_edge(self):
        w,m=fixture()
        u=actor(w,(3,1),'ground')
        self.assertIn((2,2),m.blocked_for(u))
        self.assertNotIn((3,2),m.blocked_for(u))
        self.assertFalse(m.step_allowed(u,(2,2),(1,2)))
        self.assertTrue(m.step_allowed(u,(3,1),(3,2)))
        self.assertIn((3,2),m.terrain_blocked) # never a building site

    def test_break_repair_route_cache(self):
        w,m=fixture()
        u=actor(w,(1,2))
        route={(x,2) for x in range(1,7)}
        blocked=set(m.tiles)-route
        self.assertTrue(u.move_to((6,2),m,blocked))
        old=m.static_regions(u)
        self.assertTrue(w.set_bridge_intact((4,2),False))
        self.assertFalse(w.set_bridge_intact((3,2),False))
        self.assertFalse(u.movement.path)
        self.assertIsNot(m.static_regions(u),old)
        self.assertFalse(u.move_to((6,2),m,blocked))
        self.assertTrue(w.set_bridge_intact((2,2),True))
        self.assertTrue(u.move_to((6,2),m,blocked))

    def test_collapse_only_deck(self):
        w,m=fixture()
        a=actor(w,(3,2)); b=actor(w,(3,2),'ground')
        self.assertTrue(w.set_bridge_intact((4,2),False))
        self.assertEqual(a.health,0);self.assertEqual(b.health,100)
        self.assertEqual(w.casualties,1)
        self.assertEqual(m.unit_height(b),0)
        w.update((0,0),True,.1)
        self.assertEqual(w.units,[b])
        self.assertEqual(w.casualties,1)
        self.assertTrue(w.set_bridge_intact((4,2),True))
        self.assertEqual(b.health,100)

    def test_collapsed_picking_and_ground_occupancy(self):
        w,m=fixture()
        c=(4,2);pos=m.deck_screen(c)
        self.assertEqual(m.screen_to_surface(*pos),(c,'deck'))
        w.set_bridge_intact(c,False)
        self.assertNotEqual(m.screen_to_surface(*pos),(c,'deck'))
        self.assertEqual(m.screen_to_surface(*m.grid_to_screen(*c)),(c,'ground'))

    def test_midsegment_reservation(self):
        w,m=fixture()
        u=actor(w,(1,2));v=actor(w,(3,1),'ground')
        self.assertTrue(u.move_to((6,2),m,set()))
        u.update(.1,m)
        self.assertIn((2,2,1),w.occupied_keys(u))
        self.assertTrue(w.set_bridge_intact((4,2),False))
        self.assertEqual(u.health,0)
        self.assertEqual(v.health,100)

    def test_bridge_render_order_and_dead_unit(self):
        w,m=fixture()
        surface=pygame.Surface((320,240))
        m.draw_terrain=lambda *a:surface.fill((0,0,0))
        m.offset_x=130;m.offset_y=30
        upper=actor(w,(3,2));lower=actor(w,(3,2),'ground')
        dead=actor(w,(4,2));dead.health=0
        w.debug_markers=False
        # Use a fully opaque wide bridge image to force overlap with the upper
        # actor, including when a later bridge segment would cover it.
        frame=pygame.Surface((260,180));frame.fill((100,100,100))
        for c in m.bridges.cells:
            w.static_art.append((c,frame,False));w.bridge_art[c]=frame
        upper.draw=lambda s,m:s.set_at((100,100),(255,0,0))
        lower.draw=lambda s,m:s.set_at((100,100),(0,255,0))
        dead.draw=lambda *a:self.fail('Destroyed unit rendered')
        w.draw(surface)
        self.assertEqual(surface.get_at((100,100))[:3],(255,0,0))

    def test_invalid_state_no_mutation(self):
        w,m=fixture()
        with self.assertRaises(ValueError):w.set_bridge_intact((0,0),False)
        with self.assertRaises(ValueError):w.set_bridge_intact((3,2),1)
        self.assertFalse(m.bridges.broken)

    def test_script_action_and_condition(self):
        w,m=fixture()
        # Waypoint 100 maps to normalized (2,2), an actual bridge cell.
        eco=economy(); eco.world=w
        raw=map_data(mission('break=once\nrepair=once',
                             'break=always\nrepair=bridge_intact,100,0',
                             'break=bridge,100,0\nrepair=bridge,100,1'))
        s=CampaignSession('Player',ScenarioData(raw),eco)
        s.advance(w,.1)
        self.assertFalse(m.bridges.intact((2,2)))
        s.advance(w,.1)
        self.assertTrue(m.bridges.intact((2,2)))
        self.assertEqual([k for _,k in s.log],['break','repair'])

    def test_script_rejects_non_bridge_waypoint(self):
        w,m=fixture();eco=economy();eco.world=w
        raw=map_data(mission('a=once','a=always','a=bridge,0,0'))
        with self.assertRaisesRegex(ValueError,'validated bridge'):
            CampaignSession('Player',ScenarioData(raw),eco)

if __name__=='__main__': unittest.main()
