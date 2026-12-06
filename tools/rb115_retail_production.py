import sys,json,pygame
from pathlib import Path
from engine.core import EngineCore
from game.world.stock_setup import StockSetup
from game.world.stock_scenario import free_origins
from time import perf_counter
e=None
try:
 e=EngineCore(map_path='mix:multi.mix:97D325A0',asset_dir=sys.argv[1],stock_skirmish=True,setup=StockSetup(credits=10000))
 out=Path(sys.argv[2]);e.update(.05,(0,0),True)
 ui=e.sidebar_ui.active_scripts[0];h=e.game_state.player;w=e.game_world
 def click(button):
    assert not button.disabled
    pos=button.absolute_rect.center
    for typ in (pygame.MOUSEBUTTONDOWN,pygame.MOUSEBUTTONUP):
        pygame.event.post(pygame.event.Event(typ,button=1,pos=pos))
    e.handle_events()
 def produce(identifier):
    slot=ui.option_ids.index(identifier)
    click(ui.production_buttons[slot])
    assert any(j.spec.id==identifier for q in h.queues.values() for j in q)
 def tick(n):
    for _ in range(n):e.update(.05,(0,0),True)
 produce('NAHAND')
 tick(300)
 assert h.ready_building() and h.ready_building().id=='NAHAND'
 click(ui.control_buttons[2]);assert e.game_state.placing
 yard=next(b for b in h.buildings if b.build_spec.factory.casefold()=='buildingtype')
 cell=next(c for c in free_origins(w,(2,2),(yard.grid_x,yard.grid_y),12,e.game_state.ore) if e.game_state.valid_placement(c))
 # Real mouse click, using a cell whose screen projection round-trips.
 w.map.center_on((yard.grid_x,yard.grid_y),e.viewport_rect().size)
 cell=next(c for c in free_origins(w,(2,2),(yard.grid_x,yard.grid_y),12,e.game_state.ore)
           if e.game_state.valid_placement(c) and e.viewport_rect().collidepoint(w.map.grid_to_screen(*c))
           and w.map.screen_to_grid(*map(round,w.map.grid_to_screen(*c)))==c)
 pos=tuple(map(round,w.map.grid_to_screen(*cell)))
 before_buildings=len(h.buildings)
 for typ in (pygame.MOUSEBUTTONDOWN,pygame.MOUSEBUTTONUP):
    pygame.event.post(pygame.event.Event(typ,button=1,pos=pos))
 e.handle_events()
 assert not e.game_state.placing
 assert any(b.owner==h.name and b.build_spec.id=='NAHAND' and (b.grid_x,b.grid_y)==cell for b in w.buildings)
 tick(150)
 click(ui.tab_buttons[2])
 before=sum(u.owner==h.name and u.kind=='E2' for u in w.units)
 produce('E2');tick(200)
 after=sum(u.owner==h.name and u.kind=='E2' for u in w.units)
 assert after==before+1,(before,after)
 print('QA_CHAIN',json.dumps(dict(before=before,after=after,credits=h.credits,options=ui.option_ids,steps=650,result=e.result)))
 e.draw((0,0));pygame.image.save(e.screen,str(out/'production_chain.png'))
finally:
 if e:e.close()
 pygame.quit()
