import unittest
import struct
from types import SimpleNamespace as NS
from game.world.map import IsometricMap
from game.world.movement import GridMovement
from game.world.pathfinding import find_path
from game.world.world import World
from game.world.combat import Weapon, Warhead, Projectile, combat_step
from parsers.vpl import Vpl


class GameplayTests(unittest.TestCase):
    def test_cliff_blocks_and_ramp_allows(self):
        m=IsometricMap(3,4,None)
        m.tiles={(x,y):NS(height=int(x>=2)) for x in range(4) for y in range(3)}
        unit=NS(movement=GridMovement(0,1))
        self.assertFalse(m.step_allowed(unit,(1,1),(2,1)))
        self.assertIsNone(find_path((0,1),(3,1),4,3,can_step=m.bridge_gate(unit)))
        m.ramp_cells.add((1,0))
        path=find_path((0,1),(3,1),4,3,can_step=m.bridge_gate(unit))
        self.assertIsNotNone(path)
        self.assertIn((1,0),path)

    def test_new_building_blocks_mid_segment(self):
        m=GridMovement(0,0,2)
        self.assertTrue(m.order((2,0),4,4))
        m.update(.25)
        self.assertEqual(m.x,.5)
        m.update(.25,lambda a,b:b!=(1,0),revalidate=lambda a,b:b!=(1,0))
        self.assertEqual(m.cell,(0,0))
        self.assertEqual(m.x,0)
        self.assertTrue(m.blocked)

    def test_live_building_footprint(self):
        w=World(8,8,None)
        b=NS(grid_x=2,grid_y=2,width_tiles=2,height_tiles=3,health=100)
        w.buildings.append(b)
        self.assertEqual(w.building_cells(),{(x,y) for x in (2,3) for y in (2,3,4)})
        b.health=0
        self.assertFalse(w.building_cells())

    def test_temporal_weapon_charges_building(self):
        weapon=Weapon('NeutronRifle',10,6,1,Warhead('Temporal',temporal=True),Projectile('Invisible'))
        target=NS(owner='B',grid_x=2,grid_y=0,width_tiles=2,height_tiles=2,health=20,armor='steel')
        unit=NS(owner='A',grid_x=0,grid_y=0,health=100,armor='none',weapons=[weapon],
                cooldown=0.,attack_target=target,movement=NS(path=[]),fire_sequence=None,face_target=lambda t:None)
        combat_step([unit],0,buildings=[target])
        self.assertEqual(target.health,20)
        combat_step([unit],1,buildings=[target])
        self.assertEqual(target.health,0)

    def test_conventional_tank_hits_building(self):
        weapon=Weapon('Cannon',40,6,1,Warhead('AP'),Projectile('Shell'))
        target=NS(owner='B',grid_x=3,grid_y=0,width_tiles=2,height_tiles=2,health=100,armor='steel')
        unit=NS(owner='A',grid_x=0,grid_y=0,health=100,armor='heavy',weapons=[weapon],
                cooldown=0.,attack_target=target,movement=NS(path=[]),fire_sequence=None,face_target=lambda t:None)
        combat_step([unit],0,buildings=[target])
        self.assertEqual(target.health,60)

    def test_authored_voxel_normal_overrides_geometry(self):
        from game.entities.voxel_sprite import surface_points
        from parsers.voxel_normals import indexed_normal
        limb=NS(voxels=((0,0,0,40,1),),size=(1,1,1),minimum=(0,0,0),maximum=(1,1,1),normal_type=4)
        point=surface_points(NS(limbs=[limb]))[0][1][0]
        self.assertEqual(point[-1],indexed_normal(4,1))
        self.assertEqual(len(__import__('parsers.voxel_normals',fromlist=['NORMALS']).NORMALS[4]),245)

    def test_vpl_exact_table_indices(self):
        data=struct.pack('<4I',16,31,32,0)+bytes(768)+b''.join(bytes((i+j)%256 for j in range(256)) for i in range(32))
        vpl=Vpl(data)
        self.assertEqual(vpl.lookup(40,-1),40)
        self.assertEqual(vpl.lookup(40,1),71)
        with self.assertRaises(ValueError): Vpl(data[:-1])

if __name__=='__main__': unittest.main()
