"""Cached minimap terrain/fog and live house-colored markers."""
import pygame
from engine.camera import minimap_view_polygon
from game.world.stock_setup import faction_of, owner_color


class RadarRenderer:
    def __init__(self):
        self._key = None
        self._map = None
        self._visibility = None
        self._terrain = None

    @staticmethod
    def dot(surface, cell, color, cols, rows):
        x, y = cell
        w, h = surface.get_size()
        # Adjacent cells share a pixel boundary even when the radar scale is
        # fractional. A one-pixel minimum retains units on very large maps.
        left,top=int(x*w/cols),int(y*h/rows)
        right,bottom=int((x+1)*w/cols),int((y+1)*h/rows)
        pygame.draw.rect(surface,color,(left,top,max(1,right-left),max(1,bottom-top)))

    def terrain(self, size, world):
        m, vis = world.map, world.visibility
        fog = (vis.version if hasattr(vis, 'version') else
               (frozenset(vis.explored), frozenset(vis.visible)) if vis is not None else None)
        faction = faction_of(world.player_owner)
        key = (tuple(size), m.cols, m.rows, faction, fog)
        if self._key == key and self._map is m and self._visibility is vis:
            return self._terrain
        layer = pygame.Surface(size)
        allied = faction == 'Allied'
        layer.fill((8, 17, 29) if allied else (8, 20, 14))
        dim = (27, 47, 75) if allied else (35, 65, 38)
        bright = (58, 105, 150) if allied else (65, 115, 68)
        cells = (vis.explored if vis is not None else
                 m.tiles if m.tiles is not None else
                 ((x,y) for x in range(m.cols) for y in range(m.rows)))
        stock = m.tiles is not None and callable(getattr(m.atlas,'radar_color',None))
        def terrain_color(cell, fallback, factor):
            tile=m.tiles.get(cell) if stock else None
            if tile is None: return fallback
            return tuple(int(c*factor) for c in m.atlas.radar_color(tile.index,tile.subtile))
        for cell in sorted(cells):
            self.dot(layer, cell, terrain_color(cell,dim,.36), m.cols, m.rows)
        visible = vis.visible if vis is not None else (
            m.tiles if m.tiles is not None else
            ((x,y) for x in range(m.cols) for y in range(m.rows)))
        for cell in sorted(visible):
            self.dot(layer, cell, terrain_color(cell,bright,1), m.cols, m.rows)
        self._key, self._map, self._visibility, self._terrain = key, m, vis, layer
        return layer

    def draw(self, screen, rect, world, viewport):
        layer = self.terrain(rect.size, world).copy()
        m, vis = world.map, world.visibility
        for entity in world.units + world.buildings:
            if entity.health > 0 and (vis is None or vis.sees(entity)):
                self.dot(layer, (entity.grid_x, entity.grid_y),
                         owner_color(entity.owner) or (165,165,165), m.cols, m.rows)
        screen.blit(layer, rect)
        old_clip = screen.get_clip()
        try:
            screen.set_clip(old_clip.clip(rect))
            pygame.draw.polygon(screen, (235,245,235),
                                minimap_view_polygon(m, tuple(viewport), rect), 1)
        finally:
            screen.set_clip(old_clip)
