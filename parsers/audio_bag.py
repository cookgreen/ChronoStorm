"""RA2 GABA v2 sound index and IMA ADPCM/PCM decoder.
Validated against retail RA2 audio.idx/audio.bag. Unsupported formats fail closed.
"""
import io
import struct
import wave
from array import array
from dataclasses import dataclass
from sys import byteorder

_STEP = (7,8,9,10,11,12,13,14,16,17,19,21,23,25,28,31,34,37,41,45,50,55,
         60,66,73,80,88,97,107,118,130,143,157,173,190,209,230,253,279,307,
         337,371,408,449,494,544,598,658,724,796,876,963,1060,1166,1282,1411,
         1552,1707,1878,2066,2272,2499,2749,3024,3327,3660,4026,4428,4871,
         5358,5894,6484,7132,7845,8630,9493,10442,11487,12635,13899,15289,
         16818,18500,20350,22385,24623,27086,29794,32767)
_INDEX = (-1,-1,-1,-1,2,4,6,8)

def decode_ima(data, channels, block_size):
    if channels not in (1,2) or block_size < 4*channels:
        raise ValueError('Invalid ADPCM block layout')
    output=array('h')
    for pos in range(0,len(data),block_size):
        block=data[pos:pos+block_size]
        if len(block)<4*channels:
            raise ValueError('Truncated ADPCM block')
        streams=[]; states=[]
        for c in range(channels):
            predictor,index,reserved=struct.unpack_from('<hBB',block,4*c)
            if index>88 or reserved:
                raise ValueError('Invalid IMA header')
            streams.append([predictor]);states.append([predictor,index])
        payload=block[4*channels:]
        if channels==2 and len(payload)%8:
            raise ValueError('Unbalanced stereo IMA block')
        for i in range(0,len(payload),4*channels):
            for c in range(channels):
                predictor,index=states[c]
                for value in payload[i+4*c:i+4*(c+1)]:
                    for nibble in (value&15,value>>4):
                        step=_STEP[index]
                        diff=(step>>3)+(step if nibble&4 else 0)+(step>>1 if nibble&2 else 0)+(step>>2 if nibble&1 else 0)
                        predictor=max(-32768,min(32767,predictor+(-diff if nibble&8 else diff)))
                        index=max(0,min(88,index+_INDEX[nibble&7]))
                        streams[c].append(predictor)
                states[c]=[predictor,index]
        for samples in zip(*streams):
            output.extend(samples)
    if byteorder!='little':
        output.byteswap()
    return output.tobytes()

@dataclass(frozen=True)
class AudioEntry:
    offset: int
    size: int
    rate: int
    flags: int
    block_size: int

class AudioBag:
    def __init__(self,index,bag):
        if len(index)<12:
            raise ValueError('Truncated audio index')
        magic,version,count=struct.unpack_from('<4sII',index)
        if magic!=b'GABA' or version!=2 or count>100000 or len(index)!=12+36*count:
            raise ValueError('Unsupported audio index')
        self.bag=bag
        self.entries={}
        for i in range(count):
            name,offset,size,rate,flags,block=struct.unpack_from('<16s5I',index,12+36*i)
            name=name.split(b'\x00',1)[0].decode('ascii').casefold()
            if not name or name in self.entries or offset+size>len(bag) or not 8000<=rate<=192000:
                raise ValueError('Invalid audio entry')
            self.entries[name]=AudioEntry(offset,size,rate,flags,block)

    def wav(self,name):
        entry=self.entries.get(name.casefold())
        if entry is None:
            return None
        data=self.bag[entry.offset:entry.offset+entry.size]
        channels=2 if entry.flags&1 else 1
        if entry.flags in (12,13):
            data=decode_ima(data,channels,entry.block_size)
        elif entry.flags not in (6,7):
            raise ValueError('Unsupported audio codec')
        if len(data)%(2*channels):
            raise ValueError('Incomplete PCM sample')
        out=io.BytesIO()
        with wave.open(out,'wb') as writer:
            writer.setnchannels(channels)
            writer.setsampwidth(2)
            writer.setframerate(entry.rate)
            writer.writeframes(data)
        return out.getvalue()
