"""Westwood VPL indexed shade table (format documented at ModEnc / VPL)."""
import struct
from math import isfinite


class Vpl:
    def __init__(self,data):
        if len(data)<784: raise ValueError('Truncated VPL header/palette')
        self.first_remap,self.last_remap,count,self.reserved=struct.unpack_from('<4I',data)
        if not 0<=self.first_remap<=self.last_remap<=255 or not 1<=count<=32 or len(data)!=784+256*count:
            raise ValueError('Invalid VPL section layout')
        self.palette=tuple(tuple(data[i:i+3]) for i in range(16,784,3))
        self.sections=tuple(data[784+i*256:784+(i+1)*256] for i in range(count))

    def lookup(self,color,dot):
        if not 0<=color<256 or not isfinite(dot): raise ValueError('Invalid VPL sample')
        # Full signed normal/light dot spans the authored dark-to-light table.
        # Exact Westwood light transform and section quantization still need comparison.
        section=min(len(self.sections)-1,max(0,int((max(-1.,min(1.,dot))+1.)*.5*len(self.sections))))
        return self.index(color,section)

    def index(self,color,section):
        if not 0<=color<256 or not 0<=section<len(self.sections): raise ValueError('VPL index out of range')
        return self.sections[section][color]
