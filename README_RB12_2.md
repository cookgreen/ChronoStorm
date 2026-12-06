# ChronoStorm RB12.2 — original-element front end

## Launch
```bash
python main.py --menu --edition ra2 --assets "D:/RedAlert2" --campaign-dir campaigns
```
`run.bat` opens the retail menu with the default `assets/mix` directory.
`--map-menu` directly opens the new skirmish lobby; `--demo-menu` retains the
old asset-free prototype. Direct-map and existing `--load-stock` CLI remain.
Use F5 in the retail match to save; the main-menu Load Game resolves the map
by its checkpoint SHA-256, not its displayed name.

## Implemented
- Shared `RetailSkin` and logical 1120x760 canvas; original PCX art is loaded
  at runtime from `local.mix` / `neutral.mix`, with archive-specific CRC and
  dimension validation. Nine-slice button borders, hover/press states,
  original arrows, flags, status lights and panel textures. CJK system-font
  fallback; no font files bundled. Missing art is explicitly labelled.
- Main menu: Campaign, Skirmish, Load Game, Options, Exit. Prototype moved
  under Options / Developer Tools. Options affect only current menu-session
  defaults, not persistent graphics/audio settings.
- New campaign browser for author-provided loose MAP/MPR/YRM files under
  `--campaign-dir`; faction filters, mission briefing, embedded map preview
  (or original faction emblem), clear launch gating. Set `[ChronoStormScenario]`
  `Enabled=yes`, optionally `Faction=Allied`/`Soviet`, `Briefing=...`, and provide
  the existing RB10 named trigger sections. See `README_RB12_1.md` and
  `tools/rb121_campaign_checkpoint.py` for a tested custom mission example.
  Native numeric triggers are not yet executable. No stock campaign maps are
  included or silently substituted. A valid author script can still fail
  runtime art or placement validation.
- Skirmish lobby: 97 original map records in the supplied RA2 archives,
  actual embedded previews, searchable named-first list, page arrows,
  original buttons and 8 derived player slots. Faction, spawn, CPU count,
  starting credits and difficulty use the existing `StockSetup`. Colors,
  opponent factions and start assignment remain automatic FFA rules; teams,
  superweapons and tech-level toggles not implemented.
- Main menu returns after a game. A campaign session does not open the
  skirmish lobby on the `lobby` exit action.

## Verification
441 full-engine unittest cases passed (13 added, no skips).
`python -m tools.rb122_ui_probe --assets ... --output ...` rendered all four
pages from the user's RA2 archives, exercised menu events, loaded a real
stock skirmish and completed a custom mission (QA-only loose derivative).
17/17 selected PCX resources loaded. Screenshots are actual SDL rendering,
not generated mockups. The test uses headless SDL and injected events, not
human play. YR-specific artwork, native original campaigns, persistent
settings and original fonts/animations are not claimed compatible.
VXL/HVA, bridge layers, and gameplay changes remain outside this UI round.
No proprietary MIX, extracted UI art, fonts, or game maps are included in
the source archive or repository.
