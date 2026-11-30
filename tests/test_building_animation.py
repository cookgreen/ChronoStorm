import unittest
from types import SimpleNamespace

from game.entities.animation import AnimationTrack
from game.entities.building import Building

try:
    import pygame
except ImportError:
    pygame = None


class AnimationTrackTests(unittest.TestCase):
    def test_loop_region_and_rate_are_respected(self):
        track = AnimationTrack(
            frames=(0, 1, 2, 3, 4), start=0, end=4,
            loop_start=1, loop_end=2, loop_count=-1, rate=60
        )
        self.assertEqual([track.frame_index(t) for t in (0, 1, 2, 3, 4)], [0, 1, 2, 1, 2])

    def test_finite_loop_stops_on_end(self):
        track = AnimationTrack(
            frames=(0, 1, 2, 3, 4), start=0, end=4,
            loop_start=1, loop_end=2, loop_count=0, rate=60
        )
        self.assertEqual(track.frame_index(0), 0)
        self.assertEqual(track.frame_index(1), 1)
        self.assertEqual(track.frame_index(3), 4)

    def test_art_rate_is_frames_per_minute(self):
        track = AnimationTrack(frames=(0, 1, 2, 3), rate=300)
        self.assertEqual(track.frame_index(.19), 0)
        self.assertEqual(track.frame_index(.21), 1)


class FakeMap:
    tile_width = 60
    tile_height = 30

    def grid_to_screen(self, x, y):
        return ((x-y)*30, (x+y)*15)


class BuildingGeometryTests(unittest.TestCase):
    def test_square_and_rectangular_foundation_anchor(self):
        m = FakeMap()
        square = Building(None, 4, 5, 2, 2)
        self.assertEqual(square.anchor_screen(m), (-30, 165))
        rectangular = Building(None, 4, 5, 3, 2)
        self.assertEqual(rectangular.anchor_screen(m), (0, 180))

    @unittest.skipIf(pygame is None, "Pygame required")
    def test_buildup_state_completes_before_active_art(self):
        pygame.init()
        body = pygame.Surface((20, 20), pygame.SRCALPHA)
        body.fill((20, 200, 20, 255))
        first = pygame.Surface((20, 20), pygame.SRCALPHA)
        first.fill((200, 20, 20, 255))
        last = pygame.Surface((20, 20), pygame.SRCALPHA)
        last.fill((20, 20, 200, 255))
        sprite = SimpleNamespace(frames=[body])
        building = Building(sprite, 0, 0, 2, 2,
                            buildup_frames=(first, last), buildup_duration=2.0)
        self.assertTrue(building.start_buildup())
        building.update_art(.5)
        self.assertTrue(building.is_constructing)
        self.assertEqual(building.current_image().get_at((0, 0)).r, 200)
        building.update_art(1.0)
        self.assertTrue(building.is_constructing)
        self.assertEqual(building.current_image().get_at((0, 0)).b, 200)
        building.update_art(.6)
        self.assertFalse(building.is_constructing)
        self.assertIs(building.current_image(), body)


if __name__ == "__main__":
    unittest.main()
