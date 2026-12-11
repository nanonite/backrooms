# #397 — Fusion follow-up: density-matched atlas (G5) and a real leave-one-out (G7)

Date: 2026-12-11. Attempt 1/20. **Non-commercial research only.**

Status: **experimental candidate; gates measured, not approved.**
`registration_accepted=false`, `scale_calibrated=false`,
`operator_approved=false`. No library room, catalog entry, `layout_eligible`
flag or frozen file was edited. The Antelope-on-loft-v2 arm is dropped. No
push and no issue close.

This run follows #396. It does three things:

1. **G5** sizes each atlas from the measured source density instead of a fixed
   4608 × 512 sheet, and refuses to sample a face the source cannot support.
   The masked faces fall back to the committed #395 swatch and are counted.
2. **G7** fixes #396's leak (the held-out frame was still in the training bake)
   and selects held-out frames whose footprint four other views genuinely see.
   It also measures the instrument ceiling with an oracle arm and the candidate
   mesh's distance to the COLMAP points.
3. **G8** measures larger palettes and dithering; report only.

## Verdict

- **G4 unchanged and passing.** The mesh is #396's Cathedral loft, unchanged:
  2 832 triangles, 76.1° wall dihedral, 0.690 m minimum half width (0.390 m
  above the 0.3 m capsule).
- **G5 passes only under an explicit mask definition, at a real cost.**
  Wall atlas **3 520 × 384 = 132.3 px/m** against a measured source median of
  **132.7 px/m** (0.997×). Floor **1 792 × 384 = 140.1 px/m** against
  **142.6 px/m** (0.982×). Every source-sampled wall face supplies **≥1.001**
  source px per output texel on the worse axis (floor ≥1.002), so no atlas texel
  carries upsampled source. The cost: the source can support that density on
  only **38.6 %** of the wall area (39.2 m² of 101.6 m²); **61.4 %** is masked
  to swatch (below-density 20.0 %, grazing 10.7 %, unseen 30.7 %). Atlas texel
  coverage is 31.7 %.
- **G7 still misses and the miss is now explained.** Six held-out frames meet
  the overlap bar (≥ 8 m² visible, ≥ 90 % of it seen by ≥ 4 other cameras).
  With the leak fixed, the median geometric gain is **0.57×** (bar 2×), with
  fused energy **0.18–0.47** against the 0.8–1.3 band. The oracle arm — the
  held-out frame texturing its own atlas — scores only **0.071 explained /
  0.108 energy**, and the COLMAP points sit **0.42 m (median)** from the mesh in
  plan (≈55 px at 132 px/m). The rendered high-pass comparison is
  geometry-limited; fusion is not the blocker.
- **G8 is reported, not passed.** 16/32/64/256-entry RGB555 explain
  **0.538 / 0.565 / 0.576 / 0.582** on the controlled patch (bar 0.639);
  dithering restores energy (ordered 1.206) but drops explained to 0.375.
  No variant passes the G8 bar.
- **Matched captures changed the room visibly.** 74.5 % of pixels change,
  mean abs RGB 26.7, detail 1.42×, HF correlation 0.57 against the swatch loft
  of the same mesh.

**Merge verdict: not accepted.** G4 passes; G5 passes only in the
no-upsampled-source sense with 61 % of the wall on swatch; G7 misses for a
measured geometry reason; G8 is report-only. The operator has not walked the
room. No catalog entry, no `layout_eligible` flip, no frozen edit.

## 1. Inputs and licence

| Asset | Use | Licence | SHA-256 |
|---|---|---|---|
| `peertube/slot-canyon-cathedral-gorge.mp4` | 1080p frames | **CC BY-SA 4.0** | `c0cf28224e8110e9…` |
| `slot-canyon-loft-v3-unique` swatch sheets | masked-face fallback | already committed | #395 pins |
| Cathedral COLMAP loft + bridge | mesh, poses, source measurement | #396 evidence | #396 pins |
| `polyhaven/red_sandstone_wall_diff_8k.jpg` | G8 controlled patch | CC0 | #394 pins |

Fused sheets, COLMAP databases, full captures and oracle renders stay under
`/mnt/sharedOs/backrooms-track-a-runtime/fusion-followup/`. The repo contains
only scripts, metrics, manifests, hashes and 320 × 180 JPEG crops. No download,
install or pip. VGGT/COLMAP were not re-run; this is a reuse of #396's solved
poses and frames. The Godot capture used `DISPLAY=:1` with 10 163 MiB free.

## 2. G5 — atlas density matched to the source

### 2.1 Measurement

`select_atlas_resolution.py` measures, per wall/floor face of the Cathedral
loft, the best-view projected source density from the 20 #396 COLMAP cameras
(occlusion-tested at 0.5 scale, incidence cosine, 64-view cap). It then scales
the reference atlas so the covered-face **median** output density equals the
measured source median.

| Surface | Reference | Source median | Chosen | Achieved | Ratio |
|---|---:|---:|---:|---:|---:|
| wall | 4 608 × 512 | 132.696 px/m | **3 520 × 384** | 132.342 px/m | **0.997** |
| floor | 2 048 × 448 | 142.605 px/m | **1 792 × 384** | 140.103 px/m | **0.982** |

The wall reference was 173.2 px/m in #396. Its own receipt gives
173.249 / 132.696 = **1.306×**, not the 1.44× quoted in the #396 report; the
1.44 figure does not reproduce from the committed numbers. Either way the old
atlas was denser than the source, and the new one is not.

### 2.2 No-upsample mask

A face is source-sampled only when its best view supplies at least one source
pixel per output texel on the **worse** axis (G5's both-axis rule) and its
incidence cosine is ≥ 0.25. Other faces are not painted from the source at all;
they fall back to the committed #395 swatch. The classification is per face and
recorded by reason.

| Surface | Sampled faces / area | Masked area | below density | grazing | unseen |
|---|---:|---:|---:|---:|---:|
| wall | 828 / **38.6 %** (39.2 m²) | **61.4 %** (62.4 m²) | 20.0 % | 10.7 % | 30.7 % |
| floor | 190 / **37.4 %** (10.2 m²) | **62.6 %** (17.0 m²) | 34.5 % | 0.0 % | 28.1 % |

The masked tail is exactly the far/oblique set: masked wall faces have a source
median of **43.3 px/m** (below-density subset 86.8 px/m) and grazing faces a
cosine median of **0.189**. Sampled wall faces have a source median of
**218.5 px/m**, so they are denser than the atlas, not upsampled.

### 2.3 G5 numbers

| Surface | Source/output worst-axis min | median | Texel-area min | Atlas area-average |
|---|---:|---:|---:|---:|
| wall | **1.001** | 1.642 | 1.254 | 115.3 px/m |
| floor | **1.002** | 1.148 | 1.043 | 159.1 px/m |

`gate_g5.sampled_pass = true`. This is a **masked pass**: it says no
source-sampled texel is upsampled, not that the whole wall is source-detailed.
The atlas area-average (115 px/m) is below the source median because the mask
removes the far/oblique area and the UV warp wastes some texels.

### 2.4 The trade-off, exposed

The sweep in `provenance/atlas_resolution.json` shows the choice is a dial:

| Target px/m | Wall sheet | Sampled wall area | Masked below-density faces |
|---:|---:|---:|---:|
| 64 | 1 696 × 160 | 55.5 % | 91 |
| 80 | 2 112 × 224 | 52.1 % | 204 |
| 100 | 2 656 × 288 | 47.2 % | 350 |
| 115 | 3 040 × 320 | 43.4 % | 436 |
| **132.696 (chosen)** | **3 520 × 384** | **38.6 %** | **543** |
| 150 | 3 968 × 416 | 33.5 % | 652 |
| 175 | 4 640 × 512 | 28.0 % | 786 |

A denser atlas buys near-wall detail and pays with more swatch; a coarser one
keeps more source area and blurs the near wall. The chosen row matches the
source median, which is the literal reading of the issue. If the operator
prefers coverage over near-wall sharpness, 100–115 px/m keeps ~45 % of the
wall at ≥1 source px/texel.

## 3. G7 — leave-one-view-out with genuine overlap

### 3.1 Frame selection

A held-out frame is eligible when its visible wall footprint is at least 8 m²
and at least 90 % of that area is seen by ≥ 4 other cameras. The full table is
in `provenance/leave_one_out_overlap_g7.json`.

| Frame | Visible area | Covered by ≥4 others | Median other views | Eligible |
|---|---:|---:|---:|---|
| 00–06 | 29.4–50.1 m² | 52.8–87.1 % | 6–9 | no |
| **07** | 25.66 m² | **90.9 %** | 9 | **yes** |
| **08** | 21.48 m² | **96.9 %** | 9 | **yes** |
| **09** | 16.81 m² | **97.6 %** | 10 | **yes** |
| **10** | 14.11 m² | **97.7 %** | 11 | **yes** |
| **11** | 12.59 m² | **93.7 %** | 11 | **yes** |
| **12** | 10.26 m² | **91.2 %** | 12 | **yes** |
| 13–17 | 1.8–7.9 m² | 62–96 % | 8–11 | no (area) |
| 18 | 0.76 m² | 100 % | 17 | no (#396 used it) |
| 19 | 0.00 m² | — | 0 | no |

#396 used frames 03/08/13/18; 03 is only 77.7 % covered by four others and 18
sees 0.76 m² in total. This run uses 07–12.

### 3.2 What changed in the fusion

- the held-out frame is **excluded** from the training bake (the #396 code
  passed `exclude=None` on a list containing it);
- the view weight is
  `(source px/m / 100)² × (0.2 + gradient / 80) × (0.25 + cos²) × sharpness`;
  the sharpness factor is the Laplacian-variance ratio to the set median,
  clipped to [0.5, 2.0] (`frame_07` 1.29, `frame_12` 2.0, `frame_09` 0.71);
- faces are density-masked as in G5.

### 3.3 Results

Frame-space: the same mesh is rendered from the held-out bridged pose and its
high-pass content is compared with the frame on the rendered mask (eroded 3
px). A second mask keeps only pixels whose texture came from a genuine source
texel in both arms.

| Held-out | Fused explained | Single explained | Gain | Fused energy | Joint-valid gain | Oracle explained |
|---|---:|---:|---:|---:|---:|---:|
| 07 | 2.0e-6 | 0.0 | undefined | 0.311 | 21.0 | 0.091 |
| 08 | 2.1e-5 | 7.0e-6 | 3.00 | 0.295 | 0.74 | 0.086 |
| 09 | 6.0e-6 | 0.0 | undefined | 0.403 | 6.5 | 0.077 |
| 10 | 4.0e-6 | 7.0e-6 | 0.57 | 0.469 | 0.0 | 0.065 |
| 11 | 3.0e-6 | 6.0e-6 | 0.50 | 0.434 | 4.8 | 0.062 |
| 12 | 3.0e-6 | 0.0 | undefined | 0.180 | 1.33 | 0.036 |
| **median** | **4.0e-6** | **7.0e-6** | **0.57** | **0.434** | **3.07** | **0.071** |

- **Gain: 0.57× median over the three frames with a defined gain** (07, 09 and
  12 are undefined because the single arm explains exactly zero). The gate
  wants 2× on every frame.
- **Energy: 0.18–0.47, outside 0.8–1.3 on every frame.** The fused render is
  smoother than the frame.
- The 1 M-pixel masks give a null explained fraction of order **1/N ≈ 1e-6**;
  both arms sit at or within ~20× of that floor, while the oracle sits at
  0.07 (≈17 700× the fused arm). The gains are ratios of noise.
- Sheet-space (fused sheet vs the held-out frame's own warp of the atlas):
  median gain 1.61 but explained 1e-4–7e-4, also at the floor.

### 3.4 Why: the instrument ceiling is the mesh

Two controls settle it.

**Oracle.** Texture the atlas with the held-out frame **itself**, render from
the held-out pose, and score against that same frame. This is the best any
fusion arm can do on this mesh. At the chosen 3 520 × 384 atlas it explains
**0.071**, energy 0.108. The same oracle at higher densities:

| Oracle atlas | Explained | Energy |
|---|---:|---:|
| 3 520 × 384 | 0.086 | 0.130 |
| 4 608 × 512 | 0.149 | 0.182 |
| 5 632 × 608 | 0.197 | 0.221 |
| 7 040 × 768 | 0.271 | 0.274 |

Even at 2× source density the exact frame only explains 27 %. The loss is
geometric, not a sheet-resolution limit.

**Mesh vs COLMAP points.** The 8 550 COLMAP points (0.548 px solver
reprojection error) were compared with the candidate mesh after the #396
similarity:

| Measure | Median | p25 | p75 | p95 |
|---|---:|---:|---:|---:|
| Point → mesh surface | **0.399 m** | 0.179 | 0.856 | 2.107 |
| Point → wall surface in plan | **0.417 m** | 0.184 | 0.819 | 1.787 |
| Camera height above mesh floor | **2.459 m** | — | — | — |

At 132.7 px/m a 0.42 m plan error is **55 px** (p75 109 px). The #386 high-pass
splits at sigma 1.0 px, so two views put the same wall point tens of pixels
apart; their high-pass content cannot correlate no matter what the texture
holds. The bridge camera median height is 2.46 m against the declared 1.6 m
anchor (0.86 m offset), and the pinhole bridge ignores COLMAP's
`SIMPLE_RADIAL k1=0.0118` (bridge reprojection median 1.36 px, p95 6.84 px).

**Conclusion:** G7 cannot be measured on this candidate. The gate is not
failing because fusion is bad; it is failing because the candidate geometry is
a smooth measured loft, not a reconstruction of the wall. A geometry-accurate
mesh (dense COLMAP/VGGT surface or photogrammetry mesh) is the prerequisite,
and that is a separate milestone.

## 4. G8 — palette size and dithering (report only)

Controlled 12-view patch, #394/#396 fusion, #386 metrics.

| Variant | Explained | Energy | PSNR | SSIM | Shift |
|---|---:|---:|---:|---:|---:|
| no palette (fused) | 0.723 | 0.633 | 39.25 | 0.955 | 0.000 |
| RGB555 16 | 0.538 | 0.844 | 36.41 | 0.918 | 2.233 |
| RGB555 32 | 0.565 | 0.819 | 36.82 | 0.919 | 2.082 |
| RGB555 64 | 0.576 | 0.795 | 36.92 | 0.920 | 2.043 |
| **RGB555 256** | **0.582** | 0.789 | 37.00 | 0.921 | 2.005 |
| Floyd–Steinberg 16 | 0.321 | 1.559 | 34.38 | 0.874 | 3.032 |
| Bayer 4×4 16 | 0.375 | 1.206 | 35.00 | 0.884 | 2.870 |

- A larger palette recovers **+0.044 explained** from 16 to 256 entries, but
  none reach the 0.639 bar.
- Dithering restores the energy band (ordered 1.206) at the cost of half the
  explained fraction: it trades real detail for noise-shaped quantisation.
- Field crop (640 × 384): 16-entry shift 5.19/255 on the wall, 4.39 on the
  floor. 256-entry shift is slightly lower on the patch but still above the
  3.50–3.62 display-presnap reference.
- **G8 still fails; report only.**

## 5. G4 and G6 unchanged

- **G4:** #396 geometry receipt, unchanged mesh. 2 832 triangles, wall dihedral
  76.1°, minimum half width 0.690 m, no inverted or opposite-normal pairs.
- **G6:** the controlled 12-view fusion is the same code path; #396 measured
  **0.7233 explained (pass) / 0.6334 energy (fail)**. This run did not change
  it, and the G8 table above re-measures the same fused patch.

## 6. Matched captures

Same mesh, same eight spec poses plus the #395 walk capture, two arms:

```bash
# swatch
CATHEDRAL_SPEC=.../geometry_spec_unique_colmap.json DISPLAY=:1 godot4 --path godot_walk \
  --script res://evidence/2026-12-10-unique-uv-layout/fixture/v3_capture.gd -- \
  --scene=res://evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/room.tscn \
  --spec=.../geometry_spec_unique_colmap.json \
  --out=/mnt/sharedOs/backrooms-track-a-runtime/fusion-followup/derived/captures/cathedral_swatch

# density-matched (texture root holds the masked sheets as wall/floor names)
CATHEDRAL_SPEC=... CATHEDRAL_TEXTURE_ROOT=/mnt/.../rooms/cathedral_matched/textures/ \
DISPLAY=:1 godot4 ... --out=/mnt/.../derived/captures/cathedral_matched
```

| Arm | Mean abs RGB | Changed px | Detail ratio | HF corr vs swatch | Mean lum |
|---|---:|---:|---:|---:|---:|
| density-matched | **26.66** | **74.5 %** | **1.415** | **0.569** | 88.21 |

The matched room is visibly brighter and patchier: the swatch patches are the
61 % masked area, and the source texels are the 39 % the 1080p frames support.
The 320 × 180 crops are `crops/capture_*`.

## 7. Hashes

| Artifact | SHA-256 |
|---|---|
| wall atlas 3 520 × 384 | `3c26a10427ccc826e03e02e463c25de25c6aad57578b946de84f259ff340e3cb` |
| floor atlas 1 792 × 384 | `c21a02cc2adb8b912ab56adea84e8cadd415d1405a3faebce974378fe7ea4dbd` |
| frozen files | unchanged; table in `provenance/pinned_hashes.json` |
| candidate room | unchanged; pinned in the same table |

`generate_pinned_hashes.py --check` re-hashes the four frozen files, the #396
candidate room, #396 inputs, this run's scripts/receipts, the two runtime
sheets and the crops.

## 8. Reproduce

```bash
cd /mnt/sharedOs/backrooms-workspace
PY=/home/goya/anaconda3/envs/nerfstudio/bin/python
S=godot_walk/evidence/2026-12-11-fusion-followup/scripts

$PY $S/select_atlas_resolution.py        # G5 measurement + size + sweep
$PY $S/project_fuse_density_matched.py   # masks + fusion + sheets
$PY $S/geometry_vs_points.py             # mesh vs COLMAP points
$PY $S/leave_one_out_overlap_g7.py       # G7 overlap run + oracle
$PY $S/oracle_ceiling_ladder.py          # oracle vs atlas density
$PY $S/palette_g8_followup.py            # G8 report
# captures: see §6, then
$PY $S/compare_captures.py
$PY $S/generate_pinned_hashes.py --check
python3 -m pytest -q $S
```

## 9. Checks

| Check | Result |
|---|---|
| Evidence tests (`pytest -q …/fusion-followup/scripts`) | **13 passed** |
| Godot scripts suite (`pytest -q godot_walk/scripts`) | **2 071 passed, 5 skipped, 96 subtests** |
| Splat pipeline suite (nerfstudio) | **949 passed** |
| Version table (`version_table.py check`) | exit 0, no failures, table v4 |
| Module chain versions | exit 0, `valid: true`, 0 errors |
| Library upgrade postcheck | exit 0, 2 748 seals, 0 problems |
| Ruff check / format | clean |
| G4 | pass (unchanged) |
| G5 | **pass with mask** (wall 1.001, floor 1.002; 38.6 %/37.4 % sampled) |
| G6 | explained pass, energy fail (unchanged 0.723/0.633) |
| G7 | **fail**, median 0.57×, energy 0.18–0.47; oracle ceiling 0.071 |
| G8 | **fail/report only** (best 0.582 explained, 0.789 energy) |
| Render guard | pass, 10 163 MiB free before capture |

## 10. What this cannot test

- **G7 on this mesh.** The 0.42 m plan error and the 0.071 oracle ceiling mean
  the rendered high-pass test cannot resolve texture quality. A geometry-
  accurate mesh is required; the fusion code and the source detail are not the
  limiting factor.
- **G2/G3 registration.** The COLMAP solve is tight (0.548 px), but the bridge
  drops radial distortion and the 1.6 m anchor is not realised (2.46 m median).
  Both are inherited from #396 and reported, not fixed.
- **G9 / operator walk.** No `gt8k` truth and no walk; captures are descriptive.
- **Palette on a walked room.** G8 is measured on the controlled patch and a
  640 × 384 field crop only.
- **The floor and top of the wall.** 62.6 % of the floor and 61.4 % of the wall
  are masked to swatch; a level camera sees more wall than the atlas carries.
- **Metric scale.** Still the declared 1.6 m VGGT anchor (A/B spread 13.2 %),
  not a measurement.
- **The Antelope-on-loft-v2 arm.** Dropped by the issue: the 720p clip moves
  3.1 m while loft-v2 is 20 m, a 6.5:1 content stretch, so it cannot be a
  matched-source test. It is not rerun and no Antelope number appears here.

## 11. Files

| File | Purpose |
|---|---|
| `scripts/fusion_match.py` | density choice, no-upsample bake, weights, G5 receipt |
| `scripts/select_atlas_resolution.py` | per-surface size + coverage sweep |
| `scripts/project_fuse_density_matched.py` | masked wall/floor bake + receipt |
| `scripts/geometry_vs_points.py` | mesh vs 8 550 COLMAP points, bridge error |
| `scripts/leave_one_out_overlap_g7.py` | overlap selection, G7, oracle arm |
| `scripts/oracle_ceiling_ladder.py` | oracle explained vs atlas density |
| `scripts/palette_g8_followup.py` | palette sizes + dithering |
| `scripts/compare_captures.py` | swatch vs matched capture metrics + crops |
| `scripts/generate_pinned_hashes.py` | frozen/candidate/input/evidence/sheet pins |
| `provenance/atlas_resolution.json` | measured densities, chosen sizes, sweep |
| `provenance/projection_density_matched.json` | G5 gate, mask reasons, sheet hashes |
| `provenance/geometry_vs_points.json` | mesh/point distances, bridge error, anchor |
| `provenance/leave_one_out_overlap_g7.json` | overlap table, G7 records, oracle |
| `provenance/oracle_ceiling_ladder.json` | oracle density ladder |
| `provenance/palette_followup.json` | G8 variants and field shifts |
| `provenance/capture_comparison.json` | matched-capture metrics |
| `provenance/pinned_hashes.json` | all pins |
| `crops/*.jpg` | 320 × 180 review crops |

## 12. Merge verdict

**Not accepted.** G4 passes; G5 passes only in the strict no-upsampled-source
sense, at the price of 61 % of the wall on swatch; G7 misses and the miss is
traced to a 0.42 m mesh-to-point plan error (oracle ceiling 0.071); G8 is
report-only. The operator has not walked the room. No catalog entry, no
`layout_eligible` flip, no frozen edit, no push, no issue close.
