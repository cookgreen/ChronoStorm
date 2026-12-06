import json,sys,pygame
from pathlib import Path
from time import perf_counter
from engine.core import EngineCore
from game.world.stock_setup import StockSetup
from game.world.stock_scenario import StockAI
out=Path(sys.argv[2]); ref=sys.argv[3]; name=sys.argv[4]; steps=int(sys.argv[5])
e=EngineCore(map_path=ref,asset_dir=sys.argv[1],stock_skirmish=True,setup=StockSetup(credits=10000))
try:
    w=e.game_world
    e.update(.1,(0,0),True)
    # Comparison at identical state, before/after the purely visual changes.
    e.draw((0,0));pygame.image.save(e.screen,str(out/(name+'_start.png')))
    e.ai.append(StockAI(e.game_state,w.player_owner,5))
    started=perf_counter(); snapshots=[]; peak=0; radar_saved=False; render_times=[]
    for i in range(steps):
        e.update(.1,(0,0),True)
        peak=max(peak,len(w.units))
        if i%100==0 or e.result!='playing':
            t=perf_counter();e.draw((0,0));render_times.append(perf_counter()-t)
        if (i+1)%600==0 or e.result!='playing':
            row=dict(seconds=round((i+1)*.1,1),result=e.result,
                     houses=[dict(owner=h.name,credits=h.credits,buildings=len(h.buildings),units=sum(u.owner==h.name for u in w.units)) for h in e.game_state.houses.values() if h.name.casefold() not in ('neutral','special','')],ore=sum(w.ore.values()),units=len(w.units),casualties=w.casualties)
            snapshots.append(row);print('MATCH_PROGRESS',json.dumps(row),flush=True)
        if e.game_state.has_radar and not radar_saved:
            e.draw((0,0));pygame.image.save(e.screen,str(out/(name+'_radar.png')));radar_saved=True
        if e.result!='playing':break
    e.draw((0,0));pygame.image.save(e.screen,str(out/(name+'_end.png')))
    summary=dict(steps=i+1,sim_seconds=round((i+1)*.1,1),result=e.result,wall_seconds=perf_counter()-started,peak_units=peak,radar_saved=radar_saved,draw_samples=len(render_times),avg_draw_ms=1000*sum(render_times)/max(1,len(render_times)),snapshots=snapshots)
    (out/(name+'_match.json')).write_text(json.dumps(summary,indent=2))
    print('MATCH_RESULT',json.dumps({k:v for k,v in summary.items() if k!='snapshots'}))
finally:
    e.close();pygame.quit()
