import unittest,hashlib,struct
from types import SimpleNamespace as NS
from engine.rendering.fixed_voxel import FixedCell, fixed8, packed_xy,packed_advance,split_advance,cursor_address,stencil_pair,wins,shadow_column_points,screen_stencil
from engine.rendering.native_palette import scale16,brightness_row,palette_word,combined_palette
from engine.rendering.voxel_lighting import VoxelLighting
from parsers.ini_parser import IniParser

class FixedVoxelTests(unittest.TestCase):
    def test_packed_vs_split_carry(self):
        self.assertEqual(fixed8(-.1),-25)
        p=packed_advance(packed_xy(65535,256),1,0)
        self.assertEqual(p,packed_xy(0,257))
        self.assertEqual(split_advance((65535,256,0),(1,0,0)),(0,256,0))
        self.assertEqual(cursor_address(0x1234,0x5678),0x5612)
        self.assertEqual(stencil_pair(0xff00,0x1200),(0x12ff,0x1300))
        with self.assertRaises(ValueError): stencil_pair(65535,65535)
    def test_quarter_pixel_recovers_thin_cell(self):
        c=FixedCell(((.2,0,0),(0,.2,0),(0,0,.2)))
        rows=list(c.samples(2.25,2.25,1,6,6))
        self.assertEqual([(x,y,p) for x,y,d,p in rows],[(2,2,0)])
        self.assertFalse(wins(0,100,1,0))
        self.assertTrue(wins(1,0,0,100))
        self.assertFalse(wins(1,100,1,100))
    def test_selected_limb_flattened_once(self):
        limb=NS(size=(2,2,4),minimum=(0,0,-1),maximum=(2,2,3),voxels=((0,0,0,1,0),(0,0,3,1,0),(1,0,1,1,0)))
        self.assertEqual(list(shadow_column_points(limb)),[(.5,.5,-1),(1.5,.5,-1)])
        self.assertEqual(list(screen_stencil(5.5,3.3,6,6)),[(5,3)])
    def test_new_modes_opt_in(self):
        p=VoxelLighting.from_rules(IniParser(data='[AudioVisual]\nChronoStormVoxelRaster=fixed\nChronoStormNative565=yes'))
        self.assertEqual(p.raster,'fixed');self.assertTrue(p.native565)
        self.assertEqual(VoxelLighting().raster,'ordered')
        self.assertFalse(VoxelLighting().native565)
    def test_palette_observation_hashes(self):
        # Hashes of generated synthetic RGB565 tables from VERA20K's
        # tools/palette_oracle/fixtures/provenance.json. No fixture bytes copied.
        cases=[
            (53,(1000,1000,1000),False,False,'0729714b6dca528374cd33c6100d57a780d8869dcd5f678bb4e7f03c30614039'),
            (53,(992,768,512),False,False,'5a3ce251598eb8c992927deee93750d9da7b78b859dbfd42b4b415cf6ff6e2c6'),
            (27,(512,640,768),False,False,'32a6e84ab19b56a8681df3f4084e1864695ec47bdf36ce72b94c66787bda9ffb'),
            (53,(2000,1,1999),False,False,'d7f2aaf7ebf4fbaa61aa75795ea37f086d73437968c18e325c3ac16fd01d189a'),
            (53,(1000,1000,1000),True,False,'befa861bf569f3f6dbd1abecc9d97ea8c20b4688990201f53f9d40a9c581e449'),
            (53,(992,768,512),True,False,'2c3c3d0cd270de4d2d9db83bdb13d06a1ca25778070618e186c44fba5033ec60'),
            (1,(1000,1000,1000),True,False,'731e3441c59bc4e653b7836aaf94d1b79078f7c8643378100083db18fdff3361'),
            (1,(1000,1000,1000),False,True,'43941343846cd5916b20218a5f3d58d1de809e221d5258835fe260752d02ed43'),
            (53,(1000,1000,1000),False,True,'5bd1944f57545ed275681d8c7805604ae0b982552c452cfd596faf997afd11ff')]
        for n,rgb,house,plain,expected in cases:
            with self.subTest(n=n,rgb=rgb,house=house,plain=plain):
                scales=(65536,)*3 if plain else tuple(map(scale16,rgb))
                data=b''.join(struct.pack('<H',palette_word((i,i*73%256,255-i),i,row,scales,n,house=house,plain=plain)) for row in range(n) for i in range(256))
                self.assertEqual(hashlib.sha256(data).hexdigest(),expected)
        self.assertEqual(brightness_row(1000),26)
        self.assertEqual(scale16(1000),65535)
    def test_environment_palette_cache(self):
        p=tuple((i,i,i) for i in range(256))
        a=combined_palette(p,(128,128,128))
        self.assertIs(a,combined_palette(p,(128,128,128)))
        self.assertEqual(a[255][0],123)
        self.assertEqual(a[250],(255,251,255))

if __name__=='__main__': unittest.main()
