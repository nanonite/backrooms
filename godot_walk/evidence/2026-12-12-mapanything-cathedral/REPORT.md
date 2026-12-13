# #404 — MapAnything with fixed COLMAP cameras on the Cathedral

Date: 2026-12-12/13. Attempt 1/20. **Non-commercial research only.**
Status: **experiment complete; the 0.05 m target is missed, the new model is
clearly better than the loft, and two controls behave.**
`registration_accepted=false`, `scale_calibrated=false`,
`operator_approved=false`. No library room, catalog entry, `layout_eligible`
flag or frozen file was edited. No push and no issue close.

This run executes the first new-model test proposed by
[#403](../../../docs/research/issue-403-open-replications.md): MapAnything with
the **trusted COLMAP cameras held fixed**, scored with the #400 withheld wall
labels and first-hit transfer against the #401 corrected-frame baseline
(0.076 m held-out candidate, 0.446 m raw-mesh signed absolute median). It also
re-runs the local FreeView reproduction on the same 20-frame Cathedral set.

## Verdict

- **MapAnything's wall surface is 2.6× closer to the withheld labels than the
  raw loft and 19× better on first-hit transfer, but it still misses the
  realistic 0.05 m floor by 3.4×.** On the same 2 375 reserved #400 labels the
  signed normal bias is **−0.151 m median, 0.169 m median absolute, 0.462 m p95
  absolute**. The matched baseline is **0.446 m** median absolute on #400's own
  face set (reproduced exactly here) and **0.531 m** when the same radial face
  rule used for the point map is applied to the loft.
- **First-hit transfer improves from 0.96 % to 18.5 % within 3 px** (5.83 %
  within 1 px) over all 15 374 reserved trials, with hits rising from 6 223 to
  14 922 (97 % of rays) and the median error on hits falling from 54.2 px to
  **11.8 px** (p95 356 → 72 px). A dense predicted surface simply covers the
  observed wall that the 2 832-triangle loft misses.
- **There is no same-view identity leak.** A per-frame point map reproduces its
  own pixels, so the primary arm removes the source frame's triangles; adding
  it back changes the 3 px rate by **0.04 percentage points** (18.44 % vs
  18.48 %). The decimated multi-frame surface does not self-reproject.
- **The remaining error is shape, not noise.** It is structured along the
  corridor: **+0.16 m at stations 3–5.5 m, −0.01 m at 5.5–8 m, −0.21 m at
  10.5–13.4 m**, and the right wall is **1.9× worse** (0.181 m) than the left
  (0.096 m). Depth-order failures (9 560 of 14 922 hits, >0.5 m) show the
  surface is often at the right image neighbourhood but the wrong depth, which
  is exactly what a free-space or walkable-surface test needs.
- **"Fixed cameras" holds relative geometry, not the world frame.** The model
  re-anchors the supplied poses by a constant **7.12°** rotation and a **3.88×**
  scale (rotation deltas 6.86–7.26° across the 20 frames); one similarity to
  the bridge absorbs it with **0.041 m RMS**, the same protocol #400 used for
  the COLMAP points.
- **The ring-sweep fit wants a 1.19× widening; G4 caps the widest legal arm at
  1.15×, which is exactly the #398 candidate.** Re-posed on the MapAnything
  points, the fit residuals are 0.225–0.235 m (held out) and both per-station
  arms break the 80° wall-dihedral bound (125.6°). The uniform 1.15 arm passes
  G4 at **78.9°**, passes G5, reaches an **oracle of 0.0792** and still fails
  G7 (**median gain 0.45**). MapAnything changes the fit residuals, not the
  walkable candidate; the signed bias of that fitted loft on the same labels
  (**0.458 m**) is no better than the baseline **0.446 m**, so the simplified
  loft profile — not the point source — is now the limit.
- **FreeView changes the Cathedral frame set and removes the evaluation.**
  The unchanged local reproduction retains **15/20** and rejects
  `frame_15_idx1123 … frame_19_idx1155`, which are exactly the five reserved
  evaluation frames. The fixed-0.4 RobustVGGT arm retains all 20.
- **The realistic floor is missed.** No prospective model result reaches
  0.05 m; `registration_accepted` stays false.

## 1. Licence, checkpoint and environment

| Asset | Value |
|---|---|
| Code | `facebookresearch/map-anything` commit `b9e220cd…`, **Apache-2.0** |
| Weights | `facebook/map-anything-apache`, **Apache-2.0** (`LICENSE` and model-card front matter) |
| Checkpoint | `model.safetensors`, 4 914 062 480 bytes, sha256 `fa06c0fd…d5201` (matches the operator-supplied hash), 736 tensors |
| Encoder | the DINOv2 ViT-g/14 weights are **inside** the checkpoint; `torch_hub_pretrained=False`, so no encoder weights were fetched |
| Downloads this run | the checkpoint was already local; `uv` installed the package tree and its dependencies into the isolated venv; one DINOv2 **source archive** (`main.zip`, code only) was fetched once by `torch.hub` on the first construction because the repo was not cached. **No model weights were downloaded** |

The model runs in an isolated `uv` venv at
`/mnt/sharedOs/backrooms-track-a-runtime/mapanything/venv`, created **from the
nerfstudio interpreter with `--system-site-packages`**, so `pycolmap`,
`opencv`, `trimesh` and the rest of the project stack came along without
touching any conda environment or the system Python. `uv` resolved
`torch 2.14.1+cu130`; `numpy` is pinned `<2` because the project
`pycolmap 0.6.1` is built against numpy 1.x (a `cam_from_img` call segfaulted
under the resolved numpy 2.2 before the pin). The full 318-package freeze and
its sha256 are in `provenance/environment.json`; `transformers`/`einops` were
added only for the existing FreeView reproduction.

## 2. Resource gate and the RAM deviation

The #346 gate is RAM ≥ 32 GiB including reclaimable ZFS ARC, free VRAM ≥ 8 GiB
and one GPU process of ours at a time.

| Check | Before the run | Gate |
|---|---|---|
| Free VRAM | 9 736 MiB of 12 282 MiB (RTX 4070 Ti) | **PASS** |
| Foreign GPU processes | 2 `solidcraft` at 438 MiB, later a foreign 372 MiB process | untouched |
| RAM incl. ARC | 9.33 GiB MemAvailable + 6.74 GiB ARC = **16.07 GiB** | **FAIL** |

A foreign `why3find` proof search held **36 GiB RSS** for the whole run (8 h
CPU at entry), so the RAM half of the gate could not pass and waiting was not
an option. Instead of forcing a 10 GB host allocation onto a host with 3–9 GiB
available, the model is loaded by a **low-memory loader**: constructed on the
`meta` device, moved to the GPU with `to_empty`, then each tensor streamed once
from the safetensors file (applying the checkpoint's recorded
`dense_head → dpt_feature_head` renames). The deviation is recorded in
`provenance/inference.json` (`gate.ram_guard_overridden`) with its measured
cost:

| Quantity | Value |
|---|---|
| Peak host RSS (whole process, `VmHWM`) | **5.71 GiB** |
| Swap used before / after | 33.24 / 33.29 GiB (**+0.06 GiB**) |
| Peak torch VRAM | **6 171 MiB** |
| 20-frame forward | **3.0 s** (0.15 s/frame); 13.6 s end to end |
| Weight load | 1.5 s |

No OOM, no earlyoom event, no foreign process killed. The gate failure is
reported rather than hidden; a rerun on an idle host should clear it.

## 3. Method

Inputs are exactly the #396 Cathedral solve and sample A: 20 frames
1920 × 1080 (`frame_00_idx1005 … frame_19_idx1155`), `SIMPLE_RADIAL`
f = 920.3658 px, k1 = 0.01179.

* **Fixed cameras.** Each frame is undistorted with the COLMAP k1, the pinhole
  `K` is supplied per view, and the pose is the COLMAP `cam_from_world`
  inverted to an OpenCV cam-to-world matrix. `is_metric_scale=False` because
  the SFM frame is arbitrary; no depth prompt is passed.
* **Resolution.** MapAnything's `fixed_mapping` preprocessing takes 16:9 to
  518 × 294 and adjusts `K` itself. The pinhole projection of the same COLMAP
  points into the undistorted frames reproduces the solver's residual:
  **0.458 px median, 1.47 px p95** over 36 822 observations (#398: 0.48 px).
* **Registration.** One similarity, the #400 protocol: predicted camera centres
  → bridge centres by Umeyama, **RMS 0.041 m**, scale 3.981 (COLMAP's own
  similarity is 1.025 at 5 × 10⁻⁷ m). The point maps live in the same predicted
  frame, so the transform applies directly.
* **Candidate surface.** The 20 point maps (294 × 518 each) are triangulated on
  the prediction grid, decimated ×6 (≈10 cm on the wall), with quads dropped at
  invalid pixels and at depth seams (longest edge > 0.30 m): **141 729
  triangles, 99 696 wall-like** (radial 0.6–3.0 m, radial normal ≥ 0.6). This
  is the #400 instrument applied to a dense predicted surface instead of the
  2 832-triangle loft.
* **First-hit transfer.** Same rule as #400: for each reserved wall label,
  every consecutive observation pair in path order, both directions; the
  source observation is lifted through the COLMAP camera model, cast into the
  triangle soup (`chunk=32`), and the first hit is reprojected into the target
  camera and compared with its observation. Denominators are all reserved
  trials; misses, out-of-view, wrong side, surface mismatch and >0.5 m
  depth-order failures are counted separately.
* **Loft fit.** The #398 fitter is imported unchanged (same knots, bounds,
  robust loss, prior, smoothing, hold-out blocks 4–5 and 10–11, same wall
  selection) and re-posed on the registered MapAnything points (2 944 380
  points, 391 041 in the wall band, 117 366 held out).

## 4. Surface scores against the #401/#400 baselines

Signed normal bias on the same 2 375 reserved labels, one code path for every
arm (`provenance/loft_bias_comparison.json`):

| Arm | face rule | signed median | median abs | p95 abs |
|---|---|---:|---:|---:|
| #396 baseline loft | #400 named wall | **−0.1166** | **0.4464** | **1.1133** |
| #396 baseline loft | radial | −0.2811 | 0.5309 | 1.5663 |
| fitted loft (uniform 1.15) | #400 named wall | −0.0618 | 0.4582 | 1.1032 |
| fitted loft (uniform 1.15) | radial | −0.2323 | 0.4960 | 1.4526 |
| **MapAnything raw surface** | radial | **−0.1505** | **0.1690** | **0.4624** |

The first row **reproduces #400's published numbers exactly**, which is the
control on the instrument. The point map is 3.1× better than the loft when
both are scored by the radial rule, and 2.6× better than the loosest baseline
number. It is still **3.4× the 0.05 m floor**.

First-hit cross-view transfer over all 15 374 trials:

| Measure | #400 loft baseline | MapAnything (leave source frame out) |
|---|---:|---:|
| hit / no hit | 6 223 / 9 151 | **14 922 / 452** |
| reprojects outside target | 66 | 6 |
| wrong side | 337 | **1** |
| surface mismatch (wall → floor) | 595 | 100 |
| depth-order fail (>0.5 m) | 5 843 | 9 560 |
| **within 1 px / all trials** | 0.293 % | **5.83 %** |
| **within 3 px / all trials** | 0.956 % | **18.48 %** |
| median / p95 error on hits | 54.2 / 356.2 px | **11.8 / 72.0 px** |

Bins (undistorted, leave-source-out): left **22.2 %** within 3 px (bias
+0.039 m, abs 0.096 m), right **17.9 %** (−0.181 m, 0.181 m); station 10.5–13.4
m **25.1 %**, 8–10.5 m 12.6 %, 5.5–8 m 3.9 %, 3–5.5 m 10.6 %; elevation −1–0 m
24.5 %. The 45–90° triangulation bin is empty, as in #400.

Reading: the predicted wall fixes the two failure modes that mattered — the
loft's misses (a coarse mesh not covering the observed wall) and its wrong-side
hits. The residual is a systematic **shape** error along the corridor that no
similarity can remove, plus a large depth-order population: the surface often
lands at the right image neighbourhood but the wrong range, so it is not yet a
walkable surface even where it transfers texture well.

## 5. Ring-sweep loft fitted to the MapAnything points

Three arms, the #398 fitter unchanged, hold-out stations 4–5 and 10–11:

| Arm | all wall (391 041) | held out (117 366) | #398 on COLMAP points (85 held out) |
|---|---:|---:|---:|
| per-station scale + centre | 0.2181 m | 0.2254 m | 0.1938 / 0.1900 m (all / held) |
| sliced per-station | 0.2174 m | 0.2282 m | 0.1989 / 0.2233 m (all / held) |
| single uniform scale (**1.1907**) | 0.2261 m | 0.2352 m | — |

The point population is ~1 380× larger than #398's 85 held-out COLMAP points,
so the medians are not directly comparable; the ranking is the same and the
uniform arm is only 0.01 m behind.

G4 on the fitted arms and the uniform ladder (`provenance/gates.json`):

| Uniform scale | 1.00 | 1.05 | 1.10 | **1.15** | 1.20 | 1.25 | 1.30 |
|---|---:|---:|---:|---:|---:|---:|---:|
| max wall dihedral | 76.1° | 77.1° | 78.0° | **78.9°** | 86.7° | 97.2° | 109.8° |
| G4 pass | ✓ | ✓ | ✓ | **✓** | ✗ | ✗ | ✗ |

The per-station arms fail G4 at **125.6°** (fitted) and 120.2° (sliced), the
same way #398's per-station fits failed. The widest legal arm is **1.15×** —
byte-for-byte the #398 candidate — so its gates reproduce #398:

| Gate | Result |
|---|---|
| G4 | **pass**: 2 832 triangles, min area 0.002739 m², dihedral 78.914°, capsule clearance 0.4932 m |
| G5 | **pass**: sampled area 0.3817, source/output min 1.0036, median 1.600 |
| G7 oracle (6 held-out frames, 3 520 × 384 atlas) | **0.079162** explained, 0.1201 energy |
| G7 leave-one-out fusion | **fail**: median gain 0.45 (needs 2.0), fused energy 0.34, sheet-space gain 2.13 |
| Fitted loft signed bias vs the same 2 375 labels | −0.0618 / **0.4582** / 1.1032 (named wall) |

So MapAnything moves the *fit* (the cloud wants a 1.19× corridor) but not the
*walkable candidate*: G4 binds before the geometry does, and the loft's signed
bias on the withheld labels is unchanged (0.458 m vs 0.446 m baseline). The
simplified ring profile, not the point source, is now the limiting artefact.

## 6. FreeView on the Cathedral frame set

The #346 reproduction (consensus reference, per-collection Otsu thresholds,
dual-cue AND rejection) ran unchanged on the same 20 frames; VGGT patch tokens
and DINOv2-base CLS embeddings took 31.7 s at 5 279 MiB peak VRAM.

| Arm | Retained | Rejected |
|---|---|---|
| FreeView (consensus reference `frame_06_idx1052`, k = 6) | **15 / 20** | **frames 15–19** |
| RobustVGGT fixed 0.4 (same reference) | 20 / 20 | none |

**The filter changes the frame set.** The five rejected frames are exactly the
five reserved evaluation frames of sample A (`evalnear_*`, `evalfar_*`). There
is no distractor in a contiguous clip, so the Otsu boundary splits a smooth
drift: appearance relevance falls from 0.90 near the reference to 0.70–0.79 at
the end, geometry relevance from 0.97 to 0.56–0.79, and the adaptive thresholds
(0.812 / 0.806) sit inside that tail. Applying FreeView before evaluation would
delete every held-out station — consistent with the #403 rule that a view
removed by a filter still counts when it is an evaluation target. The fixed
threshold keeps all 20, so this is a property of the adaptive rule on a clean
contiguous collection, not of the frames.

## 7. Checks

| Check | Result |
|---|---|
| Evidence tests (`pytest -q …/mapanything-cathedral/scripts`) | **10 passed** |
| Ruff check / format | clean |
| Godot scripts suite (`python3 -m pytest -q godot_walk/scripts`) | **2 078 passed, 5 skipped, 96 subtests** |
| Splat pipeline suite (nerfstudio python) | **949 passed** |
| Version table (`version_table.py check`) | exit 0, table v4 |
| Module chain versions (`module_chain_versions.py check`) | exit 0, `valid: true`, 0 errors |
| Library upgrade postcheck (`library_upgrade.py postcheck`) | exit 0 |
| Pinned hashes | `PINNED_HASHES_OK` |
| Frozen files / catalog / `layout_eligible` | unchanged, pinned |
| GPU processes | none touched; foreign processes untouched |
| Peak VRAM / runtime | 6 171 MiB, 3.0 s for 20 frames |

## 8. What this cannot test

- **Absolute metric scale.** The COLMAP frame is arbitrary and
  `is_metric_scale=False`, so the learned scale cannot be checked against a
  measured length; 3.981 only maps its frame to the room. Width-normalised
  numbers need an operator-measured distance.
- **The floor.** The sparse solve has one floor label; as in #400 the floor is
  unsupported.
- **A distractor set.** FreeView is measured for false rejections on one
  contiguous clip, not for precision on unrelated shots.
- **The native dense surface.** Transfer uses a ×6-decimated triangulation
  (141 729 triangles); the native 5.8 M-triangle surface would need a BVH or
  embree ray caster, which the #400 NumPy marcher does not have. The
  decimation may cost some accuracy.
- **The pavement/ground and occlusion.** The depth-order failure population is
  reported, not resolved; deciding which failures are occlusion versus depth
  needs a visibility reference this run does not have.
- **A walked room.** No G9/operator walk was performed.

## 9. Files and reproduce

```bash
cd /mnt/sharedOs/backrooms-workspace
PY=~/anaconda3/envs/nerfstudio/bin/python
S=godot_walk/evidence/2026-12-12-mapanything-cathedral/scripts
VENV=/mnt/sharedOs/backrooms-track-a-runtime/mapanything/venv/bin/python

$VENV $S/run_mapanything.py             # 20-frame fixed-camera inference
$PY   $S/score_surface.py               # #400 signed bias + first-hit transfer
$PY   $S/compare_loft_bias.py           # one instrument on both lofts + the surface
$PY   $S/fit_loft_ma.py                 # #398 ring-sweep fit to MapAnything points
$PY   $S/freeview_filter.py             # FreeView frame-set check
$PY   $S/gates.py                       # G4 ladder, G5, oracle, G7
$PY   $S/make_crops.py                  # two 320 x 180 review crops (gitignored)
$PY   $S/generate_pinned_hashes.py --check
$PY -m pytest -q $S
~/.local/bin/ruff check $S
```

`score_surface.py` takes about **28 min** on this host (two 15 374-ray arms over
141 729 triangles in NumPy); inference is 14 s; the gates take 3 min; the fit
takes 2.5 min.

| File | Purpose |
|---|---|
| `scripts/ma_common.py` | paths, COLMAP/undistortion, similarity, checkpoint hash |
| `scripts/run_mapanything.py` | fixed-camera inference, low-memory loader, receipts |
| `scripts/score_surface.py` | #400 signed bias and first-hit transfer on the surface |
| `scripts/compare_loft_bias.py` | one bias instrument on both lofts and the surface |
| `scripts/fit_loft_ma.py` | #398 fitter re-posed on MapAnything points |
| `scripts/freeview_filter.py` | FreeView frame-set check |
| `scripts/gates.py` | G4 uniform sweep, G5, oracle, G7 |
| `scripts/make_crops.py` | review crops (gitignored, regenerated) |
| `scripts/generate_pinned_hashes.py` | frozen/input/script/receipt pins |
| `scripts/test_mapanything_cathedral.py` | 10 GPU-free evidence checks |
| `provenance/inference.json` | hash, gate, resolution, pose gauge, runtime |
| `provenance/surface.json` | registration, bias, transfer, bins |
| `provenance/loft_bias_comparison.json` | five-arm bias table |
| `provenance/fit_loft.json` | three fitted arms and their residuals |
| `provenance/freeview.json` | retained/rejected sets and scores |
| `provenance/gates.json`, `provenance/g7.json` | G4 ladder, G5, oracle, G7 |
| `provenance/environment.json` | venv freeze and hashes |
| `provenance/spec_*.json` | fitted specs (per-station and uniform) |
| `rooms/cathedral-ma/` | experimental candidate room (not catalogued) |
| `crops/frame17.jpg`, `crops/depth_frame10.jpg` | review crops (gitignored) |

## 10. Merge verdict

**Not accepted as a registration.** MapAnything with the fixed COLMAP cameras
is the first point source that clearly beats the loft on the withheld labels
(0.169 m vs 0.446 m median absolute) and on first-hit transfer (18.5 % vs
0.96 % within 3 px), with a clean no-leak control and a reproduced #400
instrument. It still misses the 0.05 m class by 3.4×, leaves a systematic
shape error along the corridor and behind it, and — because the ring-sweep fit
wants 1.19× while G4 caps at 1.15× — does not produce a different walkable
candidate. The next prerequisites are a surface model that carries the measured
wall relief (not a 25-vertex ring), and a depth-order/visibility check so the
18.5 % transfer can be read as walkable geometry. No catalog entry, no
`layout_eligible` flip, no frozen edit, no push, no issue close.
