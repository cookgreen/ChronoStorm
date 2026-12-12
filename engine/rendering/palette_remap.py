"""Candidate HSV remap, preserving the VPL-defined remap interval."""
from colorsys import rgb_to_hsv,hsv_to_rgb
from math import isfinite

def hsv_color(value):
    parts=tuple(float(x.strip()) for x in value.split(','))
    if len(parts)!=3 or not all(isfinite(x) and 0<=x<=255 for x in parts): raise ValueError('Invalid RA2 HSV color')
    return tuple(round(x*255) for x in hsv_to_rgb(*(x/255 for x in parts)))

def house_rgb(rules,owner,fallback):
    if not owner: return None
    # Campaign house definitions may be supplied separately by the engine.
    name=rules.get_string(owner,'Color','')
    value=rules.get_string('Colors',name,'') if name else ''
    return hsv_color(value) if value else fallback

def remap_palette(palette,base,first=16,last=31,*,saturation=1.):
    if len(palette)!=256 or not 0<=first<=last<=255: raise ValueError('Invalid remap palette/range')
    result=list(palette)
    if base is None: return result
    h,s,v=rgb_to_hsv(*(x/255 for x in base[:3]))
    if not isfinite(saturation) or not 0<=saturation<=1: raise ValueError('Invalid remap saturation')
    # Quantize the chosen house color first, matching the screenshot experiment.
    if saturation!=1.:
        base=tuple(round(c*255) for c in hsv_to_rgb(h,s*saturation,v))
        h,s,v=rgb_to_hsv(*(x/255 for x in base))
    peak=max(1,max(max(palette[i][:3]) for i in range(first,last+1)))
    for i in range(first,last+1):
        shade=max(palette[i][:3])/peak
        # Preserve source ramp ordering and the specified house color at its peak.
        rgb=hsv_to_rgb(h,min(1.,s*(1.+.18*(1-shade))),min(1.,v*shade))
        result[i]=tuple(round(x*255) for x in rgb)
    return result

def lit_palette(palette,factors):
    return tuple(tuple(max(0,min(255,round(c*k/256))) for c,k in zip(rgb[:3],factors)) for rgb in palette)


def rgb565_palette(palette,factors=(256,256,256)):
    """Optional 5/6/5 display quantization; standard expansion, not native MMX parity."""
    return tuple(tuple(round((min(255,max(0,int(c*k/256)))>>shift)*255/((1<<(8-shift))-1))
                       for c,k,shift in zip(rgb[:3],factors,(3,2,3))) for rgb in palette)
