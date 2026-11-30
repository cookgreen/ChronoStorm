import base64
import struct
import tempfile
import unittest
from pathlib import Path
from engine.asset_manager import AssetManager
from engine.map_catalog import discover_maps,load_catalog,packet_index
from engine.resource_layout import archive_paths
from parsers.mix_parser import ra2_crc
from parsers.csf_parser import parse_csf
from parsers.map_parser import MapData


def mix_bytes(entries):
    index=b'';body=b''
    for name,data in entries.items():
        index+=struct.pack('<iII',ra2_crc(name),len(body),len(data))
        body+=data
    return struct.pack('<HI',len(entries),len(body))+index+body

def map_bytes(name='Name:Test',theater='TEMPERATE',two=True):
    raw=struct.pack('<HHIBBB',1,1,0,0,0,0)+struct.pack('<HHIBBB',2,2,0,0,0,0)
    packed=bytes([17+len(raw)])+raw+b'\x11\x00\x00'
    encoded=base64.b64encode(struct.pack('<HH',len(packed),len(raw))+packed).decode()
    return (f'[Basic]\nName={name}\nGameMode=standard\n[Map]\nSize=0,0,40,50\nTheater={theater}\n'
            '[Waypoints]\n0=1001\n'+('1=2002\n' if two else '')+
            '[IsoMapPack5]\n1='+encoded+'\n').encode()

def csf_bytes():
    label=b'Name:Test';value='测试地图'.encode('utf-16-le')
    return b' FSC'+struct.pack('<5I',3,1,1,0,0)+b' LBL'+struct.pack('<II',1,len(label))+label+b'WRTS'+struct.pack('<I',len(value)//2)+bytes(c^255 for c in value)+struct.pack('<I',3)+b'abc'


class CatalogTests(unittest.TestCase):
    def test_csf_and_truncation(self):
        self.assertEqual(parse_csf(csf_bytes()),{'name:test':'测试地图'})
        with self.assertRaises(ValueError): parse_csf(csf_bytes()[:-1])

    def test_packet_index(self):
        data=b'[MultiMaps]\n1=sample\n[ sample ]\nDescription=Name:Test\nMaxPlayers=4\n'
        self.assertEqual(packet_index(data)[ra2_crc('sample.map')][0],'sample.map')

    def test_catalog_and_exact_archive_read(self):
        a=AssetManager()
        ra=map_bytes()
        yr=map_bytes('YR version','SNOW')
        unknown=map_bytes('Unindexed map')
        pkt=b'[MultiMaps]\n1=sample\n[sample]\nDescription=Name:Test\nMinPlayers=2\nMaxPlayers=4\nGameMode=standard,navalwar\n'
        try:
            a.mount_from_bytes(mix_bytes({'sample.map':ra,'mystery.map':unknown,
                 'solo.map':map_bytes(two=False),'noise.bin':b'x'*200,'missions.pkt':pkt,'ra2.csf':csf_bytes()}),'multi.mix')
            a.mount_from_bytes(mix_bytes({'sample.map':yr}),'multimd.mix')
            with tempfile.TemporaryDirectory() as d:
                maps,warnings=discover_maps(a,d,'ra2')
                self.assertEqual(len(maps),2)
                named=next(m for m in maps if m.filename=='sample.map')
                self.assertEqual(named.name,'测试地图')
                self.assertEqual((named.width,named.height,named.max_players),(40,50,4))
                self.assertEqual(named.modes,('standard','navalwar'))
                self.assertEqual(a.read_map_reference(named.reference),ra)
                self.assertEqual(len(MapData(a.read_map_reference(named.reference)).tiles),2)
                self.assertTrue(any(m.filename=='' for m in maps))
                maps,warnings=discover_maps(a,d,'yr')
                self.assertEqual(len(maps),3)
                selected=next(m for m in maps if m.archive=='multimd.mix')
                self.assertEqual(a.read_map_reference(selected.reference),yr)
                self.assertEqual(selected.theater,'SNOW')
        finally: a.close()

    def test_loose_multiplayer_archives(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/'ra2.mix').write_bytes(mix_bytes({'other.bin':b'1'}))
            (p/'ra2md.mix').write_bytes(mix_bytes({'othermd.bin':b'2'}))
            (p/'MULTI.MIX').write_bytes(mix_bytes({'sample.map':map_bytes()}))
            (p/'multimd.mix').write_bytes(mix_bytes({'samplemd.map':map_bytes('YR map')}))
            self.assertIn('MULTI.MIX',[f.name for f in archive_paths(d,'ra2')])
            self.assertIn('multimd.mix',[f.name for f in archive_paths(d,'yr')])
            entries,warnings=load_catalog(d,'yr')
            self.assertEqual({m.archive for m in entries},{'multi.mix','multimd.mix'})

if __name__=='__main__': unittest.main()
