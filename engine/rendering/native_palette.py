"""RGB565 LightConvert arithmetic verified against public YR palette observations.

The table calculation is separate from the scene's brightness and RGB profile.
The combined-factor adapter is deliberately provisional.
"""
from functools import lru_cache


def scale16(milli):
    return max(0, min(2000, int(milli))*65536-1)//1000


def brightness_row(brightness, a=127, rows=53):
    if rows not in (1,27,53) or not 0<=a<=255: raise ValueError('Invalid palette selector')
    q=min(254,max(0,int(brightness))*261//2048)
    return min(rows-1,a*q*(rows-1)//32258)


def palette_word(rgb, index, row, scales, rows=53, *, house=False, plain=False):
    if rows not in (1,27,53) or not 0<=row<rows or not 0<=index<=255: raise ValueError('Invalid palette row/index')
    if index==0 and not plain: return 0
    if house and 240<=index<=254:
        d=min(max(0,rows*30//200-1),(rows-1)//2)
        factor=row*65536//d if d and row<=d else 65536
        factors=(factor,)*3
    else:
        factors=tuple(s if rows==1 else s*2*row//(rows-1) for s in scales)
    lit=tuple(min(255,int(c)*s//65536 if plain else int(c)*(s//16)//4096) for c,s in zip(rgb,factors))
    r,g,b=lit
    return (r//8<<11)|(g//4<<5)|(b//8)


def unpack565(word):
    # Standard rounded display expansion; the actual DirectDraw presentation
    # profile is a separate hardware-dependent validation domain.
    return (round((word>>11&31)*255/31),round((word>>5&63)*255/63),round((word&31)*255/31))


@lru_cache(maxsize=256)
def combined_palette(palette, factors, house=True):
    """Map existing combined environment bins to a neutral 53-row selector.

    This is NOT native cell light gathering. Full scene parity requires
    independent brightness, RGB profile, and actual A-buffer samples.
    """
    scales=tuple(scale16(round(k*1000/256)) for k in factors)
    row=brightness_row(1000)
    return tuple(unpack565(palette_word(rgb,i,row,scales,house=house)) for i,rgb in enumerate(palette))

@lru_cache(maxsize=256)
def scene_palette(palette,profile,house=True):
    brightness,rgb=profile
    scales=tuple(scale16(v) for v in rgb)
    row=brightness_row(brightness)
    return tuple(unpack565(palette_word(c,i,row,scales,house=house)) for i,c in enumerate(palette))
