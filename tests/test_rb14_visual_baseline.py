import struct,unittest
from parsers.voxel import Hva
from parsers.voxel_normals import indexed_normal,NORMALS
from engine.rendering.voxel_lighting import native_page,VoxelLighting
from engine.rendering.map_lighting import MapLighting
from parsers.ini_parser import IniParser
from tools.visual_baseline_runner import metrics,style_distance

class VisualBaselineTests(unittest.TestCase):
    def test_observed_dummy_alias_is_bijective(self):
        data=bytes(16)+struct.pack('<II',1,1)+b'dummy01'.ljust(16,b'\0')+struct.pack('<12f',1,0,0,0,0,1,0,0,0,0,1,0)
        h=Hva(data)
        self.assertEqual(h.bind_limbs(['mdummy01']),{'mdummy01':0})
        self.assertEqual(h.matrix(0,'mdummy01'),h.matrix(0,'dummy01'))
        with self.assertRaises(ValueError): h.bind_limbs(['different'])
    def test_ra2_244(self):
        self.assertEqual(len(NORMALS[4]),245)
        self.assertEqual(indexed_normal(4,244),indexed_normal(4,240))
    def test_ambient_tail(self):
        from game.entities.voxel_sprite import surface_points
        from types import SimpleNamespace as NS
        limb=NS(normal_type=4,voxels=((0,0,0,40,255),),minimum=(0,0,0),maximum=(1,1,1),size=(1,1,1))
        self.assertEqual(surface_points(NS(limbs=[limb]))[0][1][0][-1],(0.,0.,0.))
    def test_extra_light_category_isolation(self):
        env=MapLighting(ambient=.5,unit_lights=(.2,.1,.3))
        self.assertEqual(env.sample(0,0),(128,)*3)
        self.assertEqual(env.sample(0,0,category='vehicle'),(176,)*3)
        self.assertEqual(env.sample(0,0,category='infantry'),(152,)*3)
        self.assertEqual(env.sample(0,0,category='aircraft'),(208,)*3)
    def test_reference_metric_identity(self):
        a=metrics([(40,40,60),(180,180,195),(20,30,80)])
        self.assertEqual(style_distance(a,a),0)
        self.assertGreater(a['cool_white'],0)
    def test_default_view_is_model_up(self):
        self.assertEqual(VoxelLighting.from_rules(IniParser(data='')).view,(0.,0.,1.))
    def test_independent_native_page_bounds(self):
        mat=(1,0,0,0,0,1,0,0,0,0,1,0)
        self.assertTrue(0<=native_page((0,0,1),mat)<32)

if __name__=='__main__': unittest.main()
