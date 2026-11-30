import unittest
from types import SimpleNamespace
from parsers.ini_parser import IniParser
from game.world.stock_art import StockArt


class StockOreDetectionTests(unittest.TestCase):
    def test_gem_overlay_becomes_mineable_ore(self):
        rules = IniParser(data='[OverlayTypes]\n1=GEM01\n[GEM01]\nGem=yes\n')
        registry = SimpleNamespace(
            rules=rules,
            art=SimpleNamespace(section=lambda name: {})
        )
        stock = StockArt(SimpleNamespace(), registry, [], 'tem')
        stock.sprite = lambda identifier: [object()]
        data = SimpleNamespace(
            overlays={(4, 7): 0},
            overlay_frames={(4, 7): 2},
            terrain_objects={},
            tiles={(4, 7): object()},
            normalize=lambda x, y: (x, y),
        )
        world = SimpleNamespace(static_art=[])
        ore, missing = stock.attach(world, data)
        self.assertEqual(ore, {(4, 7): 75})
        self.assertFalse(missing)
        self.assertEqual(len(world.static_art), 1)
        self.assertTrue(world.static_art[0][2])


if __name__ == '__main__':
    unittest.main()
