"""Regression for retail IsoMapPack5 no-tile marker (0xffff)."""
import base64
import struct
import unittest
from types import SimpleNamespace
from parsers.map_parser import MapData, terrain_reference


def fixture():
    # Two genuine 11-byte records plus the map pack terminator.
    raw=struct.pack('<HHIBBB',10,20,65535,7,2,0)
    raw+=struct.pack('<HHIBBB',11,20,42,3,1,0)+bytes(4)
    block=bytes([17+len(raw)])+raw+bytes([17,0,0])
    encoded=base64.b64encode(struct.pack('<HH',len(block),len(raw))+block).decode()
    return ('[Map]\nSize=0,0,20,20\nTheater=SNOW\n[IsoMapPack5]\n1='+encoded+'\n').encode()


class RetailClearTileTests(unittest.TestCase):
    def test_exact_sentinel(self):
        self.assertEqual(terrain_reference(65535,7),(0,0))
        self.assertEqual(terrain_reference(65534,7),(65534,7))
        self.assertEqual(terrain_reference(42,3),(42,3))

    def test_map_pack_preserves_coordinates_and_height(self):
        data=MapData(fixture())
        tile=data.tiles[(10,20)]
        self.assertEqual((tile.index,tile.subtile,tile.height,tile.ice),(0,0,2,0))
        self.assertEqual((data.tiles[(11,20)].index,data.tiles[(11,20)].subtile),(42,3))
        self.assertEqual(data.theater,'SNOW')


try:
    import pygame
except ImportError:
    pygame=None


@unittest.skipIf(pygame is None,'Pygame required')
class StrictAtlasTests(unittest.TestCase):
    def test_clear_reference_uses_real_template_and_cache(self):
        from game.world.terrain import TerrainAtlas
        atlas=TerrainAtlas.__new__(TerrainAtlas)
        atlas.strict=True
        atlas.palette=[(0,0,0)]*256
        atlas.names=['clear01.sno']
        cell=SimpleNamespace(land=0)
        atlas.templates={0:SimpleNamespace(cells=[cell])}
        image=object()
        atlas.surfaces={(0,0):image}
        self.assertIs(atlas.cell(65535,7),cell)
        self.assertIs(atlas.images(65535,7),image)
        with self.assertRaisesRegex(ValueError,'Unknown terrain tile index 65534'):
            atlas.cell(65534,0)

if __name__=='__main__': unittest.main()
