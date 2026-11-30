# Retail Asset Validator

From repository root (Windows PowerShell):

    python -m tools.retail_asset_validator --assets assets/mix --edition ra2 --output retail-validation.json

For quicker map-only validation:

    python -m tools.retail_asset_validator --assets assets/mix --edition ra2 --maps-only --output retail-maps.json

Use --edition yr for Yuri's Revenge. The assets directory must contain your
own original MIX installation files. No original bytes are exported.

Checks every discovered multiplayer catalog map and loose map in the
specified directory; validates map terrain references, overlay and terrain
art with production loaders, placement artwork and start cells. Full mode
also checks effective MIX entries classified as SHP/TMP/VXL/HVA and tries
registered infantry/vehicle/building factory art per available theater.
The JSON contains map results, per-category counts, failures and skips.
Exit code 1 means at least one detected failure; 0 means no detected failures,
not proof of complete retail compatibility. Unknown hash-only archive entries,
overridden copies, aircraft gameplay, campaign behavior, and actual match
simulation are outside verified coverage. The archive signature checks are
conservative and may misclassify ambiguous binary files. Run locally for
real asset results; CI uses synthetic fixtures.
