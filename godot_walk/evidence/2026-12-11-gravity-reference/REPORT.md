# #401 — Gravity/up reference for COLMAP-derived lofts

Date: 2026-12-11. Attempt 1/20. **Non-commercial research only.**

Status: **experiment complete; the 67° roll is explained and removed, the 0.05 m
target is still missed.** `registration_accepted=false`,
`scale_calibrated=false`, `operator_approved=false`. No library room, catalog
entry, `layout_eligible` flag or frozen file was edited. No push and no issue
close.

This run follows #398 and #400. It tests independent gravity/up cues on the
Cathedral solve, re-scores the #398 plan error in the corrected frame, and runs
one curved-path clip as a generality check. The #400 verdict is respected:
**the scorer itself detects a 0.05 m shift**, so the remaining miss is geometry,
not instrument resolution.

## Verdict

- **The 67° roll is mostly a VGGT coordinate-convention error, not the
  near-collinear path.** VGGT extrinsics are OpenCV **world-to-camera**
  (`x_cam = R x_world + t`), so the camera centre is `-R.T @ t` and the world
  camera up is `R.T @ [0, -1, 0]`. The shared measurement helper used
  `-R @ t` and `R @ [0, -1, 0]`, which bent the target path and rolled the
  centre-only similarity. Refitting the same similarity with the documented
  convention drops the roll from **71.9° (combined cue) / 68.5° (camera-up
  cue)** to **5.8° / 9.25°**. The remaining few degrees are the genuine
  near-collinear gauge freedom.
- **Independent scene cues agree with the camera up.** The Manhattan vertical
  of the dominant wall planes is **6.0°** from the mean camera up; the largest
  horizontal overhang plane is **9.1°** from it; the two scene cues differ by
  **11.4°**. The combined up is within **0.9°** of the camera up. The floor
  itself is **not recoverable** from this sparse wall-only solve and is
  reported unsupported rather than replaced by a fitted plane.
- **The corrected frame re-scores #398 as follows** (candidate is the 1.15×
  widening; held-out stations are 4–5 and 10–11):

  | Frame | baseline held-out | candidate held-out | candidate tight held-out |
  |---|---:|---:|---:|
  | #398 shipped frame | 0.2419 m | 0.1856 m | 0.1171 m |
  | VGGT convention fixed | 0.1933 m | 0.0902 m | 0.0603 m |
  | **convention + gravity** | **0.1599 m** | **0.0761 m** | **0.0592 m** |

  The candidate improves by **59 %** (0.186 → 0.076 m) but is still **1.5× the
  0.05 m target**. The residual is the shape/relief limit #398 identified, not
  the frame roll.
- **The curved-path clip confirms the method but not the "path plane" cue.**
  On Beelitz 84–99 s the gimbal camera up is stable to **0.28°**, the ground
  plane agrees with it within **7.6°**, and the ground plane is stable to
  **0.3–1.0°** under a split-half refit. The visually curved path is still
  nearly collinear in 3-D (flatness ratio **0.021**), so its plane normal is
  **39.4°** from the camera up and is not a reliable gravity cue. The reliable
  cues are the gimbal up and the ground plane.
- **The #400 scorer is not the blocker.** The controlled instrument detects a
  0.05 m shift at the baselines used here. The remaining 0.076 m is a candidate
  geometry miss.

## 1. Inputs and licence

| Asset | Use | Licence | Provenance |
|---|---|---|---|
| `peertube/slot-canyon-cathedral-gorge.mp4` frames 1005–1155 | Cathedral source | **CC BY-SA 4.0** | #396 pins |
| Cathedral COLMAP sparse solve (20 images, 8 550 points) | up cues and re-score | derived | #396 `sfm_cathedral_A.json` |
| VGGT export `samples/A/export/vggt_geometry.npz` | convention audit and corrected bridge | derived | #396 |
| `peertube/beelitz-hospital-drone.mp4` 84–99 s | curved-path check | **CC BY 4.0** | `PROVENANCE.json` (`3f62c877…`) |
| Beelitz COLMAP solve (24 frames, 15 298 points) | curved-path cues | derived, this run | runtime `gravity-reference/beelitz84/` |

Full frames, COLMAP models and the 16 s Beelitz window stay under
`/mnt/sharedOs/backrooms-track-a-runtime/gravity-reference/`. The repository
holds scripts, JSON receipts, hashes and two 320 × 180 review crops only. No
download, install, pip, GPU process or Godot capture was used. COLMAP was run
on CPU (`SiftExtraction.use_gpu 0`, `SiftMatching.use_gpu 0`); the existing GPU
processes were not touched.

## 2. Cathedral cues

`cathedral_up.py` estimates three cues in the COLMAP frame:

| Cue | Vector (SFM frame) | Evidence |
|---|---|---|
| Mean camera up | `[-0.0235, -0.9997, -0.0004]` | 20 frames, max deviation **2.01°** |
| Manhattan wall vertical | `[-0.1044, -0.9923, 0.0659]` | 3 dominant wall planes; wall-normal angles to the vertical 85.7°/87.2°/84.5° (walls 3–5° off vertical) |
| Largest horizontal overhang | `[-0.1123, -0.9849, -0.1315]` | 367 points, 9.1° from the camera up |
| Combined up | `[-0.0804, -0.9965, -0.0221]` | mean of the three, sign-aligned |

Pairwise axis angles: camera–walls **6.01°**, camera–overhang **9.13°**,
walls–overhang **11.35°**. The combined up is **3.5°** from the camera up. The
scene geometry therefore corroborates the "operator held the camera level"
prior to within about 6–9°.

The sparse solve is wall-only. The #400 strict floor label found one point;
the largest below-camera plane is a wall, not a floor. **The floor is reported
unsupported.** This is exactly the limitation #400 found, and this run does not
paper over it with a fitted plane.

## 3. The roll and its cause

The path is nearly collinear:

| Quantity | Value |
|---|---:|
| Path singular values | 15.71, 1.04, 0.22 m |
| Flatness ratio (smallest / largest) | **0.0137** |
| Planarity RMS | 0.048 m |
| Historical #398 axis roll (`R @ [0,1,0]` vs room `y`) | **67.17°** |
| Camera-up cue in the shipped frame | **68.51°** |
| Combined cue in the shipped frame | **71.90°** |

The shipped target path is bent because the VGGT centres were built with
`-R @ t` instead of `-R.T @ t`. Refitting the same centre-only similarity with
the documented convention:

| Frame | Similarity RMS | Up in room | Axis angle to room `y` |
|---|---:|---|---:|
| Shipped `-R t` | 0.850 m | `[-0.890, -0.311, 0.335]` | **71.90°** |
| Convention fixed | **0.544 m** | `[-0.092, 0.995, 0.043]` | **5.80°** |

The convention fix also cuts the similarity RMS by 36 %. The residual 5.8° is
the genuine near-collinear gauge freedom; the independent up cue removes it
with a **5.80°** rotation. Using the camera-up cue alone gives 9.25°; the
difference between the two cues is the scene-tilt uncertainty and is reported,
not hidden.

**Recommendation (not done here).** `godot_walk/scripts/vggt_scene_geometry.py`
should use `-R.T @ t` and `R.T @ [0, -1, 0]`. It is not a frozen file, but
changing it would invalidate every prior VGGT-derived room and receipt, so this
run keeps the shared pipeline untouched and performs the corrected computation
in the evidence. A dedicated issue should fix the helper and re-run the VGGT
rooms.

## 4. Cathedral re-score

`cathedral_rescore.py` uses the #398 metric and populations unchanged:

* **legacy**: every point inside the mesh plan-z range;
* **fixed wall**: lateral distance 0.75–1.0 profile half-widths plus 0.8 m
  outside, selected once from the baseline profile;
* **held out**: contiguous station blocks 4–5 and 10–11.

The shipped frame reproduces #398 exactly (baseline legacy **0.4159 m** vs
#397's 0.4165 m; baseline fixed wall **0.1746 m**; baseline held-out
**0.2419 m**; candidate held-out **0.1856 m**). The corrected frames are:

| Frame | Arm | legacy | fixed wall | fixed wall held | tight held |
|---|---|---:|---:|---:|---:|
| shipped | baseline | 0.4159 | 0.1746 | 0.2419 | 0.0430 |
| shipped | 1.15 | 0.4265 | 0.1514 | 0.1856 | 0.1171 |
| convention fixed | baseline | 0.4987 | 0.4709 | 0.1933 | 0.0536 |
| convention fixed | 1.15 | 0.3743 | 0.3409 | **0.0902** | 0.0603 |
| convention + gravity | baseline | 0.4749 | 0.4486 | **0.1599** | 0.0455 |
| convention + gravity | 1.15 | 0.3516 | 0.3160 | **0.0761** | 0.0592 |

The legacy and all-wall medians are **not** like-for-like across frames: the
corrected frame changes the lateral axis, so the wall band selects a different
point population (1 308 → 2 280 points), and the retired legacy metric admits
floor and background points. The held-out median is the number #398 used for
the 0.05 m milestone; it improves from **0.186 m to 0.076 m** and still misses.

**Instrument check.** #400's controlled plane experiment detects a 0.05 m shift
at the 0.5–1.5 m baselines used here (explained fraction falls 0.93 → 0.00 at
1.0 m; 0.93 → 0.33 at 0.5 m; null p95 0.0004). The 0.076 m result is therefore
not a scorer-resolution artifact. A dense, relief-carrying mesh or an
independent image-based wall label remains the next prerequisite.

## 5. Curved-path clip

`curved_clip.py` runs on a 16 s window (84–99 s) of the Beelitz drone clip,
24 frames at 1.5 fps. COLMAP registered all 24 frames (15 298 points) on CPU.

| Quantity | Value |
|---|---:|
| Camera-up spread | **0.28°** |
| Ground plane inliers | 3 185 |
| Ground plane extent | 45.3 × 2.6 × 21.7 units |
| Ground plane median residual | 0.060 units |
| Ground normal angle to camera up | **7.57°** |
| Ground split-half normal agreement | **0.29–0.97°** |
| Path singular values | 18.59, 1.11, 0.38 |
| Flatness ratio | **0.0207** |
| Planarity RMS | 0.078 |
| Total absolute turn / net turn | 85.3° / 22.0° |
| Path-plane normal angle to camera up | **39.42°** |

The clip is visibly curved, but its 3-D path is still nearly collinear
(flatness ratio 0.021), so the path-plane normal is a poor gravity cue. The
gimbal camera up and the ground plane are the reliable cues and agree within
**7.6°**; the ground plane is stable to **1°** under split-half refits. The
"roll before" using the path plane is **39.4°**; the "roll after" using the
gimbal up is **0°**, with the ground plane as the independent check at 7.6°.
The ground difference is consistent with a local ground slope, which the #399
note warns may differ from gravity.

## 6. Checks

| Check | Result |
|---|---|
| Evidence tests (`pytest -q …/gravity-reference/scripts`) | **13 passed** |
| Ruff check / format | clean |
| Godot scripts suite (`pytest -q godot_walk/scripts`) | **2 071 passed, 5 skipped, 96 subtests** |
| Splat pipeline suite (nerfstudio python) | **949 passed** |
| Version table (`version_table.py check`) | exit 0, 44 entries, table v4 |
| Module chain versions | exit 0, `valid: true`, 0 errors |
| Library upgrade postcheck | exit 0, 2 748 seals, 0 problems |
| Pinned hashes | `PINNED_HASHES_OK` |
| Frozen files / catalog / `layout_eligible` | unchanged, pinned |
| GPU processes | none touched |

## 7. What this cannot test

- **An independent wall label.** The fixed wall set is still selected by
  proximity to the baseline profile. The held-out 0.076 m is a fair
  arm-to-arm comparison but not an independent wall measurement. #400's signed
  normal bias and first-hit transfer remain the better instruments and should
  be re-run on the corrected frame as a follow-up.
- **The floor.** The Cathedral sparse solve has one strict floor label. The
  floor cue is reported unsupported. A denser solve, MVS surface or labelled
  level floor track is needed.
- **Absolute metric scale.** The 1.6 m eye height is still a declared prior;
  the corrected frame's camera path sits 0.84 m above the mesh floor in the
  point frame. The #396/#397 eye-height gap is not fixed here.
- **A strong 3-D curved path.** The Beelitz path is curved in plan but nearly
  collinear in 3-D. A clip with a large out-of-plane turn (or a walking loop)
  would test the path-plane cue more strongly.
- **The shared VGGT helper.** The convention fix is demonstrated in the
  evidence, not applied to `vggt_scene_geometry.py`; prior VGGT rooms and
  receipts still carry the old centres.
- **A walked room.** No G9/operator walk was performed.

## 8. Files

| File | Purpose |
|---|---|
| `scripts/gravity_geometry.py` | rotation, RANSAC plane, Manhattan vertical, path plane |
| `scripts/gravity_common.py` | Cathedral/Beelitz loading, VGGT convention audit, corrected bridge |
| `scripts/cathedral_up.py` | cue extraction, shipped vs corrected roll |
| `scripts/cathedral_rescore.py` | #398 plan-error re-score in three frames |
| `scripts/curved_clip.py` | Beelitz camera-up, ground-plane and path cues |
| `scripts/make_crops.py` | 320 × 180 review crops |
| `scripts/generate_pinned_hashes.py` | frozen/input/script/receipt/runtime pins |
| `scripts/test_gravity_reference.py` | 13 evidence checks |
| `provenance/cathedral_up.json` | cues and roll |
| `provenance/cathedral_rescore.json` | plan-error scores in three frames |
| `provenance/curved_clip.json` | curved-path cues and correction |
| `provenance/pinned_hashes.json` | all pins |
| `crops/cathedral_frame0.jpg` | review crop |
| `crops/beelitz84_frame0.jpg` | review crop |

## 9. Reproduce

```bash
cd /mnt/sharedOs/backrooms-workspace
PY=~/anaconda3/envs/nerfstudio/bin/python
S=godot_walk/evidence/2026-12-11-gravity-reference/scripts

$PY $S/cathedral_up.py          # cues + shipped/convention-fixed roll
$PY $S/cathedral_rescore.py     # three-frame plan-error re-score
$PY $S/curved_clip.py           # Beelitz curved-path cues
$PY $S/make_crops.py            # review crops
$PY $S/generate_pinned_hashes.py --check
$PY -m pytest -q $S
~/.local/bin/ruff check $S
```

The Beelitz COLMAP model is reproducible on CPU:

```bash
ffmpeg -ss 84 -t 16 -i /mnt/sharedOs/backrooms-track-a-runtime/resolution-ladder/peertube/beelitz-hospital-drone.mp4 \
  -vf fps=1.5 -start_number 0 /mnt/sharedOs/backrooms-track-a-runtime/gravity-reference/beelitz84/frames/frame_%03d.png
colmap feature_extractor --database_path database.db --image_path ../frames \
  --ImageReader.single_camera 1 --ImageReader.camera_model SIMPLE_RADIAL \
  --SiftExtraction.use_gpu 0
colmap exhaustive_matcher --database_path database.db --SiftMatching.use_gpu 0
colmap mapper --database_path database.db --image_path ../frames --output_path sparse
```

## 10. Merge verdict

**Not accepted as a registration.** The experiment explains and removes the
67° roll, and it separates the VGGT convention error from the genuine
near-collinear gauge freedom. The independent scene cues corroborate the
camera up. But the corrected candidate still misses the 0.05 m held-out wall
target at **0.076 m**, and the fixed wall set remains circular. No catalog
entry, no `layout_eligible` flip, no frozen edit, no push, no issue close. The
next prerequisite is an independent wall label or a dense relief-carrying
surface, not another frame rotation.
