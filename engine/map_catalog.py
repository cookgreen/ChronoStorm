"""Discover real multiplayer map entries by archive ID, PKT and CSF metadata."""
from dataclasses import dataclass, asdict
from pathlib import Path
from hashlib import sha256
import re
from parsers.ini_parser import IniParser
from parsers.mix_parser import ra2_crc
from parsers.csf_parser import parse_csf

ARCHIVES=('multi.mix','multimd.mix')
MAX_MAP=16*1024*1024

@dataclass(frozen=True)
class MapEntry:
    reference: str
    archive: str
    filename: str
    name: str
    width: int
    height: int
    theater: str
    min_players: int
    max_players: int
    waypoints: int
    modes: tuple
    content_sha256: str = ''

    def as_dict(self): return asdict(self)


def loose_or_mounted(assets,root,name):
    p=Path(root)/name
    if p.is_file(): return p.read_bytes()
    return assets.get_file(name)


def packet_index(data):
    ini=IniParser(data=data)
    entries={}
    for item in ini.section('MultiMaps').values():
        filename=item.strip()
        if not filename: continue
        section=ini.section(filename)
        if not section and filename.lower().endswith('.map'):
            section=ini.section(filename[:-4])
        if not filename.lower().endswith(('.map','.mpr','.yrm')):
            filename+='.map'
        entries[ra2_crc(filename)]=(filename,section)
    return entries


def metadata(raw):
    # Skip huge base64 packs; preserve only the relevant header sections.
    selected=[]
    section=''
    has_pack=False
    for line in IniParser.decode(raw).splitlines():
        stripped=line.strip()
        if stripped.startswith('[') and stripped.endswith(']'):
            section=stripped[1:-1].strip().casefold()
            has_pack|=section=='isomappack5'
        if section in ('basic','map','waypoints'):
            selected.append(line)
    if not has_pack: return None
    ini=IniParser(data='\n'.join(selected))
    try:
        size=tuple(int(v.strip()) for v in ini.get_string('Map','Size').split(','))
        if len(size)!=4 or not all(0<v<=512 for v in size[2:]): return None
    except ValueError: return None
    starts=set()
    for k,v in ini.section('Waypoints').items():
        try:
            i,n=int(k),int(v)
            if 0<=i<8 and 0<=n%1000<512 and 0<=n//1000<512: starts.add(n)
        except ValueError: continue
    if len(starts)<2: return None
    return ini,size,len(starts)


def discover_maps(assets,root,edition='ra2'):
    if edition not in ('ra2','yr'): raise ValueError('Unknown edition')
    allowed=ARCHIVES if edition=='yr' else ARCHIVES[:1]
    packets={};strings={};warnings=[]
    for suffix in (('', 'md') if edition=='yr' else ('',)):
        raw=loose_or_mounted(assets,root,'missions'+suffix+'.pkt')
        if raw: packets.update(packet_index(raw))
        raw=loose_or_mounted(assets,root,'ra2'+suffix+'.csf')
        if raw:
            try: strings.update(parse_csf(raw))
            except ValueError as exc: warnings.append('CSF: '+str(exc))
    # Same archive and ID may occur twice (nested plus loose). Last mount wins.
    entries={}
    found=set()
    for name,mix in assets.named_mixes:
        if name not in allowed: continue
        found.add(name)
        for file_id,(_,size) in mix.files.items():
            if not 32<=size<=MAX_MAP: continue
            try:
                # Most entries are maps. Only accept actual INI map metadata,
                # not every ID listed by a PKT or an arbitrary binary file.
                raw=mix.read_id(file_id)
                if not raw: continue
                if b'[' not in raw[:8192] and not raw.startswith((b'\xff\xfe',b'\xfe\xff')): continue
                parsed=metadata(raw)
                if parsed is None: continue
                ini,rect,count=parsed
                filename,pkt=packets.get(file_id,('',{}))
                desc=pkt.get('description') or ini.get_string('Basic','Name') or filename or f'{file_id&0xffffffff:08X}'
                title=strings.get(desc.casefold(),desc)
                def players(key,default):
                    try: return max(1,min(8,int(pkt.get(key,default))))
                    except (ValueError,TypeError): return default
                minimum=players('minplayers',ini.get_int('Basic','MinPlayer',2))
                maximum=players('maxplayers',ini.get_int('Basic','MaxPlayer',count))
                modes=pkt.get('gamemode') or ini.get_string('Basic','GameMode')
                ref=f'mix:{name}:{file_id&0xffffffff:08X}'
                entries[ref]=MapEntry(ref,name,filename,title,rect[2],rect[3],
                    ini.get_string('Map','Theater','TEMPERATE').upper(),
                    minimum,maximum,count,tuple(s.strip() for s in modes.split(',') if s.strip()),sha256(raw).hexdigest())
            except (ValueError,UnicodeError,OSError) as exc:
                warnings.append(f'{name}:{file_id&0xffffffff:08X}: {exc}')
    for name in allowed:
        if name not in found: warnings.append('Archive not mounted: '+name)
    return sorted(entries.values(),key=lambda m:(m.name.casefold(),m.archive,m.reference)),warnings


def load_catalog(root,edition):
    from engine.asset_manager import AssetManager
    from engine.resource_layout import mount_install
    assets=AssetManager()
    try:
        mount_install(assets,root,edition)
        return discover_maps(assets,root,edition)
    finally: assets.close()
