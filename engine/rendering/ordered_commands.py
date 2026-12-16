"""Compile buffered RLE commands without changing ordered byte-depth stores.

Opaque packed-cursor replay remains in ordered_voxel (its carry semantics are
different). Commands preserve *every* write candidate, including zero colors;
compositing separately flattened part images would not be equivalent.
"""
from array import array
from engine.rendering.ordered_voxel import BUFFER_FORWARD,BUFFER_REVERSE
from engine.rendering.native_ordered import backend

class BufferedSection:
    def __init__(self,section):
        self.section=section
        self.columns={}
        self.native_columns={}
    def decoded(self,reverse):
        if reverse not in self.columns:
            w,h,d=self.section.size
            columns=[]
            for col in range(w*h):
                z=0;data=bytearray()
                for kind,a,b in self.section.events(col,reverse):
                    if kind=='skip': z+=a
                    else:
                        data.extend((z,a,b));z+=1
                columns.append(bytes(data))
            self.columns[reverse]=tuple(columns)
        return self.columns[reverse]

    def commands(self,p,pages,shade,table=None):
        nx,ny,nz=p['sizes']
        if tuple(p['sizes'])!=self.section.size or p['entry'] not in (BUFFER_FORWARD,BUFFER_REVERSE):
            raise ValueError('Invalid buffered command parameters')
        native=backend()
        if native is not None and table is not None:
            reverse=p['entry']==BUFFER_REVERSE
            if reverse not in self.native_columns:
                self.native_columns[reverse]=native.decode(self.section,reverse)
            return native.commands(self.native_columns[reverse],p,pages,table)
        columns=self.decoded(p['entry']==BUFFER_REVERSE)
        xy=p['axis_xy'];zs=p['axis_z'];ox,oy=p['origin_xy'];oz=p['origin_z']
        base,dx,dy=p['column_steps']
        zx=[z*xy[2][0] for z in range(nz)]
        zy=[z*xy[2][1] for z in range(nz)]
        zz=[z*zs[2] for z in range(nz)]
        lut=tuple(bytes(shade(c,page) for c in range(256)) for page in sorted(set(pages)))
        lookup=dict(zip(sorted(set(pages)),lut))
        tables=tuple(lookup[p] for p in pages)
        out=array('I');append=out.append
        for y in range(ny):
            row=base+y*dy;rx=ox+y*xy[1][0];ry=oy+y*xy[1][1];rz=oz+y*zs[1]
            for x in range(nx):
                col=row+x*dx
                if not 0<=col<len(columns): raise ValueError('Invalid RLE column')
                data=columns[col]
                if not data: continue
                cx=rx+x*xy[0][0];cy=ry+x*xy[0][1];cz=rz+x*zs[0]
                for i in range(0,len(data),3):
                    z=data[i];color=tables[data[i+2]][data[i+1]]
                    address=((cy+zy[z])&0xff00)|(((cx+zx[z])&65535)>>8)
                    depth=((cz+zz[z])&65535)>>8
                    append(address|(color<<16)|(depth<<24))
        return out

def apply_commands(target,commands,track=False,native_allowed=True):
    """Strict byte-depth acceptance; the neighbor store is unconditional."""
    if track:
        for word in commands: target.store(word&65535,(word>>16)&255,word>>24)
        return
    native=backend() if native_allowed else None
    if native is not None and isinstance(commands,array) and commands.typecode=='I':
        native.replay(target,commands);return
    pixels=target.indices;depth=target.depth
    for word in commands:
        a=word&65535;z=word>>24
        if z<=depth[a]: continue
        c=(word>>16)&255
        pixels[a]=c;depth[a]=z
        if a<65535:
            pixels[a+1]=c;depth[a+1]=z
