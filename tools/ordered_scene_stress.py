"""Real RA2 assets: actual Unit.draw stress and real map ramp attitude audit.

This measures unit draw cost, not full match FPS or AI simulation.
"""
import argparse,json,os
from pathlib import Path
from statistics import median
from time import perf_counter
from collections import deque
from math import ceil,sqrt

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True);p.add_argument('--output',required=True)
    p.add_argument('--counts',nargs='+',type=int,default=[200,350,500])
    p.add_argument('--frames',type=int,default=8)
    p.add_argument('--seed',type=int,default=49)
    p.add_argument('--diverse',action='store_true',help='Use all 32 headings and independent turret headings')
    p.add_argument('--no-ramps',action='store_true')
    p.add_argument('--workers',type=int,default=4)
    p.add_argument('--mixed',action='store_true',help='Mix VXL and SHP units')
    p.add_argument('--viewport',nargs=2,type=int,help='Limit viewport, including offscreen units')
    a=p.parse_args(argv)
    if not all(1<=n<=1000 for n in a.counts) or not 2<=a.frames<=64: p.error('counts 1..1000; frames 2..64')
    os.environ.setdefault('SDL_VIDEODRIVER','dummy');os.environ.setdefault('SDL_AUDIODRIVER','dummy')
    import pygame
    from engine.rendering.native_ordered import status
    from engine.rendering.voxel_batch import VoxelBatch
    from engine.asset_manager import AssetManager
    from engine.resource_layout import mount_install
    from engine.rendering.map_lighting import MapLighting
    from game.entities.type_registry import TypeRegistry
    from game.entities.unit_factory import UnitFactory
    from game.world.map import IsometricMap
    from game.world.terrain import TerrainAtlas,THEATERS
    from game.world.stock_scenario import flat_terrain
    from parsers.pal_parser import PalParser
    from parsers.map_parser import MapData
    pygame.init();pygame.display.set_mode((1,1));assets=AssetManager()
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    report=dict(scope='Headless actual Unit.draw, real clear TMP test arena and stock ramps; not full battle FPS',stress=[],ramps=[],map_errors=[],native_backend=status())
    try:
        mount_install(assets,a.assets,'ra2')
        reg=TypeRegistry.load(assets,loose_dir=a.assets)
        atlas=TerrainAtlas(assets,'TEMPERATE',strict=True,loose_dir=a.assets)
        pal=PalParser(assets.get_file('unittem.pal')).colors
        import random
        for count in a.counts:
            rng=random.Random(a.seed)
            factory=UnitFactory(reg,assets,pal)
            side=ceil(sqrt(count));size=side*2+4
            w=IsometricMap(size,size,None);w.attach_terrain(flat_terrain(atlas,size),atlas)
            w.environment=MapLighting.from_map(None,reg.rules)
            # Large viewport includes every unit, no artificial benefit from culling.
            viewport=tuple(a.viewport) if a.viewport else (size*60+160,size*30+160)
            surface=pygame.Surface(viewport);w.offset_x=viewport[0]//2;w.offset_y=80
            background=surface.copy();w.draw_terrain(background)
            units=[]
            for i in range(count):
                uid=(('MTNK','HTNK','APOC','HTK','E1','E2') if a.mixed else ('MTNK','HTNK','APOC','HTK'))[i%(6 if a.mixed else 4)]
                u=factory.create(uid,2+2*(i%side),2+2*(i//side),'Allied' if i%2==0 else 'Soviet')
                u.hull_heading=rng.randrange(32) if a.diverse else (i%8)*4
                u.turret_heading=rng.randrange(32) if a.diverse else u.hull_heading
                units.append(u)
            units.sort(key=lambda u:sum(u.movement.cell))
            sprites=list({id(u.shp):u.shp for u in units if hasattr(u.shp,'ordered_fallbacks')}.values())
            batch=VoxelBatch(a.workers)
            def frame():
                surface.blit(background,(0,0));t=perf_counter()
                prepared=batch.prepare(units,surface,w)
                for u in units: u.draw(surface,w,prepared.get(id(u)))
                return (perf_counter()-t)*1000
            cold=frame();steady=[frame() for _ in range(a.frames)]
            turn=[]
            for k in range(a.frames):
                for u in units:
                    u.hull_heading=(u.hull_heading+1)%32
                    u.turret_heading=(u.turret_heading+2)%32
                turn.append(frame())
            row=dict(units=count,frames=a.frames,cold_ms=cold,steady_median_ms=median(steady),
                     steady_max_ms=max(steady),turn_median_ms=median(turn),turn_max_ms=max(turn),
                     draw_calls=count*(1+2*a.frames),fallbacks=sum(s.ordered_fallbacks for s in sprites),
                     indexed_hits=sum(s.ordered_scene.hits for s in sprites if s.ordered_scene),
                     indexed_misses=sum(s.ordered_scene.misses for s in sprites if s.ordered_scene),
                     indexed_bytes=sum(s.ordered_scene.bytes for s in sprites if s.ordered_scene),
                     surface_entries=sum(len(s.cache) for s in sprites),
                     part_hits=sum(getattr(s.ordered_scene,'part_hits',0) for s in sprites if s.ordered_scene),
                     part_misses=sum(getattr(s.ordered_scene,'part_misses',0) for s in sprites if s.ordered_scene),
                     part_bytes=sum(getattr(s.ordered_scene,'part_bytes',0) for s in sprites if s.ordered_scene),
                     geometry_hits=sum(getattr(s.ordered_scene,'geometry_hits',0) for s in sprites if s.ordered_scene),
                     geometry_misses=sum(getattr(s.ordered_scene,'geometry_misses',0) for s in sprites if s.ordered_scene),
                     turn_first_ms=turn[0],turn_last_ms=turn[-1],
                     turn_first_half_median_ms=median(turn[:len(turn)//2]),turn_second_half_median_ms=median(turn[len(turn)//2:]),
                     distinct_initial_poses=len({(id(u.shp),u.hull_heading,u.turret_heading) for u in units}),diverse=a.diverse,
                     mixed=a.mixed,viewport=viewport,batch=dict(batch.stats))
            report['stress'].append(row)
            pygame.image.save(surface,str(out/f'formation-{count}.png'))
        seen=set()
        for name,mix in (() if a.no_ramps else assets.named_mixes):
            if name!='multi.mix': continue
            for crc in mix.files:
                try:
                    data=MapData(mix.read_id(crc))
                    if data.theater in seen or data.theater not in ('TEMPERATE','SNOW','URBAN'): continue
                    at=TerrainAtlas(assets,data.theater,strict=True,loose_dir=a.assets)
                    w=IsometricMap(data.rows,data.cols,None);w.attach_terrain(data,at)
                    w.environment=MapLighting.from_map(data,reg.rules)
                    factory=UnitFactory(reg,assets,PalParser(assets.get_file('unit'+THEATERS[data.theater][1]+'.pal')).colors)
                    u=factory.create('MTNK',0,0,'Allied')
                    candidates=[]
                    for c in sorted(w.ramp_cells-w.terrain_blocked):
                        u.movement.cell=c;u.movement.x,u.movement.y=map(float,c)
                        g=w.vehicle_gradient(u)
                        if g!=(0,0): candidates.append((c,g))
                        if len({g for _,g in candidates})>=3: break
                    if not candidates: continue
                    seen.add(data.theater)
                    selected={}
                    for c,g in candidates: selected.setdefault(g,c)
                    for j,(g,c) in enumerate(selected.items()):
                        u.movement.cell=c;u.movement.x,u.movement.y=map(float,c);u.movement.path=deque()
                        panel=pygame.Surface((640,400));w.center_on(c,panel.get_size());w.draw_terrain(panel)
                        for heading in (0,8,16,24):
                            u.hull_heading=heading;u.turret_heading=(heading+8)%32
                            u.draw(panel,w)
                        # Clean single pose screenshot at the same actual ramp.
                        w.draw_terrain(panel);u.hull_heading=0;u.turret_heading=8;u.draw(panel,w)
                        image=u.sprite_image(w,shadow_enabled=False)
                        flat=u.shp.image(0,0,8,shadow_enabled=False)
                        report['ramps'].append(dict(theater=data.theater,map_crc=f'{crc&0xffffffff:08X}',cell=c,gradient=g,
                            height=w.unit_height(u),headings=4,changed=pygame.image.tobytes(image,'RGBA')!=pygame.image.tobytes(flat,'RGBA'),
                            opaque_pixels=pygame.mask.from_surface(image,254).count(),fallbacks=u.shp.ordered_fallbacks))
                        pygame.image.save(panel,str(out/f'ramp-{data.theater.lower()}-{j}.png'))
                    if len(seen)==3: break
                except (ValueError,FileNotFoundError,KeyError) as exc:
                    report['map_errors'].append(dict(crc=f'{crc&0xffffffff:08X}',error=str(exc)))
        report['passed']=(a.no_ramps or bool(report['ramps'])) and all(not r['fallbacks'] for r in report['stress']) and all(r['opaque_pixels'] and not r['fallbacks'] for r in report['ramps'])
        (out/'scene-stress-report.json').write_text(json.dumps(report,indent=2),encoding='utf8')
        print(json.dumps(report,indent=2))
        return 0 if report['passed'] else 1
    finally:
        assets.close();pygame.quit()

if __name__=='__main__': raise SystemExit(main())
