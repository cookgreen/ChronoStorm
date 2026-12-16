"""Private local-asset RGBA comparison between OpenCRS reference and C backend.
Reports hashes and timings only; never writes or distributes original resources.
"""
import argparse, hashlib, json, os
from pathlib import Path
from statistics import median
from time import perf_counter
from contextlib import contextmanager

@contextmanager
def use_native(enabled):
    name='OPENCRS_ORDERED_NATIVE';old=os.environ.get(name)
    os.environ[name]='1' if enabled else '0'
    try: yield
    finally:
        if old is None:os.environ.pop(name,None)
        else:os.environ[name]=old

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True)
    p.add_argument('--output',required=True)
    p.add_argument('--headings',nargs='+',type=int,default=[0,8,16,24])
    a=p.parse_args(argv)
    if not a.headings or any(not 0<=h<32 for h in a.headings) or len(set(a.headings))!=len(a.headings):
        p.error('Unique headings 0..31 required')
    os.environ.setdefault('SDL_VIDEODRIVER','dummy');os.environ.setdefault('SDL_AUDIODRIVER','dummy')
    import pygame
    from engine.rendering.native_ordered import backend
    from engine.asset_manager import AssetManager
    from engine.resource_layout import mount_install
    from engine.rendering.native_remap import apply,parse_hsv
    from engine.rendering.map_lighting import MapLighting
    from game.entities.type_registry import TypeRegistry
    from game.entities.unit_factory import UnitFactory
    from game.entities.voxel_sprite import sprite_from_voxel
    from parsers.pal_parser import PalParser
    from parsers.vpl import Vpl
    with use_native(True):
        if backend() is None: raise RuntimeError('Native backend required')
    pygame.init();pygame.display.set_mode((1,1))
    assets=AssetManager();rows=[];errors=[];timings={False:[],True:[]}
    try:
        mount_install(assets,a.assets,'ra2')
        reg=TypeRegistry.load(assets,loose_dir=a.assets)
        pal=PalParser(assets.get_file('unittem.pal')).colors
        vpl=Vpl(assets.get_file('voxels.vpl'));factory=UnitFactory(reg,assets,pal)
        light=factory.lighting
        if light.raster!='ordered':raise ValueError('Ordered renderer not selected')
        hsv=parse_hsv(reg.rules.get_string('Colors','DarkBlue','153,214,212'))
        extra=tuple(reg.rules.get_float('AudioVisual',k,0.) for k in ('ExtraUnitLight','ExtraInfantryLight','ExtraAircraftLight'))
        environment=MapLighting(ambient=.8,level=.05,tint=(1.,.9,1.),unit_lights=extra)
        for spec in [s for s in reg.types.values() if s.voxel and s.category in ('vehicle','aircraft')]:
            try:
                if spec.category=='vehicle':sprite=factory.create(spec.id,0,0,'Allied').shp
                else:
                    k=spec.image.lower().removesuffix('.vxl')
                    sprite=sprite_from_voxel(assets.get_file(k+'.vxl'),assets.get_file(k+'.hva'),apply(pal,hsv),
                                            vpl=vpl,lighting=light,shadow_index=spec.shadow_index)
                poses=[(0,h,h,0) for h in a.headings]
                if any(role!='body' for role,*_ in sprite.parts):
                    poses.extend((0,h,(h+8)%32,1) for h in a.headings)
                if sprite.frame_count>1:poses.append((1,a.headings[0],a.headings[0],0))
                poses=list(dict.fromkeys(poses))
                variants=[{},dict(shadow_enabled=False),
                          dict(shadow_enabled=False,factors=environment.sample(0,0,2,spec.category))]
                hashes={};fallbacks={}
                # Fresh per-sprite and indexed caches for each backend.
                for native in (False,True):
                    sprite.cache.clear();sprite.ordered_scene=None;sprite.ordered_fallbacks=0
                    with use_native(native):
                        out=[]
                        for pose in poses:
                            for i,kw in enumerate(variants):
                                start=perf_counter();im=sprite.image(*pose,**kw);elapsed=(perf_counter()-start)*1000
                                if i==0:timings[native].append(elapsed)
                                out.append(hashlib.sha256(pygame.image.tobytes(im,'RGBA')).hexdigest())
                        hashes[native]=out;fallbacks[native]=sprite.ordered_fallbacks
                matches=sum(a==b for a,b in zip(hashes[False],hashes[True]))
                rows.append(dict(unit=spec.id,poses=len(poses),samples=len(hashes[False]),matches=matches,
                                 reference_fallbacks=fallbacks[False],native_fallbacks=fallbacks[True],
                                 reference_sha256=hashlib.sha256(''.join(hashes[False]).encode()).hexdigest(),
                                 native_sha256=hashlib.sha256(''.join(hashes[True]).encode()).hexdigest()))
            except (ValueError,TypeError,KeyError,AttributeError,FileNotFoundError) as exc:
                errors.append(dict(unit=spec.id,error=str(exc)))
            finally:factory.sprites.clear()
    finally:assets.close();pygame.quit()
    summary={k:sum(r[k] for r in rows) for k in ('poses','samples','matches','reference_fallbacks','native_fallbacks')}
    reference=median(timings[False]) if timings[False] else None
    native=median(timings[True]) if timings[True] else None
    report=dict(scope='Local asset full RGBA, Python reference vs native same environment; not original engine parity or full match FPS',
                units=len(rows),summary=summary,reference_cold_median_ms=reference,native_cold_median_ms=native,
                speedup=reference/native if native else None,errors=errors,rows=rows,
                passed=bool(rows) and not errors and summary['samples']==summary['matches'] and not summary['reference_fallbacks'] and not summary['native_fallbacks'])
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
    return 0 if report['passed'] else 1

if __name__=='__main__':raise SystemExit(main())
