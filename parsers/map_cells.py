"""RA2/YR raw cell coordinates and paired overlay storage (RE02/03).

Storage bounds, whole-map diamond and local gameplay bounds are distinct.
No implicit bridge elevation or overlay-frame interpretation is performed.
"""
from dataclasses import dataclass
from operator import index
from typing import Optional

GRID = 512
CELL_COUNT = GRID * GRID
EMPTY_OVERLAY = 0xff


def cell_index(x, y):
    x, y = index(x), index(y)
    if not (0 <= x < GRID and 0 <= y < GRID):
        raise ValueError(f'Cell outside supported 512x512 coordinate space: {(x,y)}')
    return y * GRID + x


def cell_from_index(value):
    value = index(value)
    if not 0 <= value < CELL_COUNT:
        raise ValueError('Cell storage index out of range')
    return value % GRID, value // GRID


def encode_cell(x, y):
    cell_index(x, y)
    return y * 1000 + x


def decode_cell(value):
    value = index(value)
    y, x = divmod(value, 1000)
    cell_index(x, y)
    return x, y


def world_center(x, y):
    cell_index(x, y)
    return x * 256 + 128, y * 256 + 128


def in_map_diamond(x, y, width, height):
    """RE03 whole-map predicate; not the local playable-area predicate."""
    return width < x+y <= width+2*height and x-y < width and y-x < width


@dataclass(frozen=True)
class OverlayCell:
    type_id: int
    data: int

    @property
    def empty(self):
        return self.type_id == EMPTY_OVERLAY


@dataclass(frozen=True)
class OverlayLayers:
    """Preserve both raw disk planes; absence differs from a present zero plane."""
    types: Optional[bytes] = None
    data: Optional[bytes] = None

    def __post_init__(self):
        for name in ('types', 'data'):
            plane = getattr(self, name)
            if plane is not None:
                plane = bytes(plane)
                if len(plane) != CELL_COUNT:
                    raise ValueError(f'Overlay {name}: expected {CELL_COUNT} bytes')
                object.__setattr__(self, name, plane)

    def at(self, x, y):
        i = cell_index(x, y)
        return OverlayCell(self.types[i] if self.types is not None else EMPTY_OVERLAY,
                           self.data[i] if self.data is not None else 0)

    def nonempty_count(self):
        return 0 if self.types is None else CELL_COUNT-self.types.count(EMPTY_OVERLAY)

    def project(self, cells, plane):
        if plane not in ('types', 'data'):
            raise ValueError('Unknown overlay plane')
        raw = getattr(self, plane)
        return {} if raw is None else {c: raw[cell_index(*c)] for c in cells}
