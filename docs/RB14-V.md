# RB14-V — Retail voxel rendering fidelity
Status: candidate implementation and validation tools; not verified against native RA2/YR reference captures.
## V.1–V.5
- V.1: configurable VoxelLighting. Default stock factory uses retail candidate, old linear mode retained. Phobos reports approximate native vector (0.201,-0.907,-0.362); our candidate flips Z pending coordinate verification. Corrected/custom modes presently use the same candidate quantizer; no claim of native slope correction.
- V.2: signed linear and diffuse/rational-specular quantizers, table count bounds, VPL palette/header preserved. Motivated by public VPL research, not native proof. See https://modenc2.markjfox.net/VPL and https://phobos.readthedocs.io/en/stable/Fixed-or-Improved-Logics.html.
- V.3: VPL-defined remap interval, rules HSV input, source-ramp ordering and post-VPL output mapping. Skirmish colors still use fallback roster colors; exact Westwood HSV ramp unknown.
- V.4: map Ambient/Ground/Level/RGB and placed light-emitting structures with static radial falloff; terrain, SHP, building art and VXL use sample. UI/fog unaffected. RGB tint approximation, not native 6-bit palette computation. Dynamic lamps, weather storms and native fullbright exceptions not implemented.
- V.5: shared inverse-transpose, independent body/turret yaw and barrel pitch. Actual terrain-induced chassis pose and native slope lighting offset not implemented.
## V.6–V.7
`python -m tools.voxel_lab --assets "D:/Games/RA2" --output lab --units HTNK MTNK APOC --view`
Exports native-resolution transparent body images, atlas, pose manifest and palette/VPL SHA256. Set --mode legacy for baseline, --light X Y Z for candidate vectors (ChronoStorm coordinates), --owner / --hsv, --theater, --turret, --frame, --elevation, --ambient, --tint. Atlas viewer scrolls with arrows. Aircraft preview does not imply playable aircraft.
`python -m tools.voxel_compare reference.png lab/HTNK_h00_t00_f0_e0_body.png --reference-mask ref-mask.png --align 4 --output comparison`
Use exact native 1:1 scale. Capture unselected unit over flat terrain, record edition/theater/heading/turret/frame, supply foreground mask when opaque. Compare raw and integer-aligned IoU, common-mask MAE, union MAE, global luminance SSIM, difference PNG. No resizing or hidden automatic mask assumptions.
`python -m tools.voxel_calibration probe --vpl /path/voxels.vpl --output /test-mod/probe.vpl`
Probe maps all inputs of level i to index 64+i. Only use inside a separate test MOD with distinguishable known palette colors, never overwrite original assets. Record observed levels and transformed normals in JSON list, e.g. [{"normal":[0,0,1],"section":17}] (illustrative only).
`python -m tools.voxel_calibration fit --samples samples.json --output fit.json`
Ranks discrete axis/sign permutations and quantization parameters. Does not claim native fit without observed samples. No original game resources included.
For screenshot-driven ranking, render candidate atlas folders with different --light/--mode/--specular parameters. Use `python -m tools.voxel_calibration fit-images --cases reference-cases.json --candidates legacy retail custom --output image-fit.json`. Case entries contain body_file, reference, optional crop, mask and align; paths are relative to the case manifest. Ranking penalizes both color error and outline disagreement. A reference and its mask must come from the same pose at native resolution.
## V.8
Voxel surface cache keys include profile, illumination bins, pose and shadow; map tint cache bounded by byte budget, no source surface mutation. New regression tests and frozen CLI help smoke checks. No FPS claim without retail assets and benchmark.
Windows EXE: --voxel-lab, --voxel-compare, --voxel-calibrate accept same parameters. Original PNG logo unchanged.
