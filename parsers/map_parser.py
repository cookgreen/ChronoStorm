"""Read unpackaged RA2/YR INI maps, keeping raw cell coordinates."""
from dataclasses import dataclass
from pathlib import Path
import struct
from parsers.map_cells import (CELL_COUNT, EMPTY_OVERLAY, OverlayLayers,
                              cell_index, decode_cell, in_map_diamond, world_center)
from parsers.ini_parser import IniParser
from parsers.map_pack import decode_pack, lzo_decode, lcw_decode

RECORD = struct.Struct('<hhIBBB')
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
        self.diagnostics = []
        raw = decode_pack(section, lzo)
        self.iso_trailer = b''
        if len(raw) % RECORD.size == 4 and raw[-4:] == bytes(4):
            self.iso_trailer = raw[-4:]
            raw = raw[:-4]
        if len(raw) % RECORD.size:
            raise ValueError('Incomplete IsoMapPack5 record')
        self.tiles = {}
        self.serialized_tiles = {}
        self.duplicate_tiles = 0
        for values in RECORD.iter_unpack(raw):
            x, y, index, subtile, height, ice = values
            cell = (x, y)
            cell_index(*cell)
            if cell in self.tiles:
                self.duplicate_tiles += 1
            self.serialized_tiles[cell] = (index, subtile)
            index, subtile = terrain_reference(index, subtile)
            tile = Tile(x, y, index, subtile, height, ice)
            self.tiles[tile.x, tile.y] = tile
        if not self.tiles:
            raise ValueError('Empty map terrain')
        self.origin = (min(x for x,y in self.tiles), min(y for x,y in self.tiles))
        self.cols = max(x for x,y in self.tiles)-self.origin[0]+1
        self.rows = max(y for x,y in self.tiles)-self.origin[1]+1
        if self.duplicate_tiles:
            self.diagnostics.append(f'{self.duplicate_tiles} duplicate terrain records (last wins)')
        self.waypoints = {}
        for k,v in self.ini.section('Waypoints').items():
            try:
                number, value = int(k), int(v)
                if not 0 <= number <= 100 or value == 0:
                    raise ValueError('Waypoint outside stock range or unset')
                self.waypoints[number] = self.decode_cell(value)
            except ValueError:
                self.diagnostics.append(f'Ignored waypoint {k}={v}')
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
        self.overlay_planes = OverlayLayers(self._read_overlay_plane('OverlayPack'),
                                            self._read_overlay_plane('OverlayDataPack'))
        # Preserve legacy dictionaries for StockArt and retail validator.
        self.overlays = self.overlay_layer('OverlayPack')
        self.overlay_frames = self.overlay_layer('OverlayDataPack')
        if (self.overlay_planes.types is None) != (self.overlay_planes.data is None):
            self.diagnostics.append('Only one overlay plane is present; absent type/data reads as FF/00')
        outside_tiles = self.overlay_planes.nonempty_count() - sum(
            v != EMPTY_OVERLAY for v in self.overlays.values())
        if outside_tiles:
            self.diagnostics.append(f'{outside_tiles} nonempty overlay cells outside loaded terrain')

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
        return decode_cell(value)

    def normalize(self, x, y):
        return x-self.origin[0], y-self.origin[1]

    def denormalize(self, x, y):
        return x+self.origin[0], y+self.origin[1]

    def raw_cell_center(self, x, y):
        return world_center(x, y)

    def inside_map_diamond(self, x, y):
        cell_index(x, y)
        return in_map_diamond(x, y, self.size[2], self.size[3])

    def overlay_at(self, x, y):
        return self.overlay_planes.at(x, y)

    def _read_overlay_plane(self, name):
        section = self.ini.section(name)
        if not section:
            return None
        raw = decode_pack(section, lcw_decode, CELL_COUNT)
        if len(raw) != CELL_COUNT:
            raise ValueError(f'{name}: expected 512x512 bytes')
        return raw

    def overlay_layer(self, name):
        plane = {'OverlayPack': 'types', 'OverlayDataPack': 'data'}[name]
        return self.overlay_planes.project(self.tiles, plane)

    @classmethod
    def from_file(cls, path):
        return cls(Path(path).read_bytes())
