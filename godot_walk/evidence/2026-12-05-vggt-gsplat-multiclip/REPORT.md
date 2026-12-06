# #348 Pilot 3 — repeat VGGT-to-gsplat on three more clips with far held-out views

Date: 2026-12-05. Attempt 1/20. Parent: #347 (`2026-12-05-vggt-gsplat`).
Predecessors read: #345 (`2026-12-05-freeview-vggt`), #346
(`2026-12-05-freeview-pilot`), #347 (`2026-12-05-vggt-gsplat`).
Non-commercial research only.

## Verdict: ADOPT-WITH-GUARDS (COLMAP-first, VGGT fallback)

#347's `ADOPT` was scoped to one clip where COLMAP failed. Repeating the same
pipeline on three more clips changes the conclusion: **VGGT is a robustness
upgrade, not a quality upgrade.** On the first clip where COLMAP reconstructs
(`corridor_x`), COLMAP beats VGGT by **4.59 dB PSNR and 0.172 SSIM** on the same
held-out views. VGGT is still the only route that produces a usable scene on
`corridor_straight` (COLMAP 2/20) and it rescues the #347 clip (COLMAP 2/17).

Recommended guard for the pipeline:

1. Run COLMAP sequential first (cheap, CPU-only). If it registers at least 80 %
   of the selected frames, train from COLMAP.
2. Else retry COLMAP exhaustive; if that is still below 80 %, run the VGGT dense
   export and train from that.
3. Keep the #346 RAM/VRAM gate, bf16 and `--depth-chunk 4` for VGGT.
4. Do not remove COLMAP, and do not describe VGGT as higher quality. It is the
   fallback that keeps clips with weak SIFT support from producing nothing.

## Pre-run gate (same rule as #346 and #347)

`python3 -I godot_walk/scripts/run_vggt_gsplat_pilot.py precheck` ran before
every clip's GPU work. All three passed; no OOM or earlyoom kill occurred.

| Before clip | RAM incl. reclaimable ZFS ARC | VRAM free | Gate |
|---|---|---|---|
| corridor_straight | 45.25 GiB (20.17 MemAvailable + 25.09 ARC) | 10.26 GiB of 11.99 | PASS |
| corridor_x | 46.54 GiB (21.66 + 24.88 ARC) | 10.34 GiB | PASS |
| gopro_fpv | 46.90 GiB (21.58 + 25.32 ARC) | 10.40 GiB | PASS |

One VGGT process ran at a time. All VGGT inference used `python -I`,
`PYTHONNOUSERSITE=1`, bf16 autocast, the 5.0 GB local `model.pt`, and
`--depth-chunk 4`. Peak process VRAM was 10.5–10.7 GiB, under the 12 GiB card;
Splatfacto training peaked at 1.8–2.4 GiB.

## Inputs

All inputs are registered sources. Frames were decoded from the registered
video with the same zero-based `ffmpeg select=eq(n\,index)` decoder used by
`video_adaptation_sources.py` (and `-ss` for the long GoPro clip after checking
that it returns the identical frame). Nothing was written into the source
library, catalog or ledgers. The runtime copy is

`/mnt/sharedOs/backrooms-track-a-runtime/vggt-gsplat-pilot/multiclip/`.

| Clip | Source | Kind | Frames | Train | Near held-out | Far held-out |
|---|---|---|---|---|---|---|
| corridor_straight | `video-102caf53423018b7` (`corridor_straight.mp4`) | synthetic 1920×1080 | 20 | indices 0,5,…,70 (15) | 75,80 (2) | 85,90,95 (3) |
| corridor_x | `video-61b91dbeb9026dc7` (`corridor_x.mp4`) | synthetic 1920×1080 | 20 | indices 0,5,…,70 (15) | 75,80 (2) | 85,90,95 (3) |
| gopro_fpv | `video-ccf9722164a0bdc8` (GoPro abandoned-building FPV) | real 1280×720 | 20 | 144.5–158.5 s, 1 s steps (15) | 159.5,160.5 s (2) | 162.5,163.5,164.5 s (3) |

The far set is a **contiguous block at the end of the clip**, not interleaved.
The near set is immediately after the training block. VGGT camera geometry
(`vggt_geometry.npz`) gives this separation (arbitrary VGGT scale):

| Clip | Train-view radius | Near: mean nearest-train centre / rotation | Far: mean nearest-train centre / rotation |
|---|---|---|---|
| corridor_straight | 0.159 | 0.064 / 1.14° | 0.163 / 2.96° |
| corridor_x | 0.173 | 0.078 / 1.29° | 0.178 / 3.11° |
| gopro_fpv | 0.806 | 0.194 / 19.93° | 0.532 / 97.71° (max 144.4°) |

The 4 s synthetic clips are a small baseline: “far” is about 0.6–1.0 s from the
last training view, not metres away. The GoPro far block is genuinely far and
includes a near-180° turn, which is why its absolute scores collapse.

`source_ingestion_runner.py status` and the source library were checked for
older/April sources: all 16 registered sources are the 2026-10-26 batch, and no
April-dated registered video or April-era extracted frames exist in this
repository. The real-world GoPro source (registered, with existing
room-reference frames around 144–165 s) was used as the “older/other kind”
clip instead of the 720p Antelope/Bill Viola sources, whose frames also exist
but whose texture and watermarks make them a much weaker SfM target.

## What was run

1. **Dense VGGT export.** `run_vggt_gsplat_pilot.py export` on all 20 frames,
   150 000 points with a per-frame quota (7 500/frame), depth head enabled.
2. **Splatfacto.** `scripts/splat_pipeline/train_splatfacto.sh` unchanged,
   5 000 steps, `--eval-mode filename`. Filenames encode the split
   (`train_*`, `evalnear_*`, `evalfar_*`), so both held-out groups are excluded
   from training in one run.
3. **COLMAP baseline.** `run_colmap_variants.py sequential` (required) and
   `exhaustive` (secondary) on the same 20 frames with `pycolmap` 0.6.1 /
   COLMAP 3.10-dev, `CameraMode.SINGLE`. Where COLMAP registered the frames,
   the best model was trained and evaluated with the same split and step budget.
4. **Evaluation.** `ns-eval` aggregate; near/far PSNR and SSIM computed from the
   saved GT|prediction montages with `pytorch_msssim` (the metric family
   Splatfacto/`ns-eval` uses). PSNR matches `ns-eval` exactly; grouped SSIM is
   ~0.01–0.02 below the aggregate because the montage round-trips through 8-bit
   PNG. The near/far numbers are internally consistent.

## Results

### VGGT route

| Clip | Posed | Points | Reprojection error (median / p95) | Export s | Export peak process VRAM | Gaussians | Train s | Aggregate PSNR / SSIM | Near PSNR / SSIM | Far PSNR / SSIM |
|---|---|---|---|---|---|---|---|---|---|---|
| corridor_straight | 20/20 | 150 000 | 0.002 / 0.019 px | 2.95 | 10 676 MiB | 158 269 | 60.7 | 22.66 / 0.594 | 23.38 / 0.637 | 22.17 / 0.540 |
| corridor_x | 20/20 | 150 000 | 0.004 / 0.095 px | 2.85 | 10 589 MiB | 156 585 | 64.1 | 20.09 / 0.503 | 21.51 / 0.522 | 19.14 / 0.462 |
| gopro_fpv | 20/20 | 150 000 | 1.318 / 6.173 px | 2.85 | 10 525 MiB | 359 129 | 70.0 | 11.92 / 0.502 | 14.71 / 0.635 | 10.06 / 0.402 |

VGGT posed every frame on every clip. Export peak torch allocation was identical
(8 765 MiB) because the 518×518 model input is fixed.

### COLMAP route

| Clip | Sequential registered | Sequential points3D | Exhaustive registered | Exhaustive points3D | Trained | Aggregate PSNR / SSIM | Near PSNR / SSIM | Far PSNR / SSIM |
|---|---|---|---|---|---|---|---|---|
| corridor_straight | **2/20** | 48 | **2/20** | 65 | no (no held-out view) | n/a | n/a | n/a |
| corridor_x | **20/20** | 2 177 | **20/20** | 2 352 | yes (101 879 Gaussians) | 24.68 / 0.675 | 26.52 / 0.720 | 23.45 / 0.621 |
| gopro_fpv | **19/20** | 1 649 | **19/20** | 1 707 | yes (317 876 Gaussians) | 12.27 / 0.551 (4 views) | 14.43 / 0.618 | 10.11 / 0.466 (2 views) |

COLMAP's only miss on GoPro was the hardest far frame,
`evalfar_02_idx4935.png` (the near-180° view). It has no held-out number, while
VGGT posed it at 6.73 dB — a poor but non-zero fit.

### Head-to-head

| Clip | COLMAP usable? | VGGT aggregate | COLMAP aggregate | Winner |
|---|---|---|---|---|
| corridor_straight | no (2/20) | 22.66 / 0.594 | n/a | VGGT only |
| corridor_x | yes (20/20) | 20.09 / 0.503 | **24.68 / 0.675** | COLMAP by 4.59 dB / 0.172 SSIM |
| gopro_fpv | mostly (19/20) | 11.92 / 0.502 (5 views) | 12.27 / 0.551 (4 views) | not comparable as-is |
| gopro_fpv, common 4 views | mostly | **13.21 / 0.560** | 12.27 / 0.542 | VGGT by 0.95 dB / 0.017 SSIM |

On the one clip where COLMAP reconstructs all views, COLMAP is clearly better
even though it starts from only 2 177 sparse points versus VGGT's 150 000. The
gap is similar for the near views (+5.01 dB / +0.197 SSIM) and the far views
(+4.31 dB / +0.160 SSIM), so it is not a far-view artefact. On the real clip
the two are close (and VGGT wins the like-for-like subset), but both are low:
this footage has large motion and lighting changes that a 5 k-step splat does
not solve. The honest summary is that VGGT is not a drop-in quality replacement
for a working COLMAP reconstruction.

### Near vs far degradation

| Clip / route | Near PSNR / SSIM | Far PSNR / SSIM | Δ PSNR | Δ SSIM |
|---|---|---|---|---|
| corridor_straight / VGGT | 23.38 / 0.637 | 22.17 / 0.540 | −1.21 | −0.097 |
| corridor_x / VGGT | 21.51 / 0.522 | 19.14 / 0.462 | −2.38 | −0.061 |
| corridor_x / COLMAP | 26.52 / 0.720 | 23.45 / 0.621 | −3.07 | −0.099 |
| gopro_fpv / VGGT | 14.71 / 0.635 | 10.06 / 0.402 | −4.65 | −0.233 |
| gopro_fpv / COLMAP | 14.43 / 0.618 | 10.11 / 0.466 | −4.32 | −0.152 |

Far views are harder for every route. VGGT does not remove the far-view gap;
on real footage the gap is large (4.6 dB) and the worst far frame falls to
6.73 dB. This is the main reason not to call VGGT unconditionally “adopted”.

### Export sanity checks

| Clip | Depth confidence (min / median / max) | Reprojection p95 |
|---|---|---|
| corridor_straight | 1.000 / 3.036 / 11.420 | 0.019 px |
| corridor_x | 1.000 / 1.011 / 3.028 | 0.095 px |
| gopro_fpv | 1.000 / 1.003 / 5.017 | 6.173 px |

The stock `demo_colmap.py` threshold of 5.0 would still discard nearly every
point on `corridor_x` and `gopro_fpv`; the per-frame quota is what makes the
export usable. The GoPro reprojection error is the internal-consistency warning
that its poses are much less accurate than the synthetic clips.

## Interpretation

- **COLMAP is not obsolete.** Where it registers, it produced the best splat in
  this set. The #347 “ADOPT” verdict was a statement about one COLMAP-failure
  clip, not about COLMAP quality generally.
- **VGGT's value is coverage.** It posed 60/60 frames across three clips and
  produced a scene on the clip where COLMAP registered 2/20. That is the
  property the pipeline needs as a fallback.
- **Dense points do not compensate for pose error.** VGGT supplied 150 000
  points versus COLMAP's 2 177 on `corridor_x` and still lost by 4.6 dB.
- **Far-view generalisation is not solved.** The contiguous far block is worse
  than the adjacent near block on every route; on GoPro the far block is a
  different part of the building and quality drops to ~10 dB.
- **The real-world clip needs more than a pose swap.** GoPro's low absolute
  scores point at motion blur, exposure change and wide-angle distortion, not
  just registration. A pose-source change alone will not fix it.

## What the Godot/collision step would need

1. **Keep COLMAP-first in `pose_vggt.sh` / `run_pipeline.sh`, with a
   registration guard.** Use COLMAP when it registers ≥80 % of the selected
   frames; otherwise run the VGGT dense exporter. Record the chosen route in
   the scene manifest.
2. **VGGT scale calibration before the alignment contract.** VGGT is
   scale-ambiguous. A known camera/door height or a measured two-point distance
   is required for `measure_splat_frame.py` / `alignment.toml`, exactly as #347
   noted.
3. **Collision is still a separate step.** VGGT's 150 k points are a splat
   seed, not a watertight collision mesh. The Godot route still needs the
   mesh/SuGaR (`collision.glb`) stage; the pilot produced `scene.ply` only.
4. **Normalise input resolution.** Splatfacto's eval dataloader requires every
   image to match its camera size. Mixed-resolution collections must be resized
   or cropped before export (as #347 did for the distractor).
5. **Keep the frame/depth budget.** 20 frames with `--depth-chunk 4`, bf16 and
   the #346 precheck fit comfortably on 12 GiB. A 24-frame full-depth pass
   already OOM'd in the older e2e run; chunking is mandatory.
6. **Do not use the stock confidence threshold.** The VGGT demo's 5.0 cut-off
   writes an empty model on this footage. Use the per-frame quota exporter.
7. **Licence.** VGGT remains under the VGGT License v1 / non-commercial
   weights. This pilot is non-commercial and used the cached local checkpoint.

## Checks

- `python3 -m pytest -q godot_walk/scripts`: **1935 passed, 5 skipped, 96
  subtests** (same baseline as #347; this task added no Python).
- `python3 godot_walk/scripts/version_table.py check`: exit 0, 44 entries, no
  failures.
- `python3 godot_walk/scripts/module_chain_versions.py check`: exit 0,
  `valid: true`.
- `python3 godot_walk/scripts/library_upgrade.py postcheck`: exit 0, no
  failures.
- `ruff check` / `ruff format --check`: no Python files were added or changed
  by this task; the report and `metrics.json` are the only tracked additions.
- No frozen seed-review files, room catalog, source events or source ledgers
  were edited. The only tracked additions are this report and `metrics.json`.

## Limitations

- Three clips, one GPU, one 5 k-step budget, one seed per run. The synthetic
  clips are 4 s and come from the same generator; the single real clip is 720p
  and much harder. The GoPro clip is a pose/splat stress case only: at 720p it
  would fail the Stage A 1080p capture gate, so it is not proposed as a
  pipeline-eligible source.
- As in #347, VGGT poses and COLMAP poses are estimated from the full 20-frame
  collection, and both sparse models seed Gaussians from frames that are later
  held out. The near/far comparison is fair between routes, but absolute
  scores are optimistic relative to a strict train-only initialisation. This
  was kept to match #347 exactly.
- No ground-truth geometry: pose error is not measured against a survey. The
  reprojection check is internal consistency only.
- GoPro's COLMAP model has 19/20 frames, so its aggregate is on four eval views
  and is not directly comparable to VGGT's five. The common-4-view row is the
  like-for-like comparison.
- No Godot run, no collision mesh and no metric alignment were attempted.
- No April-dated registered video source exists in this repository, so the
  “older April clips” part of the task could not be exercised literally.

## Artifacts

Runtime (not in git):
`/mnt/sharedOs/backrooms-track-a-runtime/vggt-gsplat-pilot/multiclip/`

- `inputs/<clip>/{images,manifest.json}` — 20 decoded frames + SHA-256 manifest.
- `datasets/<clip>/` — VGGT export (`sparse/0`, `vggt_geometry.npz`,
  `export_meta.json`) and `scene.ply`.
- `datasets/<clip>_colmap/` — COLMAP model staged for Splatfacto (where usable).
- `colmap/<clip>_{sequential,exhaustive}/result.json` — registration counts.
- `train/<run>/` — nerfstudio runs; `eval/<run>.json` and
  `eval/<run>_grouped.json` — aggregate and near/far metrics.
- `renders/<run>/eval_img_*.png` — GT|prediction montages (also copied under
  `godot_walk/evidence/2026-12-05-vggt-gsplat-multiclip/renders/`, git-ignored).
- `logs/` — export/training/eval logs and VRAM sampler records.

Tracked evidence: `REPORT.md` and `metrics.json` in this directory.

## Reproduce

```bash
cd /mnt/sharedOs/backrooms-workspace
R=/mnt/sharedOs/backrooms-track-a-runtime/vggt-gsplat-pilot/multiclip

# Gate (before every clip)
python3 -I godot_walk/scripts/run_vggt_gsplat_pilot.py precheck

# Dense VGGT export (one clip shown)
PYTHONNOUSERSITE=1 HF_HUB_OFFLINE=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  /home/goya/anaconda3/envs/marker/bin/python -I \
  godot_walk/scripts/run_vggt_gsplat_pilot.py export \
  --vggt-root build/vggt --model-path "$HOME/.cache/torch/hub/checkpoints/model.pt" \
  --images-dir "$R/datasets/corridor_straight/images" \
  --output-dir "$R/datasets/corridor_straight" \
  --max-points 150000 --depth-chunk 4

# Splatfacto, both held-out groups excluded by filename
export PATH="/home/goya/anaconda3/envs/nerfstudio/bin:$HOME/.local/bin:$PATH"
export PYTHONNOUSERSITE=1 TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1
NS_OUTPUT_DIR="$R/train/corridor_straight_vggt_5000" \
  bash scripts/splat_pipeline/train_splatfacto.sh "$R/datasets/corridor_straight" \
  --max-steps 5000 --eval-mode filename

# Evaluate and render GT|prediction montages
CFG=$(find "$R/train/corridor_straight_vggt_5000" -name config.yml -printf '%T@ %p\n' \
  | sort -nr | head -1 | cut -d' ' -f2-)
ns-eval --load-config "$CFG" \
  --output-path "$R/eval/corridor_straight_vggt_5000.json" \
  --render-output-path "$R/renders/corridor_straight_vggt_5000"

# COLMAP baseline
/home/goya/anaconda3/envs/nerfstudio/bin/python \
  /mnt/sharedOs/backrooms-track-a-runtime/vggt-gsplat-pilot/run_colmap_variants.py \
  sequential "$R/datasets/corridor_straight/images" \
  "$R/colmap/corridor_straight_sequential"
```

The near/far splitter is a runtime helper (not committed, like
`run_colmap_variants.py`): it reads each GT|prediction montage, identifies the
GT half by nearest image match, computes PSNR and `pytorch_msssim` SSIM on the
prediction half, and groups by `evalnear_*` / `evalfar_*`.

## Follow-ups (not done here)

1. Add the COLMAP registration guard to the real stage runner and test it on a
   clip with a 50–80 % registration rate (the decision boundary is untested).
2. Try a COLMAP dense/MVS point cloud for the `corridor_x` baseline; the
   comparison here was against the sparse model only.
3. Repeat on a longer real-world clip with a stabilised/lens-corrected source,
   where motion blur and exposure do not dominate the score.
4. Measure VGGT pose accuracy against a surveyed or COLMAP reference on a clip
   where both succeed, instead of only splat PSNR.
5. Decide whether the pipeline should strip held-out points from the splat
   initialisation; the current #347-compatible protocol leaves them in.
