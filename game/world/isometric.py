"""RB02: ground-plane geometry. Not a general RA2 3-D Z projection.

RE04: 60x30 ground diamond, 15 px per terrain level; original world
projection truncates toward zero. Runtime cell-space rendering retains
floating coordinates for smooth camera and movement.
"""
import math
from dataclasses import dataclass

HALF_W = 30
HALF_H = 15
LEVEL_PX = 15
EPS = 1e-8


def project_ground(x, y, level=0, offset=(0, 0)):
    return ((x-y)*HALF_W+offset[0],
            (x+y)*HALF_H-level*LEVEL_PX+offset[1])


def inverse_ground(sx, sy, level=0, offset=(0, 0)):
    a = (sx-offset[0])/HALF_W
    b = (sy-offset[1]+level*LEVEL_PX)/HALF_H
    return (a+b)/2, (b-a)/2


def trunc_ratio(n, d):
    return (1 if n >= 0 else -1)*(abs(n)//d)


def original_world_planar(x, y):
    """RE04 planar integer world conversion, without camera or general Z."""
    return trunc_ratio(30*(x-y),256), trunc_ratio(15*(x+y),256)


def depth_key(cell):
    # RE04 supports diagonal traversal; tie order matches existing engine.
    return sum(cell), cell[0]


def nearest_cell(x, y):
    return math.floor(x+0.5), math.floor(y+0.5)


@dataclass(frozen=True)
class GroundHit:
    cell: tuple
    point: tuple
    level: int


def pick_ground(tiles, levels, sx, sy, offset=(0,0)):
    """Find frontmost base diamond, including exact shared boundaries.
    Extra cliff art is not walkable surface and is not picked here.
    """
    if not (math.isfinite(sx) and math.isfinite(sy)):
        return None
    hits = []
    for h in levels:
        x,y = inverse_ground(sx,sy,h,offset)
        # Each projected diamond corresponds to a square of half-size .5
        # in cell space. Enumerate both neighbors at a shared edge.
        for ix in range(math.ceil(x-.5-EPS),math.floor(x+.5+EPS)+1):
            for iy in range(math.ceil(y-.5-EPS),math.floor(y+.5+EPS)+1):
                tile = tiles.get((ix,iy))
                if tile is not None and tile.height == h:
                    hits.append(GroundHit((ix,iy),(x,y),h))
    return max(hits,key=lambda hit:depth_key(hit.cell),default=None)


def extend_art_bounds(bounds, info):
    """Union TMP base and extra extents relative to projected base center."""
    if not getattr(info,'extra',None):
        return bounds
    w,h = info.extra_size
    ox,oy = info.extra_offset
    l,t = ox-HALF_W,oy-HALF_H
    return (min(bounds[0],l),min(bounds[1],t),
            max(bounds[2],l+w),max(bounds[3],t+h))


def candidate_box(viewport, cols, rows, levels, offset=(0,0),
                  art_bounds=(-30,-15,30,15), margin=0):
    """Conservative normalized cell bounds for any intersecting TMP art.
    Pad for integer raster rectangle rounding; final image clipping stays
    in the renderer. Only extreme levels needed for affine inverse.
    """
    l,t,r,b = viewport
    al,at,ar,ab = art_bounds
    pad = max(0,margin)+2
    corners = ((l-ar-pad,t-ab-pad),(l-ar-pad,b-at+pad),
               (r-al+pad,t-ab-pad),(r-al+pad,b-at+pad))
    levels = tuple(levels) or (0,)
    points = [inverse_ground(x,y,h,offset)
              for x,y in corners for h in (min(levels),max(levels))]
    return (max(0,math.floor(min(p[0] for p in points))),
            max(0,math.floor(min(p[1] for p in points))),
            min(cols-1,math.ceil(max(p[0] for p in points))),
            min(rows-1,math.ceil(max(p[1] for p in points))))


def ground_bounds(tiles):
    points = [project_ground(x,y,t.height) for (x,y),t in tiles.items()]
    if not points:
        return (-HALF_W,-HALF_H,HALF_W,HALF_H)
    return (min(x for x,y in points)-HALF_W,
            min(y for x,y in points)-HALF_H,
            max(x for x,y in points)+HALF_W,
            max(y for x,y in points)+HALF_H)


def clamp_camera(offset, delta, viewport, bounds):
    """Preserve existing center-on-edge policy, including small maps."""
    if not all(math.isfinite(v) for v in (*offset,*delta,*viewport,*bounds)):
        raise ValueError('Non-finite camera coordinate')
    if min(viewport)<=0:
        return offset
    l,t,r,b = bounds
    w,h = viewport
    return (max(w/2-r,min(w/2-l,offset[0]+delta[0])),
            max(h/2-b,min(h/2-t,offset[1]+delta[1])))
