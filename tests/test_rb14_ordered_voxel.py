import unittest,struct
from parsers.voxel_rle import RawSection
from engine.rendering.ordered_voxel import Visibility,draw_section,FORWARD,REVERSE,BUFFER_FORWARD
from engine.rendering.native_remap import byte_rgb,ramp,apply
from engine.rendering.native_camera import draw_matrix,DRAW_BITS
from engine.rendering.voxel_lighting import VoxelLighting

def section(data,depth):
    body=struct.pack('<ii',0,len(data)-1)+bytes(data)
    return RawSection(memoryview(body),0,4,8,(1,1,depth))

class OrderedVoxelTests(unittest.TestCase):
    def test_empty_runs_and_reverse_stream(self):
        s=section([0,0,0,1,2,7,0,9,1,2],3)
        self.assertEqual(list(s.events(0)),[('skip',0,0),('skip',1,0),('voxel',7,0),('voxel',9,1)])
        self.assertEqual(list(s.events(0,True)),[('voxel',9,1),('voxel',7,0),('skip',1,0)])
        with self.assertRaises(ValueError): list(section([0,4,1,0],1).events(0))
    def test_forward_opaque_and_zero_erase(self):
        s=section([0,2,7,0,0,0,2],2)
        p=dict(sizes=[1,1,2],entry=FORWARD,origin_xy=[256,512],axis_xy=[[0,0],[0,0],[0,0]],column_steps=[0,1,1])
        v=Visibility();draw_section(v,s,p,bytes(256),lambda c,n:c)
        self.assertFalse(v.nonzero());self.assertEqual(v.counts['zero_erases_nonzero'],1)
    def test_buffer_neighbor_and_strict_depth(self):
        v=Visibility();v.store(255,8,12);v.store(255,3,12)
        self.assertEqual(v.nonzero(),[[255,8],[256,8]])
        v.store(255,0,13)
        self.assertEqual(v.nonzero(),[]);self.assertEqual(v.nonzero('depth'),[[255,13],[256,13]])
    def test_remap_order_and_scope(self):
        self.assertEqual(byte_rgb((255,255,255)),(255,0,0))
        red=ramp((0,255,255))
        self.assertEqual(red[0],(250,58,58));self.assertEqual(red[-1],(0,0,0))
        p=[(i,i,i) for i in range(256)]
        r=apply(p,(0,255,255))
        self.assertEqual(r[16:32],list(red));self.assertEqual(r[:16],p[:16]);self.assertEqual(r[32:],p[32:])
        self.assertFalse(VoxelLighting().native_remap)
    def test_observed_camera(self):
        self.assertEqual(len(DRAW_BITS),32)
        m=draw_matrix(0)
        self.assertEqual(struct.unpack('<I',struct.pack('<f',m[0]))[0],1060421071)
        self.assertEqual(struct.unpack('<I',struct.pack('<f',m[6]))[0],1063103350)
        with self.assertRaises(ValueError): draw_matrix(32)

if __name__=='__main__': unittest.main()
