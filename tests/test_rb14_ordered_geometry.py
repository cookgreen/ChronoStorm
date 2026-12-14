import unittest
from types import SimpleNamespace as NS
from engine.rendering.ordered_geometry import prepare
from engine.rendering.ordered_voxel import BUFFER_FORWARD,BUFFER_REVERSE
from engine.rendering.native_camera import draw_matrix

class OrderedGeometryTests(unittest.TestCase):
    def test_flat_identity_axis_and_depth(self):
        limb=NS(minimum=(0,0,0),maximum=(2,3,4),size=(2,3,4))
        ident=(1,0,0,0,0,1,0,0,0,0,1,0)
        p,project=prepare(limb,ident,ident)
        self.assertEqual(p['entry'],BUFFER_FORWARD)
        self.assertEqual(p['column_steps'],[0,1,2])
        self.assertEqual(p['axis_xy'],[(256,0),(0,-256),(0,0)])
        self.assertEqual(p['axis_z'],[0,0,256])
        self.assertEqual(project((1,2,3)),(1,-2,3))
    def test_observed_camera_reverses_far_axes(self):
        limb=NS(minimum=(-2,-3,0),maximum=(2,3,4),size=(4,6,4))
        ident=(1,0,0,0,0,1,0,0,0,0,1,0)
        p,_=prepare(limb,ident,draw_matrix(0))
        self.assertEqual(p['column_steps'],[23,-1,-4])
        self.assertTrue(all(x>=0 for x in p['axis_z']))
        self.assertEqual(p['entry'],BUFFER_FORWARD)
    def test_reject_buffer_wrap(self):
        limb=NS(minimum=(0,0,0),maximum=(400,3,4),size=(2,3,4))
        ident=(1,0,0,0,0,1,0,0,0,0,1,0)
        with self.assertRaises(ValueError): prepare(limb,ident,ident)

if __name__=='__main__': unittest.main()
