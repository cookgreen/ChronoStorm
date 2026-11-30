import argparse


def main():
    parser = argparse.ArgumentParser(description='ChronoStorm Engine')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--map', dest='map_path', help='Load a loose MAP/MPR/YRM file')
    mode.add_argument('--skirmish', action='store_true', help='Play the asset-free skirmish prototype')
    mode.add_argument('--menu', action='store_true', help='Open graphical skirmish setup')
    parser.add_argument('--stock-skirmish',action='store_true',help='Start original-art factions at two map waypoints')
    parser.add_argument('--extended',action='store_true',help='Enable vehicles, transport and fog in skirmish')
    parser.add_argument('--music',help='Optional actual WAV/OGG filename from game assets')
    parser.add_argument('--edition',choices=['ra2','yr'],default='ra2')
    parser.add_argument('--assets',default='assets/mix',help='Original game MIX directory')
    parser.add_argument('--credits',type=int,default=2500,help='Starting credits per skirmish side')
    parser.add_argument('--difficulty',choices=['easy','normal','hard'],default='normal')
    parser.add_argument('--ore',type=int,default=400,help='Ore per deposit in skirmish')
    parser.add_argument('--save-path',default='saves/skirmish.json')
    args = parser.parse_args()
    if args.menu:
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
        engine = EngineCore(map_path=args.map_path,edition=args.edition,asset_dir=args.assets,
            stock_skirmish=args.stock_skirmish,credits=args.credits,attack_size={'easy':8,'normal':5,'hard':3}[args.difficulty],music=args.music)
        engine.run()


if __name__ == "__main__":
    main()
