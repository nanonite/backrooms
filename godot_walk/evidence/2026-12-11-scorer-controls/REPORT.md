# #400 — Scorer controls: can the fusion metric detect a known 0.05 m depth shift?

Date: 2026-12-11. Attempt 1/20. **Non-commercial research only.**

Status: **control experiment complete; the scorer is sensitive, the candidate mesh is not accurate.**
`registration_accepted=false`, `scale_calibrated=false`,
`operator_approved=false`. No library room, catalog entry, `layout_eligible`
flag or frozen file was edited. No push and no issue close.

This run executes P0 items 2, 3 and 5 of the
[#398 adversarial review](../../../docs/research/issue-398-plan-adversarial-review.md):

* build the scorer controls **before** more geometry work: identity, textured
  plane, displaced plane and a spatial-block-shuffle null;
* replace the 0.417 m plan statistic with fixed, withheld wall labels, a
  signed normal bias, a separately scored floor and first-hit cross-view
  transfer within 1 and 3 px over all reserved trials, with side, station,
  elevation and triangulation-angle bins;
* keep the #397 coverage and prior-G7 numbers as historical readings, not
  decisions.

## Verdict

* **The controlled instrument detects a 0.05 m shift.** At a 1.0 m baseline
  the separated-view explained fraction falls **0.934 → 0.002** (drop 0.932);
  at 0.5 m it falls **0.929 → 0.334** (drop 0.595). The block-shuffle null is
  **0.0004 p95**, so the detection margin is **1 477× / 2 313×**. At the
  measured wall depth of about 7 m the 0.05 m drop is still **0.698**; at 9 m
  it is **0.424**. Same-view recovery stays in **0.854–0.942** across every
  displacement and baseline, as the self-bake identity argument predicts.
* **The real candidate mesh cannot use that sensitivity.** On 2 375 withheld
  wall labels the signed normal bias is **−0.117 m median, 0.446 m median
  absolute, 1.113 m p95 absolute**. First-hit cross-view transfer is
  **0.29 % within 1 px and 0.96 % within 3 px over all 15 374 reserved
  trials**; 9 151 rays miss the mesh, 595 hit the floor, 337 hit the wrong
  side and 5 843 of the 6 223 hits fail the 0.5 m depth-order check.
* **The 0.417 m number is reproduced once, then retired.** The legacy metric
  is **0.4165 m** on 4 213 points, exactly #397's value. It is not a wall
  measurement: it admits floor and background points, can match the opposite
  wall and depends on the mesh extent.
* **Decision: the scorer is not the reason #396/#397/#398 G7 failed.** None of
  those scores is suspect for depth sensitivity. #396's G7 is still suspect
  for its leaked held-out frame (already fixed by #397); #397 and #398 are
  geometry-limited, as their oracle ceilings and the new signed bias show.
  A mesh must first reach the 0.05 m class before any G7 score can certify it.

## 1. Inputs and licence

| Asset | Use | Licence | Provenance |
|---|---|---|---|
| `peertube/slot-canyon-cathedral-gorge.mp4` frames 1005–1155 | 1080p source, COLMAP points, poses | **CC BY-SA 4.0** | #396 pins |
| `polyhaven/red_sandstone_wall_diff_8k.jpg` | real rock texture for the controls | **CC0** | #394 pins |
| Cathedral COLMAP solve (20 images, 8 550 points) | fixed labels and transfer trials | derived | #396 `sfm_cathedral_A.json` |
| `cathedral_colmap_mesh.json` | baseline candidate mesh | derived | #396 |
| #397 `geometry_vs_points.json` | legacy 0.417 m reproduction | derived | #397 |

Synthetic plane renders and full textures stay under
`/mnt/sharedOs/backrooms-track-a-runtime/scorer-controls/`. The repository
contains scripts, JSON receipts, hashes and three 320 × 180 review crops only.
No download, install, pip, GPU process or Godot capture was used.

## 2. Scorer controls

### 2.1 Identity

The control scene is a 7.5 × 6.0 m plane painted with the CC0 sandstone still
at the #397 wall density (132.342 px/m), a 768 × 576 pinhole camera with the
bridge focal length (920.366 px) and a 25° incidence. The bake/render pipeline
uses the same sampling and mask as the fusion code.

| Control | Explained |
|---|---:|
| identical copy | **1.000000** |
| integer bilinear resample | **1.000000** |
| repeated plane render | **1.000000** |

The identity arm passes losslessly, so the metric is not losing signal in its
own image-coordinate arithmetic.

### 2.2 Textured plane at matched incidence, density, filter and mask

At zero displacement the separated-view transfer is **0.930–0.934** across all
baselines; the residual is the 132 px/m atlas resampling, not geometry. The
high-pass filter is the #386 `ladder_common` sigma-1.0 split and the mask is
eroded by 3 px in every arm.

### 2.3 Displaced plane, cameras fixed

The candidate plane is moved along its normal while the cameras stay fixed.
The bake reads the source camera's true view; the target camera's true view is
the ground truth. Table entries are the mean of the two transfer directions
(A→B and B→A).

| Baseline | 0.00 m | 0.02 m | **0.05 m** | 0.10 m | 0.20 m | Same-view range |
|---:|---:|---:|---:|---:|---:|---:|
| 0.10 m | 0.930 | 0.840 | **0.821** | 0.742 | 0.493 | 0.857–0.942 |
| 0.25 m | 0.931 | 0.812 | **0.677** | 0.333 | 0.003 | 0.855–0.941 |
| 0.50 m | 0.929 | 0.727 | **0.334** | 0.002 | 0.012 | 0.856–0.940 |
| 1.00 m | 0.934 | 0.466 | **0.002** | 0.010 | 0.000 | 0.858–0.942 |
| 1.50 m | 0.932 | 0.206 | **0.028** | 0.000 | 0.000 | 0.854–0.942 |

The 1.50 m row is slightly non-monotonic between 0.05 and 0.10 m (0.028 vs
0.000) because the residual is already at the null floor; the 0.05 m drop is
still 0.904.

**Same-view control.** The zero-displacement same-view arm is 0.942. Every
non-zero displacement sits at 0.854–0.874 because the atlas sampling phase
changes by a fraction of a texel; that 0.07–0.09 phase loss is an order of
magnitude smaller than the 0.60–0.93 cross-view loss at 0.05 m. The same-view
arm therefore cannot see the depth change, exactly as the self-bake identity
argument predicts, while the separated-view arm can.

**Depth sensitivity.** The #397 wall source median of 132.7 px/m implies an
effective wall depth of about 6.9 m at normal incidence. At a 1.0 m baseline:

| Depth | Explained 0 m | Explained 0.05 m | Drop |
|---:|---:|---:|---:|
| 5 m | 0.928 | 0.003 | 0.925 |
| 7 m | 0.899 | 0.201 | 0.698 |
| 9 m | 0.878 | 0.454 | 0.424 |

**Atlas density.** At the chosen 132.342 px/m, 0 m/0.05 m are 0.928/0.003; at
264.684 px/m they are 0.941/0.001; at 66.171 px/m the zero arm itself falls to
0.453, so an under-dense atlas would hide the signal. The #397 atlas is at the
measured source density, not under-dense.

### 2.4 Spatial-block-shuffle null

The real sandstone view is cut into 16/32/64 px blocks and shuffled 48 times
per baseline. Pooled over baselines and block sizes:

| Null statistic | Explained |
|---|---:|
| median | 0.000005–0.000076 |
| p95 | **0.000407** |
| max | 0.000616 |

The null is four orders of magnitude below the 0.05 m control values. The
plane control therefore has an unambiguous separation from an unrelated but
locally textured view.

### 2.5 Decision

`plane_controls.json` records `all_realistic_baselines_detect = true`. The
#396/#397/#398 nearest view separations are 0.55–0.58 m median (fourth
neighbour 1.33–1.60 m), which is inside the 0.5–1.5 m rows above. **The
instrument sees a 0.05 m displacement at the baselines the prior G7 runs
actually used.** It would still see it at 0.10 m, so a null result at 0.05 m
would not be a scorer-resolution artifact.

## 3. Replacement for the 0.417 m plan statistic

### 3.1 Fixed, withheld labels

Labels are built from the SFM point cloud alone: local 20-neighbour normals,
the bridged camera path, a 0.6–3.0 m path radius, a radial normal dot ≥ 0.6
and a triangulation angle ≥ 1°. Half the point IDs are reserved by a SHA-256
hash split before any score is computed; the scored half is never used to pick
a threshold.

| Population | Count |
|---|---:|
| COLMAP points | 8 550 |
| inside the mesh arc 0.5–13.4 m | 8 550 |
| wall labels | **4 747** |
| reserved wall labels | **2 375** (left 416, right 1 959) |
| floor labels | 1 |
| beyond 3.0 m path radius | 3 120 |
| weak radial normal | 682 |

The label hash is `14c96555…eb8f2823`. The sparse solve is effectively
wall-only: there are too few floor points to score. The floor is reported
separately and **unsupported** (1 reserved label, below the 10-label minimum).

### 3.2 The 0.417 m number, reproduced once

| Legacy arm | Value |
|---|---:|
| population (mesh z range) | 4 213 |
| median plan distance | **0.4165 m** |
| p25 / p75 / p95 | 0.1842 / 0.8189 / 1.7866 m |

This matches #397's 0.4165 m. It is recorded as deprecated and is not used for
a decision.

### 3.3 Signed normal bias

The candidate wall is split by side; each reserved point is matched only to
the same-side wall triangles, and the signed distance is measured along the
candidate face normal oriented toward the path. No vertical component is
dropped.

| Statistic | Value |
|---|---:|
| points | 2 375 |
| median signed | **−0.1166 m** |
| median absolute | **0.4464 m** |
| p25 / p75 signed | −0.5097 / 0.3707 m |
| p95 absolute | **1.1133 m** |
| max absolute | 2.2102 m |

Per-bin summaries (all bins are in `geometry_replacement.json`):

| Bin | Points | Median signed | Median abs | p95 abs |
|---|---:|---:|---:|---:|
| left | 416 | +0.372 | 0.583 | 1.306 |
| right | 1 959 | −0.182 | 0.423 | 1.086 |
| station 0.5–3 m | 2 | +0.169 | 0.467 | 0.619 |
| station 3–5.5 m | 150 | +0.485 | 0.522 | 0.898 |
| station 5.5–8 m | 288 | +0.249 | 0.459 | 0.937 |
| station 8–10.5 m | 795 | −0.220 | 0.477 | 1.213 |
| station 10.5–13.4 m | 1 140 | −0.192 | 0.420 | 1.118 |
| elevation −1–0 m | 943 | −0.041 | 0.344 | 0.927 |
| elevation 0–1 m | 817 | −0.111 | 0.455 | 1.044 |
| triangulation 5–10° | 722 | −0.170 | 0.460 | 1.231 |
| triangulation 10–20° | 1 208 | −0.073 | 0.446 | 1.045 |
| triangulation 45–90° | **0** | — | — | — |

### 3.4 First-hit cross-view transfer

Trial rule: for every reserved wall point, every consecutive pair of its
observations in camera-path order, in both directions. Each trial casts the
source observation's ray into the full candidate mesh, takes the first hit,
reprojects it into the target camera and compares it with that camera's
observation. The denominator is **all 15 374 reserved trials**; misses,
occlusions, wrong-side hits and depth-order failures are counted separately.

| Measure | Undistorted | Raw |
|---|---:|---:|
| trials | 15 374 | 15 374 |
| hit mesh | 6 223 | 6 228 |
| no hit | **9 151** | 9 146 |
| reprojects outside target | 66 | 66 |
| wrong side | 337 | 338 |
| surface mismatch (wall point → floor) | 595 | 602 |
| depth-order fail (> 0.5 m) | 5 843 | — |
| **within 1 px / all trials** | **0.293 %** | 0.306 % |
| **within 3 px / all trials** | **0.956 %** | 0.976 % |
| median error on hits | 54.2 px | 54.5 px |
| p95 error on hits | 356.2 px | 358.7 px |

The distinction between the undistorted and raw arms is about 1 px, so the
dropped `SIMPLE_RADIAL k1` is not the reason for the failure. The first-hit
arm fails because the candidate mesh does not sit where the observed rays
intersect the wall.

Bins (undistorted; empty bins are published):

| Bin | Trials | Within 3 px | Wrong side | No hit |
|---|---:|---:|---:|---:|
| left | 1 992 | 2.71 % | 0 | 258 |
| right | 13 382 | 0.70 % | 337 | 8 893 |
| station 3–5.5 m | 652 | 2.30 % | 0 | 8 |
| station 5.5–8 m | 1 344 | 1.49 % | 0 | 746 |
| station 8–10.5 m | 5 056 | 0.55 % | 0 | 3 788 |
| station 10.5–13.4 m | 8 314 | 1.01 % | 337 | 4 605 |
| elevation −1–0 m | 6 406 | 1.06 % | 41 | 3 645 |
| elevation 0–1 m | 4 984 | 1.04 % | 16 | 4 021 |
| triangulation 5–10° | 4 112 | 1.00 % | 130 | 2 293 |
| triangulation 10–20° | 8 104 | 0.85 % | 163 | 4 788 |
| triangulation 45–90° | 0 | — | — | — |

### 3.5 The frame roll

The camera-only similarity maps the COLMAP vertical to
`[0.858, 0.388, −0.336]` in the room frame, **67.17° from room `y`**. A nearly
straight camera path leaves the roll about the path unconstrained. The labels
therefore use the COLMAP vertical for elevation, the path tangent for station
and a path-relative lateral axis for side, rather than room `y`. The signed
normal bias is independent of that choice because it is measured along the
candidate wall normal.

This roll is consistent with the old result: #398 already reported that the
plan metric is measured perpendicular to room `y`, not gravity.

## 4. Which prior G7 scores are suspect?

| Prior score | Suspect for depth sensitivity? | Still suspect for |
|---|---|---|
| #396 G7 | **No** — control detects 0.05 m at 0.55 m nearest separation | held-out frame leaked into the training bake; fixed by #397 |
| #397 G7 | **No** — control detects 0.05 m at 0.58 m nearest separation | geometry: oracle ceiling 0.071 on this mesh; signed bias 0.446 m median absolute |
| #398 G7 | **No** — same baselines; #398's withheld wall median is 0.186 m, still > 0.05 m | geometry: candidate still misses the 0.05 m class; oracle 0.079 |

A G7 score below 2× is therefore not evidence that the high-pass scorer is
blind. It is evidence that the candidate wall is too far from the observed
wall for any texture to transfer.

## 5. Reproduce

```bash
cd /mnt/sharedOs/backrooms-workspace
PY=~/anaconda3/envs/nerfstudio/bin/python
S=godot_walk/evidence/2026-12-11-scorer-controls/scripts

$PY $S/plane_controls.py          # identity, plane, displacement, null, density, depth
$PY $S/prior_baselines.py         # #396/#397/#398 view separations
$PY $S/geometry_replacement.py    # labels, signed bias, first-hit transfer
$PY $S/generate_pinned_hashes.py  # pins
python3 -m pytest -q $S
~/.local/bin/ruff check $S
```

The geometry run takes about 4.5 minutes on this host (15 374 rays × 2 arms
over 2 832 triangles in NumPy). The plane controls take under a minute.

## 6. Checks

| Check | Result |
|---|---|
| Evidence tests (`pytest -q …/scorer-controls/scripts`) | **14 passed** |
| Ruff check / format | clean |
| Godot scripts suite (`pytest -q godot_walk/scripts`) | **2 071 passed, 5 skipped, 96 subtests** |
| Splat pipeline suite (nerfstudio) | **949 passed** |
| Version table (`version_table.py check`) | exit 0, 44 entries, table v4 |
| Module chain versions | exit 0 |
| Library upgrade postcheck | exit 0, 2 748 seals, 0 problems |
| Frozen files / candidate room | unchanged, pinned |
| Catalog / `layout_eligible` | no entry, no flip |
| GPU processes | none touched |

## 7. What this cannot test

* **Absolute metric scale.** The plane control uses the bridge focal length
  and the declared 1.6 m anchor; it tests relative depth sensitivity, not an
  independent length.
* **The floor.** The sparse solve has one floor label, so the floor is
  reported unsupported. A floor score needs a denser solve or an independent
  floor survey.
* **The #398 candidate arm.** This run scores the #396 baseline mesh. #398's
  candidate is a separate arm; its own report gives a 0.186 m withheld wall
  median, still outside the 0.05 m class.
* **Real lens and rolling-shutter effects.** The plane control is pinhole and
  distortion-free; the raw transfer arm uses the observed pixels and differs
  from the undistorted arm by about 1 px, not enough to explain the failure.
* **A walked room.** No G9/operator walk was performed.

## 8. Files

| File | Purpose |
|---|---|
| `scripts/scorer_common.py` | paths, texture, masked sigma-1.0 high-pass metric |
| `scripts/plane_scene.py` | analytic camera, plane, bake, atlas render, block shuffle |
| `scripts/plane_controls.py` | identity, plane, displacement, null, density, depth |
| `scripts/prior_baselines.py` | prior G7 view separations |
| `scripts/geometry_common.py` | labels, local frame, mesh faces, ray cast |
| `scripts/geometry_replacement.py` | signed bias, floor, first-hit transfer, bins |
| `scripts/generate_pinned_hashes.py` | frozen/input/evidence/crop pins |
| `scripts/test_scorer_controls.py` | 14 evidence checks |
| `provenance/plane_controls.json` | all plane arms and the decision |
| `provenance/prior_baselines.json` | #396/#397/#398 nearest-view separations |
| `provenance/geometry_replacement.json` | labels, legacy, bias, floor, transfer |
| `provenance/pinned_hashes.json` | all pins |
| `crops/plane_b0p50_d*.jpg` | 320 × 180 review crops |
