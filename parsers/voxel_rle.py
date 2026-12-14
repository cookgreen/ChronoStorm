"""Bounded original VXL column spans, retained without expanding the run stream."""
from dataclasses import dataclass
from struct import unpack_from

@dataclass(frozen=True)
class RawSection:
    body: memoryview
    starts: int
    ends: int
    data: int
    size: tuple

    def bounds(self,column):
        w,h,_=self.size
        if not 0<=column<w*h: raise ValueError('Invalid RLE column')
        a=unpack_from('<i',self.body,self.starts+4*column)[0]
        b=unpack_from('<i',self.body,self.ends+4*column)[0]
        if a==b==-1: return None
        if not 0<=a<=b<len(self.body)-self.data: raise ValueError('Invalid RLE offsets')
        return self.data+a,self.data+b

    def events(self,column,reverse=False):
        """Yield skip or occupied color/normal events, preserving run boundaries.

        Even zero-count runs consume bytes. Do not collapse skips: the
        packed cursor can produce different carries for separate runs.
        """
        bounds=self.bounds(column)
        if bounds is None: return
        lo,hi=bounds
        p=hi if reverse else lo
        z=0;limit=self.size[2]
        def read():
            nonlocal p
            if not lo<=p<=hi: raise ValueError('Truncated RLE column')
            value=self.body[p];p+=-1 if reverse else 1
            return value
        while z<limit:
            if not reverse:
                skip=read();z+=skip
                if z>limit: raise ValueError('RLE skip exceeds column')
                yield ('skip',skip,0)
                # Existing RA2 assets permit an empty terminal skip.
                if z==limit and p>hi: break
            count=read()
            if z+count>limit: raise ValueError('RLE run exceeds column')
            for _ in range(count):
                a,b=read(),read()
                yield ('voxel',b,a) if reverse else ('voxel',a,b)
            z+=count
            read()  # duplicate count / leading count in reverse
            if reverse:
                skip=read();z+=skip
                if z>limit: raise ValueError('RLE skip exceeds column')
                yield ('skip',skip,0)
        if z!=limit: raise ValueError('Incomplete RLE column')


def read_sections(raw):
    if len(raw)<802 or not raw.startswith(b'Voxel Animation'): raise ValueError('Invalid VXL signature')
    palettes,heads,tails,body_size=unpack_from('<4I',raw,16)
    start=802+28*heads;end=start+body_size
    if palettes!=1 or not 1<=heads==tails<=128 or end+92*tails>len(raw): raise ValueError('Invalid VXL layout')
    body=memoryview(raw)[start:end]
    sections=[]
    for i in range(heads):
        off=end+92*i
        a,b,c=unpack_from('<3I',raw,off)
        size=tuple(raw[off+88:off+91])
        count=size[0]*size[1]
        if not min(size) or max(a,b)+4*count>len(body) or c>len(body): raise ValueError('Invalid span tables')
        sections.append(RawSection(body,a,b,c,size))
    return tuple(sections)
