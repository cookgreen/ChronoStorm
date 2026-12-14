"""RB14-V candidate lighting models. Native calibration is not yet established."""
from dataclasses import dataclass
from math import sqrt,isfinite,cos,sin,pi
from parsers.voxel_pose import direction,rotate2

# Source: Phobos VoxelLightSource documentation. Z sign conversion is a
# candidate for our renderer's upward Z convention, not a verified mapping.
PHOBOS_VECTOR=(.201,-.907,-.362)
LEGACY_VECTOR=(-.4,-.5,.768)
RETAIL_CANDIDATE=(.201,-.907,.362)
# Observed YR startup light in native camera basis, not ChronoStorm axes.
NATIVE_CAMERA_LIGHT=(-.49999943375587463,-.7071059942245483,.49999943375587463)


def native_page(normal,draw_matrix,count=32):
    """Independent diagnostic model for the observed ordinary-unit 3x4 draw basis."""
    light=tuple(sum(draw_matrix[i+4*j]*NATIVE_CAMERA_LIGHT[j] for j in range(3)) for i in range(3))
    half=normalize((light[0],light[1],light[2]+1))
    d=max(0.,dot(normal,light));h=max(0.,dot(normal,half))
    return min(count-1,max(0,int(16*(d+h/(3-2*h)))))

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

def resolve_raster(mode):
    # Legacy config values migrate; the Splat implementation no longer exists.
    mode='ordered' if mode=='splat' else mode
    if mode not in ('ordered','solid','fixed'): raise ValueError('Unknown raster mode')
    return mode

@dataclass(frozen=True)
class VoxelLighting:
    mode: str='legacy'
    light: tuple=LEGACY_VECTOR
    view: tuple=(0.,-.447214,.894427)
    specular: float=3.
    rgb565: bool=False
    raster: str='ordered'
    native565: bool=False
    native_remap: bool=True
    def __post_init__(self):
        object.__setattr__(self,'raster',resolve_raster(self.raster))
        if self.mode not in ('legacy','retail','corrected','custom','reference'): raise ValueError('Unknown lighting mode')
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
        # Visual baseline favored model-up viewing for the provisional camera.
        return cls(mode,vec,(0.,0.,1.) if mode!='legacy' else (0.,-.447214,.894427),
                   rgb565=rules.get_bool('AudioVisual','ChronoStormRGB565',False),
                   raster=rules.get_string('AudioVisual','ChronoStormVoxelRaster','ordered').casefold(),
                   native565=rules.get_bool('AudioVisual','ChronoStormNative565',False),
                   native_remap=rules.get_bool('AudioVisual','ChronoStormNativeRemap',True))
    @property
    def remap_saturation(self):
        return .65 if self.mode=='reference' else 1.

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
        page=min(count-1,max(0,int(value*count)))
        if self.mode=='reference' and count>1:
            # Screenshot-calibrated artistic profile, not native page selection.
            low,high=round(4*(count-1)/31),round(22*(count-1)/31)
            page=low+round(page*(high-low)/(count-1))
        return page
    def diffuse(self,normal):
        return dot(normalize(normal),self.light)
