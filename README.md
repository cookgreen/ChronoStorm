<div align="center">

<img width="1200" alt="1e37eae0-f036-4f33-ae99-c09c120b6403" src="https://github.com/user-attachments/assets/b91e184a-fbae-43ab-b56c-5e96dd3c4428" />

### OpenCRS · Open-source isometric RTS engine

**An independent, open-source RTS engine for classic-style gameplay and future modding.**

[![MIT License](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Pygame](https://img.shields.io/badge/Pygame-2.5%2B-408A48)](https://www.pygame.org/)
[![Development](https://img.shields.io/badge/development-RB14--V.72%20Alpha-BF573D)](README_RB13.md)
[![CI](https://github.com/cookgreen/ChronoStorm/actions/workflows/alpha-ci.yml/badge.svg?branch=main)](https://github.com/cookgreen/ChronoStorm/actions)

[**Windows player builds**](https://github.com/cookgreen/ChronoStorm/actions/workflows/windows-player.yml) · [**Playtest guide**](#quick-start) · [**Development videos**](https://www.youtube.com/@ckgndodocat) · [**Report a bug**](https://github.com/cookgreen/ChronoStorm/issues/new) · [简体中文](README.zh-CN.md)

</div>

![ChronoStorm running a Red Alert 2 map with a Soviet base, radar and production sidebar](https://media.moddb.com/images/members/4/3399/3398047/2026-11-30_19-30-05-10.png)

*Actual ChronoStorm Windows playtest, 30 November 2026. An earlier build, shown with locally supplied original game assets; not a mock-up.*

## What is OpenCRS?

OpenCRS (formerly ChronoStorm) is an independent isometric RTS engine with support for selected locally supplied Red Alert 2 resources. It is designed as an extensible platform for custom scenarios, mods and original RTS games. Further resource and gameplay compatibility remains a development goal.

**You can already load a real RA2 map, build a base, harvest ore, produce units, fight an AI opponent, save your progress and reach a victory or defeat screen.** The Windows Alpha is intended for playtesters and contributors, not as a drop-in replacement for the original game.

## RB13 — from resource reader to playable RTS foundation

| Play the game | Explore the engine |
| --- | --- |
| Original-resource main menu, map lobby and skirmish | MIX, TMP, SHP, PAL, VXL/HVA, BAG/IDX and INI parsing |
| Base construction, power, ore harvesting and production | Data-driven units, buildings, weapons and production |
| Unit selection, control groups, camera, shroud and radar | Regional pathfinding with A* fallback |
| Local AI skirmishes, pause, victory/defeat and rematch | Independent bridge deck/ground occupancy and scriptable bridge state |
| Retail-map save/load and custom campaign browser | Custom scenario triggers, mission state and diagnostics |

**RB13 validation highlights** (reported development acceptance, not full compatibility):

- 474 automated tests passed in the consolidation pass; [the corresponding GitHub CI run succeeded](https://github.com/cookgreen/ChronoStorm/actions/runs/47625280402).
- 97 original RA2 multiplayer map catalog records were discovered, including mode variants; 17 original UI elements were loaded in the frontend acceptance.
- A complete original-map AI-versus-AI match reached natural victory after **8:08 of simulated battle time**.
- Retail checkpoint tests resumed ongoing production, movement, harvesting and combat after restarting the engine.
- A profiled fixed-workload rendering test improved from 24.31 s to 16.32 s with identical final pixels. This is not an interactive FPS measurement.

[RB13 Alpha notes](README_RB13.md) · [Integration and performance report](docs/rb13-integration-performance.md) · [Bridge implementation](README_RB12_4.md) · [Voxel renderer](README_RB12_3.md)

## Quick start

Download the latest successful **OpenCRS-RB14-V72-Windows-x64** portable player from the [Windows build page](https://github.com/cookgreen/ChronoStorm/actions/workflows/windows-player.yml). GitHub may require sign-in to retrieve an Actions artifact.

**Step 1 — Extract** the full archive to a writable folder. Keep the included files and directories together.

**Step 2 — Prepare the resources.** Copy your legally acquired `ra2.mix`, `language.mix` and `multi.mix` into the `assets/mix` folder next to the executable. Game resources are not distributed with OpenCRS.

**Step 3 — Start playing.** Double-click `OpenCRS.exe`. Resources are detected automatically. If you did not copy them, choose your game installation when prompted, or select No to try the built-in asset-free prototype.

Select **Skirmish**, choose a map, faction and AI difficulty, and start a battle. This is an Alpha; some features remain incomplete.

### Controls and troubleshooting

| Action | Control |
| --- | --- |
| Select units | Left-click / drag |
| Move or attack | Right-click |
| Control groups | Ctrl + number / number to recall |
| Camera | Screen edges, arrow keys, right/middle drag; Home to focus |
| Pause | Esc / P in a stock skirmish |
| Save | F5; restore from Load Game in the main menu |
| Debug information | F3 |

If startup fails, look for `OpenCRS-error.log` beside the executable and include the error text in a bug report. Keep `ordered_native.dll`, `_internal` and `data` in the same extracted directory.

## Current scope and roadmap

RB14-V.72 is the current development milestone. Earlier RB13 acceptance results remain historical. Our goal is a usable, extensible engine rather than a checklist of features.

| Area | Status |
| --- | --- |
| Local RA2 skirmish and original-resource frontend | Working Alpha; automated real-resource acceptance |
| Original art, audio, bridges and saves | Basic implementations validated; exact native rendering and rules still incomplete |
| Infantry subcells, engineer interactions, naval and aircraft systems | In development / planned |
| Original AI.INI and native campaign opcodes | Partial data support; runtime compatibility incomplete |
| Yuri's Revenge | Experimental; full resource and gameplay acceptance still pending |
| Mod development support, long-run stability and packaging | Planned / under development |

The 97 catalog records are not 97 fully playtested maps. Some map resource dependencies remain unresolved. A 30-minute real-time soak and a complete human playthrough have not yet been verified. Exact VXL/VPL lighting, full bridge repair behavior and native game-mode fidelity remain open.

[Development history](docs/development-history.md) · [Latest technical progress](docs/rb13-integration-performance.md) · [All commits](https://github.com/cookgreen/ChronoStorm/commits/main/)

## Help build OpenCRS

The most useful contribution right now is **real playtesting**. Try a map, tell us what looks or behaves differently from RA2, and share reproducible issues. Format research, Python/Pygame optimization, UI work and documentation are welcome too.

When reporting a bug, include:

- Game edition, map name/reference, Windows build number and hardware.
- Steps to reproduce, expected versus actual behavior, and traceback if any.
- A screenshot or short recording; FPS / Update / Draw measurements for performance issues.

Do not attach original MIX files, extracted artwork or audio. If you like the project, a GitHub star helps other RTS fans discover it.

[Open an issue](https://github.com/cookgreen/ChronoStorm/issues/new) · [Browse issues](https://github.com/cookgreen/ChronoStorm/issues) · [Watch development videos](https://www.youtube.com/@ckgndodocat)

### For developers

`parsers/` handles resource formats; `engine/` hosts resource loading and the runtime; `game/entities/`, `game/world/` and `game/ui/` implement gameplay and presentation. `tests/` and `tools/` provide regression tests and acceptance probes. Development takes place on `main`.

```bash
python -m unittest discover -s tests -v
```

CI uses synthetic fixtures and is not proof of full retail compatibility. See [strict resource acceptance](docs/real-asset-acceptance.md) for additional verification.

## License and original game assets

OpenCRS's own source code is licensed under the [MIT License](LICENSE). It is an independent fan-made project, not an official Electronic Arts product or a distribution of the original games. Game artwork, data, trademarks and audio are not covered by the project's MIT license. No original proprietary game archives are distributed with this source. Screenshots demonstrate the engine running with locally supplied assets.

### Voxel renderer (RB14-V.42 default promotion)
Ordered RLE and measured house-color ramps are now the default. No local Rules.ini edits required. Legacy `ChronoStormVoxelRaster=splat` migrates to `ordered`; rectangular Splat drawing is removed. Solid/Fixed remain diagnostic choices; an unsupported ordered pose falls back to Fixed with a diagnostic. See [migration notes](docs/RB14-ordered-default.md).

### RB14-V.55–V.60 native backend

The Ordered RLE renderer now uses a colocated native module for decoding, projection, VPL lookup, byte-depth composition and sprite output. The Windows build includes and smoke-tests the DLL. See [validation and limitations](docs/RB14-V55-V60.md).

### RB14-V.61–V.66 dynamic rendering

Exact shared hull depth snapshots, offset-preserving geometry preparation, batched native replay, bounded pose caches and reduced-copy surfaces. See [validation and limitations](docs/RB14-V61-V66.md).

### RB14-V.67–V.72 frame scheduling

Exact frame-local native rendering jobs, bounded parallel chunks, viewport culling, and 1000-unit stress. See [V.72 validation and limitations](docs/RB14-V67-V72.md).
