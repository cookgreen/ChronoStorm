"""RA2-element skirmish front end; battle settings use the existing StockSetup."""
from collections import OrderedDict, Counter
from dataclasses import dataclass
import pygame
import re
from game.world.stock_setup import StockSetup,FACTIONS,valid_starts,assign_starts,owner_color,faction_of
from parsers.map_preview import read_preview
from parsers.map_parser import MapData
from game.ui.retail_skin import View,RetailSkin,GOLD,TEXT,MUTED,RED,fit

@dataclass(frozen=True)
class Selection:
    reference: str
    setup: StockSetup

class Lobby:
    SEARCH=pygame.Rect(24,109,496,36)
    LIST=pygame.Rect(24,155,496,344)
    PREVIEW=pygame.Rect(540,137,556,236)
    START=pygame.Rect(810,694,286,42)
    BACK=pygame.Rect(24,694,164,42)
    RANDOM=pygame.Rect(200,694,188,42)
    PREV=pygame.Rect(470,502,23,23)
    NEXT=pygame.Rect(496,502,23,23)
    PAGE=9
    ROW=38
    LABELS=('Faction','Starting waypoint','CPU opponents','Starting credits','AI difficulty')
    SETTINGS=tuple(pygame.Rect(540,418+i*43,556,40) for i in range(5))

    def __init__(self,entries,edition,warnings=(),read_map=None,initial=None):
        self.entries=tuple(sorted(entries,key=lambda m:(bool(re.fullmatch(r'[0-9A-Fa-f]{8}',m.name)),m.name.casefold(),m.reference)));self.edition=edition;self.warnings=warnings
        self.name_counts=Counter(m.name.casefold() for m in self.entries)
        self.read_map=read_map;self.initial=initial or StockSetup()
        self.launch_error=''
        s=self.initial;self.values=[s.faction,s.spawn,s.opponents,s.credits,s.difficulty]
        self.query='';self.index=0;self.offset=0;self.cache=OrderedDict();self.map_caps={};self.search_active=True
        self.pressed=None
        self.refresh()

    def display_name(self, entry):
        if self.name_counts[entry.name.casefold()] > 1:
            mode='/'.join(entry.modes) or entry.theater
            return f'{entry.name} [{mode} / {entry.reference.rsplit(":",1)[-1]}]'
        if re.fullmatch(r'[0-9A-Fa-f]{8}', entry.name):
            return 'Unnamed map '+entry.name
        return entry.name

    def filtered(self):
        words=self.query.casefold().split()
        return [m for m in self.entries if all(w in (self.display_name(m)+' '+m.filename+' '+m.theater+' '+m.archive+' '+m.reference+' '+','.join(m.modes)).casefold() for w in words)]

    def details(self,entry):
        if entry.reference in self.cache:
            self.cache.move_to_end(entry.reference);return self.cache[entry.reference]
        image=None;starts={};notice='No embedded preview';error=''
        try:
            if self.read_map is None:raise ValueError('Map resource reader unavailable')
            raw=self.read_map(entry.reference);data=MapData(raw);starts=valid_starts(data)
            from game.world.terrain import THEATERS
            if data.theater not in THEATERS: raise ValueError('Unsupported theater: '+data.theater)
            if len(starts)<2: raise ValueError('Fewer than two valid starting waypoints')
            self.map_caps[entry.reference]=data.ini.get_int('Basic','MaxPlayer',8)
            if self.map_caps[entry.reference]<2: raise ValueError('Map permits fewer than two players')
        except (ValueError,OSError,RuntimeError,KeyError) as exc:error='Map data: '+str(exc)
        else:
            try:
                p=read_preview(raw)
                if p:
                    image=fit(pygame.image.frombytes(p.pixels,(p.width,p.height),'RGB'),self.PREVIEW.inflate(-8,-8));notice=''
            except (ValueError,OSError,RuntimeError,pygame.error) as exc:notice='Preview unavailable: '+str(exc)
        self.cache[entry.reference]=(image,starts,notice,error)
        if len(self.cache)>12:self.cache.popitem(last=False)
        return self.cache[entry.reference]

    def refresh(self):
        self.rows=self.filtered()
        self.index=max(0,min(len(self.rows)-1,self.index))
        self.offset=max(0,min(self.offset,max(0,len(self.rows)-self.PAGE)))
        if self.index<self.offset:self.offset=self.index
        if self.index>=self.offset+self.PAGE:self.offset=self.index-self.PAGE+1
        self.current=self.rows[self.index] if self.rows else None
        self.image,self.starts,self.notice,self.error=self.details(self.current) if self.current else (None,{},'','')
        self.max_players=min(self.current.max_players,self.map_caps.get(self.current.reference,8),len(self.starts)) if self.current else 0
        max_opponents=self.max_players-1
        self.options=[list(FACTIONS),[None]+sorted(self.starts),
            list(range(1,max_opponents+1)),sorted(set(range(500,20001,500))|{self.initial.credits}),['easy','normal','hard']]
        for i,choices in enumerate(self.options):
            if choices and self.values[i] not in choices:self.values[i]=choices[0]

    def launch(self):
        if not self.current or self.error or not self.options[2] or self.values[2] not in self.options[2]:return None
        try:
            setup=StockSetup(*self.values)
            assign_starts(self.starts,setup,self.max_players)
        except ValueError:return None
        return Selection(self.current.reference,setup)

    def change(self,delta):
        self.index+=delta;self.refresh()

    def cycle(self,i,delta):
        choices=self.options[i]
        if choices:self.values[i]=choices[(choices.index(self.values[i])+delta)%len(choices)]
        self.refresh()

    def event(self,event):
        if event.type==pygame.QUIT:return 'back'
        if event.type==pygame.KEYDOWN:
            if event.key==pygame.K_ESCAPE:return 'back'
            if event.key==pygame.K_RETURN:return self.launch()
            if event.key==pygame.K_BACKSPACE and self.search_active:
                self.query=self.query[:-1];self.index=self.offset=0;self.refresh()
            elif event.key==pygame.K_UP:self.change(-1)
            elif event.key==pygame.K_DOWN:self.change(1)
            elif event.key==pygame.K_PAGEUP:self.change(-self.PAGE)
            elif event.key==pygame.K_PAGEDOWN:self.change(self.PAGE)
        elif event.type==pygame.TEXTINPUT and self.search_active:
            self.query=(self.query+event.text)[:100];self.index=self.offset=0;self.refresh()
        elif event.type==pygame.MOUSEWHEEL:self.change(-event.y*3)
        elif event.type==pygame.WINDOWFOCUSLOST:self.pressed=None
        elif event.type==pygame.MOUSEBUTTONDOWN and event.button==1:
            self.pressed=event.pos
        elif event.type==pygame.MOUSEBUTTONUP and event.button==1:
            pos=event.pos;pressed=self.pressed;self.pressed=None
            if pressed is None:return None
            def clicked(rect):return rect.collidepoint(pos) and rect.collidepoint(pressed)
            if clicked(self.BACK):return 'back'
            if clicked(self.START):return self.launch()
            if clicked(self.PREV):self.change(-self.PAGE);return None
            if clicked(self.NEXT):self.change(self.PAGE);return None
            if clicked(self.RANDOM) and self.rows:
                import random
                self.index=random.randrange(len(self.rows));self.refresh();return None
            self.search_active=clicked(self.SEARCH)
            if clicked(self.LIST):
                i=self.offset+(pos[1]-self.LIST.y)//self.ROW
                if i<len(self.rows):self.index=i;self.refresh()
            else:
                for i,rect in enumerate(self.SETTINGS):
                    if clicked(rect):self.cycle(i,-1 if pos[0]<rect.centerx else 1);break
        return None

    def draw(self,screen,skin,mouse=(-1,-1)):
        skin.heading(screen,'SKIRMISH',('RED ALERT 2' if self.edition=='ra2' else "YURI'S REVENGE")+'  /  LOCAL FFA')
        skin.well(screen,self.SEARCH)
        skin.text(screen,self.query or 'Search map, theater, filename...', (36,118),16,TEXT if self.query else MUTED,470)
        if self.search_active:pygame.draw.rect(screen,GOLD,self.SEARCH,1)
        skin.well(screen,self.LIST)
        for i,m in enumerate(self.rows[self.offset:self.offset+self.PAGE]):
            r=pygame.Rect(27,self.LIST.y+3+i*self.ROW,490,self.ROW-3)
            if self.offset+i==self.index:skin.texture(screen,'button',r,True)
            elif i%2==0:pygame.draw.rect(screen,(28,30,24),r)
            skin.text(screen,self.display_name(m),(r.x+8,r.y+8),16,TEXT,320)
            skin.text(screen,f'{m.max_players}P  {m.width}x{m.height}',(r.right-142,r.y+9),14,GOLD,136)
        skin.text(screen,f'{len(self.rows)} map records  |  {self.offset+1 if self.rows else 0}-{min(self.offset+self.PAGE,len(self.rows))}',(26,505),14,MUTED)
        skin.image(screen,'up',self.PREV);skin.image(screen,'down',self.NEXT)
        skin.text(screen,'PLAYER SLOTS',(26,528),18,GOLD)
        selection=self.launch()
        roster=assign_starts(self.starts,selection.setup,self.max_players) if selection else []
        inverse={c:k for k,c in self.starts.items()}
        for i in range(8):
            r=pygame.Rect(24+(i%2)*252,553+(i//2)*31,244,28)
            skin.well(screen,r)
            if i<len(roster):
                owner,cell=roster[i];skin.image(screen,'flag_'+faction_of(owner).casefold(),(r.x+5,r.y+3,44,22))
                color=owner_color(owner) or (200,200,200)
                pygame.draw.rect(screen,color,(r.x+54,r.y+7,12,12))
                skin.text(screen,('YOU' if i==0 else f'CPU {i}')+f'  /  WP {inverse[cell]}',(r.x+73,r.y+5),14,TEXT,165)
            else:skin.text(screen,'CLOSED',(r.x+10,r.y+5),14,MUTED)
        skin.text(screen,self.display_name(self.current) if self.current else 'NO MATCHING MAPS',(540,109),20,GOLD,552)
        skin.well(screen,self.PREVIEW)
        if self.image:screen.blit(self.image,self.image.get_rect(center=self.PREVIEW.center))
        else:skin.text(screen,self.error or self.notice or 'No map selected',self.PREVIEW.center,16,MUTED,self.PREVIEW.w-16,True)
        if self.current:
            skin.text(screen,f'{self.current.width} x {self.current.height}  |  {self.current.theater}  |  {len(self.starts)} valid starts',(540,382),16,TEXT,556)
            skin.text(screen,self.error or f'{self.current.archive}  /  {self.current.filename or self.current.reference}',(540,402),14,RED if self.error else MUTED,556)
        for i,(label,r) in enumerate(zip(self.LABELS,self.SETTINGS)):
            skin.well(screen,r)
            skin.text(screen,label,(r.x+10,r.y+10),16,MUTED)
            skin.image(screen,'left',(r.x+276,r.y+8,24,24))
            skin.image(screen,'right',(r.right-34,r.y+8,24,24))
            value=self.values[i]
            if i==1:value='Auto' if value is None else f'Waypoint {value}'
            if i==4:value=str(value).title()
            skin.text(screen,value,(r.x+409,r.centery),18,TEXT,206,True)
        skin.text(screen,'Free-for-all  /  automatic colors and enemy factions',(540,643),14,MUTED,550)
        if not selection and self.current:
            skin.text(screen,self.error or 'Not enough valid player slots',(540,663),14,RED,550)
        elif self.warnings:skin.text(screen,str(self.warnings[0]),(540,663),14,RED,550)
        skin.button(screen,self.BACK,'BACK',self.BACK.collidepoint(mouse),icon='back')
        skin.button(screen,self.RANDOM,'RANDOM MAP',self.RANDOM.collidepoint(mouse),bool(self.rows),icon='random')
        skin.button(screen,self.START,'START BATTLE',self.START.collidepoint(mouse),bool(selection),accept=True)
        skin.text(screen,'Enter: start  /  Esc: back',(415,708),14,MUTED,385)

def choose_map(entries,edition,warnings=(),read_map=None,initial=None,assets=None):
    view=View('ChronoStorm | Skirmish');skin=RetailSkin(assets)
    lobby=Lobby(entries,edition,warnings,read_map,initial)
    pygame.key.start_text_input()
    try:
        while True:
            view.clock.tick(30)
            for e in view.events():
                action=lobby.event(e)
                if action=='back':return None
                if isinstance(action,Selection):return action
            lobby.draw(view.canvas,skin,view.point(pygame.mouse.get_pos()));view.present()
    finally:
        pygame.key.stop_text_input();pygame.quit()
