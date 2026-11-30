"""Read unpackaged RA2/YR INI maps, keeping raw cell coordinates."""
from dataclasses import dataclass
from pathlib import Path
import struct
from parsers.ini_parser import IniParser
from parsers.map_pack import decode_pack, lzo_decode, lcw_decode

RECORD = struct.Struct('<HHIBBB')
CLEAR_TILE_SENTINEL = 0xffff


def terrain_reference(index, subtile):
    """Westwood's no-tile marker resolves to the actual theater clear TMP."""
    return (0, 0) if index == CLEAR_TILE_SENTINEL else (index, subtile)


@dataclass(frozen=True)
class Tile:
    x: int
    y: int
    index: int
    subtile: int
    height: int
    ice: int


@dataclass(frozen=True)
class Placement:
    kind: str
    owner: str
    identifier: str
    health: int
    x: int
    y: int
    fields: tuple


class MapData:
    def __init__(self, data, lzo=lzo_decode):
        self.ini = IniParser(data=data)
        self.name = self.ini.get_string('Basic', 'Name', 'Untitled')
        self.theater = self.ini.get_string('Map', 'Theater', 'TEMPERATE').upper()
        self.size = self.rectangle('Size')
        self.local_size = self.rectangle('LocalSize', self.size)
        section = self.ini.section('IsoMapPack5')
        if not section:
            raise ValueError('Map has no IsoMapPack5; implicit flat maps are not supported yet')
        raw = decode_pack(section, lzo)
        if len(raw) % RECORD.size == 4 and raw[-4:] == bytes(4):
            raw = raw[:-4]
        if len(raw) % RECORD.size:
            raise ValueError('Incomplete IsoMapPack5 record')
        self.tiles = {}
        for values in RECORD.iter_unpack(raw):
            x, y, index, subtile, height, ice = values
            index, subtile = terrain_reference(index, subtile)
            tile = Tile(x, y, index, subtile, height, ice)
            if tile.x >= 512 or tile.y >= 512:
                raise ValueError('Cell outside supported 512x512 coordinate space')
            self.tiles[tile.x, tile.y] = tile
        if not self.tiles:
            raise ValueError('Empty map terrain')
        self.origin = (min(x for x,y in self.tiles), min(y for x,y in self.tiles))
        self.cols = max(x for x,y in self.tiles)-self.origin[0]+1
        self.rows = max(y for x,y in self.tiles)-self.origin[1]+1
        self.waypoints = {}
        for k,v in self.ini.section('Waypoints').items():
            try:
                self.waypoints[int(k)] = self.decode_cell(int(v))
            except ValueError:
                continue
        self.placements = []
        for kind in ('Infantry', 'Units', 'Structures', 'Aircraft'):
            for entry in self.ini.section(kind).values():
                fields = tuple(s.strip() for s in entry.split(','))
                if len(fields) < 5:
                    continue
                try:
                    self.placements.append(Placement(kind, fields[0], fields[1],
                        int(fields[2]), int(fields[3]), int(fields[4]), fields))
                except ValueError:
                    continue
        self.terrain_objects = {}
        for cell, identifier in self.ini.section('Terrain').items():
            try:
                self.terrain_objects[self.decode_cell(int(cell))] = identifier
            except ValueError:
                continue
        self.overlays = self.overlay_layer('OverlayPack')
        self.overlay_frames = self.overlay_layer('OverlayDataPack')

    def rectangle(self, key, default=None):
        text = self.ini.get_string('Map', key)
        if not text and default is not None:
            return default
        rect = tuple(int(v.strip()) for v in text.split(','))
        if len(rect) != 4 or min(rect[2:]) <= 0:
            raise ValueError(f'Invalid Map.{key}')
        return rect

    @staticmethod
    def decode_cell(value):
        return value % 1000, value // 1000

    def normalize(self, x, y):
        return x-self.origin[0], y-self.origin[1]

    def overlay_layer(self, name):
        section = self.ini.section(name)
        if not section:
            return {}
        raw = decode_pack(section, lcw_decode, 512*512)
        if len(raw) != 512*512:
            raise ValueError(f'{name}: expected 512x512 bytes')
        return {cell: raw[cell[0]+512*cell[1]] for cell in self.tiles}

    @classmethod
    def from_file(cls, path):
        return cls(Path(path).read_bytes())
