import pygame
import math
from game.world.movement import GridMovement


class Unit:
    def __init__(self, shp_parser, grid_x, grid_y):
        self.shp = shp_parser
        self.movement = GridMovement(grid_x, grid_y)
        self.current_frame = 0
        self.selected = False
        self.pixel_offset_x = 0
        self.pixel_offset_y = 0

    @property
    def grid_x(self):
        return self.movement.x

    @property
    def grid_y(self):
        return self.movement.y

    def move_to(self, goal, map_system, blocked):
        return self.movement.order(goal, map_system.cols, map_system.rows, blocked)

    def update(self, dt, map_system):
        self.movement.update(dt)
        dx, dy = self.movement.direction
        if dx or dy:
            screen_dx = (dx - dy) * map_system.tile_width / 2
            screen_dy = (dx + dy) * map_system.tile_height / 2
            angle = math.degrees(math.atan2(screen_dy * 2, screen_dx))
            sector = int(((angle + 90) % 360 + 22.5) // 45) % 8
            self.current_frame = (8 - sector) % 8

    def screen_position(self, map_system):
        x, y = map_system.grid_to_screen(self.grid_x, self.grid_y)
        return x + self.pixel_offset_x, y + self.pixel_offset_y

    def sprite_rect(self, map_system):
        if not self.shp.frames:
            return None
        image = self.shp.frames[self.current_frame % len(self.shp.frames)]
        x, y = self.screen_position(map_system)
        return image.get_rect(midbottom=(x, y + map_system.tile_height // 2))

    def hit_test(self, pos, map_system):
        rect = self.sprite_rect(map_system)
        return rect is not None and rect.collidepoint(pos)

    def draw(self, surface, map_system):
        rect = self.sprite_rect(map_system)
        if rect is None:
            return
        if self.selected:
            x, y = self.screen_position(map_system)
            pygame.draw.ellipse(surface, (80, 255, 80),
                                (int(x)-12, int(y)+3, 24, 12), 2)
        image = self.shp.frames[self.current_frame % len(self.shp.frames)]
        surface.blit(image, rect)
        if self.selected:
            pygame.draw.rect(surface, (80, 255, 80), rect.inflate(4, 4), 1)
