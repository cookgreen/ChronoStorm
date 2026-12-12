# Official ChronoStorm logo

The approved master asset is `crs-logo.webp` at the repository root. It must be stored and shipped byte-for-byte unchanged. Do not redraw, resize, recolor, crop, strip metadata, or re-encode this source.

SHA-256: `f3aaed1afdb31333fd70e0d114763d26275976e4847ea397b89fdd605ff3dfc1`

Git blob ID: `694badcda4c27960d2c66b1c32a4720aad4582e6`

The Windows build reads the source, verifies SHA-256, generates a separate multi-resolution ICO in the temporary build directory, sets the executable icon via PyInstaller, and copies the untouched master WebP and derived ICO into the portable release. Missing or altered master artwork stops packaging. The frozen smoke test verifies the copy again.

Windows builds are maintained on main; launch the Windows Player Build workflow there. The legacy build branch can dispatch the same workflow against main.
