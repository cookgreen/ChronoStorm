import base64
import struct
import unittest
from types import SimpleNamespace
from game.world.stock_setup import StockSetup,valid_starts,assign_starts,elimination,owner_color
from parsers.map_preview import read_preview

def preview_fixture(raw,rect='0,0,2,1'):
    block=bytes([17+len(raw)])+raw+b'\x11\x00\x00'
    pack=base64.b64encode(struct.pack('<HH',len(block),len(raw))+block).decode()
    return f'[Preview]\nSize={rect}\n[PreviewPack]\n1={pack}\n'.encode()

class LobbyTests(unittest.TestCase):
    def test_embedded_preview(self):
        pixels=bytes([255,0,0,0,255,0])
        p=read_preview(preview_fixture(pixels))
        self.assertEqual((p.width,p.height,p.pixels),(2,1,pixels))
        self.assertIsNone(read_preview(b'[Basic]\nName=Test'))
        with self.assertRaises(ValueError): read_preview(preview_fixture(pixels,'0,0,3,1'))
        with self.assertRaises(ValueError): read_preview(preview_fixture(pixels,'0,0,9999,9999'))

    def test_valid_waypoints(self):
        data=SimpleNamespace(waypoints={0:(10,10),1:(20,20),2:(10,10),3:(100,100),98:(20,20)},
            tiles={(10,10):None,(20,20):None},normalize=lambda x,y:(x-10,y-10))
        self.assertEqual(valid_starts(data),{0:(0,0),1:(10,10)})

    def test_multi_house_roster(self):
        starts={0:(0,0),1:(20,0),2:(0,20),3:(20,20)}
        roster=assign_starts(starts,StockSetup('Allied',2,3,10000,'hard'))
        self.assertEqual(roster[0],('Allied',(0,20)))
        self.assertEqual(roster[1],('Soviet',(20,0)))
        self.assertEqual(len(set(c for _,c in roster)),4)
        self.assertEqual(len(set(owner_color(o) for o,_ in roster)),4)
        with self.assertRaises(ValueError): assign_starts(starts,StockSetup(opponents=4))
        with self.assertRaises(ValueError): assign_starts(starts,StockSetup(spawn=7))
        with self.assertRaises(ValueError): assign_starts(starts,StockSetup(opponents=3),max_players=2)

    def test_elimination(self):
        w=SimpleNamespace(units=[SimpleNamespace(owner='Allied',health=5),SimpleNamespace(owner='Soviet:2',health=5)],buildings=[])
        self.assertEqual(elimination(w,'Allied',['Soviet','Soviet:2']),'playing')
        w.units[1].health=0
        self.assertEqual(elimination(w,'Allied',['Soviet','Soviet:2']),'victory')
        w.units[0].health=0
        self.assertEqual(elimination(w,'Allied',['Soviet','Soviet:2']),'draw')

    def test_invalid_settings(self):
        for kwargs in ({'credits':499},{'opponents':0},{'spawn':8},{'faction':'Yuri'},{'difficulty':'invalid'}):
            with self.assertRaises(ValueError): StockSetup(**kwargs)

if __name__=='__main__': unittest.main()
