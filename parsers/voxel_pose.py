"""Shared affine and projection conventions for ChronoStorm voxel art.

HVA translations are stored in voxel units; VXL footer translations are
already in model units. Scale and bounds are applied exactly once.
The game-camera scale and attachment conversion are compatibility
conventions, not a claim of bit-exact Westwood rendering.
"""
from math import cos, sin, pi, sqrt, isfinite

MODEL_PIXELS = 1.0
# 256 leptons per cell; 60px horizontal diagonal for an isometric cell.
# Along a horizontal world axis the corresponding model length is 60/sqrt(2).
LEPTON_TO_MODEL = 60 / (sqrt(2) * 256 * MODEL_PIXELS)


def steps(limb):
    return tuple((b-a)/n for a,b,n in zip(limb.minimum,limb.maximum,limb.size))


def limb_matrix(limb, motion=None, frame=0):
    m = tuple(motion.matrix(frame, limb.name) if motion else limb.matrix)
    if motion:
        s = steps(limb)
        m = tuple(v * limb.scale * s[i//4] if i%4 == 3 else v
                  for i,v in enumerate(m))
    return m


def transform(m, point):
    x,y,z=point
    return (m[0]*x+m[1]*y+m[2]*z+m[3],
            m[4]*x+m[5]*y+m[6]*z+m[7],
            m[8]*x+m[9]*y+m[10]*z+m[11])


def normal_transform(m):
    """Inverse transpose of the linear part, with a safe singular fallback."""
    a,b,c,_,d,e,f,_,g,h,i,_=m
    n=(e*i-f*h,f*g-d*i,d*h-e*g,c*h-b*i,a*i-c*g,b*g-a*h,
       b*f-c*e,c*d-a*f,a*e-b*d)
    det=a*n[0]+b*n[1]+c*n[2]
    if abs(det)<1e-10:
        return (a,b,c,d,e,f,g,h,i)
    return tuple(v/det for v in n)


def direction(m,v):
    x,y,z=v
    return (m[0]*x+m[1]*y+m[2]*z,m[3]*x+m[4]*y+m[5]*z,m[6]*x+m[7]*y+m[8]*z)


def rotation(heading):
    angle=heading*pi/16
    return cos(angle),sin(angle)


def rotate2(x,y,c,s):
    return c*x-s*y,s*x+c*y


def attachment_offset(leptons,hull):
    if not isfinite(leptons):
        raise ValueError('Invalid turret offset')
    return rotate2(leptons*LEPTON_TO_MODEL,0,*rotation(hull))


def ground_projection(point):
    x,y,z=point
    return x,y*.5-z,y+z*.5


def voxel_center(limb, xyz):
    return tuple(a+(p+.5)*s for a,p,s in zip(limb.minimum,xyz,steps(limb)))
