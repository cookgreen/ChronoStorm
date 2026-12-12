"""RB14-V candidate lighting models. Native calibration is not yet established."""
from dataclasses import dataclass
from math import sqrt,isfinite,cos,sin,pi
from parsers.voxel_pose import direction,rotate2

# Source: Phobos VoxelLightSource documentation. Z sign conversion is a
# candidate for our renderer's upward Z convention, not a verified mapping.
PHOBOS_VECTOR=(.201,-.907,-.362)
LEGACY_VECTOR=(-.4,-.5,.768)
RETAIL_CANDIDATE=(.201,-.907,.362)

def normalize(v):
    if len(v)!=3 or not all(isfinite(x) for x in v): raise ValueError('Invalid light/normal vector')
    length=sqrt(sum(x*x for x in v))
    if length<1e-9: return (0.,0.,0.)
    return tuple(x/length for x in v)

def dot(a,b):
    return max(-1.,min(1.,sum(x*y for x,y in zip(a,b))))

def transformed_normal(normal_matrix,normal,yaw,pitch=0.,slope=0.):
    x,y,z=direction(normal_matrix,normal)
    x,z=rotate2(x,z,cos(pitch),sin(pitch))
    x,y=rotate2(x,y,cos(yaw),sin(yaw))
    x,z=rotate2(x,z,cos(slope),sin(slope))
    return normalize((x,y,z))

@dataclass(frozen=True)
class VoxelLighting:
    mode: str='legacy'
    light: tuple=LEGACY_VECTOR
    view: tuple=(0.,-.447214,.894427)
    specular: float=3.
    def __post_init__(self):
        if self.mode not in ('legacy','retail','corrected','custom'): raise ValueError('Unknown lighting mode')
        if not isfinite(self.specular) or self.specular<1: raise ValueError('Specular must be >=1')
        for key in ('light','view'):
            v=normalize(getattr(self,key))
            if not any(v): raise ValueError('Zero light/view direction')
            object.__setattr__(self,key,v)
    @classmethod
    def from_rules(cls,rules):
        mode=rules.get_string('AudioVisual','ChronoStormVoxelLighting','retail').casefold()
        if rules.get_bool('AudioVisual','UseFixedVoxelLighting',False) and mode=='retail': mode='corrected'
        raw=rules.get_string('AudioVisual','VoxelLightSource','')
        vec=LEGACY_VECTOR if mode=='legacy' else RETAIL_CANDIDATE
        if raw:
            v=tuple(float(x.strip()) for x in raw.split(','))
            if len(v)!=3: raise ValueError('VoxelLightSource expects XYZ')
            vec=(v[0],v[1],-v[2])
        return cls(mode,vec)
    def section(self,normal,count=32):
        if count<1: raise ValueError('Empty shade table')
        n=normalize(normal)
        d=dot(n,self.light)
        if self.mode=='legacy':
            value=(d+1.)*.5
        else:
            # Independent implementation of a diffuse plus bounded rational
            # specular candidate, motivated by public VPL format research.
            half=normalize(tuple(a+b for a,b in zip(self.light,self.view)))
            h=max(0.,dot(n,half))
            highlight=h/(self.specular-(self.specular-1.)*h)
            value=(max(0.,d)+highlight)*.5
        return min(count-1,max(0,int(value*count)))
    def diffuse(self,normal):
        return dot(normalize(normal),self.light)
