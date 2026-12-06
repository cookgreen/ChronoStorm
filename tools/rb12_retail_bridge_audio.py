"""Validate real RA2 bridge geometry and mixer event loading."""
import argparse
import json
from pathlib import Path
import pygame
from engine.core import EngineCore
from game.world.stock_setup import StockSetup
from game.entities.mobile_art import finite_dt
from game.world.pathfinding import find_path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True)
    p.add_argument('--output',required=True)
    args=p.parse_args()
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    e=EngineCore(map_path='mix:multi.mix:97D325A0',asset_dir=args.assets,
                 stock_skirmish=True,setup=StockSetup(credits=10000))
    try:
        w=e.game_world;m=w.map
        spans=m.bridges.spans
        if not spans: raise AssertionError('No validated decks in reference map')
        checks=[]
        for span in spans:
            start,end=span.entrances
            route=set(span.cells)|{start,end}
            blocked={(x,y) for x in range(m.cols) for y in range(m.rows)}-route
            u=e.create_produced_unit('E2',*start)
            # Isolate this unit's movement so existing AI does not affect route.
            if not u.move_to(end,m,blocked): raise AssertionError('Deck route refused')
            path=list(u.movement.path)
            assert path==list(span.cells)+[end]
            for i in range(600):
                u.update(.05,m,lambda a,b:m.step_allowed(u,a,b))
                if not u.movement.path:break
            assert u.movement.cell==end and not u.movement.path
            c=span.cells[len(span.cells)//2]
            a,b=m.deck_screen(c);x,y=m.grid_to_screen(*c)
            assert abs((y-b)-15*(span.height-m.height_at(*c)))<1e-6
            assert m.screen_to_grid(a,b)==c
            checks.append(dict(kind=span.kind,cells=span.cells,entrances=span.entrances,
                deck_height=span.height,arrived=True,steps=i+1))
        voices={event:e.audio.play(event) for event in ('ConscriptSelect','ConscriptMove')}
        assert all(voices.values()),voices
        report=dict(spans=checks,unresolved_cells=sorted(m.bridges.unresolved),
                    audio_entries=sum(len(b.entries) for b in e.audio.bags),voices=voices)
        (out/'bridge_audio.json').write_text(json.dumps(report,indent=2))
        print('RB12_CHECK',json.dumps(report),flush=True)
    finally:
        e.close();pygame.quit()

if __name__=='__main__':main()
