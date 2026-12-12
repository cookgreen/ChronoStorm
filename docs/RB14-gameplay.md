# RB14 gameplay follow-up
- Common edge gate now rejects height discontinuities unless a validated bridge or single-level TMP slope permits the edge. Exact native directional slope masks remain to be validated.
- Live building footprints are centralized; movement checks newly obstructed in-flight edges. Visual sprite overlap is not necessarily a collision.
- Neutral/special skirmish placements are normalized; engineer capture and periodic ProduceCashAmount/Delay income are implemented provisionally. Original capture damage thresholds, capture bonus, animation flag and checkpoint persistence of capture/temporal timers remain open.
- Left click on enemy/capturable target can issue an order; right click still works. Temporal warheads charge to erasure instead of regular explosive damage. Full freeze, release, exact timing and other special weapon effects remain open.
- Actual voxels.vpl is loaded from mounted assets and used as indexed color lookup. VXL footer normal-table type and per-voxel normal indices now use the published TS/RA2 vectors. Unknown types fall back to geometry. Exact light orientation and section selection still need native screenshot comparisons. Missing VPL is explicitly reported. Format reference: https://modenc.renegadeprojects.com/VPL
- No claim of real-map validation without player assets. Original logo unchanged.
