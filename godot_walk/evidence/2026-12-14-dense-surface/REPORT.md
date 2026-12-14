# #407 Stage 0/1 — dense-surface tests on the cached #404 depth maps

Date: 2026-12-14. Attempt 1/20. **Non-commercial research only.**
Status: **Stage 0 passes; Stage 1 is a no-go against the 0.05 m floor.**
`registration_accepted=false`, `scale_calibrated=false`, `operator_approved=false`.
No GPU inference, no new reconstruction, no downloads or installs, no frozen
file, library room or catalog entry was edited. No push and no issue close.

This run executes Stage 0 and Stage 1 of
[#407](../../../docs/research/issue-407-dense-surface-design.md) on the cached
[#404](../2026-12-12-mapanything-cathedral/REPORT.md) `point_maps.npz`,
CPU only. The #400 hash split, 2 375 reserved wall labels, the 15 374-trial
list and the #400 gate rules are unchanged. Geometry, poses and labels are
transformed together once; alignment is not claimed without Advance.

## Verdict

- **The #400 instrument replays exactly.** The original plane controls give
  **0.928804 → 0.333592** at the 0.50 m baseline (identity 1.000000, same-view
  minimum 0.853744, block-shuffle p95 **0.000407**). The new ray/depth adapter
  reproduces the same endpoints **bit-for-bit** (0.928804 → 0.333592) and its
  own null p95 is **2.9 × 10⁻⁵**. Stage 0.1 passes.
- **The exact crop adapter is required.** A full-resolution pixel maps through
  1920×1080 → 522×294 → 518×294 and back with **0.000 px p95** error, while
  MapAnything's single isotropic crop K moves the horizontal border by
  **0.333 px** p95 (0.258 px overall). The solver reprojection residual is still
  **1.470 px p95** (0.458 px median), as in #404. The adapter must therefore
  keep separate x/y scale, not reuse the isotropic K.
- **The returned ray map is not the supplied camera.** The cached predicted K
  has focal **1.433×** the supplied processed K (337.5–373.3 px vs 250.2 px at
  518 px width) even though the COLMAP poses are supplied. The pose gauge still
  explains the frame: predicted→supplied is **3.8826× / 7.124° / 0.0402 m**
  centre RMS; predicted→bridge is **3.9811× / 0.0412 m**; supplied→bridge is
  **1.0254×**. These are two different frames and their scales are **never
  multiplied**.
- **The robust Sim(3) is not stable enough to claim an alignment gain.** Fitting
  non-reserved training landmarks reduces the reserved-label bias to
  **0.0285 m** median absolute and moves the ≤3 px transfer to **37.6 %**, which
  would pass every numeric Advance check. But it changes scale by **2.45 %**,
  moves typical reserved wall points by **0.982 m median** from the centre-only
  registration, and the split-half transforms disagree by **0.126 m median /
  0.159 m p95 / 0.169 m max**. The stop rule is 0.025 m, so the split-half check
  fails and the Advance gate is false. The fit is also against the same
  sparse-solve landmark population, not an independent surface; the apparent
  0.0285 m is not accepted as registration evidence.
- **Neither sampling nor filtering passes Advance.** On the frozen four-view
  segment the matched stride-six crop has **0.2981 m** median absolute wall
  error; native sampling lowers it to **0.1656 m** but loses strict transfer,
  pixel rates and depth-order failures, so it does not Advance and stride six
  remains the reference. Mask-only filtering reaches **0.2093 m**, support
  filtering **0.1113 m**, and TSDF **0.2935 m**, but all lose ray coverage /
  strict transfer / pixel rate and fail Advance. The station bias survives every
  arm.
- **No-go against 0.05 m.** On all 2 375 frozen labels the retained raw
  reference has **0.2684 m median absolute / 0.7420 m p95**, left/right
  **0.1639 / 0.2703 m**, only **23.8 % / 9.4 %** of labels within 5 cm, and
  **55.9 %** depth-order failures. Every Geometry-go condition fails. The
  target is missed by **5.4×** on the full-label median (3.3× even for the
  non-Advancing native arm).
- **The support/TSDF arms are diagnostic, not a surface solution.** Strict
  multi-view support rejects **80.9–90.1 %** of surviving samples; most of the
  remainder is killed by observed-free-space contradictions. The 2 cm TSDF has
  **16 191 supported voxels out of 16 624 725** (0.097 %), only **5** of 1 374
  segment trials hit it, and mean/p95 per-face spread is **0.95 / 1.92 m**.
  This says the cached depth maps are not cross-view consistent at the 0.05 m
  scale, not that the TSDF code is sensitive enough to rescue them.

## 1. Locked test and inputs

| Item | Value |
|---|---|
| Cached maps | `runs/cathedral_sample_a/point_maps.npz` (20 × 294 × 518) |
| COLMAP solve | #396 Cathedral sample A, 20 frames, 8 550 points |
| Labels | #400 SHA-256 split, hash `14c96555…`, **2 375** reserved wall labels (left 416 / right 1 959) |
| Trials | **15 374** consecutive observation pairs, both directions |
| Fit blocks excluded | stations 4–5 and 10–11, as in #398 |
| Stage 1 segment | stations **2.982–6.922 m**, **306** reserved labels, **1 374** trials |
| Training views | frames **5–8** (`frame_05_idx1044` … `frame_08_idx1068`), four consecutive 1920×1080 frames, sharpness 1 162.6–1 458.4, transverse separation **0.388 m** |
| Scorer | #400 signed same-side wall bias + first-hit transfer, plus the #407 strict column |

The four views were selected on training frames 0–14 only: all four sharpness
values must be at or above the training median, and the window maximises
transverse spread. The segment is the selected camera station range ±1 m,
frozen before any reserved score was read. The evaluation frames 15–19 never
enter the selection.

## 2. Stage 0.1 — replay the plane controls through the new adapter

| Baseline 0.50 m | Original #400 | New ray/depth adapter |
|---|---:|---:|
| 0.00 m separated-view explained | 0.928804 | **0.928804** |
| 0.02 m | 0.726581 | 0.726581 |
| **0.05 m** | **0.333592** | **0.333592** |
| 0.10 m | 0.001943 | 0.001943 |
| 0.20 m | 0.011686 | 0.011686 |
| Same-view minimum | 0.853744 | 0.855919 |
| Block-shuffle p95 | 0.000407 | 0.000029 |

Identity, repeated render and integer resample all return **1.000000**. The
adapter uses a depth-map triangle mesh and an Open3D CPU Embree first-hit cast.
The original trimesh pyembree wrapper missed 5–7 % of rays on a dense coplanar
grid; Open3D returns the same coverage at stride 1 and stride 4, and the
adapter then reproduces the analytic #400 table. Stage 0.1 **passes**.

## 3. Stage 0.2–0.3 — crop, masks, K and pose gauge

### Crop/resize adapter

| Check | Value | Gate |
|---|---:|---|
| Reference pinhole residual vs observations (36 822) | 0.458 px median / **1.470 px p95** / 3.910 px max | recorded |
| Exact anisotropic adapter mapping error | **0.000 px p95** | ≤0.1 px pass |
| Reverse roundtrip (grid → full) | **0.000 px p95** | ≤0.1 px pass |
| MapAnything isotropic crop K, horizontal edge | **0.333 px p95** | fails 0.1 px |
| MapAnything isotropic crop K, overall | **0.258 px p95** | fails 0.1 px |
| Model grid | 294 × 518, crop left/top **2 / 0** | recorded |
| Mask fraction | min **0.9453**, median **0.9616** | recorded |
| Predicted K / supplied processed K | focal **1.433×** median | documented risk |

The exact transform is the pixel-centre affine map of the actual resize
(522 × 294) and two-column crop, with separate x and y scale. Using
MapAnything's isotropic crop K directly is a 0.33 px horizontal-edge error,
which is why the adapter does not use it for full-resolution registration.

### Pose and transform checks

| Quantity | Value |
|---|---:|
| Direct predicted→supplied similarity | **3.88256×**, **7.12395°**, centre RMS **0.0402 m** |
| Predicted→bridge similarity | **3.98111×**, centre RMS **0.0412 m** |
| Supplied COLMAP→bridge similarity | **1.02538×**, centre RMS **5.1 × 10⁻⁷ m** |
| Raw per-frame predicted/supplied rotation | 6.86–7.26°, median **7.05°** |
| Residual rotation after global similarity | 0.311–0.638°, median **0.470°** |
| Residual rotation trend | slope **−0.0081°/frame**, correlation **−0.50**, not systematic |
| Depth-Z unprojection vs cached `pts3d` | **0.0467 m p95**, 0.263 m max in room units (median below 1 cm; frame 0 dominates) |
| Range→Z using the unit-ray z component | **9.7 × 10⁻⁴** absolute p95 |
| Normal rotation equality | **10⁻⁶°** p95 |

The unprojection mismatch is concentrated in frame 0, whose canonical pose is
near identity; the later frames agree at millimetre level. It is a diagnostic
of the learned point map, not a second transform. Points and centres are
transformed once; normals are only rotated; Z is scaled once.

### Up cues (predicted vs #401 scene cues)

| Reference | Supplied camera mean | Predicted camera mean |
|---|---:|---:|
| #401 combined up | 3.496° | **3.067°** |
| Manhattan wall vertical | 6.013° | **5.807°** |
| Largest horizontal overhang | 9.125° | **8.779°** |

The room frame itself is the #401 rolled frame: its y axis is **111°** from the
camera up, matching the historical 72° axis-angle roll. The corrected-frame
5.8° claim in #401 is a different frame and is not substituted for this #400
score.

### Robust Sim(3) and split-half stop

| Arm | Scale | Rotation from centre-only | Translation change | Residual median/p95 |
|---|---:|---:|---:|---:|
| Training landmarks (2 110) | **4.07857** | **0.767°** | **0.305 m** | 0.0459 / 0.3129 m |
| Split A (hash half) | 4.07271 | 0.796° | 0.298 m | 0.0462 / 0.3098 m |
| Split B (hash half) | 4.08471 | 0.705° | 0.316 m | 0.0465 / 0.3260 m |

Typical reserved wall points move **0.126 m median / 0.159 m p95 / 0.169 m max**
between the two halves. The stop rule is **0.025 m**, so the split-half anchor
test **stops** and no alignment gain is claimed. Rotation drift is small and
not systematic for either transform (centre-only 0.31–0.64°, robust 0.93–1.37°).

The two registrations scored with the same #400 instrument:

| Arm | Median signed / abs / p95 (m) | Depth fails | ≤3 px | Strict |
|---|---:|---:|---:|---:|
| Centre-only #404 similarity | −0.1505 / **0.1690** / 0.4624 | 9 560 | 18.48 % | 2.69 % |
| Robust training-landmark Sim(3) | −0.0099 / **0.0285** / 0.2808 | 3 854 | 37.58 % | 7.29 % |
| Advance gate | — | — | — | **false: split-half unstable** |

The robust arm is shown for diagnosis only. Its improvement is against the
same sparse-solve landmarks used to fit it, and the split-half transforms are
not interchangeable; no alignment gain or registration acceptance is claimed.

## 4. Stage 1.1 — sampling on the four-view crop

| Arm | Triangles | Median abs | Signed | p95 abs | Hits / 1 374 | ≤3 px | Strict | Depth fails |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| stride-six control (invalid + 0.30 m edge only) | 26 791 | 0.2981 | +0.0715 | 1.7809 | 420 (30.6 %) | 13.90 % | 6.62 % | 70 |
| stride-six + jump/grazing | 25 493 | 0.2442 | +0.0733 | 1.7083 | 408 (29.7 %) | 13.90 % | 6.62 % | 62 |
| native + jump/grazing | **1 093 686** | **0.1656** | **−0.0107** | **0.9498** | 421 (30.6 %) | 13.83 % | 6.48 % | 72 |

Native sampling improves the median but **fails Advance** versus stride six:
strict transfer falls (6.48 % vs 6.62 %), both pixel rates fall and depth
failures rise (72 vs 62). The frozen reference therefore remains **stride six**
(`raw_stride6_filtered`). The jump threshold from training data is **0.020 m**
(training p99 0.0085 m); grazing cutoff is 0.25 incidence cosine.

## 5. Stage 1.2 — masks and multi-view support

The training axial residual has median **0.0693 m**, MAD **0.0370 m**, p95
**0.2463 m**; twice the MAD clamps to the maximum allowed **0.050 m** training
depth tolerance. Confidence ranking keeps **76.6–77.1 %** of valid pixels
(drop bottom fifth). After invalid/grazing/discontinuity masks:

| Frame | Surviving | Supported | Supported / surviving | Free-space contradictions | Occluded | Discarded pixel fraction |
|---|---:|---:|---:|---:|---:|---:|
| 5 | 3 158 | 313 | 9.9 % | 1 544 | 306 | 92.6 % |
| 6 | 3 159 | 448 | 14.2 % | 1 879 | 2 084 | 89.4 % |
| 7 | 3 172 | 602 | 19.0 % | 1 661 | 2 588 | 85.8 % |
| 8 | 3 190 | 481 | 15.1 % | 95 | 3 069 | 88.6 % |

The low survival is the central Stage 1 finding: the cached per-frame surfaces
are not cross-view consistent at 5 cm. A nearer neighbour surface is recorded
as occlusion, a point in observed free space as a contradiction, and the
adjacent near-duplicate vote cap is one per view cluster.

| Arm | Triangles | Median abs | Signed | p95 abs | Hits / 1 374 | ≤3 px | Strict | Depth fails |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| raw reference (unfiltered) | 26 791 | 0.2981 | +0.0715 | 1.7809 | 420 (30.6 %) | 13.90 % | 6.62 % | 70 |
| masks only | 20 013 | 0.2093 | +0.1117 | 1.5503 | 373 (27.1 %) | 13.32 % | 6.40 % | 46 |
| multi-view support | 1 782 | 0.1113 | +0.1073 | 0.7300 | 2 (0.15 %) | 0.07 % | 0.00 % | 0 |

Both filtered arms lower the median but **fail Advance** because ray coverage
collapses and strict/pixel rates fall. The unfiltered baseline is retained.

## 6. Stage 1.3 — sparse projective TSDF

Integration uses 2 cm voxels, 6 cm truncation, confidence rank × incidence
cosine weights, two-camera support, unknown cells left empty, and free-space
conflict tracking. The crop bounding box is **16 624 725 voxels**; only
**16 191 (0.097 %)** become supported cells and **15 967** are conflict cells.
Marching cubes (only supported cells) produces **18 837 triangles / 8 977
wall-like**. Mean / p95 per-face observed spread is **0.953 / 1.920 m**.
Per-face source masks, spread, normals and support are kept in the runtime
derivative `dense-surface/stage1_tsdf_full.npz`; source counts are 2 cameras
16 401 faces, 3 cameras 2 025, 4 cameras 411.

| TSDF score | Value |
|---|---:|
| Segment median abs / signed / p95 | **0.2935 / −0.1181 / 0.9284 m** |
| Hits / 1 374 | **5 (0.36 %)** |
| ≤1 px / ≤3 px | 0.00 % / **0.29 %** |
| Strict | **0.15 %** |
| Depth-order failures | 0 |
| Advance vs raw | **false** (coverage, strict, pixel rates) |
| Detail lost? | **no** (median 0.2935 vs 0.2981; p95 0.9284 vs 1.7809), so no 1/3 cm truncation rerun |

The TSDF is therefore not a walkable or registrable surface at this sample.
It is sparse because the support/conflict gate removes almost all of the
cross-view-inconsistent depth, not because the 2 cm grid is too coarse.

## 7. Go/no-go against the 0.05 m target

The Geometry-go conditions are applied to the retained raw reference on the
full 2 375 reserved labels / 15 374 trials:

| Gate | Required | Measured | Result |
|---|---:|---:|---|
| Absolute median, left | ≤0.05 m | **0.1639 m** | fail |
| Absolute median, right | ≤0.05 m | **0.2703 m** | fail |
| Labels supported within 5 cm, left | ≥50 % | **23.8 %** | fail |
| Labels supported within 5 cm, right | ≥50 % | **9.4 %** | fail |
| Absolute p95 | ≤0.15 m | **0.7420 m** | fail |
| Depth-order failures | ≤5 % of trials | **55.9 %** | fail |
| Overall median abs | (context) | **0.2684 m** | 5.4× target |

**No-go.** Every arm that lowers the median loses the coverage/transfer or
depth-order side of the Advance gate. Even the non-Advancing native arm is
3.3× the 0.05 m target. Stage 1 therefore authorises **neither walkable export
nor atlas work**. The next experiment is training-only shape correction or a
model-comparison stage, with the #400 scorer and the same frozen population.

## 8. Risks, failure modes and resource plan

- **Predicted intrinsics are not supplied intrinsics.** The model returns a
  focal 1.433× the supplied processed K. World-frame point maps still score,
  but pixel/depth support must always use the returned ray map for cached
  depth and the exact crop transform for observations. Never mix the two.
- **Frame/anchor gauge is not independent.** Split-half anchors disagree by
  0.13–0.17 m, far beyond 0.025 m; a straight path cannot fix roll. The #401
  0.0761 m number is a different held-out set and is not substituted here.
- **The model is not cross-view consistent at 5 cm.** Median axial residual
  0.069 m and free-space contradictions dominate support. Fusion cannot
  manufacture support; a model comparison (Pi3X, VGGT-Omega, MoGe-2) and
  ensembling/consistency checks are the cheapest next step.
- **No floor or metric scale.** The sparse solve has one floor label; scale is
  provisional. A measured length and independent floor/visibility check are
  still required before physical acceptance.
- **Resources.** No inference was run. The #346 guard was recorded before the
  CPU study: **41.98 GiB** available including reclaimable ZFS ARC, **9.69 GiB**
  free VRAM, two foreign `solidcraft` processes untouched. Any future GPU run
  must still require ≥32 GiB including ARC and ≥8 GiB free VRAM, one project
  GPU process, four views first, streaming/unload, and the same abort floor;
  no low-memory override is permitted without recording and stopping.
- **Not tested.** Independent held-out inference, contiguous-station
  localisation, floor support, visibility against tracks, operator walk,
  G4/G5/G7 export, and atlas/texture registration.

## 9. Reproduce and checks

```bash
cd /mnt/sharedOs/backrooms-workspace
PY=~/anaconda3/envs/nerfstudio/bin/python
S=godot_walk/evidence/2026-12-14-dense-surface/scripts

$PY $S/run_precheck.py
$PY $S/stage0_controls.py
$PY $S/stage0_frame.py
$PY $S/run_stage1.py
$PY -m pytest -q $S
~/.local/bin/ruff check $S
$PY $S/generate_pinned_hashes.py --check
```

| Check | Result |
|---|---|
| #407 evidence tests (`pytest -q …/2026-12-14-dense-surface/scripts`) | **10 passed** |
| Ruff check / format | clean |
| Godot scripts suite (`python3 -m pytest -q godot_walk/scripts`) | **2 078 passed, 5 skipped, 96 subtests** |
| Splat pipeline suite (nerfstudio python) | **949 passed** |
| Version table (`version_table.py check`) | exit 0, table v4 |
| Module chain versions (`module_chain_versions.py check`) | exit 0, `valid: true`, 0 errors |
| Library upgrade postcheck (`library_upgrade.py postcheck`) | exit 0 |
| Pinned hashes | `PINNED_HASHES_OK` |
| Frozen files | byte-identical to #404 pins |
| GPU / resource guard | recorded pass; no inference; foreign processes untouched |

| Receipt | Purpose |
|---|---|
| `provenance/resource_precheck.json` | #346 guard inputs; no inference |
| `provenance/stage0_controls.json` | original and adapter plane controls |
| `provenance/stage0_frame.json` | crop/K adapter, pose gauge, Sim(3), split-half |
| `provenance/stage1.json` | sampling, support, TSDF, frozen scores and go/no-go |
| `provenance/pinned_hashes.json` | frozen/input/script/receipt pins |

`registration_accepted=false`, `scale_calibrated=false`,
`operator_approved=false`. No catalog entry, library room, frozen file or
`layout_eligible` flag was changed.
