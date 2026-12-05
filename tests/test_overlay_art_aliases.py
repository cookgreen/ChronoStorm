import unittest
from types import SimpleNamespace
from unittest.mock import patch
from parsers.ini_parser import IniParser
from game.world.stock_art import StockArt, sprite_candidates


class OverlayArtAliasTests(unittest.TestCase):
    def setUp(self):
        self.registry = SimpleNamespace(
            rules=IniParser(data="""[OverlayTypes]
1=BRIDGE1
2=BRIDGE2
3=TIB2_01
4=GEM01
[BRIDGE1]
Image=BRIDGE
[BRIDGE2]
Image=BRIDGE
[TIB2_01]
Image=TIB01
Tiberium=yes
[GEM01]
Tiberium=yes
"""),
            art=IniParser(data="""[BRIDGE]
Theater=yes
[TIB01]
Theater=yes
[GEM01]
Theater=yes
"""),
        )

    def test_retail_rules_aliases_resolve_theater_art(self):
        for logical, expected in [('BRIDGE1','bridge.urb'),
                                  ('BRIDGE2','bridge.urb'),
                                  ('TIB2_01','tib01.urb'),
                                  ('GEM01','gem01.urb')]:
            with self.subTest(logical=logical):
                self.assertEqual(sprite_candidates(self.registry, logical, 'urb')[0], expected)

    def test_art_image_alias_after_rules_alias(self):
        self.registry.art = IniParser(data='[BRIDGE]\nImage=BRIDGEX\nTheater=yes')
        self.assertEqual(sprite_candidates(self.registry,'BRIDGE1','sno'),
                         ('bridgex.sno','bridgex.shp'))

    def test_unaliased_theater_object_still_resolves(self):
        self.assertEqual(sprite_candidates(self.registry,'TREE16','urb'),
                         ('tree16.shp','tree16.urb'))

    def test_shared_aliases_and_map_ore_loading(self):
        assets = SimpleNamespace(get_file=lambda name: b'fixture' if name in
                                 ('bridge.urb','tib01.urb','gem01.urb') else None)
        stock = StockArt(assets,self.registry,[], 'urb')
        data = SimpleNamespace(
            overlays={(0,0):0,(0,1):1,(1,0):2,(1,1):3},
            overlay_frames={(0,0):0,(0,1):1,(1,0):2,(1,1):1},
            terrain_objects={}, tiles={}, normalize=lambda x,y:(x,y))
        world = SimpleNamespace(static_art=[])
        frames = [object(),object(),object()]
        with patch('game.world.stock_art.ShpParser', return_value=SimpleNamespace(
                frames=frames,rle_tail_pixels=0)) as parser:
            ore,missing = stock.attach(world,data)
        self.assertEqual(missing,[])
        self.assertEqual(ore,{(1,0):75,(1,1):50})
        self.assertEqual(len(world.static_art),4)
        self.assertEqual(parser.call_count,3)
        self.assertIs(world.static_art[1][1],frames[1])

    def test_missing_alias_is_still_reported(self):
        stock=StockArt(SimpleNamespace(get_file=lambda name:None),self.registry,[],'urb')
        with self.assertRaisesRegex(FileNotFoundError,r'bridge\.urb'):
            stock.sprite('BRIDGE1')


if __name__ == '__main__':
    unittest.main()
