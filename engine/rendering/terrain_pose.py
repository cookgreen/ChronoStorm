"""Render-only ramp attitude. Grid gradients are quantized in quarter levels.
Not a native slope matrix table; never modifies movement or collision.
"""
from math import sqrt
from parsers.voxel_pose import transform

FLAT=(0,0)

def cell_gradient(world,unit,cell):
    if cell not in world.ramp_cells or cell not in world.tiles or cell in world.terrain_blocked: return FLAT
    if cell in world.bridges.cells: return FLAT
    center=world.tiles[cell].height
    slopes=[]
    for axis in (0,1):
        values=[]
        for sign in (-1,1):
            other=list(cell);other[axis]+=sign;other=tuple(other)
            if other not in world.tiles or other in world.bridges.cells or other in world.terrain_blocked: continue
            delta=world.tiles[other].height-center
            if abs(delta)==1 and world.step_allowed(unit,cell,other):
                values.append(sign*delta)
        slopes.append(round(4*sum(values)/len(values)) if values else 0)
    return tuple(slopes)

def unit_gradient(world,unit):
    if world.tiles is None: return FLAT
    spec=getattr(unit,'unit_type',None)
    if getattr(spec,'category',None)!='vehicle' or getattr(spec,'speed_type','track') in ('float','hover','amphibious'): return FLAT
    m=unit.movement;start=m.cell
    a=cell_gradient(world,unit,start)
    if not m.path: return a
    end=m.path[0]
    if start in world.bridges.cells or end in world.bridges.cells: return FLAT
    if not world.step_allowed(unit,start,end): return FLAT
    b=cell_gradient(world,unit,end)
    dx=end[0]-start[0];dy=end[1]-start[1];den=dx*dx+dy*dy
    if not den: return a
    t=max(0.,min(1.,((m.x-start[0])*dx+(m.y-start[1])*dy)/den))
    return tuple(round(x+(y-x)*t) for x,y in zip(a,b))

def mul(a,b):
    return tuple(sum(a[r*3+k]*b[k*3+c] for k in range(3)) for r in range(3) for c in range(3))

def linear(m): return tuple(m[r*4+c] for r in range(3) for c in range(3))
def transpose(m): return tuple(m[c*3+r] for r in range(3) for c in range(3))
def normalized(v):
    d=sqrt(sum(x*x for x in v))
    return tuple(x/d for x in v)

def tilt_camera(camera,base,gradient):
    if gradient==FLAT: return camera
    # Isometric ground: screen x=(gx-gy)*30, y=(gx+gy)*15;
    # native camera z projects vertically by sqrt(3)/2. Model units in pixels.
    gx,gy=(v/4 for v in gradient)
    sx=(gx-gy)*15/(60*(sqrt(3)/2))
    sy=(gx+gy)*15/(60*(sqrt(3)/2))
    x=normalized((1,0,sx));n=normalized((-sx,-sy,1))
    y=(n[1]*x[2]-n[2]*x[1],n[2]*x[0]-n[0]*x[2],n[0]*x[1]-n[1]*x[0])
    tilt=tuple(v for row in zip(x,y,n) for v in row)
    c=linear(base)
    result=mul(mul(mul(c,tilt),transpose(c)),linear(camera))
    return tuple(v for r in range(3) for v in (*result[r*3:r*3+3],camera[4*r+3]))
