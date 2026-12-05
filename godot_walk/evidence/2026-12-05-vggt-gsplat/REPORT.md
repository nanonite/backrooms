# #347 Pilot 2 — VGGT poses + dense points into gsplat vs the COLMAP route

Date: 2026-12-05. Attempt 1/20. Parents: #345 (`2026-12-05-freeview-vggt`) and
#346 (`2026-12-05-freeview-pilot`). Non-commercial research only.

## Verdict: ADOPT (VGGT for pose + dense init on this clip)

On `corridor_corner`, VGGT gave a usable splat while COLMAP did not. VGGT posed
17/17 clean frames, exported 150 k coloured points, and a 5 000-step Splatfacto
run reached **21.00 dB PSNR / 0.667 SSIM** on three held-out clean frames.
COLMAP registered **2/17** frames with both exhaustive and sequential matching;
the resulting 2-view splat is unusable (13.8 dB mean on its own two training
views, and no held-out view exists).

The verdict is scoped to this clip and this host. It is enough to replace
COLMAP as the pose/init source for the next stage of the video pipeline, but it
should be repeated on two or three more clips before becoming the unconditional
default. The FreeView-retained 18-frame set is slightly worse than the clean 17
(**20.29 dB / 0.632 SSIM**), consistent with #346's finding that one leaked
near-distractor still perturbs VGGT.

## Pre-run gate (same rule as #346)

`python3 -I godot_walk/scripts/run_freeview_vggt_pilot.py precheck` ran before
the GPU work and again before training:

| Resource | Value | Gate |
|---|---|---|
| RAM including reclaimable ZFS ARC | 48.25 GiB (22.80 GiB MemAvailable + 25.45 GiB ARC) | ≥ 32 GiB PASS |
| VRAM free | 10.25 GiB of 11.99 GiB (RTX 4070 Ti) | ≥ 8 GiB PASS |
| GPU process model | one VGGT process at a time, bf16 | followed |

All VGGT inference used `python -I`, `PYTHONNOUSERSITE=1`, bf16 autocast and the
5.0 GB local `model.pt`. No OOM occurred. The first dense pass without depth
chunking did OOM in the depth head at 17 frames; `--depth-chunk 4` fixed it. Peak
process VRAM stayed at **10.5 GiB** (torch peak 8.6 GiB), under the 12 GiB card.

## Inputs

- **clean17**: the 17 scene frames from `video-51abd379f94b8f84`
  (`corridor_corner`, batch `issue337-quarter-s-a`), indices 0, 6, …, 96 at
  1920×1080. Same set as #346.
- **freeview18**: the FreeView-retained set from #346 (17 clean + one leaked
  near-distractor, `distractor_04_set-3f79_img_0001.jpg`). The distractor is
  2525×2527; it was rescaled to 1920×1080 for Splatfacto because nerfstudio's
  eval dataloader asserts that every image matches its camera size. The
  distractor is still present, so the leak is still being tested.

The frozen inputs, catalog and source ledgers were not modified.

## What was run

### 1. Dense VGGT export

New `godot_walk/scripts/run_vggt_gsplat_pilot.py export` runs the aggregator,
camera head and **depth head** in one process and writes:

- `sparse/0/{cameras,images,points3D}.bin` — COLMAP binary format, per-image
  PINHOLE intrinsics scaled to original pixels, world-to-camera poses;
- `sparse/points.ply` — the same coloured points for inspection;
- `vggt_geometry.npz` and `export_meta.json` — poses, intrinsics, points and
  timing/VRAM provenance.

VGGT also exposes a separate `point_head`; the exporter deliberately uses the
official `demo_colmap.py` depth→unproject path, because that is the path that
produces the COLMAP `points3D` model Splatfacto consumes. The depth head is the
dense point source in this pilot.

The conversion itself is `godot_walk/scripts/vggt_colmap_export.py`, pure numpy,
so it is covered by CPU-only tests. Points are selected with a **per-frame
quota** (150 k / frames) and then topped up by global confidence. A global
top-k was tried first and failed badly: VGGT's depth confidence is compressed
(median 1.0, max 1.5), so the top 150 k came almost entirely from the first
frames, and on `freeview18` **140 k of 150 k** points came from the distractor.

VGGT confidence on this footage never reaches the `demo_colmap.py` default
threshold of 5.0. Running the stock demo therefore **writes a zero-image,
zero-point model and exits 0** (`frame N does not have any points` for every
frame). This is a real pipeline trap, not a pilot artefact.

### 2. COLMAP baseline

`pycolmap 0.6.1` / COLMAP 3.10-dev, SIFT with `CameraMode.SINGLE`, on the same
17 frames:

| Matcher | Registered frames | Points3D | Wall time |
|---|---|---|---|
| exhaustive | 2/17 | 92 | 7.95 s |
| sequential | 2/17 | 425 | 10.42 s |

Both ended with `No good initial image pair found` after the first pair. This
reproduces #346 and shows that changing the matcher does not rescue the clip.
The sequential model (2 images, 425 points) was taken forward as the COLMAP
route; the exhaustive model is worse.

### 3. Splat training

The existing `scripts/splat_pipeline/train_splatfacto.sh` path was used unchanged
except for `--eval-mode interval` (three held-out frames: `clean_00`,
`clean_08`, `clean_16`) and the COLMAP case, which has no eval split and used
`--eval-mode all`. All runs used 5 000 steps, `PYTHONNOUSERSITE=1`, the conda
`nerfstudio` env (nerfstudio 1.1.5, gsplat 1.4.0, torch 2.3.1) and the conda
gsplat prebuilt extension.

## Results

### Splat quality and cost

| Route | Posed / registered | Init points | Gaussians | 5 k-step time | Peak GPU | Held-out PSNR | Held-out SSIM | LPIPS |
|---|---|---|---|---|---|---|---|---|
| VGGT clean17 | 17/17 | 150 000 | 163 402 | 46 s | 2 164 MiB | **21.00 ± 3.59** | **0.667 ± 0.094** | 0.407 |
| VGGT freeview18 | 18/18 | 150 000 | 212 477 | 54.7 s | 2 258 MiB | 20.29 ± 3.86 | 0.632 ± 0.120 | 0.456 |
| COLMAP sequential | 2/17 | 425 | 134 248 | 41.0 s | 2 018 MiB | n/a (no held-out) | n/a | n/a |

COLMAP's only two views are training views; their photometric fit is
**13.37 / 14.16 dB PSNR** and **0.393 / 0.417 SSIM**, so even the training fit is
far below VGGT's held-out score. There is no honest held-out number to report.
The exhaustive 2-view model was not trained because it has fewer points (92 vs
425) and the same registration failure.

Peak GPU above is total `nvidia-smi` memory used (includes ~1.3 GiB desktop),
sampled at 2 Hz during the run. VGGT export peaks were higher because the
aggregator and depth head are both resident: 8 619 MiB torch-allocated for
clean17 and 8 665 MiB for freeview18 (10.5 GiB process-observed).

### VGGT export quality checks

| Set | Points per frame | Reprojection error (median / p95 / max) |
|---|---|---|
| clean17 | 8 823 – 8 832 | 0.002 / 0.019 / 0.025 px |
| freeview18 | 8 333 – 8 339 | 0.004 / 0.194 / 0.317 px |

The reprojection check projects every selected point back through its own VGGT
pose and intrinsic; the clean set is effectively exact. The freeview set is
slightly worse, concentrated on the distractor, which is the expected signature
of a view that does not belong to the collection.

### Renders

Rendered PNGs are in `godot_walk/evidence/2026-12-05-vggt-gsplat/renders/`.
PNG evidence is git-ignored by repository policy; the files are local evidence.

| File | Contents |
|---|---|
| `clean17_eval_montage.png` | held-out GT vs VGGT clean17 render, two views |
| `freeview18_eval_montage.png` | same two held-out views, FreeView-retained set |
| `colmap_sequential_train_montage.png` | COLMAP 2-view route, its two training views |
| `clean17_eval_0_pred.png` | 960×540 VGGT clean17 render |
| `freeview18_eval_0_pred.png` | 960×540 VGGT freeview18 render |
| `colmap_sequential_train_0_pred.png` | 960×540 COLMAP render |

The VGGT montages show the corridor structure and the corner; the COLMAP montage
is visibly degenerate, as expected from two cameras.

## Interpretation

- **The pose/init bottleneck is solved for this clip.** VGGT poses 17/17 where
  COLMAP registers 2/17, and the dense depth head supplies enough points for
  Splatfacto without a separate multi-view stereo pass.
- **FreeView's leak still costs quality.** Removing the distractor (clean17)
  gains ~0.7 dB and ~0.035 SSIM over the 18-frame FreeView-retained set, even
  though the distractor is only ~5.6 % of the init points. #346's pose result
  predicted this direction.
- **Confidence handling matters more than the model.** The stock VGGT demo
  silently exports nothing on this footage because its threshold (5.0) is above
  the observed confidence range (1.0–1.55). A per-frame quota over the top
  confidence points is what makes the export usable.
- **COLMAP is not a baseline here.** Both matchers fail on the same clip, and a
  2-view splat cannot be evaluated on held-out frames. "KEEP-COLMAP" would mean
  keeping a route that does not produce a scene on this footage.

## What it would take to feed the PSX Godot pipeline

1. **Wire the dense exporter into Stage B.** Add `run_vggt_gsplat_pilot.py
   export` (or its `vggt_colmap_export.py` core) as the VGGT path in
   `scripts/splat_pipeline/pose_vggt.sh` / `run_pipeline.sh`. The current
   wrapper calls `demo_colmap.py` with the 5.0 confidence threshold, which
   writes an empty model on this footage.
2. **Replace the 12-frame cap for depth.** With `--depth-chunk 4`, 17 frames
   fit in 10.5 GiB process VRAM. The cap should be raised to the largest
   chunked count that passes the RAM/VRAM gate, not left at the historical
   pose-only conservative value.
3. **Normalise input resolution.** Nerfstudio's eval dataloader requires every
   image to match its camera size. Either resize/crop the capture to one size
   before export (what this pilot did for the distractor) or teach the staging
   step to handle per-camera sizes.
4. **Calibrate VGGT scale before the alignment contract.** VGGT is
   scale-ambiguous. Splatfacto normalises it internally, but PSX/Godot needs the
   metric scale expected by `measure_splat_frame.py` / the alignment manifest.
   A known camera height, door height or measured two-point distance is enough.
5. **Keep `train_splatfacto.sh`.** It already consumes the VGGT-exported
   `sparse/0` unchanged and produced the 163 k-Gaussian clean17 asset.
6. **Validate on more clips.** Repeat this exact pilot on at least two more
   corridor/room captures (same frame budget, same 5 k steps) before making VGGT
   the default. The current evidence is one clip on one GPU.
7. **Licence.** VGGT remains under the VGGT License v1 / non-commercial weights;
   this pilot is non-commercial and uses the already-cached local checkpoint.

## Reproduce

Runtime root (not in git):
`/mnt/sharedOs/backrooms-track-a-runtime/vggt-gsplat-pilot/`.

```bash
R=/mnt/sharedOs/backrooms-track-a-runtime/vggt-gsplat-pilot

# Gate
python3 -I godot_walk/scripts/run_freeview_vggt_pilot.py precheck

# Dense VGGT -> COLMAP binary + points.ply
PYTHONNOUSERSITE=1 HF_HUB_OFFLINE=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  /home/goya/anaconda3/envs/marker/bin/python -I \
  godot_walk/scripts/run_vggt_gsplat_pilot.py export \
  --vggt-root build/vggt --model-path "$HOME/.cache/torch/hub/checkpoints/model.pt" \
  --images-dir "$R/datasets/clean17/images" --output-dir "$R/datasets/clean17" \
  --max-points 150000 --depth-chunk 4

# Train with the existing splat path (5000 steps, 3 held-out frames)
export PATH="/home/goya/anaconda3/envs/nerfstudio/bin:$HOME/.local/bin:$PATH"
export PYTHONNOUSERSITE=1 TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1
NS_OUTPUT_DIR="$R/train/clean17_vggt_5000" \
  bash scripts/splat_pipeline/train_splatfacto.sh "$R/datasets/clean17" \
  --max-steps 5000 --eval-mode interval

# Metrics and renders
ns-eval --load-config <run>/config.yml \
  --output-path "$R/eval/clean17_vggt_5000.json" \
  --render-output-path "$R/renders/clean17_5000"
```

COLMAP baseline: `run_colmap_variants.py exhaustive|sequential` in the runtime
root, using `pycolmap` from the `nerfstudio` env.

## Checks

- `python3 -m pytest -q godot_walk/scripts`: **1935 passed, 5 skipped, 96
  subtests** (baseline 1927 + 8 new CPU tests).
- `python3 godot_walk/scripts/version_table.py check`: exit 0, 44 entries, no
  failures.
- `python3 godot_walk/scripts/module_chain_versions.py check`: exit 0,
  `valid: true`.
- `python3 godot_walk/scripts/library_upgrade.py postcheck`: exit 0.
- `ruff check` and `ruff format --check` on the three new files: clean.

No frozen files, room catalog or source ledgers were edited. The only tracked
additions are the three scripts and this report plus `metrics.json`.

## Limitations

- One clip, one GPU, one short (5 k-step) training budget. PSNR/SSIM are
  measured on three frames from the same 17-frame capture; the poses for those
  frames were estimated from the full set, as in normal novel-view synthesis.
- No ground-truth geometry: VGGT pose accuracy is not measured against a
  surveyed reference. The reprojection check only verifies internal consistency.
- VGGT scale is arbitrary; no Godot alignment or collision was attempted.
- The COLMAP route has no held-out comparison because it registers only two
  views. Its 13.8 dB is a training-view fit, not a quality score.
- The FreeView-retained distractor was rescaled to the common 1920×1080 size to
  satisfy nerfstudio's dataloader; the original 2525×2527 frame produced a
  harder, slightly worse export (the original reprojection p95 was 0.61 px).
