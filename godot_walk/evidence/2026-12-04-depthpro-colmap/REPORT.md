# Depth Pro 2 focal prior vs default COLMAP intrinsics — pilot (Chainlink #340)

**Verdict: DROP.** On this 3-input pilot the focal prior does not meet the issue's
keep bar ("registers more images / reduces failures or reprojection error on at
least 2 of 3 inputs" under one fixed protocol). It rescues the stock mapper on
one input and a relaxed-threshold mapper on another, but it makes the third input
worse. Details and the one result worth revisiting are below.

- **Date:** 2026-12-04
- **Model:** `apple/DepthPro2-focal` (23,455,450 parameters, 93.84 MB focal head)
- **License:** Apple Machine Learning Research Model license — **research /
  non-commercial use only**. Weights were downloaded to the Hugging Face cache
  (`~/.cache/huggingface/hub/models--apple--DepthPro2-focal/...`), never into
  the repository. SHA-256 of `model.safetensors`:
  `8f567d1c97ff916137288668f6bd306ce2094da2e2b852b0e4539dbb139c8c86`.
  Nothing in this folder is derived from the weights; it contains numbers and
  scripts only.
- **Hardware:** RTX 4070 Ti 12 GB, driver 595.99.02.
- **COLMAP:** 3.10-dev with CUDA, `/home/goya/anaconda3/envs/nerfstudio/bin/colmap`.
- **Python:** separate uv environment at `tools/depthpro-colmap/` (torch
  2.9.1+cu126, timm 1.0.31, pycolmap 4.2.1). The hunyuan/nerfstudio envs were
  not modified. cu126 rather than cu124 because `depth_pro_2` requires
  torch>=2.7 and the cu124 wheel index stops at 2.6.0.

## 1. Inputs

| # | Clip | Images | Resolution | Ground truth |
|---|------|--------|------------|--------------|
| 1 | `corridor_corner` (`video-51abd379f94b8f84`) | 17 frames from the #337 quarter-second set | 1920×1080 | none (generated video) |
| 2 | `corridor_t` (`video-2671b32f256a4ee7`) | 17 frames from the existing #176 quarter-second set | 1920×1080 | none (generated video) |
| 3 | Mip-NeRF 360 `room` | 32 consecutive `images_4` frames, `DSCF4787`–`DSCF4818` | 779×519 | **f = 793.64 px** from `sparse/0` (PINHOLE fx 3172.529 at 3114 px wide, scaled by 779/3114) |

The Mip-NeRF 360 room data was already on disk at
`/home/goya/datasets/mipnerf360/room`; nothing was downloaded. Per the #338
report this is the only multi-view dataset already available locally.

The two corridor clips are short AI-generated pans. Their geometry is weak for
SfM: the camera mostly rotates and the wallpaper/ceiling are repetitive. This is
the reason the stock mapper registers 2–3 images regardless of intrinsics. That
is a property of the inputs, not of the focal prior.

## 2. Focal estimates

Per-frame estimates are in `results.json` (`clips.<clip>.per_frame`). Summary:

| Clip | frames | median f_px | median hFOV | per-frame f spread | stdev hFOV |
|------|--------|-------------|-------------|--------------------|------------|
| corridor_corner | 17 | 1229.2 | 74.99° | 1222.5–1319.5 px (7.89% of median) | 0.99° |
| corridor_t | 17 | 1228.8 | 74.99° | 1207.0–1232.1 px (2.04%) | 0.34° |
| room | 32 | 643.4 | 62.12° | 575.4–727.9 px (23.72%) | 3.25° |

Observations:

- The two synthetic corridor clips give a stable ~75° horizontal FOV. The
  corridor_corner spread is one outlier frame (frame_0049, 71.1°); the other 16
  frames agree within ~1%.
- On the real room photos the estimator is much less stable (24% spread) and
  its median is **18.9% below the true focal** (643.4 vs 793.6 px). The prior is
  therefore useful as a starting point, not as a calibration.

## 3. COLMAP method

For each clip and each of three random seeds (`--random_seed 1/2/3`; the seed
drives SIFT matching RANSAC and mapper initial-pair choice), two arms:

- **default** — no intrinsic prior; COLMAP starts from `1.2 × max(W,H)`.
- **prior** — `SIMPLE_RADIAL` initialised with `f = median Depth Pro focal`,
  `cx,cy = W/2,H/2`, `k = 0`. COLMAP is still allowed to refine f, so this is an
  initial focal, not a hard constraint.

Each arm gets its own feature database (GPU SIFT, stock settings), exhaustive
matching (GPU), and a `colmap mapper` run. Two mapper protocols are reported:

- **strict** — stock thresholds.
- **relaxed** — `--Mapper.init_min_tri_angle 2 --Mapper.init_min_num_inliers 30
  --Mapper.abs_pose_min_num_inliers 15`, needed because the pan-only clips have
  almost no triangulation angle. This changes the mapper only, never the
  intrinsics handling, so the arm comparison stays fair.

Metrics come from the largest output sub-model; `registered_unique` is the union
of image names across all sub-models. A run is counted as a **failure** when it
registers fewer than half of the clip. All values below are the median of three
seeds with (min–max) where useful.

Why not GLOMAP: the repository's `pose_colmap.sh` uses GLOMAP, but the locally
built `glomap` binary crashes in `colmap::Reconstruction::Load` /
`IncrementalMapper::BeginReconstruction` on databases written by this COLMAP
3.10 in both the plain shell and `nix develop`. The incremental `colmap mapper`
was used instead; it is the tool that exposes model splits, which the issue asks
about. This is an environment limitation, not a result about the focal prior.

## 4. Results

### corridor_corner (17 images, no ground-truth focal)

| Protocol | Arm | registered unique | best model | points | reproj px | converged f_px | failures |
|---|---|---|---|---|---|---|---|
| strict | default | 2 (2–2) | 2 | 89 | 0.258 | 6662.7 (3008–11889) | 3/3 |
| strict | prior | 2 (0–2) | 2 | 24.5 | 0.864 | 2062.8 | 3/3 |
| relaxed | default | **11 (2–12)** | 11 | 222 | 0.849 | 2007.8 | 1/3 |
| relaxed | prior | 2 (2–2) | 2 | 10 | 0.264 | 2483.2 | 3/3 |

**Prior is worse.** The default relaxed run builds an 11-image model on 2 of 3
seeds; the prior never exceeds 2. Neither is a plausible calibration: the
11-image default model converges to f≈2008 px, 63% above the prior estimate,
and only 222 points. The prior's more plausible focal appears to make the
rotation-only two-view geometry look planar, so the mapper refuses to
initialise. This is an honest negative, not a measurement artefact.

### corridor_t (17 images, no ground-truth focal)

| Protocol | Arm | registered unique | best model | points | reproj px | converged f_px | failures |
|---|---|---|---|---|---|---|---|
| strict | default | 2 (2–3) | 2 | 93 | 0.671 | 8824.5 | 3/3 |
| strict | prior | 2 (2–3) | 2 | 63 | 0.783 | 11373.5 | 3/3 |
| relaxed | default | 2 (2–3) | 2 | 277 | 0.342 | 6581.2 | 3/3 |
| relaxed | prior | **17 (17–17)** | 17 | 1433 | 0.627 | 1531.3 (1326–1690) | 0/3 |

**Prior is clearly better under relaxed thresholds**, and is the only
configuration that registers the whole clip. Converged focal is still not
tight (1326–1690 vs the 1229 prior), which reflects the weak baseline. Under
stock thresholds both arms fail.

### Mip-NeRF 360 room (32 images, true f = 793.64 px)

| Protocol | Arm | registered unique | best model | points | reproj px | converged f_px | failures |
|---|---|---|---|---|---|---|---|
| strict | default | 3 (2–20) | 3 | 327 | 0.422 | 2588.3 (1281–6220) | 2/3 |
| strict | prior | **32 (32–32)** | 17 | 2811 | 0.475 | 791.5 (790.9–791.7) | 0/3 |
| relaxed | default | 32 (32–32) | 17 | 2909 | 0.466 | 791.8 (790.9–792.0) | 0/3 |
| relaxed | prior | 32 (32–32) | 17 | 2867 | 0.470 | 791.1 (789.5–792.3) | 0/3 |

**Prior is clearly better under stock thresholds**: it registers the whole
subset on all three seeds and converges to within 0.3% of the true focal. The
default arm is unstable (2, 3 and 20 unique images across seeds) and its
converged focal is meaningless when it fails. With relaxed thresholds both arms
are equivalent — the default arm simply needed the lower initialisation bar.

The 32 images split into 17 + 15 sub-models in every successful run because
there is a capture gap between `DSCF4803` and `DSCF4804`; both arms split
identically, so this is not caused by the prior. All reported focal numbers
come from the 17-image model, which is the one that still spans 17 consecutive
views.

## 5. Decision table

Applying the issue's rule per protocol (a tie at equal registration is only
scored on reprojection error when both arms registered at least 80% of the
clip, to avoid rewarding 2-image degenerate models):

| Clip | strict: prior wins? | relaxed: prior wins? |
|------|---------------------|----------------------|
| corridor_corner | no (2 = 2, worse reproj) | **no (2 < 11)** |
| corridor_t | no (2 = 2, worse reproj) | **yes (17 > 2)** |
| room | **yes (32 > 3)** | no (32 = 32, same reproj) |

- Strict protocol: **1 of 3**.
- Relaxed protocol: **1 of 3**.
- No single fixed protocol reaches the 2-of-3 bar → **DROP** as an optional
  COLMAP pre-step.

There is one real signal worth recording for later: the prior *substitutes for*
lowering the mapper's triangulation thresholds. If the pipeline ever gains an
automatic relaxed-baseline fallback, the pair (Depth Pro prior + relaxed
thresholds) registers both corridor_t and room, i.e. 2 of 3. That is a
post-hoc combination, and corridor_corner still regresses, so it is not enough
to keep the pre-step now.

## 6. Limits (honest reading)

- Three inputs is a pilot, not proof. Two of them are generated pan-only clips
  where SfM is close to degenerate; only one has a known focal.
- Depth Pro's room estimate is 19% low and its per-frame spread on that clip is
  24%; it is a better initialisation than COLMAP's heuristic but it is not an
  accurate calibration. Corridor focal truth is unknown, so corridor results are
  about registration success, not focal accuracy.
- The relaxed protocol is a post-hoc addition needed to make the pan clips
  tractable. It is applied identically to both arms, but it is not the
  repository's stock pipeline.
- GLOMAP could not run in this environment (crash described above), so this is
  evidence about `colmap mapper`, not about the repo's GLOMAP stage.
- The optional metric-depth vs sparse-scale comparison was skipped: the focal
  checkpoint used here does not produce depth, and adding `DepthPro2-S/B` would
  have exceeded the time box without changing the focal decision.
- COLMAP 3.10 wrote short secondary sub-models that overlap the main model on
  the corridor clips (e.g. 2 images, then all 17). Metrics use the largest
  sub-model and the union of names; the overlap does not change the arm ranking.

## 7. Exact commands

Environment and weights (weights land only in the HF cache):

```bash
cd tools/depthpro-colmap && uv sync
uv run python -c 'from huggingface_hub import hf_hub_download; print(hf_hub_download("apple/DepthPro2-focal", "model.safetensors"))'
```

Inputs (all already on disk; no datasets downloaded):

```bash
mkdir -p /tmp/depthpro340/clips/{corridor_corner,corridor_t,room}
cp godot_walk/source_library/sources/video-51abd379f94b8f84/frames/issue337-quarter-s-a/frame_*.png /tmp/depthpro340/clips/corridor_corner/
cp godot_walk/source_library/sources/video-2671b32f256a4ee7/frames/issue176-quarter-s-a/frame_*.png /tmp/depthpro340/clips/corridor_t/
python3 - <<'EOF'
import glob, shutil
files = sorted(glob.glob('/home/goya/datasets/mipnerf360/room/images_4/*'))
for path in files[120:152]:          # DSCF4787..DSCF4818
    shutil.copy2(path, '/tmp/depthpro340/clips/room/')
EOF
```

Focal estimation (one per clip):

```bash
uv run --project tools/depthpro-colmap python \
  godot_walk/evidence/2026-12-04-depthpro-colmap/estimate_focal.py \
  --images /tmp/depthpro340/clips/corridor_corner \
  --out /tmp/depthpro340/focal_corridor_corner.json
```

The three priors used were 1229.225254 (corridor_corner), 1228.787663
(corridor_t) and 643.361896 (room).

COLMAP matrix (3 clips × 3 seeds; each invocation runs both arms × both
protocols):

```bash
for seed in 1 2 3; do
  uv run --project tools/depthpro-colmap python \
    godot_walk/evidence/2026-12-04-depthpro-colmap/run_colmap.py \
    --clip corridor_corner --images /tmp/depthpro340/clips/corridor_corner \
    --prior-focal 1229.225254 --workdir /tmp/depthpro340/colmap/corridor_corner \
    --seed "$seed"
  # repeat with corridor_t/1228.787663 and room/643.361896
done
```

Aggregation:

```bash
uv run --project tools/depthpro-colmap python \
  godot_walk/evidence/2026-12-04-depthpro-colmap/analyze.py \
  --workdir /tmp/depthpro340 \
  --out godot_walk/evidence/2026-12-04-depthpro-colmap/results.json
```

The underlying COLMAP commands for each arm are logged verbatim in
`commands.jsonl` under each seed directory, e.g.:

```bash
colmap feature_extractor --database_path <arm>/database.db --image_path <clip> \
  --ImageReader.single_camera 1 --ImageReader.camera_model SIMPLE_RADIAL \
  --SiftExtraction.use_gpu 1 [--ImageReader.camera_params "F,CX,CY,0"]
colmap exhaustive_matcher --database_path <arm>/database.db \
  --SiftMatching.use_gpu 1 --random_seed <seed>
colmap mapper --database_path <arm>/database.db --image_path <clip> \
  --output_path <arm>/sparse --random_seed <seed> [relaxed flags]
```

## 8. Files

- `REPORT.md` — this report.
- `results.json` — per-frame focal estimates, per-seed COLMAP metrics, decision.
- `estimate_focal.py`, `run_colmap.py`, `analyze.py` — the scripts above.
- `tools/depthpro-colmap/{pyproject.toml,uv.lock}` — pinned environment.

No weights, no derived model files, and no changes to catalog, events,
receipts, or frozen files.
