import argparse
from engine.core import EngineCore


def main():
    parser = argparse.ArgumentParser(description='ChronoStorm Engine')
    parser.add_argument('--map', dest='map_path', help='Load a loose MAP/MPR/YRM file')
    args = parser.parse_args()
    print("Initializing ChronoStorm Engine...")
    engine = EngineCore(map_path=args.map_path)
    engine.run()


if __name__ == "__main__":
    main()
