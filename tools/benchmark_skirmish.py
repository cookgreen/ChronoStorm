"""Headless smoke/benchmark using actual game systems, not fake world fixtures."""
import argparse
import os
import json
from time import perf_counter
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT','1')
import pygame
from game.skirmish_demo import create_match
from game.world.skirmish import SkirmishAI,match_result
from game.world.skirmish_state import MatchSettings

def render_frame(surface, world):
    """Clear the target exactly as the interactive demo does."""
    surface.fill((23, 34, 28))
    world.draw(surface)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--steps',type=int,default=2400)
    p.add_argument('--screenshot',default='')
    args=p.parse_args()
    if not 1<=args.steps<=20000: p.error('steps must be 1..20000')
    pygame.init()
    surface=pygame.display.set_mode((1280,800))
    world,economy=create_match(MatchSettings(5000,5,400,True))
    ais=[SkirmishAI(economy,owner) for owner in ('Player','Computer')]
    started=perf_counter(); peak=0; result='playing';ticks=0
    try:
        for ticks in range(1,args.steps+1):
            world.update((0,0),True,.05)
            economy.update(.05)
            for ai in ais: ai.update(.05)
            peak=max(peak,len(world.units))
            if ticks%20==0: render_frame(surface, world)
            result=match_result(world,'Player','Computer')
            if result!='playing': break
        render_frame(surface, world)
        if args.screenshot: pygame.image.save(surface,args.screenshot)
        seconds=perf_counter()-started
        print(json.dumps(dict(simulated_seconds=ticks*.05,wall_seconds=round(seconds,3),
            simulation_steps_per_second=round(ticks/max(seconds,1e-9),2),
            peak_units=peak,remaining_units=len(world.units),
            casualties=world.casualties,destroyed_buildings=world.destroyed_buildings,
            result=result),indent=2))
    finally: pygame.quit()

if __name__=='__main__': main()
