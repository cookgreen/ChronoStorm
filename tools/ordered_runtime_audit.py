"""Actual installed MIX resource audit of the game VoxelSprite ordered path."""
import argparse,os,json
from pathlib import Path
from time import perf_counter
from statistics import median
import pygame
from engine.asset_manager import AssetManager
from engine.resource_layout import mount_install
from engine.rendering.native_remap import apply,parse_hsv
from engine.rendering.map_lighting import MapLighting
from game.entities.type_registry import TypeRegistry
from game.entities.unit_factory import UnitFactory
from game.entities.voxel_sprite import sprite_from_voxel
from parsers.pal_parser import PalParser
from parsers.vpl import Vpl

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True);p.add_argument('--output',required=True)
    p.add_argument('--edition',choices=('ra2','yr'),default='ra2')
    p.add_argument('--headings',nargs='+',type=int,default=[0,8,16,24])
    p.add_argument('--units',nargs='+')
    a=p.parse_args(argv)
    if not a.headings or any(not 0<=h<32 for h in a.headings) or len(set(a.headings))!=len(a.headings):p.error('Unique headings 0..31 required')
    os.environ.setdefault('SDL_VIDEODRIVER','dummy');os.environ.setdefault('SDL_AUDIODRIVER','dummy')
    pygame.init();pygame.display.set_mode((1,1))
    assets=AssetManager();out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    results=[];errors=[];times=[];hits=[];start=perf_counter()
    try:
        mount_install(assets,a.assets,a.edition)
        reg=TypeRegistry.load(assets,loose_dir=a.assets,rules_name='rulesmd.ini' if a.edition=='yr' else 'rules.ini',art_name='artmd.ini' if a.edition=='yr' else 'art.ini')
        pal=PalParser(assets.get_file('unittem.pal')).colors
        vpl=Vpl(assets.get_file('voxels.vpl'))
        # Use the same settings as gameplay; do not silently force the new renderer.
        factory=UnitFactory(reg,assets,pal)
        light=factory.lighting
        if light.raster!='ordered' or not light.native_remap:
            raise ValueError('Default ordered/native-remap configuration not active')
        hsv=parse_hsv(reg.rules.get_string('Colors','DarkBlue','153,214,212'))
        extra=tuple(reg.rules.get_float('AudioVisual',k,0.) for k in ('ExtraUnitLight','ExtraInfantryLight','ExtraAircraftLight'))
        environment=MapLighting(ambient=.8,level=.05,tint=(1.,.9,1.),unit_lights=extra)
        units=[reg.get(x) for x in a.units] if a.units else [s for s in reg.types.values() if s.voxel and s.category in ('vehicle','aircraft')]
        for spec in units:
            try:
                if spec.category=='vehicle': sprite=factory.create(spec.id,0,0,'Allied').shp
                else:
                    k=spec.image.lower().removesuffix('.vxl')
                    sprite=sprite_from_voxel(assets.get_file(k+'.vxl'),assets.get_file(k+'.hva'),apply(pal,hsv),vpl=vpl,lighting=light,shadow_index=spec.shadow_index)
                poses=[(0,h,h,0) for h in a.headings]
                if any(role!='body' for role,*_ in sprite.parts):
                    poses.extend((0,h,(h+8)%32,1) for h in a.headings)
                if sprite.frame_count>1: poses.append((1,a.headings[0],a.headings[0],0))
                row=dict(unit=spec.id,category=spec.category,poses=0,empty=0,clipped=0,changed_geometry_on_relight=0,draw_ms=[])
                for frame,h,t,e in dict.fromkeys(poses):
                    t0=perf_counter();im=sprite.image(frame,h,t,e);ms=(perf_counter()-t0)*1000
                    t0=perf_counter();repeat=sprite.image(frame,h,t,e);hits.append((perf_counter()-t0)*1000)
                    if repeat is not im:raise ValueError('Surface cache miss on repeated pose')
                    body=sprite.image(frame,h,t,e,shadow_enabled=False)
                    relit=sprite.image(frame,h,t,e,factors=environment.sample(0,0,2,spec.category),shadow_enabled=False)
                    if pygame.mask.from_surface(body).overlap_area(pygame.mask.from_surface(relit),(0,0))!=pygame.mask.from_surface(body).count() or pygame.mask.from_surface(body).count()!=pygame.mask.from_surface(relit).count():
                        row['changed_geometry_on_relight']+=1
                    rect=body.get_bounding_rect(min_alpha=128);full=im.get_bounding_rect(min_alpha=1)
                    row['empty']+=not bool(rect.width)
                    row['clipped']+=not body.get_rect().inflate(-2,-2).contains(full)
                    row['poses']+=1;row['draw_ms'].append(ms);times.append(ms)
                    if spec.id.upper() in ('MTNK','HTNK','APOC','HTK') and h==a.headings[0] and h==t and frame==0:
                        pygame.image.save(im,str(out/(spec.id+'_ordered.png')))
                row.update(fallbacks=sprite.ordered_fallbacks,last_error=sprite.ordered_last_error,
                           indexed_hits=sprite.ordered_scene.hits if sprite.ordered_scene else 0,
                           indexed_misses=sprite.ordered_scene.misses if sprite.ordered_scene else 0)
                results.append(row)
            except (ValueError,TypeError,KeyError,AttributeError,FileNotFoundError) as exc:
                errors.append(dict(unit=spec.id,error=str(exc)))
            finally: factory.sprites.clear()
        summary={k:sum(r[k] for r in results) for k in ('poses','empty','clipped','changed_geometry_on_relight','fallbacks','indexed_hits','indexed_misses')}
        passed=bool(results) and not errors and not any(summary[k] for k in ('empty','clipped','changed_geometry_on_relight','fallbacks'))
        report=dict(scope='Actual game sprite pipeline with installed assets, headless; not full battle or aircraft gameplay',edition=a.edition,
                    raster=light.raster,native_remap=light.native_remap,units=len(results),summary=summary,errors=errors,median_initial_request_ms=median(times) if times else None,
                    median_repeat_ms=median(hits) if hits else None,seconds=perf_counter()-start,passed=passed,rows=results)
        (out/'ordered-runtime-report.json').write_text(json.dumps(report,indent=2),encoding='utf8')
        print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
        return 0 if passed else 1
    finally:
        assets.close();pygame.quit()
if __name__=='__main__':raise SystemExit(main())
