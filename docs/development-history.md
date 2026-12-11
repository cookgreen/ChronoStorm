# Development history — archived repository homepage

This page preserves the README from before the RB13 homepage redesign. Descriptions below are historical snapshots, not the current compatibility status. See [the current homepage](../README.md), [RB13 Alpha notes](../README_RB13.md), and [the integration report](rb13-integration-performance.md) for current status.

---

# Current development milestone: RB13 Alpha

See [README_RB13.md](../README_RB13.md) for Alpha setup and [RB13 integration and performance](rb13-integration-performance.md) for the consolidated development pass.

# ChronoStorm (C.R.S.)

### 超时空风暴 — An open-source Red Alert 2 / Yuri's Revenge engine reimplementation

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue)](https://www.python.org/)
[![Pygame](https://img.shields.io/badge/Pygame-2.5%2B-green)](https://www.pygame.org/)
[![Status](https://img.shields.io/badge/Status-Alpha%20development-orange)](https://github.com/cookgreen/ChronoStorm/commits/main/)
[![CI](https://github.com/cookgreen/ChronoStorm/actions/workflows/alpha-ci.yml/badge.svg?branch=main)](https://github.com/cookgreen/ChronoStorm/actions)
[![License](https://img.shields.io/badge/License-MIT-yellow)](../LICENSE)

**ChronoStorm is an independent, open-source reimplementation of the engine behind _Command & Conquer: Red Alert 2_ and _Yuri's Revenge_.** Written from scratch in Python and Pygame, it aims to preserve the classic isometric RTS experience while providing an extensible, data-driven foundation for modding and AI experimentation.

**Current milestone: RB13 — consolidated Alpha development.** The engine has progressed from archive parsing and a synthetic test arena to loading an original Red Alert 2 multiplayer map, with a new pass on SHP decoding, building animation, placement geometry, vehicle facing and camera controls.

[Quick start](#quick-start) · [Development status](#development-status) · [Roadmap](#roadmap) · [Contributing](#contributing)

## In-engine screenshots

<!-- SCREENSHOT_GALLERY_START -->
<img width="1270" height="692" alt="ChronoStorm original Red Alert 2 map, Soviet base, radar and production sidebar, 30 November 2026" src="https://media.moddb.com/images/members/4/3399/3398047/2026-11-30_19-30-05-10.png" />

*Windows retail playtest: 37 units, 150/135 power and approximately 50.8 FPS in this captured scene. Screenshot precedes the following fixes.*

<img width="1366" height="768" alt="Earlier ChronoStorm development screenshot" src="https://github.com/user-attachments/assets/e0e337f9-1721-4082-adfb-4673a4145b4e" />

*Earlier development screenshot. The latest Windows acceptance run additionally reached a real retail map, rendered TMP terrain and SHP buildings, and displayed 150 units of power and an active construction queue.*
<!-- SCREENSHOT_GALLERY_END -->

## Latest development milestones

**Civilian building art lookup hotfix**

- Building body loading now respects theater filename extensions and NewTheater variants, distinguishes missing/invalid/transparent frames and reports each attempted file. Nonselectable insignificant neutral props may reuse the exact same object's alternate-theater sprite or its first visible frame, with diagnostic logging. No placeholder art is added. Original CASIN01W visual validation remains pending.

**Retail visual and interaction polish**

- Restore theater unit palettes for VXLs, brighten ambient shading and project cached geometry shadows.
- Select isometric palettes for map art and theater ore palettes for mineable overlays; share this logic with the validator.
- Separate idle/production/damaged building animation states, omit unsupported action animations from idle rendering, and shorten placement buildup without changing the production queue.
- Retry free refinery harvester spawning after completion; log blocked exits and asset errors. Support physical right-screen-edge scrolling alongside the viewport edge and mouse dragging.
- These changes are approximations pending original-resource Windows visual acceptance; full bridge behavior and action-specific building animations are not yet implemented.

**Retail overlay compatibility hotfix**

- Resolve overlay and terrain-object resource names through Rules.ini `Image=` and the referenced Art.ini section before theater filename lookup. Retail aliases such as `BRIDGE1/BRIDGE2 -> BRIDGE` and `TIB2_01 -> TIB01` now share decoded artwork while preserving logical overlay IDs and mining behavior.
- Retail Asset Validator uses the same filename resolution. Missing or invalid assets remain explicit errors; no placeholder sprites are introduced. Full high-bridge traversal and original-map visual acceptance remain pending.

**30 November 2026 — Retail playtest correction pass**

- Keep infantry SHP's counter-clockwise eight-facing sequence separate from the unchanged 32-heading VXL vehicle conversion.
- Load Art.ini BibShape and additional idle/active/special building layers; now apply ActiveAnimYSort/ZAdjust in a shared world render queue so animations can pass behind or in front of other units and structures.
- Replace building sprite placement ghosts with footprint-only indicators.
- Add refinery free harvester spawning and legal ore/refinery routing; VXL models now use their embedded palette before applying the faction remap ramp. Armed harvester appearance still needs retail visual validation.
- Fit production cameos inside 50-pixel sidebar slots, reserve a power meter strip, normalize keyboard camera movement, and support RA2-style right-button camera dragging alongside middle drag and edge scroll.
- Expand mineable-overlay recognition to Rules.ini Gem/Tiberium flags and print a recognized ore-cell total. A map reporting zero ore cells cannot be mined until its overlay mapping is corrected or an ore-bearing map is selected.
- Add the [Retail Asset Validator](retail-asset-validator.md): `python -m tools.retail_asset_validator --assets assets/mix --edition ra2 --maps-only`. Full archive scan omits `--maps-only`; unclassified entries are not a compatibility pass.



**30 November 2026 — Windows original-resource acceptance**

- Successfully mounted encrypted original MIX archives and registered **403 rules/art types** in the reported RA2 startup.
- Discovered **97 multiplayer map records** from the user's `multi.mix`, including localized Traditional Chinese names, map dimensions, theaters and player limits. Different game-mode variants may share a map layout.
- Fixed the clear-tile sentinel in IsoMapPack5 and corrected internal OverlayTypes indexing; a subsequent Windows screenshot confirmed entry into an original map.
- Displayed real terrain, construction-yard and power-plant artwork, sidebar graphics, shroud and construction progress. Power showed **150/0** in that run.
- Added performance improvements for terrain-layer caching, visibility, AI path selection, footprint collision, off-screen voxel rendering and UI image scaling. FPS, update time and draw time are exposed for local profiling.

**30 November 2026 — Stage 10.2 rendering and interaction restoration**

- Corrected TS/RA2 SHP decoding: retail low-byte formats 0/1 (raw), 2 (literal scanlines), and 3 (RLE-Zero); bounded each frame payload and added crop/offset diagnostics. This supersedes the earlier experimental 0x02/0x04 flag interpretation.
- Added heuristic pairing of second-half SHP shadow frames with their corresponding color frames.
- Added Art.ini animation tracks with `Start`, `End`, `LoopStart`, `LoopEnd`, `LoopCount` and frame-per-minute `Rate` timing, plus active-animation power and Z-order handling.
- Added construction `Buildup` SHP loading and a timed construction state. Newly placed buildings stay offline until their buildup completes; buildings without available buildup art still complete immediately.
- Unified building render/hit-test anchors with the foundation footprint, added tinted placement ghosts and adjusted depth sorting/health-bar placement.
- Added continuous grid-to-screen direction conversion for VXL vehicles, a 32-heading hull/turret target and corrected isometric eight-way SHP facing.
- Added camera edge scrolling, middle-mouse drag, arrow-key panning, Home-to-base/selection and a minimap viewport outline.
- Added regression tests for SHP flags/RLE/shadows, animation timing, buildup state, building geometry, camera projection and vehicle headings. CI passes on Python 3.11 and 3.12.

The Stage 10.2 changes are covered by synthetic fixtures and CI. They still require acceptance with the user's installed RA2/YR assets: animation alignment, the VXL model's authored forward-axis offset, exact building Z/Y sorting and the visual placement of every theater-specific structure remain subject to in-game calibration.

The project is an **Alpha work in progress**, not a retail-compatible release. Windows startup and the map catalog have been exercised with original resources; the entire map catalog, every art format, a complete retail-resource match and Yuri's Revenge fidelity still need systematic acceptance.

## Development status

| System | Current implementation | Validation |
| --- | --- | --- |
| Asset archives | MIX indexing, encrypted archives, nested resource layers, RA2/YR selection | RA2 installation tested on Windows |
| Map browser | `multi.mix` / `multimd.mix`, PKT metadata, CSF names, search, embedded PreviewPack | 97 RA2 records confirmed; preview and YR coverage pending |
| Terrain | IsoMapPack5, LZO/LCW, TMP tiles, height, overlay and terrain-object artwork; globally depth-sorted building ActiveAnim | Original RA2 map entered; animation alignment and coverage incomplete |
| Sprite rendering | SHP flags/transparency/RLE-Zero, paired shadow frames, PAL/remap, Art.ini ActiveAnim loops and power flags | Synthetic format/animation CI; original-resource visual acceptance pending |
| Vehicles | VXL/HVA body, turret and barrel, 32-way heading, embedded VXL palette and faction remap | Direction math/palette selection covered by CI; retail model forward-axis calibration pending |
| Movement and combat | Selection, formations, A*, footprints, turning, weapons and armor | Automated prototype tests; retail behavior pending |
| Economy and production | Power, credits, prerequisites, production queues, ore overlay recognition, harvester routing and refinery unloading | Ore-cell count is now logged per map; Windows resource-flow acceptance pending |
| Skirmish | Configurable factions, waypoints, credits, difficulty, up to seven CPU opponents, elimination | Synthetic matches tested; retail multi-house match pending |
| Intelligence and radar | Per-house shroud, terrain-height occlusion, cloak detection, power-gated radar | Basic shroud visible; exact retail behavior pending |
| Interface | Original sidebar/Cameos with power meter, footprint-only placement outline, edge-scroll/right- and middle-drag camera, Home focus, minimap viewport | Camera and placement math covered by CI; Windows interaction acceptance pending |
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
| `python main.py --menu --assets "D:/RedAlert2"` | RB12.2 original-element main menu, campaign browser and skirmish lobby |
| `python main.py --demo-menu` | Asset-free prototype menu |
| `python main.py --skirmish --extended` | Asset-free gameplay regression scenario |
| `python -m unittest discover -s tests -v` | Run automated tests |

In the original-resource battle, use left-click / drag to select, right-click to move or attack, arrow keys or screen-edge scrolling to pan, right- or middle-mouse drag to move the camera, Home to focus the base/selection, and the radar to jump the viewport. Use the sidebar to build and produce units. In stock skirmish, Escape or P pauses; the debrief supports rematch, return to map lobby and exit. In non-skirmish map mode Escape exits.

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

Further reading: [Stage 11.1 — Skirmish lifecycle](stage11-1-match-lifecycle.md) · [Stage 10.2 — Rendering & Interaction Restoration](stage10-2-rendering-interaction.md) · [Original-resource restoration](stage10-restoration.md) · [Skirmish lobby](stock-lobby.md) · [Strict asset acceptance](real-asset-acceptance.md) · [Core systems](stage09-core-final.md).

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

ChronoStorm source code is distributed under the [MIT License](../LICENSE).

## RB12 release candidate

See [RB12 integration and verified limitations](../README_RB12.md) for the latest integrated build.
