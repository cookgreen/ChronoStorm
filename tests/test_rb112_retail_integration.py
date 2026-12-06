"""RB11.2 regressions from the real RA2 asset smoke run."""
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame
from parsers.ini_parser import IniParser
from game.ui.ui_manager import UIManager

class RetailIntegrationTests(unittest.TestCase):
    def test_ini_index_case_merging_and_copy(self):
        ini = IniParser(data="[Rules]\nValue=1\n[rULES]\nVALUE=2\n[Other]\nX=3")
        self.assertEqual(ini.get_string("rules", "value"), "2")
        self.assertEqual(len(ini.sections), 2)
        section = ini.section("RULES")
        section["value"] = "changed"
        self.assertEqual(ini.get_string("RULES", "Value"), "2")
        self.assertEqual(ini.section("unknown"), {})
        ini.sections["Added"] = {"Item": "42"}
        self.assertEqual(ini.get_int("added", "item"), 42)

    def test_ui_script_attaches(self):
        pygame.display.init()
        try:
            pygame.display.set_mode((320, 240))
            manager = UIManager(None, [])
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "script.py"
                path.write_text("class UIScript:\n    def __init__(self, manager, root):\n        self.manager = manager\n")
                manager._load_and_attach_script(str(path))
                self.assertEqual(len(manager.active_scripts), 1)
                self.assertIs(manager.active_scripts[0].manager, manager)
        finally:
            pygame.display.quit()

if __name__ == "__main__":
    unittest.main()
