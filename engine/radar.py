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
        pygame.draw.rect(surface, color,
                         (int(x*w/cols), int(y*h/rows), max(1,w//cols), max(1,h//rows)))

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
        for cell in cells:
            self.dot(layer, cell, dim, m.cols, m.rows)
        visible = vis.visible if vis is not None else (
            m.tiles if m.tiles is not None else
            ((x,y) for x in range(m.cols) for y in range(m.rows)))
        for cell in visible:
            self.dot(layer, cell, bright, m.cols, m.rows)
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
