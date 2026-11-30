"""Decoder for Westwood TS/RA2 8-bit SHP sprites.

Retail TS/RA2 frame storage is selected by the low format byte:
0/1 = raw pixels, 2 = length-prefixed literal scanlines, 3 = RLE-Zero.
The remaining three bytes can contain legacy padding/flags.
RA2 shadow frames may occupy the second half of an even-sized frame set.
"""
import io
import struct

import pygame


class ShpParser:
    RAW_OPAQUE = 0
    RAW = 1
    SCANLINE = 2
    RLE_ZERO = 3
    MAX_DIMENSION = 4096
    MAX_FRAMES = 4096

    def __init__(self, data_bytes, pal_colors, *, allow_rle_tail_pixel=False, render=True):
        self.pal_colors = pal_colors
        self.render = render
        self.allow_rle_tail_pixel = allow_rle_tail_pixel
        self.rle_tail_pixels = 0
        self.frames = []
        self.shadow_frames = []
        self.frame_colors = []
        self.raw_frames = []
        self.has_shadow_frames = False
        self.source_frame_count = 0
        if data_bytes:
            self._parse_from_bytes(data_bytes)

    def _parse_from_bytes(self, data_bytes):
        stream = io.BytesIO(data_bytes)
        header = stream.read(8)
        if len(header) != 8:
            raise ValueError("Truncated SHP header")
        reserved, width, height, count = struct.unpack("<HHHH", header)
        if reserved != 0 or not 1 <= width <= self.MAX_DIMENSION or not 1 <= height <= self.MAX_DIMENSION:
            raise ValueError("Invalid SHP dimensions/header")
        if not 1 <= count <= self.MAX_FRAMES:
            raise ValueError("Invalid SHP frame count")
        table_end = 8 + count * 24
        if table_end > len(data_bytes):
            raise ValueError("Truncated SHP frame table")

        print(f"正在解压 SHP: 共 {count} 帧, 尺寸 {width}x{height}")
        headers = []
        for _ in range(count):
            raw = stream.read(24)
            if len(raw) != 24:
                raise ValueError("Truncated SHP frame header")
            x, y, fw, fh = struct.unpack_from("<HHHH", raw, 0)
            flags = raw[8]
            color = tuple(raw[12:15])
            offset = struct.unpack_from("<I", raw, 20)[0]
            if x + fw > width or y + fh > height:
                raise ValueError("SHP frame crop exceeds canvas")
            if fw > self.MAX_DIMENSION or fh > self.MAX_DIMENSION:
                raise ValueError("SHP frame exceeds dimension limit")
            if fw and fh and offset and flags not in (0, 1, 2, 3):
                raise ValueError(f"Unsupported SHP frame format {flags:#04x}")
            if offset and fw and fh and (offset < table_end or offset >= len(data_bytes)):
                raise ValueError("SHP frame data offset is out of range")
            headers.append((x, y, fw, fh, flags, color, offset))

        # Limit each frame to its own payload; never consume a following frame
        # to make a malformed frame appear valid. Shared offsets are permitted.
        offsets = sorted({row[6] for row in headers if row[2] and row[3] and row[6]})
        ends = dict(zip(offsets, offsets[1:] + [len(data_bytes)]))
        decoded = []
        for number, (x, y, fw, fh, flags, color, offset) in enumerate(headers):
            self.frame_colors.append(color)
            if fw == 0 or fh == 0 or offset == 0:
                # Empty frames remain transparent, regardless of unused format bytes.
                pixels = bytes(fw * fh)
                flags = self.RAW
            else:
                limit = ends[offset]
                payload = io.BytesIO(data_bytes[offset:limit])
                try:
                    if flags == self.RLE_ZERO:
                        pixels = self._decompress_rle_data(payload, fw, fh)
                    elif flags == self.SCANLINE:
                        pixels = self._decode_literal_rows(payload, fw, fh)
                    else:
                        pixels = payload.read(fw * fh)
                        if len(pixels) != fw * fh:
                            raise ValueError("Truncated uncompressed SHP frame")
                except ValueError as exc:
                    raise ValueError(f"frame {number}/{count}, format={flags}, "
                                     f"crop={fw}x{fh}, offset={offset}, span={limit-offset}: {exc}") from exc
            decoded.append((x, y, fw, fh, flags, pixels))

        self.source_frame_count = count
        self.raw_frames = [row[5] for row in decoded]
        self.has_shadow_frames = self._detect_shadow_half(decoded)

        if not self.render:
            return

        if self.has_shadow_frames:
            visible_count = count // 2
            color_rows = decoded[:visible_count]
            shadow_rows = decoded[visible_count:]
            self.shadow_frames = [self._make_shadow(row, width, height) for row in shadow_rows]
            for color_row, shadow in zip(color_rows, self.shadow_frames):
                color = self._make_color(color_row, width, height)
                combined = pygame.Surface((width, height), pygame.SRCALPHA)
                combined.blit(shadow, (0, 0))
                combined.blit(color, (0, 0))
                self.frames.append(combined)
        else:
            self.frames = [self._make_color(row, width, height) for row in decoded]

    @classmethod
    def _detect_shadow_half(cls, rows):
        if len(rows) < 2 or len(rows) % 2:
            return False
        first, second = rows[:len(rows)//2], rows[len(rows)//2:]
        first_has_color = any(any(value > 1 for value in row[5]) for row in first)
        shadow_has_ink = any(1 in row[5] for row in second)
        shadow_only = all(
            row[4] != cls.RAW_OPAQUE and
            all(value in (0, 1) for value in row[5])
            for row in second
        )
        return first_has_color and shadow_has_ink and shadow_only

    def _make_color(self, row, canvas_width, canvas_height):
        x, y, width, height, flags, pixels = row
        surface = pygame.Surface((canvas_width, canvas_height), pygame.SRCALPHA)
        transparent = flags != self.RAW_OPAQUE
        for py in range(height):
            base = py * width
            for px in range(width):
                index = pixels[base + px]
                if transparent and index == 0:
                    continue
                surface.set_at((x + px, y + py), self.pal_colors[index])
        return surface

    @staticmethod
    def _make_shadow(row, canvas_width, canvas_height):
        x, y, width, height, flags, pixels = row
        surface = pygame.Surface((canvas_width, canvas_height), pygame.SRCALPHA)
        for py in range(height):
            base = py * width
            for px in range(width):
                if pixels[base + px] == 1:
                    surface.set_at((x + px, y + py), (0, 0, 0, 112))
        return surface

    @staticmethod
    def _decode_literal_rows(stream, frame_width, frame_height):
        """Decode format 2: row length includes its own two-byte header."""
        output = bytearray()
        for _ in range(frame_height):
            header = stream.read(2)
            if len(header) != 2:
                raise ValueError("Truncated literal scanline header")
            length = struct.unpack("<H", header)[0] - 2
            if length != frame_width:
                raise ValueError("Invalid literal scanline width")
            row = stream.read(length)
            if len(row) != length:
                raise ValueError("Truncated literal scanline")
            output.extend(row)
        return bytes(output)

    def _decompress_rle_data(self, stream, frame_width, frame_height):
        """Decode TS/RA2 RLE-Zero, whose row lengths include their 2-byte header."""
        output = bytearray()
        for row_index in range(frame_height):
            length_bytes = stream.read(2)
            if len(length_bytes) != 2:
                raise ValueError("Truncated RLE-Zero row header")
            row_length = struct.unpack("<H", length_bytes)[0]
            # Retail scanlines may encode a single transparent pixel past
            # the crop's right edge, even outside low-bridge sprites.
            max_width = frame_width + 1
            if row_length < 2 or row_length > max_width * 2 + 2:
                raise ValueError("Invalid RLE-Zero row length")
            encoded = stream.read(row_length - 2)
            if len(encoded) != row_length - 2:
                raise ValueError("Truncated RLE-Zero row")
            line = bytearray()
            pos = 0
            while pos < len(encoded):
                value = encoded[pos]
                pos += 1
                if value == 0:
                    if pos >= len(encoded):
                        raise ValueError("Truncated RLE-Zero run")
                    run = encoded[pos]
                    pos += 1
                    # The count is an unsigned byte. 00 00 is a zero-length
                    # run, not 256 pixels. Retail SHPs can contain these no-ops.
                    line.extend(b"\x00" * run)
                else:
                    line.append(value)
                if len(line) > frame_width:
                    # Retail TREE19–24 logs contain terminal zero-runs
                    # that end at crop width + 1. Discard that transparent
                    # pixel without affecting the next scanline or visible art.
                    # Keep the existing low-bridge exception for a literal
                    # tail until those original bytes can be inspected.
                    if (len(line) == frame_width + 1 and pos == len(encoded)
                            and (value == 0 or self.allow_rle_tail_pixel)):
                        line.pop()
                        self.rle_tail_pixels += 1
                    else:
                        raise ValueError(
                            f"RLE-Zero row exceeds frame width: row={row_index}, "
                            f"decoded={len(line)}, width={frame_width}, "
                            f"encoded={len(encoded)}, token_offset={pos-1}, "
                            f"row_tail={encoded[-24:].hex(' ')}"
                        )
            if len(line) < frame_width:
                line.extend(b"\x00" * (frame_width - len(line)))
            output.extend(line)
        return bytes(output)
