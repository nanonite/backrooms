# #385 — Canyon loft v2: open-sky wedge, swatch streaking and sandstone grade

Date: 2026-12-09. Attempt 1/20. Non-commercial research only.

Status: **experimental candidate, pending operator review.** Nothing was
registered, calibrated, admitted to the catalog, pushed or closed.
`registration_accepted=false`, `scale_calibrated=false` and
`operator_approved=false` everywhere. The frozen files listed below are
byte-unchanged. The captures are observations, not approval.

## Verdict

**The dark wedge was the panorama background, not geometry, and it is now an
open-sky gradient; the horizontal band steps are gone and the wall stretch is
halved; the grey wall grade is replaced with a per-channel sandstone grade
measured against the source panorama.** The new room is
`slot-canyon-loft-v2`. The #381 room and the #379/#380 rooms are untouched.

Three things were diagnosed with probes rather than assumed:

1. **The dark wedge at the top of the spawn view is not the loft end cap.** The
   `diagnose_wedge.gd` fixture rebuilds the committed mesh and ray-casts the
   spawn and `walk_02_turn` poses. Every wedge pixel is a **NO_HIT**: no
   triangle is in front of it. The same rays at 14-38° elevation land on the
   camera-centred panorama's own dark canyon wall (20-70/255 RGB), because the
   panorama is a photograph of a *closed* canyon whose blue sky is only a narrow
   zenith slit. The room was already open-topped; the background was filling the
   opening with dark rock. This is the task's third hypothesis: *the real
   no-ceiling region rendered dark*.
2. **The horizontal streaking has two causes.** (a) The #379 variants shifted
   their vertical source windows by 0.12-0.48 of the sheet, so the horizontal
   strata jumped at every 2.24 m cell seam — the visible "steps". (b) The
   teardrop-free band of `wall_strata_dark` is 100 source pixels wide but was
   stretched across a 2.24 m cell, while the same crop covered 2.4 m in 300
   pixels vertically: **42.5 px/m horizontally against 125 px/m vertically, a
   2.94x stretch**. The floor had the opposite error, 36 px/m laterally against
   102 px/m along the path, a 2.83x stretch across the walked width.
3. **The walls were grey because the neutral black-point lift desaturated them.**
   `0.10 + 0.38x` adds the same constant to every channel. The wall sheet's mean
   saturation was **0.377** and its median hue **9.2°**, against the panorama
   rock's **0.545** and **12.9°**. The wall sheet's luminance was already right
   (0.221 vs 0.207); the chroma was not.

The candidate fixes all three with the existing geometry, the existing #381
vertex-AO bake and the existing source crops. It changes only the derived
sheets, the wall/floor UV run and the sky material. It is still **2 882
triangles**, the same 25 × 60 ring grid, the same same-mesh collider, the same
13 % width band and the same capsule clearance.

## Inputs read

- [`../2026-12-09-canyon-vertex-ao/REPORT.md`](../2026-12-09-canyon-vertex-ao/REPORT.md)
  and `slot-canyon-vertex-ao-v1` (the before scene and the borrowable bake).
- [`../2026-12-09-canyon-loft/REPORT.md`](../2026-12-09-canyon-loft/REPORT.md),
  [`../2026-12-09-canyon-uv/REPORT.md`](../2026-12-09-canyon-uv/REPORT.md) and
  [`../2026-12-09-canyon-displace/REPORT.md`](../2026-12-09-canyon-displace/REPORT.md)
  (the loft, arc-length UV and strata lineage).
- [`../2026-12-09-measured-canyon-room/REPORT.md`](../2026-12-09-measured-canyon-room/REPORT.md)
  and [`../2026-12-09-vggt-measure-openworld/REPORT.md`](../2026-12-09-vggt-measure-openworld/REPORT.md)
  (#376/#377 stations and matched poses).
- The accepted `slot-canyon-courtyard-v1` swatches
  (`wall_strata_dark.png`, `wall_strata_warm.png`, `sandy_floor.png`) and the
  `video-22909eb734e4d8e2` source panorama, all read-only.
- `godot_walk/room_catalog/MATERIAL_LANGUAGE.md` (read only), the pinned
  `scripts/player.gd` / `scenes/player.tscn`, the project PSX compositor and
  preset.
- Physically Based Rendering, 4th edition: §10.1-10.3 texture sampling,
  coordinate generation and filtering (why the *source* pixel density, not the
  output sheet size, decides whether a streak is a sampling artefact).

No bulk ingestion, no model download, no Hunyuan/VGGT run, no catalog change.

## 1. The dark wedge

The wedge is background. The probe evidence:

```
godot4 --headless --path godot_walk --script \
  res://evidence/2026-12-09-canyon-fix-v2/fixture/diagnose_wedge.gd -- \
  --pose=spawn --probes='430,60;430,120;430,180;430,240;470,120;380,120;500,30'
```

| Pose | Wedge probe elevations | Triangle hits | Background |
|---|---|---:|---:|
| spawn | 11.5-38.2° | 0 / 7 (the 11.5° floor-edge probe hits the corridor) | 6 / 7 |
| walk_02_turn | 19.9-28.4° | 0 / 5 | 5 / 5 |
| open_sky_slot | 74-82° | 0 (the sky slit) | 4 / 6 |

The panorama's rock pixels at those directions are `~20-70/255` — dark rock,
not sky. **The end-cap fans are never hit** (the caps are 0.5 m behind the spawn
and around the U-turn), so they neither cause the wedge nor need changing. The
cap decision is recorded as *justified, kept unchanged*: editing them would move
the geometry and invalidate the #381 bake for no visible gain.

The fix is an open-sky treatment: a custom sky shader
(`shaders/open_sky.gdshader`, `shader_type sky`) samples the panorama through
`SKY_COORDS` below 10° elevation and blends over 10-24° to a warm-to-blue sky
gradient. Every rim the camera sees is still a mesh triangle, so the treatment
cannot hide geometry. Colour of the spawn wedge region:

| Region (1152 × 648 box) | Before | After |
|---|---:|---:|
| spawn wedge, mean RGB | 62.1 / 32.3 / 25.2 | 149.9 / 123.2 / 113.3 |
| spawn wedge, mean luminance | 38.1 | 128.2 |
| spawn wedge, near-black pixels | 4 697 | 1 |
| walk_02_turn wedge, mean luminance | 33.7 | 163.0 |

## 2. Horizontal streaking

Two changes, both measured:

* **No more vertical window shifts.** Every wall variant now shares one vertical
  alignment, so a horizontal strata band is continuous across a cell seam. The
  #379 per-variant shifts (0.12-0.48) are removed and recorded as
  `vertical_variant_shift: 0.0`.
* **The wall stretch is halved and the floor is fixed.** The dark band is
  cropped to its flat lower 160 px (`y 140-300`) instead of the full 300 px, and
  one nine-variant sheet spans the whole 21.18 m UV run (2.353 m cells, no
  repeat). That cuts the wall's horizontal stretch from **2.94x to 1.57x**
  (42.5 → 72.9 px/m horizontally vs 66.7 px/m vertically). The floor sheet
  mirror-tiles its 180 px source three times across the 5.0 m cross-section
  instead of stretching it, which takes the floor from **2.83x to 0.94x**
  (36 → 108 px/m laterally vs 102 px/m along the path).

| Metric | #379/#381 | #385 |
|---|---:|---:|
| Wall horizontal source density | 42.5 px/m | 72.9 px/m |
| Wall vertical source density | 125 px/m | 66.7 px/m |
| Wall anisotropy (h/v) | 0.34 (2.94x stretch) | 0.64 (1.57x stretch) |
| Floor lateral source density | 36 px/m | 108 px/m |
| Floor anisotropy (h/v) | 2.83 (2.83x stretch) | 0.94 |

This is a **halving, not an elimination, of the wall stretch** — stated plainly.
The source crop is a photograph of a rounded canyon corner, so a 100 px slice
cannot cover 2.35 m without either stretching or repeating. The candidate
chooses a moderate stretch with no repetition and no band steps; the source's
remaining arc is real rock at a less distorted proportion, not a repeated tile.

## 3. The sandstone grade

The grade is a per-channel affine map with a small tinted floor (not a neutral
lift), chosen to match the panorama rock pixels:

| Sheet | Mean RGB | Luminance | Saturation | Median hue |
|---|---|---:|---:|---:|
| #379 wall sheet (before) | 0.304 / 0.201 / 0.177 | 0.221 | 0.377 | 9.2° |
| **#385 wall sheet** | **0.364 / 0.190 / 0.130** | **0.223** | **0.610** | **13.7°** |
| Source panorama rock | 0.291 / 0.186 / 0.179 | 0.207 | 0.545 | 12.9° |
| #385 floor sheet | 0.396 / 0.216 / 0.149 | 0.247 | 0.616 | 16.1° |

The rendered wall follows: the spawn right-wall box moves from saturation
**0.437 → 0.616** at almost the same luminance (**52.4 → 51.5**), and the
`west_wall_strata` box from **0.375 → 0.604** saturation and **46.4 → 49.9**
luminance. No sheet contains a pure-black texel; the wall sheet's minimum
channel is 0.06 and the floor's is 0.10. Near-black pixels (`max channel < 24`)
across the nine matched poses fall from **51 045 to 11 537**.

## 4. Geometry, collision and walkability are unchanged

| Quantity | #381 | #385 |
|---|---:|---:|
| Triangles | 2 882 | 2 882 |
| Ring vertices / rings | 25 / 60 | 25 / 60 |
| Surfaces | floor / lower / upper / cap | same |
| Collision faces | 2 882, double-sided `ConcavePolygonShape3D` | same |
| Mesh vertex hash | unchanged from #380 | unchanged |
| Vertex-AO bake | 1 502 vertices, seed 381 | byte-identical statistics, reissued against this spec |
| Max wall cross-section dihedral | 57.90° | 57.90° |
| Max longitudinal dihedral | 17.54° | 17.54° |
| Floor-wall dihedral | 90.00° | 90.00° |
| Waist / overhang width deviation | 1.98 % / 3.36 % | 1.98 % / 3.36 % |
| Capsule blocked | 0 | 0 |
| Teleport / forward / lead walk / reset | pass | pass |

The bake was reissued (`issue: 385`, new spec hash) from the same geometry and
seed; its numbers are identical to #381 (`ao 0.000-1.000`, mean 0.157;
`colour 0.718-1.585`, mean 0.920; warm top delta 0.116).

## 5. Captures: identical poses, before and after

Nine fixed poses (five matched views, four walk steps) at the 1.10 m eye
height, the pinned camera and the project PSX compositor:

| Scene | Room | Output |
|---|---|---|
| Before (#381) | `slot-canyon-vertex-ao-v1` | `evidence/2026-12-09-canyon-fix-v2/captures/before/` (local, ignore rule) |
| After (#385) | `slot-canyon-loft-v2` | `rooms/slot-canyon-loft-v2/captures/` (tracked) |

The two manifests are pose-for-pose identical (ids, positions, targets, camera,
walk fractions). Per-pose numbers are in
[`provenance/capture_comparison.json`](provenance/capture_comparison.json):

| Pose | Mean abs RGB diff | Changed pixels | Detail before → after | Near-black before → after |
|---|---:|---:|---|---|
| `spawn_up_corridor` | 21.14 | 98.7 % | 21.998 → 23.002 | 5 719 → 2 512 |
| `walk_01_forward` | 21.71 | 98.2 % | 22.046 → 22.763 | 5 664 → 2 161 |
| `west_wall_strata` | 13.30 | 98.8 % | 22.544 → 22.391 | 83 → 459 |
| `open_sky_slot` | 48.97 | 99.6 % | 23.104 → 22.249 | 1 000 → 36 |
| `bend_exit` | 31.28 | 98.7 % | 23.593 → 22.956 | 14 039 → 788 |
| `walk_00_entry` | 21.17 | 98.4 % | 24.242 → 22.863 | 9 475 → 4 233 |
| `walk_01_mid` | 23.49 | 98.6 % | 21.285 → 22.726 | 1 575 → 620 |
| `walk_02_turn` | 30.97 | 98.8 % | 22.396 → 22.425 | 13 193 → 535 |
| `walk_03_exit` | 16.03 | 98.7 % | 21.284 → 22.924 | 297 → 193 |
| **All** | **25.34** | — | mixed | **51 045 → 11 537** |

The difference is large because the sky treatment and the grade touch almost
every pixel; it is not a quality score. `west_wall_strata` is the only pose
where near-black pixels rise (83 → 459) — the regraded lower band is warmer but
its deepest texels are slightly darker than the #381 lift, and that pose looks
almost straight into the lower band.

## 6. Capture guard block (recorded, not hidden)

The shared capture guard (`check_capture_headroom`) still refuses the renders
because unrelated long-running `qemu-system-x86_64` VMs are named in its
active-job probe (and another OpenCode worker is running). The task-385 operator
direction explicitly permits render captures on the GPU at `DISPLAY=:1`
(another operator process may share the GPU; never touch it), so the two short
renders were run directly and recorded in
[`provenance/render_runs.json`](provenance/render_runs.json): `before_381`
exit 0 in 3.01 s, `after_loft_v2` exit 0 in 3.24 s. This is a **guard block,
not a clean guard receipt**. Two renders are not bit-identical because the PSX
ordered dither leaves about 1.3 % of pixels within 12/255 between runs.

## 7. Mechanical checks

Run on 2026-12-09.

| Check | Command | Result |
|---|---|---|
| Room test | `godot4 --headless --path godot_walk --script res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/test_room.gd` | `SLOT_CANYON_LOFT_V2_TESTS_PASSED`, exit 0 |
| Wedge diagnosis | `godot4 --headless --path godot_walk --script res://evidence/2026-12-09-canyon-fix-v2/fixture/diagnose_wedge.gd -- --pose=spawn --probes='430,60;430,120;430,180;430,240'` | 4/4 `NO_HIT` |
| Bake geometry | `godot4 --headless --path godot_walk --script res://evidence/2026-12-09-canyon-fix-v2/fixture/dump_bake_geometry.gd -- --out=res://evidence/2026-12-09-canyon-fix-v2/provenance/bake_geometry.json` | 1 502 vertices, 2 882 triangles, exit 0 |
| Spec determinism | `python3 …/scripts/generate_loft_v2_spec.py --check` | `MATCH 50041ebb…`, exit 0 |
| Sheet determinism | `python3 …/scripts/build_fix_sheets.py --check` | `MATCH feffa40c…`, exit 0 |
| Bake determinism | `python3 …/scripts/bake_vertex_ao.py --check` (nerfstudio env) | `MATCH 1d920f04…`, exit 0 |
| Capture comparison | `python3 …/scripts/capture_comparison.py --check` | `MATCH 69155663…`, exit 0 |
| Evidence tests | `python3 -m pytest -q godot_walk/evidence/2026-12-09-canyon-fix-v2/scripts` | **8 passed** |
| Candidate verifier | `python3 …/scripts/verify_candidate.py --require-captures` | `PASS issue-385 …`, exit 0 |
| Hash ledger | `python3 …/scripts/generate_pinned_hashes.py --check` | `MATCH eeecf8cc…`, exit 0 |
| Godot scripts suite | `python3 -m pytest -q godot_walk/scripts` | **2 071 passed, 5 skipped, 96 subtests** |
| Splat pipeline suite | `/home/goya/anaconda3/envs/nerfstudio/bin/python -m pytest -q scripts/splat_pipeline/tests` | **937 passed** |
| Version table | `python3 godot_walk/scripts/version_table.py check` | exit 0 |
| Module chain versions | `python3 godot_walk/scripts/module_chain_versions.py check` | exit 0 |
| Library upgrade postcheck | `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0 |
| Ruff | `ruff check` / `ruff format --check` on the new Python files | clean |

The room test asserts the spec, one `ArrayMesh` and no `BoxMesh`, 2 882
triangles, the 25/60 ring layout, nearest-filtered unshaded swatches with
`vertex_color_use_as_albedo`, the rebaked colour channel, the new wall UV run
(nine 2.353 m cells across the path), the isotropic sheet densities, the open-sky
shader material and its blend band, the unchanged collision, the 13 % width
band, capsule clearance, and the settle/teleport/walk/reset checks.

The verifier additionally recomputes the sheet hashes and grade statistics,
checks the anisotropy receipts, the bake's spec hash and statistics, the room
wiring, the pose-identical manifests and the wedge/near-black measurements, the
frozen hashes, the candidate's absence from `catalog.json`, and the pinned
ledger. Its mutation tests break each invariant in a temporary copy.

## 8. Pinned identities

The full ledger is [`provenance/pinned_hashes.json`](provenance/pinned_hashes.json)
(20 candidate, 14 evidence, 7 source and 5 frozen files). Key SHA-256 values:

| Artifact | SHA-256 |
|---|---|
| `geometry_spec.json` | `50041ebb27bc4eda5417647a043ed9520b6315ab01d8e44e8c57969d094c7300` |
| `ao_bake.json` | `1d920f0484b2eb9db98718e5edfdad76b71619a14dd380dd33ae26c9fc3afeec` |
| `loft_mesh.gd` | `ad6684fbde1448f432a9b9d59ce1e8dac721409b0f351c72a3d14e33b16a8e30` |
| `room.gd` | `3522731637266b3c555abe4add78db605b30f638f22e86ba1eaa27bd9a78d91b` |
| `room.tscn` | `ef924ba4390012f7d75f57c6c629a9d484ae06e522562cfb44bd57c1f592dae1` |
| `test_room.gd` | `22205ed077ef34918033bd3572d8b2b858095aa20c4b76c9e96fc570973a82ee` |
| `shaders/open_sky.gdshader` | `c68efd9a4160592c9581a03366325a389b819002d71c22d1285e3eae0aa24b7a` |
| `textures/wall_section_sheet.png` | `0eecf139385f29f1c4a5691d4dc63d0bcf443f026e626a23b5d6b1bca6942acb` |
| `textures/floor_sheet.png` | `d96c883da2f0b582c6ac3204c36d035e19614a9a1ec423c689517e531c99f6b8` |
| `textures/swatch_atlas_manifest.json` | `04a64a98d43ff8c5825de87599af29a0813cbb182824ccb2d63772c64a747a39` |
| `captures/capture_manifest.json` | `e53211294819c6ee589c56ba81ce1a3f7d58508d89703717009affb66066faba` |
| `provenance/bake_geometry.json` | `3163a9d9bdd809421542c1c964ffb4c03e950e8d6faecc4b3d9ffd2fd597967e` |
| `provenance/capture_comparison.json` | `69155663c9e1412d88f71526fbef790a7586bfbb1264413a7d885311c89ffaf7` |
| `provenance/render_runs.json` | `82fc1cf302fe26d48cdc3282d1f1f7084593de2b7780b9d97edae318801f32d5` |
| `provenance/pinned_hashes.json` | `eeecf8cc24476c0d07da4da3e3bd94e9a1fbae4a18324061b07f3644a227d8cc` |
| frozen `catalog.json` | `fffa4e49157e0364…` |
| frozen `scripts/player.gd` | `67746b987e8db645…` |
| frozen `project.godot` | `a84e5567df657859…` |
| frozen `scenes/player.tscn` | `2fc7064e58713029…` |
| frozen `MATERIAL_LANGUAGE.md` | `0e479479da8069ec…` |

## 9. What was fixed, what was only justified

This list is deliberately blunt.

**Fixed**

- The dark wedge: diagnosed as the panorama background (no geometry hit) and
  replaced with an open-sky gradient above the rim.
- The band steps: every wall variant now shares one vertical alignment.
- The floor stretch: mirror-tiled to 108 px/m laterally (from 36).
- The grey grade: per-channel sandstone grade, wall saturation 0.377 → 0.610
  and hue 9.2° → 13.7°, matched to the panorama's 0.545 / 12.9°.
- The AO bake is reissued against the new spec (identical numbers).

**Only justified, not changed**

- The end-cap fans are kept. They are not visible in any matched pose and no
  probe hits them; changing them would move geometry and invalidate the bake for
  no visible gain. If a future walk exposes them, they are the next surface to
  fix.
- The wall stretch is **halved (2.94x → 1.57x), not removed**. The 100 px source
  slice cannot cover a 2.35 m cell at native density without repeating, and a
  0.8 m repeat produced an obvious repeating chevron in an earlier iteration
  (tried and rejected; not committed). The candidate takes the no-repeat,
  moderate-stretch trade-off.
- The source's rounded-corner arcs remain in the wall texture. They are real
  rock in the accepted crop, now at less-distorted proportions; they are not
  synthesised detail and are not removed.
- The `west_wall_strata` near-black count rises slightly (83 → 459) because the
  regraded lower band's deepest texels are darker than the #379 lift.
- The sky is an authored gradient, not measured radiance; it is a treatment for
  a camera-centred background, not a physical sky model.

## 10. Limitations

- The candidate is an authored interpretation with the #377 measurement caveats
  (±13 % declared scale, lower-bound wall height, VGGT path drift, the authored
  20 m U-turn).
- The wall sheet still stretches 1.57x horizontally; a wider source crop or a
  different source would be needed to remove it. No new frame or model was run.
- The floor mirror tiling repeats the sand every ~1.67 m across the walked
  width; it is uniform sand, but the repeat is present.
- The open-sky shader threshold (10-24°) is authored. It hides no geometry, but
  a different slot profile could need a different band.
- The vertex-AO bake is per vertex on the 60 × 25 grid, so its shading is
  low-frequency; this task does not change that.
- Two renders differ by about 0.08/255 mean because of the PSX dither; the
  captures are not bit-reproducible, only pose-reproducible.
- The guard block means the renders were not gated by the shared capture guard.
- Agents cannot judge appearance. The mechanical checks, the pose-identical
  comparison and the chroma measurements are not approval.

## 11. Reproduce and walk

```bash
cd /mnt/sharedOs/backrooms-workspace

# Operator walk (GPU / DISPLAY=:1 if needed)
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/room.tscn
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-vertex-ao-v1/room.tscn

# 1. Rebuild / verify the deterministic sheets and spec
python3 godot_walk/evidence/2026-12-09-canyon-fix-v2/scripts/build_fix_sheets.py
python3 godot_walk/evidence/2026-12-09-canyon-fix-v2/scripts/build_fix_sheets.py --check
python3 godot_walk/evidence/2026-12-09-canyon-fix-v2/scripts/generate_loft_v2_spec.py
python3 godot_walk/evidence/2026-12-09-canyon-fix-v2/scripts/generate_loft_v2_spec.py --check

# 2. Dump the exact bake geometry, then reissue the vertex colours
godot4 --headless --path godot_walk --script \
  res://evidence/2026-12-09-canyon-fix-v2/fixture/dump_bake_geometry.gd -- \
  --out=res://evidence/2026-12-09-canyon-fix-v2/provenance/bake_geometry.json
/home/goya/anaconda3/envs/nerfstudio/bin/python \
  godot_walk/evidence/2026-12-09-canyon-fix-v2/scripts/bake_vertex_ao.py
/home/goya/anaconda3/envs/nerfstudio/bin/python \
  godot_walk/evidence/2026-12-09-canyon-fix-v2/scripts/bake_vertex_ao.py --check

# 3. Room mechanical test
godot4 --headless --path godot_walk --script \
  res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/test_room.gd

# 4. Fixed-pose before/after renders (the shared guard blocks on the qemu VMs;
#    the operator direction permits direct renders at DISPLAY=:1)
python3 godot_walk/evidence/2026-12-09-canyon-fix-v2/scripts/render_before_after.py
python3 godot_walk/evidence/2026-12-09-canyon-fix-v2/scripts/capture_comparison.py
python3 godot_walk/evidence/2026-12-09-canyon-fix-v2/scripts/capture_comparison.py --check

# 5. Evidence tests, ledger and candidate verifier
python3 -m pytest -q godot_walk/evidence/2026-12-09-canyon-fix-v2/scripts
python3 godot_walk/evidence/2026-12-09-canyon-fix-v2/scripts/generate_pinned_hashes.py
python3 godot_walk/evidence/2026-12-09-canyon-fix-v2/scripts/verify_candidate.py --require-captures

# 6. Required suites
python3 -m pytest -q godot_walk/scripts
/home/goya/anaconda3/envs/nerfstudio/bin/python -m pytest -q scripts/splat_pipeline/tests
python3 godot_walk/scripts/version_table.py check
python3 godot_walk/scripts/module_chain_versions.py check
python3 godot_walk/scripts/library_upgrade.py postcheck
```

Exact capture launch commands (also in `provenance/render_runs.json`):

```bash
DISPLAY=:1 godot4 --path godot_walk \
  --script res://evidence/2026-12-09-canyon-fix-v2/fixture/v2_capture.gd -- \
  --scene=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-vertex-ao-v1/room.tscn \
  --spec=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-vertex-ao-v1/geometry_spec.json \
  --out=res://evidence/2026-12-09-canyon-fix-v2/captures/before

DISPLAY=:1 godot4 --path godot_walk \
  --script res://evidence/2026-12-09-canyon-fix-v2/fixture/v2_capture.gd -- \
  --scene=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/room.tscn \
  --spec=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/geometry_spec.json \
  --out=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/captures
```

## 12. Files

| File | Purpose |
|---|---|
| `rooms/slot-canyon-loft-v2/geometry_spec.json` | #381 geometry/stations/strata/bake plus the #385 UV, open-sky and fix blocks |
| `rooms/slot-canyon-loft-v2/ao_bake.json` | Reissued deterministic 1 502-vertex bake against this spec (identical numbers) |
| `rooms/slot-canyon-loft-v2/loft_mesh.gd` | #381 builder with the split wall/floor UV run |
| `rooms/slot-canyon-loft-v2/room.gd`, `room.tscn` | Standalone PSX walk scene with the open-sky shader |
| `rooms/slot-canyon-loft-v2/shaders/open_sky.gdshader` | Panorama backdrop below 10°, sky gradient above 24° |
| `rooms/slot-canyon-loft-v2/test_room.gd` | Headless acceptance: geometry, bake, UV run, open-sky wiring, width band, capsule sweep, walk |
| `rooms/slot-canyon-loft-v2/textures/*.png` | New lower-stretch, continuous-band, graded sheets |
| `rooms/slot-canyon-loft-v2/textures/swatch_atlas_manifest.json` | Source hashes, crops, curves, anisotropy and colour receipts |
| `rooms/slot-canyon-loft-v2/captures/**` | 9 tracked review renders + manifest |
| `evidence/2026-12-09-canyon-fix-v2/fixture/diagnose_wedge.gd` | Ray-probe diagnosis of the wedge and caps |
| `evidence/2026-12-09-canyon-fix-v2/fixture/v2_capture.gd` | Matched-capture harness |
| `evidence/2026-12-09-canyon-fix-v2/fixture/dump_bake_geometry.gd` | Exact bake geometry and hash dump |
| `evidence/2026-12-09-canyon-fix-v2/scripts/build_fix_sheets.py` | Deterministic sheet builder with `--check` |
| `evidence/2026-12-09-canyon-fix-v2/scripts/generate_loft_v2_spec.py` | Deterministic spec generator with `--check` |
| `evidence/2026-12-09-canyon-fix-v2/scripts/bake_vertex_ao.py` | Reissued Monte Carlo AO bake with `--check` |
| `evidence/2026-12-09-canyon-fix-v2/scripts/render_before_after.py` | Guard-recorded before/after renderer |
| `evidence/2026-12-09-canyon-fix-v2/scripts/capture_comparison.py` | Pose match, image difference, wedge and chroma measurement |
| `evidence/2026-12-09-canyon-fix-v2/scripts/verify_candidate.py` | Read-only candidate verifier |
| `evidence/2026-12-09-canyon-fix-v2/scripts/test_verify_candidate.py` | Verifier mutation tests |
| `evidence/2026-12-09-canyon-fix-v2/scripts/generate_pinned_hashes.py` | Pin ledger |
| `evidence/2026-12-09-canyon-fix-v2/provenance/*.json` | Bake geometry, comparison, render and ledger receipts |
