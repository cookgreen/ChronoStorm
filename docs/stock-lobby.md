# Original map lobby

All development is now on main. Run:

```cmd
python main.py --edition ra2 --map-menu --credits 10000
python main.py --edition yr --map-menu --credits 10000
```

Select a map from the original MIX catalog. The right pane decodes the
actual embedded PreviewPack (LZO, 24-bit pixels). No invented preview
image is used. If a map does not contain a valid preview the pane reports
that fact. Color order and appearance require visual confirmation with
the user's original maps.

The lobby parses the selected map's actual terrain and start waypoints.
Choose Soviet or Allied, Auto or a numbered waypoint (original ID 0–7),
one to seven computer opponents (limited by available distinct starts and
map player limit), credits and difficulty. Each computer is an independent
house with a distinct color, economy, AI and visibility. All computers
currently use the faction opposite to the player. The player keeps the
existing Soviet-styled sidebar even when Allied; the available building
and unit IDs follow the selected faction.

The current match mode is free-for-all elimination. Map mode metadata is
displayed/searchable, but special naval, meat grinder, team alliance and
other retail mode rules are not implemented. Yuri faction is not yet
supported. No network multiplayer. The first two valid starts remain
the default for a 1v1 match, with the opponent placed farthest from the
player; additional opponents use max-min distance assignment.

CLI example (substitute an actual map reference from --list-maps):
```cmd
python main.py --edition ra2 --map mix:multi.mix:1C702357 --stock-skirmish --faction Allied --spawn 0 --opponents 1 --credits 10000 --difficulty easy
```

Original map startup and rendering are still subject to actual asset
compatibility. Automated tests use constructed map/preview data, not EA
resources. No proprietary map bytes are committed.
