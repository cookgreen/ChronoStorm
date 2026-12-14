import pygame
import math
from game.world.bridges import BridgeDecks
from game.world.isometric import (project_ground, inverse_ground, depth_key,
    nearest_cell, pick_ground, extend_art_bounds, candidate_box, ground_bounds,
    clamp_camera)


class IsometricMap:
    def __init__(self, rows, cols, tile_shp, offset_x=0, offset_y=100):
        self.rows = rows
        self.cols = cols
        self.tile_width = 60
        self.tile_height = 30
        self.offset_x = offset_x
        self.offset_y = offset_y
        self.tile_image = tile_shp.frames[0] if tile_shp and tile_shp.frames else None
        self.tiles = None
        self.atlas = None
        self.terrain_blocked = set()
        self.land_types = {}
        self.ramp_cells = set()
        self.static_blocked = set()
        self.heights = (0,)
        self._dim_tiles = {}
        self._light_tiles = {}
        self._terrain_cache_key = None
        self._terrain_cache = None
        self._visible_cache_key = None
        self._visible_cache = ()
        self._static_regions = {}
        self._art_bounds = (-30,-15,30,15)
        self.soft_shroud = False
        self.environment=None
        from engine.rendering.lighting_cache import LightingCache
        self.environment_cache=LightingCache()
        self.bridges = BridgeDecks()
        self._bridge_ground_blocked = None
        self._base_terrain_blocked = None
        self._bridge_block_cache = {}

    def attach_terrain(self, data, atlas):
        self.rows, self.cols = data.rows, data.cols
        self.tiles = {data.normalize(x,y): tile for (x,y), tile in data.tiles.items()}
        self.atlas = atlas
        self._dim_tiles.clear()
        self._light_tiles.clear()
        self._terrain_cache_key = None
        self._terrain_cache = None
        self._visible_cache_key = None
        self._visible_cache = ()
        self.land_types.clear()
        self.ramp_cells.clear()
        self._static_regions.clear()
        if hasattr(self,'_bounds'): del self._bounds
        self.heights = tuple(sorted({tile.height for tile in self.tiles.values()})) or (0,)
        self._art_bounds = (-30,-15,30,15)
        seen_art = set()
        self.draw_order = sorted(self.tiles, key=depth_key)
        self.terrain_blocked = {(x,y) for x in range(self.cols) for y in range(self.rows)
                                if (x,y) not in self.tiles}
        for cell, tile in self.tiles.items():
            try:
                info = atlas.cell(tile.index, tile.subtile)
            except (ValueError, FileNotFoundError) as exc:
                raise ValueError(f'Terrain at normalized cell {cell}, tile={tile.index}, subtile={tile.subtile}: {exc}') from exc
            art_key = (tile.index,tile.subtile)
            if art_key not in seen_art:
                self._art_bounds = extend_art_bounds(self._art_bounds,info)
                seen_art.add(art_key)
            if info is not None:
                self.land_types[cell]=info.land
                if getattr(info,'slope',0): self.ramp_cells.add(cell)
            if info is None or info.land in (7,8,9,15):
                self.terrain_blocked.add(cell)
        self.static_blocked = {data.normalize(*c) for c in data.terrain_objects if c in data.tiles}
        self.terrain_blocked.update(self.static_blocked)
        self.bridges = BridgeDecks()
        self._bridge_ground_blocked = None
        self._base_terrain_blocked = None
        self._bridge_block_cache.clear()

    def configure_bridges(self, overlays):
        """Keep original terrain blocking independently of validated road decks."""
        if self.tiles is None:
            return
        if self._base_terrain_blocked is None:
            self._base_terrain_blocked=set(self.terrain_blocked)
        self.bridges = BridgeDecks.infer(overlays,
            {cell:t.height for cell,t in self.tiles.items()}, self.land_types,
            self._base_terrain_blocked)
        self._refresh_bridge_blocks()

    def _refresh_bridge_blocks(self):
        base=self._base_terrain_blocked or set()
        self.terrain_blocked=set(base)|set(self.bridges.cells)|set(self.bridges.unresolved)
        self._bridge_ground_blocked=(self.terrain_blocked-
            {c for c in self.bridges.cells if self.bridges.intact(c)})|self.static_blocked
        self._static_regions.clear()
        self._bridge_block_cache.clear()

    def set_bridge_intact(self, cell, intact):
        if self.bridges.set_intact(cell,intact):
            self._refresh_bridge_blocks()
            return True
        return False

    def bridge_mode(self, unit, requested=None):
        speed=getattr(getattr(unit,'unit_type',None),'speed_type','track')
        size=getattr(getattr(unit,'movement',None),'footprint',(1,1))
        mode=requested if requested is not None else getattr(getattr(unit,'movement',None),'bridge_mode','auto')
        if mode not in ('auto','ground','deck'):
            raise ValueError('Invalid bridge mode')
        if size!=(1,1) or speed in ('float','hover','amphibious'):
            return 'ground'
        return 'ground' if mode=='ground' else 'deck'

    def can_change_bridge_mode(self, unit, mode):
        if self.bridge_mode(unit)==self.bridge_mode(unit,mode):
            return True
        m=unit.movement
        return ((m.x,m.y)==m.cell and
                m.cell not in self.bridges.cells)

    def bridge_gate(self, unit, mode=None):
        if self.tiles is None and not self.bridges.cells:
            return None
        deck=self.bridge_mode(unit,mode)=='deck'
        size=getattr(getattr(unit,'movement',None),'footprint',(1,1))
        def gate(a,b):
            # Validate every occupied cell, including the two sides of a diagonal.
            for dx in range(size[0]):
                for dy in range(size[1]):
                    c,d=(a[0]+dx,a[1]+dy),(b[0]+dx,b[1]+dy)
                    if not self.contains(c) or not self.contains(d): return False
                    on_bridge=c in self.bridges.cells or d in self.bridges.cells
                    if on_bridge and deck:
                        if not self.bridges.allows(c,d): return False
                        continue
                    delta=abs(self.height_at(*c)-self.height_at(*d))
                    if delta and (on_bridge or delta>1 or not ({c,d}&self.ramp_cells)):
                        return False
            return True
        return gate

    def step_allowed(self, unit, start, end, mode=None):
        gate=self.bridge_gate(unit,mode)
        if gate is None:
            return True
        if not gate(start,end):
            return False
        if start[0]!=end[0] and start[1]!=end[1]:
            a,b=(end[0],start[1]),(start[0],end[1])
            return gate(start,a) and gate(start,b) and gate(a,end) and gate(b,end)
        return True

    def occupancy_key(self, unit, cell, mode=None):
        # Ground and deck have separate reservations ONLY at validated spans.
        level=int(cell in self.bridges.cells and self.bridge_mode(unit,mode)=='deck')
        return (*cell,level)

    def deck_screen(self, cell):
        return project_ground(*cell,self.bridges.height(cell,self.height_at(*cell)),
                              (self.offset_x,self.offset_y))

    def deck_draw_cells(self,unit):
        """Include the approaching deck during interpolation, not just the reserved anchor."""
        if self.bridge_mode(unit)!='deck': return ()
        from game.world.formation import occupied_cells
        m=unit.movement
        cells=set(occupied_cells(m))
        if m.path and (m.x,m.y)!=m.cell:
            cells.add(m.path[0])
        return tuple(c for c in cells if self.bridges.intact(c))

    def unit_height(self,unit):
        """Current terrain/deck height, interpolated along the reserved edge."""
        m=unit.movement
        if self.bridge_mode(unit)=='ground':
            return self.height_at(m.x,m.y)
        start=m.cell
        if m.path:
            end=m.path[0]
            if start in self.bridges.cells or end in self.bridges.cells:
                length=math.hypot(end[0]-start[0],end[1]-start[1])
                fraction=min(1.,math.hypot(m.x-start[0],m.y-start[1])/length) if length else 0.
                h1=self.bridges.height(start,self.height_at(*start))
                h2=self.bridges.height(end,self.height_at(*end))
                return h1+(h2-h1)*fraction
        return self.bridges.height(start,self.height_at(m.x,m.y))

    def unit_screen_position(self,unit):
        return project_ground(unit.movement.x,unit.movement.y,self.unit_height(unit),
                              (self.offset_x,self.offset_y))

    def blocked_for(self, unit, mode=None):
        speed=getattr(getattr(unit,'unit_type',None),'speed_type','track')
        size=getattr(getattr(unit,'movement',None),'footprint',(1,1))
        mode=self.bridge_mode(unit,mode)
        if not self.bridges.cells and speed not in ('float','hover','amphibious'):
            return self.terrain_blocked
        if mode=='deck':
            return self._bridge_ground_blocked if self.bridges.cells else self.terrain_blocked
        # Multicell footprints remain conservative: no new bridge access.
        if size!=(1,1):
            base=self.terrain_blocked
        else:
            base=(self._base_terrain_blocked if self._base_terrain_blocked is not None else self.terrain_blocked)
        key=(speed,size,mode)
        if key not in self._bridge_block_cache:
            water={c for c,land in self.land_types.items() if land==7}
            if speed not in ('float','hover','amphibious'):
                blocked=base|self.static_blocked
            elif speed=='float':
                blocked=({(x,y) for x in range(self.cols) for y in range(self.rows)}-water)|self.static_blocked
            else:
                blocked=(base-water)|self.static_blocked
            self._bridge_block_cache[key]=blocked|set(self.bridges.unresolved)
        return self._bridge_block_cache[key]

    def static_regions(self,unit,mode=None):
        if self.tiles is None: return None
        from game.world.pathfinding import component_labels
        from game.world.formation import anchor_blocked
        speed=getattr(getattr(unit,'unit_type',None),'speed_type','track')
        speed=speed if speed in ('float','hover','amphibious') else 'ground'
        size=unit.movement.footprint
        key=(speed,size,self.bridge_mode(unit,mode))
        if key not in self._static_regions:
            blocked=anchor_blocked(self.blocked_for(unit,mode),self.cols,self.rows,size)
            self._static_regions[key]=component_labels(self.tiles,blocked,can_step=self.bridge_gate(unit,mode))
        return self._static_regions[key]

    def can_reach_static(self,unit,start,goal,mode=None):
        regions=self.static_regions(unit,mode)
        return regions is None or (start in regions and regions[start]==regions.get(goal))

    def height_at(self, x, y):
        if self.tiles is None:
            return 0
        ix, iy = math.floor(x), math.floor(y)
        if x==ix and y==iy:
            tile=self.tiles.get((ix,iy))
            return tile.height if tile is not None else 0
        fx, fy = x-ix, y-iy
        weighted = total = 0.0
        for dx, dy, weight in ((0,0,(1-fx)*(1-fy)), (1,0,fx*(1-fy)),
                               (0,1,(1-fx)*fy), (1,1,fx*fy)):
            tile = self.tiles.get((ix+dx,iy+dy))
            if tile is not None:
                weighted += tile.height*weight
                total += weight
        return weighted/total if total else 0

    def grid_to_screen(self, grid_x, grid_y):
        return project_ground(grid_x,grid_y,self.height_at(grid_x,grid_y),
                              (self.offset_x,self.offset_y))

    def ground_hit(self, screen_x, screen_y):
        if self.tiles is None:
            return None
        return pick_ground(self.tiles,self.heights,screen_x,screen_y,
                           (self.offset_x,self.offset_y))

    def screen_to_grid(self, screen_x, screen_y):
        return self.screen_to_surface(screen_x,screen_y)[0]

    def screen_to_surface(self, screen_x, screen_y):
        if not (math.isfinite(screen_x) and math.isfinite(screen_y)):
            return (-1,-1),None
        if self.tiles is None:
            return nearest_cell(*inverse_ground(screen_x,screen_y,0,
                                (self.offset_x,self.offset_y))),None
        # Prefer the validated visible deck surface over the lower TMP.
        deck_hits=[]
        for level in set(self.bridges.cells.values()):
            x,y=inverse_ground(screen_x,screen_y,level,(self.offset_x,self.offset_y))
            c=nearest_cell(x,y)
            if self.bridges.intact(c) and self.bridges.cells.get(c)==level and abs(x-c[0])<=.5 and abs(y-c[1])<=.5:
                deck_hits.append(c)
        if deck_hits:
            return max(deck_hits,key=depth_key),"deck"
        hit = self.ground_hit(screen_x,screen_y)
        if hit is None: return (-1,-1),None
        return hit.cell, "ground" if hit.cell in self.bridges.cells else None

    def contains(self, cell):
        x,y = cell
        return 0 <= x < self.cols and 0 <= y < self.rows and (self.tiles is None or cell in self.tiles)

    def pan(self, dx, dy, viewport):
        if not all(math.isfinite(v) for v in (dx,dy,*viewport)):
            return
        if min(viewport)<=0:
            return
        if self.tiles is None:
            self.offset_x += dx
            self.offset_y += dy
            return
        if not hasattr(self, '_bounds'):
            self._bounds = ground_bounds(self.tiles)
        self.offset_x,self.offset_y = clamp_camera(
            (self.offset_x,self.offset_y),(dx,dy),viewport,self._bounds)

    def center_on(self, cell, viewport):
        sx,sy = self.grid_to_screen(*cell)
        self.pan(viewport[0]/2-sx,viewport[1]/2-sy,viewport)

    def _visible_cells(self, viewport, margin=240):
        if self.tiles is None:
            return [(x,y) for x in range(self.cols) for y in range(self.rows)]
        key=((viewport.left,viewport.top,viewport.right,viewport.bottom),
             self.offset_x,self.offset_y,margin,self.rows,self.cols,
             self.heights,self._art_bounds,id(self.tiles))
        if key==self._visible_cache_key:
            return self._visible_cache
        min_x,min_y,max_x,max_y = candidate_box(
            (viewport.left,viewport.top,viewport.right,viewport.bottom),
            self.cols,self.rows,self.heights,(self.offset_x,self.offset_y),
            self._art_bounds,margin)
        cells=[(x,y) for x in range(min_x,max_x+1)
               for y in range(min_y,max_y+1) if (x,y) in self.tiles]
        self._visible_cache=sorted(cells,key=depth_key)
        self._visible_cache_set=frozenset(cells)
        self._visible_cache_key=key
        return self._visible_cache

    def vehicle_gradient(self,unit):
        from engine.rendering.terrain_pose import unit_gradient
        return unit_gradient(self,unit)

    def light_profile(self,x,y,height,category=None):
        if self.environment is None: return None
        return self.environment.components(round(x),round(y),round(height),category)[1]

    def light_factors(self,x,y,height=None,category=None):
        if self.environment is None: return (256,256,256)
        x,y=round(x),round(y)
        return self.environment.sample(x,y,self.height_at(x,y) if height is None else round(height),category)

    def tint_art(self,image,x,y,category=None):
        return self.environment_cache.tint(image,self.light_factors(x,y,category=category))

    def draw_terrain(self, surface, visibility=None):
        if self.tiles is None:
            return self._draw_terrain(surface,visibility)
        # Terrain is static: rebuild only if camera, viewport or fog changes.
        if visibility is None:
            fog_key=None
        else:
            # Changes outside the conservative art candidate region cannot
            # change a pixel of this viewport. Detection-only changes do
            # not affect terrain either. Include candidate art extents.
            self._visible_cells(surface.get_rect())
            cells=self._visible_cache_set
            fog_key=(frozenset(cells.intersection(visibility.visible)),
                     frozenset(cells.intersection(visibility.explored)))
        # Use the exact projection offsets: rounding a cache key while drawing with
        # fractional coordinates can shift sprites relative to the cached terrain.
        key=(surface.get_size(),self.offset_x,self.offset_y,fog_key,self.soft_shroud,self.environment)
        if key!=self._terrain_cache_key:
            layer=pygame.Surface(surface.get_size(),pygame.SRCALPHA)
            lighting=None
            if self.soft_shroud and visibility is not None:
                lighting=pygame.Surface(surface.get_size())
                lighting.fill((72,72,72))
            self._draw_terrain(layer,visibility,lighting)
            if lighting is not None:
                from game.world.shroud import feather_known, feather_visibility
                feather_visibility(layer,lighting)
                feather_known(layer)
            self._terrain_cache=layer
            self._terrain_cache_key=key
        surface.blit(self._terrain_cache,(0,0))

    def _draw_terrain(self, surface, visibility=None, lighting=None):
        viewport = surface.get_rect()
        cells=self._visible_cells(viewport)
        if visibility is not None:
            explored=visibility.visible|visibility.explored
            cells=(cell for cell in cells if cell in explored)
        for x,y in cells:
            cell=(x,y)
            # Never draw either base or extension of an unexplored retail tile.
            # A later diamond mask cannot cover a cliff's full image rectangle.
            if visibility is not None and cell not in visibility.explored and cell not in visibility.visible:
                continue
            dim=visibility is not None and cell not in visibility.visible
            sx,sy = self.grid_to_screen(x,y)
            if self.tiles is not None:
                tile = self.tiles[x,y]
                # Extra graphics may extend beyond the diamond, so cull by
                # actual image rectangles rather than the tile center alone.
                images = self.atlas.images(tile.index,tile.subtile)
                if images:
                    base,extra,offset = images
                    factors=self.light_factors(x,y)
                    base=self.environment_cache.tint(base,factors)
                    extra=self.environment_cache.tint(extra,factors)
                    if lighting is not None:
                        light_key=(tile.index,tile.subtile,dim)
                        if light_key not in self._light_tiles:
                            from game.world.shroud import light_sprite
                            value=72 if dim else 255
                            self._light_tiles[light_key]=(light_sprite(base,value),light_sprite(extra,value))
                        light_base,light_extra=self._light_tiles[light_key]
                    if dim and lighting is None:
                        key=(tile.index,tile.subtile,factors)
                        if key not in self._dim_tiles:
                            def shade(image):
                                if image is None: return None
                                image=image.copy()
                                image.fill((72,72,72),special_flags=pygame.BLEND_RGB_MULT)
                                return image
                            self._dim_tiles[key]=(shade(base),shade(extra),offset)
                        base,extra,offset=self._dim_tiles[key]
                    rect = base.get_rect(center=(sx,sy))
                    if viewport.colliderect(rect):
                        surface.blit(base,rect)
                        if lighting is not None: lighting.blit(light_base,rect)
                    if extra is not None:
                        r = extra.get_rect(topleft=(rect.x+offset[0],rect.y+offset[1]))
                        if viewport.colliderect(r):
                            surface.blit(extra,r)
                            if lighting is not None: lighting.blit(light_extra,r)
                    continue
            elif self.tile_image:
                surface.blit(self.tile_image,self.tile_image.get_rect(center=(sx,sy)))
                continue
            if not viewport.colliderect(pygame.Rect(sx-30,sy-15,60,30)):
                continue
            points = [(sx,sy-15),(sx+30,sy),(sx,sy+15),(sx-30,sy)]
            if self.tiles is not None:
                pygame.draw.polygon(surface,(75,50,80),points)
                pygame.draw.polygon(surface,(135,95,145),points,1)
                if lighting is not None:
                    pygame.draw.polygon(lighting,(72,72,72) if dim else (255,255,255),points)
            else:
                pygame.draw.polygon(surface,(0,35,0) if dim else (0,100,0),points,1)
