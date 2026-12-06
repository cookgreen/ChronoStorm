# ChronoStorm RB12 release candidate

This source-only integration contains RB01 through RB11.5 and the RB12
bridge-deck and audio fixes. No proprietary game resources are bundled.

## New
- RA2 GABA v2 audio.idx/audio.bag parser, PCM and IMA ADPCM decoder,
  original Sound.ini event resolution, optional mixer playback.
- Validated intact straight BRIDGE1/BRIDGE2 spans inferred from contiguous
  overlay cells and equal elevated road endpoints. The lower TMP surface
  is unchanged. Ground 1x1 units can traverse the deck only along its axis;
  deck selection, movement height, and route search use consistent geometry.
  Unsupported spans and lower-layer traffic are not enabled.
- Six bridge tests and seven audio tests; full regression 416/416 passed
  with Python 3.13 and Pygame 2.6.1 in SDL dummy mode.
- Retail probe: four six-cell bridges on map 97D325A0, deck height 4,
  each infantry traversal arrived; 1153 indexed audio records and
  successful ConscriptSelect and ConscriptMove mixer calls.

## Run
```
python -m pip install -r requirements.txt
python main.py --assets /path/to/RA2 --edition ra2 --stock-skirmish --map-menu
```
Full regression: `python -m unittest discover -s tests -v`.
Retail bridge/audio probe:
`python -m tools.rb12_retail_bridge_audio --assets /path/to/RA2 --output QA`.

## Known limits
This is a release candidate, not a claim of full native compatibility.
Original lower/upper simultaneous bridge occupancy, bridge destruction
and repair, precise VXL/HVA projection, building anchors, map-facing
mapping and infantry subcell co-occupancy remain unresolved. The new
bridge inference applies to observed intact frames only. Sound event
selection uses round-robin, not the original random/control algorithm;
mixer tests are not human listening tests. Retail campaign opcodes,
stock-resource save/load, and YR resources are not validated. Existing
synthetic skirmish saves remain supported. Three RA2 map entries have
missing original hyte01.tem / CASIN01 directional art in the supplied MIX
files. Manual complete gameplay and 30-minute real-time soak are not
certified. No MIX assets, extracted audio, or map assets are included.
