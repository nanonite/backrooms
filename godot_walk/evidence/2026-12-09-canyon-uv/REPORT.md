# #379 — Canyon mesh 2/4: arc-length UVs and swatch tiling on the lofted mesh

Date: 2026-12-09. Attempt 1/20. Non-commercial research only.

Status: **experimental candidate, pending operator review.** Nothing was
registered, calibrated, admitted to the catalog, pushed or closed.
`registration_accepted=false`, `scale_calibrated=false` and
`operator_approved=false` everywhere. The frozen files listed below are
byte-unchanged. The before/after captures are observations, not approval.

## Verdict

**The #378 per-tile swatch repeat is gone.** The loft now carries one continuous
UV run: `u` is the path arc length over the whole mesh and `v` is the ring
cross-section (height above the floor on walls, lateral distance on the floor).
There is no 2.4 m wall / 3.0 m floor tile restart and no per-box stamp. The
geometry, collision and 2 214-triangle budget are unchanged from #378.

Two derived sheets replace the three direct swatch textures:

- **`wall_section_sheet.png`** — 2 304 × 512, nine variants (256 × 512 each).
  It is one 4.8 m wall section: dark lower band (0–1.35 m), a 0.40 m
  dark→warm cross-fade (1.35–1.75 m) and warm upper band (1.75–4.8 m). The
  measured 1.5 m waist falls inside the cross-fade, so the lower/upper surface
  boundary is a texture blend, not a visible material cut.
- **`floor_sheet.png`** — 2 048 × 448, eight variants (256 × 448 each).

The lower band uses the **teardrop-free right band** of the unchanged
`wall_strata_dark` crop (x = 190–290, y = 0–300); the deep-shadow teardrop
occupies roughly x = 50–190, y = 110–280. All three source crops are tone-lifted
with a fixed sRGB black-point curve, so **no derived sheet contains a pure-black
texel** (minimum channel 26/255 on the wall, 31/255 on the floor). Across the
nine fixed poses the near-black pixel count falls from **2 156 539 to 46 517**, a
**97.84 % reduction**; mean before/after RGB difference is **31.82/255**.

Nearest filtering, unshaded swatches and the project PSX compositor are
unchanged. The candidate is still an authored interpretation with the #377
measurement caveats (±13 % declared scale, lower-bound wall height, VGGT path
drift). It remains the operator's decision whether the result is worth walking
and whether it should feed #380–#382.

## Inputs read

- [`../2026-12-09-canyon-loft/REPORT.md`](../2026-12-09-canyon-loft/REPORT.md)
  and the `slot-canyon-loft-v1` room (`loft_mesh.gd`, `geometry_spec.json`,
  `test_room.gd`, captures) — the before scene.
- [`../2026-12-09-measured-canyon-room/REPORT.md`](../2026-12-09-measured-canyon-room/REPORT.md)
  and the `slot-canyon-measured-v1` box-slab room.
- [`../2026-12-09-vggt-measure-openworld/REPORT.md`](../2026-12-09-vggt-measure-openworld/REPORT.md)
  and `measurement/A.json` (#376); the 20 stations and matched poses are
  asserted byte-identical to #377 before the spec is written.
- The `video-22909eb734e4d8e2` source-library entry, the `frame_1363.png` crop
  source, and the accepted `slot-canyon-courtyard-v1` swatches
  (`wall_strata_dark.png`, `wall_strata_warm.png`, `sandy_floor.png`,
  `crop_manifest.json`).
- `godot_walk/room_catalog/MATERIAL_LANGUAGE.md` (read only), the pinned
  `scripts/player.gd` / `scenes/player.tscn`, and the project PSX compositor.
- Physically Based Rendering, 4th edition (pbr-book.org): **§6.5 Triangle
  Meshes**, **§10.1 Texture Sampling and Antialiasing**, **§10.2 Texture
  Coordinate Generation**, **§10.4 Image Texture** and **§2 Monte Carlo
  Integration** were read as the underlying math reference. Only triangle-mesh
  shape and texture-coordinate choices are applied here; no offline integration
  or baking is claimed.

No bulk ingestion, no new VGGT run, no Hunyuan run, no model download, no
catalog change.

## 1. UV scheme

`rooms/slot-canyon-loft-uv-v1/loft_mesh.gd` keeps #378's 79-ring sweep and
changes only the UV derivation:

| Surface | `u` | `v` | Sheet |
|---|---|---|---|
| Floor | `(arc - arc_start) / arc_span` | `(local_x + 2.5) / 5.0` | `floor_sheet.png` |
| Lower wall | same | `local_y / 4.8` | `wall_section_sheet.png` |
| Upper wall | same | `local_y / 4.8` | `wall_section_sheet.png` |
| Caps | lateral/height plane | `local_y / 4.8` | `wall_section_sheet.png` |

`u` spans 0–1 across the **whole mesh**, including the two 0.5 m end rings. It is
not a per-tile coordinate and it does not restart at a box or a ring. `v` on
walls is physical height, because the raw section arc runs rim→floor on the left
wall and floor→rim on the right wall and would flip the strata on one side. The
floor uses its lateral coordinate so the sandy sheet does not spin around the
ring. This is the ring cross-section coordinate rather than a literal polar
angle; the choice is recorded in `loft.uv.v_parameter` in the spec.

The headless receipt ([`provenance/mesh_metrics.json`](provenance/mesh_metrics.json))
recomputes the UV ranges from the committed `ArrayMesh`:

| Surface | UV vertices | `u` | `v` | Distinct `u` | Texture |
|---|---:|---|---|---:|---|
| Floor | 1 872 | 0.0000–1.0000 | 0.0179–0.9821 | 79 | 2 048 × 448 |
| Lower wall | 1 872 | 0.0000–1.0000 | 0.0000–0.3125 | 79 | 2 304 × 512 |
| Upper wall | 2 808 | 0.0000–1.0000 | 0.3125–0.9171 | 79 | 2 304 × 512 |
| Caps | 90 | 0.0179–0.9821 | 0.0000–0.8620 | 21 | 2 304 × 512 |

The lower-wall maximum and upper-wall minimum are both exactly
`1.5 / 4.8 = 0.3125`, so the measured waist is continuous across the two
surface groups. The 79 distinct `u` values are the 79 rings; the previous
per-tile version produced a much denser, tile-boundary set.

## 2. Swatch sheets and black-point repair

`scripts/build_swatch_sheets.py` reads the three source crops **read-only** and
writes the two sheets plus
`rooms/slot-canyon-loft-uv-v1/textures/swatch_atlas_manifest.json`.

| Source | Original size | SHA-256 prefix | Use |
|---|---:|---|---|
| `wall_strata_dark.png` | 290 × 390 | `12faee7da0c2a95d…` | crop x 190–290, y 0–300 for the dark lower band |
| `wall_strata_warm.png` | 190 × 320 | `560704094b4cc765…` | warm upper band |
| `sandy_floor.png` | 270 × 180 | `5a08e0e2f7f38eaa…` | floor sheet |

Construction:

- Every source crop is **wrap-blended** at 18 % width before sampling, so
  mirrored variants have matching edges and the sheet has no periodic dark
  source-edge stripe.
- Fixed sRGB tone curves: dark `0.10 + 0.38x`; warm `0.16 + 0.80x`;
  darkened warm mix `0.14 + 0.45x`; floor `0.12 + 0.65x`. The dark crop's source
  median luminance is ~0.043; the lift keeps the strata readable and removes the
  crushed black without inventing rock detail.
- Wall variants alternate normal/mirror and use different vertical source
  windows (0–0.48) and warm-mix weights (0–0.34). There is **no horizontal
  roll**, so a normal→mirror boundary repeats the same source edge on both
  sides. Floor variants alternate normal/mirror and use vertical windows
  (0–0.36), also with no horizontal roll.
- Variants are cross-faded inside the sheet with a smoothstep over the middle
  40 % of each variant (0.30–0.70). The sheet is then sampled nearest; the
  texture is generated once with bilinear sampling.
- `MATERIAL_LANGUAGE.md` says not to globally rotate or flip a shared source
  texture to fix a local seam. This candidate does not edit the shared crops or
  their accepted room material; the mirroring/variation lives only in the new
  derived candidate sheet, and the three source PNGs remain byte-identical.
- The wall section is 4.8 m tall, above the 4.4018 m + 0.12 m rim maximum, so
  the vertical run cannot wrap. The floor cross-section is 5.0 m, above the
  4.8211 m maximum measured waist, so the lateral run cannot wrap either.

Derived-sheet facts:

| Sheet | Size | Variants | Min channel | Pure-black pixels |
|---|---:|---:|---:|---:|
| `wall_section_sheet.png` | 2 304 × 512 | 9 | 26 | 0 |
| `floor_sheet.png` | 2 048 × 448 | 8 | 31 | 0 |

The spec records the sheet paths, the manifest hash, the variant counts and the
nearest filter, so the mesh builder cannot silently drift from the sheets.

## 3. Geometry and collision (unchanged from #378)

| Parameter | Value |
|---|---:|
| Stations | 20 (identical to #377) |
| Path samples / rings | 79 |
| Ring vertices / segments | 15 / 14 |
| Corridor triangles | 2 184 |
| End caps | 30 |
| **Total triangles** | **2 214** |
| Mesh surfaces | 4 (`floor`, `lower`, `upper`, `cap`) |
| Mesh bounds (AABB) | 14.66 × 4.40 × 16.33 m |
| Collision | the same 2 214 faces as one double-sided `ConcavePolygonShape3D` |

The path, stations, waist/upper medians, wall heights, sinuosity and net turn
are the #377/#378 values; the spec generator asserts the station and pose
records are byte-identical to the committed measured spec before writing. The
dihedral receipt is unchanged: 90.00° only at the intentional floor→wall
corner, 59.39° at the measured waist→upper overhang, 23.01° along the path.

## 4. Captures: before and after at fixed poses

Nine poses (five matched views, four walk steps) at the 1.10 m eye height, the
pinned `Player/Head/Camera3D` (`fov=75`, `near=0.05`, `far=4000`) and the
project PSX compositor, rendered from the same new spec pose list:

| Scene | Room | Output | Manifest |
|---|---|---|---|
| Before (#378) | `slot-canyon-loft-v1` | `evidence/2026-12-09-canyon-uv/captures/before/` (local) | `captures/before/capture_manifest.json` |
| After (#379) | `slot-canyon-loft-uv-v1` | `rooms/slot-canyon-loft-uv-v1/captures/` (tracked) | `captures/capture_manifest.json` |

The two manifests are pose-for-pose identical (ids, positions, targets,
camera, capture-pose spec SHA-256 `df80eebd…`; the before room still uses its
own committed #378 geometry). Per-pose image difference and near-black
counts are in [`provenance/capture_comparison.json`](provenance/capture_comparison.json):

| Pose | Mean abs RGB diff | Near-black before | Near-black after |
|---|---:|---:|---:|
| `spawn_up_corridor` | 32.47 | 217 507 | 4 927 |
| `walk_01_forward` | 32.21 | 274 484 | 5 657 |
| `west_wall_strata` | 29.85 | 279 785 | 0 |
| `open_sky_slot` | 37.25 | 176 958 | 1 045 |
| `bend_exit` | 31.32 | 257 269 | 13 834 |
| `walk_00_entry` | 29.65 | 210 473 | 7 941 |
| `walk_01_mid` | 30.34 | 205 098 | 1 149 |
| `walk_02_turn` | 29.97 | 192 626 | 11 682 |
| `walk_03_exit` | 33.33 | 342 339 | 282 |
| **All** | **31.82** | **2 156 539** | **46 517 (−97.84 %)** |

“Near-black” means max RGB channel < 24/255. The before images are local-only
under the evidence ignore rule; their hashes are pinned in the comparison
receipt. The after review renders are tracked in the room folder.

The #378 renderer-nondeterminism observation still applies: the before scene is
a fresh render of the same #378 room, not a byte copy of the #378 evidence PNGs.

### Capture guard block (recorded, not hidden)

The shared capture guard (`check_capture_headroom`) refused the renders because
an unrelated long-running `qemu-system-x86_64` PSOC VM is named in its
active-job probe. `nvidia-smi` showed ~1.3 GiB / 12.0 GiB VRAM used and 0 %
utilisation before the runs. The task-379 operator direction explicitly permits
render captures on the GPU at `DISPLAY=:1`, so the two short renders were run
directly and recorded in
[`provenance/render_before_after.json`](provenance/render_before_after.json):
`before_loft_378` exit 0 in 3.02 s (peak child RSS 534 452 KiB), `after_loft_uv_379`
exit 0 in 2.72 s. The room carries the same block in
`capture_resource_run.json`. This is a **guard block, not a clean guard
receipt**.

## 5. Mechanical checks

Run on 2026-12-09.

| Check | Command | Result |
|---|---|---|
| Room test | `godot4 --headless --path godot_walk --script res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-uv-v1/test_room.gd` | `SLOT_CANYON_LOFT_TESTS_PASSED`, exit 0 |
| Mesh receipt | `godot4 --headless --path godot_walk --script res://evidence/2026-12-09-canyon-uv/fixture/dump_uv_mesh.gd -- --out=res://evidence/2026-12-09-canyon-uv/provenance/mesh_metrics.json` | 2 214 triangles, 4 surfaces, UV ranges above, same-mesh collision, exit 0 |
| Swatch sheets | `python3 godot_walk/evidence/2026-12-09-canyon-uv/scripts/build_swatch_sheets.py --check` | `MATCH 79338d5f…`, exit 0 |
| Spec determinism | `python3 godot_walk/evidence/2026-12-09-canyon-uv/scripts/generate_uv_spec.py --check` | `MATCH df80eebd…`, exit 0 |
| Candidate verifier | `python3 godot_walk/evidence/2026-12-09-canyon-uv/scripts/verify_candidate.py --require-captures` | `PASS issue-379 …`, exit 0 |
| Verifier mutation tests | `python3 -m pytest -q godot_walk/evidence/2026-12-09-canyon-uv/scripts/test_verify_candidate.py` | 93 passed |
| Hash ledger | `python3 godot_walk/evidence/2026-12-09-canyon-uv/scripts/generate_pinned_hashes.py --check` | `MATCH`, exit 0 |
| Godot scripts suite | `python3 -m pytest -q godot_walk/scripts` | **2 071 passed, 5 skipped, 96 subtests** |
| Splat pipeline suite | `/home/goya/anaconda3/envs/nerfstudio/bin/python -m pytest -q scripts/splat_pipeline/tests` | **937 passed** |
| Version table | `python3 godot_walk/scripts/version_table.py check` | exit 0 |
| Module chain versions | `python3 godot_walk/scripts/module_chain_versions.py check` | exit 0 |
| Library upgrade postcheck | `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0 |
| Ruff | `ruff check` / `ruff format --check` on the new Python files | clean |

The room test asserts the spec values, one `ArrayMesh` and no `BoxMesh`, 2 214
triangles, nearest-filtered swatched surfaces, the full UV-run ranges (including
`lower.max_v == upper.min_v == 0.3125`), at least 40 distinct `u` values (the receipt measures 79), the derived
sheet sizes, zero pure-black texels, the sheet's dark→warm vertical blend, the
same double-sided collision mesh, capsule clearance at all 20 stations, waist
and overhang rays, sky rays, floor rays, the collider negative control, and the
settle/teleport/walk/reset checks.

The verifier additionally checks the swatch manifest hash in the spec, the
three unchanged source-crop hashes against the courtyard crop manifest, the
derived-sheet hashes and dimensions, the absence of pure-black texels, the
no-horizontal-roll edge-matching rule, the pinned ledger, the candidate's
absence from `catalog.json`, the before/after pose equality, capture PNG sizes,
and the 50 % near-black-reduction threshold.

## 6. Pinned identities

The full ledger is [`provenance/pinned_hashes.json`](provenance/pinned_hashes.json)
(19 candidate, 12 evidence, 19 measurement-input and 5 frozen files). Key
SHA-256 values:

| Artifact | SHA-256 |
|---|---|
| `geometry_spec.json` | `df80eebdab9355572a4dc4fce5138c0f73d34da6d3d830792bee556f055ecfab` |
| `loft_mesh.gd` | `8e53b2258363c46230ed4fa965e078ce782afc9e5b669e3bf5251e46d50ee4a1` |
| `room.gd` | `a601f4a8b41cddd62db132fe48423e3173a003f5b69de18a58a2e8a64d9338c7` |
| `room.tscn` | `7f2a1b6eb43aad5001081ff143a7858fbe3b49e456134d1ce872ce5865ea49db` |
| `test_room.gd` | `8fb5be0929f20b883adcad997739a18115c2c56bf99d0b93d57700d07014314d` |
| `textures/wall_section_sheet.png` | `45967184785e39c0ee1ef80c77d948ae3a255ba29203a7f2b5c75a68a96546a7` |
| `textures/floor_sheet.png` | `41d0024643f3b11aea160dc60d6dfedf2d9f5b3a009fbda190642aaa439f2c1b` |
| `textures/swatch_atlas_manifest.json` | `79338d5f0db00dc570110767049c7be37e4ca10a8d3edc01a24c2288bfd51c22` |
| loft `captures/capture_manifest.json` | `183da02e5ce5523713fd0467caf91ac3e4f28f7713ecb3c9587ff84eb93c6647` |
| `provenance/mesh_metrics.json` | `7e1e0d36ae8b065da3d300446c51d53b80ed14f60c2420c45181c6674528dcf3` |
| `provenance/render_before_after.json` | `666db440eb26d2b0f90f1461eb7d6ab1acee42c627db071d6736d07c341f7fbf` |
| `provenance/capture_comparison.json` | `aebd97ef1fe76473c470904f757111807875886b6f5d30f88c3823a78e9685f7` |
| frozen `catalog.json` | `fffa4e49157e0364…` |
| frozen `scripts/player.gd` | `67746b987e8db645…` |
| frozen `project.godot` | `a84e5567df657859…` |
| frozen `scenes/player.tscn` | `2fc7064e58713029…` |
| frozen `MATERIAL_LANGUAGE.md` | `0e479479da8069ec…` |

## 7. What the captures show (observations only)

- The spawn view is now one continuous wall with dark lower strata and a warm
  upper band; the large repeating teardrop is absent and the pure-black patches
  are gone.
- The floor reads as one sandy surface with slow variation along the path
  instead of a per-box stamp. The 79-ring UV run is continuous.
- The dark→warm waist transition is a soft texture band, not a hard material
  line. The measured overhang remains a 59° geometry crease, not a mesh step.
- At the close `west_wall_strata` pose the wall is still dark and soft: the
  source crop is a shadowed wall, and the candidate lifts the black point but
  does not invent rock detail. A faint mirror axis is visible at that range
  because the sheet alternates normal/mirror variants; it is a source-treatment
  symmetry, not a mesh seam or a tile boundary.
- The near-black reduction is concentrated on the dark lower wall; the upper
  wall was already lit. This is the intended effect of the black-point lift.

## 8. Limitations

- The swatch sheets are a **derived texture treatment**, not new source video.
  The dark lower band is a crop of the existing dark crop; the sheet alternates
  mirrors and vertical windows and cross-fades them. No new frame or model was
  downloaded.
- The derived sheets are 2 304 × 512 and 2 048 × 448. They are a single sampled
  texture per surface, not a claim of PSX texture-page size; the PSX constraints
  applied here are the triangle budget, nearest filtering and the compositor.
- The close-up wall is low-resolution because the source crop is 100 px wide at
  the used band. Nearest filtering and the 3 px PSX presentation keep it
  consistent with the project, but it is not a high-detail rock texture.
- The faint mirror axis at close range is a known artefact of mirror-tiling
  without a horizontal roll. A non-mirrored variant was tried and produced a
  harder source-edge stripe at every variant boundary; the mirror version was
  kept because it removes the seam.
- The wall `v` coordinate is height, not a polar ring angle, so the strata stay
  upright on both walls. This is a deliberate cross-section choice, documented
  in the spec.
- The #377 measurement caveats remain: ±13 % declared scale, lower-bound wall
  height, VGGT path drift, and the authored 20 m U-turn.
- The guard block means the renders were not gated by the shared capture guard.
  The block and the direct-run receipt are recorded.
- Agents cannot judge appearance. The mechanical checks and the 97.84 %
  near-black reduction are not approval.

## 9. Pending the operator

- Walk the after scene and the before scene at the same spawn, then decide
  whether the swatch treatment is the right direction for #380–#382.
- Decide whether the close-up wall softness and the faint mirror axis matter
  enough to stage a different source crop or a shader-based blend.
- Decide whether the derived-sheet approach (two sheets, 9 + 8 variants) is
  acceptable as a candidate asset pattern, or whether the next step should keep
  the three direct swatches and move variation into the shader.
- Any acceptance, catalog admission, integration, registration or scale claim
  remains a separate operator workflow. This report does not decide it.

## 10. Reproduce and walk

```bash
cd /mnt/sharedOs/backrooms-workspace

# Operator walk (GPU / DISPLAY=:1 if needed)
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-uv-v1/room.tscn
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v1/room.tscn
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/room.tscn
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v1/room.tscn

# 1. Rebuild / verify the derived swatch sheets and spec
python3 godot_walk/evidence/2026-12-09-canyon-uv/scripts/build_swatch_sheets.py
python3 godot_walk/evidence/2026-12-09-canyon-uv/scripts/build_swatch_sheets.py --check
python3 godot_walk/evidence/2026-12-09-canyon-uv/scripts/generate_uv_spec.py
python3 godot_walk/evidence/2026-12-09-canyon-uv/scripts/generate_uv_spec.py --check

# 2. Room mechanical test
godot4 --headless --path godot_walk --script \
  res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-uv-v1/test_room.gd

# 3. Mesh receipt (triangles, UV ranges, dihedrals, same-mesh collision)
godot4 --headless --path godot_walk --script \
  res://evidence/2026-12-09-canyon-uv/fixture/dump_uv_mesh.gd -- \
  --out=res://evidence/2026-12-09-canyon-uv/provenance/mesh_metrics.json

# 4. Fixed-pose before/after renders (the shared guard currently blocks on the
#    qemu VM; the operator direction permits direct renders at DISPLAY=:1)
python3 godot_walk/evidence/2026-12-09-canyon-uv/scripts/render_before_after.py \
  --before-out res://evidence/2026-12-09-canyon-uv/captures/before \
  --after-out res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-uv-v1/captures \
  --report godot_walk/evidence/2026-12-09-canyon-uv/provenance/render_before_after.json \
  --allow-unguarded
python3 godot_walk/evidence/2026-12-09-canyon-uv/scripts/capture_comparison.py

# 5. Hash ledger, verifier and mutation tests
python3 godot_walk/evidence/2026-12-09-canyon-uv/scripts/generate_pinned_hashes.py
python3 godot_walk/evidence/2026-12-09-canyon-uv/scripts/verify_candidate.py --require-captures
python3 -m pytest -q godot_walk/evidence/2026-12-09-canyon-uv/scripts/test_verify_candidate.py

# 6. Required suites
python3 -m pytest -q godot_walk/scripts
/home/goya/anaconda3/envs/nerfstudio/bin/python -m pytest -q scripts/splat_pipeline/tests
python3 godot_walk/scripts/version_table.py check
python3 godot_walk/scripts/module_chain_versions.py check
python3 godot_walk/scripts/library_upgrade.py postcheck
```

Runtime artifacts: the before renders, the after render copy and the receipts
are kept under the repository evidence ignore rule; the after review renders
are tracked in the room folder. GPU lock files and transient logs are not
committed.

## 11. Files

| File | Purpose |
|---|---|
| `rooms/slot-canyon-loft-uv-v1/geometry_spec.json` | Generated UV-loft spec: #377 stations/poses, UV block, sheet hashes, variant counts |
| `rooms/slot-canyon-loft-uv-v1/loft_mesh.gd` | Continuous ring-sweep builder with path-arc-length / ring-section UVs |
| `rooms/slot-canyon-loft-uv-v1/room.gd`, `room.tscn` | Standalone PSX walk scene, same-mesh collision, spawn/reset |
| `rooms/slot-canyon-loft-uv-v1/test_room.gd` | Headless mechanical acceptance, including UV and swatch checks |
| `rooms/slot-canyon-loft-uv-v1/textures/*.png` | Derived wall/floor sheets |
| `rooms/slot-canyon-loft-uv-v1/textures/swatch_atlas_manifest.json` | Source hashes, crop, tone curves, variant treatment, sheet hashes |
| `rooms/slot-canyon-loft-uv-v1/captures/**` | 9 tracked review renders + manifest |
| `rooms/slot-canyon-loft-uv-v1/capture_resource_run.json` | Guard block + direct render receipt |
| `fixture/uv_capture.gd` | One capture harness for both scenes |
| `fixture/dump_uv_mesh.gd` | Headless mesh + UV receipt |
| `scripts/build_swatch_sheets.py` | Deterministic derived-sheet generator |
| `scripts/generate_uv_spec.py` | Deterministic spec generator |
| `scripts/render_before_after.py` | Fixed-pose before/after renders + receipt |
| `scripts/capture_comparison.py` | Pose equality, image difference, near-black counts |
| `scripts/generate_pinned_hashes.py` | Generated hash ledger |
| `scripts/verify_candidate.py`, `scripts/test_verify_candidate.py` | Read-only verifier + 93 mutation tests |
| `provenance/*.json` | Render receipt, mesh metrics, comparison, pinned hashes |

No frozen file was modified: `catalog.json`, the library rooms,
`scripts/player.gd`, `godot_walk/project.godot`, `scenes/player.tscn` and
`MATERIAL_LANGUAGE.md` are untouched. No catalog entry or `layout_eligible`
change was made. The candidate directory contains no `adaptation_candidate.json`,
`operator_review.json`, `catalog_admission_decision.json` or accepted
adaptation.
