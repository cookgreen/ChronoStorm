import pygame
import math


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
        self.static_blocked = set()
        self.heights = (0,)
        self._dim_tiles = {}
        self._terrain_cache_key = None
        self._terrain_cache = None
        self._static_regions = {}

    def attach_terrain(self, data, atlas):
        self.rows, self.cols = data.rows, data.cols
        self.tiles = {data.normalize(x,y): tile for (x,y), tile in data.tiles.items()}
        self.atlas = atlas
        self._dim_tiles.clear()
        self._terrain_cache_key = None
        self._terrain_cache = None
        self.land_types.clear()
        self._static_regions.clear()
        if hasattr(self,'_bounds'): del self._bounds
        self.heights = tuple(sorted({tile.height for tile in self.tiles.values()}))
        self.draw_order = sorted(self.tiles, key=lambda c: (sum(c), c[0]))
        self.terrain_blocked = {(x,y) for x in range(self.cols) for y in range(self.rows)
                                if (x,y) not in self.tiles}
        for cell, tile in self.tiles.items():
            try:
                info = atlas.cell(tile.index, tile.subtile)
            except (ValueError, FileNotFoundError) as exc:
                raise ValueError(f'Terrain at normalized cell {cell}, tile={tile.index}, subtile={tile.subtile}: {exc}') from exc
            if info is not None: self.land_types[cell]=info.land
            if info is None or info.land in (7,8,9,15):
                self.terrain_blocked.add(cell)
        self.static_blocked = {data.normalize(*c) for c in data.terrain_objects if c in data.tiles}
        self.terrain_blocked.update(self.static_blocked)

    def blocked_for(self, unit):
        speed=getattr(getattr(unit,'unit_type',None),'speed_type','track')
        # Prototype categories; exact Westwood terrain/locomotor mapping needs stock tests.
        if speed not in ('float','hover','amphibious'):
            return self.terrain_blocked
        water={c for c,land in self.land_types.items() if land==7}
        if speed=='float':
            return ({(x,y) for x in range(self.cols) for y in range(self.rows)}-water)|self.static_blocked
        return (self.terrain_blocked-water)|self.static_blocked

    def static_regions(self,unit):
        if self.tiles is None: return None
        from game.world.pathfinding import component_labels
        from game.world.formation import anchor_blocked
        speed=getattr(getattr(unit,'unit_type',None),'speed_type','track')
        speed=speed if speed in ('float','hover','amphibious') else 'ground'
        size=unit.movement.footprint
        key=(speed,size)
        if key not in self._static_regions:
            blocked=anchor_blocked(self.blocked_for(unit),self.cols,self.rows,size)
            self._static_regions[key]=component_labels(self.tiles,blocked)
        return self._static_regions[key]

    def can_reach_static(self,unit,start,goal):
        regions=self.static_regions(unit)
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
        screen_x = (grid_x-grid_y)*30+self.offset_x
        screen_y = (grid_x+grid_y)*15+self.offset_y-self.height_at(grid_x,grid_y)*15
        return screen_x, screen_y

    def screen_to_grid(self, screen_x, screen_y):
        adj_x = screen_x-self.offset_x
        adj_y = screen_y-self.offset_y
        if self.tiles is None:
            return (math.floor((adj_x/30+adj_y/15)/2+0.5),
                    math.floor((adj_y/15-adj_x/30)/2+0.5))
        candidates = []
        for h in self.heights:
            x = math.floor((adj_x/30+adj_y/15+h)/2+0.5)
            y = math.floor((adj_y/15-adj_x/30+h)/2+0.5)
            tile = self.tiles.get((x,y))
            if tile is None or tile.height != h:
                continue
            sx, sy = self.grid_to_screen(x,y)
            if abs(screen_x-sx)/30+abs(screen_y-sy)/15 <= 1.000001:
                candidates.append((x,y))
        return max(candidates, key=lambda c:(sum(c),c[0])) if candidates else (-1,-1)

    def contains(self, cell):
        x,y = cell
        return 0 <= x < self.cols and 0 <= y < self.rows and (self.tiles is None or cell in self.tiles)

    def pan(self, dx, dy, viewport):
        if self.tiles is None:
            self.offset_x += dx
            self.offset_y += dy
            return
        if not hasattr(self, '_bounds'):
            coords = [(30*(x-y), 15*(x+y-t.height)) for (x,y),t in self.tiles.items()]
            self._bounds = (min(x for x,y in coords)-30, min(y for x,y in coords)-15,
                            max(x for x,y in coords)+30, max(y for x,y in coords)+15)
        left, top, right, bottom = self._bounds

        def clamp(offset, delta, low, high, extent):
            # Center the viewport on any playable map edge, even on narrow maps.
            # This intentionally allows shroud/void at the viewport margins.
            return max(extent/2-high, min(extent/2-low, offset+delta))

        self.offset_x = clamp(self.offset_x,dx,left,right,viewport[0])
        self.offset_y = clamp(self.offset_y,dy,top,bottom,viewport[1])

    def center_on(self, cell, viewport):
        sx,sy = self.grid_to_screen(*cell)
        self.pan(viewport[0]/2-sx,viewport[1]/2-sy,viewport)

    def _visible_cells(self, viewport, margin=240):
        if self.tiles is None:
            return [(x,y) for x in range(self.cols) for y in range(self.rows)]
        corners=((viewport.left-margin,viewport.top-margin),
                 (viewport.right+margin,viewport.top-margin),
                 (viewport.right+margin,viewport.bottom+margin),
                 (viewport.left-margin,viewport.bottom+margin))
        xs=[];ys=[]
        for sx,sy in corners:
            ax=(sx-self.offset_x)/30.0
            ay=(sy-self.offset_y)/15.0
            for height in self.heights or (0,):
                xs.append((ax+ay+height)/2.0)
                ys.append((ay-ax+height)/2.0)
        min_x=max(0,math.floor(min(xs))-2)
        max_x=min(self.cols-1,math.ceil(max(xs))+2)
        min_y=max(0,math.floor(min(ys))-2)
        max_y=min(self.rows-1,math.ceil(max(ys))+2)
        cells=[(x,y) for x in range(min_x,max_x+1)
               for y in range(min_y,max_y+1) if (x,y) in self.tiles]
        return sorted(cells,key=lambda c:(sum(c),c[0]))

    def draw_terrain(self, surface, visibility=None):
        if self.tiles is None:
            return self._draw_terrain(surface,visibility)
        # Terrain is static: rebuild only if camera, viewport or fog changes.
        if visibility is None:
            fog_key=None
        elif hasattr(visibility,'version'):
            fog_key=(visibility,visibility.version)
        else:
            # External visibility adapters may mutate sets without a revision counter.
            fog_key=(frozenset(visibility.visible),frozenset(visibility.explored))
        # Use the exact projection offsets: rounding a cache key while drawing with
        # fractional coordinates can shift sprites relative to the cached terrain.
        key=(surface.get_size(),self.offset_x,self.offset_y,fog_key)
        if key!=self._terrain_cache_key:
            layer=pygame.Surface(surface.get_size(),pygame.SRCALPHA)
            self._draw_terrain(layer,visibility)
            self._terrain_cache=layer
            self._terrain_cache_key=key
        surface.blit(self._terrain_cache,(0,0))

    def _draw_terrain(self, surface, visibility=None):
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
                    if dim:
                        key=(tile.index,tile.subtile)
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
                    if extra is not None:
                        r = extra.get_rect(topleft=(rect.x+offset[0],rect.y+offset[1]))
                        if viewport.colliderect(r):
                            surface.blit(extra,r)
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
            else:
                pygame.draw.polygon(surface,(0,35,0) if dim else (0,100,0),points,1)
