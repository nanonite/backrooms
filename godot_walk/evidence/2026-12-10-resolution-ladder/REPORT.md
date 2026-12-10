# #386 — Resolution ladder: how much texture is recovered vs invented

Date: 2026-12-10. Attempt 1/20. **Non-commercial research only.**

Status: **complete as research; nothing registered, calibrated, admitted to the
catalog, pushed or closed.** `registration_accepted=false`,
`scale_calibrated=false` and `operator_approved=false` everywhere. No library
room, catalog entry, `layout_eligible` flag or frozen file was edited. Seven NEW
candidate room directories carry the ladder arms; the #385 room they derive from
is byte-unchanged (wall sheet SHA-256 still `0eecf139…`).

Inputs read first: #387
([`2026-12-09-pixel-art-detail/REPORT.md`](../2026-12-09-pixel-art-detail/REPORT.md)),
#385 ([`2026-12-09-canyon-fix-v2/REPORT.md`](../2026-12-09-canyon-fix-v2/REPORT.md)),
#383 ([`2026-12-09-measured-loft-generalize/REPORT.md`](../2026-12-09-measured-loft-generalize/REPORT.md)),
#382 ([`2026-12-09-panorama-depth-research/REPORT.md`](../2026-12-09-panorama-depth-research/REPORT.md))
and #384 ([`2026-12-09-moge-panorama-depth/REPORT.md`](../2026-12-09-moge-panorama-depth/REPORT.md)).

## Verdict

**A 720p source is not the limit by itself; the current pipeline's *crop and UV
stretch* is.** At full-frame coverage a 720p camera supplies about 150 px/m over
a 4.8 m wall, which is already above the 108.8 px/m wall sheet. The #385 wall
crop supplies **42.5 px/m** (0.39 source pixels per output texel, a 2.56x
shortfall); the #383 hall wall supplies **20.4 / 14.2 px/m** (0.25 / 0.14 px per
texel, 4x / 7x short) because it is a 64x64 crop of a generated 512x256 Hunyuan
panorama.

On a controlled 8K→204 px ladder with exact ground truth, Lanczos loses almost
all real high-frequency detail at the pipeline's effective 204 px rung:

| Rung over 4.8 m | Source px/m | Lanczos PSNR | SSIM | HF energy explained by truth | Invented |
|---|---:|---:|---:|---:|---:|
| 2160 | 450 | 48.41 dB | 0.9938 | **99.0 %** | 1.0 % |
| 1080 | 225 | 44.83 dB | 0.9865 | **96.8 %** | 3.2 % |
| 720 | 150 | 41.77 dB | 0.9727 | **87.7 %** | 12.3 % |
| 480 | 100 | 38.32 dB | 0.9399 | **63.9 %** | 36.1 % |
| **204 (pipeline)** | **42.5** | **33.21 dB** | **0.8101** | **10.5 %** | **89.5 %** |

(Sandstone, `red_sandstone_wall`; concrete is worse at the same rung. Full tables
below.) So there is **no classical recovery** at the pipeline's effective
resolution: Lanczos/bicubic only interpolate the 10 % that survived. The #387
procedural layer at that rung raises the high-frequency energy from 0.12x to
0.62x of ground truth, but only **1.9 %** of it correlates with the truth — it
is almost entirely invented grain, not recovered detail.

What genuinely helps, in order:

1. **Wider/cleaner source crops** (or a higher-resolution capture at the same
   crop). 1080p at the same crop is 1.5x the effective density; 2160p is 3x and
   nearly closes the canyon wall gap (127.5 px/m vs 108.8 output).
2. **The hall's panorama stage is the real bottleneck there.** The 512x256
   generated panorama cannot supply 64 px per 3.14 m wall cell at the sheet's
   81.6 px/m; it is 4x short horizontally and 7x vertically. This corroborates
   #382 and #384: the panorama is generated pixels, not a measurement, and its
   resolution is the wall/floor/ceiling ceiling for industrial-hall-loft-v1.
3. **Procedural detail only for the PSX look**, not for fidelity. The #387 arm
   makes the frame *busier* (detail energy 1.02x ground truth) while its
   correlation with the truth falls from 0.915 (Lanczos 720) to 0.838
   (Lanczos+pixel 720), and at 204 from 0.792 to 0.739.

The PSX compositor does hide much of the loss at walking distance: at the 204
rung 52.7 % of pixels change and the mean RGB difference is 3.19/255, yet the
frame's 3x3-Laplacian detail energy is still 0.976x the 8K arm. That is exactly
the operator's concern: the room can look acceptable while the sheet holds
almost no real rock detail.

## 1. Assets and authorization

No download was made. The run used only the four assets already authorized in
the #386 comment and the existing repository frames/panoramas.

| Asset | Use | Licence | SHA-256 |
|---|---|---|---|
| `polyhaven/red_sandstone_wall_diff_8k.jpg` | ladder A, sandstone ceiling | CC0 | `61cc5760edd7c6a1…` |
| `polyhaven/concrete_layers_diff_8k.jpg` | ladder A, concrete ceiling | CC0 | `d46e1c4212d95ae3…` |
| `peertube/slot-canyon-cathedral-gorge.mp4` | ladder B, 1080p sandstone | CC BY-SA 4.0 | `c0cf28224e8110e9…` |
| `peertube/beelitz-hospital-drone.mp4` | ladder B, 1080p concrete | CC BY 4.0 | `3f62c877d92c20b7…` |
| `peertube/PROVENANCE.json` | page URLs and licences | — | `c7d218a532972cd2…` |

The CC0 stills are **texture scans**, not photographs of a room. Ladder A
therefore declares that the 512 px sheet covers a 4.8 m square and derives
px/m from that declaration; it is a texture ceiling, not a measured wall
extent. The 1080p clips are real camera footage and are used only for ladder B.
Their frames and crops stay in
`/mnt/sharedOs/backrooms-track-a-runtime/resolution-ladder/derived/video/` and
are **not committed**; only metrics are. The CC0 contact sheets and the Godot
contact sheets are committed.

## 2. Ladder A — controlled 8K degradation

`run_ladder.py`:

* decodes the 8K still and makes a 512x512 ground truth over the declared 4.8 m
  patch (106.7 px/m);
* downscales the same patch to 2160, 1080, 720, 480 and the
  pipeline-equivalent rung (204 px for sandstone, 98 px for concrete), encodes
  each rung as JPEG quality 85 and decodes it again to include delivery
  compression;
* upsamples each rung to 512 with `nearest`, `bicubic`, `lanczos`,
  `lanczos_sharp` (fixed unsharp mask) and `procedural` (the #387 layer over
  Lanczos, seed 386001/386002);
* measures PSNR, SSIM, high-frequency energy ratio, high-pass correlation and
  the explained/invented split.

The **pipeline-equivalent** rung is the measured #385/#383 unique source
density projected onto the 4.8 m patch: canyon wall `42.49 × 4.8 = 204 px`, hall
wall `min(20.4, 14.2) × 4.8 ≈ 68 px` (the rung table uses 98 px for the
horizontal axis; the audit below reports the worse axis honestly).

### Sandstone (`red_sandstone_wall`)

| Rung | px/m | scale to 512 | Arm | PSNR | SSIM | HF energy | HF corr | Explained | Invented |
|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| 2160 | 450 | 0.237 | nearest | 35.73 | 0.9026 | 1.978 | 0.781 | 0.610 | 0.390 |
| 2160 | 450 | 0.237 | bicubic | 47.69 | 0.9928 | 0.845 | 0.992 | 0.984 | 0.016 |
| 2160 | 450 | 0.237 | lanczos | **48.41** | **0.9938** | 1.002 | 0.995 | 0.990 | 0.010 |
| 2160 | 450 | 0.237 | lanczos_sharp | 37.23 | 0.9504 | 2.568 | 0.986 | 0.973 | 0.027 |
| 2160 | 450 | 0.237 | procedural | 32.14 | 0.8805 | 1.482 | 0.812 | 0.659 | 0.341 |
| 1080 | 225 | 0.474 | nearest | 38.05 | 0.9434 | 1.510 | 0.854 | 0.730 | 0.270 |
| 1080 | 225 | 0.474 | bicubic | 44.71 | 0.9861 | 0.856 | 0.982 | 0.964 | 0.036 |
| 1080 | 225 | 0.474 | lanczos | **44.83** | **0.9865** | 1.018 | 0.984 | 0.968 | 0.032 |
| 1080 | 225 | 0.474 | lanczos_sharp | 36.58 | 0.9402 | 2.616 | 0.975 | 0.950 | 0.050 |
| 1080 | 225 | 0.474 | procedural | 32.02 | 0.8750 | 1.496 | 0.805 | 0.648 | 0.352 |
| 720 | 150 | 0.711 | nearest | 37.94 | 0.9429 | 1.169 | 0.845 | 0.714 | 0.286 |
| 720 | 150 | 0.711 | bicubic | **41.86** | **0.9731** | 0.827 | 0.936 | 0.876 | 0.124 |
| 720 | 150 | 0.711 | lanczos | 41.77 | 0.9727 | 0.981 | 0.937 | 0.877 | 0.123 |
| 720 | 150 | 0.711 | lanczos_sharp | 35.87 | 0.9267 | 2.502 | 0.927 | 0.860 | 0.140 |
| 720 | 150 | 0.711 | procedural | 31.78 | 0.8628 | 1.461 | 0.761 | 0.579 | 0.421 |
| 480 | 100 | 1.067 | nearest | 36.05 | 0.9090 | 0.869 | 0.680 | 0.462 | 0.538 |
| 480 | 100 | 1.067 | bicubic | 38.32 | 0.9397 | 0.673 | 0.793 | 0.629 | 0.371 |
| 480 | 100 | 1.067 | lanczos | **38.32** | **0.9399** | 0.777 | 0.799 | 0.639 | 0.361 |
| 480 | 100 | 1.067 | lanczos_sharp | 35.06 | 0.9028 | 1.879 | 0.792 | 0.627 | 0.373 |
| 480 | 100 | 1.067 | procedural | 31.30 | 0.8332 | 1.260 | 0.621 | 0.386 | 0.614 |
| **204** | **42.5** | **2.510** | nearest | 32.22 | 0.7720 | 0.472 | 0.166 | 0.027 | 0.973 |
| **204** | **42.5** | **2.510** | bicubic | 33.19 | 0.8080 | 0.112 | 0.312 | 0.098 | 0.902 |
| **204** | **42.5** | **2.510** | lanczos | **33.21** | **0.8101** | 0.121 | 0.324 | **0.105** | **0.895** |
| **204** | **42.5** | **2.510** | lanczos_sharp | 33.11 | 0.8098 | 0.174 | 0.320 | 0.103 | 0.897 |
| **204** | **42.5** | **2.510** | procedural | 29.64 | 0.7097 | 0.624 | 0.137 | **0.019** | **0.981** |

### Concrete (`concrete_layers`)

| Rung | px/m | scale | Arm | PSNR | SSIM | HF energy | HF corr | Explained | Invented |
|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| 2160 | 450 | 0.237 | lanczos | 49.81 | 0.9944 | 1.017 | 0.992 | 0.985 | 0.015 |
| 1080 | 225 | 0.474 | lanczos | 47.02 | 0.9892 | 1.063 | 0.975 | 0.950 | 0.050 |
| 720 | 150 | 0.711 | lanczos | 42.78 | 0.9692 | 1.008 | 0.884 | 0.782 | 0.218 |
| 480 | 100 | 1.067 | lanczos | 39.02 | 0.9238 | 0.629 | 0.653 | 0.426 | 0.574 |
| **98** | **20.4** | **5.225** | lanczos | 33.94 | 0.7549 | 0.010 | 0.022 | **0.000** | **1.000** |
| **98** | **20.4** | **5.225** | procedural | 32.08 | 0.6920 | 0.252 | 0.009 | **0.000** | **1.000** |

The full five-arm concrete table is in `provenance/ladder_metrics.json`; the
same ordering holds (Lanczos beats nearest on PSNR/SSIM at every rung, bicubic
is within 0.3 dB of Lanczos, sharpening buys HF energy but costs 1-3 dB and does
not improve correlation).

### What the arms actually do

* **Nearest** is a control, not a candidate: at 2160 it leaves 2x the HF energy
  but only 61 % explained (block edges).
* **Bicubic and Lanczos** are effectively tied on PSNR (within 0.3 dB) and on
  explained fraction; Lanczos is the better default only because it does not
  add its own ringing. Neither recovers missing structure.
* **Sharpening** is a trap: it rises HF energy by 2.5x, lowers PSNR by 5-11 dB
  and does not raise the explained fraction.
* **Procedural (#387)** is the only arm that can put high-frequency energy back
  at the 204/98 rungs, but the measured correlation says nearly all of it is
  invented. On the hall wall at the panorama rung the truth has essentially no
  HF energy left (0.010 ratio for Lanczos because the 512x256 panorama crop is
  already smoother than the 512 sheet).

## 3. Ladder B — real 1080p footage

`video_ladder.py` takes a 1080p frame as truth, degrades the full frame to 720
and 480, crops the same field, and recovers to 1024. Frame choice is
deterministic: four fixed timestamps per clip, highest centre-crop Laplacian
variance wins.

| Clip | Rung | Same-field crop | Scale | Lanczos PSNR | SSIM | HF energy | Explained |
|---|---:|---:|---:|---:|---:|---:|---:|
| slot canyon (CC BY-SA) | 720 | 683 | 1.50 | 27.65 | 0.8141 | 0.844 | **0.160** |
| slot canyon | 480 | 455 | 2.25 | 28.40 | 0.8168 | 0.436 | **0.170** |
| beelitz (CC BY) | 720 | 683 | 1.50 | 24.86 | 0.6442 | 0.405 | **0.085** |
| beelitz | 480 | 455 | 2.25 | 24.72 | 0.5895 | 0.121 | **0.047** |

Only 5-17 % of the recovered high-frequency energy is explained by the 1080p
truth, far below the synthetic ladder's 64-97 % at comparable ratios. The real
frames carry codec noise, camera softness and motion blur that the synthetic
ladder does not model, so **the synthetic ladder is an optimistic upper bound**.
The 720 and 480 rungs are nearly tied in PSNR on the slot canyon because the
1080p truth is itself compressed; this is a warning against reading PSNR alone.
No video frame is committed (CC BY-SA/BY derivatives stay in the runtime dir).

## 4. Pipeline density audit — where the loss really happens

`audit_pipeline_density.py` reads the committed swatch manifests and physical
spans. `px/texel` is unique source pixels per output texel; repeat/tiling is
excluded because a repeat adds no information.

| Surface | Sheet | Span (m) | Unique source crop | Output px/m | Source px/m | Source px/texel | Shortfall | Eq. height for 4.8 m |
|---|---|---|---:|---:|---:|---:|---:|---:|
| canyon wall | 2304x512 | 21.18x4.80 | 100x160 | 108.8 / 106.7 | 42.5 / 66.7 | **0.39 / 0.62** | 2.56 / 1.60 | **204 px** |
| canyon floor | 2048x448 | 20.18x5.00 | 270x180 | 101.5 / 89.6 | 107.1 / 36.0 | 1.06 / **0.40** | 0.95 / 2.49 | 173 px |
| hall wall | 2048x448 | 25.09x4.50 | 64x64 | 81.6 / 99.6 | 20.4 / 14.2 | **0.25 / 0.14** | **4.00 / 7.00** | **68 px** |
| hall floor | 1536x192 | 25.09x12.00 | 168x74 | 61.2 / 16.0 | 40.2 / 6.2 | 0.66 / 0.39 | 1.52 / 2.60 | 30 px |
| hall ceiling | 1536x160 | 25.09x12.00 | 176x72 | 61.2 / 13.3 | 42.1 / 6.0 | 0.69 / 0.45 | 1.46 / 2.22 | 29 px |

Two findings:

1. **The canyon wall's 720p label is not the problem.** A 720p frame at
   full-frame coverage over 4.8 m is 150 px/m, above the 108.8 px/m sheet. The
   problem is the crop: the sheet uses a 100x160 slice of a 1280x720 frame and
   stretches it over 2.35x2.4 m, giving 42.5/66.7 px/m. At the same crop, a
   1080p frame gives 63.7/100 px/m (still 1.6x short on the horizontal axis) and
   a 2160p frame 127.5/200 px/m (close to enough).
2. **The hall is panorama-bound, not camera-bound.** Every hall swatch is a
   crop of the generated 512x256 panorama: the wall crop is 64x64 px enlarged
   to 256x448 per variant, 4x wide and 7x tall. The panorama's 0.703°/px is
   24.5 mm/px at 2 m and 61.4 mm/px at 5 m. #382 measured the panorama stage at
   1.56 GiB / 262.7 s; #384 showed its depth is internally consistent but not a
   measurement of the filmed slot. A 512x256 generated panorama cannot be the
   swatch ceiling for a 2048x448 wall sheet.

## 5. Inpainting / blank-region fill

At the 720 and pipeline rungs, two masks were tested: a central 30 % `object`
hole and a 26 % vertical `strip`. The masked source is mid-grey, so the Lanczos
row is the un-repaired hole.

| Material / rung | Mask | Lanczos PSNR / MAE | Telea | Navier-Stokes | Telea + procedural |
|---|---|---:|---:|---:|---:|
| sandstone 720 | object | 22.99 / 14.84 | 25.55 / 10.45 | **25.68 / 10.17** | 24.97 / 11.27 |
| sandstone 720 | strip | 23.04 / 14.80 | 25.50 / 10.26 | **26.65 / 9.11** | 24.95 / 11.04 |
| sandstone 204 | object | 22.99 / 14.82 | 25.79 / 10.33 | **26.43 / 9.63** | 25.16 / 11.15 |
| sandstone 204 | strip | 23.05 / 14.77 | 25.14 / 10.73 | **26.45 / 9.37** | 24.70 / 11.45 |
| concrete 720 | object | 18.61 / 27.81 | 28.87 / 6.79 | **28.99 / 6.92** | 28.51 / 7.16 |
| concrete 720 | strip | 18.99 / 26.83 | 29.39 / 6.71 | **29.70 / 6.31** | 28.94 / 7.07 |
| concrete 98 | object | 18.58 / 27.88 | 23.20 / 15.59 | **24.63 / 12.62** | 22.80 / 16.24 |
| concrete 98 | strip | 19.00 / 26.79 | 23.66 / 15.04 | **25.85 / 11.20** | 23.46 / 15.04 |

Classical inpainting genuinely repairs the *low-frequency* hole (2.6-10.3 dB
over grey; the concrete gain is large because the concrete is flat). It does not
restore rock grain. Adding the #387 procedural layer inside the mask makes the
hole look textured but **reduces** PSNR/MAE in every row — it is exactly the
invented-detail trade. No diffusion inpainting model was available or authorized
for weights; that is the authorization request in section 10.

## 6. Matched Godot captures through the PSX compositor

Seven new candidate rooms derive from `slot-canyon-loft-v2`. Their geometry,
collision faces, AO bake and matched poses are byte-identical to the base room;
only the wall sheet changes (one 512x512 ladder arm, repeated 4.5x at 108.8
px/m) plus the spec's `u_repeat_period_m` (4.7066 m). Nine fixed poses per room
at the 1.10 m eye height, project compositor `pixel_size 3`, `color_levels 24`.

| Arm | Mean abs RGB diff | Changed px | Frame detail energy | Detail ratio | HF corr vs 8K | Mean lum | Near-black |
|---|---:|---:|---:|---:|---:|---:|---:|
| `gt8k` | 0.000 | 0.00 % | 23.269 | 1.000 | 1.000 | 112.90 | 108 |
| `r1080` | 0.854 | 20.57 % | 23.201 | 0.997 | 0.946 | 112.93 | 108 |
| `r720` | 1.224 | 28.55 % | 23.174 | 0.996 | 0.915 | 112.93 | 108 |
| `r480` | 1.802 | 38.47 % | 23.067 | 0.991 | 0.872 | 112.93 | 108 |
| `r204` | 3.187 | 52.74 % | 22.718 | 0.976 | 0.792 | 112.95 | 107 |
| `r204-pixel` | 4.654 | 59.70 % | 23.242 | 0.999 | **0.739** | 113.46 | 108 |
| `r720-pixel` | 3.259 | 46.01 % | 23.781 | 1.022 | **0.838** | 113.45 | 108 |

The frame-level detail ratio barely moves (0.976 at the 204 rung) because the
compositor and the geometry edges dominate the 3x3 Laplacian. The high-pass
correlation is the honest frame-level number, and it falls monotonically with
the rung. The procedural arm restores the *quantity* of HF energy but lowers the
correlation: at 204 it is 0.739 against Lanczos 0.792, and at 720 it is 0.838
against 0.915. That is the same conclusion as #387: the layer reads as grain, it
does not recover source structure.

Exact launch command pattern (all seven are recorded in
`provenance/render_runs.json`):

```bash
DISPLAY=:1 godot4 --path godot_walk \
  --script res://evidence/2026-12-10-resolution-ladder/fixture/ladder_capture.gd -- \
  --scene=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-resladder-r720/room.tscn \
  --spec=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-resladder-r720/geometry_spec.json \
  --out=res://evidence/2026-12-10-resolution-ladder/captures/r720
```

## 7. Hunyuan 512x256 stage — the swatch bottleneck for the hall

Yes, for the hall. The wall sheet's source is a 64x64 crop of a 512x256
panorama per 3.14x4.5 m variant; that is 0.25 source px per output texel
horizontally and 0.14 vertically. The floor and ceiling are 168x74 and 176x72
crops over 4.18x12 m, 0.66/0.39 and 0.69/0.45 px per texel. No classical
upscaler can add the missing 4-7x; the measured `98 px` rung has **zero**
explained HF on the concrete still (and the real panorama crop is worse because
it is generated, not filmed).

For the canyon, the opposite: the swatches are direct crops from a source frame
in the 720p library video and **bypass the Hunyuan panorama**, so the panorama is
not the canyon bottleneck. The canyon's bottleneck is the 100x160 crop extent
(2.56x/1.6x short), which a higher-resolution or wider crop fixes directly.

This is consistent with #382 (panorama generation fits at 512x256 but is not a
geometry measurement) and #384 (its depth is internally consistent, but the
profile is inverted relative to #376 and should not seed a room).

## 8. Candid: recovered vs invented

* **Genuinely recovered** at 720 and above: 88-99 % of the ground-truth
  high-frequency energy is explained by Lanczos. A 720p full-frame source is
  already enough for the 108.8 px/m sheet; the current crop throws that away.
* **Genuinely recovered** at 480 (100 px/m): 43-64 %, material-dependent;
  concrete loses more because its detail is finer relative to the patch.
* **At the pipeline's 204/98 px rung: nothing meaningful is recovered.** Lanczos
  explains 10.5 % (sandstone) and 0.0 % (concrete) of the truth's high-frequency
  energy. PSNR/SSIM still improve over nearest because they reward smooth
  low-frequency colour, not detail.
* **Invented**: the #387 procedural arm at 204 raises HF energy 5x over Lanczos
  but only 1.9 % correlates with truth (98.1 % invented). The sharpened arm
  raises energy 1.4x but does not improve correlation. Inpainting fills colour
  and hides holes, but its interior is invented; adding procedural grain inside
  the mask lowers PSNR.
* **The PSX compositor masks the loss**: at 204 the frame differs by only
  3.19/255 on average and keeps 97.6 % of the frame's Laplacian energy, yet the
  sheet has almost no real high-frequency content. An operator walk can
  therefore look "fine" while the wall is effectively 200p.

The honest ceiling: with this pipeline's crop, the wall is a ~204 px source
enlarged 2.5x; with the hall's panorama it is a ~68 px source enlarged 4-7x.
No local upscaler changes that. Widening the crop (or capturing 1080p/2160p at
the same field) is the only genuine recovery.

## 9. Resource guard and model status

The #346 guard was read before the seven renders
(`provenance/render_runs.json`):

| Quantity | Value |
|---|---:|
| Free VRAM at preflight | 11.41 GB (12.28 GB card) |
| 8 GiB VRAM floor | **passed** |
| Host RAM available | 15.2-17.5 GB |
| Full #346 32 GiB host-RAM floor | **blocked** (this is an inference policy, not a render policy) |
| Model allocated by this run | none |

The full guard string is recorded unchanged in `render_runs.json`. The renders
ran on `DISPLAY=:1` because the GPU was free; no foreign process was signalled.
No Hunyuan/VGGT/MoGe run was made. No super-resolution or inpainting weights
were downloaded.

## 10. Authorization requests (not performed)

1. **A super-resolution model** — Real-ESRGAN x4plus (BSD-3-Clause, ~64 MB) or
   SwinIR-large (Apache-2.0, ~118 MB). Both are open-licence and
   non-commercial-compatible. Expected gain at the 204 rung is bounded by the
   10.5 % surviving energy; an SR model would add plausible texture, not recover
   the truth, so it should be judged with the same explained/invented split.
2. **A diffusion/low-frequency inpainting model** — LaMa (Apache-2.0) or MAT
   (MIT) for holes; Stable Diffusion inpainting (CreativeML OpenRAIL-M) only if
   the operator accepts its licence terms. Same caveat: fill is invented.
3. **Wider/close-range crops at 1080p or 2160p** (or a new capture with the wall
   filling more of the frame). This is the only route that raises the *measured*
   source density; the 1080p mid rung at the same crop is 1.5x and the 2160p
   projection is 3x, close to the canyon wall's 2.56x shortfall.
4. **Vimeo links**, if the operator wants another mid/high source; not searched
   in this run.

## 11. Checks

| Check | Command | Result |
|---|---|---|
| Ladder determinism | `run_ladder.py --check` | MATCH |
| Density audit | `audit_pipeline_density.py --check` | MATCH |
| Video ladder | `video_ladder.py --check` | MATCH |
| Candidate-room rebuild | `build_candidate_rooms.py --check` | MATCH |
| Evidence tests | `python -m pytest -q …/2026-12-10-resolution-ladder/scripts` | **11 passed** |
| Godot scripts suite | `python3 -m pytest -q godot_walk/scripts` | **2 071 passed, 5 skipped, 96 subtests** |
| Splat pipeline suite | `nerfstudio python -m pytest -q scripts/splat_pipeline/tests` | **949 passed** |
| Version table | `python3 godot_walk/scripts/version_table.py check` | exit 0 |
| Module chain versions | `python3 godot_walk/scripts/module_chain_versions.py check` | exit 0, `valid: true` |
| Library upgrade postcheck | `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0, 2 748 seals checked, 0 problems |
| Ruff | `ruff check` / `ruff format --check` | clean |

## 12. Reproduce

```bash
cd /mnt/sharedOs/backrooms-workspace
PY=/home/goya/anaconda3/envs/nerfstudio/bin/python

$PY godot_walk/evidence/2026-12-10-resolution-ladder/scripts/run_ladder.py
$PY godot_walk/evidence/2026-12-10-resolution-ladder/scripts/audit_pipeline_density.py
$PY godot_walk/evidence/2026-12-10-resolution-ladder/scripts/video_ladder.py
$PY godot_walk/evidence/2026-12-10-resolution-ladder/scripts/build_candidate_rooms.py
$PY godot_walk/evidence/2026-12-10-resolution-ladder/scripts/render_captures.py --force
$PY godot_walk/evidence/2026-12-10-resolution-ladder/scripts/capture_comparison.py
$PY godot_walk/evidence/2026-12-10-resolution-ladder/scripts/generate_pinned_hashes.py

python3 -m pytest -q godot_walk/scripts
$PY -m pytest -q scripts/splat_pipeline/tests
python3 godot_walk/scripts/version_table.py check
python3 godot_walk/scripts/module_chain_versions.py check
python3 godot_walk/scripts/library_upgrade.py postcheck
```

Walk commands (all seven rooms exist; the 8K arm is the reference):

```bash
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-resladder-gt8k/room.tscn
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-resladder-r720/room.tscn
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-resladder-r204/room.tscn
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-resladder-r204-pixel/room.tscn
```

## 13. Files

| File | Purpose |
|---|---|
| `ladder_spec.json` | Declared patch, rungs, arms, masks and pipeline-equivalent rationale |
| `scripts/ladder_common.py` | Deterministic resize, PSNR/SSIM, high-pass explained/invented |
| `scripts/run_ladder.py` | 8K→rung ladder and all recovery arms |
| `scripts/audit_pipeline_density.py` | Measured source px/m and px/texel for every swatch surface |
| `scripts/video_ladder.py` | Real 1080p→720/480 ladder (metrics only) |
| `scripts/build_candidate_rooms.py` | Seven new rooms, geometry copied from `slot-canyon-loft-v2` |
| `fixture/ladder_capture.gd` | Nine-pose matched capture harness |
| `scripts/render_captures.py` | Guard, render loop, exact commands |
| `scripts/capture_comparison.py` | Pose match, frame diff, HF correlation, contact sheets |
| `scripts/generate_pinned_hashes.py` | Runtime / evidence / candidate / frozen ledger |
| `scripts/test_resolution_ladder_evidence.py` | 11 tests over the committed artifacts |
| `provenance/ladder_metrics.json` | Full per-material/rung/arm metrics and inpainting |
| `provenance/pipeline_density.json` | The density audit and panorama angular resolution |
| `provenance/video_ladder.json` | Real-footage ladder metrics |
| `provenance/candidate_rooms.json` | Room ids, sheet hashes, pinned spec hashes |
| `provenance/render_runs.json` | Guard sample, commands, image hashes |
| `provenance/captures.json` | Per-pose frame metrics |
| `provenance/pinned_hashes.json` | The complete SHA-256 ledger |
| `crops/ladder_*.jpg` | Committed contact sheets (ladder arms) |
| `crops/captures_*.jpg` | Committed contact sheets (PSX poses) |
| `rooms/slot-canyon-resladder-*` | Seven new candidate rooms |

## 14. Limitations

* The 8K stills are texture scans; the 4.8 m physical mapping is declared, not
  measured. Ladder A measures resampling behaviour, not the true px/m of any
  particular wall.
* The 1080p video ladder has no clean ground truth beyond the compressed 1080p
  frame itself; it is a real-camera reality check, not a laboratory truth.
* PSNR/SSIM favour smooth low-frequency colour and understate the loss of rock
  grain; the explained/invented split is the more relevant number.
* The high-pass explained fraction counts a shifted but real texture as
  invented; it is conservative about hallucination, not generous.
* No LPIPS: the package and its weights are not installed, and the direction
  permits skipping it. `pytorch-msssim` is installed but is not LPIPS.
* The seven candidate rooms share one sandstone sheet family; the concrete
  ladder is metrics-only, so the hall question is answered by the density audit
  and the #383/#384 reports, not by a new hall walk.
* The Godot captures are pose-reproducible, not bit-reproducible: the PSX
  ordered dither differs on about 1 % of pixels between runs.
* Agents cannot judge appearance. The numbers and contact sheets are not
  operator approval.

## 15. Pinned identities

Full ledger: `provenance/pinned_hashes.json` (5 runtime inputs, 16 evidence
artifacts, 63 candidate-room files, 5 frozen files).

| Artifact | SHA-256 |
|---|---|
| `ladder_spec.json` | `13d4a2051e3e4409…` |
| `provenance/ladder_metrics.json` | `57e38bea9e402df3…` |
| `provenance/pipeline_density.json` | `27150ac532b7adf2…` |
| `provenance/video_ladder.json` | `3415b1377f487d45…` |
| `provenance/captures.json` | `847a31f8313128c7…` |
| frozen `catalog.json` | `fffa4e49157e0364…` |
| frozen `scripts/player.gd` | `67746b987e8db645…` |
| frozen `project.godot` | `a84e5567df657859…` |
| frozen `scenes/player.tscn` | `2fc7064e58713029…` |
| frozen `MATERIAL_LANGUAGE.md` | `0e479479da8069ec…` |
