# Stage 05 — Map and terrain prototype

## Run

Use the same legal RA2 MIX assets required by the previous demo.

- Python 3.10+, Pygame / pygame-ce and existing engine dependencies.
- Install a compatible python-lzo module, or a system liblzo2 discoverable by ctypes.
  On Debian/Ubuntu, the system runtime package is liblzo2-2. On Windows,
  python-lzo requires a compatible build for your Python version.
- Keep the existing assets/mix/ra2.mix layout.
- If theater control INIs are not in the mounted archives, extract your own
  copy into assets/ini/ (e.g. temperat.ini).

```sh
python main.py --map "path/to/your-map.mpr"
python -m unittest discover -s tests -v
```

Without --map the original demo remains available. Arrow keys scroll; left
click or drag selects the available infantry; right click orders movement.
The camera starts at the first valid waypoint or a central terrain cell.

## Scope

- Loose INI MAP/MPR/YRM with explicit IsoMapPack5. Numbered Base64 chunks,
  bounded LZO and LCW decoding, 11-byte terrain records, height, waypoints,
  object definitions and the overlay arrays.
- Theater INI index lookup and 60x30 TMP base diamonds plus extra graphics.
- Unknown/missing tiles are magenta diagnostic diamonds and blocked for infantry.
  Water, rock, cliff and tree cells are conservatively blocked.
- Preplaced supported SHP infantry use the Stage 04 factory. Orange markers
  denote unsupported entity placements, green markers terrain objects, and blue
  markers overlay cells. Structures reserve their registry foundation if known.
  Ownership is metadata only; all instantiated infantry are selectable.
- Terrain rendering is approximate (no per-pixel Z-buffer, bridge layers,
  full ramp or locomotor rules, TMP variants or damaged states).
- Sparse bounds come from explicit terrain records; Size/LocalSize are parsed
  but implicit flat terrain and exact playable LocalSize clipping are not yet
  supported. Stock coordinate orientation must be checked against FinalAlert.
- YRM is accepted as loose INI format; YR-specific MIX mounting and theater
  assets are not fully implemented. The existing RA2 startup still requires
  the normal demo assets. Packed MMX/YRO map containers are not supported.
- Overlay art, ore harvesting, building/vehicle sprites and player ownership
  logic are not implemented. Not a complete mission/skirmish loader.

## Validation

11 synthetic binary/INI tests passed locally using system liblzo2. The five
participating source/test files matched the GitHub branch blob SHA. No real
copyrighted map or MIX resources were included. Pygame rendering, camera,
path integration and real map compatibility still need manual verification.

Format references:
- https://modenc.renegadeprojects.com/TMP
- https://modenc2.markjfox.net/IsoMapPack5
- https://modenc.renegadeprojects.com/Terrain_Control_INI_files
- https://github.com/tcrs/ra2ff/blob/master/ra2ff.txt
