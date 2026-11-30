import pygame
from game.world.map import IsometricMap
from game.world.formation import choose_slot, occupied_cells, segment_clear

class World:
    def __init__(self, rows, cols, tile_shp, offset_x=0, offset_y=100):
        self.map = IsometricMap(rows, cols, tile_shp, offset_x, offset_y)
        self.units = []
        self.buildings = []
        self.hovered_grid = (-1, -1)
        self.map_markers = []

    def add_unit(self, unit):
        self.units.append(unit)

    def add_building(self, building):
        self.buildings.append(building)

    def blocked_cells(self):
        return self.map.terrain_blocked | {
            (x, y)
            for b in self.buildings
            for x in range(b.grid_x, b.grid_x + b.width_tiles)
            for y in range(b.grid_y, b.grid_y + b.height_tiles)
        }

    def select_at(self, pos, additive=False):
        ordered = sorted(self.units, key=lambda u: u.grid_x + u.grid_y, reverse=True)
        selected = next((u for u in ordered if u.hit_test(pos, self.map)), None)
        if not additive:
            for unit in self.units:
                unit.selected = unit is selected
        elif selected is not None:
            selected.selected = not selected.selected
        return selected

    def select_rect(self, rect, additive=False):
        for unit in self.units:
            hit = rect.collidepoint(unit.screen_position(self.map))
            unit.selected = hit or (additive and unit.selected)

    def occupied_by_others(self, unit):
        return set().union(*(occupied_cells(other.movement)
                             for other in self.units if other is not unit))

    def move_selected(self, pos):
        target = self.map.screen_to_grid(*pos)
        if not self.map.contains(target):
            return False
        blocked = self.blocked_cells()
        selected = [u for u in self.units if u.selected]
        selected.sort(key=lambda u: ((u.grid_x-target[0])**2 +
                                     (u.grid_y-target[1])**2))
        accepted = False
        for unit in selected:
            m = unit.movement
            start = m.path[0] if (m.x, m.y) != m.cell and m.path else m.cell
            reserved = self.occupied_by_others(unit)
            reserved.update(other.goal for other in self.units
                            if other is not unit and other.goal is not None)
            slot = choose_slot(start, target, self.map.cols, self.map.rows,
                               blocked, reserved)
            if slot is not None:
                accepted = unit.move_to(slot, self.map, blocked) or accepted
        return accepted

    def update(self, mouse_pos, is_ui_hovered, dt=0.0):
        blocked = self.blocked_cells()
        for unit in self.units:
            m = unit.movement
            # Retry a blocked route only from a cell center.
            if unit.wait_time >= 0.5 and unit.goal is not None and (m.x, m.y) == m.cell:
                unit.move_to(unit.goal, self.map, blocked | self.occupied_by_others(unit))
                unit.wait_time = 0.0
            def can_enter(start, end):
                return segment_clear(start, end, blocked | self.occupied_by_others(unit))
            unit.update(dt, self.map, can_enter)
        self.hovered_grid = (-1, -1) if is_ui_hovered else self.map.screen_to_grid(*mouse_pos)

    def draw(self, surface):
        # 1. 画底层绿线网格
        self.map.draw_terrain(surface)
        for cell, color in self.map_markers:
            sx, sy = self.map.grid_to_screen(*cell)
            pygame.draw.circle(surface, color, (int(sx), int(sy)), 5, 2)
        
        if self.map.contains(self.hovered_grid):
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