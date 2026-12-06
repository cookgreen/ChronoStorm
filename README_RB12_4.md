# ChronoStorm RB12.4 — Bridge surfaces and height

Base: RB12.3 complete local source. Original RA2 assets are supplied separately.

## Implemented
- Validated bridge spans retain their lower TMP terrain and separate intact/broken
  deck state. Occupancy and swept movement reservations use `(x,y,level)`:
  level 1 for a deck route on a validated span, level 0 elsewhere.
- Existing pair-coordinate path interfaces remain unchanged. An explicit
  `ground` or `deck` route selects a surface; `auto` retains the legacy
  deck-capable behavior for compatible single-cell ground units.
- The lower surface respects original terrain obstacles and equal-height
  crossings at bridge edges; no building placement on bridge cells.
- `IsometricMap.unit_height()` and picking use the corresponding surface.
  Bridge art is grouped before deck occupants; lower occupants render before
  the span. Dead units are omitted from rendering.
- `World.set_bridge_intact(cell, bool)` breaks or restores a validated whole
  span. It invalidates static connectivity, cancels affected future deck
  routes, removes occupants of the collapsed deck (including reserved
  endpoints of active segments), and preserves ground occupants.
- Retail checkpoint v2 stores route mode and broken span IDs, validates layer
  occupancy on restore, and accepts the previous v1 format with default
  intact spans and auto mode.
- Named custom scenario action `bridge,waypoint,0|1` and condition
  `bridge_intact,waypoint,0|1`. The waypoint must reference a validated span
  cell. The condition uses the usual pre-action trigger tick evaluation.

## Usage
For players, clicking a visible bridge surface selects the corresponding route
mode. For tools/mod code, `world.move_selected_to(cell, "ground")`,
`world.move_selected_to(cell, "deck")`, or
`unit.move_to(cell, map_system, blocked, bridge_mode="ground")`.
Use mode-appropriate blockers. Changing mode is restricted to an ordinary
cell center outside the span; it cannot teleport a unit between heights.

Example custom scenario (waypoint 42 must be on an inferred bridge cell):
```ini
[ChronoStormScenario]
Enabled=yes
[ChronoStormTriggers]
Close=once
Restore=once
[ChronoStormEvents]
Close=elapsed,10
Restore=elapsed,30|bridge_intact,42,0
[ChronoStormActions]
Close=bridge,42,0
Restore=bridge,42,1
```
The example is ChronoStorm's named extension, NOT native RA2 trigger opcodes.
The existing raw native records are still retained.

```sh
python -m unittest discover -s tests -v
python -m tools.rb124_retail_layers --assets /path/to/ra2 --output bridge-qa
python main.py --assets /path/to/ra2 --edition ra2 --stock-skirmish --map-menu
```

## Actual validation
- Complete suite: 461 passed, 0 failures, 0 skips, including 12 new tests.
- Reference RA2 map `mix:multi.mix:97D325A0`: four inferred spans, 24 deck cells.
  At normalized (34,54), a stock HTNK and E2 arrive independently on distinct
  levels and then depart along perpendicular routes. Height difference: 4
  levels / 60 pixels. Exact v2 save/close/reopen/restore snapshot comparison
  succeeded with overlapping XY occupants and a separate broken span.
  A later collapse affects only the upper occupant, then repair restores
  passability. Final actual render comparison confirms 1454 changed pixels
  within the upper tank's sprite rectangle with the unit present.
- Normal stock AI smoke: 600 logical updates, 60 simulated seconds,
  36 peak/live units, still playing, no exception. Not a full match.
- Original menu and RB12.3 voxel changes retained.

## Limits / decisions
This is a compatible two-surface model, not a reverse-engineered native bridge
implementation. Each order uses one route mode; no mixed ground/deck graph
search inside a single order. Multi-cell units and unsupported native spans
remain conservative; no new validated multi-cell bridge support. Float/hover/
amphibious behavior remains provisional. Whole-span destruction/repair is
available via world API and custom scenario actions; no native damage frame
mapping, bridge repair hut, engineer interaction, costs or timed repair.
Broken bridge art is hidden (not replaced with fabricated damaged SHP).
Bridge end seams and some occlusion are approximate; no native SHP anchor
formula or full height-aware projectile/visibility rules. Only the specified
retail crossing was tested; no YR, long-duration or manual full game acceptance.
The v1 compatibility path is present and format loading tested; v1 live-game
migration was not independently run. No original game assets in source ZIP.
No remote GitHub update attempted for this local release.
