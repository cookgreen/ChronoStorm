"""Wall-clock retail soak with full rendering and natural rematches.

A PASS means this process ran for the requested wall-clock duration.
It is not an interactive human playtest or a native-engine FPS comparison.
"""
import argparse
import json
import math
from pathlib import Path
from time import perf_counter
import pygame
from engine.core import EngineCore
from game.world.stock_setup import StockSetup
from game.world.stock_scenario import StockAI
from game.world.production import amount_due

def resident_bytes():
    try:
        line=next(s for s in Path('/proc/self/status').read_text().splitlines()
                  if s.startswith('VmRSS:'))
        return int(line.split()[1])*1024
    except (OSError,StopIteration,ValueError):
        return None

def check(engine):
    e,w=engine.game_state,engine.game_world
    for h in e.houses.values():
        if h.credits<0:raise AssertionError('Negative credits')
        for q in h.queues.values():
            for j in q:
                if j.stage is not None and j.paid!=amount_due(j.price,j.stage):
                    raise AssertionError('Inconsistent production debit')
    for u in w.units:
        if not (0<=u.cargo<=e.transport.capacity and math.isfinite(u.health)):
            raise AssertionError('Invalid actor state')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True)
    p.add_argument('--map',default='mix:multi.mix:97D325A0')
    p.add_argument('--edition',choices=('ra2','yr'),default='ra2')
    p.add_argument('--seconds',type=int,default=1800)
    p.add_argument('--fps',type=int,default=30)
    p.add_argument('--output',required=True)
    args=p.parse_args()
    if not 1<=args.seconds<=3600 or not 1<=args.fps<=60:
        p.error('seconds must be 1..3600 and fps 1..60')
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    def start():
        e=EngineCore(map_path=args.map,edition=args.edition,asset_dir=args.assets,
                     stock_skirmish=True,setup=StockSetup(credits=10000))
        e.ai.append(StockAI(e.game_state,e.game_world.player_owner,5))
        return e
    e=start()
    started=perf_counter();deadline=started+args.seconds
    clock=pygame.time.Clock();times=[];samples=[];rematches=[]
    sim=0.0;next_check=started;next_log=started
    report=dict(status='failed',requested_seconds=args.seconds,edition=args.edition,map=args.map)
    try:
        while perf_counter()<deadline:
            t=perf_counter()
            dt=clock.tick(args.fps)/1000
            before=e.match.elapsed
            e.update(dt,(0,0),True);e.draw((0,0))
            sim+=max(0,e.match.elapsed-before)
            times.append(perf_counter()-t)
            now=perf_counter()
            if now>=next_check:
                check(e);next_check=now+1
            if now>=next_log:
                row=dict(wall_seconds=round(now-started,3),simulated_seconds=round(sim,3),
                         units=len(e.game_world.units),rss_bytes=resident_bytes())
                samples.append(row);print('SOAK_SAMPLE',json.dumps(row),flush=True)
                next_log=now+5
            if e.result!='playing' and now<deadline:
                rematches.append(dict(result=e.result,simulation=e.match.elapsed))
                e.close();e=start();clock=pygame.time.Clock()
        check(e)
        elapsed=perf_counter()-started
        ordered=sorted(times)
        report.update(status='passed',wall_seconds=elapsed,simulated_seconds=sim,
                      frames=len(times),average_fps=len(times)/elapsed,
                      p95_frame_ms=1000*ordered[min(len(ordered)-1,int(.95*len(ordered)))],
                      maximum_frame_ms=1000*max(times),rematches=rematches,samples=samples)
        pygame.image.save(e.screen,out/'soak_last.png')
    except BaseException as exc:
        report.update(error=f'{type(exc).__name__}: {exc}',wall_seconds=perf_counter()-started,
                      frames=len(times),samples=samples)
        raise
    finally:
        try: e.close()
        finally:
            (out/'soak_report.json').write_text(json.dumps(report,indent=2))
            print('SOAK_RESULT',json.dumps(report),flush=True)

if __name__=='__main__':main()
