"""Audit local RA2/YR resources and all discovered multiplayer maps.

Run from the repository root: python -m tools.retail_asset_validator --assets ...
No original file contents are written to the report.
"""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import struct
from types import SimpleNamespace

MAX_SCAN_BYTES = 64 * 1024 * 1024


def identify(raw):
    """Conservative signature/geometry candidates, not an exhaustive filename DB."""
    if raw.startswith(b'Voxel Animation'):
        return 'VXL'
    if len(raw) >= 16:
        cols, rows, width, height = struct.unpack_from('<4I', raw)
        if (width, height) == (60, 30) and 0 < cols*rows <= 100:
            return 'TMP'
    if len(raw) >= 8:
        reserved, width, height, count = struct.unpack_from('<4H', raw)
        if (reserved == 0 and 0 < width <= 4096 and 0 < height <= 4096
                and 0 < count <= 4096 and 8+24*count <= len(raw)):
            for i in range(count):
                x,y,w,h = struct.unpack_from('<4H',raw,8+24*i)
                mode = raw[16+24*i]
                offset = struct.unpack_from('<I',raw,28+24*i)[0]
                if w and h and offset:
                    if mode <= 3 and x+w <= width and y+h <= height and offset >= 8+24*count:
                        return 'SHP'
                    break
    if len(raw) >= 24:
        frames, limbs = struct.unpack_from('<2I', raw, 16)
        if (0 < frames <= 4096 and 0 < limbs <= 128
                and len(raw) == 24+16*limbs+48*frames*limbs):
            labels = [raw[24+16*i:40+16*i].split(b'\0',1)[0] for i in range(limbs)]
            if all(label and all(32 <= c < 127 for c in label) for label in labels):
                return 'HVA'
    return None


class Audit:
    def __init__(self):
        self.counts = Counter()
        self.failures = []
        self.skips = []

    def check(self, category, name, fn):
        self.counts[category+'_checked'] += 1
        try:
            result = fn()
        except Exception as exc:
            self.counts[category+'_failed'] += 1
            self.failures.append(dict(category=category, name=name,
                                      error=f'{type(exc).__name__}: {exc}'))
            return False, None
        self.counts[category+'_passed'] += 1
        return True, result

    def skip(self, category, name, reason):
        self.counts[category+'_skipped'] += 1
        self.skips.append(dict(category=category,name=name,reason=reason))


def require(assets,name):
    raw=assets.get_file(name)
    if not raw:
        raise FileNotFoundError(name)
    return raw


def decode(kind, raw, palette, *, low_bridge=False):
    from parsers.shp_parser import ShpParser
    from parsers.tmp_parser import TmpParser
    from parsers.voxel import Vxl, Hva
    if kind=='SHP':
        return ShpParser(raw,palette,allow_rle_tail_pixel=low_bridge,render=False)
    if kind=='TMP':
        return TmpParser(raw)
    if kind=='VXL':
        return Vxl(raw)
    if kind=='HVA':
        motion=Hva(raw)
        for frame in range(motion.frames):
            for name in motion.names:
                motion.matrix(frame,name)
        return motion
    raise ValueError(kind)


def run(args, audit, report):
    from engine.asset_manager import AssetManager
    from engine.resource_layout import mount_install
    from engine.map_catalog import discover_maps
    from game.entities.type_registry import TypeRegistry
    from game.entities.building_factory import BuildingFactory, catalog
    from game.entities.unit_factory import UnitFactory
    from game.world.terrain import TerrainAtlas, THEATERS
    from game.world.stock_art import StockArt, sprite_candidates, map_art_palettes
    from game.world.economy import footprint
    from game.world.stock_setup import valid_starts
    from parsers.map_parser import MapData
    from parsers.pal_parser import PalParser
    from parsers.mix_parser import ra2_crc

    assets=AssetManager()
    palette=[(i,i,i,255) for i in range(256)]
    known={}
    try:
        mount_install(assets,args.assets,args.edition)
        report['archives']=[dict(name=name,entries=len(mix.files)) for name,mix in assets.named_mixes]
        suffix='md' if args.edition=='yr' else ''
        registry=TypeRegistry.load(assets,loose_dir=args.assets,
                                   rules_name='rules'+suffix+'.ini',art_name='art'+suffix+'.ini')
        report['registered_types']=len(registry.types)
        specs=catalog(registry)
        entries,warnings=discover_maps(assets,args.assets,args.edition)
        report['catalog_warnings']=warnings
        maps=[(e.reference,e.name) for e in entries]
        for path in sorted(Path(args.assets).iterdir()):
            if path.is_file() and path.suffix.casefold() in ('.map','.mpr','.yrm'):
                maps.append((str(path),path.name))
        report['maps_discovered']=len(maps)
        if not maps:
            audit.check('map_catalog','multiplayer maps',lambda: (_ for _ in ()).throw(ValueError('No maps discovered')))
        theaters=('TEMPERATE','SNOW','URBAN') if args.edition=='ra2' else tuple(THEATERS)
        atlases={}
        palettes={}
        for theater in theaters:
            ok,atlas=audit.check('theater',theater,lambda t=theater:TerrainAtlas(assets,t,strict=True,edition=args.edition,loose_dir=args.assets))
            if not ok: continue
            atlases[theater]=atlas
            ext=THEATERS[theater][1]
            for filename in atlas.names:
                known[ra2_crc(filename)]=(filename,'TMP')
            def unit_palette():
                raw=require(assets,'unit'+ext+'.pal')
                if len(raw)<768: raise ValueError('Truncated unit palette')
                return PalParser(raw).colors
            ok,pal=audit.check('palette','unit'+ext+'.pal',unit_palette)
            if ok: palettes[theater]=pal
            for name in registry.rules.section('OverlayTypes').values():
                for filename in sprite_candidates(registry,name,ext):
                    known.setdefault(ra2_crc(filename),(filename,'SHP'))
        # Direct known VXL/HVA names, including optional parts if present.
        for spec in registry.types.values():
            base=spec.image.lower().removesuffix('.vxl' if spec.voxel else '.shp')
            if spec.voxel:
                for part in ('','tur','barl') if spec.turret else ('',):
                    for ext,kind in (('.vxl','VXL'),('.hva','HVA')):
                        filename=base+part+ext
                        known.setdefault(ra2_crc(filename),(filename,kind))
            else:
                filename=base+'.shp'
                known.setdefault(ra2_crc(filename),(filename,'SHP'))
        # Map checks share the same production terrain and art loaders.
        for ref,name in maps:
            print('Validating map:',name,flush=True)
            before=len(audit.failures)
            def load_map():
                raw=assets.read_map_reference(ref) if ref.startswith('mix:') else Path(ref).read_bytes()
                return MapData(raw)
            ok,data=audit.check('map_parse',ref,load_map)
            if ok:
                atlas=atlases.get(data.theater)
                pal=palettes.get(data.theater)
                if atlas is None or pal is None:
                    audit.check('map_dependency',ref,lambda: (_ for _ in ()).throw(ValueError('Missing theater '+data.theater)))
                else:
                    for index,sub in sorted({(t.index,t.subtile) for t in data.tiles.values()}):
                        audit.check('map_TMP',f'{ref}:{index}/{sub}',lambda i=index,s=sub:atlas.cell(i,s))
                    ext=THEATERS[data.theater][1]
                    terrain_pal,ore_pal=map_art_palettes(assets,ext,atlas.palette)
                    static=StockArt(assets,registry,pal,ext,terrain_palette=terrain_pal,ore_palette=ore_pal)
                    world=SimpleNamespace(static_art=[])
                    ok_art,result=audit.check('map_overlay_scan',ref,lambda:static.attach(world,data))
                    if ok_art:
                        ore,missing=result
                        for error in missing:
                            audit.failures.append(dict(category='map_art',name=ref,error=error))
                            audit.counts['map_art_failed']+=1
                        audit.counts['map_art_objects']+=len(world.static_art)
                    units=UnitFactory(registry,assets,pal)
                    buildings=BuildingFactory(registry,assets,pal,specs,strict=True,theater=data.theater)
                    for kind,identifier in sorted({(p.kind,p.identifier) for p in data.placements}):
                        def placement_art():
                            if kind=='Structures': return buildings.create(identifier,0,0,'Neutral')
                            if kind in ('Infantry','Units'): return units.create(identifier,0,0)
                            raise NotImplementedError(kind)
                        audit.check('map_placement_art',f'{ref}:{kind}:{identifier}',placement_art)
                    audit.check('map_starts',ref,lambda: valid_starts(data) or (_ for _ in ()).throw(ValueError('No valid starts')))
                    del world,static,units,buildings
            report['maps'].append(dict(reference=ref,name=name,
                                       status='passed' if len(audit.failures)==before else 'failed',
                                       errors=len(audit.failures)-before))
            assets.cache.clear()
        if not args.maps_only:
            # Effective archive IDs only: overridden copies are not runtime assets.
            for i,(file_id,mix) in enumerate(assets.file_index.items(),1):
                filename,kind=known.get(file_id,(f'{file_id&0xffffffff:08X}',None))
                size=mix.files[file_id][1]
                if size>MAX_SCAN_BYTES:
                    audit.skip('archive_entry',filename,'entry exceeds scan size limit')
                    continue
                ok,raw=audit.check('archive_read',filename,lambda:mix.read_id(file_id))
                if not ok: continue
                detected=identify(raw)
                if not kind: kind=detected
                elif detected and detected!=kind: kind=detected
                if not kind:
                    audit.counts['archive_unclassified']+=1
                    continue
                def parse():
                    if kind=='SHP' and len(raw)>=8:
                        _,w,h,n=struct.unpack_from('<4H',raw)
                        if w*h*n>32_000_000:
                            raise ValueError('SHP validation pixel budget exceeded')
                    return decode(kind,raw,palette,low_bridge=filename.casefold().startswith('lobrdg'))
                audit.check(kind,filename,parse)
                if i%500==0: print(f'Archive entries scanned: {i}',flush=True)
            # Validate registered VXL/HVA pairing and required type artwork.
            for theater,pal in palettes.items():
                units=UnitFactory(registry,assets,pal)
                buildings=BuildingFactory(registry,assets,pal,specs,strict=True,theater=theater)
                for spec in registry.types.values():
                    if spec.category=='building':
                        audit.check('registered_building',f'{theater}:{spec.id}',
                                    lambda:buildings.create(spec.id,0,0,'Neutral'))
                    elif spec.category in ('infantry','vehicle'):
                        audit.check('registered_mobile',f'{theater}:{spec.id}',
                                    lambda:units.create(spec.id,0,0))
                    else:
                        audit.skip('registered_type',spec.id,'aircraft gameplay factory not implemented')
                    # Avoid retaining the entire retail sprite library in RAM.
                    units.sprites.clear()
                    buildings.sprites.clear();buildings.animations.clear();buildings.buildups.clear()
                assets.cache.clear()
    finally:
        assets.close()


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True)
    p.add_argument('--edition',choices=('ra2','yr'),default='ra2')
    p.add_argument('--output',default='retail-validation.json')
    p.add_argument('--maps-only',action='store_true',help='Only map dependencies; skip archive/type sweep')
    args=p.parse_args(argv)
    os.environ.setdefault('SDL_VIDEODRIVER','dummy')
    os.environ.setdefault('SDL_AUDIODRIVER','dummy')
    audit=Audit()
    report=dict(edition=args.edition,maps=[],maps_only=args.maps_only,
                scope='discovered multiplayer/loose maps; effective MIX IDs classified by known names or format signatures; no gameplay simulation')
    try:
        import pygame
        pygame.init()
        try: run(args,audit,report)
        finally: pygame.quit()
    except Exception as exc:
        audit.failures.append(dict(category='setup',name=args.assets,error=f'{type(exc).__name__}: {exc}'))
    report.update(status='failed' if audit.failures else 'completed_with_unverified_coverage',
                  counts=dict(audit.counts),failures=audit.failures,skips=audit.skips)
    out=Path(args.output)
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
    print(f'Validated {len(report["maps"])} maps; {len(audit.failures)} failures; report: {out}')
    return int(bool(audit.failures))


if __name__=='__main__':
    raise SystemExit(main())
