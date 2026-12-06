"""Headless render and event probe on user-owned RA2 UI resources."""
import argparse,json,tempfile
from pathlib import Path
import pygame
from engine.asset_manager import AssetManager
from engine.resource_layout import mount_install
from engine.map_catalog import discover_maps
from game.ui.retail_skin import View,RetailSkin,ELEMENTS
from game.map_menu import Lobby,Selection
from game.retail_frontend import MainMenu,CampaignMenu,OptionsMenu,discover_missions
from game.world.stock_setup import StockSetup
from tools.rb121_campaign_checkpoint import SCRIPT

def click(model,rect):
    pos=rect.center
    model.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=pos))
    return model.event(pygame.event.Event(pygame.MOUSEBUTTONUP,button=1,pos=pos))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True);p.add_argument('--output',required=True)
    args=p.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    assets=AssetManager();mount_install(assets,args.assets,'ra2')
    view=View('RB12.2 UI acceptance');skin=RetailSkin(assets)
    try:
        assert len(skin.images)==len(ELEMENTS),skin.errors
        main=MainMenu(has_save=False)
        main.draw(view.canvas,skin);view.present();pygame.image.save(view.canvas,str(out/'main_menu.png'))
        assert click(main,main.BUTTONS[2][2]) is None
        assert click(main,main.BUTTONS[0][2])=='campaign'
        assert click(main,main.BUTTONS[1][2])=='skirmish'
        assert click(main,main.BUTTONS[3][2])=='options'
        settings=OptionsMenu(StockSetup())
        settings.event(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_RIGHT))
        assert click(settings,settings.APPLY).faction=='Allied'
        settings.draw(view.canvas,skin);view.present();pygame.image.save(view.canvas,str(out/'options_menu.png'))
        entries,warnings=discover_maps(assets,args.assets,'ra2')
        lobby=Lobby(entries,'ra2',warnings,assets.read_map_reference,StockSetup())
        lobby.index=next(i for i,m in enumerate(lobby.rows) if m.reference=='mix:multi.mix:97D325A0');lobby.refresh()
        assert lobby.launch()
        lobby.draw(view.canvas,skin);view.present();pygame.image.save(view.canvas,str(out/'skirmish_lobby.png'))
        selected=lobby.current.reference
        lobby.event(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_DOWN))
        assert lobby.current.reference!=selected
        lobby.index=next(i for i,m in enumerate(lobby.rows) if m.reference==selected);lobby.refresh()
        before=lobby.values[0];click(lobby,lobby.SETTINGS[0]);assert lobby.values[0]!=before
        selection=click(lobby,lobby.START);assert isinstance(selection,Selection)
        assert selection.setup.faction==lobby.values[0]
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            raw=assets.read_map_reference('mix:multi.mix:97D325A0')
            (folder/'test_mission.map').write_bytes(raw+SCRIPT+b'\n[Basic]\nName=Operation Relay (QA mission)\n[ChronoStormScenario]\nFaction=Allied\nBriefing=Hold the position until the relay activates. This is a custom QA mission, not a stock campaign.\n')
            (folder/'native_read_only.map').write_bytes(b'[Basic]\nName=Native mission (read-only)\n[Map]\nTheater=TEMPERATE\n')
            missions=discover_missions(folder);assert len(missions)==2 and sum(m.playable for m in missions)==1
            campaign=CampaignMenu(missions,'campaigns')
            assert campaign.start() is None
            click(campaign,campaign.FILTERS[1][1]);assert campaign.start()
            campaign.draw(view.canvas,skin);view.present();pygame.image.save(view.canvas,str(out/'campaign_menu.png'))
            mission=click(campaign,campaign.START);assert mission.playable
            # Actual engine launch through the menu selections; no replacement art.
            from engine.core import EngineCore
            pygame.quit()
            e=EngineCore(map_path=mission.path,asset_dir=args.assets,stock_skirmish=False,setup=StockSetup())
            try:
                for _ in range(40):
                    e.update(.1,(0,0),True)
                    if e.result!='playing':break
                assert e.result=='victory'
                e.draw((0,0));pygame.image.save(e.screen,str(out/'campaign_victory.png'))
            finally:e.close()
        e=EngineCore(map_path=selection.reference,asset_dir=args.assets,stock_skirmish=True,setup=selection.setup)
        try:
            for _ in range(20):e.update(.05,(0,0),True)
            e.draw((0,0));pygame.image.save(e.screen,str(out/'skirmish_launch.png'))
            assert e.stock_skirmish and e.game_world.player_owner==selection.setup.faction
        finally:e.close()
        report=dict(status='pass',elements=skin.provenance,missing=skin.errors,map_records=len(entries),
                    mission='custom QA mission victory',skirmish_reference=selection.reference,
                    skirmish_faction=selection.setup.faction,events='mouse down/up, keyboard navigation, filters, faction selection, launch')
        (out/'ui_probe_report.json').write_text(json.dumps(report,indent=2))
        print('RB122_UI_PASS',json.dumps(report))
    finally:assets.close();pygame.quit()
if __name__=='__main__':main()
