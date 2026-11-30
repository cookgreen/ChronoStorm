import unittest
from game.entities.unit import voxel_heading_from_grid, shp_facing_from_grid, approach_heading


class VehicleOrientationTests(unittest.TestCase):
    def test_cardinal_grid_moves_map_to_screen_headings(self):
        self.assertEqual(voxel_heading_from_grid(1, 0), 4)
        self.assertEqual(voxel_heading_from_grid(0, 1), 12)
        self.assertEqual(voxel_heading_from_grid(-1, 0), 20)
        self.assertEqual(voxel_heading_from_grid(0, -1), 28)

    def test_diagonal_grid_moves_map_to_screen_headings(self):
        self.assertEqual(voxel_heading_from_grid(1, 1), 8)
        self.assertEqual(voxel_heading_from_grid(1, -1), 0)
        self.assertEqual(voxel_heading_from_grid(-1, 1), 16)
        self.assertEqual(voxel_heading_from_grid(-1, -1), 24)

    def test_shp_facing_uses_counterclockwise_ra2_order(self):
        self.assertEqual(shp_facing_from_grid(1, 0), 5)   # screen south-east
        self.assertEqual(shp_facing_from_grid(0, 1), 3)   # screen south-west
        self.assertEqual(shp_facing_from_grid(-1, 0), 1)  # screen north-west
        self.assertEqual(shp_facing_from_grid(0, -1), 7)  # screen north-east
        self.assertEqual(shp_facing_from_grid(1, 1), 4)   # screen south
        self.assertEqual(shp_facing_from_grid(1, -1), 6)  # screen east

    def test_turning_uses_shortest_wraparound(self):
        self.assertEqual(approach_heading(31, 1, 1), 0)
        self.assertEqual(approach_heading(1, 31, 1), 0)
        self.assertEqual(approach_heading(8, 8, 2), 8.0)

    def test_zero_direction_has_no_heading(self):
        self.assertIsNone(voxel_heading_from_grid(0, 0))


if __name__ == "__main__":
    unittest.main()
