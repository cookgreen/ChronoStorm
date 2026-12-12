"""RB14 real-asset compatibility audit. Requires a legal local RA2/YR install.

Run: python -m tools.map_compatibility_audit --assets D:/Games/RA2
Use --all-spawns to test both factions at every valid starting position.
No original game files are copied into the report.
"""
import argparse
import json
import os
from pathlib import Path
from time import perf_counter
import traceback

os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT','1')


def audit_entry(entry, assets, edition, root, steps=10, all_spawns=False):
    from parsers.map_parser import MapData
    from game.world.stock_setup import StockSetup, valid_starts, assign_starts
    from engine.core import EngineCore
    from game.world.pathfinding import find_path
    row=entry.as_dict()
    row['stages']={}
    row['cases']=[]
    started=perf_counter()
    phase='parse'
    try:
        data=MapData(assets.read_map_reference(entry.reference))
        row['stages']['parse']='PASS'
        phase='waypoints'
        starts=valid_starts(data)
        cap=min(entry.max_players,data.ini.get_int('Basic','MaxPlayer',8),len(starts))
        assign_starts(starts,StockSetup(),cap)
        row['valid_starts']=starts
        row['stages']['waypoints']='PASS'
        cases=[(f,s) for f in ('Allied','Soviet') for s in (sorted(starts) if all_spawns else [None])]
        for faction,spawn in cases:
            phase='initialize'
            engine=None
            case=dict(faction=faction,spawn=spawn,stages={})
            row['cases'].append(case)
            try:
                engine=EngineCore(map_path=entry.reference,edition=edition,asset_dir=root,
                                  stock_skirmish=True,setup=StockSetup(faction,spawn))
                case['stages']['initialize']='PASS'
                phase='pathfinding'
                world=engine.game_world
                m=world.map
                bridge_checks=[]
                for span in m.bridges.spans:
                    # Force the route to use the span, not an unrelated detour.
                    cells=set(span.entrances)|set(span.cells)
                    route=find_path(span.entrances[0],span.entrances[1],m.cols,m.rows,
                                    m._bridge_ground_blocked,diagonal=False,
                                    can_step=lambda a,b:a in cells and b in cells and m.bridges.allows(a,b))
                    bridge_checks.append(dict(kind=span.kind,entrances=span.entrances,reachable=route is not None))
                    if route is None: raise ValueError('Validated bridge span has no path')
                case['bridges']=bridge_checks
                case['unresolved_bridge_cells']=len(m.bridges.unresolved)
                case['unresolved_bridge_coordinates']=sorted(m.bridges.unresolved)
                # Validate each starting unit's terrain component; no assumption that
                # all bases must be joined by land (island maps can be legitimate).
                for u in world.units:
                    if u.owner==world.player_owner:
                        labels=m.static_regions(u)
                        if labels is not None and u.movement.cell not in labels:
                            raise ValueError('Starting unit outside passable component: '+str(u.movement.cell))
                case['stages']['pathfinding']='PASS'
                phase='render'
                engine.draw((0,0))
                case['stages']['render']='PASS'
                phase='simulation'
                for _ in range(steps):
                    world.update((0,0),True,0.05)
                    engine.game_state.update(0.05)
                    for ai in engine.ai: ai.update(0.05)
                case['stages']['simulation']='PASS'
                case['result']='PASS'
            except Exception as exc:
                case['stages'][phase]='FAIL'
                case['result']='FAIL'
                case['error']=str(exc)
                case['notes']=getattr(exc,'__notes__',[])
                case['traceback']=traceback.format_exc()
            finally:
                if engine is not None: engine.close()
        row['result']='PASS' if all(c['result']=='PASS' for c in row['cases']) else 'FAIL'
    except Exception as exc:
        row['stages'][phase]='FAIL'
        row['result']='FAIL'
        row['error']=str(exc)
        row['traceback']=traceback.format_exc()
    row['seconds']=round(perf_counter()-started,3)
    return row


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True)
    p.add_argument('--edition',choices=('ra2','yr'),default='ra2')
    p.add_argument('--output',default='logs/map-compatibility.json')
    p.add_argument('--reference',action='append',help='Exact mix reference or CRC; repeatable')
    p.add_argument('--steps',type=int,default=10)
    p.add_argument('--all-spawns',action='store_true')
    args=p.parse_args(argv)
    if not 1<=args.steps<=2000: p.error('--steps must be 1..2000')
    from engine.asset_manager import AssetManager
    from engine.resource_layout import mount_install
    from engine.map_catalog import discover_maps
    assets=AssetManager()
    out=Path(args.output)
    out.parent.mkdir(parents=True,exist_ok=True)
    report=dict(edition=args.edition,steps=args.steps,all_spawns=args.all_spawns,maps=[])
    def save():
        rows=report['maps']
        report['summary']={k:sum(r['result']==k for r in rows) for k in ('PASS','FAIL')}
        out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    try:
        mount_install(assets,args.assets,args.edition)
        entries,warnings=discover_maps(assets,args.assets,args.edition)
        report['catalog_warnings']=warnings
        if args.reference:
            ids={x.casefold() for x in args.reference}
            entries=[m for m in entries if m.reference.casefold() in ids or m.reference.rsplit(':',1)[-1].casefold() in ids]
        report['selected_maps']=len(entries)
        for entry in entries:
            row=audit_entry(entry,assets,args.edition,args.assets,args.steps,args.all_spawns)
            report['maps'].append(row)
            save()
            print(f"{row['result']} {entry.reference} {entry.name}",flush=True)
        save()
        return int(not entries or any(r['result']=='FAIL' for r in report['maps']))
    finally: assets.close()


if __name__=='__main__': raise SystemExit(main())
