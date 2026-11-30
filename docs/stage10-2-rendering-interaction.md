# Stage 10.2 — Rendering & Interaction Restoration

**Status:** implementation pass merged to main; real-resource visual acceptance is still in progress.

This stage targets the visual and input problems observed in the 30 November 2026 Windows gameplay recording: intermittent blue animation artifacts, missing building buildup, inaccurate foundation alignment, vehicle facing and the lack of practical viewport navigation.

## Implemented

### 1. SHP decoding and shadow frames

- Retail compatibility correction: the low format byte selects raw (0/1), literal scanlines (2) or RLE-Zero (3); upper bytes are ignored for format selection. This replaces the earlier experimental 0x02/0x04 interpretation.
- RLE-Zero is decoded row-by-row. Each row length includes its two-byte length field.
- Palette index zero is transparent for formats 1–3; format 0 retains opaque zero for compatibility. Empty frames remain transparent.
- A second-half shadow set is detected heuristically when the SHP has an even frame count and every frame in the second half is transparency-enabled and contains only indices 0 and 1. Matching shadows are composited beneath the first-half color frames.
- The heuristic is deliberately conservative but cannot replace an explicit asset-level shadow declaration for every unusual SHP file.

### 2. Building animation

- Art.ini ActiveAnim, ActiveAnimTwo, ActiveAnimThree and ActiveAnimFour are loaded as independent tracks.
- Start, End, LoopStart, LoopEnd, LoopCount and Rate are interpreted by AnimationTrack.
- Rate is treated as frames per game minute; Rate=300 therefore advances at five frames per second in this real-time prototype.
- Active animation X, Y, ZAdjust, YSort, Powered and PoweredLight settings are read. Z adjustment currently selects behind-body versus in-front drawing; exact per-pixel Z and global YSort remain future work.
- Power-dependent tracks freeze or hide/reset according to their flags.

### 3. Construction buildup

- Building art entries are checked for Buildup.
- Theater-specific filenames are attempted before generic/fallback names.
- Buildup frames use the first half of the SHP sequence; paired shadow frames are combined by the SHP decoder.
- BuildupTime is converted from game minutes to seconds (0.05 means three seconds). Theater-specific buildup without deferred loading uses a five-second duration.
- A placed building occupies its foundation immediately but is excluded from its house's active power/factory accounting until buildup completes.
- If a type has no Buildup entry or its art file is absent, the building becomes operational immediately. Gate-specific buildup sequencing is not yet implemented.

### 4. Foundation geometry and placement preview

- A shared Building.anchor_screen() is used for drawing, hit testing and health-bar placement.
- The anchor is derived from the bottom-most foundation cell, including non-square foundations.
- The placement cursor now draws a tinted preview of the real building SHP plus the foundation outline. Green means the current placement validator accepts the footprint; red means it rejects it.
- Buildings are depth-sorted using their foundation extent rather than only their top-left cell.

### 5. Vehicle and infantry facing

- SHP eight-way facing is calculated from the isometric screen vector, using the RA2 clockwise facing order.
- VXL hull/turret headings use a 32-step screen-space target derived from the continuous grid movement heading.
- Hull heading approaches its target over time; the turret follows the hull unless an attack target controls it.
- The renderer's local forward axis still needs calibration against actual retail vehicle models. If all vehicles face consistently offset from their travel direction, adjust the model-forward offset rather than changing the grid projection.

### 6. Camera and minimap

- Mouse edge scrolling within the map viewport.
- Middle-mouse drag pans the viewport with the pointer.
- Arrow keys pan the viewport.
- Home centers on selected friendly units, or the player's construction yard when nothing is selected.
- Clicking the radar centers the viewport on the clicked map cell.
- The radar draws a four-corner viewport outline.

## Controls

| Input | Action |
| --- | --- |
| Left-click / drag | Select unit / group |
| Right-click | Move or attack |
| Arrow keys | Pan camera |
| Mouse at viewport edge | Edge-scroll camera |
| Middle-mouse drag | Pan camera |
| Home | Center on selection / base |
| Click radar | Jump viewport |
| Escape | Exit |

## Automated regression coverage

- SHP transparency versus RLE flag handling.
- RLE-Zero line lengths and transparent runs.
- Opaque palette index zero.
- Shadow-frame pairing.
- Active animation loop ranges and rate conversion.
- Buildup lifecycle and foundation anchor geometry.
- Camera edge scrolling, drag delta and isometric inverse projection.
- SHP and VXL direction mapping.

The GitHub Actions CI suite passes on Python 3.11 and 3.12. These tests use synthetic fixtures and do not prove that every original RA2/YR asset has the correct theater art, offsets or animation timing.

## Remaining real-resource acceptance

1. Test the same radar and power-plant animation that produced the blue flash in the recording.
2. Place Soviet and Allied barracks, power plants and refineries on several real maps; compare ghost footprint, final building anchor and occupied cells.
3. Confirm that a building with Buildup visibly unfolds and that power/factory behavior activates only after the animation.
4. Drive a tank in all eight grid directions and compare its nose with the movement vector. Calibrate the VXL local forward-axis offset using the actual tank VXL/HVA.
5. Test camera edge scroll and middle-drag near all map boundaries and with the sidebar/radar visible.
6. Verify the radar viewport outline remains aligned after camera movement and minimap jumps.

No proprietary MIX, SHP, VXL or HVA assets are included in this repository.
