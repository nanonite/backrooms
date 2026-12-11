# #398 — Aligning the Cathedral loft to COLMAP points before fusion

Date: 2026-12-11. Attempt 1/20. **Non-commercial research only.**

Status: **experimental candidate; the registration target is missed.**
`registration_accepted=false`, `scale_calibrated=false`,
`operator_approved=false`. The #396 room, the #383 generator, the #395 UV
layout, the catalog, `layout_eligible` and every frozen file are untouched. No
push and no issue close.

This run follows #397. It executes the first four experiments in
[`docs/research/issue-398-colmap-stitching-plan.md`](../../../docs/research/issue-398-colmap-stitching-plan.md):

0. reproduce the #397 comparison exactly;
1. close the projection loop and audit the frame and the eye-height lift;
2. fit the existing ring sweep to the COLMAP points with the cameras locked,
   holding out two contiguous station blocks;
3. compare a COLMAP-sliced loft against the VGGT-initialised fit on the same
   points, then re-run G5, G7 and the oracle arm.

Experiments 4 and 5 (individual camera refinement, appearance fallback) were
not attempted: the oracle ceiling never rises enough to justify a pose change,
and the fit residuals are shape, not a coherent pose offset.

## Verdict

- **The projection loop closes.** The bridge pinhole camera reproduces the
  COLMAP projection of the same point to **0.00014 px median / 0.00036 px p95**
  (target ≤ 0.1 px). The 1.36 px that #397 blamed on registration is
  **lens distortion**: against raw observations the pinhole bridge sits 1.28 px
  out, against the COLMAP-undistorted observations **0.48 px** (the solver's
  own 0.548 px reprojection error). The solve was never the problem.
- **The room frame is rolled about the path.** The camera-only similarity maps
  the COLMAP vertical to a direction **67.2° from the room `y` axis**, because
  the 20 centres are nearly collinear and leave the roll unconstrained. The
  mesh is authored in that same rolled frame, so the "plan" metric is measured
  perpendicular to room `y`, not to gravity. This is a frame ambiguity, not a
  projection error; nothing in this run can resolve it without an independent
  gravity reference.
- **The 0.42 m plan error is mostly non-wall points.** Of 8 550 points, 4 213
  fall inside the mesh z range; 1 243 sit inside the canyon (floor), 2 335 lie
  more than 1.6× the profile half-width from the path (far wall / background).
  The legacy metric includes all of them. On a *fixed* wall band selected once
  from the baseline, the baseline is **0.175 m median**; on the subset within
  ±15 % of the baseline wall it is **0.043 m**. The second number is circular
  (it is selected by the baseline), so it cannot certify the target.
- **Per-station fitting improves the broad band but breaks G4.** The
  VGGT-initialised fit and the COLMAP-sliced fit cut the held-out wall median
  from **0.300 m to 0.19–0.25 m** and raise the G7 oracle from **0.0708 to
  0.086–0.094 (1.22–1.32×)**, but the waist-to-shoulder crease opens past the
  80° wall-dihedral bound (**86.6°–169.1°**). They are rejected.
- **The widest G4-passing arm is a uniform 1.15× widening.** It keeps the
  measured waist/upper ratio, stays at **78.9°**, moves the wall median
  **0.175 → 0.151 m** and the held-out wall median **0.242 → 0.186 m**, and
  raises the oracle **0.0708 → 0.0792 (+12 %)**. This is the candidate room.
- **Both targets are missed.** The withheld-wall median is **0.186 m** against
  the **0.05 m** first milestone, and the oracle is **0.079** against the
  **0.20** sensitivity target. The full G7 re-run on the candidate still fails
  (median gain **0.45×**, fused energy **0.34**).
- **G5 still passes on every arm** (source/output worst-axis minimum ≥ 1.000,
  sampled wall area 34–38 %).

**Merge verdict: not accepted.** The alignment experiment is informative and
produces a walkable, G4/G5-passing candidate, but the geometry target is not
met and the G7 gate does not pass. No catalog entry, no `layout_eligible` flip,
no frozen edit.

## 1. Inputs and licence

| Asset | Use | Licence | Provenance |
|---|---|---|---|
| `peertube/slot-canyon-cathedral-gorge.mp4` frames 1005–1155 | 1080p source | **CC BY-SA 4.0** | #396 pins |
| Cathedral COLMAP sparse solve (20 images, 8 550 points) | point reference | derived | #396 `sfm_cathedral_A.json` |
| `bridge_cathedral_colmap.json` | camera poses | derived | #396 |
| `cathedral_colmap_mesh.json` | baseline mesh | derived | #396 |
| #395 unique swatch sheets | masked-face fallback | already committed | #395 pins |

Full meshes, sample frames and renders stay under
`/mnt/sharedOs/backrooms-track-a-runtime/mesh-colmap-alignment/`. The repo holds
scripts, receipts, hashes and 320 × 180 review crops only. No download, install
or pip. VGGT/COLMAP were not re-run; the solve is reused. Godot was run
**headless** for the mesh dumps and the room test; no GPU process was touched
and no capture was taken.

## 2. Experiment 0 — the comparison is frozen

`freeze_comparison.py` records the #397 parameters and one row per held-out
frame from the #397 receipts: the same frames 07–12, wall atlas 3 520 × 384,
the #395 `unique_two_sided` layout, the same projector, fusion weights and
high-pass scorer. The baseline oracle this run reproduced is
**0.070802 explained / 0.107800 energy**, matching #397 to < 1e-6
(`baseline_reproduction.matches = true`). Candidate arms are scored on the same
frame list and atlas size.

## 3. Experiment 1 — the projection loop and the frame

`reprojection_loop.py` samples 8 000 observations and compares three pixel
predictions for the same 3-D point:

| Comparison | median | p95 |
|---|---:|---:|
| bridge pinhole vs COLMAP distortion-free projection | **0.00014 px** | **0.00036 px** |
| bridge pinhole vs raw observed pixel | 1.275 px | 5.608 px |
| bridge pinhole vs COLMAP-undistorted observation | **0.481 px** | 1.519 px |
| raw observed pixel vs undistorted (distortion shift) | 0.980 px | 5.560 px |

The implementation target (≤ 0.1 px p95) passes by three orders of magnitude.
The residual against observations is the solver's 0.548 px reprojection plus
the deliberately dropped `SIMPLE_RADIAL k1 = 0.0118`.

Frame audit:

| Quantity | Value |
|---|---:|
| similarity RMS (COLMAP centres → bridged centres) | 5.1e-7 m |
| COLMAP vertical in the room frame | `[0.858, 0.388, −0.336]` |
| angle from room `y` | **67.2°** |
| camera path climb | −0.275° |
| camera height above mesh floor (median) | **2.459 m** |
| declared eye height | 1.6 m |

The 0.86 m eye-height gap in #397 is the VGGT path's own `y` offset carried
into the camera centres, not a measurement of a taller person. Because the
roll is unconstrained by a straight path, the plan metric is defined in a frame
whose `y` is not gravity. The plan predicted exactly this failure mode
(“a nearly straight trajectory weakly constrains rotation about the path”).

## 4. Experiments 2 and 3 — fitting the ring sweep

`fit_loft.py` builds four arms from the same 8 550 points, with stations 4–5
and 10–11 held out from every loss:

| Arm | Model | Held-out wall median | Held-out p95 |
|---|---|---:|---:|
| baseline | #396 VGGT widths | 0.2995 m | 0.751 m |
| `fitted_vggt` | smooth per-station centre + waist + upper, bounded ±0.35/±0.30 m about the prior | 0.2509 m | 0.674 m |
| `sliced_colmap` | robust 70th-percentile left/right lateral per station in lower/upper bands | 0.2518 m | 0.488 m |
| `fitted_scale` | smooth per-station uniform width scale (ratio preserved) | **0.1900 m** | 0.493 m |
| `sliced_scale` | sliced widths re-expressed as a smooth scale | 0.2233 m | 0.502 m |

Every arm improves the broad held-out band, but none reaches 0.05 m. The
residual spread is shape: the wall points scatter ±0.4 m about any smooth
23-vertex ring, which is exactly the relief a ring sweep cannot carry.

`evaluate_alignment.py` turns the parameters into the emitted mesh and measures
the plan error on the same fixed point populations for every arm:

| Arm | G4 (wall dihedral) | fixed wall median | held-out wall median | tight ±15 % (circular) | G7 oracle | oracle × | energy |
|---|---|---:|---:|---:|---:|---:|---:|
| baseline | pass (76.1°) | 0.1746 m | 0.2419 m | 0.0430 m | 0.0708 | 1.00 | 0.108 |
| scale 1.05 | pass (77.1°) | 0.1685 m | 0.2109 m | 0.0570 m | 0.0747 | 1.05 | 0.110 |
| scale 1.10 | pass (78.0°) | 0.1573 m | 0.2200 m | 0.0810 m | 0.0752 | 1.06 | 0.116 |
| **scale 1.15 (candidate)** | **pass (78.9°)** | **0.1514 m** | **0.1856 m** | 0.1045 m | **0.0792** | **1.12** | 0.120 |
| scale 1.20 | fail (86.7°) | 0.1534 m | 0.1872 m | 0.1225 m | 0.0836 | 1.18 | 0.126 |
| scale 1.30 | fail (109.8°) | 0.1497 m | 0.1844 m | 0.1588 m | 0.0897 | 1.27 | 0.131 |
| fitted vggt | fail (98.9°) | 0.1683 m | 0.2459 m | 0.1917 m | 0.0875 | 1.24 | 0.134 |
| sliced colmap | fail (86.6°) | 0.2186 m | 0.2218 m | 0.3203 m | 0.0936 | 1.32 | 0.139 |
| fitted scale | fail (169.1°) | 0.1475 m | 0.1930 m | 0.1849 m | 0.0936 | 1.32 | 0.138 |
| sliced scale | fail (120.2°) | 0.1485 m | 0.1827 m | 0.1341 m | 0.0861 | 1.22 | 0.123 |

Two things are visible at once:

- **Widening helps the oracle monotonically.** Every arm that moves the walls
  outward scores higher, up to 0.094. The measured VGGT widths are too narrow
  for the visible wall on this window.
- **The dihedral gate binds before the oracle target.** The waist-to-shoulder
  crease is already 76° in the baseline; a 20 % widening pushes it past 80°.
  The per-station fits, which reach 0.094, overshoot it badly. No arm reaches
  the 0.20 oracle target, so the plan's first sensitivity target is missed
  regardless.

The `tight` column shows why a proximity-selected wall set cannot be used as a
gate: it is 0.043 m for the baseline and grows for every arm, even the ones
that improve the broad set and the oracle. It measures agreement with the
baseline, not registration.

## 5. G5 and G7 re-runs

### 5.1 G5

`oracle_g7.py` re-measures the per-face source density on each arm at the frozen
3 520 × 384 wall atlas:

| Arm | source/output min | sampled wall area | G5 |
|---|---:|---:|---|
| baseline | 1.0013 | 38.6 % | pass |
| scale 1.15 (candidate) | 1.0036 | 38.2 % | pass |
| fitted vggt | 1.0020 | 34.4 % | pass |
| sliced colmap | 1.0001 | 37.0 % | pass |

Every arm preserves the no-upsampled-source rule; the widening arms lose
0.4–4.2 percentage points of sampled area. G5 is unchanged in kind.

### 5.2 G7 oracle

The oracle is the instrument ceiling: the held-out frame textures its own
atlas, rendered from the held-out pose. Per frame (explained):

| Frame | baseline | fitted vggt | sliced colmap | **scale 1.15** |
|---|---:|---:|---:|---:|
| 07 | 0.0909 | 0.1039 | 0.1197 | 0.1034 |
| 08 | 0.0864 | 0.0916 | 0.1034 | 0.0949 |
| 09 | 0.0770 | 0.0894 | 0.0959 | 0.0841 |
| 10 | 0.0646 | 0.0843 | 0.0882 | 0.0743 |
| 11 | 0.0620 | 0.0855 | 0.0914 | 0.0698 |
| 12 | 0.0362 | 0.0573 | 0.0821 | 0.0389 |
| **median** | **0.0708** | **0.0875** | **0.0936** | **0.0792** |

Alignment moves the ceiling by 1.12–1.32×, but the target is 2.8× the
baseline. The gap is still the smooth cross-section, not the median offset.

### 5.3 Full G7 on the candidate

`rerun_g7.py` imports the #397 module unchanged and redirects its output paths
so the candidate bake does not overwrite the #397 receipt.

| Quantity | baseline #397 | candidate 1.15 |
|---|---:|---:|
| median fused explained | 4.0e-6 | 3.0e-6 |
| median single explained | 7.0e-6 | 6.0e-6 |
| median gain | 0.57× | **0.45×** |
| median fused energy | 0.434 | **0.342** |
| oracle explained | 0.0708 | 0.0792 |
| G7 pass | no | **no** |

The gain did not improve. At these mask sizes (~1 M px) both arms sit at the
1/N noise floor; the 0.071–0.079 oracle is 20 000× the fused arm. The gate is
still measuring geometry-limited noise, not fusion quality.

## 6. The candidate room

`rooms/cathedral-aligned/` is a new directory containing `room.tscn`,
`room.gd`, `loft_mesh.gd` (copied byte-for-byte) and `test_room.gd`, with
`geometry_spec_aligned.json` as the spec. It is the 1.15× arm, built by
`build_candidate.py`. It is **walkable and headless-clean**:

```bash
godot4 --headless --path godot_walk \
  --script res://evidence/2026-12-11-mesh-colmap-alignment/rooms/cathedral-aligned/test_room.gd
# CATHEDRAL_LOFT_TESTS_PASSED triangles=2832
```

The room uses the committed swatch texture by default and accepts the #397
matched texture root through `CATHEDRAL_TEXTURE_ROOT`, exactly like #396. No
capture was taken: the oracle gain is 12 % and the operator walk is the real
gate. The mesh geometry and UVs are identical to the `scale_1.15` arm (checked
vertex-for-vertex); only the scene path differs in the dump receipt.

## 7. Hashes and reproduce

| Artifact | SHA-256 (short) |
|---|---|
| baseline mesh (unchanged) | `edf398af257e4425` |
| candidate 1.15 mesh | `04aef460a60a38dc` |
| evidence pins | `125d455eb8ae41ff` |

`generate_pinned_hashes.py --check` re-hashes the four frozen files, both
candidate rooms, the #396 inputs, this run's scripts/receipts and the runtime
meshes.

```bash
cd /mnt/sharedOs/backrooms-workspace
PY=/home/goya/anaconda3/envs/nerfstudio/bin/python
S=godot_walk/evidence/2026-12-11-mesh-colmap-alignment/scripts

$PY $S/reprojection_loop.py                 # experiment 1
$PY $S/fit_loft.py                          # experiments 2/3, writes candidate specs
$PY $S/build_candidate.py                   # aligned candidate room
$PY $S/freeze_comparison.py                 # experiment 0 receipt
$PY $S/oracle_g7.py                         # G5 + oracle on every arm
$PY $S/evaluate_alignment.py                # plan error + G4 per arm
$PY $S/rerun_g7.py                          # full G7 on the 1.15 candidate
$PY $S/plot_alignment.py                    # crops/alignment_summary.png
$PY $S/generate_pinned_hashes.py --check
$PY -m pytest -q $S
```

Mesh dumps (one per arm) are reproducible headless:

```bash
CATHEDRAL_SPEC=res://evidence/2026-12-11-mesh-colmap-alignment/provenance/spec_scale_1.15.json \
godot4 --headless --path godot_walk \
  --script res://evidence/2026-12-10-unique-uv-layout/fixture/dump_loft_mesh.gd -- \
  --scene=res://evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/room.tscn \
  --out=/mnt/sharedOs/backrooms-track-a-runtime/mesh-colmap-alignment/fields/scale_1.15_mesh.json
```

## 8. Checks

| Check | Result |
|---|---|
| Evidence tests (`pytest -q …/mesh-colmap-alignment/scripts`) | **11 passed** |
| Godot scripts suite (`pytest -q godot_walk/scripts`) | **2 071 passed, 5 skipped, 96 subtests** |
| Splat pipeline suite (nerfstudio python) | **949 passed** |
| Version table (`version_table.py check`) | exit 0, table v4, 44 entries |
| Module chain versions | exit 0, `valid: true`, 0 errors |
| Library upgrade postcheck | exit 0, 2 748 seals checked, 0 problems |
| Projection implementation p95 | **0.00036 px** (target ≤ 0.1) |
| G4 | baseline pass; candidate 1.15 pass (78.9°); per-station fits fail |
| G5 | pass on every arm (min 1.0001) |
| G7 | **fail** (0.45×, energy 0.34); oracle 0.079 |
| Wall registration (withheld) | **0.186 m** vs 0.05 m target |
| Candidate room headless test | pass, 2 832 triangles |

## 9. What this cannot test

- **An independent wall label.** Every wall band in this run is selected by
  proximity to the baseline profile, so the 0.043 m "tight" number is
  circular and the 0.175–0.186 m broad number includes floor and background.
  A defensible registration target needs image-based wall/floor labels or a
  dense MVS surface, which is experiment 3/4 and was not attempted.
- **The frame roll.** The 67° roll about the path is unresolved. Resolving it
  needs a gravity reference (floor plane + camera up) and a full re-bridge;
  a global rotation is otherwise a physical no-op for the mesh.
- **Relief.** The residual is ±0.4 m of wall shape that a 23-vertex ring
  cannot carry. That is the prerequisite for the 0.20 oracle target, not a
  width fit.
- **G2/G3 camera registration.** The pinhole bridge drops `k1`; in the
  undistorted domain it agrees with the solve. The declared 1.6 m eye height
  is still not realised (2.459 m).
- **Palette/G8 and the operator walk.** Unchanged from #397.

## 10. Files

| File | Purpose |
|---|---|
| `scripts/loft_model.py` | Python replica of the #383 sweep / #395-independent geometry |
| `scripts/alignment_common.py` | shared cloud, path, profile and hold-out helpers |
| `scripts/reprojection_loop.py` | experiment 1: projection loop, lens split, frame audit |
| `scripts/fit_loft.py` | experiments 2/3: four fit arms + held-out residuals + candidate specs |
| `scripts/evaluate_alignment.py` | plan error (legacy, fixed wall, tight) + G4 per arm |
| `scripts/oracle_g7.py` | G5 sizing + G7 oracle on every arm |
| `scripts/rerun_g7.py` | full G7 fusion on the 1.15 candidate |
| `scripts/freeze_comparison.py` | experiment 0 receipt and baseline reproduction |
| `scripts/build_candidate.py` | writes `rooms/cathedral-aligned/` |
| `scripts/plot_alignment.py` | review figure |
| `scripts/generate_pinned_hashes.py` | frozen/candidate/evidence/input/runtime pins |
| `scripts/test_mesh_colmap_alignment.py` | 11 tests |
| `provenance/frozen_comparison.json` | frozen #397 rows |
| `provenance/reprojection_loop.json` | implementation, lens and frame audit |
| `provenance/fit_loft.json` | arms, parameters, held-out residuals, candidate specs |
| `provenance/alignment.json` | plan error and G4 per arm |
| `provenance/oracle_g7.json` | oracle and G5 per arm |
| `provenance/g7_aligned_scale_115.json` | full G7 on the candidate |
| `provenance/pinned_hashes.json` | all pins |
| `rooms/cathedral-aligned/` | walkable candidate room |
| `crops/*.jpg` | 320 × 180 review crops |
| `crops/alignment_summary.png` | oracle vs plan-error figure |

## 11. Merge verdict

**Not accepted.** The projection loop and frame audit are clean and the
experiment explains the #397 number, but the plan registration target (0.05 m
withheld wall median) and the oracle sensitivity target (0.20) are both missed.
The per-station fits that come closest to the points break the G4 dihedral
bound; the G4-passing 1.15× widening improves the wall median to 0.186 m and the
oracle to 0.079 (1.12×) but still fails G7. A dense, relief-carrying mesh or an
independent wall label is the next prerequisite. The operator has not walked
the candidate. No catalog entry, no `layout_eligible` flip, no frozen edit, no
push, no issue close.
