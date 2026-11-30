"""Provisional RA2 16-index remap ramp; preserve every other palette entry."""
def faction_palette(palette,owner):
    result=list(palette)
    if len(result)!=256: raise ValueError('Expected 256-color palette')
    key=owner.casefold()
    if key not in ('soviet','allied'): return result
    base=(230,42,35) if key=='soviet' else (40,112,240)
    for i in range(16,32):
        original=result[i]
        # Preserve source brightness ordering instead of assuming index order.
        value=max(original[:3])/255
        result[i]=tuple(round(min(255,c*value)) for c in base)
    return result
