"""Fixed-step retail profile, including actual draw calls; not wall-clock FPS."""
import argparse
import cProfile
import json
import pstats
from pathlib import Path
from time import perf_counter
import pygame
from engine.core import EngineCore
from game.world.stock_setup import StockSetup
from game.world.stock_scenario import StockAI

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True)
    p.add_argument('--map',default='mix:multi.mix:97D325A0')
    p.add_argument('--warmup',type=int,default=240)
    p.add_argument('--frames',type=int,default=180)
    p.add_argument('--output',required=True)
    args=p.parse_args()
    if not 0<=args.warmup<=10000 or not 1<=args.frames<=10000:
        p.error('warmup 0..10000, frames 1..10000')
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    e=EngineCore(map_path=args.map,asset_dir=args.assets,stock_skirmish=True,
                 setup=StockSetup(credits=10000))
    e.ai.append(StockAI(e.game_state,e.game_world.player_owner,5))
    try:
        for _ in range(args.warmup):e.update(.1,(0,0),True)
        e.draw((0,0))
        pr=cProfile.Profile();start=perf_counter();pr.enable()
        for _ in range(args.frames):
            e.update(.1,(0,0),True);e.draw((0,0))
        pr.disable()
        report=dict(seconds=perf_counter()-start,frames=args.frames,
                    units=len(e.game_world.units),result=e.result,elapsed=e.match.elapsed)
        (out/'report.json').write_text(json.dumps(report,indent=2))
        with (out/'profile.txt').open('w') as f:
            pstats.Stats(pr,stream=f).strip_dirs().sort_stats('cumtime').print_stats(35)
        pygame.image.save(e.screen,out/'scene.png')
        print(json.dumps(report))
    finally:e.close()

if __name__=='__main__':main()
