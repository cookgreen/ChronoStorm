# Stage 06 — Infantry combat prototype

Run the standard demo with your own legal RA2 MIX assets:

```sh
python main.py
python -m unittest discover -s tests -v
```

Blue markers indicate player units, red hostile units, and gray allied or neutral units.
The demo starts with three Soviet infantry and three Allied infantry. If E1 art is
unavailable, the existing demo fallback can display a conscript instead. If rules
weapons are unavailable, demo-only synthetic rifle values allow basic combat.

- Left click or drag selects player infantry, Shift extends selection.
- Right click hostile infantry to attack and approach firing range.
- Right click ground to move and cancel the accepted unit's explicit attack.
- Stationary infantry acquire hostile units already in weapon range.
- Damage resolves simultaneously within a simulation update. Dead infantry
  are removed and their occupied cells released.
- Map placements retain owner; Basic.Player or the first non-neutral owner
  chooses the player. House Allies is treated symmetrically for this prototype.

## Rules support

Weapon definitions are resolved through Primary/Secondary from registered
entity types. Supported fields: Damage, Range, MinimumRange, ROF, Warhead,
Projectile, the eleven standard armor Verses multipliers, and projectile
AG/AA/Invisible flags. FireUp sequences are optional. Missing sequence data
falls back to existing sprite frames. The ROF conversion assumes 15 ticks
per second provisionally. At most one hit per actor per update; long frames
can reduce effective fire rate. Unknown armor multipliers default to 1.

## Limitations

This is ground infantry versus infantry only. No VXL combat, building damage,
actual projectile travel, area damage, terrain line-of-sight, attack-move,
suppression, healing, burst, veterancy, death animation, remap colors, sound,
or complete skirmish AI/win conditions. Tracer and impact circles are debugging
visuals. Pursuit is a basic reachable-cell search; crowded passages can still
stall. The map loader and earlier visual integration remain unverified with
original assets. No original game assets are distributed.

## Verification

12 synthetic pure-Python combat tests passed locally, with the Git blob hashes
of game/world/combat.py, tests/test_combat.py and parsers/ini_parser.py matching
the remote branch. Pygame and original game assets are unavailable in the
test environment, so UI, actual movement integration and stock-game
configuration/animation compatibility require manual validation.
