import base64
import struct
import unittest

from parsers.map_pack import decode_pack, lcw_decode, lzo_decode
from parsers.map_parser import MapData, RECORD
from parsers.tmp_parser import TmpParser, diamond_rows


def pack_block(data, size):
    return struct.pack('<HH', len(data), size) + data


def numbered(data):
    text = base64.b64encode(data).decode('ascii')
    return {str(i//20+1): text[i:i+20] for i in range(0,len(text),20)}


def section(name, values):
    return '['+name+']\n'+'\n'.join(k+'='+v for k,v in values.items())+'\n'


def literal_lzo(raw):
    assert 4 <= len(raw) <= 238
    return bytes([17+len(raw)]) + raw + b'\x11\0\0'


def map_text():
    raw = RECORD.pack(8,9,5,2,1,0)+RECORD.pack(9,9,7,0,0,0)+bytes(4)
    chunks = pack_block(literal_lzo(raw), len(raw))
    overlay = pack_block(b'\xfe'+struct.pack('<H',8192)+b'\xff\x80',8192)*32
    return ('[Basic]\nName=Synthetic map\n[Map]\nSize=0,0,20,30\n'
            'LocalSize=2,3,16,24\nTheater=TEMPERATE\n[Waypoints]\n0=9008\n'
            '[Infantry]\n0=House,E2,256,8,9,0,Guard,0\n'
            '[Terrain]\n9009=TREE01\n' +
            section('IsoMapPack5',numbered(chunks)) +
            section('OverlayPack',numbered(overlay)))


class PackTests(unittest.TestCase):
    def test_number_order(self):
        data = b'abcdefghijklmno'*3
        block = pack_block(data,len(data))
        values = numbered(block)
        self.assertEqual(decode_pack(dict(reversed(list(values.items()))),lambda d,n:d),data)

    def test_truncated_block(self):
        with self.assertRaises(ValueError):
            decode_pack(numbered(struct.pack('<HH',20,20)+b'x'),lambda d,n:d)

    def test_limit(self):
        with self.assertRaises(ValueError):
            decode_pack(numbered(pack_block(b'x',10)),lambda d,n:d,limit=9)

    def test_lzo_literal(self):
        try:
            result = lzo_decode(literal_lzo(b'ChronoStorm'),11)
        except RuntimeError as exc:
            self.skipTest(str(exc))
        self.assertEqual(result,b'ChronoStorm')

    def test_lcw_fill_literal_copy(self):
        encoded = b'\x83abc\x00\x03\xfe\x03\x00z\x80'
        self.assertEqual(lcw_decode(encoded,9),b'abcabczzz')

    def test_lcw_reject_invalid_reference(self):
        with self.assertRaises(ValueError):
            lcw_decode(b'\x00\x01\x80',3)


class MapTests(unittest.TestCase):
    def test_map_fixture(self):
        try:
            data = MapData(map_text())
        except RuntimeError as exc:
            self.skipTest(str(exc))
        self.assertEqual(data.size,(0,0,20,30))
        self.assertEqual(data.local_size,(2,3,16,24))
        self.assertEqual((data.cols,data.rows),(2,1))
        self.assertEqual(data.normalize(8,9),(0,0))
        self.assertEqual(data.tiles[8,9].subtile,2)
        self.assertEqual(data.tiles[8,9].height,1)
        self.assertEqual(data.waypoints[0],(8,9))
        self.assertEqual(data.placements[0].identifier,'E2')
        self.assertEqual(data.terrain_objects[9,9],'TREE01')
        self.assertEqual(data.overlays[8,9],255)

    def test_missing_pack(self):
        with self.assertRaises(ValueError):
            MapData('[Map]\nSize=0,0,1,1\n')


class TmpTests(unittest.TestCase):
    def test_diamond(self):
        rows = list(diamond_rows(bytes(900)))
        self.assertEqual(sum(len(row) for _,_,row in rows),900)
        self.assertEqual((rows[0][0],len(rows[0][2])),(28,4))
        self.assertEqual(len(rows[14][2]),60)
        self.assertEqual(len(rows[-1][2]),4)

    def test_cell_with_extra(self):
        header = bytearray(52)
        struct.pack_into('<iiIIIiiII',header,0,0,0,952,0,0,-2,-4,2,2)
        header[36]=1
        header[40:43]=bytes([1,9,3])
        data = struct.pack('<IIIII',1,1,60,30,20)+header+bytes([2])*900+b'abcd'
        tile = TmpParser(data).cells[0]
        self.assertEqual((tile.height,tile.land,tile.slope),(1,9,3))
        self.assertEqual(tile.extra,b'abcd')
        self.assertEqual(tile.extra_offset,(-2,-4))
        self.assertEqual(len(tile.pixels),900)

    def test_truncated_tmp(self):
        with self.assertRaises(ValueError):
            TmpParser(struct.pack('<IIIII',1,1,60,30,20))


if __name__ == '__main__':
    unittest.main()
