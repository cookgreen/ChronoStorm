"""Animated layered voxel renderer, with shared CPU depth buffer.

VPL lookup uses authored VXL normal indices for known Westwood normal tables.
Unknown normal types use geometric fallback. Projection/light calibration remains provisional.
"""
from collections import OrderedDict
from collections.abc import Sequence
from operator import index as integer_index
from math import cos,sin,pi,sqrt,ceil,hypot
from itertools import product
from parsers.voxel_pose import (MODEL_PIXELS, steps, limb_matrix, transform, normal_transform,
    direction, rotation, rotate2, attachment_offset, LEPTON_TO_MODEL)
import pygame
from engine.rendering.voxel_raster import project_solid, SolidCell, GroundShadow, shadow_columns
from engine.rendering.fixed_voxel import FixedCell, wins, shadow_column_points, screen_stencil
from engine.rendering.native_palette import combined_palette,scene_palette
from parsers.voxel import Vxl,Hva
from parsers.voxel_normals import indexed_normal
from engine.rendering.voxel_lighting import VoxelLighting, transformed_normal, resolve_raster
from engine.rendering.palette_remap import lit_palette, rgb565_palette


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
        stride=steps(limb)
        for x,y,z,color,normal_index in limb.voxels:
            exposed=[(dx,dy,dz) for dx,dy,dz in ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1))
                     if (x+dx,y+dy,z+dz) not in occupied]
            if not exposed:
                continue
            n=tuple(sum(v[i] for v in exposed) for i in range(3))
            length=sqrt(sum(v*v for v in n))
            n=tuple(v/length for v in n) if length else exposed[0]
            kind=getattr(limb,'normal_type',0)
            n=(0.,0.,0.) if kind in (2,4) and normal_index>=253 else (indexed_normal(kind,normal_index) or n)
            coords=tuple(a+(p+.5)*step for a,p,step in zip(limb.minimum,(x,y,z),stride))
            points.append((*coords,color,n))
        result.append((limb,points))
    return result


def model_extent(limb, motion, role):
    """Conservative bounds over every authored pose, including independent yaw."""
    radius=zmax=0.0
    frames=motion.frames if motion else 1
    corners=tuple(product(*zip(limb.minimum,limb.maximum)))
    for f in range(frames):
        m=limb_matrix(limb,motion,f)
        for corner in corners:
            x,y,z=transform(m,corner)
            if role=='barrel':
                # Barrel elevation is currently an independent +/-15 degree pitch
                # about the local rear-centre attachment (not a native pivot claim).
                pivot=transform(m,(limb.minimum[0],(limb.minimum[1]+limb.maximum[1])/2,
                                    (limb.minimum[2]+limb.maximum[2])/2))
                r=hypot(x-pivot[0],z-pivot[2])
                radius=max(radius,hypot(abs(pivot[0])+r,y))
                zmax=max(zmax,abs(pivot[2])+r)
            else:
                radius=max(radius,hypot(x,y))
                zmax=max(zmax,abs(z))
    return radius,zmax


class HeadingFrames(Sequence):
    """Compatibility view of the eight base poses; rasterize only on demand."""
    def __init__(self,sprite):
        self.sprite=sprite

    def __len__(self):
        return 8

    def __getitem__(self,index):
        if isinstance(index,slice):
            return [self[i] for i in range(*index.indices(len(self)))]
        index=integer_index(index)
        if index<0:
            index+=len(self)
        if not 0<=index<len(self):
            raise IndexError(index)
        return self.sprite.image(0,index*4,index*4,0)


class VoxelSprite:
    """Stable world-sized canvas and shared body/turret/barrel depth buffer."""
    CACHE_BYTES=16*1024*1024

    def __init__(self, vxl, hva, palette=None, turret=None, barrel=None, turret_offset=0, vpl=None, lighting=None, shadow_index=0):
        self.parts=[]
        self.raw_parts=[]
        self.ordered_scene=None
        self.ordered_fallbacks=0
        self.ordered_last_error=None
        for role,pair in [('body',(vxl,hva)),('turret',turret),('barrel',barrel)]:
            if pair is None: continue
            model=Vxl(pair[0])
            motion=Hva(pair[1]) if pair[1] else None
            if motion:
                try: motion.bind_limbs(limb.name for limb in model.limbs)
                except ValueError as exc: raise ValueError('VXL/HVA limb mismatch: '+role+' ('+str(exc)+')') from exc
            self.parts.append((role,model,motion,surface_points(model)))
            self.raw_parts.append(pair[0])
        self.has_turret=any(role!='body' for role,*_ in self.parts)
        self.has_barrel=any(role=='barrel' for role,*_ in self.parts)
        self.palette=tuple(tuple(c) for c in (palette or self.parts[0][1].palette))
        self.palette_cache=OrderedDict()
        self.vpl=vpl
        self.lighting=lighting or VoxelLighting()
        self.turret_offset=turret_offset
        self.shadow_index=shadow_index
        self.cache=OrderedDict()
        self.frame_count=max((motion.frames for _,_,motion,_ in self.parts if motion),default=1)
        # Individual motion lengths are independent; do not wrap all parts
        # at the longest animation's length.
        self.scale=MODEL_PIXELS
        offset=abs(attachment_offset(turret_offset,0)[0])
        r=z=0.
        for role,model,motion,_ in self.parts:
            for limb in model.limbs:
                pr,pz=model_extent(limb,motion,role)
                r=max(r,pr+(offset if role!='body' else 0))
                z=max(z,pz)
        # Reserve room for the projected geometry and its ground-plane shadow.
        hx=max(40,ceil((r+z*.65)*self.scale)+5)
        hy=max(40,ceil((r*.5+z)*self.scale)+5)
        if max(hx,hy)>256:
            raise ValueError('Voxel bounds exceed supported canvas')
        self.canvas_size=(2*hx,2*hy)
        self.ground_anchor=(hx,hy)
        self.cache_limit=max(8,min(512,self.CACHE_BYTES//(4*self.canvas_size[0]*self.canvas_size[1])))
        self.frames=HeadingFrames(self)
        self.bounds_probe=pygame.Surface(self.canvas_size,pygame.SRCALPHA)

    def rect_at(self,image,position):
        return image.get_rect(topleft=(round(position[0]-self.ground_anchor[0]),
                                       round(position[1]-self.ground_anchor[1])))

    def image_spec(self, frame, hull, turret, elevation=0, *, factors=(256,256,256), shadow_enabled=True, raster=None, gradient=(0,0), light_profile=None):
        raster=resolve_raster(raster if raster is not None else self.lighting.raster)
        gradient=tuple(gradient) if raster=='ordered' else (0,0)
        if len(gradient)!=2 or any(type(v) is not int or abs(v)>4 for v in gradient): raise ValueError('Invalid slope gradient')
        frame=int(frame)
        hull=int(hull)%32;turret=int(turret)%32
        elevation=max(-2,min(2,int(elevation)))
        if raster=='ordered':
            if not self.has_turret:turret=hull
            if not self.has_barrel:elevation=0
        frame_key=tuple(frame%m.frames if m else 0 for _,_,m,_ in self.parts)
        key=(frame_key,hull,turret,elevation,self.lighting,factors,shadow_enabled,raster,gradient,light_profile)
        return key,(frame,hull,turret,elevation)

    def _palette(self,factors,light_profile):
        # Palette is immutable for this sprite; exact lighting inputs form a
        # small independent cache shared across all hull/turret poses.
        palette_key=(self.lighting,factors,light_profile)
        if palette_key in self.palette_cache:
            palette=self.palette_cache[palette_key];self.palette_cache.move_to_end(palette_key)
        else:
            palette=(scene_palette(tuple(c[:3] for c in self.palette),light_profile) if self.lighting.native565 and light_profile is not None else
                     combined_palette(tuple(c[:3] for c in self.palette),factors) if self.lighting.native565 else
                     rgb565_palette(self.palette,factors) if self.lighting.rgb565 else
                     lit_palette(self.palette,factors) if factors!=(256,256,256) else self.palette)
            self.palette_cache[palette_key]=palette
            if len(self.palette_cache)>64:self.palette_cache.popitem(last=False)
        return palette

    def _scene(self):
        if self.ordered_scene is None:
            from engine.rendering.ordered_scene import OrderedScene
            self.ordered_scene=OrderedScene(self.parts,self.raw_parts,self.vpl,self.turret_offset,self.shadow_index)
        return self.ordered_scene

    def _remember(self,key,result):
        self.cache[key]=result
        self.cache.move_to_end(key)
        if len(self.cache)>self.cache_limit:self.cache.popitem(last=False)
        return result

    def cached_image(self,key):
        image=self.cache.get(key)
        if image is not None:self.cache.move_to_end(key)
        return image

    def plan_ordered_pixels(self,spec,native):
        """Gather mutable cache state on the main thread before native jobs."""
        from engine.rendering.native_ordered import PreparedRender
        key,(frame,hull,turret,elevation)=spec
        _,_,_,_,_,factors,shadow_enabled,raster,gradient,profile=key
        if raster!='ordered':raise ValueError('Not an ordered pose')
        palette=self._palette(factors,profile)
        scene=self._scene()
        pose_key,plan=scene.prepare_pose(frame,hull,turret,elevation,gradient)
        return pose_key,PreparedRender(native,plan,palette,self.canvas_size,self.ground_anchor,shadow_enabled)

    def finish_pixels(self,spec,pixels):
        # SDL and surface LRU are owned by the caller's main thread.
        return self._remember(spec[0],pygame.image.frombuffer(pixels,self.canvas_size,'BGRA'))

    def image(self, frame, hull, turret, elevation=0, *, factors=(256,256,256), shadow_enabled=True, raster=None, gradient=(0,0), light_profile=None):
        key,(frame,hull,turret,elevation)=self.image_spec(frame,hull,turret,elevation,factors=factors,shadow_enabled=shadow_enabled,raster=raster,gradient=gradient,light_profile=light_profile)
        _,_,_,_,_,factors,shadow_enabled,raster,gradient,light_profile=key
        cached=self.cached_image(key)
        if cached is not None:return cached
        palette=self._palette(factors,light_profile)
        if raster=='ordered':
            try:
                scene=self._scene()
                pose=scene.pose(frame,hull,turret,elevation,gradient)
                result=scene.surface(pose,palette,self.canvas_size,self.ground_anchor,shadow_enabled)
            except ValueError as exc:
                self.ordered_fallbacks+=1
                self.ordered_last_error=str(exc)
                result=self.image(frame,hull,turret,elevation,factors=factors,shadow_enabled=shadow_enabled,raster='fixed',light_profile=light_profile)
            return self._remember(key,result)
        width,height=self.canvas_size
        ox,oy=self.ground_anchor
        out=pygame.Surface(self.canvas_size,pygame.SRCALPHA)
        depth=[float('-inf')]*(width*height)
        shadow=pygame.Surface(self.canvas_size,pygame.SRCALPHA)
        priorities=[-1]*(width*height) if raster=='fixed' else None
        for role,model,motion,limbs in self.parts:
            ca,sa=rotation(hull if role=='body' else turret)
            offset=attachment_offset(self.turret_offset,hull) if role!='body' else (0,0)
            pitch=elevation*pi/24 if role=='barrel' else 0.
            cp,sp=cos(pitch),sin(pitch)
            for limb_index,(limb,points) in enumerate(limbs):
                m=limb_matrix(limb,motion,frame)
                nm=normal_transform(m)
                pivot=transform(m,(limb.minimum[0],(limb.minimum[1]+limb.maximum[1])/2,
                                   (limb.minimum[2]+limb.maximum[2])/2))
                # Project actual voxel axes for the diagnostic solid/fixed paths.
                axes=[]
                for j,step in enumerate(steps(limb)):
                    x,y,z=(m[j]*step,m[4+j]*step,m[8+j]*step)
                    if pitch: x,z=rotate2(x,z,cp,sp)
                    x,y=rotate2(x,y,ca,sa)
                    axes.append((x*self.scale,y*self.scale,z*self.scale))
                solid=SolidCell(tuple(project_solid(*v) for v in axes)) if raster=='solid' else None
                fixed=FixedCell(tuple(project_solid(*v) for v in axes)) if raster=='fixed' else None
                ground=GroundShadow(shadow_columns(axes)) if solid and shadow_enabled else None
                if fixed and shadow_enabled and role=='body' and limb_index==self.shadow_index:
                    for point in shadow_column_points(limb):
                        X,Y,Z=transform(m,point)
                        X,Y=rotate2(X,Y,ca,sa)
                        for xx,yy in screen_stencil(ox+(X+Z*.65)*self.scale,oy+(Y+Z*.35)*.5*self.scale,width,height):
                            shadow.set_at((xx,yy),(0,0,0,128))
                shades={}
                normals={}
                for x,y,z,color,n in points:
                    X,Y,Z=transform(m,(x,y,z))
                    if pitch:
                        X,Z=rotate2(X-pivot[0],Z-pivot[2],cp,sp)
                        X+=pivot[0];Z+=pivot[2]
                    X,Y=rotate2(X,Y,ca,sa)
                    X+=offset[0];Y+=offset[1]
                    if ground:
                        for xx,yy in ground.samples(ox+(X+Z*.65)*self.scale,oy+(Y+Z*.35)*.5*self.scale,width,height):
                            shadow.set_at((xx,yy),(0,0,0,100))
                    shade_key=(color,n)
                    rgb=shades.get(shade_key)
                    if rgb is None:
                        if n not in normals:
                            normal=transformed_normal(nm,n,(hull if role=='body' else turret)*pi/16,pitch)
                            if self.vpl is not None:
                                normals[n]=min(16,len(self.vpl.sections)-1) if n==(0.,0.,0.) else self.lighting.section(normal,len(self.vpl.sections))
                            else:
                                normals[n]=self.lighting.diffuse(normal)
                        if self.vpl is not None:
                            rgb=palette[self.vpl.index(color,normals[n])]
                        else:
                            rgb=lit_rgb(palette[color],normals[n])
                        shades[shade_key]=rgb
                    if fixed:
                        px0,py0,d0=project_solid(X,Y,Z)
                        for xx,yy,front,priority in fixed.samples(ox+px0*self.scale,oy+py0*self.scale,d0*self.scale,width,height):
                            i=yy*width+xx
                            if wins(priority,front,priorities[i],depth[i]):
                                priorities[i]=priority
                                depth[i]=front
                                out.set_at((xx,yy),rgb)
                        continue
                    if solid:
                        px0,py0,d0=project_solid(X,Y,Z)
                        for xx,yy,front in solid.samples(ox+px0*self.scale,oy+py0*self.scale,d0*self.scale,width,height):
                            i=yy*width+xx
                            if front>depth[i]:
                                depth[i]=front
                                out.set_at((xx,yy),rgb)
                        continue
        shadow.blit(out,(0,0))
        self.cache[key]=shadow
        if len(self.cache)>self.cache_limit: self.cache.popitem(last=False)
        return shadow


def sprite_from_voxel(vxl,hva,palette=None,*,turret=None,barrel=None,turret_offset=0,vpl=None,lighting=None,shadow_index=0):
    return VoxelSprite(vxl,hva,palette,turret,barrel,turret_offset,vpl,lighting,shadow_index)
