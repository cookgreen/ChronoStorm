import argparse


def main():
    parser = argparse.ArgumentParser(description='ChronoStorm Engine')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--map', dest='map_path', help='Load a loose MAP/MPR/YRM file')
    mode.add_argument('--skirmish', action='store_true', help='Play the asset-free skirmish prototype')
    parser.add_argument('--credits',type=int,default=2500,help='Starting credits per skirmish side')
    parser.add_argument('--difficulty',choices=['easy','normal','hard'],default='normal')
    parser.add_argument('--ore',type=int,default=400,help='Ore per deposit in skirmish')
    parser.add_argument('--save-path',default='saves/skirmish.json')
    args = parser.parse_args()
    if args.skirmish:
        from game.skirmish_demo import run
        from game.world.skirmish_state import MatchSettings
        try:
            settings = MatchSettings(args.credits,{'easy':8,'normal':5,'hard':3}[args.difficulty],args.ore)
        except ValueError as exc:
            parser.error(str(exc))
        run(settings,args.save_path)
    else:
        from engine.core import EngineCore
        print("Initializing ChronoStorm Engine...")
        engine = EngineCore(map_path=args.map_path)
        engine.run()


if __name__ == "__main__":
    main()
