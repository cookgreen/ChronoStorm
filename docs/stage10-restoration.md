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

## Original multiplayer map browser

```cmd
python main.py --edition ra2 --list-maps
python main.py --edition yr --list-maps
python main.py --edition yr --map-menu --credits 10000
```

The map browser scans actual entries in multi.mix (RA2) and multimd.mix
(YR), whether nested in the main MIX or present as loose archives in
--assets. YR lists both archives. MISSIONS.PKT/MISSIONSMD.PKT resolve
known filename hashes and metadata; RA2.CSF/RA2MD.CSF resolve localized
names. Unknown names can still be listed from the map's Basic.Name and
opened by their exact archive/ID reference. No hard-coded map list or
export of original files is required.

The menu supports search, scrolling, keyboard navigation, archive,
filename, dimensions, player range, theater and game modes. Enter or
START BATTLE loads the selected entry directly in original-art skirmish.
Alternatively pass the printed mix:archive:HEXID reference to
--map together with --stock-skirmish. The browser validates metadata
and at least two distinct start waypoints; actual terrain decompression
and artwork compatibility are checked when the match starts.
The existing asset-free --menu is retained; --menu --stock-skirmish
opens the original map browser instead. This remains a two-side skirmish,
even when the source map supports more players. Map preview images,
custom map packs beyond these two archives, and multiplayer networking
are not included in this change.

Format references:
https://modenc2.markjfox.net/PKT
https://modenc2.markjfox.net/CSF_File_Format
