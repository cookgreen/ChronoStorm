import argparse


def stock_lobby(args, initial):
    from engine.map_catalog import load_catalog
    from game.map_menu import choose_map
    from engine.asset_manager import AssetManager
    from engine.resource_layout import mount_install
    entries, warnings = load_catalog(args.assets, args.edition)
    for warning in warnings:
        print('Warning:', warning)
    if not entries:
        print('No playable map headers found in multiplayer MIX archives.')
        return None
    assets = AssetManager()
    try:
        mount_install(assets, args.assets, args.edition)
        return choose_map(entries,args.edition,warnings,assets.read_map_reference,initial,assets)
    finally:
        assets.close()


def run_stock_session(args, setup, engine_factory, lobby=stock_lobby):
    """Rematches reuse settings; lobby choices replace map and settings."""
    while True:
        from engine.map_diagnostics import record_failure
        try:
            engine = engine_factory(map_path=args.map_path,edition=args.edition,asset_dir=args.assets,
                stock_skirmish=args.stock_skirmish,credits=setup.credits,music=args.music,setup=setup)
        except Exception as exc:
            record_failure(args.map_path,args.edition,setup,exc,'initialize')
            raise
        try:
            if hasattr(args,'stock_save_path'):
                engine.stock_save_path=args.stock_save_path
            if getattr(args,'load_stock',None):
                from game.world.retail_checkpoint import load, restore
                restore(engine,load(args.load_stock))
                args.load_stock=None
            action = engine.run()
        except Exception as exc:
            record_failure(args.map_path,args.edition,setup,exc,'runtime')
            raise
        finally:
            engine.close()
        if action == 'rematch':
            continue
        if action != 'lobby' or not args.stock_skirmish:
            return
        selection = lobby(args,setup)
        if selection is None:
            return
        args.map_path = selection.reference
        setup = selection.setup
        args.stock_skirmish = True


def main():
    parser = argparse.ArgumentParser(description='ChronoStorm Engine')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--map', dest='map_path', help='Load a loose MAP/MPR/YRM file')
    mode.add_argument('--skirmish', action='store_true', help='Play the asset-free skirmish prototype')
    mode.add_argument('--menu', action='store_true', help='Open original-element main menu')
    mode.add_argument('--demo-menu', action='store_true', help='Open asset-free prototype setup')
    parser.add_argument('--campaign-dir', default='campaigns', help='Directory of custom mission maps')
    mode.add_argument('--list-maps',action='store_true',help='List maps from original multiplayer MIX archives')
    mode.add_argument('--map-menu',action='store_true',help='Choose an original multiplayer map graphically')
    parser.add_argument('--faction',choices=['Soviet','Allied'])
    parser.add_argument('--spawn',type=int,help='Original waypoint ID (0..7)')
    parser.add_argument('--opponents',type=int,help='Number of CPU opponents (1..7)')
    parser.add_argument('--stock-skirmish',action='store_true',help='Start original-art factions at two map waypoints')
    parser.add_argument('--extended',action='store_true',help='Enable vehicles, transport and fog in skirmish')
    parser.add_argument('--music',help='Optional actual WAV/OGG filename from game assets')
    parser.add_argument('--edition',choices=['ra2','yr'],default='ra2')
    parser.add_argument('--assets',default='assets/mix',help='Original game MIX directory')
    parser.add_argument('--credits',type=int,help='Starting credits per skirmish side')
    parser.add_argument('--difficulty',choices=['easy','normal','hard'])
    parser.add_argument('--ore',type=int,default=400,help='Ore per deposit in skirmish')
    parser.add_argument('--save-path',default='saves/skirmish.json')
    parser.add_argument('--stock-save-path',default='saves/stock.json',
                        help='Retail checkpoint destination (F5)')
    parser.add_argument('--load-stock',help='Restore a retail checkpoint using the same --map and --assets')
    parser.add_argument('--preferences',default='saves/preferences.json',help='Local frontend defaults file')
    parser.add_argument('--no-preferences',action='store_true',help='Ignore local defaults and do not save them')
    args = parser.parse_args()
    from game.world.stock_setup import StockSetup
    defaults=StockSetup(credits=2500)
    args.preference_notice=''
    if args.menu and not args.stock_skirmish and not args.no_preferences:
        from config.preferences import load_preferences
        try:
            defaults=load_preferences(args.preferences) or defaults
        except (ValueError,OSError,TypeError) as exc:
            args.preference_notice='Preferences ignored: '+str(exc)
    for name in ('faction','opponents','credits','difficulty'):
        if getattr(args,name) is None:
            setattr(args,name,getattr(defaults,name))
    if args.load_stock and (args.skirmish or args.menu or args.demo_menu or args.list_maps or args.map_menu):
        parser.error('--load-stock requires direct retail map or flat-arena mode')
    setup=None
    if args.list_maps or args.map_menu or (args.menu and args.stock_skirmish):
        from engine.map_catalog import load_catalog
        entries,warnings=load_catalog(args.assets,args.edition)
        for warning in warnings: print('Warning:',warning)
        if args.list_maps:
            for i,m in enumerate(entries,1):
                print(f'{i:3}  {m.name} | {m.min_players}-{m.max_players}P | {m.width}x{m.height} | {m.theater} | {m.filename or m.reference} | {m.archive} | {m.reference}')
            print(f'{len(entries)} maps found')
            return
        if not entries: parser.exit(1,'No playable map headers found in multiplayer MIX archives.\\n')
        from game.map_menu import choose_map
        from game.world.stock_setup import StockSetup
        from engine.asset_manager import AssetManager
        from engine.resource_layout import mount_install
        try:
            initial=StockSetup(args.faction,args.spawn,args.opponents,args.credits,args.difficulty)
        except ValueError as exc: parser.error(str(exc))
        assets=AssetManager()
        try:
            mount_install(assets,args.assets,args.edition)
            selection=choose_map(entries,args.edition,warnings,assets.read_map_reference,initial,assets)
        finally: assets.close()
        if selection is None: return
        args.map_path=selection.reference
        setup=selection.setup
        args.stock_skirmish=True
        args.menu=False
    if args.menu:
        from game.retail_frontend import run_frontend
        from game.world.stock_setup import StockSetup
        from engine.core import EngineCore
        try:
            initial=StockSetup(args.faction,args.spawn,args.opponents,args.credits,args.difficulty)
            run_frontend(args,initial,EngineCore)
        except (ValueError,OSError) as exc: parser.error(str(exc))
    elif args.demo_menu:
        from game.menu import run_menu
        run_menu(args.save_path)
    elif args.skirmish:
        from game.skirmish_demo import run
        from game.world.skirmish_state import MatchSettings
        try:
            settings = MatchSettings(args.credits,{'easy':8,'normal':5,'hard':3}[args.difficulty],args.ore,args.extended)
        except ValueError as exc:
            parser.error(str(exc))
        run(settings,args.save_path)
    else:
        from engine.core import EngineCore
        print("Initializing ChronoStorm Engine...")
        from game.world.stock_setup import StockSetup
        try:
            if args.load_stock:
                from game.world.retail_checkpoint import load
                identity=load(args.load_stock)['identity']
                setup=StockSetup(**identity['setup'])
                if args.edition!=identity['edition']:
                    raise ValueError('Select the checkpoint edition with --edition')
                args.stock_skirmish=identity['stock_skirmish']
            else:
                setup=setup or StockSetup(args.faction,args.spawn,args.opponents,args.credits,args.difficulty)
        except (ValueError,OSError,KeyError,TypeError) as exc: parser.error(str(exc))
        run_stock_session(args,setup,EngineCore)


if __name__ == "__main__":
    main()
