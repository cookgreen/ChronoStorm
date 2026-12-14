"""Measured YR house-ramp factors and independent byte HSV arithmetic.

The source factor bits are numeric observations documented by VERA20K,
src/rules/house_colors.rs; original ramp output is checked independently.
"""
from struct import pack,unpack
from colorsys import rgb_to_hsv

SAT_BITS=(1061429930,1061912328,1062373812,1062805098,1063205242,1063567598,1063903447,1064205751,1064469732,1064703610,1064902192,1065062663,1065190020,1065281017,1065334856,1065353216)
VAL_BITS=(1065030846,1063823944,1063205242,1062482703,1061674597,1060779958,1059804698,1058755259,1057627741,1055936708,1053478498,1050932485,1048054973,1042662795,1034310191,621621248)
SAT=unpack('<16f',pack('<16I',*SAT_BITS))
VAL=unpack('<16f',pack('<16I',*VAL_BITS))

def parse_hsv(raw):
    value=tuple(int(x.strip()) for x in raw.split(','))
    if len(value)!=3 or any(not 0<=x<=255 for x in value): raise ValueError('Expected byte HSV')
    return value

def byte_rgb(hsv):
    h,s,v=hsv
    if not all(isinstance(x,int) and 0<=x<=255 for x in hsv): raise ValueError('Expected byte HSV')
    sextant,fraction=divmod(h*6,255)
    low=v*(255-s)//255
    fall=v*(255-fraction*s//255)//255
    rise=v*(255-(255-fraction)*s//255)//255
    return ((v,rise,low),(fall,v,low),(low,v,rise),(low,fall,v),(rise,low,v),(v,low,fall))[sextant%6]

def ramp(hsv):
    h,s,v=hsv
    return tuple(byte_rgb((h,int(s*a),int(v*b))) for a,b in zip(SAT,VAL))

def apply(palette,hsv,first=16,last=31):
    if len(palette)!=256 or (first,last)!=(16,31): raise ValueError('Native remap requires the observed 16..31 interval')
    result=list(palette)
    if hsv is not None: result[first:last+1]=ramp(hsv)
    return result

def from_rgb(rgb):
    """Fallback only: RGB-derived HSV is not the original selected color scheme."""
    return tuple(round(x*255) for x in rgb_to_hsv(*(c/255 for c in rgb[:3])))

# ChronoStorm roster color slots map to actual stock Rules color names.
# This is our roster policy, not a recovered original multiplayer slot table.
ROSTER_SCHEMES=('DarkRed','DarkBlue','Gold','Green','Purple','DarkSky','Orange','LightGrey')

def rules_house_hsv(rules,owner):
    name=rules.get_string(owner,'Color','')
    if not name:
        faction,sep,slot=owner.casefold().partition(':')
        if faction in ('soviet','allied'):
            if sep:
                try: i=int(slot)
                except ValueError: return None
                if not 2<=i<len(ROSTER_SCHEMES): return None
            else: i=0 if faction=='soviet' else 1
            name=ROSTER_SCHEMES[i]
    raw=rules.get_string('Colors',name,'') if name else ''
    return parse_hsv(raw) if raw else None
