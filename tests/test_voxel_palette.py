import unittest
from types import SimpleNamespace
from unittest.mock import patch

from game.entities.unit_factory import UnitFactory


class VoxelPaletteTests(unittest.TestCase):
    def setUp(self):
        self.palette = tuple((i, i, i) for i in range(256))
        self.model = SimpleNamespace(
            palette=self.palette,
            limbs=[SimpleNamespace(voxels=((0, 0, 0, 1, 0),))]
        )

    def test_uses_embedded_vxl_palette_then_house_remap(self):
        with patch('game.entities.unit_factory.Vxl', return_value=self.model):
            palette = UnitFactory._voxel_palette(b'fixture', 'Soviet')
        self.assertEqual(len(palette), 256)
        self.assertNotEqual(palette[16], self.palette[16])
        self.assertEqual(palette[40], self.palette[40])

    def test_neutral_uses_embedded_palette_unchanged(self):
        with patch('game.entities.unit_factory.Vxl', return_value=self.model):
            palette = UnitFactory._voxel_palette(b'fixture')
        self.assertEqual(palette, self.palette)

    def test_rejects_empty_voxel_model(self):
        empty = SimpleNamespace(palette=self.palette,
                                limbs=[SimpleNamespace(voxels=())])
        with patch('game.entities.unit_factory.Vxl', return_value=empty):
            with self.assertRaisesRegex(ValueError, 'no renderable voxels'):
                UnitFactory._voxel_palette(b'empty', 'Soviet')


if __name__ == '__main__':
    unittest.main()
