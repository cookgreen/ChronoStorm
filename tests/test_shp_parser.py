import io
import struct
import unittest

try:
    import pygame
except ImportError:
    pygame = None

from parsers.shp_parser import ShpParser


def make_shp(width, height, frames):
    table_end = 8 + 24 * len(frames)
    offsets = []
    cursor = table_end
    for row in frames:
        payload = row["payload"]
        offsets.append(cursor if payload else 0)
        cursor += len(payload)
    out = bytearray(struct.pack("<HHHH", 0, width, height, len(frames)))
    for row, offset in zip(frames, offsets):
        x, y, fw, fh = row.get("crop", (0, 0, width, height))
        out.extend(struct.pack(
            "<HHHHI4sII", x, y, fw, fh, row["flags"],
            row.get("color", b"\\0\\0\\0\\0"), 0, offset
        ))
    for row in frames:
        out.extend(row["payload"])
    return bytes(out)


def frame(flags, payload, crop=None):
    row = {"flags": flags, "payload": payload}
    if crop is not None:
        row["crop"] = crop
    return row


@unittest.skipIf(pygame is None, "Pygame required")
class ShpFormatTests(unittest.TestCase):
    def setUp(self):
        pygame.init()
        self.palette = [(i, i, i, 255) for i in range(256)]

    def test_transparency_flag_does_not_mean_rle(self):
        data = make_shp(2, 1, [frame(0x02, bytes((0, 7)))])
        sprite = ShpParser(data, self.palette)
        self.assertEqual(len(sprite.frames), 1)
        self.assertEqual(sprite.frames[0].get_at((0, 0)).a, 0)
        self.assertEqual(sprite.frames[0].get_at((1, 0)).r, 7)

    def test_rle_flag_is_0x04_and_rows_include_length(self):
        # One row: two transparent pixels, then palette indices 5 and 6.
        encoded = struct.pack("<H", 6) + bytes((0, 2, 5, 6))
        data = make_shp(4, 1, [frame(0x06, encoded)])
        sprite = ShpParser(data, self.palette)
        image = sprite.frames[0]
        self.assertEqual([image.get_at((x, 0)).a for x in range(4)], [0, 0, 255, 255])
        self.assertEqual([image.get_at((x, 0)).r for x in (2, 3)], [5, 6])

    def test_opaque_palette_index_zero_is_not_transparent(self):
        data = make_shp(2, 1, [frame(0, bytes((0, 9)))])
        image = ShpParser(data, self.palette).frames[0]
        self.assertEqual(image.get_at((0, 0)).a, 255)
        self.assertEqual(image.get_at((0, 0)).r, 0)

    def test_second_half_shadow_frames_are_paired_under_color(self):
        data = make_shp(2, 1, [
            frame(0x02, bytes((2, 0))),
            frame(0x02, bytes((3, 0))),
            frame(0x02, bytes((0, 1))),
            frame(0x02, bytes((1, 0))),
        ])
        sprite = ShpParser(data, self.palette)
        self.assertTrue(sprite.has_shadow_frames)
        self.assertEqual(sprite.source_frame_count, 4)
        self.assertEqual(len(sprite.frames), 2)
        self.assertEqual(len(sprite.shadow_frames), 2)
        # Shadow pixel is retained on the combined visible frame.
        self.assertEqual(sprite.frames[0].get_at((1, 0)).a, 112)
        self.assertEqual(sprite.frames[0].get_at((1, 0)).r, 0)

    def test_rejects_truncated_frame_table(self):
        with self.assertRaises(ValueError):
            ShpParser(struct.pack("<HHHH", 0, 2, 2, 1), self.palette)


if __name__ == "__main__":
    unittest.main()
