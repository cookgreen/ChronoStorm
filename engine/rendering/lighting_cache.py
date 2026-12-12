"""Bounded immutable surface tint cache, with alpha preservation."""
from collections import OrderedDict
import pygame

NEUTRAL=(256,256,256)

class LightingCache:
    def __init__(self,max_bytes=16*1024*1024):
        self.max_bytes=max_bytes
        self.entries=OrderedDict()
        self.bytes=0
    def tint(self,image,factors):
        if image is None or factors==NEUTRAL: return image
        key=(id(image),factors)
        if key in self.entries:
            self.entries.move_to_end(key)
            return self.entries[key][1]
        out=image.copy()
        if max(factors)<=256:
            out.fill(tuple(round(v*255/256) for v in factors),special_flags=pygame.BLEND_RGB_MULT)
        else:
            # Brightening cannot be implemented by a multiplier blend alone.
            # This path runs only on a cache miss and never changes source alpha.
            for y in range(out.get_height()):
                for x in range(out.get_width()):
                    c=out.get_at((x,y))
                    if c.a: out.set_at((x,y),tuple(min(255,round(c[i]*factors[i]/256)) for i in range(3))+(c.a,))
        size=out.get_width()*out.get_height()*out.get_bytesize()
        if size<=self.max_bytes:
            self.entries[key]=(image,out,size)
            self.bytes+=size
            while self.bytes>self.max_bytes:
                _,(_,_,n)=self.entries.popitem(last=False)
                self.bytes-=n
        return out
