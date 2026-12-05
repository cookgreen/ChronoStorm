"""Animated layered voxel renderer, with shared CPU depth buffer.

Lighting uses geometry-derived exposed-face normals, not the original
Westwood indexed normal table. Projection and attachment offsets are provisional.
"""
from collections import OrderedDict
from math import cos,sin,pi,sqrt
import pygame
from parsers.voxel import Vxl,Hva


def rotate(x,y,angle):
    c,s=cos(angle),sin(angle)
    return c*x-s*y,s*x+c*y


def lit_rgb(rgb, normal_dot):
    """Brighter ambient floor; retain directional contrast without crushing blacks."""
    intensity = .76 + .24*max(0.0, min(1.0, normal_dot))
    return tuple(min(255, round(c*intensity)) for c in rgb[:3])


def surface_points(model):
    result=[]
    for limb in model.limbs:
        occupied={(x,y,z) for x,y,z,_,_ in limb.voxels}
        points=[]
        for x,y,z,color,_ in limb.voxels:
            exposed=[(dx,dy,dz) for dx,dy,dz in ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1))
                     if (x+dx,y+dy,z+dz) not in occupied]
            if not exposed:
                continue
            n=tuple(sum(v[i] for v in exposed) for i in range(3))
            length=sqrt(sum(v*v for v in n))
            n=tuple(v/length for v in n) if length else exposed[0]
            points.append((x,y,z,color,n))
        result.append((limb,points))
    return result


class VoxelSprite:
    def __init__(self, vxl, hva, palette=None, turret=None, barrel=None, turret_offset=0):
        self.parts=[]
        for role,pair in [('body',(vxl,hva)),('turret',turret),('barrel',barrel)]:
            if pair is None: continue
            model=Vxl(pair[0])
            motion=Hva(pair[1]) if pair[1] else None
            self.parts.append((role,model,motion,surface_points(model)))
        self.palette=palette or self.parts[0][1].palette
        self.turret_offset=turret_offset
        self.cache=OrderedDict()
        self.frame_count=max((motion.frames for _,_,motion,_ in self.parts if motion),default=1)
        # Constant scale and origin across every direction and HVA frame.
        radius=max((sqrt(sum(max(abs(a),abs(b))**2 for a,b in zip(l.minimum,l.maximum)))
                    for _,model,_,_ in self.parts for l in model.limbs),default=1)
        self.scale=min(4,29/max(1,radius+abs(turret_offset)))
        self.frames=[self.image(0,d*4,d*4,0) for d in range(8)]

    def image(self, frame, hull, turret, elevation=0):
        frame=int(frame)%self.frame_count
        hull=int(hull)%32;turret=int(turret)%32
        elevation=max(-2,min(2,int(elevation)))
        key=(frame,hull,turret,elevation)
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        out=pygame.Surface((80,80),pygame.SRCALPHA)
        depth=[float('-inf')]*6400
        shadow=pygame.Surface((80,80),pygame.SRCALPHA)
        for role,model,motion,limbs in self.parts:
            angle=(hull if role=='body' else turret)*pi/16
            offset=rotate(self.turret_offset,0,hull*pi/16) if role!='body' else (0,0)
            for limb,points in limbs:
                sf=tuple((b-a)/n for a,b,n in zip(limb.minimum,limb.maximum,limb.size))
                m=motion.matrix(frame,limb.name) if motion else limb.matrix
                t=tuple(m[i*4+3]*(limb.scale*sf[i] if motion else 1) for i in range(3))
                # Normals repeat across many exposed voxels. Reuse lighting
                # within this limb, frame and heading without changing shading.
                shades = {}
                for x,y,z,color,n in points:
                    v=tuple(a+(p+.5)*s for a,p,s in zip(limb.minimum,(x,y,z),sf))
                    X,Y,Z=(sum(m[i*4+j]*v[j] for j in range(3))+t[i] for i in range(3))
                    if role=='barrel':
                        a=elevation*pi/24
                        X,Z=rotate(X,Z,a)
                    X,Y=rotate(X,Y,angle)
                    X+=offset[0];Y+=offset[1]
                    d=Y+Z*.5
                    px=round(40+X*self.scale);py=round(45+(Y*.5-Z)*self.scale)
                    # Project the actual rotated geometry onto a ground plane.
                    # Keep the shadow aligned with the same cached frame/heading.
                    sx=round(40+(X+max(0,Z)*.65)*self.scale)
                    sy=round(45+(Y+max(0,Z)*.35)*.5*self.scale)
                    size=max(1,min(4,round(self.scale)))
                    pygame.draw.rect(shadow,(0,0,0,100),(sx-size//2,sy-size//2,size,size))
                    shade_key = (color, n)
                    rgb = shades.get(shade_key)
                    if rgb is None:
                        nx,ny,nz=(sum(m[i*4+j]*n[j] for j in range(3)) for i in range(3))
                        if role=='barrel':
                            nx,nz=rotate(nx,nz,elevation*pi/24)
                        nx,ny=rotate(nx,ny,angle)
                        length=max(1e-6,sqrt(nx*nx+ny*ny+nz*nz))
                        rgb=lit_rgb(self.palette[color],(-.4*nx-.5*ny+.768*nz)/length)
                        shades[shade_key]=rgb
                    size=max(1,min(4,round(self.scale)))
                    for yy in range(max(0,py-size//2),min(80,py-size//2+size)):
                        for xx in range(max(0,px-size//2),min(80,px-size//2+size)):
                            i=yy*80+xx
                            if d>depth[i]:
                                depth[i]=d
                                out.set_at((xx,yy),rgb)
        shadow.blit(out,(0,0))
        out=shadow
        self.cache[key]=out
        if len(self.cache)>128: self.cache.popitem(last=False)
        return out


def sprite_from_voxel(vxl,hva,palette=None,*,turret=None,barrel=None,turret_offset=0):
    return VoxelSprite(vxl,hva,palette,turret,barrel,turret_offset)
