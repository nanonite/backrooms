# #394 — Capture-to-texture fallback on the local 1080p slot-canyon clip

Date: 2026-12-10. Attempt 1/20. **Non-commercial research only.**

Status: **experimental fallback complete; gates measured, not approved.**
`registration_accepted=false`, `scale_calibrated=false`,
`operator_approved=false`. No library room, catalog entry, `layout_eligible`
flag or frozen file was edited. No push and no issue close. The fused sheets,
frames and render captures are derivatives of a **CC BY-SA 4.0** clip and stay
under `/mnt/sharedOs/backrooms-track-a-runtime/resolution-ladder/derived/capture-fallback/`;
only metrics, manifests, hashes, scripts and 320 × 180 crops are committed.

Inputs read first: #392 (`docs/research/issue-392-capture-to-texture-plan.md`,
§3–§10, especially §10.3 and G4–G7, §8), #391
(`docs/research/issue-391-texture-resolution.md`), #386
(`godot_walk/evidence/2026-12-10-resolution-ladder/REPORT.md`) and #385
(`godot_walk/evidence/2026-12-09-canyon-fix-v2/REPORT.md`).

## Verdict

**The bridge and projection run end-to-end on the installed COLMAP 3.10 and a
4 s window of the local 1080p clip; the field gates do not pass, and the report
says exactly why.** The controlled fusion arm recovers 72.3 % of the truth's
high-frequency detail (above the 0.639 bar) but drops below the 0.8 energy
band because averaging views removes JPEG/aliasing noise. The field arm cannot
score G7 at all: the clip is **Cathedral Gorge**, while the loft mesh is derived
from the **Antelope Canyon** source (`video-22909eb734e4d8e2`). A cross-canyon
transplant has no point-to-point correspondence, so held-out-frame correlation
is zero by construction, not because the fusion code is wrong.

Three measured findings that matter for the #392 plan:

1. **The base loft UV cannot hold unique two-sided texture.** `loft_mesh.gd`
   maps both walls onto the same `u` (`u = arc / 21.1795 m`) because the sheet
   was authored as a repeatable swatch. Projecting left and right walls into
   that atlas fuses two different surfaces into one texel. This candidate adds a
   **side split** (left wall in the first 2304 px, right wall in the second) and
   a 4608 × 512 sheet, preserving 108.8 px/m per wall. The split is a
   candidate-only UV change; geometry is byte-identical.
2. **A level 1080p perspective camera covers only about half of the 4.4 m wall.**
   At 1.6 m eye height and a 60.8° vertical field of view, the top of the wall is
   outside the frame. Wall-sheet coverage is **50.4 %**; the rest falls back to
   the already-committed #385 sheet, which is recorded, not hidden.
3. **G5's strict per-face minimum fails on the loft's own UV stretch, not on
   source density.** The wall's *median* source density is **1.53 source px per
   output texel** (G5 pass), but the minimum is **0.118** because the UV v
   mapping is uniform in height across the overhang/waist slivers, where output
   density reaches **695 px/m**. The gate as written is a minimum over all
   faces.

## 1. Assets and licence

| Asset | Use | Licence | SHA-256 |
|---|---|---|---|
| `peertube/slot-canyon-cathedral-gorge.mp4` | 4 s SfM window | **CC BY-SA 4.0** | `c0cf28224e8110e9…` |
| `polyhaven/red_sandstone_wall_diff_8k.jpg` | G6 controlled patch | CC0 | `61cc5760edd7c6a1…` |
| `slot-canyon-loft-v2/textures/wall_section_sheet.png` | base sheet + hole fallback | already committed | `0eecf139385f29f1…` |
| `slot-canyon-loft-v2/textures/floor_sheet.png` | base sheet + hole fallback | already committed | `d96c883da2f0b582…` |

No download, install or pip. CPU for SfM and fusion; GPU only for the final
renders on `DISPLAY=:1` after the #346 free-VRAM check. The clip itself is not
committed anywhere.

## 2. Stage B — the perspective-only arm

The window is **44.0–48.0 s**, fixed before solving from probe frames that show
a textured narrow section; it was not chosen after seeing SfM quality. Frames
are extracted at **6 fps → 24 frames**, 1920 × 1080.

COLMAP 3.10-dev (CPU, `SiftExtraction.use_gpu=0`,
`SiftMatching.use_gpu=0`), one shared `SIMPLE_RADIAL` camera:

| Quantity | Measured |
|---|---:|
| Images registered (largest model) | **24 / 24** |
| Sparse points | **14 144** |
| Mean track length | **6.06** |
| Mean reprojection error | **0.752 px** |
| Focal length | **921.504 px** |
| Radial distortion `k1` | **1.64 × 10⁻⁴** |

This is a strong solve: every frame in the window registered, tracks are long
and the residual is sub-pixel. Frame hashes and the exact COLMAP commands are in
`provenance/sfm.json`.

## 3. Stage B2 — the declared bridge (not a metric registration)

The clip is a **different canyon** from the loft's source panorama. There is no
correspondence between SfM points and loft triangles, so the bridge is a
declared trajectory alignment:

* horizontal **scale is forced** to `loft path length / solved path length =
  1.48921 m per SfM unit`; the free least-squares fit would be `1.25756`;
* **yaw and translation** are fitted at that scale (2-D Umeyama), mapping each
  camera to the loft station at the same normalised arc fraction;
* every camera centre is placed at the plan's **declared 1.6 m eye height**
  (#392 §2.1); SfM vertical drift is discarded, not claimed as measurement;
* SfM pitch/roll is kept, but yaw is aligned to the local loft path tangent.
  This is a **declared convention**, not a measured camera orientation.

| Bridge quantity | Value |
|---|---:|
| Trajectory RMS residual | **2.527 m** |
| Residual / path length | **12.52 %** |
| Raw heading error before yaw alignment: median / max | **23.0° / 120.5°** |
| Combined uncertainty (max of bridge, #376 0.13) | **0.13** |

`scale_calibrated=false`. The 0.13 is the #376 metric uncertainty inherited from
the loft measurement, not a property of this clip; the bridge residual is the
honest error.

## 4. Stage C/D — mesh, UV and projection

Mesh dumped from the committed room through
`fixture/dump_loft_mesh.gd`: **2 882 triangles** (472 floor, 1 180 lower wall,
1 180 upper wall, 50 cap). The candidate changes only UVs; every triangle
position is **byte-identical** to `slot-canyon-loft-v2` (G4).

Projection implementation (`scripts/project_fuse.py`, CPU, ~35 s):

* per-face source px/m = `f · cos θ / distance`, with a `cos θ ≥ 0.12` cut;
* per-triangle visibility from a 960 × 540 depth buffer per camera, 0.35 m
  tolerance;
* up to 4 views per face, weighted by `(source px/m / 100)² · (0.2 +
  gradient/80)`;
* per-texel robust fusion: median across views, reject > 42 RGB from the median,
  weighted mean of the rest;
* 2× supersampled bake (9216 × 1024 wall) then area-downsample to 4608 × 512;
  floor 4096 × 896 → 2048 × 448;
* per-frame median-luminance gain clipped to 0.75–1.35;
* uncovered texels fall back to the committed #385 sheet, because a level
  perspective camera cannot see the wall top (see §5).

| Surface | Coverage | Hole fallback | Hits / covered texel |
|---|---:|---|---:|
| wall (both sides) | **50.41 %** | committed #385 sheet | **3.38** |
| floor | **57.89 %** | committed #385 sheet | **3.63** |

### G5 — texel sufficiency

| Surface | Median source px/texel | Conservative (min over faces) | p95 | Gate |
|---|---:|---:|---:|---|
| wall | **1.525** | **0.118** | 3.024 | **fail** |
| floor | **1.041** | **0.276** | 1.484 | **fail** |

The wall's source px/m median is **162.2**, against a 106.2 px/m output median:
the clip genuinely supplies more than one pixel per texel. The failure comes
from the minimum: far/oblique faces at **10–13.5 source px/m**, and covered
faces whose UV is compressed at the waist slivers (output density up to
**288 px/m** among covered faces; **695 px/m** if the uncovered slivers are
counted). With the plan's "minimum over faces" reading, G5 is **no-go**; with a
median reading it passes. Both numbers are in `provenance/projection.json`.

## 5. Why coverage is only half the wall

At 1.6 m eye height and 60.8° vertical FOV, the frame reaches only about 2.6 m
up a 4.4 m wall at 1.7 m lateral distance. The upper wall is **not filmed** in
this 4 s window, so no sampling scheme can texture it. The candidate fills those
texels from the committed #385 sheet and records the fraction; it does not
invent rock detail. This is a capture-geometry failure, not a fusion failure,
and it is the same conclusion the #392 plan reaches for a level perspective arm.

## 6. G6 — controlled 12-view fusion

`scripts/controlled_fusion.py` takes the full CC0 8K still, downsamples the
whole still to the declared 512² / 4.8 m truth exactly as #386 does, then makes
12 views at **480 px (100 px/m)** with deterministic sub-pixel shifts, a
±10 % exposure ladder and JPEG q85. Fusion estimates shifts by phase
correlation (no truth used), upsamples with Lanczos, normalises exposure and
averages.

| Arm | HF explained | Energy ratio | PSNR | SSIM |
|---|---:|---:|---:|---:|
| single 480 view | 0.631 | 0.758 | 38.28 dB | 0.939 |
| **12-view fusion** | **0.723** | **0.633** | 39.25 dB | 0.955 |
| required band | **≥ 0.639** | **0.8–1.3** | — | — |

**Explained passes; energy fails.** The fused image is sharper in
*correlation* terms but has less total high-frequency energy because averaging
removes independent JPEG/aliasing noise. The energy band was written to stop an
arm winning by adding contrast; on this arm it rejects a denoising fusion. Note
that #386's own 480-rung reference sits at **0.777**, already below the 0.8 floor.
Shift-estimation RMS is **0.083 view px**. G6 is recorded as **fail** under the
literal gate, with the explained pass reported.

## 7. G7 — leave-one-view-out field arm

`scripts/leave_one_out.py` holds out four frames (`f_006`, `f_012`, `f_018`,
`f_023`), rebuilds the wall sheet twice from the other 23 frames — once with the
per-face **best view only** (Waechter-style) and once with the **top-4 robust
mean** — renders the loft wall mesh from the held-out frame's bridged pose and
compares high-pass content on the rendered mask.

| Held-out | Mesh-visible frame fraction | Fused explained | Single-view explained | Gain |
|---|---:|---:|---:|---:|
| `f_006` | 80.6 % | 0.000000 | 0.000000 | 0.00× |
| `f_012` | 80.4 % | 0.000006 | 0.000000 | 0.00× |
| `f_018` | 54.3 % | 0.000000 | 0.000003 | 0.00× |
| `f_023` | 0 % | — | — | — |

**G7 fail (0.00× vs the required 2×).** The result is not a measurement of the
fusion code: the rendered texture is a Cathedral Gorge projection on an
Antelope Canyon mesh, and the held-out frame shows a much narrower slot. The
single-frame references from #386 were 0.160/0.170 (slot canyon 720/480). This
fallback **cannot test G7**; that is a stated limitation, not a hidden result.

The fused and single-view arms do differ in energy ratio (fused 1.25/0.29/0.41
vs single 1.83/0.35/0.53), which is the expected denoising signature, but
neither correlates with the cross-canyon frame.

## 8. G8 — palettes

`scripts/palette.py` applies a deterministic 16-entry **RGB555** k-means
palette to each fused sheet. The sheet stays a full RGB PNG; only the colours
are quantised.

| Surface | Mean abs RGB shift | Explained vs fused |
|---|---:|---:|
| wall | **4.886 / 255** | — |
| floor | **4.388 / 255** | — |

On the controlled G6 patch the palette arm reaches **explained 0.550, energy
0.836**; the 256-entry RGB555 control reaches **0.569**. Both are far below the
0.639 bar, so **G8 fails**: 16 RGB555 entries are too coarse for this noisy rock
sheet, and 256 entries recover only 0.019 explained. The wall shift (4.89) is
above #387's measured display presnap cost (3.50–3.62), as expected for a
16-entry per-surface palette.

## 9. Matched captures through the PSX compositor

Two candidate rooms were materialised from `slot-canyon-loft-v2` (geometry,
collision, AO bake and matched poses copied; side-split UV + fused sheets). They
are **not committed** because their sheets are CC BY-SA derivatives. Exact
commands:

```bash
DISPLAY=:1 godot4 --path godot_walk \
  --script res://evidence/2026-12-10-capture-to-texture-fallback/fixture/capture_run.gd -- \
  --scene=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/room.tscn \
  --spec=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/geometry_spec.json \
  --out=res://evidence/2026-12-10-capture-to-texture-fallback/captures/loft-v2
```

```bash
# pixel-v1 (#387)
DISPLAY=:1 godot4 --path godot_walk \
  --script res://evidence/2026-12-10-capture-to-texture-fallback/fixture/capture_run.gd -- \
  --scene=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-pixel-v1/room.tscn \
  --spec=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-pixel-v1/geometry_spec.json \
  --out=res://evidence/2026-12-10-capture-to-texture-fallback/captures/pixel-v1

# fusion-v1
DISPLAY=:1 godot4 --path godot_walk \
  --script res://evidence/2026-12-10-capture-to-texture-fallback/fixture/capture_run.gd -- \
  --scene=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-capture-fusion-v1/room.tscn \
  --spec=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-capture-fusion-v1/geometry_spec.json \
  --out=res://evidence/2026-12-10-capture-to-texture-fallback/captures/fusion-v1

# fusion-palette-v1
DISPLAY=:1 godot4 --path godot_walk \
  --script res://evidence/2026-12-10-capture-to-texture-fallback/fixture/capture_run.gd -- \
  --scene=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-capture-fusion-palette-v1/room.tscn \
  --spec=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-capture-fusion-palette-v1/geometry_spec.json \
  --out=res://evidence/2026-12-10-capture-to-texture-fallback/captures/fusion-palette-v1
```

The two fusion room directories are materialised by
`scripts/build_candidate_rooms.py` because their sheets are CC BY-SA
derivatives; the script copies them from the runtime directory and `--clean`
removes them. The #346 guard reported **9.20 GB free VRAM** (floor 8 GiB) and no
model allocation. Nine fixed poses per room, `pixel_size 3`,
`color_levels 24`.

| Arm | Mean abs RGB diff vs loft-v2 | Changed px | Frame detail ratio | HF corr vs loft-v2 | Mean lum |
|---|---:|---:|---:|---:|---:|
| `loft-v2` | 0.000 | 0.00 % | 1.000 | 1.000 | 56.84 |
| `pixel-v1` (#387) | 1.565 | 29.22 % | 1.025 | 0.902 | 57.00 |
| `fusion-v1` | **19.446** | **65.34 %** | **1.407** | **0.647** | 63.53 |
| `fusion-palette-v1` | 20.497 | 86.58 % | 1.551 | 0.579 | 63.17 |

The fusion arm changes most of the frame: it is a visibly different room, not a
drop-in improvement. Its frame detail energy is 1.41× the base because the clip
adds real high-frequency rock and because the projected sheet has seams. The
palette arm is slightly flatter in correlation as expected.

**G9 is not measured.** G9 is defined against a `gt8k` field-truth arm; there is
no ground truth for this clip on this mesh, so the frame correlations above are
descriptive and must not be read as a G9 pass. A walk is still the operator's
decision.

Small committed crops: `crops/fusion-v1_*.jpg` and `crops/loft-v2_*.jpg`
(320 × 180, four poses). Full captures stay in
`…/derived/capture-fallback/captures/<arm>/`.

## 10. What this cannot test — candidly

* **The stitch.** There is no panorama and no stitching stage. #390's pole
  seams, doubled wall edges and exposure drift are untouched.
* **The spherical solver.** The installed PyCOLMAP 0.6.1 has no panorama module
  and COLMAP 3.10 has no `mesh_texturer`; this run deliberately uses one
  perspective camera. The spherical arm and the 4.2.1 authorization stay
  unstarted.
* **The translated-panorama capture protocol.** No 12–16 station 2:1 capture
  exists; this is 24 sequential perspective frames from one handheld 4 s walk.
* **Metric registration.** The bridge is a declared cross-canyon trajectory
  fit with 12.5 % shape residual and a 1.6 m eye-height declaration. It is not a
  measurement of the filmed corridor.
* **G7 as a fusion test.** The mesh and the clip are different canyons, so the
  held-out-frame correlation is zero by construction. G7 needs the same capture
  and mesh (a 360 take or a mesh built from this clip).
* **G9.** No `gt8k` field truth; frame correlation is descriptive only.
* **Seam levelling.** The implementation has no MRF view selection and no
  per-vertex seam correction. The render shows block seams; the plan's proposed
  seam-energy proxy was not measured. This is a known missing stage.
* **The top half of the wall.** A level perspective camera does not film it;
  the candidate falls back to the committed #385 sheet for 49.6 % of wall texels.
* **Palette statistics on a real fused sheet.** G8 was measured on the
  controlled patch only; the field palette is rendered but not gate-scored.
* **Appearance.** Contact crops are not operator approval.

## 11. Hashes

| Artifact | SHA-256 |
|---|---|
| clip | `c0cf28224e8110e947e55109a1a52ce3e1ca900715bac234db3deba41f0f6961` |
| base wall sheet | `0eecf139385f29f1c4a5691d4dc63d0bcf443f026e626a23b5d6b1bca6942acb` |
| base floor sheet | `d96c883da2f0b582c6ac3204c36d035e19614a9a1ec423c689517e531c99f6b8` |
| fused wall 4608×512 | `e86a484dd9dfdaded34ba6a2aed128685fddabc86a0ec7309e0395e61df374d7` |
| fused floor 2048×448 | `8adf17c9093f5645e4efcba17783f8750f43d859169c9daac0a588a4f4322f60` |
| palette wall | `f1c2058852f72d1dc07a71f3e223783c41b70ef250c4b01f99e1ae699600a79a` |
| palette floor | `c711eaec1335a520f82c309bab5ae4f20732e29f8ad795d5dc37bb75a7dcfef2` |
| candidate `spec` (fusion) | `a4d51a01a5bef4c48389d46905d8f947601d7ef19e667c247f0a93e7c5f197b5` |
| candidate `loft_mesh.gd` | `043122d77c8a4fee0de3d85402f177a3804a40de588d8df1e0bc13bd93a0cb68` |
| frozen files | unchanged; table in `provenance/pinned_hashes.json` |

The candidate-room files and their hashes are in
`provenance/candidate_rooms.json`; they were removed after rendering so the
working tree has no CC BY-SA-derived room directory.

## 12. Reproduce

```bash
cd /mnt/sharedOs/backrooms-workspace
PY=/home/goya/anaconda3/envs/nerfstudio/bin/python
S=godot_walk/evidence/2026-12-10-capture-to-texture-fallback/scripts

$PY $S/run_sfm.py
$PY $S/bridge_poses.py
$PY $S/project_fuse.py
$PY $S/controlled_fusion.py
$PY $S/leave_one_out.py
$PY $S/palette.py
$PY $S/build_candidate_rooms.py
$PY $S/render_captures.py --force
$PY $S/capture_comparison.py
$PY $S/geometry_receipt.py
$PY $S/build_candidate_rooms.py --clean
$PY $S/generate_pinned_hashes.py

python3 -m pytest -q $S
python3 -m pytest -q godot_walk/scripts
$PY -m pytest -q scripts/splat_pipeline/tests
python3 godot_walk/scripts/version_table.py check
python3 godot_walk/scripts/module_chain_versions.py check
python3 godot_walk/scripts/library_upgrade.py postcheck
ruff check $S && ruff format --check $S
```

## 13. Checks

| Check | Command | Result |
|---|---|---|
| Evidence tests | `python -m pytest -q …/capture-to-texture-fallback/scripts` | **12 passed** |
| Godot scripts suite | `python3 -m pytest -q godot_walk/scripts` | **2 071 passed, 5 skipped, 96 subtests** |
| Splat pipeline suite | `nerfstudio python -m pytest -q scripts/splat_pipeline/tests` | **964 passed** |
| Version table | `version_table.py check` | exit 0, 44 entries |
| Module chain versions | `module_chain_versions.py check` | exit 0, `valid: true` |
| Library upgrade postcheck | `library_upgrade.py postcheck` | exit 0, 2 748 seals, 0 problems |
| Ruff | `ruff check` / `ruff format --check` | clean |
| SfM | COLMAP 3.10 CPU, 24/24 images | 0.752 px reprojection |
| Render guard | #346 free-VRAM floor | **9.20 GB free**, pass |

## 14. Files

| File | Purpose |
|---|---|
| `provenance/sfm.json` | window, frame hashes, COLMAP commands and solve |
| `provenance/bridge.json` | declared anchor, similarity, residual, per-camera poses |
| `provenance/projection.json` | coverage, per-face G5 density, sheet hashes, UV split |
| `provenance/controlled_fusion.json` | G6 12-view fusion and single-view arm |
| `provenance/leave_one_out.json` | G7 held-out records |
| `provenance/palette.json` | G8 palettes and 256-entry control |
| `provenance/geometry.json` | G4 unchanged-geometry receipt |
| `provenance/candidate_rooms.json` | runtime room hashes (not committed) |
| `provenance/render_runs.json` | guard, exact Godot commands, capture hashes |
| `provenance/capture_comparison.json` | frame metrics vs loft-v2 and pixel-v1 |
| `provenance/pinned_hashes.json` | clip, sheets, scripts and frozen-file hashes |
| `scripts/*.py` | the whole CPU pipeline and tests |
| `fixture/*.gd` | mesh dump and matched-capture harness |
| `crops/*.jpg` | 320×180 crops (CC BY-SA derivative, committed crop only) |
