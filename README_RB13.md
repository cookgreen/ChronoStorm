# ChronoStorm RB13 Alpha

RB13 builds directly on RB12.5. This is a source Alpha for users with their
own local retail RA2 installation, not a full native-compatible release.

## Install / launch
Python 3.11–3.13 supported as project targets; this release was exercised
locally on Python 3.13.5, Pygame 2.6.1 and PyCryptodome 3.23.0.
CI for this local revision has not been run remotely.

Windows:
```cmd
setup_windows.cmd
run.bat --assets "D:\RA2" --edition ra2
```
Linux:
```sh
python3 -m pip install -r requirements.txt
sh run.sh --assets /path/to/RA2 --edition ra2
```
`python main.py --menu --assets /path/to/RA2 --edition ra2` also works from
the project directory. The launch scripts change to that directory.
Use `--demo-menu` or `--skirmish` for the asset-free prototype.

RA2 menu and multiplayer map discovery require the user's local archives
(ra2.mix, language.mix and multi.mix for the validated setup). No original
MIX, decoded art, audio or dependency wheels are distributed in source.

## New in RB13
- Options Apply saves faction, AI opponent count, credits and difficulty
  to `saves/preferences.json` by default, using atomic versioned JSON.
  Spawn is map-specific and not persisted. Explicit command line values
  override stored settings. `--preferences path` selects a local file;
  `--no-preferences` ignores it and disables writes. Invalid files are
  reported, not silently replaced. A later explicit Apply may replace them.
- Windows and shell launchers pass through arguments and use the project
  root. Main menu identifies RB13 Alpha.
- `tools.rb13_doctor` checks dependency imports, archive discovery,
  original menu elements and map catalog. Nonzero exit on failure.
  A PASS means resource/menu discovery succeeded, not that every map
  or native rule is compatible.
- `tools.rb13_lifecycle_probe` runs real-resource keyboard/mouse events
  through pause, F5, close/restart, restore, resume, surrender, debrief,
  rematch and frontend preferences. The frontend dispatcher is exercised
  using scripted page selection; not manual user play.

## Verification
```sh
python -m tools.rb13_doctor --assets /path/to/RA2 --output doctor.json
python -m unittest discover -s tests -v
python -m tools.rb13_lifecycle_probe --assets /path/to/RA2 --output qa
python -m tools.rb121_realtime_soak --assets /path/to/RA2 --seconds 1800 --fps 30 --output soak-30min
```
- 469 complete-suite tests passed.
- RA2 doctor passed: 97 map catalog records, 17/17 original menu elements.
  YR doctor correctly failed because ra2md.mix is absent.
- 13 scripted actual-resource lifecycle checks passed.
- RB12.5 full natural match: 488.6 simulated seconds, victory.
- RB13 wall-clock rendering smoke: 30.03 seconds,
  852 frames, 28.37 average FPS,
  p95 64.39 ms. SDL dummy, not a human test.
  RSS increased during asset loading; this short run cannot establish
  leak-free behavior. Thirty-minute tool available but not executed.

## Release gates still open
- 30-minute real-time pressure test and manual complete match.
- YR resource coverage; YR archive absent.
- Previously reported 3 map dependency failures (not rescanned).
- Native numeric campaign opcodes, aircraft and native compatibility.
- Bridge damage/repair art and engineer interaction, mixed surface
  paths, native VXL/VPL/HVA pixel parity, infantry subcell sharing.
- No remote commit or merge attempted for RB12.5 or RB13.

RB13 is a locally tested Alpha, not an assertion of original engine parity.
