import unittest
from engine.rendering.voxel_lighting import VoxelLighting
from engine.rendering.palette_remap import remap_palette,rgb565_palette
from parsers.ini_parser import IniParser

class ReferenceProfileTests(unittest.TestCase):
    def test_reference_compresses_range_without_affecting_retail(self):
        base=VoxelLighting('retail',(0,0,1),(0,0,1))
        ref=VoxelLighting('reference',(0,0,1),(0,0,1))
        self.assertEqual(base.section((0,0,-1)),0)
        self.assertEqual(base.section((0,0,1)),31)
        self.assertEqual(ref.section((0,0,-1)),4)
        self.assertEqual(ref.section((0,0,1)),22)
        self.assertEqual(ref.section((0,0,1),1),0)
        self.assertEqual(base.remap_saturation,1.)
        self.assertEqual(ref.remap_saturation,.65)
    def test_reference_rules_are_opt_in(self):
        self.assertEqual(VoxelLighting.from_rules(IniParser(data='')).mode,'retail')
        p=VoxelLighting.from_rules(IniParser(data='[AudioVisual]\nChronoStormVoxelLighting=reference\nChronoStormRGB565=yes'))
        self.assertEqual(p.mode,'reference')
        self.assertTrue(p.rgb565)
    def test_remap_keeps_other_indices_unchanged(self):
        pal=[(i,i,i) for i in range(256)]
        a=remap_palette(pal,(0,0,255),saturation=.65)
        self.assertEqual(a[:16],pal[:16]);self.assertEqual(a[32:],pal[32:])
        self.assertEqual(a[31][2],255)
        self.assertGreater(a[31][0],0)
    def test_rgb565_endpoints_and_neutral_quantization(self):
        self.assertEqual(rgb565_palette([(0,0,0),(255,255,255),(127,127,127)]),
                         ((0,0,0),(255,255,255),(123,125,123)))
        self.assertEqual(rgb565_palette([(200,200,200)],(0,512,256))[0][:2],(0,255))

if __name__=='__main__': unittest.main()
