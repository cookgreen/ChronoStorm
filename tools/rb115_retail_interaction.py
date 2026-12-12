"""Retail RA2 interaction smoke and original-art orientation contact sheet.
Run in SDL dummy with a legal local installation. Does not change assets.
"""
import argparse,json,math
from pathlib import Path
from time import perf_counter
import pygame
from engine.font_manager import get_font
from engine.core import EngineCore
from game.world.stock_setup import StockSetup
from game.entities.unit import shp_facing_from_grid, voxel_heading_from_grid
from game.world.formation import occupied_cells
from parsers.overlay_types import overlay_ids,overlay_identifier

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True)
    p.add_argument('--output',required=True)
    p.add_argument('--map',default='mix:multi.mix:97D325A0')
    args=p.parse_args()
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    e=None
    checks={}
    def verify(name,condition):
        checks[name]=bool(condition)
        assert condition,name
    try:
        e=EngineCore(map_path=args.map,asset_dir=args.assets,stock_skirmish=True,setup=StockSetup(credits=10000))
        w=e.game_world;m=w.map;h=e.game_state.player
        def events(*rows):
            for typ,params in rows: pygame.event.post(pygame.event.Event(typ,**params))
            e.handle_events()
        def click(pos,button=1):
            events((pygame.MOUSEBUTTONDOWN,dict(pos=pos,button=button)),(pygame.MOUSEBUTTONUP,dict(pos=pos,button=button)))
        def key(k,mod=0):
            events((pygame.KEYDOWN,dict(key=k,mod=mod)))
        def tick(n):
            for _ in range(n):e.update(.05,(0,0),True)
        tick(1)
        unit=next(u for u in w.units if u.owner==h.name and u.kind=='E2')
        m.center_on(unit.movement.cell,e.viewport_rect().size)
        e.draw((0,0));pygame.image.save(e.screen,str(out/'start.png'))
        r=unit.sprite_rect(m);im=unit.sprite_image()
        # Pick a visible opaque body pixel not overlapped by another own unit.
        candidates=[(r.x+x,r.y+y) for y in range(im.get_height()) for x in range(im.get_width())
                    if im.get_at((x,y)).a>=128 and e.viewport_rect().collidepoint((r.x+x,r.y+y))]
        pos=next(pt for pt in candidates if not any(v is not unit and w.controllable(v) and v.hit_test(pt,m) for v in w.units))
        click(pos)
        verify('select_real_infantry',unit.selected and sum(u.selected for u in w.units)==1)
        key(pygame.K_1,pygame.KMOD_CTRL)
        verify('assign_control_group',unit in w.control_groups[1])
        # Use a valid visible nearby cell that projects back to its original cell.
        start=unit.movement.cell
        blocked=w.blocked_cells(unit)|w.occupied_by_others(unit)
        targets=[]
        for c in sorted(m.tiles,key=lambda c:(abs(c[0]-start[0])+abs(c[1]-start[1]),c)):
            if c==start or c in blocked or c not in w.visibility.visible or not m.can_reach_static(unit,start,c):continue
            point=tuple(map(round,m.grid_to_screen(*c)))
            if e.viewport_rect().collidepoint(point) and m.screen_to_grid(*point)==c and w.enemy_at(point) is None:
                if abs(c[0]-start[0])+abs(c[1]-start[1])>=3:targets.append((c,point))
            if len(targets)>=10:break
        assert targets,'no visible reachable test cell'
        target,point=targets[0]
        click(point,3)
        verify('right_click_movement',unit.goal==target and bool(unit.movement.path))
        tick(10)
        verify('unit_moves', (unit.grid_x,unit.grid_y)!=start)
        e.draw((0,0));pygame.image.save(e.screen,str(out/'moving_selected.png'))
        key(pygame.K_s)
        verify('stop_clears_order',unit.goal is None and unit.attack_target is None)
        unit.selected=False
        key(pygame.K_1)
        verify('recall_control_group',unit.selected)
        # A pending sidebar press must not produce anything on focus-loss release.
        ui=e.sidebar_ui.active_scripts[0]
        button=next(b for b in ui.production_buttons if not b.disabled and b.icon is not None)
        point=button.absolute_rect.center
        queued=lambda:sum(len(q) for q in h.queues.values())
        before=queued()
        events((pygame.MOUSEBUTTONDOWN,dict(pos=point,button=1)))
        verify('sidebar_press_captured',button.is_pressed)
        events((pygame.WINDOWFOCUSLOST,{}),(pygame.MOUSEBUTTONUP,dict(pos=point,button=1)))
        verify('focus_loss_cancels_press',not button.is_pressed and queued()==before)
        key(pygame.K_p)
        verify('pause',e.match.paused)
        elapsed=e.match.elapsed; tick(10)
        verify('paused_time_stops',e.match.elapsed==elapsed)
        key(pygame.K_p)
        verify('resume',not e.match.paused)
        # Actual decoded original art, shown enlarged for inspection only.
        font=get_font('arial',17)
        label=get_font('arial',15)
        sheet=pygame.Surface((1120,510));sheet.fill((31,39,43))
        dirs=[('N',-1,-1),('NW',-1,0),('W',-1,1),('SW',0,1),('S',1,1),('SE',1,0),('E',1,-1),('NE',0,-1)]
        atlas=[]
        for row,identifier in enumerate(('E1','E2','HTNK')):
            u=e.unit_factory.create(identifier,0,0,'Allied' if identifier=='E1' else 'Soviet')
            for i,(name,dx,dy) in enumerate(dirs):
                x=72+i*129; y=35+row*151
                box=pygame.Rect(x,y,123,144);pygame.draw.rect(sheet,(48,60,62),box)
                if hasattr(u.shp,'image'):
                    heading=voxel_heading_from_grid(dx,dy);im=u.shp.image(0,heading,heading);frame=heading
                else:
                    heading=shp_facing_from_grid(dx,dy);frame=u.ready_sequence.frame(heading,0,len(u.shp.frames));im=u.shp.frames[frame]
                crop=im.get_bounding_rect(min_alpha=128)
                if crop.width and crop.height:
                    src=im.subsurface(crop)
                    scale=min(4,95/max(src.get_width(),src.get_height()))
                    im=pygame.transform.scale(src,(max(1,round(src.get_width()*scale)),max(1,round(src.get_height()*scale))))
                    sheet.blit(im,im.get_rect(center=(box.centerx,y+66)))
                sheet.blit(label.render(f'{name}  {frame}',True,(222,229,227)),(x+8,y+121))
                atlas.append(dict(type=identifier,direction=name,frame_or_heading=frame))
            sheet.blit(font.render(identifier,True,(222,229,227)),(8,35+row*151+50))
        sheet.blit(font.render('RB11.5 | Actual decoded RA2 art | engine direction convention, not native parity',True,(222,229,227)),(10,8))
        pygame.image.save(sheet,str(out/'direction_atlas.png'))
        # Record bridge overlays and actual terrain blocking; no deck assumption.
        ids=overlay_ids(e.type_registry.rules);bridges=[]
        for cell,index in e.map_data.overlays.items():
            name=overlay_identifier(ids,index)
            if not name or not any(term in name.casefold() for term in ('bridge','brdg')):continue
            c=e.map_data.normalize(*cell)
            bridges.append(dict(type=name,raw_cell=cell,cell=c,frame=e.map_data.overlay_frames.get(cell,0),
                                land=m.land_types.get(c),terrain_height=m.height_at(*c),ground_blocked=c in m.terrain_blocked))
        (out/'bridge_inventory.json').write_text(json.dumps(bridges,indent=2))
        e.draw((0,0));pygame.image.save(e.screen,str(out/'end.png'))
        result=dict(map=args.map,checks=checks,unit=unit.kind,start=start,target=target,bridge_overlay_cells=len(bridges),art_atlas=atlas,elapsed=e.match.elapsed)
        (out/'interaction.json').write_text(json.dumps(result,indent=2));print('INTERACTION_RESULT',json.dumps(result))
    finally:
        if e:e.close()
        pygame.quit()
if __name__=='__main__':main()
