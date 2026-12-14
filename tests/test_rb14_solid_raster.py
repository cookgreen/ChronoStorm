import unittest
from math import sqrt
from engine.rendering.voxel_raster import SolidCell,GroundShadow,shadow_columns,project_solid,inverse_rows
from engine.rendering.voxel_lighting import VoxelLighting
from parsers.ini_parser import IniParser
from parsers.voxel_pose import attachment_offset,transform

class SolidRasterTests(unittest.TestCase):
    def test_camera_preserves_orthogonal_lengths(self):
        y=project_solid(0,1,0);z=project_solid(0,0,1)
        self.assertAlmostEqual(sum(v*v for v in y),1)
        self.assertAlmostEqual(sum(a*b for a,b in zip(y,z)),0)
        self.assertAlmostEqual(z[1],-sqrt(3)/2)
    def test_ray_surface_depth_and_clipping(self):
        cell=SolidCell(((2,0,0),(0,2,0),(0,0,2)))
        pixels=list(cell.samples(3,3,10,8,8))
        self.assertEqual(len(pixels),9)
        self.assertTrue(all(d==11 for _,_,d in pixels))
        self.assertTrue(all(x>=0 and y>=0 for x,y,d in cell.samples(0,0,0,8,8)))
    def test_rotated_cell_rejects_bounding_box_corner(self):
        cell=SolidCell(((2,2,0),(-2,2,0),(0,0,2)))
        pixels={(x,y) for x,y,d in cell.samples(4,4,0,10,10)}
        self.assertIn((4,4),pixels)
        self.assertNotIn((2,2),pixels)
    def test_actual_front_depth_can_reverse_center_order(self):
        thin=SolidCell(((2,0,0),(0,2,0),(0,0,1)))
        thick=SolidCell(((2,0,0),(0,2,0),(0,0,4)))
        a=dict(((x,y),d) for x,y,d in thin.samples(3,3,1,8,8))
        b=dict(((x,y),d) for x,y,d in thick.samples(3,3,0,8,8))
        self.assertGreater(b[(3,3)],a[(3,3)])
    def test_shadow_polygon(self):
        ground=GroundShadow(shadow_columns(((2,0,0),(0,4,0),(0,0,1))))
        pixels=set(ground.samples(3,3,10,10))
        self.assertIn((3,3),pixels)
        self.assertNotIn((0,0),pixels)
    def test_turret_offset_follows_hull_not_turret(self):
        a=attachment_offset(64,0);b=attachment_offset(64,8)
        self.assertAlmostEqual(a[0],b[1])
        self.assertAlmostEqual(b[0],0)
    def test_raster_is_opt_in(self):
        self.assertEqual(VoxelLighting.from_rules(IniParser(data='')).raster,'ordered')
        self.assertEqual(VoxelLighting.from_rules(IniParser(data='[AudioVisual]\nChronoStormVoxelRaster=solid')).raster,'solid')
        with self.assertRaises(ValueError): VoxelLighting(raster='bad')

if __name__=='__main__': unittest.main()
