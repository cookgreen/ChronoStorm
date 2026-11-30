"""Standalone Pygame skirmish using original geometric placeholder art."""
from types import SimpleNamespace
import pygame
from game.world.world import World
from game.world.base_controller import BaseController
from game.world.skirmish import scenario_specs, match_result, SkirmishAI
from game.world.combat import demo_weapon
from game.entities.unit import Unit
from game.entities.building import Building
from game.world.skirmish_state import MatchSettings, snapshot, save, load, restore


class PlaceholderFactory:
    def __init__(self,specs):
        self.specs = specs

    def create(self,identifier,x,y,owner):
        spec = self.specs[identifier.casefold()]
        b = Building(None,x,y,*spec.foundation)
        b.build_spec,b.owner = spec,owner
        b.max_health = b.health = 500 if spec.id=='YARD' else 250
        return b


def create_match(settings=MatchSettings()):
    world = World(18,18,None,offset_x=550,offset_y=100)
    world.player_owner = 'Player'
    specs = scenario_specs()
    factory = PlaceholderFactory(specs)
    sprite = pygame.Surface((20,30),pygame.SRCALPHA)
    pygame.draw.circle(sprite,(220,220,190),(10,5),4)
    pygame.draw.rect(sprite,(170,180,160),(5,10,10,12))
    pygame.draw.line(sprite,(210,210,210),(10,15),(19,10),3)
    pygame.draw.line(sprite,(150,150,145),(7,22),(5,29),3)
    pygame.draw.line(sprite,(150,150,145),(13,22),(15,29),3)
    shp = SimpleNamespace(frames=[sprite]*8)

    def create_unit(identifier,x,y):
        if identifier.casefold()!='rifle':
            raise KeyError(identifier)
        u = Unit(shp,x,y)
        u.weapons.append(demo_weapon())
        return u

    for owner,base,positions in [('Player',(2,2),[(5,2),(5,3),(4,5)]),
                                 ('Computer',(13,13),[(12,13),(12,14),(13,12)])]:
        world.add_building(factory.create('YARD',*base,owner))
        for cell in positions:
            unit = create_unit('RIFLE',*cell)
            unit.owner = owner
            world.add_unit(unit)
    economy = BaseController(world,specs,factory,create_unit,credits=settings.credits)
    economy.house('Computer').credits = settings.credits
    economy.ore = {cell:settings.ore_per_cell for cell in [(1,7),(2,7),(3,7),(4,7),(5,7),
                                       (12,10),(13,10),(14,10),(15,10),(16,10)] if settings.ore_per_cell > 0}
    return world,economy


def run(settings=MatchSettings(), save_path='saves/skirmish.json'):
    pygame.init()
    screen = pygame.display.set_mode((1280,800))
    pygame.display.set_caption('ChronoStorm - Stage 08 Skirmish')
    clock = pygame.time.Clock()
    font = pygame.font.SysFont('arial',18)
    large = pygame.font.SysFont('arial',48,bold=True)
    world,economy = create_match(settings)
    ai = SkirmishAI(economy,'Computer',settings.attack_size)
    result = 'playing'
    drag = None
    additive = False
    panel = pygame.Rect(1100,0,180,800)
    options = [('Power', 'POWER'),('Barracks','BARRACKS'),('Refinery','REFINERY'),
               ('Infantry','RIFLE'),('Place','place'),('Cancel building','cancel_build'),
               ('Cancel infantry','cancel_unit')]
    buttons = [(pygame.Rect(1108,190+i*48,164,42),label,action)
               for i,(label,action) in enumerate(options)]

    def label(text,pos,color=(225,225,225),style=font):
        screen.blit(style.render(str(text),True,color),pos)

    def selection_rect(pos):
        x,y=drag
        return pygame.Rect(min(x,pos[0]),min(y,pos[1]),max(1,abs(x-pos[0])),max(1,abs(y-pos[1])))

    running = True
    accumulator = 0.0
    while running:
        dt = min(.25,clock.tick(60)/1000)
        mouse = pygame.mouse.get_pos()
        for event in pygame.event.get():
            if event.type == pygame.QUIT or (event.type==pygame.KEYDOWN and event.key==pygame.K_ESCAPE):
                running=False
            elif event.type==pygame.KEYDOWN and event.key==pygame.K_F5 and result=='playing':
                try:
                    save(save_path,snapshot(world,economy,ai,settings))
                    economy.message='Checkpoint saved'
                except (OSError,ValueError,TypeError) as exc:
                    economy.message='Save failed: '+str(exc)
            elif event.type==pygame.KEYDOWN and event.key==pygame.K_F9:
                try:
                    world,economy,ai,settings=restore(load(save_path),create_match,SkirmishAI)
                    result=match_result(world,'Player','Computer')
                    economy.message='Checkpoint loaded'
                    drag=None
                    accumulator=0.0
                except (OSError,ValueError,TypeError,KeyError,IndexError,OverflowError) as exc:
                    economy.message='Load failed: '+str(exc)
            elif event.type==pygame.KEYDOWN and event.key==pygame.K_r and result!='playing':
                world,economy=create_match(settings)
                ai=SkirmishAI(economy,'Computer',settings.attack_size)
                result='playing'
                drag=None
                accumulator=0.0
            elif result=='playing' and event.type==pygame.MOUSEBUTTONDOWN:
                if panel.collidepoint(event.pos):
                    if event.button==1:
                        for rect,_,action in buttons:
                            if not rect.collidepoint(event.pos):
                                continue
                            if action=='place':
                                economy.placing=economy.player.ready_building() is not None
                            elif action=='cancel_build':
                                economy.cancel('building')
                            elif action=='cancel_unit':
                                economy.cancel('infantry')
                            else:
                                economy.enqueue(action)
                elif event.button==1:
                    if economy.placing:
                        economy.place(world.map.screen_to_grid(*event.pos))
                    else:
                        drag=event.pos
                        additive=bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)
                elif event.button==3:
                    if economy.placing:
                        economy.placing=False
                    else:
                        world.command_at(event.pos)
            elif event.type==pygame.MOUSEBUTTONUP and event.button==1:
                if result=='playing' and drag is not None and not panel.collidepoint(event.pos):
                    rect=selection_rect(event.pos)
                    if max(rect.width,rect.height)>=5:
                        world.select_rect(rect,additive)
                    else:
                        world.select_at(event.pos,additive)
                drag=None
            elif event.type==pygame.WINDOWFOCUSLOST:
                drag=None
        if result=='playing':
            accumulator += dt
            while accumulator>=.05:
                world.update(mouse,panel.collidepoint(mouse),.05)
                economy.update(.05)
                ai.update(.05)
                result=match_result(world,'Player','Computer')
                accumulator-=.05
                if result!='playing':
                    drag=None
                    break
        screen.fill((23,34,28))
        world.draw(screen)
        for cell in economy.ore:
            sx,sy=world.map.grid_to_screen(*cell)
            pygame.draw.circle(screen,(220,185,60),(int(sx),int(sy)),5)
        for b in world.buildings:
            sx,sy=world.map.grid_to_screen(b.grid_x,b.grid_y)
            label(b.build_spec.id,(int(sx)-20,int(sy)-42),
                  (75,180,255) if b.owner=='Player' else (245,95,95))
        spec=economy.player.ready_building()
        if economy.placing and spec and not panel.collidepoint(mouse):
            cell=world.map.screen_to_grid(*mouse)
            color=(60,230,90) if economy.valid_placement(cell) else (240,70,70)
            if world.map.contains(cell):
                for dx in range(spec.foundation[0]):
                    for dy in range(spec.foundation[1]):
                        sx,sy=world.map.grid_to_screen(cell[0]+dx,cell[1]+dy)
                        pygame.draw.polygon(screen,color,[(sx,sy-15),(sx+30,sy),(sx,sy+15),(sx-30,sy)],2)
        if drag is not None:
            pygame.draw.rect(screen,(100,255,100),selection_rect(mouse),1)
        pygame.draw.rect(screen,(39,43,47),panel)
        label('SKIRMISH',(1110,14))
        h=economy.player
        label(f'Credits: {h.credits}',(1110,48))
        label(f'Power: {h.power_output}/{h.power_drain}',(1110,76))
        label(f'Units: {sum(u.owner==h.name for u in world.units)}',(1110,104))
        label(f'Ore: {sum(economy.ore.values())}',(1110,132))
        for rect,title,action in buttons:
            pygame.draw.rect(screen,(70,80,90),rect,border_radius=4)
            spec=economy.specs.get(action.casefold())
            if spec:
                title+=f' {spec.cost}'
            label(title,(rect.x+8,rect.y+10))
        for i,category in enumerate(('building','infantry')):
            q=h.queues[category]
            label(f'{category}: {int(q[0].progress*100)}%' if q else category+': idle',(1110,550+i*28))
        label(economy.message,(12,760))
        label('Left drag: select | Right click: move/attack | F5 save | F9 load | Esc quit',(12,12))
        if result!='playing':
            shade=pygame.Surface(screen.get_size(),pygame.SRCALPHA)
            shade.fill((0,0,0,175))
            screen.blit(shade,(0,0))
            text=large.render(result.upper(),True,(240,240,240))
            screen.blit(text,text.get_rect(center=(640,350)))
            label('R: restart    Esc: quit',(530,420))
        pygame.display.flip()
    pygame.quit()
