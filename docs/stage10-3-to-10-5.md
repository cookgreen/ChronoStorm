# Stage 10.3–10.5 — Base management, radar and render optimization

Implementation pass; retail resource acceptance and measured performance remain pending.

- 10.3: Repair and Sell sidebar buttons enter click modes. Sale removes an operational own building and refunds 50% of its base cost (prototype; no infantry or reverse buildup). Repair toggles per building and spends credits at discrete one-second intervals, up to 10% max HP per second. G enters factory rally mode: select an own operational barracks/war factory, then a free map cell. Newly produced non-harvesters attempt to move there; blocked/unreachable rally routes do not prevent production. Right click cancels interaction modes.
- 10.4: Cache radar terrain/fog by visibility revision, map identity, size and faction; draw current entity markers separately. Allied and Soviet radar palettes differ, but retail side-specific SHP mounting and full sidebar fidelity remain outstanding.
- 10.5: Reuse per-limb voxel lighting for repeated color/normal pairs within a single raster. No changes to projection, authored forward-axis calibration, geometry or palette semantics. Benchmark results and real VXL/HVA visual checks are still needed.

Synthetic regression tests cover ownership, refund, building lifecycle, repair costs, rally validation and radar cache invalidation. No original game assets included.
