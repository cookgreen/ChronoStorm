# Real asset acceptance gate

No original EA assets are distributed or committed. Use your legally owned
installation, outside the repository. Supply the actual MIX directory and
an extracted original loose MAP/MPR/YRM. Do not upload proprietary assets
to public CI or commit screenshots generated from them without appropriate
permission. Run locally.

```powershell
python -m pip install pygame pycryptodome
python -m tools.accept_real_assets --edition ra2 --assets "D:/Games/RA2" --map "D:/Maps/test.mpr"
python -m tools.accept_real_assets --edition yr --assets "D:/Games/RA2" --map "D:/Maps/test.yrm" --interactive
```

Install python-lzo or a compatible native liblzo2 runtime if required.
If your game stores maps inside MIX/MMX/YRO, extract a loose original map
using your existing legal installation and a MIX archive utility first.
The test does not need executable files, account credentials, or a game key.

The default probe adds E1, E2, MTNK, HTNK and HARV and four real buildings
to free cells near a waypoint. Use --units and --buildings to change that
roster. Existing map placements are kept. Terrain and static overlay art
are loaded from actual game files; missing tiles, unsupported placements,
unknown overlays, missing assets or unreachable destinations fail the gate.
No geometric sprites or diagnostic tile substitutions are allowed.
The probe explicitly disables combat to isolate rendering and movement.
It is not a stock skirmish or mission implementation.

Output: acceptance-output/report.json (always), stock-probe.png (only
if the probe succeeds). In interactive mode, arrows pan, left-click
selects, right-click moves, Escape exits. The report records archive names,
terrain counts, unsupported resources, actual sprite formats, movement
destinations and timings. It does not include original asset binaries.

The real-resource probe has not been executed without a real installation.
Existing synthetic CI is a regression safety net only. The new missing-file
tests check rejection behavior, not RA2/YR compatibility. Real-world
validation may expose additional format issues (SHP compression, TMP
subtiles and tile indices, MIX layering, voxel orientation, palette
remapping, overlay frames and multi-infantry occupancy).

Further work after this gate: real map skirmish starts and faction setup,
original unit/building combat and production, ore overlay resource
conversion, original harvester and refinery animations, authentic VXL
lighting and turret articulation, radar and sound, and manual gameplay.
