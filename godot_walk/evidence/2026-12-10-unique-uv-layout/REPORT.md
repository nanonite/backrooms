# #395 — Loft unique two-sided UV layout

Date: 2026-12-10. Attempt 1/20. Non-commercial research only.

Status: **experimental candidate; gates measured, not approved.**
`registration_accepted=false`, `scale_calibrated=false`,
`operator_approved=false`. No library room, catalog entry or frozen file was
edited. No push and no issue close. The candidate room is
`slot-canyon-loft-v3-unique`; geometry, normals, vertex colours, indices,
stations, strata and the vertex-AO bake are **byte-identical** to
`slot-canyon-loft-v2`; only the UV arrays and the wall sheet differ.

## Verdict

**The generator now has a spec-driven `uv_layout` option. `unique_two_sided`
puts the left wall in `u ∈ [0, 0.5]` and the right wall in `u ∈ [0.5, 1.0]` of a
4 608 × 512 atlas, and makes `v` proportional to the real ring section arc
instead of height. Per-triangle texel density on the corridor stays inside
**1.73×** (min 77.3 / median 93.2 / max 133.6 px/m); the #385 swatch baseline
on the same mesh is **4.51×** (59.9 / 102.5 / 270.2), and its u-axis peak is
**694.86 px/m**, reproducing #394's 695 px/m sliver number. The swatch path in
the new generator is bit-identical to the old builder, so existing rooms are
untouched.**

This fixes both defects #394 found:

1. **Both walls mapped onto the same `u`.** The swatch layout used
   `u = arc / 21.1795 m` for both sides, so a fused texture had one texel for
   two different surfaces. The unique layout gives each side its own half of
   the atlas (2 304 px each; nominal 108.8 px/m at the centreline).
2. **`v` was uniform in height and collapsed at the overhang/waist slivers.**
   The unique layout uses the accumulated ring section arc from the floor edge,
   so a near-horizontal overhang segment gets the same texel density as a
   vertical wall segment. The measured corridor ratio drops from 4.51× to
   1.73×.

The right half of the candidate atlas is a **horizontal mirror** of the
committed #385 sheet. That is a deliberate demonstration that two distinct
walls fit in the atlas; it is not new rock detail, and a later capture-to-
texture pass can paint real left/right content into the two halves.

## Inputs read first

- `godot_walk/evidence/2026-12-10-capture-to-texture-fallback/REPORT.md`
  (#394, side split and G5 minimum failure).
- `godot_walk/evidence/2026-12-09-canyon-fix-v2/REPORT.md` (#385, the swatch
  UV run, sheet build and matched-capture harness).
- `slot-canyon-loft-v2/loft_mesh.gd` and `geometry_spec.json` (the generator
  and the UV block this task extends), `room.gd`, `test_room.gd`.
- #378/#379/#380/#381 evidence for the ring, subdivision and bake lineage.

No download, install or pip. Python was system `python3` (numpy 2.5.3, Pillow
10.2.0) for the evidence scripts; Godot 4.6.3 rendered the two short capture
sets on `DISPLAY=:1`.

## 0. Assets and licence

No new source frame is introduced. The candidate wall atlas is built entirely
from the already-committed #385 `wall_section_sheet.png` (SHA-256
`0eecf139…`); the floor sheet is a byte copy. The full v2 reference captures
stay under
`/mnt/sharedOs/backrooms-track-a-runtime/unique-uv-layout/captures/`; the nine
v3 frames are committed in the candidate room exactly as #385 committed its own
captures, and only eight 320 × 180 JPEG crops are committed in `crops/`. The
mesh dumps stay under the same runtime directory. There is no
`registration_accepted`, `scale_calibrated` or `operator_approved` claim
anywhere.

## 1. The layout

Both layouts are selected by `loft.uv.uv_layout` in the spec. The builder
defaults to `"swatch"` when the key is absent, so the v2 spec still produces
exactly the #385 UVs.

| | `swatch` (#385) | `unique_two_sided` (#395) |
|---|---|---|
| wall `u` | `(arc − arc_start) / 21.1795` for both walls | left `0.5·(s + (S−L_j)/2)/S`, right `0.5 + 0.5·(s + (S−L_j)/2)/S` |
| wall `v` | `height / 4.8` | accumulated section arc from the floor edge `/ 5.1459` |
| floor `u` | `(arc − arc_start) / arc_span` | per-column path arc, centred, `/ 26.1596` |
| floor `v` | `(x + 2.5) / 5.0` | same lateral distance |
| wall sheet | 2 304 × 512 (nine 256 px cells) | 4 608 × 512 (two 2 304 px halves) |
| sides | shared half | left = first half, right = second half |

Here `s` is the accumulated 3-D path length along a longitudinal vertex column,
`L_j` is that column's total length, and `S = max_j L_j` on the side. The
offset `(S − L_j)/2` centres each column inside its half so neither end row
collapses into a zero-width u strip. `v` uses the actual displaced ring points,
so the strata displacement is paid for in the cross-section arc.

The floor keeps its own sheet (2 048 × 448) and its lateral `v`; only its `u`
moves to the per-column arc, which removes the same U-turn compression from the
walked floor.

Declared spans (from `uv_layout_model.py`, a float64 model of the same ring
sweep):

| Span | Value |
|---|---:|
| left wall longest column | 26.4969 m |
| right wall longest column | 18.2513 m |
| floor longest column | 26.1596 m |
| wall section arc (left/right) | 5.1459 m |

Nominal wall density: 2 304 / 26.4969 = **86.95 px/m** on the left, 2 304 /
18.2513 = **126.24 px/m** on the right, 512 / 5.1459 = **99.5 px/m** vertically.
The left/right asymmetry is real: the corridor turns left, so the left wall is
the outside of the U-turn. Both are inside 1.45× of each other and inside the
2× target.

## 2. Texel density

Measured from the dumped v3 mesh by `scripts/texel_density.py`; the metric is
`sqrt(uv_area · sheet_px / triangle_area_3d)` in texels per metre. Per triangle,
not per quad, so the triangulation shear is included.

| Surface | Triangles | Min | Median | Max | Max/min |
|---|---:|---:|---:|---:|---:|
| floor | 472 | **77.3** | 83.8 | 100.4 | **1.30** |
| lower wall | 1 180 | 91.6 | 106.2 | 118.8 | **1.30** |
| upper wall | 1 180 | 83.6 | 108.6 | 133.6 | **1.60** |
| cap (not visible) | 50 | 99.2 | 99.2 | 99.2 | 1.00 |
| wall combined | 2 360 | 83.6 | 106.2 | 133.6 | **1.60** |
| **corridor combined** | **2 832** | **77.3** | **93.2** | **133.6** | **1.73** |

Baseline, the same geometry with the #385 swatch layout:

| Surface | Min | Median | Max | Max/min |
|---|---:|---:|---:|---:|
| floor | 69.5 | 93.1 | 211.0 | 3.03 |
| lower wall | 75.9 | 107.2 | 270.3 | 3.56 |
| upper wall | 59.9 | 103.6 | 207.1 | 3.46 |
| wall combined | 59.9 | 105.5 | 270.3 | 4.51 |
| **corridor combined** | **59.9** | **102.5** | **270.2** | **4.51** |

The swatch's worst **u-axis** sample is **694.86 px/m** on the inside of the
U-turn, which is #394's reported 695 px/m. The unique layout's per-face
geometric mean never leaves 1.73×, so the target "within 2×" is met for the
wall, the floor and the corridor together.

## 3. Geometry, determinism and regression

The v3 builder was run four ways by `fixture/compare_layouts.gd`:

| Build | Result |
|---|---|
| v2 builder + v2 spec | committed swatch baseline |
| v3 builder + v2 spec | `swatch_uv_identical=true`, `swatch_geometry_identical=true`, `swatch_colour_identical=true` |
| v3 builder + v3 spec | `unique_geometry_identical=true`, `unique_colour_identical=true`, `unique_uv_differs=true` |
| both | vertex hash `1f4e47ae…` and colour hash `05ab517a…` identical |

Concretely:

* **2 882 triangles**, 60 rings × 25 vertices, floor/lower/upper/cap surfaces,
  byte-identical positions, normals, colours and indices.
* The v3 spec carries the v2 stations, authored path, matched poses,
  measurement, strata block, subdivision block and vertex-AO block verbatim.
* `ao_bake.json` is a deterministic reissue: the `vertices` and `stats`
  payloads are copied verbatim from v2 (the bake was not recomputed because
  the mesh is identical); only `candidate`, `issue` and the
  `geometry_spec_sha256` receipt change. The mesh colour hash is unchanged.
* The new generator's `swatch` path is bit-identical to the v2 builder, so
  every existing room keeps its output.
* The swatch layout is still the default for a spec without `uv_layout`.

## 4. The candidate room

`godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v3-unique/`

| File | Note |
|---|---|
| `loft_mesh.gd` | v3 generator; `swatch` and `unique_two_sided` paths |
| `geometry_spec.json` | v2 geometry + `uv_layout: unique_two_sided` + spans/density |
| `room.gd`, `room.tscn` | same room logic, v3 paths and UV metadata |
| `test_room.gd` | v2 acceptance plus atlas-half, span and hash pins |
| `ao_bake.json` | deterministic #395 reissue of the byte-identical bake |
| `textures/wall_section_sheet.png` | 4 608 × 512 side-split atlas |
| `textures/floor_sheet.png` | byte copy of the v2 floor sheet |
| `textures/swatch_atlas_manifest.json` | side-split manifest |
| `shaders/open_sky.gdshader` | byte copy of the #385 sky |
| `captures/` | nine matched 1152 × 648 frames |

Headless acceptance:

```bash
godot4 --headless --path godot_walk \
  --script res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v3-unique/test_room.gd
```

Result: `SLOT_CANYON_LOFT_V3_UNIQUE_TESTS_PASSED`. It checks the atlas halves
(left `u ≤ 0.5`, right `u ≥ 0.5`), the declared u/v spans against the GDScript
metrics, the floor-edge `v = 0` / rim `v = 1` bounds, the pinned vertices and
colours, the walk/collision suite and the open-sky/spec metadata.

## 5. Matched captures vs `slot-canyon-loft-v2`

Nine fixed poses (five matched views, four walk steps), the same harness, pose
list, camera and PSX compositor for both arms:

```bash
# candidate (tracked)
DISPLAY=:1 godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v3-unique/room.tscn

# baseline (the swatch room, for comparison)
DISPLAY=:1 godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/room.tscn

# headless re-render of both captures (writes the candidate captures/)
python3 godot_walk/evidence/2026-12-10-unique-uv-layout/scripts/render_matched.py --force
```

| Pose | Mean abs RGB | Changed px | Detail ratio | HF corr vs v2 |
|---|---:|---:|---:|---:|
| `spawn_up_corridor` | 16.001 | 86.05 % | 0.9961 | 0.7446 |
| `walk_01_forward` | 14.041 | 87.98 % | 1.0161 | 0.7516 |
| `west_wall_strata` | 14.173 | 90.42 % | 0.9925 | 0.7752 |
| `open_sky_slot` | 14.683 | 74.17 % | 1.0248 | 0.8115 |
| `bend_exit` | 17.620 | 87.85 % | 0.9960 | 0.7566 |
| `walk_00_entry` | 14.096 | 87.66 % | 1.0081 | 0.7482 |
| `walk_01_mid` | 15.156 | 88.08 % | 1.0021 | 0.7546 |
| `walk_02_turn` | 17.375 | 87.35 % | 1.0173 | 0.7521 |
| `walk_03_exit` | 14.069 | 87.96 % | 0.9906 | 0.7560 |
| **All** | **15.246** | — | **1.0048** | **0.7612** |

The frame changes are large because the right wall now samples the mirrored
half and the wall `v` uses 5.1459 m of section arc instead of 4.8 m of height,
which shifts the strata a little. High-pass correlation stays at 0.76 and the
detail ratio is 1.00, so the same rock structure is still in the same place;
this is a UV/appearance change, not a new mesh. The 320 × 180 crops in `crops/`
are the committed review images.

## 6. Guard and render record

The #346 guard was evaluated, not bypassed. It reports the unrelated
`qemu-system-x86_64` VMs as active jobs, so it blocks:

```
GPU preflight blocked by active job(s): … qemu-system-x86_64 …
```

The task-395 operator direction permits short render captures on the shared GPU
at `DISPLAY=:1`; both renders ran in about 3.1–3.3 s each with no other process
touched. The guard block, GPU snapshots, exact commands and frame hashes are in
`provenance/render_runs.json`.

## 7. Hashes

| Artifact | SHA-256 |
|---|---|
| v3 `geometry_spec.json` | `4025a660308c5fd94d96e10592cec905406fefd03dcadbc5d13486446a338edc` |
| v3 `loft_mesh.gd` | `ce26ff2cd93b00e3e84a2acac7abca15145582dd5f3c4da26e761ee63c269bce` |
| v3 `room.gd` | `2fa15026ea8a379a562a31462d32639307b699c50a5d478bc51fdddcd1cddc5f` |
| v3 `test_room.gd` | `345b58f72d94006c1ff03c706d5ec8ffff32132ed7d54aaa9ca2dd61602c146e` |
| v3 `ao_bake.json` | `d11bec34635a769b1a1733a4be42d29fb0f1c7dc5df6def0bdec51883011092f` |
| v3 wall atlas 4 608 × 512 | `342d4eb0fbe8e13ce8eb9c5658531017876c1e7f0cd0651c88b58e298c5c148d` |
| v3 floor sheet 2 048 × 448 | `d96c883da2f0b582c6ac3204c36d035e19614a9a1ec423c689517e531c99f6b8` |
| v3 atlas manifest | `0f0a0263b5bd534aa820254471fee447536551308a0942dc9c3abb158c0008ea` |
| v3 capture manifest | `693490b5d67339d6a0544224b74b49cd138eadc21fa6da52ef923b17d1369981` |
| #385 wall sheet (source) | `0eecf139385f29f1c4a5691d4dc63d0bcf443f026e626a23b5d6b1bca6942acb` |
| #385 spec (source) | `50041ebb27bc4eda5417647a043ed9520b6315ab01d8e44e8c57969d094c7300` |
| `provenance/layout_comparison.json` | `bc52c6e8960c81afbb4a7bba0b499dc6a93c4d6f7e1277a3589368d587897a10` |
| `provenance/texel_density.json` | `bf7412f5ff209324b7475c6f1d643a4c76bf9d54142b6318e51e883699529581` |
| `provenance/capture_comparison.json` | `2e055729318661d09109b0e9e283812a3538f56ecce3bfe8496fb08e987be92a` |
| `provenance/render_runs.json` | `a3bbaa227483c9c44d1ec8b6bb807973c8b9620ae30d314be204c2111c48837a` |
| `provenance/pinned_hashes.json` | `4bb498329eaa72bee7d5587b4ee913007310ce08fa3e4c7d3b0b0ed2ed336079` |

Frozen files (`catalog.json`, `scripts/player.gd`, `project.godot`,
`MATERIAL_LANGUAGE.md`) and the five pre-existing loft rooms are re-hashed by
`test_unique_uv_layout.py`; the table is
`provenance/pinned_hashes.json`.

## 8. What this cannot test

* **Fused content.** The right half is a mirror of the committed sheet, not a
  captured unique texture. It proves the UV *space* is distinct; a later
  capture-to-texture run must paint real left/right content into the halves.
* **G5 source density.** This task fixes the layout stretch, not the source
  resolution. #394's cross-canyon coverage and 0.118 minimum are unchanged;
  the layout no longer adds its own 4.5× stretch on top.
* **Seams under a fused sheet.** There is no seam correction; the right-half
  mirror was chosen to make u = 0.5 continuous, but a real fused texture will
  need its own seam handling.
* **Appearance approval.** Crops and captures are observations, not operator
  approval. The operator walks the room.

## 9. Reproduce

```bash
cd /mnt/sharedOs/backrooms-workspace
S=godot_walk/evidence/2026-12-10-unique-uv-layout/scripts

python3 $S/build_unique_sheets.py
python3 $S/generate_uv_layout_spec.py
python3 $S/reissue_ao_bake.py
python3 $S/reissue_ao_bake.py --check
python3 $S/generate_uv_layout_spec.py --check
python3 $S/build_unique_sheets.py --check

godot4 --headless --path godot_walk \
  --script res://evidence/2026-12-10-unique-uv-layout/fixture/compare_layouts.gd \
  -- --out=<runtime>/layout_comparison.json
python3 $S/texel_density.py --force
python3 $S/render_matched.py --force
python3 $S/compare_captures.py
python3 $S/build_crops.py
python3 $S/generate_pinned_hashes.py
python3 $S/generate_pinned_hashes.py --check

python3 -m pytest -q $S
godot4 --headless --path godot_walk \
  --script res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v3-unique/test_room.gd
python3 -m pytest -q godot_walk/scripts
/home/goya/anaconda3/envs/nerfstudio/bin/python -m pytest -q scripts/splat_pipeline/tests
python3 godot_walk/scripts/version_table.py check
python3 godot_walk/scripts/module_chain_versions.py check
python3 godot_walk/scripts/library_upgrade.py postcheck
ruff check $S && ruff format --check $S
```

## 10. Checks

| Check | Result |
|---|---|
| Evidence tests (`pytest -q …/unique-uv-layout/scripts`) | **16 passed** |
| v3 room acceptance (`test_room.gd`) | **passed** |
| Godot scripts suite (`pytest -q godot_walk/scripts`) | **2 071 passed, 5 skipped, 96 subtests** |
| Splat pipeline suite (nerfstudio) | **949 passed** |
| Version table | exit 0, 44 entries checked |
| Module chain versions | exit 0, `valid: true` |
| Library upgrade postcheck | exit 0, 2 748 seals, 0 problems |
| Ruff check / format | clean |
| Determinism | spec, sheet, bake and pinned hashes all `--check` clean |
| Geometry regression | vertex/colour hashes identical to v2 |
| Texel density target | unique corridor **1.73×** ≤ 2×; swatch 4.51× |
| Capture guard | recorded `blocked` (qemu VMs), renders run per operator direction |

## 11. Files

| File | Purpose |
|---|---|
| `scripts/uv_layout_model.py` | float64 ring model: spans, UV tables, quad density |
| `scripts/generate_uv_layout_spec.py` | deterministic v3 spec |
| `scripts/build_unique_sheets.py` | 4 608 × 512 side-split atlas + manifest |
| `scripts/reissue_ao_bake.py` | deterministic #395 bake receipt |
| `scripts/texel_density.py` | per-triangle density table from the mesh dump |
| `scripts/render_matched.py` | both capture arms with the guard record |
| `scripts/compare_captures.py` | matched pose/frame comparison |
| `scripts/build_crops.py` | 320 × 180 review crops |
| `scripts/generate_pinned_hashes.py` | frozen/existing/candidate hash table |
| `scripts/test_unique_uv_layout.py` | determinism/regression tests |
| `fixture/compare_layouts.gd` | four-way builder comparison |
| `fixture/dump_loft_mesh.gd` | read-only mesh dump |
| `fixture/v3_capture.gd` | matched-capture harness |
| `provenance/*.json` | comparisons, density, renders, pinned hashes |
| `crops/*.jpg` | eight 320 × 180 review crops |
