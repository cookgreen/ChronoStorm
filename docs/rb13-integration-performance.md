# RB13 — integration and performance

This pass integrates the RB12.2–RB13 Alpha work with the previous RB12.1 baseline.
No original game assets are included. Development targets `main`; RB13 remains
an ongoing milestone, not a completed native-compatible release.

## Performance changes

- VXL compatibility frames are an on-demand eight-heading sequence. Actual
  frames use the existing bounded LRU; off-screen culling and preliminary hit
  tests use a lightweight bounds surface instead of triggering a raster.
- Voxel surface-point extraction calculates the immutable limb stride once.
- Production catalogue checks category and eligibility before reading the
  Rules section. Queued items remain visible after a factory/prerequisite loss.
- Terrain rendering caches the ordered candidate region for a fixed camera.
  Local visible/explored membership determines the terrain cache key; remote
  fog and detection-only changes no longer force terrain recomposition.

## Reproduction

`python -m tools.rb13_profile_scene --assets /path/to/RA2 --output profile`

A single before/after cProfile pass on the actual City Assault map, with
240 warmup ticks and 180 fixed 0.1-second update/draw steps, produced
24.3066 s before and 16.3235 s after. Both ended at simulated 42 seconds,
34 live units, result playing, and identical 1024x768 RGB screenshots.
This is a profiled fixed-step workload, not measured interactive FPS.
The 60 FPS target, thirty-minute soak, native art parity, infantry subcells,
engineer interactions, aircraft/naval production, native AI/campaign and
YR compatibility are still open. The original three map resource dependency
failures have not been rescanned in this pass.
