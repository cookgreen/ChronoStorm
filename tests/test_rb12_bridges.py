import unittest
from types import SimpleNamespace
from game.world.bridges import BridgeDecks
from game.world.pathfinding import find_path, component_labels
from game.world.region_path import routed_path
from game.world.map import IsometricMap
from game.world.movement import GridMovement

class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.overlays={(x,2):('BRIDGE1',0) for x in range(2,6)}
        self.heights={(x,y):0 for x in range(8) for y in range(5)}
        self.heights[(1,2)]=self.heights[(6,2)]=4
        self.land={c:13 for c in self.heights}
        self.land[(1,2)]=self.land[(6,2)]=11
        self.decks=BridgeDecks.infer(self.overlays,self.heights,self.land)

    def test_evidence_and_height(self):
        self.assertEqual(len(self.decks.spans),1)
        self.assertEqual(self.decks.cells,{c:4 for c in self.overlays})
        self.assertTrue(self.decks.allows((1,2),(2,2)))
        self.assertFalse(self.decks.allows((2,1),(2,2)))

    def test_reject_damaged_or_incompatible_ends(self):
        self.overlays[(3,2)]=('BRIDGE1',1)
        self.assertEqual(len(BridgeDecks.infer(self.overlays,self.heights,self.land).spans),0)
        self.overlays[(3,2)]=('BRIDGE1',0)
        self.heights[(6,2)]=2
        self.assertEqual(len(BridgeDecks.infer(self.overlays,self.heights,self.land).spans),0)

    def test_axis_two(self):
        ov={(2,y):('BRIDGE2',9) for y in (1,2,3)}
        h=dict(self.heights); land=dict(self.land)
        h[(2,0)]=h[(2,4)]=4;land[(2,0)]=land[(2,4)]=11
        self.assertEqual(len(BridgeDecks.infer(ov,h,land).spans),1)

    def test_route_and_edge(self):
        free={(x,2) for x in range(1,7)}|{(3,1)}
        blocked=set(self.heights)-free
        expected=[(x,2) for x in range(2,7)]
        for f in (find_path,routed_path):
            self.assertEqual(f((1,2),(6,2),8,5,blocked,can_step=self.decks.allows),expected)
            self.assertIsNone(f((3,1),(3,2),8,5,blocked,can_step=self.decks.allows))
        labels=component_labels(free,set(),can_step=self.decks.allows)
        self.assertNotEqual(labels[(3,1)],labels[(3,2)])

    def test_diagonal_no_corner_cut(self):
        blocked=set(self.heights)-{(1,1),(1,2),(2,1),(2,2)}
        self.assertEqual(find_path((1,1),(2,2),8,5,blocked,can_step=self.decks.allows),[(1,2),(2,2)])

    def test_projection_and_blocking(self):
        m=IsometricMap(5,8,None)
        m.tiles={c:SimpleNamespace(height=h) for c,h in self.heights.items()}
        m.land_types=self.land
        m.configure_bridges(self.overlays)
        u=SimpleNamespace(movement=GridMovement(2,2))
        self.assertNotIn((2,2),m.blocked_for(u))
        self.assertIn((2,2),m.terrain_blocked)
        self.assertEqual(m.unit_screen_position(u),m.deck_screen((2,2)))
        x,y=m.grid_to_screen(2,2)
        self.assertEqual(m.deck_screen((2,2)),(x,y-60))
        self.assertEqual(m.screen_to_grid(*m.deck_screen((2,2))),(2,2))
        u.movement.footprint=(2,1)
        self.assertIn((2,2),m.blocked_for(u))
        self.assertFalse(m.bridges.allows((2,2),(2,3)))

if __name__=='__main__': unittest.main()
