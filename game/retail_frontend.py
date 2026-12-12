"""Original-element main menu and new ChronoStorm campaign browser."""
from dataclasses import dataclass
from pathlib import Path
import pygame
from game.ui.retail_skin import View,RetailSkin,GOLD,TEXT,MUTED,RED,fit
from game.world.stock_setup import StockSetup
from parsers.ini_parser import IniParser
from parsers.map_parser import MapData
from parsers.map_preview import read_preview
from game.world.campaign import ScenarioData

@dataclass(frozen=True)
class Mission:
    path:str
    title:str
    faction:str
    briefing:str
    playable:bool
    reason:str
    theater:str

def discover_missions(root):
    """Catalog loose author-provided missions, not stock multiplayer maps."""
    root=Path(root)
    if not root.is_dir():return []
    missions=[]
    for path in sorted(root.rglob('*')):
        if len(missions)>=256:break
        if not path.is_file() or path.suffix.casefold() not in ('.map','.mpr','.yrm'):continue
        try:
            if path.stat().st_size>16*1024*1024:raise ValueError('Map exceeds 16 MB limit')
            raw=path.read_bytes();ini=IniParser(data=raw)
            title=ini.get_string('Basic','Name',path.stem)
            faction=ini.get_string('ChronoStormScenario','Faction','Independent').title()
            if faction not in ('Allied','Soviet','Independent'):faction='Independent'
            briefing=ini.get_string('ChronoStormScenario','Briefing','No mission briefing provided.')
            theater=ini.get_string('Map','Theater','Unknown')
            enabled=ini.get_bool('ChronoStormScenario','Enabled',False)
            reason='Native numeric triggers are not executable yet.'
            if enabled:
                data=MapData(raw);scenario=ScenarioData(data)
                if not scenario.triggers:raise ValueError('No executable mission triggers')
                if any(p.kind=='Aircraft' for p in data.placements):
                    raise ValueError('Aircraft placements are not supported yet')
                reason='Custom mission script validated; map art checked at launch.'
            missions.append(Mission(str(path.resolve()),title,faction,briefing,enabled,reason,theater))
        except (ValueError,OSError,RuntimeError,KeyError) as exc:
            missions.append(Mission(str(path.resolve()),path.stem,'Independent','',False,str(exc),'Unknown'))
    return missions

def wrap(skin,text,width,size=16,max_lines=8):
    font=skin.font(size,text);lines=[];line=''
    import re
    for word in re.findall(r'[\u2e80-\uffef]|[^\s\u2e80-\uffef]+',str(text)):
        if len(lines)>=max_lines:break
        candidate=(line+('' if line and ('\u2e80'<=line[-1]<='\uffef' or '\u2e80'<=word[0]<='\uffef') else ' ')+word).strip()
        if font.size(candidate)[0]>width and line:
            lines.append(line);line=word
        else:line=candidate
    if len(lines)<max_lines and line:lines.append(line)
    return lines[:max_lines]

class MainMenu:
    BUTTONS=tuple((key,label,pygame.Rect(760,226+i*60,308,48)) for i,(key,label) in enumerate(
        [('campaign','CAMPAIGN'),('skirmish','SKIRMISH'),('load','LOAD GAME'),('options','OPTIONS'),('quit','EXIT GAME')]))
    def __init__(self,edition='ra2',has_save=False,message=''):
        self.edition=edition;self.has_save=has_save;self.message=message;self.focus=0;self.pressed=None
    def enabled(self,key):return key!='load' or self.has_save
    def event(self,e):
        if e.type==pygame.QUIT:return 'quit'
        if e.type==pygame.WINDOWFOCUSLOST:self.pressed=None
        if e.type==pygame.KEYDOWN:
            if e.key==pygame.K_ESCAPE:return 'quit'
            if e.key in (pygame.K_UP,pygame.K_DOWN):
                delta=-1 if e.key==pygame.K_UP else 1
                for _ in self.BUTTONS:
                    self.focus=(self.focus+delta)%len(self.BUTTONS)
                    if self.enabled(self.BUTTONS[self.focus][0]):break
            if e.key==pygame.K_RETURN:
                key=self.BUTTONS[self.focus][0]
                return key if self.enabled(key) else None
        if e.type==pygame.MOUSEBUTTONDOWN and e.button==1:self.pressed=e.pos
        if e.type==pygame.MOUSEBUTTONUP and e.button==1:
            start=self.pressed;self.pressed=None
            if start is not None:
                for i,(key,_,rect) in enumerate(self.BUTTONS):
                    if rect.collidepoint(start) and rect.collidepoint(e.pos) and self.enabled(key):
                        self.focus=i;return key
        return None
    def draw(self,screen,skin,mouse=(-1,-1)):
        skin.texture(screen,'panel',screen.get_rect(),True)
        skin.well(screen,(22,20,700,718));skin.image(screen,'title',(26,24,692,710))
        skin.text(screen,'CHRONOSTORM',(914,65),40,GOLD,348,True)
        skin.text(screen,'ORIGINAL RESOURCE ENGINE',(914,109),16,TEXT,348,True)
        skin.texture(screen,'divider',(750,139,328,4))
        skin.text(screen,'COMMAND CENTER',(914,177),22,GOLD,340,True)
        for i,(key,label,r) in enumerate(self.BUTTONS):
            skin.button(screen,r,label,i==self.focus or r.collidepoint(mouse),self.enabled(key),
                        accept=False,pressed=self.pressed is not None and r.collidepoint(self.pressed))
        skin.texture(screen,'divider',(750,538,328,4))
        skin.text(screen,'RB13 ALPHA  /  '+self.edition.upper(),(760,555),16,GOLD)
        skin.text(screen,'Local original game archives',(760,581),14,MUTED,310)
        skin.text(screen,'Keyboard or mouse navigation',(760,603),14,MUTED,310)
        if not self.has_save:skin.text(screen,'No retail checkpoint found',(760,628),14,MUTED,310)
        for i,line in enumerate(wrap(skin,self.message,310,14,3)):
            skin.text(screen,line,(760,655+i*18),14,RED,310)
        if skin.errors:skin.text(screen,'UI fallback active: missing original art',(760,721),14,RED,310)

class CampaignMenu:
    LIST=pygame.Rect(24,176,442,440)
    BACK=pygame.Rect(24,694,164,42)
    START=pygame.Rect(810,694,286,42)
    FILTERS=tuple((v,pygame.Rect(24+i*149,112,140,42)) for i,v in enumerate(('All','Allied','Soviet')))
    PAGE=8;ROW=54
    def __init__(self,missions,folder,edition='ra2'):
        self.missions=tuple(missions);self.folder=str(folder);self.edition=edition
        self.filter='All';self.index=0;self.offset=0;self.pressed=None
        self.preview_key=None;self.preview=None;self.refresh()
    def refresh(self):
        self.rows=[m for m in self.missions if self.filter=='All' or m.faction==self.filter]
        self.index=max(0,min(len(self.rows)-1,self.index))
        self.offset=max(0,min(self.offset,max(0,len(self.rows)-self.PAGE)))
        if self.index<self.offset:self.offset=self.index
        if self.index>=self.offset+self.PAGE:self.offset=self.index-self.PAGE+1
        self.current=self.rows[self.index] if self.rows else None
        if self.current and self.current.path!=self.preview_key:
            self.preview_key=self.current.path;self.preview=None
            try:
                path=Path(self.current.path)
                if path.stat().st_size>16*1024*1024:raise ValueError('Map too large')
                p=read_preview(path.read_bytes())
                if p:self.preview=fit(pygame.image.frombytes(p.pixels,(p.width,p.height),'RGB'),pygame.Rect(0,0,604,252))
            except (OSError,ValueError,RuntimeError,pygame.error):pass
    def start(self):return self.current if self.current and self.current.playable else None
    def event(self,e):
        if e.type==pygame.QUIT:return 'back'
        if e.type==pygame.WINDOWFOCUSLOST:self.pressed=None
        if e.type==pygame.KEYDOWN:
            if e.key==pygame.K_ESCAPE:return 'back'
            if e.key==pygame.K_RETURN:return self.start()
            if e.key in (pygame.K_UP,pygame.K_DOWN):self.index+=(-1 if e.key==pygame.K_UP else 1);self.refresh()
        if e.type==pygame.MOUSEWHEEL:self.index-=e.y*3;self.refresh()
        if e.type==pygame.MOUSEBUTTONDOWN and e.button==1:self.pressed=e.pos
        if e.type==pygame.MOUSEBUTTONUP and e.button==1:
            pos=e.pos;pressed=self.pressed;self.pressed=None
            if pressed is None:return None
            def click(r):return r.collidepoint(pos) and r.collidepoint(pressed)
            if click(self.BACK):return 'back'
            if click(self.START):return self.start()
            for value,r in self.FILTERS:
                if click(r):self.filter=value;self.index=self.offset=0;self.refresh();return None
            if click(self.LIST):
                i=self.offset+(pos[1]-self.LIST.y)//self.ROW
                if i<len(self.rows):self.index=i;self.refresh()
        return None
    def draw(self,screen,skin,mouse=(-1,-1)):
        skin.heading(screen,'CAMPAIGN',self.edition.upper()+'  /  MISSION COMMAND')
        for label,r in self.FILTERS:skin.button(screen,r,label.upper(),label==self.filter or r.collidepoint(mouse))
        skin.well(screen,self.LIST)
        for i,m in enumerate(self.rows[self.offset:self.offset+self.PAGE]):
            r=pygame.Rect(27,self.LIST.y+3+i*self.ROW,436,self.ROW-3)
            if i+self.offset==self.index:skin.texture(screen,'button',r,True)
            elif i%2==0:pygame.draw.rect(screen,(28,30,24),r)
            skin.image(screen,'ready' if m.playable else 'unready',(r.x+8,r.y+15,16,16))
            skin.text(screen,m.title,(r.x+32,r.y+7),18,TEXT,397)
            skin.text(screen,m.faction+'  /  '+('READY' if m.playable else 'NOT PLAYABLE'),(r.x+32,r.y+29),14,GOLD if m.playable else MUTED,397)
        if not self.rows:skin.text(screen,'No missions in this list',(40,196),18,MUTED,406)
        skin.text(screen,f'{len(self.rows)} missions  |  Custom scenario format',(24,628),14,MUTED,442)
        skin.well(screen,(484,112,612,264))
        if self.current and self.preview:
            screen.blit(self.preview,self.preview.get_rect(center=(790,244)))
        else:
            role=self.current.faction.casefold() if self.current else self.filter.casefold()
            if role not in ('allied','soviet'):role='title'
            skin.image(screen,role,(490,118,600,252))
        skin.text(screen,self.current.title if self.current else 'MISSION BRIEFING',(484,390),22,GOLD,612)
        if self.current:
            skin.text(screen,self.current.faction+'  /  '+self.current.theater,(484,421),16,MUTED,612)
            briefing=self.current.briefing
            reason=self.current.reason
        else:
            briefing='Add your own MAP, MPR or YRM file to the campaign directory. Missions must explicitly enable ChronoStormScenario and provide supported triggers.'
            reason='Original RA2 numeric mission triggers are not playable yet.'
        for i,line in enumerate(wrap(skin,briefing,602,16,7)):
            skin.text(screen,line,(484,454+i*22),16,TEXT,612)
        for i,line in enumerate(wrap(skin,reason,602,14,3)):
            skin.text(screen,line,(484,618+i*18),14,GOLD if self.start() else RED,612)
        skin.button(screen,self.BACK,'BACK',self.BACK.collidepoint(mouse),icon='back')
        skin.button(screen,self.START,'START MISSION',self.START.collidepoint(mouse),bool(self.start()),accept=True)
        skin.text(screen,self.folder,(204,706),14,MUTED,590)

class OptionsMenu:
    """Session defaults, not unimplemented game configuration switches."""
    BACK=pygame.Rect(24,694,164,42)
    APPLY=pygame.Rect(810,694,286,42)
    DEMO=pygame.Rect(755,558,341,42)
    ROWS=tuple(pygame.Rect(50,168+i*80,650,60) for i in range(4))
    LABELS=('Default faction','Default CPU opponents','Default starting credits','Default AI difficulty')
    def __init__(self,setup):
        self.values=[setup.faction,setup.opponents,setup.credits,setup.difficulty]
        self.options=[['Soviet','Allied'],list(range(1,8)),sorted(set(range(500,20001,500))|{setup.credits}),['easy','normal','hard']]
        self.active=0;self.pressed=None
    def cycle(self,i,delta):
        choices=self.options[i];self.values[i]=choices[(choices.index(self.values[i])+delta)%len(choices)]
    def apply(self):return StockSetup(self.values[0],None,*self.values[1:])
    def event(self,e):
        if e.type==pygame.QUIT:return 'back'
        if e.type==pygame.WINDOWFOCUSLOST:self.pressed=None
        if e.type==pygame.KEYDOWN:
            if e.key==pygame.K_ESCAPE:return 'back'
            if e.key==pygame.K_RETURN:return self.apply()
            if e.key in (pygame.K_UP,pygame.K_DOWN):self.active=(self.active+(-1 if e.key==pygame.K_UP else 1))%4
            if e.key in (pygame.K_LEFT,pygame.K_RIGHT):self.cycle(self.active,-1 if e.key==pygame.K_LEFT else 1)
        if e.type==pygame.MOUSEBUTTONDOWN and e.button==1:self.pressed=e.pos
        if e.type==pygame.MOUSEBUTTONUP and e.button==1:
            pos=e.pos;pressed=self.pressed;self.pressed=None
            if pressed is None:return None
            def clicked(r):return r.collidepoint(pos) and r.collidepoint(pressed)
            if clicked(self.BACK):return 'back'
            if clicked(self.APPLY):return self.apply()
            if clicked(self.DEMO):return 'demo'
            for i,r in enumerate(self.ROWS):
                if clicked(r):self.active=i;self.cycle(i,-1 if pos[0]<r.centerx else 1);break
        return None
    def draw(self,screen,skin,mouse=(-1,-1)):
        skin.heading(screen,'OPTIONS','LOCAL GAME DEFAULTS')
        skin.text(screen,'SKIRMISH DEFAULTS',(50,124),22,GOLD)
        for i,(label,r) in enumerate(zip(self.LABELS,self.ROWS)):
            skin.well(screen,r)
            if i==self.active:pygame.draw.rect(screen,GOLD,r,1)
            skin.text(screen,label,(r.x+14,r.y+20),18,TEXT)
            skin.image(screen,'left',(r.x+356,r.y+18,24,24));skin.image(screen,'right',(r.right-38,r.y+18,24,24))
            skin.text(screen,self.values[i],(r.x+495,r.centery),20,TEXT,220,True)
        skin.text(screen,'Apply saves local defaults (unless disabled by CLI).',(50,505),16,MUTED,650)
        skin.well(screen,(735,112,361,402))
        skin.image(screen,self.values[0].casefold(),(740,120,350,384))
        skin.text(screen,'DEVELOPER TOOLS',(755,525),18,GOLD)
        skin.button(screen,self.DEMO,'ASSET-FREE TEST MODE',self.DEMO.collidepoint(mouse))
        skin.button(screen,self.BACK,'BACK',self.BACK.collidepoint(mouse),icon='back')
        skin.button(screen,self.APPLY,'APPLY',self.APPLY.collidepoint(mouse),accept=True)


def choose_page(model,assets,title):
    view=View(title);skin=RetailSkin(assets)
    try:
        while True:
            view.clock.tick(30)
            for e in view.events():
                action=model.event(e)
                if action is not None:return action
            model.draw(view.canvas,skin,view.point(pygame.mouse.get_pos()));view.present()
    finally:pygame.quit()

def checkpoint_reference(identity,assets,entries,missions):
    """Resolve the exact checkpoint map hash without guessing by display name."""
    from hashlib import sha256
    target=identity['map_sha256']
    if identity['stock_skirmish'] and target==sha256(b'ChronoStorm flat arena v1').hexdigest():return None
    if identity['stock_skirmish']:
        for entry in entries:
            try:
                if sha256(assets.read_map_reference(entry.reference)).hexdigest()==target:return entry.reference
            except (ValueError,OSError):continue
    else:
        for m in missions:
            if m.playable and sha256(Path(m.path).read_bytes()).hexdigest()==target:return m.path
    raise ValueError('Checkpoint map not found in installed maps or campaign directory')

def run_frontend(args,initial,engine_factory):
    from engine.asset_manager import AssetManager
    from engine.resource_layout import mount_install
    from engine.map_catalog import discover_maps
    from game.map_menu import choose_map
    from game.world.retail_checkpoint import load
    from main import run_stock_session
    from game.menu import run_menu
    notice=getattr(args,'preference_notice','');assets=AssetManager()
    try:
        mount_install(assets,args.assets,args.edition)
        entries,warnings=discover_maps(assets,args.assets,args.edition)
        while True:
            missions=discover_missions(args.campaign_dir)
            action=choose_page(MainMenu(args.edition,Path(args.stock_save_path).is_file(),notice),assets,'ChronoStorm | Main menu')
            notice=''
            if action=='quit':return
            try:
                if action=='options':
                    setting=choose_page(OptionsMenu(initial),assets,'ChronoStorm | Options')
                    if setting=='demo':run_menu(args.save_path)
                    elif isinstance(setting,StockSetup):
                        initial=setting
                        if not getattr(args,'no_preferences',True):
                            from config.preferences import save_preferences
                            save_preferences(args.preferences,initial)
                            notice='Defaults saved.' 
                elif action=='campaign':
                    while True:
                        mission=choose_page(CampaignMenu(missions,args.campaign_dir,args.edition),assets,'ChronoStorm | Campaign')
                        if not isinstance(mission,Mission):break
                        args.map_path=mission.path;args.stock_skirmish=False;args.load_stock=None
                        run_stock_session(args,initial,engine_factory,lobby=lambda *_:None)
                elif action=='skirmish':
                    selection=choose_map(entries,args.edition,warnings,assets.read_map_reference,initial,assets)
                    if selection:
                        args.map_path=selection.reference;args.stock_skirmish=True;args.load_stock=None
                        initial=selection.setup
                        run_stock_session(args,initial,engine_factory,
                            lobby=lambda a,s:choose_map(entries,a.edition,warnings,assets.read_map_reference,s,assets))
                elif action=='load':
                    checkpoint=load(args.stock_save_path);identity=checkpoint['identity']
                    if args.edition!=identity['edition']:raise ValueError('Select the checkpoint edition with --edition')
                    setup=StockSetup(**identity['setup'])
                    args.map_path=checkpoint_reference(identity,assets,entries,missions)
                    args.stock_skirmish=identity['stock_skirmish'];args.load_stock=args.stock_save_path
                    run_stock_session(args,setup,engine_factory,
                        lobby=(lambda a,s:choose_map(entries,a.edition,warnings,assets.read_map_reference,s,assets)) if args.stock_skirmish else (lambda *_:None))
            except (ValueError,OSError,RuntimeError,KeyError,TypeError,NotImplementedError,pygame.error) as exc:
                notice=(f'{args.map_path}: ' if getattr(args,'map_path',None) else '')+str(exc)+' | See logs/map-errors.jsonl';args.load_stock=None;pygame.quit()
    finally:assets.close();pygame.quit()
