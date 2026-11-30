"""Decode the original embedded map preview, never fabricate missing art."""
from parsers.ini_parser import IniParser
from parsers.map_pack import decode_pack,lzo_decode
from dataclasses import dataclass

@dataclass(frozen=True)
class Preview:
    width: int
    height: int
    pixels: bytes

def read_preview(raw):
    # Keep only the preview sections, not thousands of terrain pack lines.
    section='';lines=[]
    for line in IniParser.decode(raw).splitlines():
        stripped=line.strip()
        if stripped.startswith('[') and stripped.endswith(']'):
            section=stripped[1:-1].strip().casefold()
        if section in ('preview','previewpack'): lines.append(line)
    ini=IniParser(data='\n'.join(lines))
    pack=ini.section('PreviewPack')
    if not pack: return None
    try:
        rect=tuple(int(x.strip()) for x in ini.get_string('Preview','Size').split(','))
        if len(rect)!=4: raise ValueError()
        width,height=rect[2:]
        if not 0<width<=2048 or not 0<height<=2048 or width*height*3>8*1024*1024: raise ValueError()
    except ValueError as exc: raise ValueError('Invalid Preview.Size') from exc
    expected=width*height*3
    pixels=decode_pack(pack,lzo_decode,expected)
    if len(pixels)!=expected: raise ValueError('Preview byte count mismatch')
    return Preview(width,height,pixels)
