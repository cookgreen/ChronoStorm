"""Experimental orthographic solid-cell rasterizer, independent of native 8.8 raster.

The camera coefficients approximate the observed YR pitch, but heading phase and
native scale are not established. Coordinates are pixel-center sampled.
"""
from math import ceil,floor,sqrt
from itertools import product

# Existing camera vertical convention retained for splats. The experimental
# camera uses a unit-length screen-Y row and orthogonal near-depth row.
CAMERA_SIN=sqrt(3)/2
CAMERA_COS=.5

def project_solid(x,y,z):
    return x,CAMERA_COS*y-CAMERA_SIN*z,CAMERA_SIN*y+CAMERA_COS*z

def inverse_rows(columns):
    a,d,g=columns[0];b,e,h=columns[1];c,f,i=columns[2]
    rows=((e*i-f*h,c*h-b*i,b*f-c*e),(f*g-d*i,a*i-c*g,c*d-a*f),(d*h-e*g,b*g-a*h,a*e-b*d))
    det=a*rows[0][0]+b*rows[1][0]+c*rows[2][0]
    if abs(det)<1e-12: return None
    return tuple(tuple(v/det for v in r) for r in rows)

class SolidCell:
    """One transformed unit cell; reuse its inverse for every voxel in a limb."""
    def __init__(self,columns):
        self.inverse=inverse_rows(columns)
        self.rx=sum(abs(c[0]) for c in columns)/2
        self.ry=sum(abs(c[1]) for c in columns)/2

    def samples(self,cx,cy,cz,width,height):
        if self.inverse is None:
            x,y=round(cx),round(cy)
            if 0<=x<width and 0<=y<height: yield x,y,cz
            return
        for y in range(max(0,ceil(cy-self.ry-1e-9)),min(height,floor(cy+self.ry+1e-9)+1)):
            dy=y-cy
            for x in range(max(0,ceil(cx-self.rx-1e-9)),min(width,floor(cx+self.rx+1e-9)+1)):
                dx=x-cx;lo=-float('inf');hi=float('inf')
                for a,b,c in self.inverse:
                    p=a*dx+b*dy
                    if abs(c)<1e-12:
                        if abs(p)>.5+1e-9: break
                    else:
                        t0=(-.5-p)/c;t1=(.5-p)/c
                        lo=max(lo,min(t0,t1));hi=min(hi,max(t0,t1))
                        if lo>hi+1e-9: break
                else:
                    yield x,y,cz+hi

def shadow_columns(columns,light=(.65,.35)):
    """Project a transformed cell onto Z=0, using the same screen scale."""
    return tuple((x+light[0]*z,.5*(y+light[1]*z)) for x,y,z in columns)

def convex_hull(points):
    pts=sorted(set(points))
    if len(pts)<3: return pts
    def cross(a,b,c): return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    def chain(seq):
        out=[]
        for p in seq:
            while len(out)>=2 and cross(out[-2],out[-1],p)<=0: out.pop()
            out.append(p)
        return out
    return chain(pts)[:-1]+chain(reversed(pts))[:-1]

class GroundShadow:
    def __init__(self,columns):
        self.hull=convex_hull([tuple(sum(s*c[i]/2 for s,c in zip(signs,columns)) for i in (0,1)) for signs in product((-1,1),repeat=3)])
    def samples(self,cx,cy,width,height):
        h=self.hull
        if len(h)<3: return
        for y in range(max(0,ceil(cy+min(p[1] for p in h)-1e-9)),min(height,floor(cy+max(p[1] for p in h)+1e-9)+1)):
            for x in range(max(0,ceil(cx+min(p[0] for p in h)-1e-9)),min(width,floor(cx+max(p[0] for p in h)+1e-9)+1)):
                if all((b[0]-a[0])*(y-cy-a[1])-(b[1]-a[1])*(x-cx-a[0])>=-1e-9 for a,b in zip(h,h[1:]+h[:1])):
                    yield x,y
