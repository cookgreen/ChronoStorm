# ChronoStorm RB11.3

Integrated source from RB11.2. Original game archives are not included.
Tested with user-provided ra2.mix, language.mix, MULTI.MIX, Python 3.13.5, pygame 2.6.1 and SDL dummy driver.

## Run
Install requirements and place your own three archives in a directory (case-insensitive names supported):
```
python -m pip install -r requirements.txt
python main.py --list-maps --assets assets/mix --edition ra2
python main.py --map mix:multi.mix:97D325A0 --stock-skirmish --assets assets/mix --edition ra2 --credits 10000
python -m unittest discover -s tests -v
python -m tools.retail_asset_validator --assets assets/mix --edition ra2 --maps-only --output retail-validation.json
```
## Changes
- Retail production directory displays currently unlocked types, using House prerequisite and factory tests; queued jobs remain available for display after factory loss.
- Single-frame CRATE/WCRATE marked Crate=yes render their only frame when raw map data is out of frame range. Original data is retained. This is a narrow visual workaround, not verified native crate gameplay.
- No placeholders for missing art.

## Acceptance
388/388 full-project tests passed. 97 map records parsed; 94 passed map dependency validation, 3 failed with 8 records. This is not a full gameplay pass for all maps.
Temperate, snow, urban maps each completed 1,200 simulation steps at 0.05 s, with real sprites and a barracks production/placement test. Separate real UI event chain produced a new E2 after construction. No retail match was run to victory.
Remaining missing dependencies: hyte01.tem, CASIN01E/N/S/W art for relevant theaters. Exact filenames and map references in QA_RB11_3/retail_validation.json. Fog edges, correct sprite geometry, bridge traversal, save/restore in retail and longer gameplay still need acceptance.
