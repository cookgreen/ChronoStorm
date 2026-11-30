"""Theater lookup and cached TMP surfaces for RA2 terrain."""
import pygame
from parsers.ini_parser import IniParser
from parsers.pal_parser import PalParser
from parsers.tmp_parser import TmpParser, diamond_rows

THEATERS = {
    'TEMPERATE': ('temperat.ini', 'tem', 'isotem.pal'),
    'SNOW': ('snow.ini', 'sno', 'isosno.pal'),
    'URBAN': ('urban.ini', 'urb', 'isourb.pal'),
    'NEWURBAN': ('urbannmd.ini', 'ubn', 'isoubn.pal'),
    'DESERT': ('desertmd.ini', 'des', 'isodes.pal'),
    'LUNAR': ('lunarmd.ini', 'lun', 'isolun.pal'),
}


def tile_names(ini, extension):
    names = []
    sets = []
    for name in ini.sections:
        key = name.casefold()
        if key.startswith('tileset') and key[7:].isdigit():
            sets.append((int(key[7:]), name))
    for _, name in sorted(sets):
        count = ini.get_int(name, 'TilesInSet', 0)
        root = ini.get_string(name, 'FileName')
        if not 0 <= count <= 99 or (count and not root):
            raise ValueError(f'Invalid theater tile set: {name}')
        names.extend(f'{root.lower()}{i:02d}.{extension}' for i in range(1, count+1))
    return names


class TerrainAtlas:
    def __init__(self, assets, theater):
        self.assets = assets
        self.names = []
        self.palette = []
        self.templates = {}
        self.surfaces = {}
        try:
            ini_name, ext, pal_name = THEATERS[theater]
            self.names = tile_names(IniParser.load(ini_name, assets), ext)
            data = assets.get_file(pal_name)
            if not data or len(data) < 768:
                raise FileNotFoundError(pal_name)
            self.palette = PalParser(data).colors
        except (KeyError, FileNotFoundError, ValueError) as exc:
            print(f'Theater resources unavailable: {exc}; using diagnostic terrain')

    def cell(self, index, sub):
        if not self.palette or not 0 <= index < len(self.names):
            return None
        if index not in self.templates:
            data = self.assets.get_file(self.names[index])
            try:
                self.templates[index] = TmpParser(data) if data else None
            except ValueError as exc:
                print(f'{self.names[index]}: {exc}')
                self.templates[index] = None
        template = self.templates[index]
        return template.cells[sub] if template and 0 <= sub < len(template.cells) else None

    def images(self, index, sub):
        key = index, sub
        if key in self.surfaces:
            return self.surfaces[key]
        cell = self.cell(index, sub)
        if cell is None:
            return None
        base = pygame.Surface((60, 30), pygame.SRCALPHA)
        for x, y, row in diamond_rows(cell.pixels):
            for i, value in enumerate(row):
                base.set_at((x+i, y), self.palette[value])
        extra = None
        if cell.extra:
            w,h = cell.extra_size
            extra = pygame.Surface((w,h), pygame.SRCALPHA)
            for i,value in enumerate(cell.extra):
                if value:
                    extra.set_at((i%w,i//w), self.palette[value])
        self.surfaces[key] = base, extra, cell.extra_offset
        return self.surfaces[key]
