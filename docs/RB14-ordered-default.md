# Ordered RLE default migration

Ordered RLE replaces the retired rectangular Splat implementation. Default game and voxel-lab settings select ordered and native remap. Existing splat configuration is accepted as an alias to ordered (not an executable raster path). Explicit solid/fixed diagnostic options remain. Geometry errors use Fixed with existing ordered_fallbacks / ordered_last_error diagnostics. Missing VPL retains ordered geometry using unchanged palette indices; this is an unshaded compatibility path, not native lighting. Native565 remains independently opt-in, since its map-light adapter is provisional.

No edits required to stock game assets or INI. The earlier V37–42 reports document the candidate's real-resource validation. Full native image parity, terrain slope, and Windows interactive battles are distinct outstanding acceptance domains.

`--ordered-runtime-audit` now uses the actual Rules-derived UnitFactory defaults, rejects non-ordered configurations, and does not force house HSV for ground vehicles. The shadow regression uses a real synthetic VXL/HVA structure and checks alpha 128, opaque body, unchanged opaque silhouette when shadows are disabled, and zero fallbacks.
