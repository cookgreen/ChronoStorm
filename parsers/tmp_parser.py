"""RA2 TMP base diamonds, metadata and optional extra pixel data."""
from dataclasses import dataclass
import struct


@dataclass(frozen=True)
class TmpCell:
    pixels: bytes
    height: int
    land: int
    slope: int
    extra: bytes
    extra_size: tuple
    extra_offset: tuple


def diamond_rows(pixels):
    if len(pixels) != 900:
        raise ValueError('Expected 900 TMP base pixels')
    offset = 0
    for y in range(29):
        width = 4*min(y+1, 29-y)
        yield (60-width)//2, y, pixels[offset:offset+width]
        offset += width


class TmpParser:
    def __init__(self, data):
        if len(data) < 16:
            raise ValueError('Truncated TMP header')
        self.cols, self.rows, width, height = struct.unpack_from('<IIII', data)
        count = self.cols*self.rows
        end = 16+4*count
        if (width, height) != (60, 30) or not 0 < count <= 100 or end > len(data):
            raise ValueError('Unsupported TMP geometry')
        self.cells = []
        for offset in struct.unpack_from(f'<{count}I', data, 16):
            if offset == 0:
                self.cells.append(None)
                continue
            if offset < end or offset+952 > len(data):
                raise ValueError('Truncated TMP cell')
            x,y,extra_at,_,_,ex,ey,ew,eh = struct.unpack_from('<iiIIIiiII', data, offset)
            flags = data[offset+36]
            z, land, slope = data[offset+40:offset+43]
            extra = b''
            if flags & 1:
                if not (0 < ew*eh <= 4*1024*1024 and extra_at >= 952
                        and offset+extra_at+ew*eh <= len(data)):
                    raise ValueError('Invalid TMP extra image')
                extra = data[offset+extra_at:offset+extra_at+ew*eh]
            self.cells.append(TmpCell(data[offset+52:offset+952],
                z, land, slope, extra, (ew,eh), (ex-x,ey-y)))
