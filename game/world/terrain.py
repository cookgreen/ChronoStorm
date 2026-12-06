"""Theater lookup and cached TMP surfaces for RA2 terrain."""
import pygame
from parsers.ini_parser import IniParser
from parsers.pal_parser import PalParser
from parsers.tmp_parser import TmpParser, diamond_rows
from parsers.map_parser import terrain_reference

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
    def __init__(self, assets, theater, strict=False, edition='ra2', loose_dir='assets/ini'):
        self.assets = assets
        self.strict = strict
        self.names = []
        self.palette = []
        self.templates = {}
        self.surfaces = {}
        self.radar_colors = {}
        try:
            ini_name, ext, pal_name = THEATERS[theater]
            candidates = [ini_name]
            if edition == 'yr' and ini_name in ('temperat.ini','snow.ini','urban.ini'):
                candidates.insert(0,ini_name[:-4]+'md.ini')
            for candidate in candidates:
                try:
                    ini = IniParser.load(candidate, assets, loose_dir)
                    break
                except FileNotFoundError:
                    if candidate == candidates[-1]: raise
            self.names = tile_names(ini, ext)
            data = assets.get_file(pal_name)
            if not data or len(data) < 768:
                raise FileNotFoundError(pal_name)
            self.palette = PalParser(data).colors
        except (KeyError, FileNotFoundError, ValueError) as exc:
            if strict: raise ValueError(f'Theater resources unavailable: {theater}: {exc}') from exc
            print(f'Theater resources unavailable: {exc}; using diagnostic terrain')

    def cell(self, index, sub):
        index, sub = terrain_reference(index, sub)
        if not self.palette or not 0 <= index < len(self.names):
            if self.strict: raise ValueError(f'Unknown terrain tile index {index}')
            return None
        if index not in self.templates:
            data = self.assets.get_file(self.names[index])
            try:
                if not data and self.strict: raise FileNotFoundError(self.names[index])
                self.templates[index] = TmpParser(data) if data else None
            except ValueError as exc:
                if self.strict: raise ValueError(f'{self.names[index]}: {exc}') from exc
                print(f'{self.names[index]}: {exc}')
                self.templates[index] = None
        template = self.templates[index]
        cell = template.cells[sub] if template and 0 <= sub < len(template.cells) else None
        if cell is None and self.strict: raise ValueError(f'Missing subtile {sub} in {self.names[index]}')
        return cell

    def images(self, index, sub):
        index, sub = terrain_reference(index, sub)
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

    def radar_color(self,index,sub):
        """Sample actual TMP palette colors, not a claim of native radar colors."""
        key=terrain_reference(index,sub)
        if key not in self.radar_colors:
            cell=self.cell(*key)
            if cell is None or not cell.pixels:
                return (0,0,0)
            colors=[self.palette[i] for i in cell.pixels[::9]]
            self.radar_colors[key]=tuple(sum(c[k] for c in colors)//len(colors) for k in range(3))
        return self.radar_colors[key]
