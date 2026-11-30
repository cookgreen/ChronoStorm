# Stage 10 — Original game restoration (Alpha candidate)

## Windows

Run setup_windows.cmd or:

```cmd
python -m pip install -r requirements.txt
python main.py --edition ra2 --credits 10000
```

The default original-resource mode now uses a 32x32 test arena built from
the actual clear TMP tile, two real faction yards/power plants, infantry,
tanks, and original ore overlay sprites. It is not a retail map. Both
sides use stock rules and art, finite ore transport, the stock-ID AI,
visibility and victory detection. Missing required terrain, buildings
or units fail startup rather than substitute geometric art.

To use a real map:

```cmd
python main.py --edition ra2 --map "assets/maps/test.mpr" --stock-skirmish --credits 10000
python main.py --edition yr --map "assets/maps/test.yrm" --stock-skirmish --credits 10000
```

The map path can also be a known filename inside a mounted MIX archive.
Use --assets "D:/RedAlert2" to point to your legally owned installation.
Without --stock-skirmish, a supplied map loads its original placements
instead of creating the two-sided match. Campaign scripting is not supported.
The skirmish start points are selected from two valid map waypoints.
The bounded pure Python LZO1X decoder is used when python-lzo and native
liblzo2 are unavailable. The CI tests compare against native compressed blocks.

The sidebar uses eight production slots: power, barracks, refinery,
infantry, vehicle factory, tank, harvester, radar. Cameo images are loaded
from Art.ini and the available palette; a missing cameo is labeled with
its type and cost (not a fabricated image). Queue controls remain text.
The radar requires power and a live radar building; clicking it centers
the camera. The game logs the real power and factory definitions at startup;
a zero-power starting plant is an explicit error, not a fabricated value.

SHP and voxel faction remap colors use an approximate 16-index ramp.
ActiveAnim layers are read from art definitions; missing optional animation
layers are skipped. Exact building offsets, shadow layers, animation timing,
ore density and original resource economics are not yet certified.
Optional --music filename.wav/ogg loads existing loose or MIX audio;
selection/movement voices try loose/MIX WAV/OGG by rules name.
The original BAG/IDX banks, sound events and authentic battle audio
are not implemented. No substitute sounds are generated.

## Acceptance boundaries

The user verified Windows startup of the previous main, synthetic skirmish
and original SHP/palette/sidebar display. This branch has not yet run
with the user's original resources. The CI is a synthetic regression and
format check, not a visual or stock-map acceptance certificate.
VXL/HVA fidelity, exact map overlay interpretation, real-map AI balance,
stock mission scripts, authentic sound banks and complete retail skirmish
parity remain open. No original asset binaries are included.
Use the strict tools.accept_real_assets probe for diagnostics if needed.

The asset-free --menu and --skirmish are retained as regression modes.
The actual-resource mode is the default; no need to test placeholder art
again for visual acceptance.
