"""Regression coverage for Stage 10.2 sprite picking."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

import pygame
from game.entities.building import Building
from game.entities.unit import Unit
from game.world.map import IsometricMap


class SpritePickingTests(unittest.TestCase):
    def setUp(self):
        self.map = IsometricMap(12, 12, None, 200, 100)

    def test_building_transparent_gap_outside_foundation(self):
        body = pygame.Surface((20, 80), pygame.SRCALPHA)
        body.set_at((1, 1), (255, 255, 255, 255))
        body.set_at((18, 8), (255, 255, 255, 255))
        building = Building(SimpleNamespace(frames=[body]), 5, 5, 1, 1)
        rect = building.image_rect(self.map)
        self.assertTrue(building.hit_test((rect.x + 1, rect.y + 1), self.map))
        self.assertFalse(building.hit_test((rect.x + 10, rect.y + 5), self.map))
        self.assertTrue(building.hit_test(self.map.grid_to_screen(5, 5), self.map))

    def test_building_uses_current_buildup_image(self):
        body = pygame.Surface((20, 80), pygame.SRCALPHA)
        body.fill((255, 255, 255, 255))
        buildup = pygame.Surface((20, 80), pygame.SRCALPHA)
        building = Building(SimpleNamespace(frames=[body]), 5, 5, 1, 1,
                            buildup_frames=(buildup,), buildup_duration=1)
        rect = building.image_rect(self.map)
        point = (rect.x + 5, rect.y + 5)
        self.assertTrue(building.hit_test(point, self.map))
        self.assertTrue(building.start_buildup())
        self.assertFalse(building.hit_test(point, self.map))
        building.update_art(1)
        self.assertTrue(building.hit_test(point, self.map))

    def test_voxel_miss_does_not_request_raster(self):
        canvas = pygame.Surface((80, 80), pygame.SRCALPHA)
        canvas.fill((200,200,200,255))
        sprite = SimpleNamespace(frames=[canvas], image=Mock(return_value=canvas))
        unit = Unit(sprite, 5, 5)
        self.assertFalse(unit.hit_test((0, 0), self.map))
        sprite.image.assert_not_called()
        self.assertTrue(unit.hit_test(unit.screen_position(self.map), self.map))
        sprite.image.assert_called_once()

    def test_shp_pick_uses_current_frame_dimensions(self):
        small = pygame.Surface((10, 10), pygame.SRCALPHA)
        large = pygame.Surface((40, 40), pygame.SRCALPHA)
        large.fill((200,200,200,255))
        unit = Unit(SimpleNamespace(frames=[small, large]), 5, 5)
        unit.current_frame = 1
        x, y = unit.screen_position(self.map)
        self.assertTrue(unit.hit_test((x + 15, y), self.map))
        unit.current_frame = 0
        self.assertFalse(unit.hit_test((x + 15, y), self.map))


if __name__ == '__main__':
    unittest.main()
