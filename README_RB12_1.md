# ChronoStorm RB12.1 — retail checkpoints

Built on the RB12 integrated source; no game assets included.

## Checkpoints
Press **F5** in a stock-resource skirmish or an explicitly enabled
ChronoStorm campaign to atomically save `saves/stock.json`. Use
`--stock-save-path` to change the destination. The original map reference
and resource directory must be supplied again when loading:

```sh
python main.py --assets /path/to/RA2 --edition ra2 --map mix:multi.mix:97D325A0 --load-stock saves/stock.json
```

Lobby settings are restored from the file, and map SHA-256 plus Rules/Art
configuration SHA-256 must match. Use a fresh engine (the CLI closes it
if restore fails). JSON is data-only and size-bounded; it does not execute
serialized objects. This is not the proprietary RA2 save format.

The checkpoint carries live units, health, paths, attack references,
construction and production (including actual paid stage), ore and
harvester reservations, repairs, rally, fog, control groups, AI timers,
camera and mission runtime state. A restored pending placement is
cancelled, but completed building jobs remain ready. Transient shot
effects, mixer playback, and input gestures are not persisted.
Custom TeamDirector AI is rejected rather than silently losing its state.
The synthetic skirmish v1 checkpoint interface remains unchanged.

## Acceptance
- Original map 97D325A0: F5 at production stage 12/54, 111 paid.
  Fresh-engine restore and 120 subsequent simulation steps match the
  uninterrupted reference.
- Same map with two active AI controllers: at simulation time 63.1s,
  26 moving units, cargo 600, 32 attack targets and two queued jobs.
  Fresh-engine restore plus 200 steps matches the uninterrupted reference.
  The player AI is a QA harness, not enabled by ordinary gameplay.
- A temporary opted-in mission derived from a locally owned map saves
  after the first trigger, resumes, and wins at 3s without firing it twice.
- VoiceAttack now follows accepted attack orders; box selection uses
  VoiceSelect. The real ConscriptAttackCommand mixer call succeeds.
- Real-time rendered smoke: 30.0187 wall seconds, 895 frames, 29.8 average
  FPS, SDL dummy video/audio. This is not a 30-minute or human playtest.

## Test commands
```sh
python -m unittest discover -s tests -v
python -m tools.rb121_retail_checkpoint --assets /path/to/RA2 --output QA
python -m tools.rb121_retail_checkpoint_stress --assets /path/to/RA2 --output QA
python -m tools.rb121_campaign_checkpoint --assets /path/to/RA2 --output QA
python -m tools.rb121_realtime_soak --assets /path/to/RA2 --seconds 1800 --output QA
```
The soak runs at wall-clock pace, renders every frame, checks economy
invariants, samples resident memory on Linux, and naturally rematches
completed AI games. Its default 1800-second target is not certified by
the 30-second smoke run.

## Remaining limits
Native campaign numeric opcode execution, exact Westwood VXL/HVA
projection, bridge upper/lower simultaneous occupancy, bridge destruction
and repair, infantry subcell occupancy, full native audio control behavior
and YR retail resources remain unverified or unimplemented. A real
30-minute soak and human full match have not been certified. Checkpoints
were verified on the specified RA2 map and custom mission, not all
97 discovered map entries. Source release only; keep original MIX assets
outside the repository.
