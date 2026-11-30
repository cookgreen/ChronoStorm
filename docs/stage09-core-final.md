# Core systems refinement

This branch adds animated multipart VXL/HVA surfaces (body, optional TUR and
BARL pairs), shared per-pixel CPU depth for voxel splats, geometry-derived
surface-normal lighting and bounded animation cache. The camera projection,
attachment offsets, voxel splat geometry and lighting are approximate; the
indexed Westwood normal tables and exact muzzle/elevation/recoil behavior are
not implemented. No retail files were available to validate the renderer.

Vehicle movement supports rectangular configurable foundations, endpoint
reservations, heading-dependent turn delays and provisional SpeedType
terrain categories. The foundation must be supplied in the art definition.
Stock vehicle footprints, authentic locomotors and terrain enum mapping are
not certified. Harvester docking includes a timed unload, goal reservations
and blocked-route retry; existing HVA cycles can play during docking, not
a dedicated stock refinery door animation. Independent house visibility
supports terrain height occlusion and detector-gated cloaking; combat and
extended skirmish AI use current intelligence, with simple exploration.
Radar requires a live radar building and adequate power; the extended
synthetic UI allows clicking its minimap to center the camera.

The old synthetic scenario and synthetic fixture tests remain regression
tests, not visual acceptance. The strict real-asset probe from PR #9 still
requires a user-owned RA2/YR installation and an extracted real map. No
actual retail asset or map run was performed here. A full real-resource
skirmish is not yet implemented. Do not certify original compatibility
or merge as a completed release until real-resource visual and gameplay
validation succeeds.
