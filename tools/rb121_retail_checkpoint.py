"""Headless retail save/reload/continuation acceptance, using user-supplied MIX."""
import argparse
import json
from pathlib import Path
import pygame
from engine.core import EngineCore
from game.world.stock_setup import StockSetup
from game.world.retail_checkpoint import snapshot,load,restore

def canonical(data):
    return json.loads(json.dumps(data,allow_nan=False))

def simulation(data):
    # UI messages and animation caches are not gameplay state.
    result=canonical(data)
    result.pop('message',None)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True)
    p.add_argument('--output',required=True)
    args=p.parse_args()
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    checkpoint=out/'retail_save.json'
    def start():
        return EngineCore(map_path='mix:multi.mix:97D325A0',asset_dir=args.assets,
                          stock_skirmish=True,setup=StockSetup(credits=10000))
    def step(engine,n):
        for _ in range(n):
            engine.update(.05,(0,0),True)
    e=start()
    try:
        assert e.game_state.enqueue('NAHAND')
        step(e,20)
        j=e.game_state.player.queues['building'][0]
        assert 0<j.stage<54 and j.paid>0
        e.stock_save_path=str(checkpoint)
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_F5,mod=0))
        e.handle_events()
        assert checkpoint.exists()
        saved=load(checkpoint)
        assert simulation(snapshot(e))==simulation(saved)
        # Continue the original without reload.
        step(e,120)
        expected=simulation(snapshot(e))
    finally:
        e.close()
    fresh=start()
    try:
        restore(fresh,saved)
        actual=simulation(snapshot(fresh))
        assert actual==simulation(saved), sorted(k for k in actual if actual[k]!=simulation(saved)[k])
        step(fresh,120)
        actual=simulation(snapshot(fresh))
        assert actual==expected, sorted(k for k in actual if actual[k]!=expected[k])
        fresh.draw((0,0))
        pygame.image.save(fresh.screen,out/'restored.png')
        report=dict(map='97D325A0',saved_stage=saved['houses']['soviet']['queues']['building'][0]['stage'],
                    saved_paid=saved['houses']['soviet']['queues']['building'][0]['paid'],
                    initial_credits=saved['houses']['soviet']['credits'],
                    elapsed=saved['match']['elapsed'],continued_steps=120,
                    exact_gameplay_snapshot_match=True,unit_count=len(actual['units']),
                    building_count=len(actual['buildings']))
        (out/'retail_checkpoint_report.json').write_text(json.dumps(report,indent=2))
        print('RB121_CHECK',json.dumps(report))
    finally:
        fresh.close()

if __name__=='__main__':main()
