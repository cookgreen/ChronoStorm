import unittest
import tempfile
from pathlib import Path
from config.preferences import load_preferences,save_preferences
from game.world.stock_setup import StockSetup

class PreferencesTests(unittest.TestCase):
    def test_missing(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(load_preferences(Path(d)/'prefs.json'))
    def test_roundtrip_no_spawn(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'nested'/'prefs.json'
            save_preferences(p,StockSetup('Allied',3,2,5000,'hard'))
            self.assertEqual(load_preferences(p),StockSetup('Allied',None,2,5000,'hard'))
            save_preferences(p,StockSetup('Soviet',None,1,2500,'easy'))
            self.assertEqual(load_preferences(p),StockSetup('Soviet',None,1,2500,'easy'))
            self.assertEqual(list(p.parent.iterdir()),[p])
    def test_invalid_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'prefs.json'
            for raw in (b'{}',b'not-json',b'{"version":true,"skirmish":{}}',b'x'*17000,
                        b'{"version":1,"skirmish":{"faction":"Yuri","opponents":1,"credits":10000,"difficulty":"normal"}}'):
                p.write_bytes(raw)
                with self.assertRaises(ValueError):load_preferences(p)
                self.assertEqual(p.read_bytes(),raw)
    def test_strict_keys(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'prefs.json'
            p.write_text('{"version":1,"skirmish":{"faction":"Allied","opponents":1,"credits":10000,"difficulty":"normal","extra":true}}')
            with self.assertRaises(ValueError):load_preferences(p)
