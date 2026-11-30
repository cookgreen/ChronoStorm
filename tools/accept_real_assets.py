"""Strict local acceptance harness: no synthetic art, no asset redistribution.

Run with a legally owned installation and a loose stock MAP/MPR/YRM.
This is a controlled battlefield rendering/movement probe, not a complete
mission or stock skirmish compatibility claim.
"""
import argparse
import json
import os
from pathlib import Path
from time import perf_counter


def require(assets, name):
    data = assets.get_file(name)
    if not data:
        raise FileNotFoundError(name)
    return data


def run(args, report):
    from engine.resource_layout import archive_paths
    report['archives'] = [p.name for p in archive_paths(args.assets,args.edition)]
    if not Path(args.map).is_file():
        raise FileNotFoundError(args.map)
    if not args.interactive:
        os.environ.setdefault('SDL_VIDEODRIVER','dummy')
        os.environ.setdefault('SDL_AUDIODRIVER','dummy')
    import pygame
    from engine.asset_manager import AssetManager
    from engine.resource_layout import mount_install
    from game.entities.type_registry import TypeRegistry
    from game.entities.building_factory import BuildingFactory, catalog
    from game.entities.unit_factory import UnitFactory
    from game.world.terrain import TerrainAtlas, THEATERS
    from game.world.world import World
    from game.world.economy import footprint
    from game.world.combat import WeaponRegistry
    from game.world.pathfinding import find_path
    from parsers.map_parser import MapData
    from parsers.pal_parser import PalParser
    from parsers.shp_parser import ShpParser
    from parsers.ini_parser import IniParser
    from parsers.overlay_types import overlay_ids, overlay_identifier

    pygame.init()
    surface = pygame.display.set_mode((1280,800))
    assets = AssetManager()
    mount_install(assets,args.assets,args.edition)
    rules = 'rulesmd.ini' if args.edition=='yr' else 'rules.ini'
    art = 'artmd.ini' if args.edition=='yr' else 'art.ini'
    # Do not accidentally read overrides from the engine's normal assets/ini.
    registry = TypeRegistry.load(assets,loose_dir=args.assets,rules_name=rules,art_name=art)
    art_ini = IniParser.load(art,assets,args.assets)
    data = MapData.from_file(args.map)
    report.update(map_name=data.name,theater=data.theater,terrain_cells=len(data.tiles),
                  registered_types=len(registry.types))
    atlas = TerrainAtlas(assets,data.theater,strict=True,edition=args.edition,loose_dir=args.assets)
    world = World(data.rows,data.cols,None)
    world.map.attach_terrain(data,atlas)
    ext = THEATERS[data.theater][1]
    palette_data = require(assets,'unit'+ext+'.pal')
    if len(palette_data)<768:
        raise ValueError('Truncated unit palette')
    palette = PalParser(palette_data).colors
    unit_factory = UnitFactory(registry,assets,palette)
    building_factory = BuildingFactory(registry,assets,palette,catalog(registry),strict=True,theater=data.theater)
    weapons = WeaponRegistry(registry.rules,registry.types.values())
    objects = []
    cache = {}
    report['art'] = []
    report['unsupported'] = []

    def static_art(identifier, overlay=False):
        key=(identifier.casefold(),overlay)
        if key not in cache:
            a=art_ini.section(identifier)
            image=a.get('image') or identifier
            image=image.lower().removesuffix('.shp')
            names=[image+'.shp',image+'.'+ext]
            if a.get('theater','no').casefold()=='yes':
                names.reverse()
            if a.get('newtheater','no').casefold()=='yes' and len(image)>2:
                letter={'TEMPERATE':'t','SNOW':'a','URBAN':'u','NEWURBAN':'n','DESERT':'d','LUNAR':'l'}[data.theater]
                names.insert(0,image[0]+letter+image[2:]+'.shp')
                names.insert(1,image[0]+'g'+image[2:]+'.shp')
            for filename in names:
                raw=assets.get_file(filename)
                if raw:
                    sprite=ShpParser(raw,palette)
                    if sprite.frames:
                        cache[key]=(filename,sprite.frames)
                        break
            else:
                raise FileNotFoundError(' / '.join(names))
        return cache[key]

    def add_static(raw_cell,identifier,frame=0,overlay=False):
        filename,frames=static_art(identifier,overlay)
        if not 0<=frame<len(frames):
            raise ValueError(f'{filename}: missing frame {frame}')
        cell=data.normalize(*raw_cell)
        objects.append((cell,frames[frame],identifier,overlay))

    overlay_types=overlay_ids(registry.rules)
    for cell,index in data.overlays.items():
        if index==255:
            continue
        identifier=overlay_identifier(overlay_types,index)
        if not identifier:
            report['unsupported'].append(f'Overlay index {index} at {cell}')
            continue
        try:
            add_static(cell,identifier,data.overlay_frames.get(cell,0),True)
        except (ValueError,FileNotFoundError,IndexError) as exc:
            report['unsupported'].append(f'{identifier} at {cell}: {exc}')
    for cell,identifier in data.terrain_objects.items():
        if cell in data.tiles:
            try: add_static(cell,identifier)
            except (ValueError,FileNotFoundError,IndexError) as exc:
                report['unsupported'].append(f'{identifier} at {cell}: {exc}')

    # Preserve stock placements and their ownership; never silently substitute.
    for p in sorted(data.placements,key=lambda p:p.kind!='Structures'):
        if (p.x,p.y) not in data.tiles:
            report['unsupported'].append(f'{p.identifier}: placement outside explicit terrain')
            continue
        x,y=data.normalize(p.x,p.y)
        try:
            if p.kind=='Structures':
                actor=building_factory.create(p.identifier,x,y,p.owner)
                if not all(world.map.contains(c) for c in footprint((x,y),actor.build_spec.foundation)):
                    raise ValueError('Structure footprint outside map')
                world.add_building(actor)
            elif p.kind in ('Infantry','Units'):
                actor=unit_factory.create(p.identifier,x,y)
                actor.owner=p.owner
                world.add_unit(actor)
            else:
                raise NotImplementedError(p.kind)
            actor.health=max(0,min(actor.max_health,actor.max_health*p.health//256))
        except (ValueError,FileNotFoundError,KeyError,NotImplementedError,IndexError) as exc:
            report['unsupported'].append(f'{p.identifier}: {exc}')
    if report['unsupported']:
        raise ValueError(f"{len(report['unsupported'])} unsupported map objects; see report")

    # Controlled probe on actual stock terrain using real registered types.
    # It is explicitly a test scene, not the original map's starting roster.
    start=next((data.normalize(*c) for _,c in sorted(data.waypoints.items()) if c in data.tiles),
               world.map.draw_order[len(world.map.draw_order)//2])
    def free_cells():
        blocked=world.blocked_cells()|{u.movement.cell for u in world.units}|{c for c,_,_,_ in objects}
        return sorted((c for c in world.map.tiles if c not in blocked),
                      key=lambda c:(abs(c[0]-start[0])+abs(c[1]-start[1]),c))
    for identifier in args.buildings:
        spec=building_factory.specs[identifier.casefold()]
        cells=set(free_cells())
        origin=next((c for c in free_cells() if footprint(c,spec.foundation)<=cells
                     and len({world.map.height_at(*q) for q in footprint(c,spec.foundation)})==1),None)
        if origin is None: raise ValueError('No free building footprint '+identifier)
        b=building_factory.create(identifier,*origin,'Probe')
        world.add_building(b)
        report['art'].append(dict(type=identifier,format='SHP',frames=len(b.shp.frames)))
    probes=[]
    for identifier in args.units:
        cells=free_cells()
        if not cells: raise ValueError('No free unit cell '+identifier)
        u=unit_factory.create(identifier,*cells[0])
        if not all(frame.get_bounding_rect().width for frame in u.shp.frames[:8]):
            raise ValueError('Empty first eight frames: '+identifier)
        u.owner='Probe'
        for weapon in (u.unit_type.primary,u.unit_type.secondary):
            w=weapons.get(weapon)
            if w and w not in u.weapons: u.weapons.append(w)
        world.add_unit(u);probes.append(u)
        report['art'].append(dict(type=identifier,format='VXL/HVA' if u.unit_type.voxel else 'SHP',frames=len(u.shp.frames)))
    # Neutralize combat only for this rendering/movement probe. No fake damage.
    for u in world.units: u.weapons=[]
    world.map.terrain_blocked.update(c for c,_,_,overlay in objects if not overlay)
    world.player_owner='Probe'
    world.map.center_on(start,surface.get_size())

    def draw():
        surface.fill((0,0,0))
        world.map.draw_terrain(surface)
        entries=[(sum(c),0,c,frame) for c,frame,_,_ in objects]
        entries.extend((e.grid_x+e.grid_y,1,e,None) for e in world.buildings+world.units if e.health>0)
        for _,kind,obj,frame in sorted(entries,key=lambda e:(e[0],e[1])):
            if kind:
                obj.draw(surface,world.map)
            else:
                sx,sy=world.map.grid_to_screen(*obj)
                surface.blit(frame,frame.get_rect(midbottom=(sx,sy+15)))
        pygame.display.flip()

    draw()
    report['static_objects']=len(objects)
    report['placed_units']=len(world.units)
    report['placed_buildings']=len(world.buildings)
    report['movement']=[]
    if not probes: raise ValueError('At least one probe unit is required')
    for u in probes:
        start_cell=u.movement.cell
        blocked=world.blocked_cells()|world.occupied_by_others(u)|{c for c,_,_,o in objects if not o}
        candidates=sorted((c for c in free_cells() if 2<=abs(c[0]-start_cell[0])+abs(c[1]-start_cell[1])<=5),
                          key=lambda c:(abs(c[0]-start_cell[0])+abs(c[1]-start_cell[1]),c))
        goal=next((c for c in candidates if find_path(start_cell,c,world.map.cols,world.map.rows,blocked)),None)
        if goal is None or not u.move_to(goal,world.map,blocked):
            raise ValueError('No reachable probe destination '+u.unit_type.id)
        t0=perf_counter()
        for steps in range(1,1201):
            world.update((0,0),True,.05)
            if steps%20==0: draw()
            if u.movement.cell==goal and not u.movement.path: break
        if u.movement.cell!=goal or u.movement.path:
            raise RuntimeError('Movement did not finish: '+u.unit_type.id)
        report['movement'].append(dict(type=u.unit_type.id,start=start_cell,goal=goal,steps=steps,wall_seconds=round(perf_counter()-t0,4)))
    draw()
    output=Path(args.output)
    output.mkdir(parents=True,exist_ok=True)
    pygame.image.save(surface,str(output/'stock-probe.png'))
    report['screenshot']='stock-probe.png'
    report['status']='probe_passed'
    if args.interactive:
        clock=pygame.time.Clock()
        running=True
        while running:
            dt=clock.tick(60)/1000
            for event in pygame.event.get():
                if event.type==pygame.QUIT or (event.type==pygame.KEYDOWN and event.key==pygame.K_ESCAPE): running=False
                elif event.type==pygame.MOUSEBUTTONDOWN:
                    if event.button==1: world.select_at(event.pos)
                    elif event.button==3: world.move_selected(event.pos)
            keys=pygame.key.get_pressed()
            world.map.pan((keys[pygame.K_LEFT]-keys[pygame.K_RIGHT])*500*dt,
                          (keys[pygame.K_UP]-keys[pygame.K_DOWN])*500*dt,surface.get_size())
            world.update((0,0),True,min(.1,dt))
            draw()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True)
    p.add_argument('--edition',choices=('ra2','yr'),default='ra2')
    p.add_argument('--map',required=True)
    p.add_argument('--units',nargs='+',default=['E1','E2','MTNK','HTNK','HARV'])
    p.add_argument('--buildings',nargs='*',default=['GACNST','NAPOWR','NAHAND','NAREFN'])
    p.add_argument('--output',default='acceptance-output')
    p.add_argument('--interactive',action='store_true')
    args=p.parse_args()
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    # Remove stale screenshot so failure cannot look like current success.
    (out/'stock-probe.png').unlink(missing_ok=True)
    report=dict(status='failed',edition=args.edition,scope='stock map and asset rendering/movement probe; no full match')
    try:
        run(args,report)
    except Exception as exc:
        report['status']='failed'
        (out/'stock-probe.png').unlink(missing_ok=True)
        report.pop('screenshot',None)
        report['error']=f'{type(exc).__name__}: {exc}'
    finally:
        import sys
        if 'pygame' in sys.modules:
            sys.modules['pygame'].quit()
        (out/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
        print(json.dumps(report,indent=2,ensure_ascii=False))
    return 0 if report['status']=='probe_passed' else 1

if __name__=='__main__':
    raise SystemExit(main())
