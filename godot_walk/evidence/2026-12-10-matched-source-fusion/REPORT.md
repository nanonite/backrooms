# #396 — Matched-source fusion: one unique texture from the clip that built the mesh

Date: 2026-12-10. Attempt 1/20. **Non-commercial research only.**

Status: **experimental candidate; gates measured, not approved.**
`registration_accepted=false`, `scale_calibrated=false`,
`operator_approved=false`. No library room, catalog entry, `layout_eligible`
flag or frozen file was edited. No push and no issue close.

This run repeats #394 without the Cathedral-vs-Antelope mesh mismatch. Arm A
measures the 1080p Cathedral Gorge clip with VGGT, solves its own COLMAP poses,
builds a **new** loft from those stations with the #395 unique two-sided UV
layout, and fuses the real frames into one sheet per surface. Arm B projects the
720p Antelope clip (the source loft-v2 was built from) onto loft-v2's mesh with
the #376 poses. G7 is non-zero for the first time; it still misses the 2× bar,
and the report says exactly why.

## Verdict

- **G4 passes.** The Cathedral loft is 2 832 triangles, all triangle areas are
  non-degenerate, no adjacent pair has opposite normals, the wall dihedral is
  76.1°, and the 0.690 m minimum half width clears the 0.3 m player capsule by
  0.390 m.
- **G5 fails on the strict minimum and on the median.** The 4 608 × 512 atlas
  is 1.44× denser than the 1080p source at the nearest wall face (output median
  173 px/m against source 133 px/m), and far/oblique faces fall to 15.6 px/m.
  The source supplies 1.19 source px per output texel on the best axis but only
  0.76 on the worst.
- **G6 explained passes, energy fails**, exactly as #394: 0.723 explained
  against 0.639, energy 0.633 against the 0.8–1.3 band. Averaging removes
  independent JPEG/aliasing noise.
- **G7 is now a real test and still fails the bar.** Cathedral leave-four-out
  gives a median explained gain of **1.71×** (max 2.66×) against the 2× bar,
  with a low energy ratio because the 4608 × 512 sheet caps detail. #394's
  cross-canyon gain was **0.00×**; this is the first non-zero matched-source
  number. Antelope-on-loft-v2 is **0.00×** because the 3.1 m clip is stretched
  over a 20 m authored loft (6.5:1); that is a geometry mismatch, not a fusion
  failure.
- **G8 fails.** The 16-entry RGB555 palette keeps 0.538 explained on the
  controlled patch (bar 0.639) and shifts the Cathedral wall 5.68/255, above the
  3.50–3.62 display-presnap reference.
- **Matched captures.** Fusion changes 81.0 % of Cathedral pixels (mean abs RGB
  45.1, detail 1.21×, HF correlation 0.49) and 74.3 % of Antelope pixels (mean
  abs RGB 21.8, detail 1.19×, HF correlation 0.77). The 720p fusion is closer
  to its swatch because the source is already close to the swatch detail; the
  1080p fusion adds more real detail but changes the look more.

**Merge verdict: not accepted.** G4 passes, G5–G7 miss with measured reasons,
and the operator has not walked either arm. The experiment code and the
Cathedral candidate room are committed as candidates; `operator_approved`
stays false. No catalog entry, no `layout_eligible` flip, no frozen edit.

## 1. Inputs and licence

| Asset | Use | Licence | SHA-256 |
|---|---|---|---|
| `peertube/slot-canyon-cathedral-gorge.mp4` | Arm A frames, 1080p | **CC BY-SA 4.0** | `c0cf28224e8110e9…` |
| `video-22909eb734e4d8e2` Antelope clip | Arm B frames, 720p | library source | source manifest |
| `slot-canyon-loft-v3-unique` swatch sheets | fallback and swatch arm | already committed | `0eecf139…` / `d96c883d…` |
| `polyhaven/red_sandstone_wall_diff_8k.jpg` | G6 controlled patch | CC0 | same as #394 |

Fused sheets, frames, COLMAP databases and full captures stay under
`/mnt/sharedOs/backrooms-track-a-runtime/matched-source-fusion/`. The repo
contains only specs, scripts, metrics, manifests, hashes and 320 × 180 crops.
No download, install or pip. VGGT ran on the shared GPU with the #346 guard; the
renders ran on `DISPLAY=:1` with 10 329 MiB free and no other process touched.

## 2. Arm A — the 1080p Cathedral loft

### 2.1 Window choice

The ORB/RANSAC travel probe ranks **33.5–38.5 s (frames 1005–1155)** as the
highest-residual lit slot section with both walls and the floor in frame. #394's
44.0–48.0 s window is dark and close to the wall: there two VGGT samplings
disagreed **25.4 %** on scale and had a **negative** width correlation. The
window selection was fixed before any VGGT run on the new window.

### 2.2 Two VGGT samplings

Two disjoint 20-frame samplings (15 train, 2 near, 3 far, chronological) were
extracted directly from the source:

| Sample | Source frames | Frame-set SHA-256 |
|---|---|---|
| A | 1005, 1013, … 1155 | `70e56b09…` |
| B | 1008, 1015, … 1152 | `0b5b8ffa…` |

Both exports posed 20/20 frames at 300 000 points and 11 778 MiB peak VRAM,
under the 32 GiB RAM / 8 GiB VRAM guard. The guard passed immediately before
each run (`samples/precheck_A.json`, `precheck_B.json`).

| Agreement | A | B | Result |
|---|---:|---:|---|
| metres per VGGT unit | 12.137 | 10.633 | **13.2 %** spread = declared scale uncertainty |
| waist width median | 2.009 m | 2.074 m | ratio 0.9999, correlation **0.951** |
| wall height median | 3.763 m | 3.762 m | 0.02 % |
| ceiling detected | no | no | open slot |

`scale_calibrated=false`: the 1.6 m eye height is the #376 declared anchor, not
a measurement.

### 2.3 Why the stations come from COLMAP, not the raw VGGT path

The raw VGGT Camera path has frame-to-frame heading swings of up to 80° over a
0.5–1.0 m step. A ring swept through it folds: the first attempt produced 16
inverted floor triangles and 162° wall creases. A COLMAP solve of the exact
same 20 decoded frames registers **20/20** images with **8 550** points,
**4.31** mean track length and **0.548 px** mean reprojection error. A 3-D
similarity to the VGGT centres gives **1.025×** scale and **0.850 m** RMS
residual; that residual is the VGGT path noise, not a metric claim. The COLMAP
path has **1.005** sinuosity and a **11.995 m** length, and the same sweep no
longer folds.

This is the main hand adjustment. It keeps VGGT's declared scale and measured
width/height and uses COLMAP only for the path/pose geometry, so the mesh and
the cameras share a point-to-point frame.

### 2.4 The candidate room

`godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/`

| File | Note |
|---|---|
| `geometry_spec_unique_colmap.json` | 20 COLMAP stations, `uv_layout: unique_two_sided`, 4 608 × 512 wall atlas |
| `geometry_spec_swatch_colmap.json` | same geometry, `uv_layout: swatch`, 2 304 × 512 |
| `loft_mesh.gd` | #395 builder with one change: per-triangle orientation in `_add_quad`, so a concave quad cannot emit an inverted floor triangle |
| `room.gd`, `room.tscn` | lean same-mesh-collider room; textures selected by `CATHEDRAL_SPEC` / `CATHEDRAL_TEXTURE_ROOT` |
| `test_room.gd` | headless acceptance |

Headless acceptance:

```bash
CATHEDRAL_SPEC=/mnt/sharedOs/backrooms-workspace/godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/geometry_spec_unique_colmap.json \
godot4 --headless --path godot_walk \
  --script res://evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/test_room.gd
# CATHEDRAL_LOFT_TESTS_PASSED triangles=2832
```

## 3. Arm A/B projection and fusion

The projection code is #394's `project_fuse.py`, imported unchanged. Wall and
floor are baked into the loft's own UVs; the unique layout needs no side split.

| Arm | Mesh | Cameras | Wall coverage | Wall hole fallback | Floor coverage |
|---|---|---|---:|---:|---:|
| A Cathedral 1080p | Cathedral COLMAP loft | 20 COLMAP | **57.37 %** | 42.63 % | **48.85 %** |
| B Antelope 720p | loft-v2/v3 unique | 20 VGGT | **42.58 %** | 57.42 % | **0.35 %** |

Holes fall back to the committed #385 swatch sheet; the fraction is recorded,
not hidden. Arm B's floor is almost entirely unseen because the 3.1 m clip is
mapped over loft-v2's 20 m path and the bridged camera sits far from the floor
section it actually filmed.

### 3.1 G5 — texel sufficiency

| Arm | Surface | Source px/m median | Output px/m median | Median source px/texel | Conservative min | Gate |
|---|---|---:|---:|---:|---:|---|
| A | wall | 132.7 | 173.2 | **0.757** | 0.091 | **fail** |
| A | floor | 142.6 | 161.0 | **0.864** | 0.336 | **fail** |
| B | wall | 89.9 | 106.8 | **0.763** | 0.080 | **fail** |
| B | floor | 9.8 | 130.4 | **0.075** | 0.075 | **fail** |

The 4 608 × 512 unique atlas is denser than the source at the best faces: the
wall needs 1 596 px per side at the measured 133 px/m, not 2 304. G5's strict
"minimum over every face" also catches far/oblique faces at 15.6 px/m. This is
a sheet-budget finding, not a capture failure: the 1080p frames do supply
~133 px/m at the near wall.

### 3.2 G6 — controlled 12-view fusion

The #394 controlled arm was re-run on the same CC0 8K patch:
**explained 0.7233 (pass), energy 0.6334 (fail), PSNR 39.25 dB, SSIM 0.955,
shift RMS 0.083 view px.** The energy band rejects a denoising fusion.

### 3.3 G7 — leave-one-out (now meaningful)

Cathedral: rebuild from 16 of the 20 sample-A frames and predict the four
held-out frames. Antelope: fuse sample A and predict the disjoint sample B.

| Arm | Held-out | Visible | Fused explained | Single explained | Gain |
|---|---|---:|---:|---:|---:|
| A | frame_03_idx1029 | 63.4 % | 0.00500 | 0.00259 | **1.93×** |
| A | frame_08_idx1068 | 48.7 % | 0.00634 | 0.00425 | **1.49×** |
| A | frame_13_idx1108 | 48.6 % | 0.00250 | 0.00094 | **2.66×** |
| A | frame_18_idx1147 | 35.1 % | 0.00004 | 0.00045 | 0.08× |
| A | **median / mean** | — | — | — | **1.71× / 1.54×** |
| B | 20 sample-B frames | 0–90 % | ≤ 2.5e-5 | ≤ 1.4e-5 | **0.00× median** |

G7 requires ≥2× and an energy ratio in [0.8, 1.3]; neither arm passes. For
Cathedral the gain is real but the energy ratio is 0.03–0.50 because the
4608 × 512 sheet loses the high-frequency detail the 1080p frames contain. A
bake-and-render self-check from the same camera shows the pipeline is aligned:
**RGB correlation 0.832** on the rendered mask, high-pass explained 0.082,
energy ratio 0.348. Pose/UV are correct; sheet resolution is the cap. For
Antelope, the 6.5:1 path stretch means the held-out frame sees different wall
content, so the correlation is effectively zero.

### 3.4 Coverage a level camera sees

Holding each solved position and yaw but levelling the optical axis:

| Arm | Wall area seen | Lower wall ≤1.5 m | Upper wall >1.5 m | Floor | Ceiling |
|---|---:|---:|---:|---:|---|
| A Cathedral | **69.4 %** | 64.3 % | 73.0 % | **72.2 %** | none (open slot) |
| B Antelope/v3 | **57.1 %** | 65.7 % | 52.9 % | **54.8 %** | none (open slot) |

The baked-sheet coverage is lower (57.4 % / 42.6 %) because it is UV-texel
coverage under occlusion and the 4-view cap, not raw geometric visibility.

## 4. Matched captures vs the swatch loft of the same mesh

Nine fixed poses per arm; the reference is the swatch loft of the **same mesh**.

```bash
# Cathedral swatch (same COLMAP mesh, swatch UV/textures)
CATHEDRAL_SPEC=$PWD/godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/geometry_spec_swatch_colmap.json \
DISPLAY=:1 godot4 --path godot_walk \
  --script res://evidence/2026-12-10-unique-uv-layout/fixture/v3_capture.gd -- \
  --scene=res://evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/room.tscn \
  --spec=$PWD/godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/geometry_spec_swatch_colmap.json \
  --out=/mnt/sharedOs/backrooms-track-a-runtime/matched-source-fusion/derived/captures/cathedral_swatch

# Cathedral fused (same mesh, unique UV + fused runtime sheet)
CATHEDRAL_SPEC=$PWD/godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/geometry_spec_unique_colmap.json \
CATHEDRAL_TEXTURE_ROOT=/mnt/sharedOs/backrooms-track-a-runtime/matched-source-fusion/derived/rooms/cathedral_fused/textures/ \
DISPLAY=:1 godot4 --path godot_walk \
  --script res://evidence/2026-12-10-unique-uv-layout/fixture/v3_capture.gd -- \
  --scene=res://evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/room.tscn \
  --spec=$PWD/godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/geometry_spec_unique_colmap.json \
  --out=/mnt/sharedOs/backrooms-track-a-runtime/matched-source-fusion/derived/captures/cathedral_fused

# Antelope swatch (loft-v2/v3 mesh) and fused (runtime room copy with fused sheet)
DISPLAY=:1 godot4 --path godot_walk \
  --script res://evidence/2026-12-10-unique-uv-layout/fixture/v3_capture.gd -- \
  --scene=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v3-unique/room.tscn \
  --spec=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v3-unique/geometry_spec.json \
  --out=/mnt/sharedOs/backrooms-track-a-runtime/matched-source-fusion/derived/captures/antelope_swatch

DISPLAY=:1 godot4 --path godot_walk \
  --script res://evidence/2026-12-10-unique-uv-layout/fixture/v3_capture.gd -- \
  --scene=res://fusion_runtime/antelope_v3_fused/room.tscn \
  --spec=res://fusion_runtime/antelope_v3_fused/geometry_spec.json \
  --out=/mnt/sharedOs/backrooms-track-a-runtime/matched-source-fusion/derived/captures/antelope_fused
```

`scripts/render_matched.py` materialises the runtime Antelope room, runs the
four commands, records the guard and frame hashes, and `scripts/compare_captures.py`
writes the table below.

| Arm | Mean abs RGB | Changed px | Detail ratio | HF corr vs swatch | Mean lum |
|---|---:|---:|---:|---:|---:|
| **Cathedral 1080p** | **45.100** | **80.95 %** | **1.214** | **0.492** | 109.76 |
| **Antelope 720p** | **21.838** | **74.35 %** | **1.187** | **0.768** | 40.93 |

Both fusion arms are visibly different rooms, not drop-in improvements. The 720p
arm sits closer to the swatch because its source detail is close to the swatch;
the 1080p arm adds more real high-frequency rock (detail 1.21×) and changes the
look more.

### 4.1 Palette (G8)

16-entry RGB555 k-means, deterministic seed. On the controlled patch the
palette arm reaches **0.538 explained** (bar 0.639), energy 0.844, SSIM 0.918.
Field mean RGB shifts: Cathedral wall **5.68/255**, Antelope wall **3.48/255**;
both are above or at the measured 3.50–3.62 display-presnap cost. G8 fails.

## 5. What is hand-adjusted

Arm A (recorded in `generation.hand_adjustments`):

1. Window 33.5–38.5 s instead of #394's dark 44–48 s.
2. COLMAP poses used for the station path; VGGT still supplies scale, width and
   height.
3. Upper band clamped to 0.78 of the measured waist (VGGT upper band is noisy
   and a slot narrows with height).
4. Wall section height declared 3.8 m (measured 3.76 m lower bound).
5. Scale keeps the declared 1.6 m eye height; A/B spread is 13.2 %.
6. The COLMAP path is not an authored corridor; it is the measured route.

Arm B:

1. VGGT poses are bridged to loft-v2's 20 m authored path by arc fraction, with
   local-tangent yaw and 1.6 m eye height. Residual mean 6.8 m, max 12.8 m.
   This is the measured 6.5:1 content stretch, not a metric registration.
2. A separate 3 m Antelope candidate was attempted and **rejected**: the
   measured 3.1 m path is a 141° U-turn, and a 1.4 m-wide ring swept through it
   reaches 149.1° wall dihedral with 54 edges over 90° (self-fold). Its record
   is `provenance/antelope_matched_attempt.json`; it is not a candidate room.

## 6. Hashes

| Artifact | SHA-256 |
|---|---|
| Cathedral unique spec (COLMAP) | `d8838eb7aa1d6219d03ab5b9bdfbb48608e4a9b50368034fa59d0e68d848791d` |
| Cathedral swatch spec (COLMAP) | `07039a6cd08970be6a7cb3753be902dc6d4b3e8fff8361baed03850abed2ad8f` |
| candidate `loft_mesh.gd` | `fbf3ab5d42aeac4d129dbf039fa0adc92f00a8009f17ecc5137860249247a003` |
| candidate `room.gd` | `8957a615bb5905c1d84bdf0a674811dbad7a7c811f7a5199bf30e6ece1ad2cd2` |
| candidate `test_room.gd` | `4d3bdf6544e058299e5dc4384aa052e65465e674c74dcce75c876a47bca994d9` |
| fused wall 4608 × 512 (A) | `3bcd5169df11b9522449c3fe107ac162ae4a35e937b1bb99fdc8aeca3d6176a4` |
| fused floor 2048 × 448 (A) | `13fd365d1ef0ddca6449699f62b9099b909401445e3d4dff597cd5b76a7767e2` |
| fused wall 4608 × 512 (B) | `3ee5037f1c64ac6430ff6bf565af81e46e81ce34cbdbc8cc3f4eea3bf8895e0c` |
| fused floor 2048 × 448 (B) | `b78c433db06e86a11c0b8fba4830999927e10ce2c5176f3c935e54984c52b8da` |
| frozen files | unchanged; table in `provenance/pinned_hashes.json` |

`scripts/generate_pinned_hashes.py --check` re-hashes the frozen files, the
three pre-existing rooms, the candidate and the runtime sheets.

## 7. Reproduce

```bash
cd /mnt/sharedOs/backrooms-workspace
PY=/home/goya/anaconda3/envs/nerfstudio/bin/python
S=godot_walk/evidence/2026-12-10-matched-source-fusion/scripts

$PY $S/prepare_samples.py
# VGGT export (guard first; one run at a time)
/home/goya/anaconda3/envs/marker/bin/python -I godot_walk/scripts/run_vggt_gsplat_pilot.py precheck
/home/goya/anaconda3/envs/marker/bin/python -I godot_walk/scripts/run_vggt_gsplat_pilot.py export \
  --vggt-root build/vggt --model-path /home/goya/.cache/torch/hub/checkpoints/model.pt \
  --images-dir /mnt/sharedOs/backrooms-track-a-runtime/matched-source-fusion/derived/samples/A/chrono \
  --output-dir /mnt/sharedOs/backrooms-track-a-runtime/matched-source-fusion/derived/samples/A/export \
  --device cuda --dtype bf16 --depth-chunk 4 --max-points 300000 --save-dense
# (repeat for sample B; then measure with godot_walk/scripts/measure_open_world_vggt.py analyse)
$PY $S/run_colmap_cathedral.py
$PY $S/generate_cathedral_colmap_spec.py
$PY $S/bridge_colmap_cathedral.py
$PY $S/project_fuse_matched.py --arm cathedral \
  --mesh /mnt/sharedOs/backrooms-track-a-runtime/matched-source-fusion/derived/fields/cathedral_colmap_mesh.json \
  --bridge $PWD/godot_walk/evidence/2026-12-10-matched-source-fusion/provenance/bridge_cathedral_colmap.json \
  --frames-dir /mnt/sharedOs/backrooms-track-a-runtime/matched-source-fusion/derived/samples/A/chrono \
  --out-prefix cathedral_colmap
$PY $S/controlled_fusion_g6.py
$PY $S/leave_one_out_g7.py
$PY $S/palette_g8.py
$PY $S/geometry_receipt.py
$PY $S/coverage_level_camera.py
$PY $S/render_matched.py
$PY $S/compare_captures.py
$PY $S/generate_pinned_hashes.py
$PY $S/../rooms/cathedral-loft/test_room.gd  # via godot4, see §2.4
python3 -m pytest -q godot_walk/evidence/2026-12-10-matched-source-fusion/scripts
```

## 8. Checks

| Check | Result |
|---|---|
| Evidence tests (`pytest -q …/matched-source-fusion/scripts`) | **11 passed** |
| Candidate headless acceptance | **passed**, 2 832 triangles |
| Godot scripts suite | **2 071 passed, 5 skipped, 96 subtests** |
| Splat pipeline suite (nerfstudio) | **949 passed** |
| Version table | exit 0, 44 entries |
| Module chain versions | exit 0, `valid: true` |
| Library upgrade postcheck | exit 0, 2 748 seals, 0 problems |
| Ruff check / format | clean |
| VGGT guard | pass, 20/20 frames, 11 778 MiB peak VRAM |
| COLMAP | 20/20, 0.548 px, 8 550 points |
| Geometry G4 | pass |
| G5 | fail (median 0.76 A wall, 0.76 B wall) |
| G6 | explained pass, energy fail |
| G7 | **fail**, median 1.71× A, 0.00× B |
| G8 | fail (0.538 explained, 5.68 wall shift) |
| Render guard | pass, 10 329 MiB free |

## 9. What this cannot test

- **G9 / operator walk.** There is no `gt8k` truth for the Cathedral candidate
  and the operator has not walked either arm. Frame correlations are
  descriptive only.
- **The top of the wall.** The baked-sheet coverage is 57 % for Cathedral; the
  rest is the committed swatch, recorded. A level camera sees 69 % of the wall
  area, but the 4608 × 512 sheet still cannot hold the 1080p detail at the near
  wall.
- **Metric scale.** COLMAP is metric only through the declared 1.6 m VGGT
  anchor; the A/B scale spread is 13.2 %.
- **Arm B as a matched test.** The clip moves 3.1 m while loft-v2 is 20 m; the
  6.5:1 stretch makes the held-out correlation zero. The 3 m matched Antelope
  candidate was rejected for self-fold, so the 1080p arm is the matched-geometry
  result.
- **Seam levelling.** The projection has no MRF view selection or per-vertex
  seam correction; the render shows the expected sheet-change boundaries.
- **Palette on the field sheet.** G8 was measured on the controlled patch and
  the shifts are recorded, but the palette room was not walked.

## 10. Files

| File | Purpose |
|---|---|
| `scripts/prepare_samples.py` | two disjoint 20-frame samplings |
| `scripts/run_colmap_cathedral.py` | COLMAP poses for the same frames |
| `scripts/generate_cathedral_colmap_spec.py` | new loft spec from COLMAP stations |
| `scripts/bridge_colmap_cathedral.py` | COLMAP poses in the metric frame |
| `scripts/project_fuse_matched.py` | #394 projection/fusion on both arms |
| `scripts/leave_one_out_g7.py` | matched-source leave-one-out |
| `scripts/controlled_fusion_g6.py` | G6 rerun |
| `scripts/palette_g8.py` | G8 palette |
| `scripts/geometry_receipt.py` | G4 receipt |
| `scripts/coverage_level_camera.py` | level-camera coverage |
| `scripts/render_matched.py` | guard, exact commands, frame hashes |
| `scripts/compare_captures.py` | matched-capture metrics + crops |
| `scripts/generate_pinned_hashes.py` | frozen/candidate/runtime hashes |
| `rooms/cathedral-loft/` | candidate geometry, room, test, two specs |
| `provenance/*.json` | samples, measurement agreement, bridges, gates, renders |
| `crops/*.jpg` | 320 × 180 review crops |
