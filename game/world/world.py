import pygame
from game.world.map import IsometricMap

class World:
    def __init__(self, rows, cols, tile_shp, offset_x=0, offset_y=100):
        self.map = IsometricMap(rows, cols, tile_shp, offset_x, offset_y)
        self.units = []
        self.buildings = []
        self.hovered_grid = (-1, -1)

    def add_unit(self, unit):
        self.units.append(unit)

    def add_building(self, building):
        self.buildings.append(building)

    def blocked_cells(self):
        return {
            (x, y)
            for b in self.buildings
            for x in range(b.grid_x, b.grid_x + b.width_tiles)
            for y in range(b.grid_y, b.grid_y + b.height_tiles)
        }

    def select_at(self, pos):
        ordered = sorted(self.units, key=lambda u: u.grid_x + u.grid_y, reverse=True)
        selected = next((u for u in ordered if u.hit_test(pos, self.map)), None)
        for unit in self.units:
            unit.selected = unit is selected
        return selected

    def move_selected(self, pos):
        goal = self.map.screen_to_grid(*pos)
        blocked = self.blocked_cells()
        for unit in self.units:
            if unit.selected:
                return unit.move_to(goal, self.map, blocked)
        return False

    def update(self, mouse_pos, is_ui_hovered, dt=0.0):
        for unit in self.units:
            unit.update(dt, self.map)
        if is_ui_hovered:
            self.hovered_grid = (-1, -1)
        else:
            self.hovered_grid = self.map.screen_to_grid(mouse_pos[0], mouse_pos[1])
            

    def draw(self, surface):
        # 1. 画底层绿线网格
        self.map.draw_terrain(surface)
        
        if 0 <= self.hovered_grid[0] < self.map.cols and 0 <= self.hovered_grid[1] < self.map.rows:
            hx, hy = self.hovered_grid
            sx, sy = self.map.grid_to_screen(hx, hy)
            pts = [
                (sx, sy - self.map.tile_height/2),
                (sx + self.map.tile_width/2, sy),
                (sx, sy + self.map.tile_height/2),
                (sx - self.map.tile_width/2, sy)
            ]
            pygame.draw.polygon(surface, (255, 255, 255), pts, 2)
        
        all_entities = []
        all_entities.extend(self.buildings)
        all_entities.extend(self.units)
            
        # 根据 grid_x + grid_y 排序
        all_entities.sort(key=lambda e: e.grid_x + e.grid_y)

        # 3. 按排序后的顺序逐个渲染
        for entity in all_entities:
            entity.draw(surface, self.map)