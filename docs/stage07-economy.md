# Stage 07 — Base construction and economy

Run with the existing legal RA2 asset installation:

```sh
python main.py
python -m unittest discover -s tests -v
```

The default scenario has a Soviet construction yard, power plant, three
player infantry, opposing Allied infantry, and six finite ore deposits.

## Controls

Use the four sidebar production buttons (power plant, barracks, refinery,
infantry). Their displayed type IDs and prices come from the available
catalog. The building and infantry queues each hold up to five jobs.
Payment occurs when queued; cancelling the last queued job refunds its full
cost. Production slows to half speed when power demand exceeds output.

When the building queue is ready, click Place, then a green valid footprint
on the map. Red indicates obstruction, map edge, differing elevation,
ore, or distance from your base. Right-click exits placement mode without
cancelling the paid job. Infantry spawn beside a friendly barracks once
ready; blocked exits cause the job to wait.

The prototype refinery directly converts finite nearby ore into credits at
50 credits per second per powered refinery, within seven Manhattan cells.
There is no harvester unit or transport simulation. The debug HUD displays
power output/drain, remaining demo ore and the last production message.

## Scope and limitations

- Rule-based catalog reads cost, power, factory, prerequisites, owner,
  tech level and foundation. Missing demo entries use synthetic defaults.
  Build duration is provisional (cost/120 seconds, at least one second).
- Supports exact prerequisite building IDs and a few generic tags; no
  full RA2 prerequisite groups, alternate prerequisites or build limits.
- Factory supports static SHP buildings with a diagnostic footprint fallback.
  The theater-specific art lookup and original sprite appearance need
  verification with real game resources.
- Map structures can be instantiated from registered definitions, but
  initial funds and technology use prototype defaults. Original map ore
  overlays are not yet converted into mineable deposits.
- The text sidebar is a minimal four-option catalog, not the complete
  original tab/cameo interface. Very short windows may not fit its controls.
- Building damage, selling, repair, vehicle production, actual harvesters,
  refinery docking, AI construction and full win conditions are deferred.

## Verification

12 pure-Python economy regression tests passed locally. The Git blob SHA
of game/world/economy.py and tests/test_economy.py matches the remote branch.
Pygame is not installed in the verification environment. The new UI,
building sprites and actual world integration have not been run with
original MIX resources. No copyrighted assets are distributed.
