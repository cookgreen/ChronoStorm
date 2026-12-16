"""Runtime adapter for the observed RLE painter.

Geometry cache stores palette indices, not RGB. Flat facing matrices are measured
YR data; HVA scaling, attachment pivots, shadow and gameplay phase remain candidates.
"""
from collections import OrderedDict
from functools import lru_cache
from struct import pack,iter_unpack
from math import cos,sin,pi
from dataclasses import dataclass
import pygame
from engine.rendering.native_camera import draw_matrix
from engine.rendering.ordered_geometry import prepare
from engine.rendering.ordered_voxel import Visibility
from engine.rendering.ordered_commands import BufferedSection,apply_commands
from engine.rendering.native_ordered import backend
from engine.rendering.voxel_lighting import native_page
from engine.rendering.fixed_voxel import shadow_column_points
from parsers.voxel_pose import transform,limb_matrix,LEPTON_TO_MODEL,normal_transform,direction
from engine.rendering.terrain_pose import tilt_camera,FLAT,linear
from parsers.voxel_normals import NORMALS
from parsers.voxel_rle import read_sections

def camera_for_heading(heading):
    # Existing gameplay convention: heading 0 faces screen right; 8 down.
    # Measured native step 4 faces right; 12 down.
    return draw_matrix((int(heading)+4)%32)

def pose_camera(heading,gradient=FLAT):
    return tilt_camera(camera_for_heading(heading),camera_for_heading(0),gradient)

def project_offset(camera,leptons):
    x,y,z=transform(camera,(leptons*LEPTON_TO_MODEL,0,0))
    return x,-y,z

def pitched_matrix(m,limb,elevation):
    if not elevation: return m
    a=elevation*pi/24;c,s=cos(a),sin(a)
    px,_,pz=transform(m,(limb.minimum[0],(limb.minimum[1]+limb.maximum[1])/2,(limb.minimum[2]+limb.maximum[2])/2))
    x=tuple(c*m[i]-s*m[8+i] for i in range(4))
    z=tuple(s*m[i]+c*m[8+i] for i in range(4))
    return (*x[:3],x[3]+px-c*px+s*pz,*m[4:8],*z[:3],z[3]+pz-s*px-c*pz)

@lru_cache(maxsize=128)
def flat_pages(kind,heading,count):
    if kind not in (2,4): raise ValueError('Unsupported ordered normal table')
    camera=camera_for_heading(heading)
    pages=bytearray(256)
    for i,n in enumerate(NORMALS[kind]): pages[i]=native_page(n,camera,count)
    for i in range(253,256): pages[i]=min(16,count-1)
    return bytes(pages)

@lru_cache(maxsize=512)
def articulated_pages(kind,heading,count,gradient,normal_matrix):
    from engine.rendering.voxel_lighting import normalize
    if kind not in (2,4): raise ValueError('Unsupported ordered normal table')
    camera=pose_camera(heading,gradient)
    pages=bytearray(256)
    for i,n in enumerate(NORMALS[kind]): pages[i]=native_page(normalize(direction(normal_matrix,n)),camera,count)
    for i in range(253,256): pages[i]=min(16,count-1)
    return bytes(pages)

IDENTITY=(1.,0.,0.,0.,1.,0.,0.,0.,1.)

@dataclass(frozen=True)
class IndexedPose:
    body: bytes  # little-endian address + palette index
    shadow: bytes  # little-endian address
    @property
    def size(self): return len(self.body)+len(self.shadow)

class OrderedScene:
    MAX_BYTES=2*1024*1024
    MAX_POSES=64
    MAX_PART_BYTES=4*1024*1024
    MAX_PARTS=128
    def __init__(self,parts,raw_parts,vpl,turret_offset,shadow_index):
        self.parts=tuple((role,model,motion,read_sections(raw)) for (role,model,motion,_),raw in zip(parts,raw_parts))
        if len(self.parts)!=len(parts): raise ValueError('Missing ordered raw parts')
        self.vpl=vpl;self.turret_offset=turret_offset;self.shadow_index=shadow_index
        self.shade_table=b''.join(vpl.sections) if vpl else bytes(range(256))
        self.cache=OrderedDict();self.bytes=0;self.hits=0;self.misses=0
        self.part_cache=OrderedDict();self.part_bytes=0;self.part_hits=0;self.part_misses=0
        self.compiled=tuple(tuple(BufferedSection(s) for s in sections) for _,_,_,sections in self.parts)
        self.shadow_points={i:tuple(shadow_column_points(model.limbs[shadow_index]))
                            for i,(role,model,_,_) in enumerate(self.parts)
                            if role=='body' and 0<=shadow_index<len(model.limbs)}
        self.has_turret=any(role!='body' for role,*_ in self.parts)
        self.has_barrel=any(role=='barrel' for role,*_ in self.parts)

    def pose_key(self,frame,hull,turret,elevation,gradient=FLAT):
        return (tuple(frame%m.frames if m else 0 for _,_,m,_ in self.parts),hull%32,turret%32 if self.has_turret else hull%32,elevation if self.has_barrel else 0,tuple(gradient))

    def pose(self,frame,hull,turret,elevation,gradient=FLAT):
        key=self.pose_key(frame,hull,turret,elevation,gradient)
        if key in self.cache:
            self.hits+=1;self.cache.move_to_end(key);return self.cache[key]
        self.misses+=1
        target=Visibility();shadow=b''
        hull_camera=pose_camera(hull,gradient)
        for part,(role,model,motion,sections) in enumerate(self.parts):
            heading=hull if role=='body' else turret
            offset=(0,0,0) if role=='body' else project_offset(hull_camera,self.turret_offset)
            part_key=(part,frame%motion.frames if motion else 0,heading%32,elevation if role=='barrel' else 0,gradient,offset)
            if part_key in self.part_cache:
                self.part_hits+=1;self.part_cache.move_to_end(part_key)
                streams,mask,cost=self.part_cache[part_key]
            else:
                self.part_misses+=1
                camera=pose_camera(heading,gradient)
                streams=[];mask=set()
                for i,(limb,section) in enumerate(zip(model.limbs,sections)):
                    matrix=limb_matrix(limb,motion,frame)
                    if role=='barrel': matrix=pitched_matrix(matrix,limb,elevation)
                    if self.vpl:
                        kind=model.limbs[0].normal_type;count=len(self.vpl.sections)
                        normal=normal_transform(matrix)
                        pages=flat_pages(kind,heading,count) if gradient==FLAT and normal==IDENTITY else articulated_pages(kind,heading,count,gradient,normal)
                    else: pages=bytes(256)
                    params,project=prepare(limb,matrix,camera,screen_offset=offset)
                    streams.append(self.compiled[part][i].commands(params,pages,self.vpl.index if self.vpl else lambda color,page:color,self.shade_table))
                    if role=='body' and i==self.shadow_index:
                        for point in self.shadow_points[part]:
                            x,y,_=project(point)
                            sx,sy=int(x+132),int(y+131)
                            for xx in (sx,sx+1):
                                if not (0<=xx<256 and 0<=sy<256): raise ValueError('Ordered shadow outside buffer')
                                mask.add(sy*256+xx)
                mask=b''.join(pack('<H',p) for p in sorted(mask));cost=sum(s.itemsize*len(s) for s in streams)+len(mask)
                if cost<=self.MAX_PART_BYTES:
                    self.part_cache[part_key]=(streams,mask,cost);self.part_bytes+=cost
                    while len(self.part_cache)>self.MAX_PARTS or self.part_bytes>self.MAX_PART_BYTES:
                        self.part_bytes-=self.part_cache.popitem(last=False)[1][2]
            for stream in streams: apply_commands(target,stream)
            # A single selected body limb owns the shadow. Its packed mask
            # is immutable and shared by exact poses with different turrets.
            if role=='body':shadow=mask
        native=backend()
        if native is not None:
            body=native.compact(target.indices)
        else:
            body=bytearray()
            # Native-sized index buffer: C-level nonzero scan avoids 65K Python iterations.
            import re
            for match in re.finditer(rb'[^\x00]+',target.indices):
                for address in range(match.start(),match.end()):
                    color=target.indices[address]
                    if not (0<address%256<255 and 0<address//256<255): raise ValueError('Ordered body touches buffer edge')
                    body.extend(pack('<HB',address,color))
        if not body: raise ValueError('Empty ordered pose')
        pose=IndexedPose(bytes(body),shadow)
        if pose.size<=self.MAX_BYTES:
            self.cache[key]=pose;self.bytes+=pose.size
            while len(self.cache)>self.MAX_POSES or self.bytes>self.MAX_BYTES:
                self.bytes-=self.cache.popitem(last=False)[1].size
        return pose

    def surface(self,pose,palette,size,anchor,shadow_enabled=True):
        native=backend()
        if native is not None:
            # The default SDL 32-bit surface on little-endian hosts is BGRA.
            # Matching its masks avoids per-blit format conversion for cached sprites.
            import sys
            bgra=sys.byteorder=='little'
            rgba=native.rgba(pose,palette,size,anchor,shadow_enabled,bgra=bgra)
            return pygame.image.frombytes(bytes(rgba),size,'BGRA' if bgra else 'RGBA')
        out=pygame.Surface(size,pygame.SRCALPHA)
        ox,oy=anchor
        def coords(a):
            x,y=a%256+ox-128,a//256+oy-128
            if not (0<=x<size[0] and 0<=y<size[1]): raise ValueError('Ordered pose exceeds sprite canvas')
            return x,y
        if shadow_enabled:
            for a, in iter_unpack('<H',pose.shadow): out.set_at(coords(a),(0,0,0,128))
        for a,color in iter_unpack('<HB',pose.body): out.set_at(coords(a),(*palette[color][:3],255))
        return out
