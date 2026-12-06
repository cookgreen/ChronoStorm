"""RB03 tests. Pure tests plus optional building logic; no retail asset claims."""
import unittest
from types import SimpleNamespace
from game.entities.building_geometry import (
    FOUNDATION_NAMES, parse_foundation, BuildingArtMetadata,
    animation_depth_offset, elapsed_delta,
)
from game.entities.type_registry import TypeRegistry
from game.entities.animation import AnimationTrack
from parsers.ini_parser import IniParser

class FoundationTests(unittest.TestCase):
    def test_all_retail_ids(self):
        self.assertEqual(len(FOUNDATION_NAMES), 22)
        for i, name in enumerate(FOUNDATION_NAMES):
            self.assertEqual(parse_foundation(name.upper()).retail_id, i)
    def test_refinery(self):
        f = parse_foundation('3x3Refinery')
        self.assertEqual((f.retail_id, f.dimensions, f.policy), (9, (3,3), 'refinery-provisional'))
        self.assertEqual(len(f.cells((10,20))), 9)
        self.assertIn((12,22), f.cells((10,20)))
    def test_zero(self):
        f = parse_foundation('0x0')
        self.assertEqual((f.retail_id, f.dimensions, f.policy), (21, (1,1), 'zero-provisional'))
    def test_invalid(self):
        for value in ('-1x1','2x0','garbage','999x999'):
            self.assertEqual(parse_foundation(value).policy, 'invalid-provisional')
    def test_custom(self):
        self.assertEqual(parse_foundation('7x4').dimensions, (7,4))
        self.assertIsNone(parse_foundation('7x4').retail_id)
    def test_rectangular_cells(self):
        self.assertEqual(parse_foundation('2x3').cells((3,4)),
                         {(3,4),(3,5),(3,6),(4,4),(4,5),(4,6)})
    def test_metadata(self):
        meta = BuildingArtMetadata.from_art(dict(foundation='2x2', occupyheight='3',
            bib='yes', bibshape='TESTBIB', turretanimx='5', turretanimy='-3', turretanimzadjust='256'))
        self.assertEqual((meta.occupy_height,meta.bib,meta.bib_shape,meta.turret_offset),
                         (3,True,'TESTBIB',(5,-3,256)))
    def test_registry_alias(self):
        rules = IniParser(data='[BuildingTypes]\n0=PROC\n[PROC]\nImage=PROCART\nCost=1000')
        art = IniParser(data='[PROCART]\nFoundation=3x3Refinery\nBib=yes\nBibShape=PROCBB')
        reg = TypeRegistry(rules,art)
        t = reg.get('PROC')
        self.assertEqual(t.foundation,(3,3))
        self.assertEqual(t.building_art.foundation.retail_id,9)
        self.assertEqual(t.building_art.bib_shape,'PROCBB')
    def test_nonbuilding_unchanged(self):
        reg = TypeRegistry(IniParser(data='[InfantryTypes]\n0=E1\n[E1]\nStrength=1'),
                           IniParser(data='[E1]\nFoundation=2x2'))
        self.assertIsNone(reg.get('E1').building_art)
        self.assertEqual(reg.get('E1').foundation,(2,2))

class AnimationTests(unittest.TestCase):
    def test_finite_outro(self):
        t = AnimationTrack(tuple(range(7)),start=0,end=6,loop_start=1,loop_end=2,loop_count=1,rate=60)
        self.assertEqual([t.frame_index(i) for i in range(10)], [0,1,2,1,2,3,4,5,6,6])
    def test_infinite(self):
        t = AnimationTrack(tuple(range(5)),loop_start=1,loop_end=2,loop_count=-1,rate=60)
        self.assertEqual([t.frame_index(i) for i in range(6)],[0,1,2,1,2,1])
    def test_bad_time(self):
        t = AnimationTrack((0,1),rate=60)
        for x in (float('inf'),float('nan'),-1):
            self.assertEqual(t.frame_index(x),0)
            self.assertEqual(elapsed_delta(x),0)
    def test_bad_rate(self):
        self.assertEqual(AnimationTrack((0,1),rate=float('inf')).frame_index(1),0)
    def test_depth(self):
        self.assertAlmostEqual(animation_depth_offset(SimpleNamespace(y_sort=512,z_adjust=256)),1.0001)
        self.assertAlmostEqual(animation_depth_offset(SimpleNamespace(y_sort=-256,z_adjust=0)),-1.0001)

try:
    import pygame
except ImportError:
    pygame = None

@unittest.skipIf(pygame is None, 'Pygame required')
class BuildingTests(unittest.TestCase):
    def test_buildup_without_body(self):
        from game.entities.building import Building
        frame = pygame.Surface((8,8),pygame.SRCALPHA)
        frame.fill((255,0,0,255))
        dst = pygame.Surface((30,30),pygame.SRCALPHA)
        b = Building(None,0,0,1,1,buildup_frames=(frame,))
        b.start_buildup()
        b.draw_body(dst,SimpleNamespace(grid_to_screen=lambda x,y:(15,15)))
        self.assertEqual(dst.get_at((15,12)).r,255)
    def test_track_reset(self):
        from game.entities.building import Building
        b = Building(None,0,0,buildup_frames=(object(),),animation_layers=(AnimationTrack((0,1)),))
        b.update_art(1)
        self.assertEqual(b.animation_times,[1])
        b.start_buildup()
        self.assertEqual(b.animation_times,[0])

if __name__ == '__main__':
    unittest.main()
