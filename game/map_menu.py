"""Original map selection and configurable free-for-all lobby."""
from collections import OrderedDict
from dataclasses import dataclass
import pygame
from game.world.stock_setup import StockSetup,FACTIONS,valid_starts
from parsers.map_preview import read_preview
from parsers.map_parser import MapData

@dataclass(frozen=True)
class Selection:
    reference: str
    setup: StockSetup

def choose_map(entries,edition,warnings=(),read_map=None,initial=None):
    pygame.init()
    screen=pygame.display.set_mode((1120,760))
    pygame.display.set_caption('ChronoStorm | Skirmish lobby')
    clock=pygame.time.Clock()
    font=pygame.font.SysFont('Microsoft YaHei,arial,dejavusans',19)
    small=pygame.font.SysFont('Microsoft YaHei,arial,dejavusans',15)
    title=pygame.font.SysFont('arial',28,bold=True)
    initial=initial or StockSetup()
    query=''; selected=0; offset=0; page=16
    list_rect=pygame.Rect(24,120,550,576)
    start_rect=pygame.Rect(600,688,320,46)
    cancel_rect=pygame.Rect(932,688,164,46)
    preview_rect=pygame.Rect(600,108,496,250)
    keys=['Faction','Starting waypoint','Opponents','Starting credits','AI difficulty']
    values=[initial.faction,initial.spawn,initial.opponents,initial.credits,initial.difficulty]
    cache=OrderedDict()
    pygame.key.start_text_input()

    def filtered():
        words=query.casefold().split()
        return [m for m in entries if all(w in (m.name+' '+m.filename+' '+m.theater+' '+m.archive+' '+','.join(m.modes)).casefold() for w in words)]
    def show(text,x,y,f=font,color=(230,235,236),limit=None):
        text=str(text)
        if limit:
            while len(text)>1 and f.size(text)[0]>limit: text=text[:-2]+'…'
        screen.blit(f.render(text,True,color),(x,y))
    def change(delta):
        nonlocal selected,offset
        rows=filtered()
        selected=max(0,min(len(rows)-1,selected+delta))
        offset=max(0,min(offset,max(0,len(rows)-page)))
        if selected<offset: offset=selected
        if selected>=offset+page: offset=selected-page+1

    def details(entry):
        if entry.reference in cache:
            cache.move_to_end(entry.reference)
            return cache[entry.reference]
        image=None;starts={};notice='No embedded preview';error=''
        try:
            raw=read_map(entry.reference)
            data=MapData(raw)
            starts=valid_starts(data)
        except (ValueError,OSError,RuntimeError,KeyError) as exc:
            error='Map data: '+str(exc)
        else:
            try:
                p=read_preview(raw)
                if p:
                    image=pygame.image.frombytes(p.pixels,(p.width,p.height),'RGB')
                    scale=min(preview_rect.width/p.width,preview_rect.height/p.height)
                    image=pygame.transform.smoothscale(image,(max(1,round(p.width*scale)),max(1,round(p.height*scale))))
                    notice=''
            except (ValueError,OSError,RuntimeError,pygame.error) as exc:
                notice='Preview unavailable: '+str(exc)
        cache[entry.reference]=(image,starts,notice,error)
        if len(cache)>12: cache.popitem(last=False)
        return cache[entry.reference]

    def options(starts,entry):
        return [list(FACTIONS),[None]+sorted(starts),
                list(range(1,max(1,min(entry.max_players,len(starts))))) if entry else [1],
                sorted(set(range(500,20001,500))|{initial.credits}),['easy','normal','hard']]
    def launch(current,starts,error):
        if not current or error or len(starts)<values[2]+1 or values[2]+1>current.max_players: return None
        return Selection(current.reference,StockSetup(*values))
    try:
        while True:
            clock.tick(30)
            rows=filtered()
            current=rows[selected] if rows and selected<len(rows) else None
            image,starts,notice,error=details(current) if current else (None,{},'','')
            choices=options(starts,current)
            for i,c in enumerate(choices):
                if c and values[i] not in c: values[i]=c[0]
            for event in pygame.event.get():
                if event.type==pygame.QUIT: return None
                if event.type==pygame.KEYDOWN:
                    if event.key==pygame.K_ESCAPE: return None
                    if event.key==pygame.K_RETURN:
                        selection=launch(current,starts,error)
                        if selection: return selection
                    if event.key==pygame.K_BACKSPACE: query=query[:-1];selected=offset=0
                    elif event.key==pygame.K_UP: change(-1)
                    elif event.key==pygame.K_DOWN: change(1)
                    elif event.key==pygame.K_PAGEUP: change(-page)
                    elif event.key==pygame.K_PAGEDOWN: change(page)
                elif event.type==pygame.TEXTINPUT: query=(query+event.text)[:100];selected=offset=0
                elif event.type==pygame.MOUSEWHEEL: change(-event.y*3)
                elif event.type==pygame.MOUSEBUTTONDOWN and event.button==1:
                    if cancel_rect.collidepoint(event.pos): return None
                    if start_rect.collidepoint(event.pos):
                        selection=launch(current,starts,error)
                        if selection: return selection
                    elif list_rect.collidepoint(event.pos):
                        i=offset+(event.pos[1]-list_rect.y)//36
                        if i<len(rows): selected=i
                    else:
                        for i,c in enumerate(choices):
                            r=pygame.Rect(600,444+i*45,496,41)
                            if r.collidepoint(event.pos) and c:
                                values[i]=c[(c.index(values[i])+(-1 if event.pos[0]<r.centerx else 1))%len(c)]
            rows=filtered()
            current=rows[selected] if rows and selected<len(rows) else None
            image,starts,notice,error=details(current) if current else (None,{},'','')
            choices=options(starts,current)
            for i,c in enumerate(choices):
                if c and values[i] not in c: values[i]=c[0]
            screen.fill((20,29,34))
            show('CHRONOSTORM / SKIRMISH',24,20,title)
            show(('RED ALERT 2' if edition=='ra2' else "YURI'S REVENGE")+'  |  '+str(len(entries))+' records',600,32,small,(115,190,190))
            pygame.draw.rect(screen,(40,53,60),(24,76,550,34),border_radius=4)
            show(query or 'Search map / filename / theater / mode...',32,82,small,limit=530)
            for i,m in enumerate(rows[offset:offset+page]):
                r=pygame.Rect(24,120+i*36,550,34)
                pygame.draw.rect(screen,(44,98,99) if offset+i==selected else (34,45,52),r,border_radius=3)
                show(m.name,34,r.y+5,font,limit=385)
                show(f'{m.max_players}P  {m.width}x{m.height}',438,r.y+8,small,limit=126)
            show(f'{len(rows)} matches  |  {offset+1 if rows else 0}-{min(offset+page,len(rows))}',24,706,small)
            if warnings: show(warnings[0],24,730,small,(240,186,105),550)
            pygame.draw.rect(screen,(29,40,46),preview_rect,border_radius=4)
            if current:
                show(current.name,600,78,font,limit=496)
                if image: screen.blit(image,image.get_rect(center=preview_rect.center))
                else: show(notice or error or 'Preview unavailable',610,222,small,limit=476)
                show(f'{current.archive} / {current.filename or current.reference}',600,365,small,limit=496)
                show(f'{current.width} x {current.height} | {current.theater} | {len(starts)} valid starts',600,387,small,limit=496)
                show(error or ('Source mode: '+(', '.join(current.modes) or 'Unspecified')+' | Battle: FFA'),600,410,small,(240,186,105) if error else (150,185,185),496)
            else: show('No matching maps',610,222)
            for i,key in enumerate(keys):
                r=pygame.Rect(600,444+i*45,496,41)
                pygame.draw.rect(screen,(37,49,55),r,border_radius=4)
                value=values[i]
                if i==1: value='Auto' if value is None else f'Waypoint {value}'
                show(key,r.x+10,r.y+10,small)
                show('<  '+str(value)+'  >',r.x+275,r.y+8,font,limit=210)
            ok=launch(current,starts,error) is not None
            pygame.draw.rect(screen,(39,105,100) if ok else (50,55,57),start_rect,border_radius=5)
            show('START BATTLE',697,700)
            pygame.draw.rect(screen,(50,62,67),cancel_rect,border_radius=5)
            show('EXIT',988,700)
            pygame.display.flip()
    finally:
        pygame.key.stop_text_input()
        pygame.quit()
