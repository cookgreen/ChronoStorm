import unittest
from types import SimpleNamespace
from game.world.formation import anchor_blocked,occupied_cells
from game.world.movement import GridMovement
from game.world.visibility import Intelligence,line_visible
from game.world.pathfinding import find_path

class CoreTests(unittest.TestCase):
    def test_wide_vehicle_cannot_pass_narrow_gap(self):
        blocked={(3,y) for y in range(6) if y!=2}
        self.assertIsNotNone(find_path((0,2),(4,2),6,6,blocked))
        self.assertIsNone(find_path((0,2),(4,2),6,6,anchor_blocked(blocked,6,6,(2,2))))
        m=GridMovement(0,0)
        m.footprint=(2,2)
        m.order((2,0),6,6)
        m.update(.25)
        self.assertEqual(occupied_cells(m),{(x,y) for x in range(3) for y in range(2)})

    def test_turning_consumes_time(self):
        m=GridMovement(2,2,speed=2)
        m.turn_rate=90
        m.order((1,2),6,6)
        m.update(1)
        self.assertEqual((m.x,m.y),(2,2))
        m.update(1.5)
        self.assertEqual(m.cell,(1,2))

    def test_height_cloak_and_independent_intel(self):
        a=SimpleNamespace(owner='A',grid_x=0,grid_y=1,health=100,sight=5,detector=False)
        b=SimpleNamespace(owner='B',grid_x=4,grid_y=1,health=100,sight=2,cloaked=True)
        m=SimpleNamespace(contains=lambda c:0<=c[0]<8 and 0<=c[1]<8,
                          height_at=lambda x,y:4 if x==2 else 0)
        world=SimpleNamespace(units=[a,b],buildings=[],map=m,player_owner='A')
        intel=Intelligence();intel.update(world)
        self.assertFalse(line_visible(m,(0,1),(4,1)))
        self.assertFalse(intel.sees('A',b))
        self.assertNotEqual(intel.for_owner('A').explored,intel.for_owner('B').explored)
        a.grid_x=3;intel.update(world)
        self.assertFalse(intel.sees('A',b))
        a.detector=True;intel.update(world)
        self.assertTrue(intel.sees('A',b))

    def test_radar_power(self):
        from game.world.base_controller import BaseController
        from game.world.skirmish import scenario_specs
        specs=scenario_specs(True)
        world=SimpleNamespace(player_owner='Player',buildings=[])
        e=BaseController(world,specs,None,None)
        self.assertFalse(e.has_radar)
        world.buildings.append(SimpleNamespace(build_spec=specs['radar'],owner='Player',health=100))
        e.sync()
        self.assertFalse(e.has_radar)
        world.buildings.append(SimpleNamespace(build_spec=specs['power'],owner='Player',health=100))
        e.sync();self.assertTrue(e.has_radar)
        world.buildings[-1].health=0
        e.sync();self.assertFalse(e.has_radar)

try:
    import pygame
except ImportError:
    pygame=None

@unittest.skipIf(pygame is None,'Pygame required')
class VoxelTests(unittest.TestCase):
    def test_layered_animation_and_cache(self):
        from test_expanded import fixture
        from game.entities.voxel_sprite import sprite_from_voxel
        v,h=fixture()
        sprite=sprite_from_voxel(v,h,[(240,120,80)]*256,turret=(v,h),barrel=(v,h))
        self.assertEqual(len(sprite.parts),3)
        self.assertEqual(sprite.frame_count,2)
        a=sprite.image(0,0,0,0)
        b=sprite.image(1,0,8,1)
        self.assertIs(a,sprite.image(0,0,0,0))
        self.assertNotEqual(pygame.image.tostring(a,'RGBA'),pygame.image.tostring(b,'RGBA'))
        self.assertGreater(b.get_bounding_rect().width,0)

if __name__=='__main__': unittest.main()
