"""Keyboard/mouse skirmish setup. No proprietary resources needed."""
from game.world.skirmish_state import MatchSettings
import pygame
from engine.font_manager import get_font

def run_menu(save_path):
    from game.skirmish_demo import run
    pygame.init()
    screen=pygame.display.set_mode((800,560))
    pygame.display.set_caption('ChronoStorm | Main Menu')
    clock=pygame.time.Clock()
    title=get_font('arial',46,bold=True)
    font=get_font('arial',24)
    small=get_font('arial',17)
    values=[2500,5,400,True]
    options=[list(range(500,20001,500)),[8,5,3],list(range(0,2001,100)),[False,True]]
    labels=['Starting credits','AI difficulty','Ore per deposit','Extended battle']
    def text(s,x,y,f=font,color=(220,230,232)):
        screen.blit(f.render(str(s),True,color),(x,y))
    def change(i,delta):
        choices=options[i]
        values[i]=choices[(choices.index(values[i])+delta)%len(choices)]
    active=0
    rows=[pygame.Rect(100,165+i*65,600,54) for i in range(4)]
    start=pygame.Rect(100,448,290,55)
    quit_rect=pygame.Rect(410,448,290,55)
    while True:
        clock.tick(30)
        for event in pygame.event.get():
            if event.type==pygame.QUIT or (event.type==pygame.KEYDOWN and event.key==pygame.K_ESCAPE):
                pygame.quit();return
            if event.type==pygame.KEYDOWN:
                if event.key==pygame.K_UP: active=(active-1)%4
                elif event.key==pygame.K_DOWN: active=(active+1)%4
                elif event.key==pygame.K_LEFT: change(active,-1)
                elif event.key==pygame.K_RIGHT: change(active,1)
                elif event.key==pygame.K_RETURN:
                    pygame.quit()
                    run(MatchSettings(*values),save_path)
                    return
            if event.type==pygame.MOUSEBUTTONDOWN and event.button==1:
                if start.collidepoint(event.pos):
                    pygame.quit()
                    run(MatchSettings(*values),save_path)
                    return
                if quit_rect.collidepoint(event.pos):
                    pygame.quit();return
                for i,r in enumerate(rows):
                    if r.collidepoint(event.pos):
                        active=i
                        change(i,-1 if event.pos[0]<r.centerx else 1)
        screen.fill((21,29,33))
        text('CHRONOSTORM',96,48,title)
        text('ALPHA  /  SKIRMISH SETUP',100,108,small,(116,185,190))
        for i,r in enumerate(rows):
            pygame.draw.rect(screen,(47,70,73) if active==i else (37,47,53),r,border_radius=5)
            text(labels[i],r.x+15,r.y+12)
            value=values[i]
            if i==1: value={8:'Easy',5:'Normal',3:'Hard'}[value]
            if i==3: value='On' if value else 'Off'
            text('<  '+str(value)+'  >',r.x+370,r.y+12)
        pygame.draw.rect(screen,(40,106,99),start,border_radius=5)
        pygame.draw.rect(screen,(62,72,77),quit_rect,border_radius=5)
        text('START BATTLE',start.x+48,start.y+14)
        text('EXIT',quit_rect.x+115,quit_rect.y+14)
        text('Arrow keys / click  |  Enter to start  |  Esc to exit',100,524,small)
        pygame.display.flip()
