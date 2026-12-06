"""RB01 synthetic compatibility tests; no retail assets required."""
import base64
import struct
import unittest
from parsers.map_cells import (CELL_COUNT, OverlayLayers, cell_index, cell_from_index,
                               encode_cell, decode_cell, world_center, in_map_diamond)
from parsers.map_parser import MapData, RECORD
from parsers.map_pack import lcw_decode, decode_pack


def block(data, size):
    return struct.pack('<HH', len(data), size) + data


def section(name, packed):
    s = base64.b64encode(packed).decode()
    return '['+name+']\n' + '\n'.join(f'{i//40+1}={s[i:i+40]}' for i in range(0,len(s),40))+'\n'


def fixture(records=None, trailer=b'\0'*4, extra='', types=None, states=None):
    if records is None:
        records=[(8,9,65535,7,2,0),(9,9,42,3,1,0)]
    raw=b''.join(RECORD.pack(*r) for r in records)+trailer
    compressed=bytes([17+len(raw)])+raw+b'\x11\0\0'
    result='[Map]\nSize=0,0,20,30\nLocalSize=2,3,16,24\nTheater=SNOW\n'+section('IsoMapPack5',block(compressed,len(raw)))+extra
    for name, plane in [('OverlayPack',types),('OverlayDataPack',states)]:
        if plane is not None:
            result+=section(name,pack_plane(plane))
    return result


def pack_plane(raw):
    out=bytearray()
    for start in range(0,len(raw),8192):
        chunk=raw[start:start+8192]
        # Encode literal runs (including bytes equal to the terminator).
        cmd=b''.join(bytes([0x80+len(chunk[i:i+63])])+chunk[i:i+63] for i in range(0,len(chunk),63))+b'\x80'
        out+=block(cmd,len(chunk))
    return bytes(out)


class CellTests(unittest.TestCase):
    def test_storage_roundtrip(self):
        for y in range(512):
            for x in (0,1,255,511):
                self.assertEqual(cell_from_index(cell_index(x,y)),(x,y))
    def test_no_alias(self):
        for c in [(-1,1),(512,0),(0,-1),(0,512)]:
            with self.assertRaises(ValueError): cell_index(*c)
    def test_bad_index(self):
        for i in (-1,CELL_COUNT):
            with self.assertRaises(ValueError): cell_from_index(i)
    def test_ini_roundtrip(self):
        for c in [(0,0),(100,150),(511,511)]:
            self.assertEqual(decode_cell(encode_cell(*c)),c)
    def test_bad_ini(self):
        for v in (-1,512,999,512000):
            with self.assertRaises(ValueError): decode_cell(v)
    def test_world_center(self):
        self.assertEqual(world_center(100,150),(25728,38528))
    def test_diamond(self):
        self.assertTrue(in_map_diamond(11,10,20,30))
        self.assertFalse(in_map_diamond(10,10,20,30))
        self.assertFalse(in_map_diamond(25,5,20,30))
        self.assertFalse(in_map_diamond(41,40,20,30))


class OverlayTests(unittest.TestCase):
    def test_missing_plane(self):
        layer=OverlayLayers()
        self.assertTrue(layer.at(0,0).empty)
        self.assertEqual(layer.at(0,0).data,0)
        self.assertEqual(layer.project([(0,0)],'types'),{})
    def test_bad_size(self):
        with self.assertRaises(ValueError): OverlayLayers(b'bad')
    def test_raw_off_terrain(self):
        a=bytearray([255])*CELL_COUNT;b=bytearray(CELL_COUNT)
        a[cell_index(8,9)]=0x18;b[cell_index(8,9)]=7
        a[cell_index(511,511)]=0xee;b[cell_index(511,511)]=31
        m=MapData(fixture(types=a,states=b))
        self.assertEqual(m.overlays,{(8,9):0x18,(9,9):255})
        self.assertEqual(m.overlay_frames,{(8,9):7,(9,9):0})
        self.assertEqual(m.overlay_at(511,511).type_id,0xee)
        self.assertEqual(m.overlay_at(511,511).data,31)
        self.assertEqual(m.overlay_planes.nonempty_count(),2)
        self.assertIn('1 nonempty overlay cells outside loaded terrain',m.diagnostics)
    def test_type_zero_valid(self):
        a=bytearray([255])*CELL_COUNT;a[0]=0
        self.assertFalse(OverlayLayers(a).at(0,0).empty)
    def test_partial(self):
        m=MapData(fixture(types=bytes([255])*CELL_COUNT))
        self.assertEqual(m.overlay_frames,{})
        self.assertEqual(m.overlay_at(8,9).data,0)
        self.assertTrue(any('Only one overlay' in s for s in m.diagnostics))
    def test_data_only(self):
        b=bytearray(CELL_COUNT);b[cell_index(8,9)]=19
        m=MapData(fixture(states=b))
        self.assertEqual(m.overlays,{})
        self.assertTrue(m.overlay_at(8,9).empty)
        self.assertEqual(m.overlay_at(8,9).data,19)
    def test_short_layer(self):
        with self.assertRaisesRegex(ValueError,'512x512'): MapData(fixture(types=b'\xff'*8192))


class MapTests(unittest.TestCase):
    def test_retail_clear_marker(self):
        m=MapData(fixture())
        self.assertEqual(m.serialized_tiles[(8,9)],(65535,7))
        self.assertEqual((m.tiles[8,9].index,m.tiles[8,9].subtile,m.tiles[8,9].height),(0,0,2))
        self.assertEqual(m.serialized_tiles[(9,9)],(42,3))
    def test_normalized_roundtrip(self):
        m=MapData(fixture())
        self.assertEqual(m.denormalize(*m.normalize(9,9)),(9,9))
        self.assertEqual(m.raw_cell_center(8,9),(2176,2432))
        self.assertEqual((m.cols,m.rows),(2,1))
    def test_duplicate(self):
        m=MapData(fixture(records=[(8,9,1,0,0,0),(8,9,2,1,1,0)]))
        self.assertEqual(m.duplicate_tiles,1)
        self.assertEqual(m.tiles[8,9].index,2)
    def test_negative_record(self):
        with self.assertRaisesRegex(ValueError,'512x512'): MapData(fixture(records=[(-1,1,1,0,0,0)]))
    def test_invalid_trailer(self):
        with self.assertRaisesRegex(ValueError,'Incomplete'): MapData(fixture(trailer=b'\x01\0\0\0'))
    def test_trailer_preserved(self):
        self.assertEqual(MapData(fixture()).iso_trailer,bytes(4))
        self.assertEqual(MapData(fixture(trailer=b'')).iso_trailer,b'')
    def test_waypoint_stock_range(self):
        m=MapData(fixture(extra='[Waypoints]\n0=9008\n1=0\n2=9512\n100=9009\n101=9008\n'))
        self.assertEqual(m.waypoints,{0:(8,9),100:(9,9)})
        self.assertEqual(len(m.diagnostics),3)
    def test_existing_placements(self):
        m=MapData(fixture(extra='[Infantry]\n0=House,E2,256,8,9,0,Guard,0\n[Terrain]\n9009=TREE01\n'))
        self.assertEqual(m.placements[0].identifier,'E2')
        self.assertEqual(m.terrain_objects,{(9,9):'TREE01'})
    def test_bad_terrain_tag(self):
        m=MapData(fixture(extra='[Terrain]\n9512=TREE01\n9009=TREE02\n'))
        self.assertEqual(m.terrain_objects,{(9,9):'TREE02'})
    def test_bad_lcw(self):
        with self.assertRaises(ValueError): lcw_decode(b'\x00\x01\x80',3)
    def test_pack_limit(self):
        with self.assertRaises(ValueError):
            decode_pack({'1':base64.b64encode(block(b'x',10)).decode()},lambda d,n:d,limit=9)


if __name__=='__main__':
    unittest.main()
