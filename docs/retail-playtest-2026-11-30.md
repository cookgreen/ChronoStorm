# Retail playtest correction pass

Source: user-supplied Windows screenshot and seven observed issues. The
screenshot predates the patch. Infantry sequence order is an independent
counterclockwise mapping; VXL heading math is unchanged. HARV now checks
separate turret/barrel art, but the exact visual defect is unverified
without the original VXL/HVA sample. Building BibShape and additional
animation tags are loaded; production/special animations currently use
the idle first/loop frame and do not yet follow authentic activation.
Placement uses only a colored footprint. Refinery construction attempts
one free harvester at a legal exit (blocked exits report a message);
transport checks footprint/static connectivity and does not require power
to mine. Maps with zero ore still cannot yield resources. Sidebar slots
use a fixed 50-pixel pitch and aspect-fit icons plus a power meter.
Camera keyboard and edge motion are mutually exclusive and normalized;
map bounds permit centering on edge cells. Retail positioning, sprite
orientation and resource flow require Windows validation.
