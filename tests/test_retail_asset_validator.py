import struct
import unittest
from tools.retail_asset_validator import identify, Audit


class ValidatorTests(unittest.TestCase):
    def test_format_candidates(self):
        self.assertEqual(identify(b'Voxel Animation'+bytes(100)), 'VXL')
        self.assertEqual(identify(struct.pack('<4I',1,1,60,30)), 'TMP')
        self.assertEqual(identify(bytes(16)+struct.pack('<2I',1,1)+b'body'+bytes(12+48)), 'HVA')
        self.assertIsNone(identify(b'not a sprite'))
        header=struct.pack('<4H',0,2,1,1)
        row=struct.pack('<4HI4sII',0,0,2,1,1,bytes(4),0,32)
        self.assertEqual(identify(header+row+bytes((2,3))), 'SHP')

    def test_audit_continues_after_failure(self):
        a=Audit()
        def bad():
            raise ValueError('broken')
        self.assertEqual(a.check('SHP','bad',bad),(False,None))
        self.assertEqual(a.check('SHP','good',lambda:7),(True,7))
        self.assertEqual(a.counts['SHP_checked'],2)
        self.assertEqual(a.counts['SHP_failed'],1)
        self.assertEqual(a.failures[0]['name'],'bad')

    def test_decode_only_shp(self):
        from parsers.shp_parser import ShpParser
        header=struct.pack('<4H',0,2,1,1)
        row=struct.pack('<4HI4sII',0,0,2,1,1,bytes(4),0,32)
        sprite=ShpParser(header+row+bytes((2,3)),[],render=False)
        self.assertEqual(sprite.raw_frames,[bytes((2,3))])
        self.assertEqual(sprite.frames,[])


if __name__=='__main__':
    unittest.main()
