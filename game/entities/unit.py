import pygame
import math
from game.world.movement import GridMovement
from game.entities.animation import Sequence


class Unit:
    def __init__(self, shp_parser, grid_x, grid_y, walk_sequence=None,
                 ready_sequence=None, speed=2.0, unit_type=None):
        self.shp = shp_parser
        self.movement = GridMovement(grid_x, grid_y, speed=speed)
        self.unit_type = unit_type
        self.ready_sequence = ready_sequence or Sequence()
        self.max_health = unit_type.strength if unit_type else 100
        self.health = self.max_health
        self.current_frame = self.ready_sequence.frame(0, 0, len(self.shp.frames))
        self.facing = 0
        self.walk_sequence = walk_sequence
        self.animation_time = 0.0
        self.wait_time = 0.0
        self.goal = None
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
        accepted = self.movement.order(goal, map_system.cols, map_system.rows, blocked)
        if accepted:
            self.goal = goal
            self.wait_time = 0.0
        return accepted

    def update(self, dt, map_system, can_enter=None):
        previous = (self.grid_x, self.grid_y)
        self.movement.update(dt, can_enter)
        moving = previous != (self.grid_x, self.grid_y)
        self.wait_time = self.wait_time + max(0, dt) if self.movement.path and not moving else 0.0
        if not self.movement.path:
            self.goal = None
        dx, dy = self.movement.direction
        if moving and (dx or dy):
            screen_dx = (dx - dy) * map_system.tile_width / 2
            screen_dy = (dx + dy) * map_system.tile_height / 2
            angle = math.degrees(math.atan2(screen_dy * 2, screen_dx))
            sector = int(((angle + 90) % 360 + 22.5) // 45) % 8
            self.facing = (8 - sector) % 8
        self.animation_time = self.animation_time + max(0, dt) if moving else 0.0
        sequence = self.walk_sequence if moving and self.walk_sequence else self.ready_sequence
        self.current_frame = sequence.frame(self.facing, self.animation_time, len(self.shp.frames))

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
