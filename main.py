import argparse


def main():
    parser = argparse.ArgumentParser(description='ChronoStorm Engine')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--map', dest='map_path', help='Load a loose MAP/MPR/YRM file')
    mode.add_argument('--skirmish', action='store_true', help='Play the asset-free skirmish prototype')
    args = parser.parse_args()
    if args.skirmish:
        from game.skirmish_demo import run
        run()
    else:
        from engine.core import EngineCore
        print("Initializing ChronoStorm Engine...")
        engine = EngineCore(map_path=args.map_path)
        engine.run()


if __name__ == "__main__":
    main()
