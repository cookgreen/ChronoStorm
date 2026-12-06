"""Retail bridge/layer and checkpoint acceptance. Requires user-supplied RA2 MIX."""
import argparse
import json
from pathlib import Path
import pygame
from engine.core import EngineCore
from game.world.stock_setup import StockSetup
from game.world.retail_checkpoint import snapshot,restore,load,save_engine

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    def start():
        return EngineCore(map_path='mix:multi.mix:97D325A0',asset_dir=args.assets,
                          stock_skirmish=True,setup=StockSetup(credits=10000))
    def draw(e,name):
        w=e.game_world
        old=w.visibility;w.visibility=None
        e.game_state.sync();e.sidebar_ui.update(0,e.game_state)
        try:
            e.draw((0,0))
            pygame.image.save(e.screen,out/name)
        finally:
            w.visibility=old
    def advance(w,actors,targets):
        for step in range(600):
            w.update((0,0),True,.05)
            if all(a.movement.cell==target and not a.movement.path for a,target in zip(actors,targets)):
                return step+1
        raise AssertionError('Did not reach layered destinations')
    e=start()
    try:
        w=e.game_world;m=w.map
        upper=e.create_produced_unit('HTNK',*m.bridges.spans[0].entrances[0])
        lower=e.create_produced_unit('E2',*m.bridges.spans[0].entrances[0])
        lower.movement.bridge_mode='ground'
        occupied=set().union(*(w.occupied_keys(u) for u in w.units))
        blocked_upper=w.blocked_cells(upper)
        blocked_lower=w.blocked_cells(lower)
        candidate=None
        for span in m.bridges.spans:
            for i,c in enumerate(span.cells[1:-1],1):
                dx,dy=span.cells[i][0]-span.cells[i-1][0],span.cells[i][1]-span.cells[i-1][1]
                a=(c[0]-dy,c[1]+dx);b=(c[0]+dy,c[1]-dx)
                prev=span.cells[i-1];nxt=span.cells[i+1]
                if (all(m.contains(q) and q not in blocked_lower for q in (a,c,b))
                    and all(m.step_allowed(lower,q,r) for q,r in ((a,c),(c,b)))
                    and all(q not in blocked_upper for q in (prev,c,nxt))
                    and all((*q,level) not in occupied for q,level in ((a,0),(b,0),(c,0),(c,1),(prev,1),(nxt,1)))):
                    candidate=span,c,a,b,prev,nxt;break
            if candidate:break
        assert candidate,'No eligible retail lower crossing'
        span,c,a,b,prev,nxt=candidate
        for u,cell in ((upper,prev),(lower,a)):
            u.movement.cell=cell;u.movement.x,u.movement.y=map(float,cell)
            u.owner=w.player_owner
            w.add_unit(u)
        assert upper.move_to(c,m,w.blocked_cells(upper)|w.occupied_by_others(upper))
        assert lower.move_to(c,m,w.blocked_cells(lower)|w.occupied_by_others(lower))
        steps=advance(w,(upper,lower),(c,c))
        assert w.occupied_keys(upper)=={(*c,1)}
        assert w.occupied_keys(lower)=={(*c,0)}
        assert m.unit_height(upper)-m.unit_height(lower)==4
        upper.selected=lower.selected=True
        m.center_on(c,e.viewport_rect().size)
        # Render with and without the upper actor, with selection indicators
        # disabled, to verify that later bridge frames do not hide the hull.
        upper.selected=lower.selected=False
        draw(e,'layers_intact.png')
        full=e.screen.copy()
        upper.health=0
        draw(e,'layers_without_upper.png')
        upper.health=upper.max_health
        rect=upper.sprite_rect(m).clip(e.viewport_rect())
        visible_pixels=sum(full.get_at((x,y))!=e.screen.get_at((x,y))
                           for y in range(rect.top,rect.bottom) for x in range(rect.left,rect.right))
        assert visible_pixels>=20,('Deck actor occluded',visible_pixels)
        draw(e,'layers_intact.png')
        # Save both overlapping XY occupants. Also persist a different broken span.
        other=next(s for s in m.bridges.spans if s is not span)
        assert w.set_bridge_intact(other.cells[0],False)
        saved=out/'bridge_checkpoint.json'
        save_engine(saved,e)
        expected=json.loads(json.dumps(snapshot(e)))
        report={'map':'97D325A0','validated_spans':len(m.bridges.spans),'span_cells':len(m.bridges.cells),
                'shared_cell':c,'lower_entry_exit':[a,b],'upper_entry_exit':[prev,nxt],
                'layer_keys':[list(w.occupied_keys(upper))[0],list(w.occupied_keys(lower))[0]],
                'height_difference':4,'projection_difference_px':lower.screen_position(m)[1]-upper.screen_position(m)[1],
                'arrival_steps':steps,'broken_span':other.cells[0], 'upper_visible_pixels':visible_pixels}
    finally:
        e.close()
    e=start()
    try:
        restore(e,load(saved))
        actual=json.loads(json.dumps(snapshot(e)))
        assert actual==expected,sorted(k for k in actual if actual[k]!=expected[k])
        w=e.game_world;m=w.map
        upper,lower=w.units[-2:]
        assert m.bridges.broken=={other.cells[0]}
        assert upper.movement.cell==lower.movement.cell==c
        assert not w.occupied_keys(upper)&w.occupied_keys(lower)
        assert upper.move_to(nxt,m,w.blocked_cells(upper)|w.occupied_by_others(upper))
        assert lower.move_to(b,m,w.blocked_cells(lower)|w.occupied_by_others(lower))
        report['departure_steps']=advance(w,(upper,lower),(nxt,b))
        assert w.set_bridge_intact(c,False)
        assert upper.health==0 and lower.health>0
        assert not m.bridges.intact(c)
        assert c in m.blocked_for(upper) and c not in m.blocked_for(lower)
        draw(e,'layers_broken.png')
        assert w.set_bridge_intact(c,True)
        assert c not in m.blocked_for(upper)
        assert m.bridges.intact(c)
        draw(e,'layers_repaired.png')
        report.update(checkpoint_exact=True,independent_departure=True,
                      collapsed_deck_only=True,repaired_deck=True)
        (out/'bridge_report.json').write_text(json.dumps(report,indent=2))
        print('RB124_CHECK',json.dumps(report),flush=True)
    finally:
        e.close();pygame.quit()
if __name__=='__main__':main()
