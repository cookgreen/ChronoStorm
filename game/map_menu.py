"""Scrollable original multiplayer map chooser."""
import pygame


def choose_map(entries,edition,warnings=()):
    pygame.init()
    screen=pygame.display.set_mode((960,640))
    pygame.display.set_caption('ChronoStorm | Original maps')
    clock=pygame.time.Clock()
    font=pygame.font.SysFont('Microsoft YaHei,arial,dejavusans',20)
    small=pygame.font.SysFont('Microsoft YaHei,arial,dejavusans',15)
    title=pygame.font.SysFont('arial',30,bold=True)
    query=''
    selected=0
    offset=0
    page=12
    list_rect=pygame.Rect(24,120,570,432)
    search_rect=pygame.Rect(24,76,570,34)
    start_rect=pygame.Rect(616,520,320,44)
    cancel_rect=pygame.Rect(616,576,320,36)
    pygame.key.start_text_input()

    def filtered():
        words=query.casefold().split()
        return [m for m in entries if all(w in (m.name+' '+m.filename+' '+m.theater+' '+m.archive).casefold() for w in words)]
    def show(text,x,y,f=font,color=(230,235,236),limit=None):
        text=str(text)
        if limit:
            while len(text)>1 and f.size(text)[0]>limit:
                text=text[:-2]+'…'
        screen.blit(f.render(text,True,color),(x,y))
    def change(delta):
        nonlocal selected,offset
        rows=filtered()
        selected=max(0,min(len(rows)-1,selected+delta))
        offset=max(0,min(offset,max(0,len(rows)-page)))
        if selected<offset: offset=selected
        if selected>=offset+page: offset=selected-page+1
    try:
        while True:
            clock.tick(30)
            rows=filtered()
            current=rows[selected] if rows and selected<len(rows) else None
            for event in pygame.event.get():
                if event.type==pygame.QUIT: return None
                if event.type==pygame.KEYDOWN:
                    if event.key==pygame.K_ESCAPE: return None
                    if event.key==pygame.K_RETURN and current: return current.reference
                    if event.key==pygame.K_BACKSPACE:
                        query=query[:-1];selected=offset=0
                    elif event.key==pygame.K_UP: change(-1)
                    elif event.key==pygame.K_DOWN: change(1)
                    elif event.key==pygame.K_PAGEUP: change(-page)
                    elif event.key==pygame.K_PAGEDOWN: change(page)
                elif event.type==pygame.TEXTINPUT:
                    query=(query+event.text)[:100];selected=offset=0
                elif event.type==pygame.MOUSEWHEEL: change(-event.y*3)
                elif event.type==pygame.MOUSEBUTTONDOWN and event.button==1:
                    if cancel_rect.collidepoint(event.pos): return None
                    if start_rect.collidepoint(event.pos) and current: return current.reference
                    if list_rect.collidepoint(event.pos):
                        i=offset+(event.pos[1]-list_rect.y)//36
                        if i<len(rows):
                            if i==selected and getattr(event,'clicks',1)>=2: return rows[i].reference
                            selected=i
            rows=filtered()
            current=rows[selected] if rows and selected<len(rows) else None
            screen.fill((20,29,34))
            show('CHRONOSTORM / ORIGINAL MAPS',24,20,title)
            show(('RED ALERT 2' if edition=='ra2' else "YURI'S REVENGE")+'  |  '+str(len(entries))+' maps',620,38,small,(115,190,190))
            pygame.draw.rect(screen,(40,53,60),search_rect,border_radius=4)
            show(query or 'Search map name, filename, theater...',32,82,small,(230,235,236) if query else (150,165,170),550)
            for i,m in enumerate(rows[offset:offset+page]):
                r=pygame.Rect(24,120+i*36,570,34)
                pygame.draw.rect(screen,(44,98,99) if offset+i==selected else (34,45,52),r,border_radius=3)
                show(m.name,34,r.y+5,font,limit=410)
                show(f'{m.max_players}P  {m.width}x{m.height}',460,r.y+8,small,limit=126)
            show(f'{len(rows)} matches  |  {offset+1 if rows else 0}-{min(offset+page,len(rows))}',24,566,small)
            if warnings: show(warnings[0],24,590,small,(240,186,105),570)
            pygame.draw.rect(screen,(29,40,46),(616,76,320,420),border_radius=6)
            if current:
                show(current.name,630,96,font,limit=290)
                for i,(k,v) in enumerate((('Archive',current.archive),('File',current.filename or 'Unknown filename'),('Size',f'{current.width} x {current.height}'),('Theater',current.theater),('Players',f'{current.min_players} - {current.max_players}'),('Start points',current.waypoints),('Modes',', '.join(current.modes) or 'Unspecified'))):
                    show(k,630,146+i*43,small,(135,175,180))
                    show(v,630,164+i*43,small,limit=290)
            else: show('No matching maps',630,100,font)
            pygame.draw.rect(screen,(39,105,100) if current else (50,55,57),start_rect,border_radius=5)
            show('START BATTLE',700,530)
            pygame.draw.rect(screen,(50,62,67),cancel_rect,border_radius=5)
            show('BACK / EXIT',710,582,small)
            pygame.display.flip()
    finally:
        pygame.key.stop_text_input()
        pygame.quit()
