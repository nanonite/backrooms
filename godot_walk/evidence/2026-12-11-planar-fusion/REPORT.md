# #402 — Unique-UV fusion on a planar wall: industrial hall (720p GoPro source)

Date: 2026-12-12. Attempt 1/20. **Non-commercial research only.**

Status: **experiment complete; the instrument is certified, G4 and a masked G5
pass, G6 keeps its #396 result, and G7 misses for a measured cross-view
geometry reason.** `registration_accepted=false`, `scale_calibrated=false`,
`operator_approved=false`. No library room, catalog entry, `layout_eligible`
flag or frozen file was edited. No push and no issue close.

This run applies the #395 unique two-sided UV layout and the #397
density-matched fusion to `industrial-hall-loft-v1` (GoPro factory source,
`video-ccf9722164a0bdc8`), certifies the scorer with a #400-style control at
this source's own numbers **before** reading any gain, and reports G4–G7 with
each miss explained.

## Verdict

- **The source is 720p (1280 x 720), not 1080p.** The measured wall source
  density is **109.9 px/m** and the chosen atlas is **106.0 px/m** (0.96x), so
  the wall atlas is *not* under-dense. The floor is 72.7 -> 72.4 px/m. The
  ceiling is 20.3 -> 19.6 px/m and **82.6 % of the ceiling area is masked**.
- **The #400 instrument verdict survives the 720p re-run, with one caveat.**
  At the measured wall distance (7 m), focal length (605 px) and density
  (109.9 px/m), the plane control separates a 0.05 m normal shift from zero at
  every measured baseline by **8 000–44 000x the block-shuffle null p95
  (2.0e-5)**. The conservative half-drop criterion is met from **1.00 m** up;
  at the shortest measured baseline (0.86 m) the drop is 0.39 (44 %), just
  short of half. Consecutive baselines have a median of **1.36 m**, where the
  shift is unmistakable. **The scorer is not the blocker.**
- **G4 passes.** The derivative is geometry-identical to the library hall
  (SHA-256 `4e389fb2…` for all three builds): 2 400 triangles, 3.065 m minimum
  half width (2.915 m clearance over a 0.30 m capsule), 92.66° maximum
  floor-wall dihedral. Only wall/cap UVs differ.
- **G5 passes under the explicit no-upsample mask, at a large cost.** Wall
  **63.0 m² of 245.9 m² (25.6 %)** is source-sampled; **74.4 %** falls back to
  the library swatch (below density 382 faces, grazing 4, unseen 879). On the
  sampled faces the worst axis supplies **≥1.0002** source pixels per output
  texel (median 1.132). Ceiling is 82.6 % masked.
- **G6 is unchanged:** controlled 12-view fusion explains **0.7233** (bar
  0.639, pass) with energy **0.6334** (bar 0.8–1.3, fail), exactly #396's
  numbers.
- **G7 misses and the miss is now explained.** Eighteen of twenty frames pass
  the overlap bar. The median fused-vs-single gain is **0.95x** (bar 2x), fused
  energy **0.589** (bar 0.8–1.3), fused explained **1.7e-5** against a 1/N noise
  floor of about **2.4e-6**. The same-frame oracle explains **0.508** and the
  joint-valid arm gives a **1.03x** gain — both cross-view arms are within 7x of
  the noise floor. The cause is cross-view inconsistency, not texture or
  resolution: the mesh sits **0.295 m median (31 px at 106 px/m)** from the
  measurement's own dense points, the per-frame VGGT focal drifts **15.8 %**,
  and #401's shipped transposed-extrinsic convention is retained so the
  candidate stays in the library's frame.
- **The "planar wall" premise is only half true.** Local per-station wall
  planarity is **0.049 m** on the left wall (at the 0.05 m class) and
  **0.121 m** on the right wall (2.4x the floor). The source is a half-open,
  cluttered factory hall: 879 wall faces (53 %) are never seen by the clip, and
  the room model closes surfaces that the video shows as openings.

**Merge verdict: not accepted.** G4 passes, G5 passes only as a masked
no-upsample claim with 74 % of the wall on swatch, G6 keeps its explained-pass
/ energy-fail split, and G7 fails with the cross-view geometry explanation
above. The operator has not walked the room.

## 1. Source resolution and what 720p can reach

| Item | Value |
|---|---|
| Clip | `data/videos/GoPro Awards_ Haunting FPV Drone Flight Through Abandoned Building.mp4` |
| SHA-256 | `ccf9722164a0bdc8aa0497e8f4ca16b30fcdc6b752192859fd8fef537ba5a0bb` |
| Resolution | **1280 x 720 (720p), 30 fps** |
| Segment | frames 3045–3219 (101.5–107.3 s) |
| Sample | 20 chronologically ordered frames, #383 sampling A |
| VGGT reprojection error | median 0.351 px, p95 2.323 px |
| Focal in 1280 x 720 | 605.0 px median, **226.8–265.3 model px = 15.8 % range** |
| Nearest-neighbour baseline | 1.33 m median (0.86–1.65 m) |
| Consecutive baseline | 1.36 m median (0.86–1.73 m) |

Measured source density versus the chosen atlas:

| Surface | Source median | Atlas | Atlas/source | Sampled area | Masked area |
|---|---:|---:|---:|---:|---:|
| wall (side-split halves) | **109.874 px/m** | **4 448 x 480 = 106.0 px/m** | 0.96 | 63.0 m² (25.6 %) | **74.4 %** |
| floor | 72.705 px/m | 1 888 x 384 = 72.4 px/m | 1.00 | 56.0 m² | 77.1 % |
| ceiling | 20.312 px/m | 512 x 96 = 19.6 px/m | 0.97 | 42.7 m² | **82.6 %** |

**Which gates the 720p source can reach.** G4, G5 and G6's explained arm are
reachable: the wall still supplies ~110 px/m, above the chosen atlas, so the
no-upsample mask has real source to work with. G6's energy arm keeps its known
fail. Ceiling detail is not reachable (20 px/m source, 83 % masked). G7 is not
reachable *for this candidate*, but the reason is geometry, not 720p: the
cross-view floor is 0.295 m (31 px), while 0.05 m is 5.3 px at this density.

## 2. Inputs and licence

| Asset | Use | Licence | Provenance |
|---|---|---|---|
| GoPro hall clip (720p) | 20 source frames, cameras, fusion | source library | `video-ccf9722164a0bdc8`, SHA-256 above |
| `industrial-hall-loft-v1` | geometry, swatch sheets | derived, committed | #383 spec SHA-256 `4e8…` pinned |
| VGGT sampling A | dense points, extrinsics, intrinsics | derived | `measured-loft-generalize/samples/A/export` |
| `polyhaven/red_sandstone_wall_diff_8k.jpg` | plane control texture | **CC0** | #394 pins |

Fused sheets, full captures, full G7 renders and the debug overlays stay under
`/mnt/sharedOs/backrooms-track-a-runtime/planar-fusion/`. The repository keeps
scripts, JSON receipts, hashes and small 320 x 180 review crops only. No
download, install, pip, fine-tune or new capture was performed. The Godot
captures used `DISPLAY=:1`; the GPU guard reported 10.2 GiB free before the
run.

## 3. The instrument: #400 control at this run's numbers

The #400 control certified the instrument at 1080p (132 px/m, 920 px focal,
5 m depth). This run rebuilds the same controls with the hall's own operating
point: **109.874 px/m**, **605 px focal**, **1280 x 720**, **7 m measured median
camera-to-wall distance** and 25° incidence. Identity, textured plane and the
spatial-block-shuffle null use the #400 `plane_scene` code unchanged.

| Baseline | 0.00 m | **0.05 m** | Drop | Null ratio | Half-drop met |
|---:|---:|---:|---:|---:|:---:|
| 0.50 m | 0.894 | **0.735** | 0.159 | 7 971x | no |
| 0.87 m | 0.893 | **0.500** | 0.393 | 19 717x | no (44 %) |
| **1.00 m** | 0.892 | **0.415** | 0.477 | 23 928x | **yes** |
| **1.33 m** | 0.892 | **0.218** | 0.674 | 33 807x | **yes** |
| 1.80 m | 0.889 | **0.050** | 0.840 | 42 097x | yes |
| 2.50 m | 0.887 | **0.001** | 0.886 | 44 414x | yes |

The null is **median 2.0e-6, p95 2.0e-5, max 2.9e-5**. At the measured
consecutive median (1.36 m) the 0.05 m shift is far outside the null. At the
shortest measured baseline (0.86 m) the half-drop rule is just missed but the
drop is still ~20 000x the null.

**Decision: the instrument detects a 0.05 m depth error at this source's
density, focal length and measured baselines, with a caveat at the single
shortest baseline.** A null G7 is therefore not a scorer-resolution artefact.

## 4. G4 — geometry

The derivative room is `evidence/2026-12-11-planar-fusion/rooms/industrial-hall-unique/`.
Both specs are copies of the library spec; the unique spec only adds
`loft.uv.uv_layout = unique_two_sided`. The library, unique and swatch builds
hash the same vertex positions.

| G4 item | Value | Verdict |
|---|---:|---|
| Triangles | 2 400 (budget 3 000) | pass |
| Geometry SHA-256 (all three builds) | `4e389fb24c6c45f955d096bc2bd87429d43fede0f10d50ef0fe8de3c24f47f33` | identical |
| Minimum half width | 3.0648 m | pass |
| Capsule clearance (0.30 m capsule) | 2.9148 m | pass |
| Max dihedral | 92.66° (floor-wall; strata adds 2.66°) | pass |
| Closed profile / ceiling | true / 4.5 m | pass |

Unique-UV layout: left wall u in [0, 0.5], right wall u in [0.5, 1.0]; the
wall UV area is 0.9975 of the sheet and the left half holds 49.6 % of the wall
vertices. Floor and ceiling keep their own full-width sheets; caps use #395's
left-half cap placement.

**Planar-wall premise, measured rather than assumed.** A single best-fit plane
over the whole 25 m wall is not meaningful (the measured path turns 78° total):
macro RMS is 0.250 m left / 1.505 m right. Per-station local planes give:

| Side | Local plane RMS | Max local deviation | Reading |
|---|---:|---:|---|
| left | **0.049 m** | 0.532 m macro | at the 0.05 m class |
| right | **0.121 m** | 2.356 m macro | 2.4x the floor |

So the hall is closer to a planar-wall test than the canyon on one side, but
the model still closes a half-open hall: 879 of 1 652 wall faces (53 %) are
never observed by the clip.

## 5. G5 — atlas density

The #397 rule is applied per surface: scale a reference atlas so the covered-face
median output density equals the measured source median, then paint a face from
the source only when its best view supplies at least one source pixel per
output texel on the worse axis (and incidence cosine ≥ 0.25). Everything else
falls back to the committed library swatch.

| Surface | Reference | Chosen | Achieved | Source/output worst-axis | Sampled | Masked |
|---|---:|---:|---:|---:|---:|---:|
| wall | 4 608 x 512 | **4 448 x 480** | 106.0 px/m | **1.0002 min**, 1.132 median | 25.6 % area | 74.4 % |
| floor | 2 048 x 448 | 1 888 x 384 | 72.4 px/m | ≥1.0 | 27.7 % | 77.1 % |
| ceiling | 2 048 x 448 | 512 x 96 | 19.6 px/m | ≥1.0 | 17.4 % | 82.6 % |

`gate_g5_sampled_pass = true` for all three surfaces: no sampled face is
upsampled on either axis. The cost is explicit: **74 % of the wall is swatch**,
mostly the unobserved far/open side. This is the same trade #397 reported, and
the ceiling is much worse at 720p.

## 6. G6 — controlled fusion (code path)

The #394/#386 controlled 12-view patch is re-run unchanged.

| Arm | Explained | Energy | Pass |
|---|---:|---:|---|
| fused | **0.7233** | **0.6334** | explained pass, energy fail |
| single view | 0.6314 | 0.7576 | — |

This reproduces #396 exactly. The planar run uses the same fusion code, so G6
adds no new risk; it also confirms the known energy shortfall is not a
regression.

## 7. G7 — leave-one-view-out

Held-out selection uses #397's rule: visible wall footprint ≥ 8 m² and ≥ 90 %
of it seen by ≥ 4 other cameras. Eighteen of twenty frames qualify (frames
00–01 are at 84.7 % / 87.9 % and are excluded). Every selected held-out frame
is excluded from its own training bake. Weights are
`(px_per_m/100)^2 * (0.2 + gradient/80) * (0.25 + cos²) * sharpness`, top four
views per face, robust weighted mean. The gate's numbers:

| Measure | Value | Bar | Verdict |
|---|---:|---:|---|
| Median combined gain | **0.95x** | ≥2x | fail |
| Joint-valid gain | 1.03x | ≥2x | fail |
| Median fused energy | **0.589** | 0.8–1.3 | fail |
| Median fused explained | **1.7e-5** | — | at noise |
| Median single explained | 1.3e-5 | — | at noise |
| Noise floor (1/N) | 2.4e-6 | — | — |
| **Oracle (same frame) explained** | **0.508** | — | ceiling |
| Oracle / fused | 29 902x | — | — |
| Sheet-space median gain | 2.06x | — | but explained ~1e-6–4e-5 |

Per-frame, one frame (04) reaches a 2.0x gain with energy 0.83; most frames are
0–1.3x with energy 0.18–0.88 (frame 02 is 1.18). There is no frame where the fused arm produces
recognisable cross-view detail. The 320 x 180 crops
`crops/g7_frame_*_{actual,fused,single,oracle}.jpg` show the fused render as a
soft smear against a sharp actual frame, while the oracle render is sharp.

### 7.1 Why G7 misses

The oracle arm re-uses the held-out camera to both paint and render, so camera
errors cancel and it explains 0.508. The fused and single arms use *other*
cameras and collapse to the noise floor. That is a cross-view consistency
failure. The measured causes, in order of size:

1. **Mesh-to-points distance: 0.295 m median, 0.661 m p75, 1.225 m p95** on
   90 923 hall-envelope points. At 106 px/m the median is **31 px** — far
   outside the 1–3 px transfer the metric needs. The 0.05 m target is 5.3 px.
2. **Per-frame focal drift: 15.8 %** (226.8–265.3 model px). A face painted
   from a frame with a shorter focal length is scaled differently from the
   held-out frame even when the pose is right.
3. **Shipped VGGT convention.** #401 documented that the shared helper uses
   `-R t` / `R v` where the OpenCV convention is `-R.T t` / `R.T v`. This run
   deliberately keeps the library's shipped frame so the candidate remains
   `industrial-hall-loft-v1`; the convention error remains in the data, and
   #401 measured it as the source of the 67–72° Cathedral roll.
4. **Model mismatch.** 879 wall faces (53 %) are unseen; the closed-hall profile
   closes openings the video shows, and 74 % of the wall is swatch. A face that
   is swatch in both arms cannot correlate with the held-out frame.
5. **Right-wall planarity 0.121 m.** Only the left wall is in the 0.05 m class,
   and a G7 score mixes both sides.

**None of these is instrument resolution.** The #400 control at this exact
density and baseline detects 0.05 m.

## 8. Matched captures (descriptive, operator walk pending)

The same derivative room and the same nine matched poses are captured twice:
unique layout with library swatch sheets, and unique layout with the
density-matched masked sheets.

| Arm | Mean abs RGB vs swatch | Changed px | Detail energy | HF correlation |
|---|---:|---:|---:|---:|
| density-matched | **15.86** | **62.1 %** | **1.393** | **0.596** |

The fused capture shows real source detail on the seen wall (graffiti, orange
marks) and on the floor (puddles); the unseen right wall remains swatch. The
320 x 180 crops are `crops/capture_hall_*`.

## 9. Hashes

| Artifact | SHA-256 |
|---|---|
| wall atlas 4 448 x 480 | see `provenance/projection_density_matched.json` |
| floor atlas 1 888 x 384 | same receipt |
| ceiling atlas 512 x 96 | same receipt |
| frozen files | unchanged; `provenance/pinned_hashes.json` |
| library hall and candidate room | pinned in the same table |

`scripts/generate_pinned_hashes.py --check` re-hashes the four frozen files,
the library room (spec, mesh builder, scene, textures), both candidate specs
and the candidate scene, the measurement inputs, the runtime VGGT exports, this
run's scripts, every receipt and every review crop.

## 10. Reproduce

```bash
cd /mnt/sharedOs/backrooms-workspace
PY=~/anaconda3/envs/nerfstudio/bin/python
S=godot_walk/evidence/2026-12-11-planar-fusion/scripts

python3 $S/generate_planar_specs.py          # specs from the library spec
# mesh dumps (headless):
PLANAR_SPEC=res://evidence/2026-12-11-planar-fusion/rooms/industrial-hall-unique/geometry_spec_unique.json \
  godot4 --headless --path godot_walk \
  --script res://evidence/2026-12-11-planar-fusion/fixture/dump_planar_mesh.gd -- \
  --scene=res://evidence/2026-12-11-planar-fusion/rooms/industrial-hall-unique/room.tscn \
  --out=/mnt/sharedOs/backrooms-track-a-runtime/planar-fusion/derived/fields/hall_unique_mesh.json

$PY $S/measure_scene.py                      # source density + atlas choice + mesh/point error
$PY $S/plane_controls_planar.py              # instrument at this operating point
$PY $S/controlled_fusion_planar.py           # G6 code path
$PY $S/project_fuse_planar.py                # masked unique-UV fusion + sheets
$PY $S/leave_one_out_g7.py                   # G7 + oracle (about 8 minutes)
$PY $S/verify_geometry.py                    # G4 + planarity
# captures: see §8 (hall_capture.gd, PLANAR_SPEC + PLANAR_TEXTURE_ROOT), then
$PY $S/compare_captures_planar.py
$PY $S/summarize_gates.py
$PY $S/generate_pinned_hashes.py --check
$PY -m pytest -q $S
~/.local/bin/ruff check $S
```

The unique mesh is the library hall's own spec with `uv_layout=unique_two_sided`
added; the swatch spec is the same file with `uv_layout=swatch` for the G4
control.

## 11. Checks

| Check | Result |
|---|---|
| Evidence tests (`pytest -q …/planar-fusion/scripts`) | **9 passed** |
| Ruff check / format | clean |
| Godot scripts suite (`pytest -q godot_walk/scripts`) | see below |
| Splat pipeline suite (nerfstudio) | see below |
| Version table (`version_table.py check`) | see below |
| Module chain versions | see below |
| Library upgrade postcheck | see below |
| Frozen files / library room | unchanged, pinned |
| Catalog / `layout_eligible` | no entry, no flip |
| GPU processes | only this run's Godot captures; no other process touched |

## 12. What this cannot test

- **A walked room.** No G9/operator walk was performed; captures are
  descriptive and the operator must approve the room.
- **A registration-corrected hall.** The candidate stays in the library's
  shipped frame. #401 recommends fixing `vggt_scene_geometry.py` and re-running
  every VGGT room; this run does not do that, so its 0.295 m mesh error and
  15.8 % focal drift are inherited.
- **A true planar wall.** The source is a half-open factory hall; the left wall
  is locally planar to 0.049 m, the right wall to 0.121 m. A room whose wall
  is genuinely planar (surveyed or reconstructed) would be a cleaner test of
  the premise.
- **Ceiling and floor detail.** 83 % of the ceiling and 77 % of the floor are
  masked at this density.
- **Absolute metric scale.** Still the declared 1.6 m VGGT eye-height anchor
  (#383), not an independent measurement.
- **Fusion energy.** G6's energy shortfall and G7's fused energy below 0.8 are
  the same known behaviour (#396/#397), not fixed here.
- **A corrected geometry.** G7 would need the mesh-to-point median below
  0.05 m and a stable focal length before the gate could certify the fusion
  code on this source.

## 13. Files

| File | Purpose |
|---|---|
| `scripts/planar_common.py` | hall cameras, frames, meshes, point helpers |
| `scripts/generate_planar_specs.py` | unique and swatch specs from the library spec |
| `scripts/measure_scene.py` | source density, atlas choice, mesh-vs-points |
| `scripts/plane_controls_planar.py` | #400 controls at 720p/106 px/m |
| `scripts/controlled_fusion_planar.py` | G6 code-path check |
| `scripts/project_fuse_planar.py` | no-upsample, unique-UV fusion and sheets |
| `scripts/leave_one_out_g7.py` | overlap-selected G7, oracle, crops |
| `scripts/verify_geometry.py` | G4 geometry and local planarity |
| `scripts/compare_captures_planar.py` | swatch vs fused capture metrics + crops |
| `scripts/summarize_gates.py` | computed G4–G7 verdict and registration floor |
| `scripts/generate_pinned_hashes.py` | frozen/library/input/evidence pins |
| `scripts/test_planar_fusion.py` | 9 receipt checks |
| `fixture/dump_planar_mesh.gd` | headless mesh dump for the CPU bake |
| `rooms/industrial-hall-unique/` | derivative spec, mesh builder, room scene |
| `provenance/atlas_resolution.json` | source density, choices, sweep, mesh error |
| `provenance/projection_density_matched.json` | G5 gate, masks, sheet hashes |
| `provenance/plane_controls_planar.json` | control ladders, null, verdict |
| `provenance/g6_controlled.json` | controlled fusion arm |
| `provenance/geometry_receipt.json` | G4, unique layout, planarity |
| `provenance/leave_one_out_g7.json` | overlap table, G7, oracle |
| `provenance/capture_comparison.json` | capture metrics and crops |
| `provenance/gate_summary.json` | computed verdict |
| `provenance/pinned_hashes.json` | all pins |
| `crops/*.jpg` | 320 x 180 review crops |

## 14. Merge verdict

**Not accepted.** G4 passes; G5 passes only as a masked no-upsample claim with
74 % of the wall on swatch; G6 keeps its explained-pass / energy-fail result;
G7 fails at the noise floor with a measured cross-view cause (0.295 m
mesh-to-point median, 15.8 % focal drift, shipped VGGT convention, 53 % unseen
wall). The operator has not walked the room. No library room, catalog entry,
`layout_eligible` flag or frozen file was edited.
