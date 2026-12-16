import pygame
import math
from game.world.movement import GridMovement
from game.world.formation import anchor_blocked
from game.entities.animation import Sequence
from game.entities.sprite_geometry import body_pixel_at
from game.entities.mobile_art import finite_dt, infantry_state, resolve_sequence, map_to_facing16


def voxel_heading_from_grid(dx, dy, tile_width=60, tile_height=30, forward_offset=0):
    """Convert a grid-space direction into one of the VXL renderer's 32 screen headings."""
    screen_x = (dx - dy) * tile_width / 2.0
    screen_y = (dx + dy) * tile_height / 2.0
    if abs(screen_x) + abs(screen_y) < 1e-9:
        return None
    # VoxelSprite projects its ground-plane Y axis at half vertical scale.
    # Invert that projection before converting to the model rotation angle.
    angle = math.degrees(math.atan2(screen_y * 2.0, screen_x))
    return (round((angle + forward_offset) / 11.25) % 32)


def shp_facing_from_grid(dx, dy, tile_width=60, tile_height=30):
    """Return the independent RA2 infantry SHP order N,NW,W,SW,S,SE,E,NE."""
    screen_x = (dx - dy) * tile_width / 2.0
    screen_y = (dx + dy) * tile_height / 2.0
    if abs(screen_x) + abs(screen_y) < 1e-9:
        return None
    angle = math.degrees(math.atan2(screen_y, screen_x))
    return (-round(angle / 45.0) - 2) % 8


def approach_heading(current, target, max_steps):
    delta = (target - current + 16.0) % 32.0 - 16.0
    step = max(0.0, max_steps)
    if abs(delta) <= step:
        return float(target)
    return (current + (step if delta > 0 else -step)) % 32.0


class Unit:
    def __init__(self, shp_parser, grid_x, grid_y, walk_sequence=None,
                 ready_sequence=None, speed=2.0, unit_type=None):
        self.shp = shp_parser
        self.movement = GridMovement(grid_x, grid_y, speed=speed)
        self.unit_type = unit_type
        if getattr(unit_type,'category',None)=='vehicle':
            self.movement.footprint=unit_type.foundation
            self.movement.turn_rate=unit_type.turn_rate*22.5
        self.ready_sequence = ready_sequence or Sequence()
        self.max_health = unit_type.strength if unit_type else 100
        self.health = self.max_health
        self.owner = 'Player'
        self.armor = unit_type.armor if unit_type else 'none'
        self.weapons = []
        self.cooldown = 0.0
        self.attack_target = None
        self.chase_retry = 0.0
        self.fire_sequence = unit_type.fire if unit_type and hasattr(unit_type, 'fire') else None
        self.fire_time = 0.0
        self.current_frame = self.ready_sequence.frame(0, 0, len(self.shp.frames))
        self.facing = 0
        self.map_facing = None
        self.serialized_facing16 = None
        self.map_subcell = None
        self.prone = False
        self.animation_state = "Ready"
        self.mobile_art = getattr(unit_type,"mobile_art",None)
        self.walk_sequence = walk_sequence
        self.animation_time = 0.0
        self.wait_time = 0.0
        self.goal = None
        self.selected = False
        self.pixel_offset_x = 0
        self.pixel_offset_y = 0
        self.hull_heading = 0.0
        self.turret_heading = 0.0
        self.voxel_time = 0.0
        self.barrel_elevation = 0
        self.cloaked = bool(getattr(unit_type,'cloaked',False))
        self.detector = bool(getattr(unit_type,'detector',False))
        self.sight = getattr(unit_type,'sight',5)

    @property
    def grid_x(self):
        return self.movement.x

    @property
    def grid_y(self):
        return self.movement.y

    def move_to(self, goal, map_system, blocked, *, bridge_mode=None):
        m=self.movement
        old_mode=m.bridge_mode
        if bridge_mode is not None:
            if not hasattr(map_system,'can_change_bridge_mode') or not map_system.can_change_bridge_mode(self,bridge_mode):
                return False
            if map_system.bridge_mode(self,bridge_mode)!=bridge_mode:
                return False
            m.bridge_mode=bridge_mode
        accepted=False
        try:
            start=m.path[0] if (m.x,m.y)!=m.cell and m.path else m.cell
            if hasattr(map_system,'can_reach_static') and not map_system.can_reach_static(self,start,goal):
                return False
            blocked = map_system.blocked_for(self) | set(blocked) if hasattr(map_system,'blocked_for') else set(blocked)
            blocked = anchor_blocked(blocked,map_system.cols,map_system.rows,m.footprint)
            gate=getattr(map_system,'bridge_gate',lambda unit:None)(self)
            accepted = m.order(goal,map_system.cols,map_system.rows,blocked,can_step=gate)
            if accepted:
                self.goal=goal
                self.wait_time=0.0
            return accepted
        finally:
            if not accepted:
                m.bridge_mode=old_mode

    def stop(self):
        # Complete an already-reserved segment; never teleport.
        m = self.movement
        if (m.x, m.y) != m.cell and m.path:
            next_cell = m.path[0]
            m.path.clear()
            m.path.append(next_cell)
        else:
            m.path.clear()
        self.goal = None

    def retain_map_orientation(self, subcell, facing):
        self.map_subcell = subcell
        self.map_facing = facing
        self.serialized_facing16 = map_to_facing16(facing) if facing is not None else None

    def face_target(self, target):
        dx, dy = target.grid_x-self.grid_x, target.grid_y-self.grid_y
        if dx or dy:
            if hasattr(self.shp,'image'):
                self.turret_heading = voxel_heading_from_grid(dx,dy)
            else:
                facing = shp_facing_from_grid(dx,dy)
                if facing is not None:
                    self.facing = facing
            self.current_frame = self.ready_sequence.frame(self.facing, 0, len(self.shp.frames))

    def update(self, dt, map_system, can_enter=None, *, revalidate=None):
        dt = finite_dt(dt)
        previous = (self.grid_x, self.grid_y)
        had_path = bool(self.movement.path)
        self.movement.update(dt, can_enter, revalidate=revalidate)
        self.fire_time = max(0.0, self.fire_time-max(0,dt))
        moving = previous != (self.grid_x, self.grid_y)
        self.wait_time = self.wait_time + max(0, dt) if self.movement.path and self.movement.blocked else 0.0
        if not self.movement.path:
            self.goal = None
        dx, dy = self.movement.direction
        if moving and (dx or dy) and not hasattr(self.shp,'image'):
            facing = shp_facing_from_grid(dx,dy,map_system.tile_width,map_system.tile_height)
            if facing is not None:
                self.facing = facing
        if hasattr(self.shp,'image'):
            # GridMovement already applies angular velocity. Use its heading
            # directly instead of applying a second lagging visual turn.
            # Include the last update even after the final path cell is popped.
            if had_path or moving:
                if self.movement.turn_rate:
                    radians = math.radians(self.movement.heading)
                    dx, dy = math.cos(radians), math.sin(radians)
                target = voxel_heading_from_grid(dx, dy, map_system.tile_width, map_system.tile_height)
                if target is not None:
                    self.hull_heading = float(target)
            if self.attack_target is None:
                self.turret_heading = self.hull_heading
            if moving or self.fire_time>0 or getattr(self,'docking',False):
                self.voxel_time += max(0,dt)
        state = infantry_state(moving, self.fire_time > 0, self.prone)
        changed = state != self.animation_state
        self.animation_state = state
        self.animation_time = 0.0 if changed else self.animation_time + dt
        total = len(self.shp.frames)
        sequence = self.walk_sequence if moving and self.walk_sequence else self.ready_sequence
        if not moving and self.fire_time > 0 and self.fire_sequence:
            sequence = self.fire_sequence
        metadata = self.mobile_art
        if metadata:
            sequence = resolve_sequence(metadata.sequences,state,total) or sequence
            if metadata.vehicle_art and not hasattr(self.shp,'image'):
                frame = metadata.vehicle_art.frame(self.facing,self.animation_time,moving,total)
                if frame is not None:
                    self.current_frame = frame
                    return
        self.current_frame = sequence.frame(self.facing,self.animation_time,total)

    def screen_position(self, map_system):
        project=getattr(map_system,'unit_screen_position',None)
        x,y=project(self) if project is not None else map_system.grid_to_screen(self.grid_x,self.grid_y)
        return x + self.pixel_offset_x, y + self.pixel_offset_y

    def sprite_image(self,map_system=None,shadow_enabled=True):
        from game.entities.voxel_sprite import VoxelSprite
        if isinstance(self.shp,VoxelSprite):
            gradient=getattr(map_system,'vehicle_gradient',lambda u:(0,0))(self)
            return self.shp.image(int(self.voxel_time*15),round(self.hull_heading),round(self.turret_heading),self.barrel_elevation,gradient=gradient,shadow_enabled=shadow_enabled)
        if hasattr(self.shp,'image'):
            return self.shp.image(int(self.voxel_time*15),round(self.hull_heading),round(self.turret_heading),self.barrel_elevation)
        return self.shp.frames[self.current_frame % len(self.shp.frames)]

    def _art_rect(self,image,map_system,position):
        if hasattr(self.shp,'rect_at'):
            return self.shp.rect_at(image,position)
        x,y=position
        return image.get_rect(midbottom=(x,y+map_system.tile_height//2))

    def sprite_rect(self, map_system):
        if not self.shp.frames:
            return None
        image = self.sprite_image(map_system)
        x, y = self.screen_position(map_system)
        return self._art_rect(image,map_system,(x,y))

    def sprite_probe(self):
        # VoxelSprite uses the same canvas size for every heading/HVA frame.
        if not self.shp.frames:
            return None
        if hasattr(self.shp, 'image'):
            probe=getattr(self.shp,'bounds_probe',None)
            return probe if probe is not None else self.shp.frames[0]
        return self.shp.frames[self.current_frame % len(self.shp.frames)]

    def hit_test(self, pos, map_system):
        probe = self.sprite_probe()
        if probe is None:
            return False
        x, y = self.screen_position(map_system)
        # Reject unrelated units before requesting an expensive voxel raster.
        rect = self._art_rect(probe,map_system,(x,y))
        if not rect.collidepoint(pos):
            return False
        image = self.sprite_image(map_system,shadow_enabled=False)
        return body_pixel_at(image, self._art_rect(image,map_system,(x,y)), pos)

    def _voxel_draw_args(self,map_system):
        category=getattr(self.unit_type,'category','vehicle')
        height=map_system.unit_height(self)
        factors=map_system.light_factors(self.grid_x,self.grid_y,height,category)
        gradient=getattr(map_system,'vehicle_gradient',lambda u:(0,0))(self)
        profile=getattr(map_system,'light_profile',lambda *a:None)(self.grid_x,self.grid_y,height,category) if self.shp.lighting.native565 else None
        args=(int(self.voxel_time*15),round(self.hull_heading)%32,round(self.turret_heading)%32,self.barrel_elevation)
        return args,dict(factors=factors,gradient=gradient,light_profile=profile)

    def prepare_voxel_draw(self,viewport,map_system):
        """Only visible voxels with full lighting inputs are eligible for batching."""
        from game.entities.voxel_sprite import VoxelSprite
        if not isinstance(self.shp,VoxelSprite) or not hasattr(map_system,'light_factors'):
            return None
        x,y=self.screen_position(map_system)
        bounds=self.shp.rect_at(self.shp.bounds_probe,(x,y))
        if not viewport.colliderect(bounds.inflate(48,32)):
            return False
        args,kwargs=self._voxel_draw_args(map_system)
        return (x,y,args,kwargs)

    def draw(self, surface, map_system, prepared=None):
        if prepared is False or not self.shp.frames:
            return
        from game.entities.voxel_sprite import VoxelSprite
        category=getattr(self.unit_type,'category','vehicle')
        if prepared is None:
            x,y=self.screen_position(map_system)
            probe=self.sprite_probe()
            bounds=self._art_rect(probe,map_system,(x,y))
            if not surface.get_rect().colliderect(bounds.inflate(48,32)):
                return
            if isinstance(self.shp,VoxelSprite) and hasattr(map_system,'light_factors'):
                args,kwargs=self._voxel_draw_args(map_system)
                image=self.shp.image(*args,**kwargs)
            else:
                args=None
                image=self.sprite_image()
                if hasattr(map_system,'tint_art'): image=map_system.tint_art(image,self.grid_x,self.grid_y,category)
        else:
            x,y,args,kwargs,image=prepared
        if args is not None:
            frame,h,t,_=args
            gradient=kwargs['gradient']
            warm=getattr(map_system,'voxel_warmup',None)
            scene=self.shp.ordered_scene
            if warm is not None and scene is not None:
                previous=getattr(self,'_last_voxel_heading',None)
                if previous is None or previous!=(h,t):
                    dh=(h-previous[0]+16)%32-16 if previous else 0
                    dt=(t-previous[1]+16)%32-16 if previous else 0
                    nh=(h+(1 if dh>0 else -1 if dh<0 else 4))%32
                    nt=(t+(1 if dt>0 else -1 if dt<0 else 0))%32
                    warm.offer(scene,(frame,nh,nt,self.barrel_elevation,gradient))
                self._last_voxel_heading=(h,t)
        rect=self._art_rect(image,map_system,(x,y))
        if self.selected:
            x, y = self.screen_position(map_system)
            pygame.draw.ellipse(surface, (80, 255, 80),
                                (int(x)-12, int(y)+3, 24, 12), 2)
        surface.blit(image, rect)
        if self.selected:
            # SHP frames have transparent padding; select the actual sprite.
            visible=image.get_bounding_rect(min_alpha=255 if isinstance(self.shp,VoxelSprite) else 128).move(rect.x,rect.y).inflate(4,4)
            if visible.width>4 and visible.height>4:
                n=max(2,min(7,visible.width//3,visible.height//3))
                for x,y,dx,dy in ((visible.left,visible.top,1,1),(visible.right-1,visible.top,-1,1),(visible.left,visible.bottom-1,1,-1),(visible.right-1,visible.bottom-1,-1,-1)):
                    pygame.draw.line(surface,(80,255,80),(x,y),(x+dx*n,y))
                    pygame.draw.line(surface,(80,255,80),(x,y),(x,y+dy*n))
        if self.selected or self.health < self.max_health:
            width = max(16, min(40, rect.width))
            art_bounds=image.get_bounding_rect(min_alpha=128).move(rect.x,rect.y)
            bar = pygame.Rect(art_bounds.centerx-width//2, art_bounds.top-6, width, 4)
            pygame.draw.rect(surface, (45,45,45), bar)
            ratio = max(0, min(1, self.health/max(1,self.max_health)))
            pygame.draw.rect(surface, (70,210,70) if ratio > .5 else (230,165,45) if ratio > .25 else (220,55,55),
                             (bar.x,bar.y,int(width*ratio),bar.height))
