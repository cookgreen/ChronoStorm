import tempfile
import unittest
from pathlib import Path
from parsers.ini_parser import IniParser
from game.entities.type_registry import TypeRegistry
from game.entities.animation import Sequence


RULES = """[InfantryTypes]
0=E1
1=E2
2=MISSING
[VehicleTypes]
0=TANK
[BuildingTypes]
0=POWER
[AircraftTypes]
0=PLANE
[E1]
Name=GI
Image=GIART
Strength=125
Speed=4
Cost=200
TechLevel=1
Owner=Americans,British
Prerequisite=BARRACKS,POWER
Primary=Rifle
[E2]
Strength=bad
[TANK]
Strength=400
[POWER]
Cost=800
[PLANE]
Speed=12
"""
ART = """[GIART]
Image=GI
Sequence=GISeq
[GISeq]
Ready=0,1,1
Walk=8,6,6
[E2]
Sequence=Invalid
[Invalid]
Walk=8,0,6
[TANK]
Voxel=yes
[POWER]
Foundation=2x3
"""


class FakeAssets:
    def __init__(self, files):
        self.files = files

    def get_file(self, name):
        return self.files.get(name)


class IniTests(unittest.TestCase):
    def test_case_and_comments(self):
        p = IniParser(data=b'[Section]\nKey=One;comment\n[SECTION]\nkEY=Two=2\n[Section]\nKey=Last\n')
        self.assertEqual(p.get_string('section', 'KEY'), 'Last')
        self.assertEqual(len(p.sections), 1)

    def test_encoding(self):
        for payload in ('[A]\nName=caf\u00e9'.encode('cp1252'),
                        '[A]\nName=caf\u00e9'.encode('utf-16'),
                        '[A]\nName=caf\u00e9'.encode('utf-8-sig')):
            self.assertEqual(IniParser(data=payload).get_string('a', 'name'), 'caf\u00e9')

    def test_typed_getters(self):
        p = IniParser(data=b'[A]\nFlag=yes\nNum=2\nBad=oops\n')
        self.assertTrue(p.get_bool('a', 'flag'))
        self.assertEqual(p.get_int('a', 'num'), 2)
        self.assertEqual(p.get_int('a', 'bad', 9), 9)

    def test_loose_priority(self):
        with tempfile.TemporaryDirectory() as root:
            assets = FakeAssets({'rules.ini': b'[A]\nX=mix'})
            self.assertEqual(IniParser.load('rules.ini', assets, root).get_string('a', 'x'), 'mix')
            Path(root, 'rules.ini').write_bytes(b'[A]\nX=loose')
            self.assertEqual(IniParser.load('rules.ini', assets, root).get_string('a', 'x'), 'loose')
            with self.assertRaises(FileNotFoundError):
                IniParser.load('absent.ini', assets, root)


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.registry = TypeRegistry(IniParser(data=RULES), IniParser(data=ART))

    def test_categories(self):
        self.assertEqual(len(self.registry.types), 5)
        self.assertEqual(len(self.registry.by_category('infantry')), 2)
        self.assertEqual(self.registry.get('plane').category, 'aircraft')

    def test_fields(self):
        t = self.registry.get('e1')
        self.assertEqual((t.name, t.strength, t.speed, t.cost, t.tech_level), ('GI',125,4,200,1))
        self.assertEqual(t.owners, ('Americans','British'))
        self.assertEqual(t.prerequisite, ('BARRACKS','POWER'))
        self.assertEqual(t.primary, 'Rifle')

    def test_art_alias_and_sequences(self):
        t = self.registry.get('E1')
        self.assertEqual(t.image, 'GI')
        self.assertEqual(t.walk, Sequence(8,6,6))
        self.assertEqual(t.ready, Sequence())

    def test_voxel_and_foundation(self):
        self.assertTrue(self.registry.get('tank').voxel)
        self.assertEqual(self.registry.get('power').foundation, (2,3))

    def test_invalid_fields(self):
        t = self.registry.get('E2')
        self.assertEqual(t.strength, 100)
        self.assertIsNone(t.walk)
        with self.assertRaises(KeyError):
            self.registry.get('MISSING')

    def test_load_from_assets(self):
        with tempfile.TemporaryDirectory() as root:
            registry = TypeRegistry.load(FakeAssets({'rules.ini':RULES.encode(), 'art.ini':ART.encode()}), root)
            self.assertEqual(len(registry.types), 5)


if __name__ == '__main__':
    unittest.main()
