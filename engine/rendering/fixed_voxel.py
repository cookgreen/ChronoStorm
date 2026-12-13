"""8.8 arithmetic diagnostics and optional conservative voxel coverage.

The cursor helpers model the published opaque/split addressing observations;
the fixed-cell renderer is a hybrid, not the original encoded-run painter.
"""
from math import floor
from engine.rendering.voxel_raster import SolidCell


def fixed8(value):
    return int(value*256)


def packed_xy(x,y):
    return (x&65535)|((y&65535)<<16)


def packed_advance(cursor,dx,dy):
    return (cursor+packed_xy(dx,dy))&0xffffffff


def split_advance(cursor,delta):
    return tuple((a+b)&65535 for a,b in zip(cursor,delta))


def cursor_address(x,y):
    return ((y&0xff00)|(x&65535)>>8)


def stencil_pair(x,y):
    address=cursor_address(x,y)
    if address==65535: raise ValueError('Second shadow store would overflow')
    return address,address+1


class FixedCell:
    """Quantized center and axes; recover missed cells via quarter-pixel rays.

    Center-covered pixels outrank fringe samples across parts, so thin features
    do not overwrite a solid foreground solely through conservative coverage.
    """
    def __init__(self,columns):
        self.cell=SolidCell(tuple(tuple(fixed8(v)/256 for v in c) for c in columns))

    def samples(self,cx,cy,cz,width,height):
        cx,cy,cz=(fixed8(v)/256 for v in (cx,cy,cz))
        primary=list(self.cell.samples(cx,cy,cz,width,height))
        if primary:
            for x,y,d in primary: yield x,y,fixed8(d),1
            return
        # A subpixel-size cell can miss every integer pixel center. Check
        # four quarter-pixel positions, retaining the nearest sampled depth.
        candidates={}
        for dx,dy in ((-.25,-.25),(.25,-.25),(-.25,.25),(.25,.25)):
            for x,y,d in self.cell.samples(cx-dx,cy-dy,cz,width,height):
                k=(x,y);q=fixed8(d)
                if q>candidates.get(k,-float('inf')): candidates[k]=q
        for (x,y),d in candidates.items(): yield x,y,d,0


def wins(priority,depth,old_priority,old_depth):
    """Stable first write on equal priority and depth."""
    return priority>old_priority or (priority==old_priority and depth>old_depth)


def shadow_column_points(limb):
    """Flatten occupied columns of a selected limb to its local bottom face."""
    w,h,_=limb.size
    lo=limb.minimum;hi=limb.maximum
    for x,y in sorted({(x,y) for x,y,z,c,n in limb.voxels}):
        yield (lo[0]+(x+.5)*(hi[0]-lo[0])/w,lo[1]+(y+.5)*(hi[1]-lo[1])/h,lo[2])


def screen_stencil(cx,cy,width,height):
    """Clipped two-horizontal-pixel stencil; no row wrap in game surfaces."""
    x,y=fixed8(cx)//256,fixed8(cy)//256
    if 0<=y<height:
        for xx in (x,x+1):
            if 0<=xx<width: yield xx,y
