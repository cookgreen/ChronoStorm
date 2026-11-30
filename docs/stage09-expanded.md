# Stage 09 expansion — six remaining workstreams

## Launch

```sh
pip install pygame
python main.py --menu
python main.py --skirmish --extended --credits 5000
```

The menu configures starting credits, difficulty, ore and expanded mode.
Classic skirmish remains available without --extended. Extended mode has
a vehicle factory, tanks, harvesters, cargo transport, fog and a minimap.
Build power, barracks/refinery and vehicle factory, then produce vehicles.
Harvesters automatically seek reachable ore, collect up to 200 credits of
cargo and return to a free adjacent refinery cell. Credits arrive only on
delivery. No passive refinery income in this mode. F5/F9 checkpoints retain
vehicle types, cargo, exploration and queues. Synthetic vehicle art is
geometric, not original VXL art.

## Original data path

```sh
pip install pygame pycryptodome
python main.py --edition ra2 --assets "path/to/game" --map "path/to/map.mpr"
python main.py --edition yr --assets "path/to/game" --map "path/to/map.yrm"
```

Archive discovery is case insensitive and attempts base and expansion
layers in order. YR selects rulesmd.ini and artmd.ini. UnitFactory can
instantiate VXL bodies with corresponding HVA data for original map units.
The bounded VXL/HVA parser supports named limbs, span geometry, bounds,
normals indices, multiple HVA matrices and approximate orthographic
projection. Pygame currently caches eight static facings using HVA frame
zero; no independent turret/barrel articulation, normal lighting,
authentic remapping, or per-pixel depth rasterization. Stock asset
compatibility is not verified; original startup still expects the
existing demo SHP/palette assets. This does not implement full RA2/YR
campaigns, original map ore mining or complete original rules semantics.

Format reference: https://github.com/tcrs/ra2ff/blob/master/ra2ff.txt

## Visibility and radar

Current visibility and remembered explored cells are stored separately.
Player fog hides unseen entities and excludes them from direct clicking.
The minimap shows friendly and visible hostile entities. This is a flat
cell-radius model, without height occlusion, gap generators, stealth,
radar power gating or per-house AI intelligence. Original imported maps
are not yet using this synthetic scenario's fog/transport system.

## Tests and benchmarking

```sh
python -m unittest discover -s tests -v
python -m tools.benchmark_skirmish --steps 2400 --screenshot skirmish.png
```

The benchmark runs two scripted AIs on the actual synthetic world, captures
one screenshot and reports simulation speed, peak unit count, casualties,
destroyed buildings and match status. A result of playing means the match
did not end within the specified step budget; it is not a completed match.
The CI job runs the benchmark and archives its output. Original game assets
and human-controlled interactive testing remain separate requirements.

Performance work so far: cache voxel facings, recompute visibility only
when source cells change, throttle harvester path retries. No performance
claim for large stock maps without measured results.
