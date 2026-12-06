# ChronoStorm RB12.3 — VXL/HVA rendering

Full source derived from RB12.2. Its original-resource front end is retained.
No retail MIX, game executables, audio or texture assets are bundled.

## Changes
- `parsers/voxel_pose.py`: shared affine transform, HVA translation conversion,
  inverse-transpose normals, camera projection and lepton attachment offset.
- `parsers/voxel.py`: reject invalid scales and duplicate limb labels; indexed HVA
  lookup and shared projection logic.
- `game/entities/voxel_sprite.py`: common model scale (1 px/model unit),
  bounded canvas across authored poses, independent body/turret/barrel animation
  periods, shared depth buffer and transformed voxel splat footprint; common
  turret and barrel offset; approximate rear-centre barrel hinge; byte-aware LRU.
- `game/entities/unit.py`: project explicit model ground anchor for drawing,
  culling and pixel picking; selection and health bounds exclude translucent shadow.
- `tests/test_rb123_voxel.py`: eight new tests.
- `tools/voxel_acceptance.py`: actual retail-resource directional atlas and
  no-clipping pose checks.

## Validation
- Full Python/Pygame unittest discovery: 449/449, zero skipped.
- RA2 retail HTNK, MTNK, APOC, HARV, CMIN and V3: 48 aligned headings and 72
  attachment-variant renders (variants without a separate turret/barrel are
  repeated static geometry).
- MP06T2, `mix:multi.mix:97D325A0`: 600 steps, 60 simulated seconds, 36 units,
  still playing, no exception. This is a smoke test, not a full match.
- Comparative screenshot uses exact RB12.2 renderer with the same original
  model and palette; body opaque bounds of HARV went from 23x17 to 58x52 pixels.

## Run
Install requirements, provide your own original game assets, then:
```
python -m unittest discover -s tests -v
python -m tools.voxel_acceptance --assets /path/to/ra2 --output voxel-qa
python main.py --assets /path/to/ra2 --edition ra2 --stock-skirmish --map-menu
```

## Limits
Shared model pixel scale, 50-lepton attachment conversion and barrel hinge are
explicit ChronoStorm compatibility assumptions, not an exact reconstruction
of the original renderer. HVA names and transformations are checked but the six
retail samples have only one HVA frame per part; differing animation periods
were tested synthetically. Lighting remains geometry-derived (not the original
normal tables/VPL); splat rasterizer is not a native voxel face rasterizer.
Native heading/placement mapping, bridge layers, aircraft, YR and long-running
or human play acceptance remain outside this release.

GitHub main was checked at 32edb5a315c131c7d8503cf3134d7dc3dfa84a57;
RB12.2 PR #17 was open. This local source release does not claim a new remote merge.
