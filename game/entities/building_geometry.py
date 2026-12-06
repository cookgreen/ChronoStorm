"""RB03: independently implemented foundation metadata and art geometry.

RE05: lookup 0x46A260, table 0x7D19B8. Special masks not yet verified.
"""
from dataclasses import dataclass
import re
from math import isfinite

FOUNDATION_NAMES = (
    '1x1', '2x1', '1x2', '2x2', '2x3', '3x2', '3x3', '3x5', '4x2',
    '3x3Refinery', '1x3', '3x1', '4x3', '1x4', '1x5', '2x6',
    '2x5', '5x3', '4x4', '3x4', '6x4', '0x0',
)
_IDS = {name.casefold(): i for i, name in enumerate(FOUNDATION_NAMES)}

@dataclass(frozen=True)
class FoundationDefinition:
    raw: str
    retail_id: int | None
    dimensions: tuple[int, int]
    policy: str

    @property
    def ordinary_rectangle(self):
        # Ordinary rectangles are supported by our own occupancy model.
        # No claim that every original mask has been independently verified.
        return self.policy == 'rectangle'

    def cells(self, origin):
        x, y = origin
        w, h = self.dimensions
        return frozenset((x+dx, y+dy) for dx in range(w) for dy in range(h))

def parse_foundation(value='1x1'):
    raw = str(value).strip()
    key = raw.casefold()
    retail_id = _IDS.get(key)
    if key == '3x3refinery':
        return FoundationDefinition(raw, retail_id, (3, 3), 'refinery-provisional')
    if key == '0x0':
        # Keep legacy one-cell behavior until non-occupying art/object rules
        # are implemented consistently across all movement/placement systems.
        return FoundationDefinition(raw, retail_id, (1, 1), 'zero-provisional')
    match = re.fullmatch(r'([0-9]{1,3})x([0-9]{1,3})', key)
    if match:
        w, h = map(int, match.groups())
        if 1 <= w <= 512 and 1 <= h <= 512:
            return FoundationDefinition(raw, retail_id, (w, h),
                                        'rectangle' if retail_id is not None else 'custom-rectangle')
    return FoundationDefinition(raw, None, (1, 1), 'invalid-provisional')

def _integer(section, key):
    try:
        return int(section.get(key, 0))
    except (ValueError, TypeError, OverflowError):
        return 0

@dataclass(frozen=True)
class BuildingArtMetadata:
    foundation: FoundationDefinition
    occupy_height: int = 0
    bib: bool = False
    bib_shape: str = ''
    turret_offset: tuple[int, int, int] = (0, 0, 0)

    @classmethod
    def from_art(cls, art):
        return cls(parse_foundation(art.get('foundation', '1x1')),
                   _integer(art, 'occupyheight'),
                   str(art.get('bib', 'no')).strip().casefold() in ('yes','true','1'),
                   str(art.get('bibshape', '')).strip(),
                   tuple(_integer(art, k) for k in
                         ('turretanimx','turretanimy','turretanimzadjust')))

def animation_depth_offset(track):
    """Preserve existing ChronoStorm YSort/ZAdjust convention, not retail proof."""
    y = track.y_sort
    return (y-track.z_adjust)/256.0 + (0.0001 if y>0 else -0.0001 if y<0 else 0.0)

def elapsed_delta(dt):
    dt = float(dt)
    return dt if isfinite(dt) and dt > 0 else 0.0
