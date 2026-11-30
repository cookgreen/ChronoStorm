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
            row.get("color", b"\0\0\0\0"), 0, offset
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

    def test_raw_format_one_transparency(self):
        data = make_shp(2, 1, [frame(1, bytes((0, 7)))])
        sprite = ShpParser(data, self.palette)
        self.assertEqual(len(sprite.frames), 1)
        self.assertEqual(sprite.frames[0].get_at((0, 0)).a, 0)
        self.assertEqual(sprite.frames[0].get_at((1, 0)).r, 7)

    def test_retail_format_three_rle_rows_include_length(self):
        # One row: two transparent pixels, then palette indices 5 and 6.
        encoded = struct.pack("<H", 6) + bytes((0, 2, 5, 6))
        data = make_shp(4, 1, [frame(3, encoded)])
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
            frame(1, bytes((2, 0))),
            frame(1, bytes((3, 0))),
            frame(1, bytes((0, 1))),
            frame(1, bytes((1, 0))),
        ])
        sprite = ShpParser(data, self.palette)
        self.assertTrue(sprite.has_shadow_frames)
        self.assertEqual(sprite.source_frame_count, 4)
        self.assertEqual(len(sprite.frames), 2)
        self.assertEqual(len(sprite.shadow_frames), 2)
        # Shadow pixel is retained on the combined visible frame.
        self.assertEqual(sprite.frames[0].get_at((1, 0)).a, 112)
        self.assertEqual(sprite.frames[0].get_at((1, 0)).r, 0)

    def test_literal_scanlines_format_two(self):
        payload = struct.pack("<H", 5) + bytes((0, 7, 8))
        payload += struct.pack("<H", 5) + bytes((9, 0, 10))
        sprite = ShpParser(make_shp(3, 2, [frame(2, payload)]), self.palette)
        self.assertEqual(sprite.raw_frames[0], bytes((0,7,8,9,0,10)))
        self.assertEqual(sprite.frames[0].get_at((1,1)).a, 0)

    def test_retail_compressed_frame_with_padding_bytes(self):
        # The three bytes following the storage format are not compression bits.
        payload = struct.pack("<H", 4) + bytes((0, 20))
        data = make_shp(20, 1, [frame(0xCCCC0003, payload)])
        self.assertEqual(ShpParser(data, self.palette).raw_frames[0], bytes(20))

    def test_compressed_crop_shorter_than_raw(self):
        payload = (struct.pack("<H", 5) + bytes((0, 31, 7))) * 8
        data = make_shp(32, 8, [frame(3, payload)])
        sprite = ShpParser(data, self.palette)
        self.assertEqual(sprite.raw_frames[0], (bytes(31)+bytes((7,)))*8)
        self.assertEqual(sprite.frames[0].get_at((31,7)).r, 7)

    def test_empty_frame_with_unused_format_is_transparent(self):
        data = make_shp(2, 2, [frame(77, b"")])
        self.assertEqual(ShpParser(data, self.palette).frames[0].get_at((0,0)).a, 0)

    def test_raw_frame_cannot_read_next_frame(self):
        data = make_shp(4, 1, [frame(1, bytes((7,))), frame(1, bytes((1,2,3,4)))])
        with self.assertRaisesRegex(ValueError, "frame 0/2, format=1"):
            ShpParser(data, self.palette)

    def test_truncated_rle_and_literal_rows_are_rejected(self):
        for mode, payload in ((3, struct.pack("<H", 4)+bytes((0,))),
                              (2, struct.pack("<H", 6)+bytes((1,2)))):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                ShpParser(make_shp(4, 1, [frame(mode, payload)]), self.palette)

    def test_rle_zero_count_is_noop_not_256(self):
        encoded = bytes((0, 0, 7, 0, 2, 8, 0, 0))
        data = make_shp(4, 1, [frame(3, struct.pack("<H", len(encoded)+2)+encoded)])
        sprite = ShpParser(data, self.palette)
        self.assertEqual(sprite.raw_frames[0], bytes((7, 0, 0, 8)))

    def test_bridge_sized_rle_rows_with_zero_length_runs(self):
        # Synthetic 117x70 crop matching the reported low-bridge dimensions.
        # Each row contains a literal, a zero-length run and 116 zero pixels.
        encoded = bytes((9, 0, 0, 0, 116))
        payload = (struct.pack("<H", len(encoded)+2)+encoded)*70
        sprite = ShpParser(make_shp(117, 70, [frame(3, payload)]), self.palette)
        self.assertEqual(sprite.raw_frames[0], (bytes((9,))+bytes(116))*70)
        self.assertEqual(sprite.frames[0].get_at((0,69)).r, 9)
        self.assertEqual(sprite.frames[0].get_at((116,69)).a, 0)

    def test_rle_nonzero_overrun_still_rejected(self):
        encoded = bytes((0, 4, 5))
        data = make_shp(4, 1, [frame(3, struct.pack("<H", len(encoded)+2)+encoded)])
        with self.assertRaisesRegex(ValueError, "row=0, decoded=5, width=4"):
            ShpParser(data, self.palette)

    def test_low_bridge_tail_pixel_is_bounded_per_row(self):
        for width in (116, 117, 118, 124):
            # Both a final zero-run overflow and a final literal overflow.
            rows = [bytes((9, 0, width)), bytes((0, width, 7))]
            payload = b"".join(struct.pack("<H", len(row)+2)+row for row in rows)
            data = make_shp(width, 2, [frame(3, payload)])
            with self.subTest(width=width):
                with self.assertRaises(ValueError):
                    ShpParser(data, self.palette)
                sprite = ShpParser(data, self.palette, allow_rle_tail_pixel=True)
                self.assertEqual(sprite.raw_frames[0], bytes((9,))+bytes(width*2-1))
                self.assertEqual(sprite.rle_tail_pixels, 2)
                self.assertEqual(sprite.frames[0].get_at((0,1)).a, 0)

    def test_bridge_compatibility_rejects_larger_or_nonterminal_overflow(self):
        for row in (bytes((0, 6)), bytes((0, 5, 7))):
            payload = struct.pack("<H", len(row)+2)+row
            with self.subTest(row=row), self.assertRaises(ValueError):
                ShpParser(make_shp(4, 1, [frame(3, payload)]), self.palette,
                          allow_rle_tail_pixel=True)

    def test_bridge_loader_enables_compatibility_only_for_low_bridges(self):
        from types import SimpleNamespace
        from game.world.stock_art import StockArt
        row = bytes((9, 0, 3, 7))
        raw = make_shp(4, 1, [frame(3, struct.pack("<H", len(row)+2)+row)])
        assets = SimpleNamespace(get_file=lambda name: raw)
        registry = SimpleNamespace(art=SimpleNamespace(section=lambda name: {}))
        art = StockArt(assets, registry, self.palette, "tem")
        self.assertEqual(art.sprite("LOBRDG01")[0].get_at((0,0)).r, 9)
        with self.assertRaises(ValueError):
            art.sprite("TREE04")

    def test_retail_tree_scanlines_from_reported_hex(self):
        # Exact first-row payloads from the Windows traceback. The rest
        # of each frame is synthetic; verify visible pixels and row stride.
        cases = (
            ("TREE19", 47, 38, "00 0d a4 00 02 a4 00 02 a4 00 1c", {13:164,16:164,19:164}),
            ("TREE20", 37, 55, "00 0e 90 00 02 90 00 14", {14:144,17:144}),
            ("TREE21", 55, 57, "00 24 c0 00 13", {36:192}),
            ("TREE22", 71, 60, "00 21 ac 00 26", {33:172}),
            ("TREE23", 39, 61, "00 15 fa 00 12", {21:250}),
            ("TREE24", 31, 60, "00 0a 92 a4 00 03 92 00 01 92 a4 00 0d",
             {10:146,11:164,15:146,17:146,18:164}),
        )
        for name, width, height, hex_row, visible in cases:
            with self.subTest(tree=name):
                row = bytes.fromhex(hex_row)
                next_row = bytes((42, 0, width-1))
                blank = bytes((0, width))
                payload = b"".join(struct.pack("<H", len(r)+2)+r
                                   for r in [row, next_row]+[blank]*(height-2))
                data = make_shp(width, height, [frame(3, payload)])
                sprite = ShpParser(data, self.palette)
                expected = bytes(visible.get(x, 0) for x in range(width))
                self.assertEqual(sprite.raw_frames[0][:width], expected)
                self.assertEqual(len(sprite.raw_frames[0]), width*height)
                self.assertEqual(sprite.raw_frames[0][width], 42)
                self.assertEqual(sprite.rle_tail_pixels, 1)
                self.assertEqual(sprite.frames[0].get_at((width-1,0)).a, 0)

    def test_general_terminal_zero_padding_even_and_odd_widths(self):
        for width in (4, 5, 116, 117, 118, 124):
            row = bytes((9, 0, width))
            payload = struct.pack("<H", len(row)+2)+row
            with self.subTest(width=width):
                sprite = ShpParser(make_shp(width, 1, [frame(3, payload)]), self.palette)
                self.assertEqual(sprite.raw_frames[0], bytes((9,))+bytes(width-1))
                self.assertEqual(sprite.rle_tail_pixels, 1)

    def test_general_padding_rejects_nonterminal_or_larger_overflow(self):
        for row in (bytes((0, 6)), bytes((0, 5, 7))):
            payload = struct.pack("<H", len(row)+2)+row
            with self.subTest(row=row), self.assertRaises(ValueError):
                ShpParser(make_shp(4, 1, [frame(3, payload)]), self.palette)

    def test_rejects_truncated_frame_table(self):
        with self.assertRaises(ValueError):
            ShpParser(struct.pack("<HHHH", 0, 2, 2, 1), self.palette)


if __name__ == "__main__":
    unittest.main()
