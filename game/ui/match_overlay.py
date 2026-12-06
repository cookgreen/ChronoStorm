"""Retail-skinned pause and debrief; mouse actions commit on release."""
import pygame
from game.world.stock_setup import owner_color
from game.ui.retail_skin import RetailSkin, GOLD, TEXT, MUTED

LABELS = {
    'resume': 'RESUME [P]', 'surrender': 'SURRENDER [S]',
    'rematch': 'REMATCH [R]', 'lobby': 'LOBBY [L]', 'quit': 'EXIT [Q]',
}
KEYS = {
    pygame.K_ESCAPE: 'resume', pygame.K_p: 'resume',
    pygame.K_s: 'surrender', pygame.K_r: 'rematch',
    pygame.K_l: 'lobby', pygame.K_q: 'quit',
}

class MatchOverlay:
    def __init__(self, assets=None):
        self.assets = assets
        self.skin = None
        self.pressed = None

    def cancel_pointer(self):
        self.pressed = None

    def layout(self, size, session):
        width, height = size
        choices = session.choices()
        rows = len(session.opponents) + 1 if session.result != 'playing' else 0
        panel_w = max(1,min(700,width-20))
        panel_h = max(1,min(height-20,190+rows*26))
        panel = pygame.Rect(0,0,panel_w,panel_h)
        panel.center = (width//2,height//2)
        buttons = {}
        count = len(choices)
        for i,action in enumerate(choices):
            left=panel.left+12+i*(panel.width-24)//count
            right=panel.left+12+(i+1)*(panel.width-24)//count
            buttons[action]=pygame.Rect(left,panel.bottom-50,max(1,right-left-5),38)
        return panel,buttons

    def event(self,event,size,session):
        if event.type == pygame.WINDOWFOCUSLOST:
            self.cancel_pointer()
        elif event.type == pygame.KEYDOWN:
            self.cancel_pointer()
            action=KEYS.get(event.key)
            if action: return session.choose(action)
        elif event.type in (pygame.MOUSEBUTTONDOWN,pygame.MOUSEBUTTONUP) and event.button==1:
            _,buttons=self.layout(size,session)
            action=next((a for a,r in buttons.items() if r.collidepoint(event.pos)),None)
            if event.type==pygame.MOUSEBUTTONDOWN:
                self.pressed=action
            else:
                pressed=self.pressed
                self.cancel_pointer()
                if action and action==pressed: return session.choose(action)
        return False

    def draw(self,surface,session,world,economy):
        if self.skin is None:
            self.skin=RetailSkin(self.assets)
        skin=self.skin
        panel,buttons=self.layout(surface.get_size(),session)
        shade=pygame.Surface(surface.get_size(),pygame.SRCALPHA)
        shade.fill((0,0,0,155));surface.blit(shade,(0,0))
        skin.texture(surface,'panel',panel,True)
        skin.well(surface,panel.inflate(-14,-14))
        title='PAUSED' if session.paused else session.result.upper()
        skin.text(surface,title,(panel.x+20,panel.y+14),32,GOLD,panel.w-40)
        seconds=int(session.elapsed)
        skin.text(surface,f'Battle time  {seconds//60:02}:{seconds%60:02}',
                  (panel.x+20,panel.y+56),18,TEXT,panel.w-40)
        skin.texture(surface,'divider',(panel.x+20,panel.y+83,panel.w-40,4))
        if session.result!='playing':
            for x,label in ((.03,'HOUSE'),(.36,'UNITS'),(.55,'BUILDINGS'),(.79,'CREDITS')):
                skin.text(surface,label,(panel.x+int(panel.w*x),panel.y+95),14,GOLD)
            for i,(owner,units,buildings,credits) in enumerate(session.scoreboard(world,economy)):
                y=panel.y+119+i*26
                skin.text(surface,owner,(panel.x+20,y),16,owner_color(owner) or TEXT,int(panel.w*.31))
                for x,value in ((.36,units),(.55,buildings),(.79,credits)):
                    skin.text(surface,value,(panel.x+int(panel.w*x),y),16,TEXT)
        else:
            message=str(getattr(economy,'message',''))
            skin.text(surface,message if message.startswith('Checkpoint ') else 'F5: save checkpoint',
                      (panel.x+20,panel.y+102),16,MUTED,panel.w-40)
        mouse=pygame.mouse.get_pos()
        for action,rect in buttons.items():
            skin.button(surface,rect,LABELS[action],rect.collidepoint(mouse),
                        accept=action in ('resume','rematch'),pressed=self.pressed==action)
