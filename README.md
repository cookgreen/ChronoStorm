# ChronoStorm (C.R.S.)

### 超时空风暴 — An open-source Red Alert 2 / Yuri's Revenge engine reimplementation

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue)](https://www.python.org/)
[![Pygame](https://img.shields.io/badge/Pygame-2.5%2B-green)](https://www.pygame.org/)
[![Status](https://img.shields.io/badge/Status-Alpha%20development-orange)](https://github.com/cookgreen/ChronoStorm/commits/main/)
[![CI](https://github.com/cookgreen/ChronoStorm/actions/workflows/alpha-ci.yml/badge.svg?branch=main)](https://github.com/cookgreen/ChronoStorm/actions)
[![License](https://img.shields.io/badge/License-MIT-yellow)](LICENSE)

**ChronoStorm is an independent, open-source reimplementation of the engine behind _Command & Conquer: Red Alert 2_ and _Yuri's Revenge_.** Written from scratch in Python and Pygame, it aims to preserve the classic isometric RTS experience while providing an extensible, data-driven foundation for modding and AI experimentation.

**Current milestone: Stage 10 — original-resource skirmish restoration (Alpha development).** The engine has progressed from archive parsing and a synthetic test arena to loading and entering an original Red Alert 2 multiplayer map on Windows.

[Quick start](#quick-start) · [Development status](#development-status) · [Roadmap](#roadmap) · [Contributing](#contributing)

## In-engine screenshots

<!-- SCREENSHOT_GALLERY_START -->
<img width="1366" height="768" alt="Earlier ChronoStorm development screenshot" src="https://github.com/user-attachments/assets/e0e337f9-1721-4082-adfb-4673a4145b4e" />

*Earlier development screenshot. The latest Windows acceptance run additionally reached a real retail map, rendered TMP terrain and SHP buildings, and displayed 150 units of power and an active construction queue.*
<!-- SCREENSHOT_GALLERY_END -->

## Latest development milestones

**30 November 2026 — Windows original-resource acceptance**

- Successfully mounted encrypted original MIX archives and registered **403 rules/art types** in the reported RA2 startup.
- Discovered **97 multiplayer map records** from the user's `multi.mix`, including localized Traditional Chinese names, map dimensions, theaters and player limits. Different game-mode variants may share a map layout.
- Fixed the clear-tile sentinel in IsoMapPack5 and corrected internal OverlayTypes indexing; a subsequent Windows screenshot confirmed entry into an original map.
- Displayed real terrain, construction-yard and power-plant artwork, sidebar graphics, shroud and construction progress. Power showed **150/0** in that run.
- Added performance improvements for terrain-layer caching, visibility, AI path selection, footprint collision, off-screen voxel rendering and UI image scaling. FPS, update time and draw time are now exposed for local profiling; measured improvements are not yet confirmed.

The project is an **Alpha work in progress**, not a retail-compatible release. Windows startup and the map catalog have been exercised with original resources; the entire map catalog, every art format, a complete retail-resource match and Yuri's Revenge fidelity still need systematic acceptance.

## Development status

| System | Current implementation | Validation |
| --- | --- | --- |
| Asset archives | MIX indexing, encrypted archives, nested resource layers, RA2/YR selection | RA2 installation tested on Windows |
| Map browser | `multi.mix` / `multimd.mix`, PKT metadata, CSF names, search, embedded PreviewPack | 97 RA2 records confirmed; preview and YR coverage pending |
| Terrain | IsoMapPack5, LZO/LCW, TMP tiles, height, overlay and terrain-object artwork | Original RA2 map entered; rendering fidelity and coverage incomplete |
| Sprite rendering | SHP, PAL, faction remap, optional ActiveAnim layers | Original buildings and infantry displayed; exact animation/remap pending |
| Vehicles | VXL/HVA body, turret and barrel, 32-direction rendering, CPU depth and approximate lighting | Implemented; original-model fidelity and performance pending |
| Movement and combat | Selection, formations, A*, footprints, turning, weapons and armor | Automated prototype tests; retail behavior pending |
| Economy and production | Power, credits, prerequisites, production queues, finite ore and harvester delivery | Construction queue/power visible on Windows; full retail economy pending |
| Skirmish | Configurable factions, waypoints, credits, difficulty, up to seven CPU opponents, elimination | Synthetic matches tested; retail multi-house match pending |
| Intelligence and radar | Per-house shroud, terrain-height occlusion, cloak detection, power-gated radar | Basic shroud visible; exact retail behavior pending |
| Interface | Original sidebar, Cameo loading, build progress, map lobby | Sidebar displayed; icon layout and recent fixes need retesting |
| Audio | Optional existing WAV/OGG playback | Original BAG/IDX banks not implemented |
| Save / load | Versioned JSON checkpoints in the asset-free skirmish | Prototype tests; retail-map saves not implemented |
| AI adviser | Offline strategy advice; optional read-only LLM endpoint | Prototype and mock-provider tests; no autonomous LLM opponent |

## Quick start

### Requirements

- Python 3.10 or later (Python 3.11 / 3.12 are the CI targets).
- Pygame and PyCryptodome, installed from `requirements.txt`.
- A legally owned Red Alert 2 / Yuri's Revenge installation for original-resource mode. The asset-free prototype does not require game files.

```bash
git clone https://github.com/cookgreen/ChronoStorm.git
cd ChronoStorm
python -m pip install -r requirements.txt
```

Windows users can also run `setup_windows.cmd`. Place your own MIX files in `assets/mix`, or specify the installation directory with `--assets`. No original game archives are distributed with this repository.

### Play an original map

```cmd
python main.py --edition ra2 --map-menu --credits 10000
```

For Yuri's Revenge (experimental):

```cmd
python main.py --edition yr --map-menu --assets "D:/RedAlert2" --credits 10000
```

Choose a map, faction, starting waypoint, opponent count, credits and difficulty. The current battle rules are free-for-all elimination; special retail game modes and Yuri's faction are not yet implemented.

### List original maps without opening a game window

```cmd
python main.py --edition ra2 --list-maps
python main.py --edition yr --list-maps
```

The list reports the exact archive and hashed map reference. To launch a particular entry, substitute a reference printed by your own installation:

```cmd
python main.py --edition ra2 --map mix:multi.mix:1C702357 --stock-skirmish --faction Soviet --opponents 1 --credits 10000
```

You can also provide a loose `.map`, `.mpr` or `.yrm` file with `--map`.

### Other development modes

| Command | Purpose |
| --- | --- |
| `python main.py --edition ra2` | Original-art test arena using the actual theater clear tile |
| `python main.py --menu` | Asset-free prototype menu |
| `python main.py --skirmish --extended` | Asset-free gameplay regression scenario |
| `python -m unittest discover -s tests -v` | Run automated tests |

In the original-resource battle, use left-click / drag to select, right-click to move or attack, arrow keys to pan, and the sidebar to build and produce units. Escape exits.

## Technical architecture

| Directory | Responsibility |
| --- | --- |
| `parsers/` | Westwood resource formats: MIX, SHP, PAL, TMP, VXL/HVA, CSF and packed map data |
| `engine/` | Resource mounting, map catalog, main loop, rendering and audio integration |
| `game/entities/` | Units, buildings, factories, sprite/voxel rendering and data-driven types |
| `game/world/` | Movement, combat, economy, transport, AI, visibility and skirmish state |
| `game/ui/`, `data/` | UI widgets and original-style sidebar |
| `tests/`, `tools/` | Regression tests, strict asset acceptance and benchmarking |

The engine includes automated checks for format parsing, movement, economy, combat and Pygame integration. The CI benchmarks use synthetic scenarios and do **not** certify retail-asset compatibility.

Further reading: [Original-resource restoration](docs/stage10-restoration.md) · [Skirmish lobby](docs/stock-lobby.md) · [Strict asset acceptance](docs/real-asset-acceptance.md) · [Core systems](docs/stage09-core-final.md).

## Roadmap

| Priority | Next milestone |
| --- | --- |
| 1 | Stabilize real-map startup, overlays, mining, terrain and shroud across RA2/YR theaters |
| 2 | Improve voxel fidelity, building animations, Cameo presentation and faction-specific UI |
| 3 | Profile and optimize large-map rendering, pathfinding, AI and vehicle rasterization |
| 4 | Verify complete original-resource skirmishes, improve faction/game-mode support and add retail-map saves |
| 5 | Implement original audio banks, campaign scripting and richer modding interfaces |
| 6 | Package and publish a documented Alpha release after acceptance testing |

Development takes place on `main`. The long-term ambition is a moddable RTS engine, not merely an asset viewer or a replacement for the original executable.

## Important legal notice

ChronoStorm is an independent fan-made engine project, not an official Electronic Arts product and not a distribution of the original games. The MIT license covers this project's own source code, not EA's artwork, game data, trademarks or audio.

Original-resource mode requires files from a legally acquired installation. Do not submit proprietary MIX archives or extracted game assets to this repository. Screenshots are demonstrations of the engine running with locally supplied assets.

## Contributing

Contributions, format research, reproducible bug reports and performance profiles are welcome. When reporting an issue, include your Python/Pygame version, game edition, map reference, traceback, and FPS / Update / Draw measurements if relevant. Do not include original game archives.

- [Issues](https://github.com/cookgreen/ChronoStorm/issues)
- [Development commits](https://github.com/cookgreen/ChronoStorm/commits/main/)
- [Automated tests](https://github.com/cookgreen/ChronoStorm/actions)
- [Development videos](https://www.youtube.com/@ckgndodocat)

## License

ChronoStorm source code is distributed under the [MIT License](LICENSE).
