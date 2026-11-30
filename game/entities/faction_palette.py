"""Provisional RA2 16-index remap ramp; preserve every other palette entry."""
from game.world.stock_setup import owner_color

def faction_palette(palette,owner):
    result=list(palette)
    if len(result)!=256: raise ValueError('Expected 256-color palette')
    base=owner_color(owner)
    if base is None: return result
    for i in range(16,32):
        original=result[i]
        # Preserve source brightness ordering instead of assuming index order.
        value=max(original[:3])/255
        result[i]=tuple(round(min(255,c*value)) for c in base)
    return result
