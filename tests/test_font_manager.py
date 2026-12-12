"""Regression for the Windows system-font startup crash."""
import os
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
from engine import font_manager
from game.ui.retail_skin import RetailSkin
from game.ui.button import Button
from game.ui.label import Label


class FontManagerTests(unittest.TestCase):
    def setUp(self):
        pygame.font.init()
        self.state = patch.object(font_manager, "_system_fonts_failed", False)
        self.state.start()
        self.addCleanup(self.state.stop)

    def test_normal_font_path_is_preserved(self):
        expected = pygame.font.Font(None, 18)
        with patch.object(pygame.font, "SysFont", return_value=expected) as lookup:
            self.assertIs(font_manager.get_font("arial", 18, bold=True), expected)
            lookup.assert_called_once_with("arial", 18, bold=True, italic=False)

    def test_broken_registry_does_not_abort_ui(self):
        with patch.object(pygame.font, "SysFont", side_effect=TypeError("expected str, bytes or os.PathLike object, not int")) as lookup, patch.object(pygame.font, "match_font", side_effect=TypeError("bad registry")) as match:
            skin = RetailSkin()
            self.assertGreater(skin.font(18).render("ChronoStorm", True, (255, 255, 255)).get_width(), 0)
            self.assertIsNotNone(Button("test", 0, 0, 100, 30).font)
            self.assertIsNotNone(Label("test", 0, 0, 100, 30, "Text", "left", 16).font)
            fallback = font_manager.get_font("arial", 24, bold=True, italic=True)
            self.assertTrue(fallback.get_bold())
            self.assertTrue(fallback.get_italic())
            lookup.assert_called_once()
            match.assert_not_called()

    def test_match_font_can_fail_independently(self):
        with patch.object(pygame.font, "match_font", side_effect=TypeError("bad registry")), patch.object(font_manager.sys, "platform", "linux"):
            self.assertIsNone(font_manager.match_font("microsoftyahei"))
            self.assertTrue(font_manager._system_fonts_failed)

    def test_direct_windows_cjk_fallback(self):
        with patch.object(font_manager, "_system_fonts_failed", True), patch.object(font_manager.sys, "platform", "win32"), patch.object(font_manager.Path, "is_file", return_value=True):
            path = font_manager.match_font("microsoftyahei")
            self.assertTrue(path.endswith("msyh.ttc"))

    def test_bad_optional_font_keeps_latin_fallback(self):
        skin = RetailSkin()
        skin.cjk_path = "missing-font.ttf"
        self.assertIs(skin.font(18, "中文"), skin.fonts[18])
        self.assertIs(skin.font(18, "中文"), skin.fonts[18])


if __name__ == "__main__":
    unittest.main()
