# Stage 08 — Skirmish prototype

## Launch

```sh
pip install pygame
python main.py --skirmish
python -m unittest discover -s tests -v
```

The skirmish entry point does not load original MIX archives, SHP assets,
or the RA2 archive library. It uses simple original geometric placeholder art.
The original demo and --map modes remain available with their previous
dependencies.

Both sides begin with 2500 credits, a construction yard, three infantry and
access to finite ore. The 18x18 arena uses synthetic symmetric unit stats.
Select units with left click/drag (Shift adds to selection), right-click to
move or attack. Sidebar buttons queue power, barracks, refinery and infantry.
Place completed buildings on valid cells. Cancel buttons refund the last job.
Press R after a result to restart, or Esc to quit.

The opponent uses the same House and BaseController economics and placement
checks as the player, without automatic credit injections. It builds power,
barracks and refinery, produces up to 12 infantry including queued units,
defends threatened buildings, then raids when five infantry are available.
Both infantry and buildings count toward elimination. The skirmish uses
a fixed 0.05 second simulation step with a capped frame delta.

Buildings have health and armor; attacks calculate range to their footprint.
Destroyed buildings are removed from the world, releasing their grid cells
and withdrawing production and power capacity on the next economy sync.

## Verification

Eight new regression tests passed in the local Python environment, using a
lightweight world fixture with the actual economy, combat, base-controller
and skirmish modules. The seven participating source/test files were checked
against the GitHub branch blob hashes. The fixture does not exercise
Pygame, actual unit movement, mouse events or the complete game loop.

Pygame is not installed in the local verification environment, so the
interactive skirmish has not been run. A real end-to-end match must be
verified before release. Original game map and asset compatibility are
still unverified. AI is a simple deterministic heuristic, not the original
RA2 AI; congestion may stall attacks, and there is no fog of war, tactical
line of sight, vehicle production, actual harvester transport, full tech
tree, multiplayer, or save/load. The AI and victory loop are enabled in
--skirmish, not arbitrary imported maps. No original assets are distributed.
