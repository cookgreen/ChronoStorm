"""Inspect a loose original map using ChronoStorm's RB01 parser."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from parsers.map_parser import MapData
from parsers.map_cells import EMPTY_OVERLAY


def inspect(path):
    m = MapData.from_file(path)
    return {'path': str(path), 'name': m.name, 'theater': m.theater,
            'size': m.size, 'local_size': m.local_size, 'origin': m.origin,
            'tiles': len(m.tiles), 'duplicate_tiles': m.duplicate_tiles,
            'outside_whole_diamond': sum(not m.inside_map_diamond(*c) for c in m.tiles),
            'clear_sentinel_records': sum(i == 65535 for i,s in m.serialized_tiles.values()),
            'iso_trailer_hex': m.iso_trailer.hex(),
            'overlay_type_plane_present': m.overlay_planes.types is not None,
            'overlay_data_plane_present': m.overlay_planes.data is not None,
            'nonempty_overlay_storage': m.overlay_planes.nonempty_count(),
            'nonempty_overlay_on_terrain': sum(v != EMPTY_OVERLAY for v in m.overlays.values()),
            'waypoints': m.waypoints, 'diagnostics': m.diagnostics}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('maps', nargs='+', type=Path)
    args = parser.parse_args()
    reports=[]; failed=False
    for path in args.maps:
        try: reports.append(inspect(path))
        except (ValueError, OSError, RuntimeError) as exc:
            reports.append({'path':str(path),'error':str(exc)})
            failed=True
    print(json.dumps(reports, ensure_ascii=False, indent=2))
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
