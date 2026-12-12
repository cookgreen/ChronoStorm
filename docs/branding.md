# Official ChronoStorm logo

The approved master asset is `crs-logo.png` at the repository root. It must be stored and shipped byte-for-byte unchanged. Do not redraw, resize, recolor, crop, strip metadata, or re-encode this source.

SHA-256: `c2e5d734a206870e78f1a389bb595ff39e02c1b668c807eae9356639620fb982`

Git blob ID: `5aeb8c0a9b6350b1f99d58486a9605e4a070ed37`

The Windows build reads the source, verifies SHA-256, generates a separate multi-resolution ICO in the temporary build directory, sets the executable icon via PyInstaller, and copies the untouched master PNG and derived ICO into the portable release. Missing or altered master artwork stops packaging. The frozen smoke test verifies the copy again.

Windows builds are maintained on main; launch the Windows Player Build workflow there. The legacy build branch can dispatch the same workflow against main.
