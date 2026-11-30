import unittest
from game.entities.animation import Sequence
from game.world.formation import choose_slot, occupied_cells, segment_clear
from game.world.movement import GridMovement


class FormationTests(unittest.TestCase):
    def test_distinct_slots(self):
        used = set()
        for start in [(0, 0), (0, 1), (1, 0), (1, 1)]:
            slot = choose_slot(start, (3, 3), 6, 6, unavailable=used)
            self.assertIsNotNone(slot)
            self.assertNotIn(slot, used)
            used.add(slot)
        self.assertIn((3, 3), used)
        self.assertEqual(len(used), 4)

    def test_building_target(self):
        self.assertNotIn(choose_slot((0, 0), (2, 2), 5, 5, {(2, 2)}), {(2, 2), None})

    def test_unreachable_target(self):
        self.assertEqual(choose_slot((0, 0), (2, 2), 3, 3, {(1, 0), (0, 1)}), (0, 0))

    def test_outside_map(self):
        self.assertIsNone(choose_slot((0, 0), (-1, 1), 3, 3))

    def test_reserved_endpoints(self):
        m = GridMovement(0, 0)
        m.order((2, 0), 3, 3)
        m.update(.2)
        self.assertEqual(occupied_cells(m), {(0, 0), (1, 0)})

    def test_block_diagonal(self):
        self.assertFalse(segment_clear((0, 0), (1, 1), {(1, 0)}))
        self.assertFalse(segment_clear((0, 0), (1, 1), {(1, 1)}))
        self.assertTrue(segment_clear((0, 0), (1, 1), set()))

    def test_wait_and_resume(self):
        m = GridMovement(0, 0)
        m.order((2, 0), 3, 3)
        m.update(1, lambda s, e: False)
        self.assertEqual((m.x, m.y), (0, 0))
        m.update(1, lambda s, e: True)
        self.assertEqual(m.cell, (2, 0))

    def test_no_new_segment_when_blocked(self):
        m = GridMovement(0, 0)
        m.order((2, 0), 3, 3)
        m.update(.2)
        m.update(2, lambda s, e: False)
        self.assertEqual(m.cell, (1, 0))
        self.assertEqual(list(m.path), [(2, 0)])


class AnimationTests(unittest.TestCase):
    def test_walk_direction_and_cycle(self):
        s = Sequence(8, 6, 6, 10)
        self.assertEqual(s.frame(3, 0, 56), 26)
        self.assertEqual(s.frame(3, .15, 56), 27)
        self.assertEqual(s.frame(3, .65, 56), 26)

    def test_short_sheet_fallback(self):
        self.assertEqual(Sequence(8, 6, 6).frame(7, 1, 4), 3)
        self.assertEqual(Sequence().frame(7, 1, 0), 0)

    def test_idle(self):
        self.assertEqual(Sequence().frame(5, 100, 8), 5)


if __name__ == "__main__":
    unittest.main()
