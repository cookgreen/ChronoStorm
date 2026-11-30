"""Bounded Westwood VXL/HVA reader (single embedded palette)."""
from dataclasses import dataclass
from math import isfinite, cos, sin, pi
import struct

def name(raw):
    return raw.split(b'\0',1)[0].decode('ascii').casefold()

def finite(values):
    if not all(isfinite(v) and abs(v)<1e6 for v in values):
        raise ValueError('Invalid transform')
    return values

@dataclass(frozen=True)
class Limb:
    name: str
    size: tuple
    scale: float
    matrix: tuple
    minimum: tuple
    maximum: tuple
    voxels: tuple

class Vxl:
    def __init__(self,data):
        if len(data)<802 or not data.startswith(b'Voxel Animation'):
            raise ValueError('Invalid VXL signature')
        palettes, heads, tails, body_size = struct.unpack_from('<4I',data,16)
        start=802+28*heads
        tail=start+body_size
        if palettes!=1 or not 1<=heads==tails<=128 or tail+92*tails>len(data):
            raise ValueError('Unsupported VXL layout')
        self.palette=tuple(tuple(data[i:i+3]) for i in range(34,802,3))
        body=memoryview(data)[start:tail]
        self.limbs=[]
        total=0
        for i in range(heads):
            label=name(data[802+28*i:818+28*i])
            a,b,c,scale=struct.unpack_from('<IIIf',data,tail+92*i)
            mat=finite(struct.unpack_from('<12f',data,tail+92*i+16))
            bounds=finite(struct.unpack_from('<6f',data,tail+92*i+64))
            dims=tuple(data[tail+92*i+88:tail+92*i+91])
            w,h,d=dims
            count=w*h
            finite((scale,))
            if not min(dims) or a+4*count>len(body) or b+4*count>len(body) or c>len(body):
                raise ValueError('Invalid span table')
            if any(bounds[j+3]<bounds[j] for j in range(3)):
                raise ValueError('Invalid bounds')
            voxels=[]
            for j in range(count):
                p=struct.unpack_from('<i',body,a+j*4)[0]
                end=struct.unpack_from('<i',body,b+j*4)[0]
                if p==end==-1:
                    continue
                if not 0<=p<=end<len(body)-c:
                    raise ValueError('Invalid span offset')
                p+=c
                limit=c+end+1
                z=0
                while z<d:
                    if p>=limit: raise ValueError('Truncated span')
                    z+=body[p];p+=1
                    if z==d: break
                    if z>d or p>=limit: raise ValueError('Invalid span skip')
                    n=body[p];p+=1
                    if z+n>d or p+2*n>=limit or body[p+2*n]!=n:
                        raise ValueError('Invalid span run')
                    if n==0: raise ValueError('Empty run')
                    total+=n
                    if total>1_000_000: raise ValueError('Voxel limit exceeded')
                    for k in range(n):
                        voxels.append((j%w,j//w,z+k,body[p+2*k],body[p+2*k+1]))
                    p+=2*n+1;z+=n
            self.limbs.append(Limb(label,dims,scale,mat,bounds[:3],bounds[3:],tuple(voxels)))

class Hva:
    def __init__(self,data):
        if len(data)<24: raise ValueError('Truncated HVA')
        frames,count=struct.unpack_from('<II',data,16)
        if not 1<=frames<=4096 or not 1<=count<=128 or len(data)!=24+count*16+frames*count*48:
            raise ValueError('Invalid HVA dimensions')
        self.names=[name(data[24+i*16:40+i*16]) for i in range(count)]
        if len(set(self.names))!=count: raise ValueError('Duplicate HVA limb')
        self.frames=frames
        self.data=data
    def matrix(self,frame,limb):
        i=self.names.index(limb.casefold())
        return finite(struct.unpack_from('<12f',self.data,24+16*len(self.names)+48*((frame%self.frames)*len(self.names)+i)))

def project(model,hva=None,frame=0,facing=0):
    """Approximate orthographic projection; returns depth-sorted colored points."""
    points=[]
    angle=facing*pi/4
    ca,sa=cos(angle),sin(angle)
    for limb in model.limbs:
        sf=tuple((b-a)/n for a,b,n in zip(limb.minimum,limb.maximum,limb.size))
        m=hva.matrix(frame,limb.name) if hva else limb.matrix
        t=tuple(m[i*4+3]*(limb.scale*sf[i] if hva else 1) for i in range(3))
        for x,y,z,color,_ in limb.voxels:
            v=tuple(a+(p+.5)*s for a,p,s in zip(limb.minimum,(x,y,z),sf))
            X,Y,Z=(sum(m[i*4+j]*v[j] for j in range(3))+t[i] for i in range(3))
            rx,ry=ca*X-sa*Y,sa*X+ca*Y
            points.append((ry+Z*.5,rx,ry*.5-Z,color))
    return sorted(points)
