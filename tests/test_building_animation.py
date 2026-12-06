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
        # RB03 deliberately plays the outro instead of skipping directly to End.
        self.assertEqual([track.frame_index(t) for t in (2, 3, 4, 5)], [2, 3, 4, 4])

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
    def test_active_animation_y_sort_and_z_adjust_change_world_depth(self):
        from game.world.world import World
        building = SimpleNamespace(grid_x=2, grid_y=3, width_tiles=4, height_tiles=3)
        track = SimpleNamespace(y_sort=512, z_adjust=256)
        self.assertAlmostEqual(World.animation_depth(building, track), 11.0001)
        track.y_sort = -256
        track.z_adjust = 0
        self.assertAlmostEqual(World.animation_depth(building, track), 8.9999)

    def test_world_render_queue_interleaves_animation_with_units(self):
        if pygame is None:
            self.skipTest('Pygame required')
        from game.world.world import World
        class Map:
            tile_width = 60
            tile_height = 30
            def draw_terrain(self, surface, visibility): pass
            def contains(self, cell): return False
        order = []
        building = SimpleNamespace(
            grid_x=1, grid_y=1, width_tiles=1, height_tiles=1,
            owner='Player', health=100, max_health=100,
            bib_image=None, is_constructing=False,
            animation_layers=[SimpleNamespace(y_sort=256, z_adjust=0)],
            draw_bib=lambda surface, m: order.append('bib'),
            draw_body=lambda surface, m: order.append('building'),
            draw_animation=lambda surface, m, i: order.append('animation'),
            image_rect=lambda m: None, current_image=lambda: None,
        )
        unit = SimpleNamespace(
            grid_x=1, grid_y=1.5, owner='Computer', health=100,
            draw=lambda surface, m: order.append('unit'),
            screen_position=lambda m: (20, 20),
        )
        world = World(4, 4, None)
        world.map = Map()
        world.map_markers = []
        world.hovered_grid = (-1, -1)
        world.static_art = []
        world.buildings = [building]
        world.units = [unit]
        world.visibility = None
        world.shots = []
        world.draw(pygame.Surface((100, 100), pygame.SRCALPHA))
        self.assertEqual(order, ['building', 'unit', 'animation'])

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
