# ChronoStorm RB12.5 — Experience acceptance

Base: RB12.4 complete integrated source. All changes are source-only.
No original assets are included.

## Changes
- Pause/debrief overlay now uses the RB12.2 original PCX skin. Assets are
  loaded lazily on first overlay draw.
- Pointer actions require press and release on the same button. Drag-out,
  window focus loss, or keyboard action cancels a pending pointer press.
- Eight-house scoreboard layout, current battle time, pause save hint and
  save result feedback.
- Main menu version label updated.

## Evidence
- 465 complete-suite tests passed, no skips.
- Actual original RA2 map `mix:multi.mix:97D325A0` AI-vs-AI run ended
  naturally with player-side victory after 488.6 simulated seconds
  (4886 simulation steps), peak 36 units.
- See separate QA bundle for raw logs, actual screenshots and match data.
- The run used SDL dummy and accelerated updates, not a human playthrough.

## Run
```sh
python main.py --menu --assets /path/to/RA2 --edition ra2
python -m unittest discover -s tests -v
```

## Not yet verified
Original native campaign opcodes, YR, bridge damage frames/engineer repair,
mixed ground/deck single-order routing, infantry subcell sharing,
native VPL/HVA pixel parity, long-duration and human playtest.
No GitHub update in this version.
