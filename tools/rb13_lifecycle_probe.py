"""RB13 original-resource input, checkpoint and preference acceptance."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import pygame

from engine.core import EngineCore
from game.world.stock_setup import StockSetup
from game.world.retail_checkpoint import load,restore
from config.preferences import load_preferences
from game.retail_frontend import run_frontend,MainMenu,OptionsMenu
from game.ui.retail_skin import View,RetailSkin

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True)
    p.add_argument('--output',required=True)
    args=p.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    ref='mix:multi.mix:97D325A0'
    setup=StockSetup(credits=10000)
    checks=[]
    def verify(name,ok):
        if not ok:raise AssertionError(name)
        checks.append(name)
    def launch():
        return EngineCore(map_path=ref,asset_dir=args.assets,stock_skirmish=True,setup=setup)
    def events(*items):
        for event in items:pygame.event.post(event)
        e.handle_events()
    def key(k):events(pygame.event.Event(pygame.KEYDOWN,key=k,mod=0))
    def mouse(typ,pos):return pygame.event.Event(typ,pos=pos,button=1)
    with TemporaryDirectory() as folder:
        save_path=Path(folder)/'stock.json'
        e=launch()
        try:
            e.stock_save_path=str(save_path)
            key(pygame.K_p)
            verify('keyboard_pause',e.match.paused)
            e.draw((0,0));pygame.image.save(e.screen,out/'pause.png')
            verify('original_overlay_skin',len(e.match_overlay.skin.images)==17 and not e.match_overlay.skin.errors)
            pos=e.match_overlay.layout(e.screen.get_size(),e.match)[1]['surrender'].center
            events(mouse(pygame.MOUSEBUTTONDOWN,pos))
            verify('surrender_waits_for_release',e.match.paused and e.result=='playing')
            events(pygame.event.Event(pygame.WINDOWFOCUSLOST),mouse(pygame.MOUSEBUTTONUP,pos))
            verify('focus_loss_cancels_surrender',e.result=='playing')
            key(pygame.K_F5)
            verify('paused_checkpoint_written',save_path.is_file())
            e.draw((0,0));pygame.image.save(e.screen,out/'pause_saved.png')
        finally:e.close()
        e=launch()
        try:
            restore(e,load(save_path))
            verify('checkpoint_restores_pause',e.match.paused)
            pos=e.match_overlay.layout(e.screen.get_size(),e.match)[1]['resume'].center
            events(mouse(pygame.MOUSEBUTTONDOWN,pos),mouse(pygame.MOUSEBUTTONUP,pos))
            verify('resume_release',e.match.active)
            before=e.match.elapsed;e.update(.1,(0,0),True)
            verify('resume_advances_simulation',e.match.elapsed>before)
            key(pygame.K_p)
            pos=e.match_overlay.layout(e.screen.get_size(),e.match)[1]['surrender'].center
            events(mouse(pygame.MOUSEBUTTONDOWN,pos),mouse(pygame.MOUSEBUTTONUP,pos))
            verify('surrender_debrief',e.result=='defeat' and not e.match.active)
            e.draw((0,0));pygame.image.save(e.screen,out/'defeat.png')
            pos=e.match_overlay.layout(e.screen.get_size(),e.match)[1]['rematch'].center
            events(mouse(pygame.MOUSEBUTTONDOWN,pos),mouse(pygame.MOUSEBUTTONUP,pos))
            verify('rematch_request',e.exit_action=='rematch' and not e.running)
        finally:e.close()
        # Drive the actual options model with keyboard events within the real
        # frontend dispatcher, then read preferences from a fresh load.
        preferences=Path(folder)/'preferences.json'
        frontend_args=SimpleNamespace(assets=args.assets,edition='ra2',campaign_dir=folder,
            stock_save_path=save_path,save_path=Path(folder)/'demo.json',
            preferences=preferences,no_preferences=False,preference_notice='')
        count=0
        def page(model,assets,title):
            nonlocal count
            count+=1
            if isinstance(model,MainMenu):
                return 'options' if count==1 else 'quit'
            assert isinstance(model,OptionsMenu)
            view=View(title);skin=RetailSkin(assets)
            try:
                model.event(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_RIGHT))
                model.draw(view.canvas,skin)
                pygame.image.save(view.canvas,out/'options.png')
                return model.event(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_RETURN))
            finally:pygame.quit()
        with patch('game.retail_frontend.choose_page',side_effect=page):
            run_frontend(frontend_args,setup,EngineCore)
        saved=load_preferences(preferences)
        verify('frontend_preferences_persist',saved.faction=='Allied' and saved.credits==10000)
        # Verify actual CLI precedence without launching a second blocking menu.
        import main as entry
        with patch('sys.argv',['main.py','--menu','--preferences',str(preferences),'--credits','5000']),patch('game.retail_frontend.run_frontend') as runner:
            entry.main()
            selected=runner.call_args.args[1]
            verify('cli_overrides_saved_defaults',selected.faction=='Allied' and selected.credits==5000)
        with patch('sys.argv',['main.py','--menu','--preferences',str(preferences),'--no-preferences']),patch('game.retail_frontend.run_frontend') as runner:
            entry.main()
            verify('no_preferences_uses_builtin_defaults',runner.call_args.args[1]==StockSetup(credits=2500))
    report=dict(status='passed',checks=checks,scope='real RA2 assets, scripted Pygame events, fresh EngineCore restore, frontend option events and CLI precedence')
    (out/'lifecycle.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report))

if __name__=='__main__':main()
