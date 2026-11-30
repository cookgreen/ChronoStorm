import ctypes
import ctypes.util
import random
import unittest
from types import SimpleNamespace
from parsers.lzo1x import decode_lzo1x
from game.entities.faction_palette import faction_palette
from game.world.stock_scenario import flat_terrain, free_origins
from game.world.economy import House,BuildSpec

class LzoTests(unittest.TestCase):
    def test_literals_and_bounds(self):
        raw=bytes([22])+b'hello'+bytes([17,0,0])
        self.assertEqual(decode_lzo1x(raw,5),b'hello')
        for invalid,size in ((raw,4),(raw[:-1],5),(raw+b'X',5),(b'',0)):
            with self.assertRaises(ValueError): decode_lzo1x(invalid,size)

    def test_against_native_compressor(self):
        name=ctypes.util.find_library('lzo2')
        if not name: self.skipTest('Native reference compressor not installed')
        lib=ctypes.CDLL(name)
        compress=lib.lzo1x_1_compress
        compress.argtypes=[ctypes.c_void_p,ctypes.c_size_t,ctypes.c_void_p,ctypes.POINTER(ctypes.c_size_t),ctypes.c_void_p]
        compress.restype=ctypes.c_int
        rng=random.Random(8675)
        cases=[b'',b'a',b'a'*8192,bytes(range(256))*32,bytes(rng.randrange(256) for _ in range(8192))]
        block=bytes(rng.randrange(256) for _ in range(20000))
        cases.append(block+block)
        for n in (4,15,18,19,32,128,1000,4096,8192):
            cases.append(bytes(rng.randrange(8) for _ in range(n)))
        for raw in cases:
            with self.subTest(size=len(raw)):
                src=ctypes.create_string_buffer(raw)
                dst=ctypes.create_string_buffer(len(raw)+len(raw)//16+100)
                length=ctypes.c_size_t(len(dst));work=ctypes.create_string_buffer(1024*1024)
                self.assertEqual(compress(src,len(raw),dst,ctypes.byref(length),work),0)
                self.assertEqual(decode_lzo1x(dst.raw[:length.value],len(raw)),raw)

class RestorationTests(unittest.TestCase):
    def test_clear_terrain(self):
        atlas=SimpleNamespace(cell=lambda i,j:SimpleNamespace(land=0))
        data=flat_terrain(atlas,8)
        self.assertEqual(len(data.tiles),64)
        self.assertEqual(data.tiles[7,7].index,0)
        with self.assertRaises(ValueError): flat_terrain(SimpleNamespace(cell=lambda i,j:None))

    def test_placement_respects_ore_and_footprints(self):
        m=SimpleNamespace(tiles={(x,y):None for x in range(5) for y in range(5)},
                          contains=lambda c:0<=c[0]<5 and 0<=c[1]<5,height_at=lambda x,y:0)
        w=SimpleNamespace(map=m,units=[],blocked_cells=lambda:{(1,1)})
        cells=list(free_origins(w,(2,2),(0,0),ore={(2,2)}))
        self.assertNotIn((0,0),cells)
        self.assertNotIn((4,4),cells)
        self.assertTrue(cells)

    def test_remap_only_reserved_indices(self):
        original=[(i,i,i) for i in range(256)]
        red=faction_palette(original,'Soviet');blue=faction_palette(original,'Allied')
        self.assertNotEqual(red[30],blue[30])
        self.assertEqual(red[:16],original[:16])
        self.assertEqual(blue[32:],original[32:])

    def test_stock_prerequisites(self):
        h=House('Soviet',prerequisite_groups={'tech':('natech','gatech')})
        h.buildings.append(SimpleNamespace(build_spec=BuildSpec('NATECH','building',1,1)))
        self.assertTrue(h.meets(BuildSpec('TEST','vehicle',1,1,prerequisites=('TECH',))))
        self.assertFalse(h.meets(BuildSpec('TEST','vehicle',1,1,prerequisites=('PROC',))))

if __name__=='__main__': unittest.main()
