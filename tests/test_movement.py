import unittest
from game.world.pathfinding import find_path
from game.world.movement import GridMovement


class PathTests(unittest.TestCase):
    def test_detour(self):
        blocked = {(2, 1), (2, 2), (2, 3)}
        path = find_path((0, 2), (4, 2), 5, 5, blocked)
        self.assertEqual(path[-1], (4, 2))
        self.assertFalse(blocked.intersection(path))

    def test_corner(self):
        self.assertIsNone(find_path((0, 0), (1, 1), 2, 2, {(1, 0), (0, 1)}))

    def test_invalid(self):
        self.assertIsNone(find_path((0, 0), (-1, 0), 3, 3))

    def test_same_cell(self):
        self.assertEqual(find_path((0, 0), (0, 0), 3, 3), [])

    def test_four_directions(self):
        self.assertEqual(len(find_path((0, 0), (2, 2), 3, 3, diagonal=False)), 4)


class MovementTests(unittest.TestCase):
    def test_frame_rate_independence(self):
        a, b = GridMovement(0, 0), GridMovement(0, 0)
        for m in (a, b):
            self.assertTrue(m.order((4, 4), 5, 5))
        a.update(1)
        for _ in range(100):
            b.update(.01)
        self.assertAlmostEqual(a.x, b.x)
        self.assertAlmostEqual(a.y, b.y)

    def test_arrival(self):
        m = GridMovement(0, 0)
        m.order((4, 4), 5, 5)
        m.update(10)
        self.assertEqual((m.x, m.y), (4, 4))
        self.assertFalse(m.path)

    def test_redirect_mid_segment(self):
        m = GridMovement(0, 0)
        m.order((4, 0), 5, 5)
        m.update(.2)
        self.assertTrue(m.order((0, 4), 5, 5))
        self.assertEqual(m.path[0], (1, 0))
        m.update(10)
        self.assertEqual(m.cell, (0, 4))

    def test_invalid_order_preserves_path(self):
        m = GridMovement(0, 0)
        m.order((4, 0), 5, 5)
        previous = list(m.path)
        self.assertFalse(m.order((4, 4), 5, 5, {(4, 4)}))
        self.assertEqual(list(m.path), previous)

    def test_negative_time(self):
        m = GridMovement(0, 0)
        m.order((4, 0), 5, 5)
        m.update(-1)
        self.assertEqual(m.cell, (0, 0))
        self.assertEqual(m.x, 0)


if __name__ == "__main__":
    unittest.main()
