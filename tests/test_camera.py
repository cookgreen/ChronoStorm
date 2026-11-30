import unittest
from engine.camera import CameraController, minimap_view_polygon, screen_to_map_float
from game.world.map import IsometricMap
from game.world.visibility import Visibility
from types import SimpleNamespace


class FakeMap:
    tile_width = 60
    tile_height = 30
    cols = 40
    rows = 30
    offset_x = 300
    offset_y = 200

    def height_at(self, x, y):
        return 0

    def pan(self, dx, dy, viewport):
        self.offset_x += dx
        self.offset_y += dy

    def grid_to_screen(self, x, y):
        return ((x-y)*30+self.offset_x, (x+y)*15+self.offset_y)


class FakeRect:
    x = 0
    y = 0
    width = 200
    height = 150


class CameraTests(unittest.TestCase):
    def test_edge_scroll_and_keyboard(self):
        camera = CameraController(edge_margin=20, speed=600)
        viewport = (0, 0, 800, 600)
        self.assertGreater(camera.scroll_delta((0, 300), viewport, .1)[0], 0)
        self.assertLess(camera.scroll_delta((799, 300), viewport, .1)[0], 0)
        self.assertEqual(camera.scroll_delta((400, 300), viewport, .1), (0, 0))
        self.assertEqual(camera.scroll_delta((0, 300), viewport, .1, ui_hovered=True), (0, 0))
        dx,dy=camera.scroll_delta((400, 300), viewport, .1, key_vector=(1, -1))
        self.assertAlmostEqual(dx,60/2**.5)
        self.assertAlmostEqual(dy,-60/2**.5)
        self.assertEqual(camera.scroll_delta((799,300),viewport,.1,key_vector=(1,0)),(60,0))

    def test_drag_delta_is_applied_in_camera_space(self):
        camera = CameraController()
        m = FakeMap()
        camera.begin_drag((100, 100))
        camera.drag((105, 107), m, (800, 600))
        self.assertEqual((m.offset_x, m.offset_y), (305, 207))
        camera.end_drag()

    def test_middle_drag_moves_map_with_pointer(self):
        camera = CameraController()
        m = FakeMap()
        camera.begin_drag((100, 100))
        self.assertTrue(camera.drag((130, 85), m, (800, 600)))
        self.assertEqual((m.offset_x, m.offset_y), (330, 185))
        camera.end_drag()
        self.assertFalse(camera.dragging)
        self.assertFalse(camera.drag((160, 160), m, (800, 600)))

    def test_isometric_projection_inverse(self):
        m = FakeMap()
        for cell in ((0, 0), (7, 11), (25, 4), (39, 29)):
            sx, sy = m.grid_to_screen(*cell)
            x, y = screen_to_map_float(m, sx, sy)
            self.assertAlmostEqual(x, cell[0], places=6)
            self.assertAlmostEqual(y, cell[1], places=6)

    def test_terrain_candidate_cells_are_viewport_culled(self):
        m = IsometricMap(100, 100, None, 300, 200)
        m.tiles = {(x, y): None for x in range(100) for y in range(100)}
        m.heights = (0,)
        cells = m._visible_cells(SimpleNamespace(left=0, top=0, right=200, bottom=120))
        self.assertIn((0, 0), cells)
        self.assertNotIn((99, 99), cells)
        self.assertEqual(cells, sorted(cells, key=lambda c: (sum(c), c[0])))

    def test_visibility_version_stays_stable_when_sources_do_not_move(self):
        unit = SimpleNamespace(owner='A', grid_x=5, grid_y=5, health=100, sight=2, detector=False)
        world = SimpleNamespace(units=[unit], buildings=[], map=SimpleNamespace(
            contains=lambda c: 0 <= c[0] < 20 and 0 <= c[1] < 20,
            height_at=lambda x, y: 0))
        visibility = Visibility()
        visibility.update(world, 'A')
        version = visibility.version
        visibility.update(world, 'A')
        self.assertEqual(visibility.version, version)

    def test_minimap_viewport_is_four_corners(self):
        m = FakeMap()
        polygon = minimap_view_polygon(m, (100, 80, 400, 300), FakeRect())
        self.assertEqual(len(polygon), 4)
        self.assertTrue(all(isinstance(value, int) for point in polygon for value in point))


if __name__ == "__main__":
    unittest.main()
