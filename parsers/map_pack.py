"""Bounded Westwood map pack decoding. LZO requires python-lzo or liblzo2."""
import base64
import ctypes
import ctypes.util
import struct
from functools import lru_cache


@lru_cache(maxsize=1)
def native_lzo():
    name = ctypes.util.find_library('lzo2')
    if not name:
        raise RuntimeError('Install python-lzo or system liblzo2 to load IsoMapPack5')
    lib = ctypes.CDLL(name)
    fn = lib.lzo1x_decompress_safe
    fn.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p,
                   ctypes.POINTER(ctypes.c_size_t), ctypes.c_void_p]
    fn.restype = ctypes.c_int
    return lib, fn


def lzo_decode(data, size):
    try:
        import lzo
    except ImportError:
        try:
            _, fn = native_lzo()
        except (RuntimeError,OSError):
            from parsers.lzo1x import decode_lzo1x
            return decode_lzo1x(data,size)
        src = ctypes.create_string_buffer(data)
        dst = ctypes.create_string_buffer(size)
        length = ctypes.c_size_t(size)
        code = fn(src, len(data), dst, ctypes.byref(length), None)
        if code != 0 or length.value != size:
            raise ValueError('Invalid LZO block')
        return dst.raw
    output = lzo.decompress(data, False, size)
    if len(output) != size:
        raise ValueError('LZO size mismatch')
    return output


def lcw_decode(data, size):
    """Format80 block, including relative-offset extension."""
    out = bytearray()
    i = 0
    relative = bool(data and data[0] == 0)
    if relative:
        i += 1

    def take(n):
        nonlocal i
        if i+n > len(data):
            raise ValueError('Truncated LCW')
        value = data[i:i+n]
        i += n
        return value

    def word():
        return int.from_bytes(take(2), 'little')

    def check(n):
        if len(out)+n > size:
            raise ValueError('LCW output overflow')

    def copy(n, pos):
        check(n)
        if not 0 <= pos < len(out):
            raise ValueError('Invalid LCW back-reference')
        for _ in range(n):
            out.append(out[pos])
            pos += 1

    while i < len(data):
        c = take(1)[0]
        if c == 0x80:
            if len(out) != size:
                raise ValueError('LCW output size mismatch')
            return bytes(out)
        if c < 0x80:
            count = (c >> 4)+3
            distance = ((c & 15) << 8) | take(1)[0]
            copy(count, len(out)-distance)
        elif c < 0xc0:
            count = c & 63
            check(count)
            out.extend(take(count))
        elif c == 0xfe:
            count = word()
            check(count)
            out.extend(take(1)*count)
        else:
            count = word() if c == 0xff else (c & 63)+3
            pos = word()
            copy(count, len(out)-pos if relative else pos)
    raise ValueError('Missing LCW terminator')


def decode_pack(section, decoder, limit=8*1024*1024):
    try:
        encoded = ''.join(section[key] for key in sorted(section, key=int))
        data = base64.b64decode(encoded, validate=True)
    except (ValueError, TypeError) as exc:
        raise ValueError('Invalid numbered Base64 pack') from exc
    out = bytearray()
    offset = 0
    while offset < len(data):
        if len(data)-offset < 4:
            raise ValueError('Truncated map pack header')
        packed, raw = struct.unpack_from('<HH', data, offset)
        offset += 4
        if packed == raw == 0 and offset == len(data):
            break
        if not packed or not raw or offset+packed > len(data) or len(out)+raw > limit:
            raise ValueError('Invalid map pack block size')
        block = decoder(data[offset:offset+packed], raw)
        if len(block) != raw:
            raise ValueError('Map pack output size mismatch')
        out.extend(block)
        offset += packed
    return bytes(out)
