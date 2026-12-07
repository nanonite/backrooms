# #351 / 349b — Dual-route reconstruction stage: VGGT then COLMAP, same frames, same gsplat

Date: 2026-12-06. Attempt 1/20. Parent: umbrella #349. Inputs read: #345
(`2026-12-05-freeview-vggt`), #346 (`2026-12-05-freeview-pilot`), #347
(`2026-12-05-vggt-gsplat`), #348 (`2026-12-05-vggt-gsplat-multiclip`) and the
#350 gap report (`2026-12-06-splat-gap/REPORT.md`). Non-commercial research only.

## Verdict: stage built and exercised end-to-end on three clips

A new source-scoped stage, `godot_walk/scripts/splat_route_stage.py`, extracts one
split-labelled frame set, runs the #347/#348 VGGT dense export (`bf16`,
`--depth-chunk 4`), then COLMAP sequential and exhaustive on the *same* frames,
trains the same 5 000-step Splatfacto budget from every route that clears the 80 %
registration guard, and scores registration fraction, reprojection error, near and
far held-out PSNR/SSIM, Gaussian count, time and VRAM.

The run reproduces #348's conclusion on the one clip where both routes reconstruct:
**COLMAP sequential is the better splat on `corridor_x`** (24.45 dB / 0.662 vs
VGGT's 19.82 dB / 0.477 aggregate; 23.08 vs 18.84 dB on the far block). VGGT is the
only trainable route on `corridor_corner` and `corridor_straight`, where COLMAP
lands at 2/20 and 13/20 registered respectively. The stage records both outcomes
and leaves the final cross-route rule to 349d; the guard preference it records is
COLMAP sequential for `corridor_x` and VGGT for the other two.

## Pre-run gate (same rule as #346)

`python3 -I godot_walk/scripts/run_vggt_gsplat_pilot.py precheck` ran before every
clip's GPU work through the stage's own `precheck`/`run` path. All three passed; no
OOM or earlyoom kill occurred. One GPU process ran at a time.

| Clip | RAM incl. reclaimable ZFS ARC | VRAM free | Gate |
|---|---|---|---|
| corridor_corner | 48.36 GiB (21.87 MemAvailable + 26.50 ARC) | 10.41 GiB of 11.99 | PASS |
| corridor_x | 49.51 GiB (22.90 + 26.62 ARC) | 10.34 GiB | PASS |
| corridor_straight | 49.16 GiB (21.86 + 27.29 ARC) | 10.34 GiB | PASS |

VGGT export used `python -I`, `PYTHONNOUSERSITE=1`, `HF_HUB_OFFLINE=1`, bf16
autocast, the cached 5.0 GB `model.pt`, and `--depth-chunk 4`. Torch-peak export
allocation was 8 765 MiB on every clip (process-observed peak ~10.5 GiB, under the
12 GiB card). Splatfacto training peaked at 1.9–2.1 GiB total `nvidia-smi` use.

## Inputs and frame plan

All inputs are registered video sources. The stage resolves the source through the
source library, re-hashes the video before extraction, and refuses to run if the
hash changed. Frames are decoded with the same zero-based
`ffmpeg select=eq(n\,index)` decoder as `video_adaptation_sources.py`, directly
into the runtime root.

| Clip | Source | Kind | Frames | Train | Near held-out | Far held-out |
|---|---|---|---|---|---|---|
| corridor_corner | `video-51abd379f94b8f84` | synthetic 1920×1080, 96 frames | 20 | 0,5,…,70 (15) | 75,80 (2) | 85,90,95 (3) |
| corridor_x | `video-61b91dbeb9026dc7` | synthetic 1920×1080, 96 frames | 20 | 0,5,…,70 (15) | 75,80 (2) | 85,90,95 (3) |
| corridor_straight | `video-102caf53423018b7` | synthetic 1920×1080, 96 frames | 20 | 0,5,…,70 (15) | 75,80 (2) | 85,90,95 (3) |

File names encode the split (`train_*`, `evalnear_*`, `evalfar_*`), so
`train_splatfacto.sh --eval-mode filename` holds out both groups in one run. The
same 20 decoded frames, with per-frame SHA-256, feed VGGT and both COLMAP
matchers; `route.json` carries the frame-set hash.

## What the stage does

1. **Gate** — writes the #346 memory report and stops (exit 7 / error) instead of
   retrying when RAM or free VRAM is short.
2. **Extract** — decodes the plan's source indices to split-labelled PNGs and
   writes `extraction_manifest.json` with a SHA-256 per frame.
3. **VGGT** — `run_vggt_gsplat_pilot.py export` (unchanged) with bf16 and
   `--depth-chunk 4`; records export seconds, torch VRAM, points, confidence and
   reprojection median/p95/max.
4. **COLMAP** — `colmap_route.py sequential`, then
   `colmap_route.py exhaustive`, through the nerfstudio environment's `pycolmap`
   0.6.1 / COLMAP 3.10-dev, `CameraMode.SINGLE`; records registered images,
   points3D, reprojection median/p95/max and feature/match/map seconds.
5. **Train** — `scripts/splat_pipeline/train_splatfacto.sh` unchanged, 5 000
   steps, `--eval-mode filename`, one run per usable route. A COLMAP variant below
   80 % registered is recorded as `skipped`, not trained (#348's guard).
6. **Score** — `ns-eval` aggregate plus near/far PSNR/SSIM from the saved
   `[GT | prediction]` montages, using the same 11×11 Gaussian SSIM as
   `pytorch_msssim`. The scorer was checked against #348's `corridor_x` VGGT
   grouped numbers: far 19.14 dB / 0.462, near 21.51 dB / 0.522, matched to two
   decimals.
7. **Record** — writes `route.json` and appends `splat_route_authorized`,
   `splat_route_started` and `splat_route_result` events through
   `register_video_sources.append_event`. No existing event is rewritten.

The first `corridor_corner` attempt failed during staging because a symlinked
`images/` directory is invisible to `train_splatfacto.sh`'s `find -type f` count.
The stage now hard-links frames into a real `images/` directory. The failed attempt
and the successful rerun are both retained in the append-only ledger; the report
tables use the successful run.

## Results

### VGGT route

| Clip | Posed | Points | Reprojection median / p95 | Export s | Export torch VRAM | Gaussians | Train s | Aggregate PSNR / SSIM | Near PSNR / SSIM | Far PSNR / SSIM |
|---|---|---|---|---|---|---|---|---|---|---|
| corridor_corner | 20/20 | 150 000 | 0.002 / 0.010 px | 2.77 | 8 765 MiB | 121 410 | 57.3 | 20.80 / 0.668 | 22.62 / 0.692 | 19.58 / 0.651 |
| corridor_x | 20/20 | 150 000 | 0.004 / 0.095 px | 2.79 | 8 765 MiB | 161 528 | 67.2 | 19.82 / 0.477 | 21.30 / 0.516 | 18.84 / 0.450 |
| corridor_straight | 20/20 | 150 000 | 0.002 / 0.019 px | 2.80 | 8 765 MiB | 162 871 | 54.2 | 23.12 / 0.588 | 23.94 / 0.643 | 22.57 / 0.552 |

### COLMAP route

| Clip | Sequential registered | Sequential points3D | Exhaustive registered | Exhaustive points3D | Trained |
|---|---|---|---|---|---|
| corridor_corner | 2/20 (0.10) | 461 | 2/20 (0.10) | 29 | no (below 80 %) |
| corridor_x | 20/20 (1.00) | 2 184 | 20/20 (1.00) | 2 344 | yes, both |
| corridor_straight | 13/20 (0.65) | 668 | 2/20 (0.10) | 43 | no (below 80 %) |

| Clip / route | Reprojection median / p95 | Map s | Gaussians | Train s | Aggregate PSNR / SSIM | Near PSNR / SSIM | Far PSNR / SSIM |
|---|---|---|---|---|---|---|---|
| corridor_x / sequential | 0.796 / 2.174 px | 20.4 | 95 582 | 41.2 | **24.45 / 0.662** | 26.51 / 0.721 | **23.08 / 0.623** |
| corridor_x / exhaustive | 0.806 / 2.175 px | 18.1 | 99 299 | 41.6 | 24.35 / 0.660 | 26.64 / 0.725 | 22.83 / 0.616 |

`corridor_straight` sequential registering 13/20 is a useful guard-boundary
observation: above the 2/20 seen in #348 and below the 80 % threshold, so the stage
records it and does not train it. The synthetic 4 s clips are a small baseline and
the near/far split is only 0.2–1.0 s apart, matching #347/#348.

### Route comparison

| Clip | Guard-preferred route | Best by aggregate PSNR | Best by far PSNR | Verdict |
|---|---|---|---|---|
| corridor_corner | VGGT (COLMAP 0.10) | VGGT | VGGT | VGGT only |
| corridor_x | COLMAP sequential (1.00) | COLMAP sequential | COLMAP sequential | COLMAP by 4.63 dB / 0.185 SSIM aggregate |
| corridor_straight | VGGT (COLMAP 0.65) | VGGT | VGGT | VGGT only |

This is consistent with #348: VGGT is the coverage fallback, not a quality upgrade,
and COLMAP wins where it reconstructs. 349d still owns the final selection rule and
the Godot-end gate.

## Artifacts

Runtime (not in git):
`/mnt/sharedOs/backrooms-track-a-runtime/splat-route-stage/2026-12-06-dual-route/`

- `<clip>/images/` — 20 decoded frames + `extraction_manifest.json` (per-frame SHA-256).
- `<clip>/run/datasets/vggt/` — VGGT COLMAP model, `vggt_geometry.npz`, `export_meta.json`.
- `<clip>/run/colmap/<mode>/` — database, sparse models, `result.json`.
- `<clip>/run/train/<route>/` — nerfstudio runs with `dataparser_transforms.json`.
- `<clip>/run/eval/`, `<clip>/run/renders/` — ns-eval JSON and GT|prediction montages.
- `<clip>/run/measure/`, `<clip>/run/logs/` — VRAM sampler records and full logs.
- `<clip>/guard.json`, `<clip>/route.json` — the gate receipt and route record.

Tracked evidence: `REPORT.md`, `metrics.json`, `route-<clip>.json`,
`guard-<clip>.json` in this directory.

## Reproduce

```bash
cd /mnt/sharedOs/backrooms-workspace
python3 godot_walk/scripts/splat_route_stage.py precheck
python3 godot_walk/scripts/splat_route_stage.py run \
  --source-id video-51abd379f94b8f84 --clip corridor_corner \
  --run-id 2026-12-06-dual-route \
  --runtime-root /mnt/sharedOs/backrooms-track-a-runtime/splat-route-stage \
  --vggt-python /home/goya/anaconda3/envs/marker/bin/python \
  --model-path "$HOME/.cache/torch/hub/checkpoints/model.pt" \
  --colmap-python /home/goya/anaconda3/envs/nerfstudio/bin/python \
  --nerfstudio-bin /home/goya/anaconda3/envs/nerfstudio/bin
```

`plan` prints the split without touching the GPU. `precheck` exits 7 when the #346
gate fails.

## Checks

- `python3 -m pytest -q godot_walk/scripts`: **1954 passed, 5 skipped, 96
  subtests passed** (baseline 1935 + 19 new CPU tests).
- `python3 godot_walk/scripts/version_table.py check`: exit 0.
- `python3 godot_walk/scripts/module_chain_versions.py check`: exit 0,
  `valid: true`.
- `python3 godot_walk/scripts/library_upgrade.py postcheck`: exit 0.
- `ruff check` and `ruff format --check` on the eight new Python files: clean.

No frozen file, catalog entry, library room or `layout_eligible` flag was touched.
No godot-mcp scene-editing tool was used. The only tracked changes are the eight
new Python files, this evidence directory, and appended `splat_route_*` events in
three source ledgers.

## Limitations

- Three synthetic 4 s clips, one RTX 4070 Ti, one 5 000-step budget, one seed per
  run. The near/far views are close together compared with a real capture.
- The GoPro clip from #348 was optional and was not rerun; it is 720p and would
  fail the Stage A 1080p gate.
- Poses for held-out views are estimated from the full frame set, as in
  #347/#348, so absolute scores are optimistic relative to a strict train-only
  initialisation. The comparison between routes is still like-for-like.
- No ground-truth geometry: reprojection error is internal consistency only.
- COLMAP matching is not bit-reproducible; the `corridor_straight` sequential
  registration count can move between runs. The guard makes the decision explicit
  rather than hiding it.
- No Godot load, collision, alignment or traversal was attempted. 349c owns that.
- VGGT remains under the VGGT License v1 / non-commercial weights.
