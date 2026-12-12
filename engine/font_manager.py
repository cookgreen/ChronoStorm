"""Font loading that tolerates broken OS font registries.

Pygame may raise TypeError while enumerating Windows registry values
(pygame/pygame#4822). Never require that enumeration to start the game.
"""
import logging
import os
import sys
from pathlib import Path

import pygame

_LOG = logging.getLogger(__name__)
_FONT_ERRORS = (TypeError, ValueError, OSError, pygame.error)
_system_fonts_failed = False
_WINDOWS_CJK = {
    "microsoftyahei": ("msyh.ttc", "msyh.ttf"),
    "simhei": ("simhei.ttf",),
    "simsun": ("simsun.ttc", "simsun.ttf"),
    "notosanscjksc": ("NotoSansCJKsc-Regular.otf",),
    "notosanscjktc": ("NotoSansCJKtc-Regular.otf",),
}


def _mark_system_fonts_failed(exc):
    global _system_fonts_failed
    _system_fonts_failed = True
    _LOG.warning("System font lookup failed; using fallback fonts: %s", exc)


def match_font(name):
    """Find a font without letting a broken system registry abort startup."""
    if not _system_fonts_failed:
        try:
            path = pygame.font.match_font(name)
            if path:
                return path
        except _FONT_ERRORS as exc:
            _mark_system_fonts_failed(exc)
    if sys.platform == "win32":
        directory = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        for filename in _WINDOWS_CJK.get(name.casefold(), ()):
            path = directory / filename
            try:
                if path.is_file():
                    return str(path)
            except OSError:
                continue
    return None


def get_font(name, size, bold=False, italic=False):
    """Keep normal font selection, falling back to Pygame's bundled font."""
    if not pygame.font.get_init():
        pygame.font.init()
    if not _system_fonts_failed:
        try:
            return pygame.font.SysFont(name, size, bold=bold, italic=italic)
        except _FONT_ERRORS as exc:
            _mark_system_fonts_failed(exc)
    font = pygame.font.Font(None, size)
    font.set_bold(bold)
    font.set_italic(italic)
    return font


def load_optional_font(path, size, bold=False):
    """An unavailable CJK font must not prevent UI text from rendering."""
    try:
        font = pygame.font.Font(path, size)
        font.set_bold(bold)
        return font
    except _FONT_ERRORS as exc:
        _LOG.warning("Optional font %s could not be loaded: %s", path, exc)
        return None
