# #346 FreeView pilot on RobustVGGT: VGGT vs filtered VGGT on corridor_corner + distractors

Date: 2026-12-05. Attempt 1/20. Parent: #345 (`2026-12-05-freeview-vggt`, verdict PILOT).
Non-commercial research only. No splat export was attempted.

## Verdict: PILOT PASS (mechanism reproduced; filtering benefit is real but coupling-limited)

The delivered FreeView algorithm (consensus reference + per-collection Otsu threshold +
DINOv2/VGGT dual-cue AND rejection) runs end to end on the local 12 GiB GPU and is
covered by GPU-free unit tests. Two findings change the recommended next step:

1. **The `reject only when both cues reject` rule leaks near-distractors.** On the pilot
   collection FreeView keeps all 17 clean frames (0 false rejections) but rejects only
   5 of 6 distractors. The single leaked frame is the visually closest one, and one
   leaked frame leaves translation-direction error at 16.78° — about half the unfiltered
   31.96°, but far from the 0° achieved by full rejection. A fixed RobustVGGT threshold
   rejected 6/6 on the same feature pass.
2. **Reference selection matters more than the threshold in this set.** With a
   distractor forced as the reference, the fixed 0.4 threshold rejected 0 of 6
   distractors (all robust scores stayed above 0.424). FreeView's consensus reference
   was a clean frame (`clean_15_frame_0091.png`) and behaved correctly, which supports
   the paper's premise.

Because COLMAP reconstructed only 2 of the 17 clean frames (no good initial pair), pose
agreement could not be measured against COLMAP. It was measured against VGGT clean-only
poses as the oracle instead; that is a distractor-corruption measure, not absolute
accuracy.

## Environment and pre-run gate

`run_freeview_vggt_pilot.py precheck` (twice, before and after the runs) reported:

| Resource | Value | Gate |
|----------|-------|------|
| RAM available incl. reclaimable ZFS ARC | 45.44 GiB (19.74 GiB MemAvailable + 25.70 GiB reclaimable ARC) | ≥ 32 GiB PASS |
| VRAM free | 10.33–10.36 GiB of 11.99 GiB (RTX 4070 Ti) | ≥ 8 GiB PASS |
| GPU process model | one VGGT process at a time | followed |

No earlyoom kill occurred. bf16 autocast was used for every VGGT and DINOv2 pass.
The dense point/depth heads were intentionally not run because the task forbids
splat export; pose-only VGGT is enough for the filtering and pose comparison.

## Cloned repositories, licenses, weights

Runtime root: `/mnt/sharedOs/backrooms-track-a-runtime/freeview-pilot/` (outside the repo).
Code was never run with a downloaded directory as cwd; every GPU/CPU entry point that
reads untrusted images was run as `python -I` with an explicit `sys.path` insert.

| Repo | Commit | License finding | Used |
|------|--------|-----------------|------|
| `cvlab-kaist/RobustVGGT` | `a1dd6310…` | **no LICENSE file, GitHub reports no SPDX license** | read-only (README + algorithm); no code copied/imported/executed |
| `yyfz/Pi3` | `main` 2026-11-18 | **BSD-3-Clause** (`LICENSE`) | cloned, not executed |
| VGGT (`build/vggt`, symlinked to `$HOME/vggt`) | local checkout | **VGGT License v1 (2025-07-29)** | executed |
| `facebook/dinov2-base` | snapshot `f9e44c81…` | Apache-2.0 model card | executed |

Weights: reused `$HOME/.cache/torch/hub/checkpoints/model.pt` (5.0 GB, already local).
Downloaded only DINOv2-base, 346,345,912 bytes (0.35 GB), below the 2 GB stop rule.
`$HOME/vggt` did not exist despite the editable install pointing there; a symlink
`$HOME/vggt -> <repo>/build/vggt` restored the documented path. Full notes:
`freeview-pilot/LICENSES.md`.

## Input set

Built from registered sources only; ledgers, catalog and source events were not modified.

- 17 scene frames: `video-51abd379f94b8f84` (corridor_corner), batch
  `issue337-quarter-s-a`, 1920×1080, zero-based indices 0, 6, …, 96.
- 6 labelled distractor frames from three other registered sources:
  `video-ccf9722164a0bdc8` (2), `video-d92fc1fa764aa3a2` (2),
  `picture-set-3f7997fe558284d3` (2).
- 23 frames total, copied to `freeview-pilot/inputs/collection/`; SHA-256 and role per
  frame in `freeview-pilot/inputs/manifest.json`. The 17 clean frames were also placed
  in `inputs/clean_only/` and the two retained sets in `inputs/robust_retained/` and
  `inputs/freeview_retained/`.

## Implementation

New files (both under `godot_walk/scripts/`):

- `freeview_vggt_filter.py` — GPU-free scoring contract:
  - consensus reference: `K = max(3, N // 3)`, mean top-K DINOv2 cosine;
  - per-collection Otsu boundary (`adaptive_threshold`) with a class-separation guard;
  - appearance relevance from DINOv2 CLS, geometry relevance from L2-normalised mean
    VGGT patch tokens (paper Eq. 8);
  - `decide_views` rejects a view only when both cues fall below their own thresholds;
  - RobustVGGT fixed-threshold baseline (`evaluate_robust`);
  - role-aware retention/rejection metrics.
- `run_freeview_vggt_pilot.py` — `precheck`, `features`, `evaluate`, `poses` commands.
  `features` reorders the collection so the DINOv2 consensus reference is input 0 before
  the VGGT pass, and optionally chunks long collections with the reference prepended.
- `test_freeview_vggt_filter.py` — 19 GPU-free tests (2 subtests), covering K, tie-break,
  descriptor normalisation, Otsu behaviour (including the low-explained-variance case that
  the old seed-review floor suppressed), dual-cue truth table, reference preservation,
  end-to-end synthetic collection and the RobustVGGT baseline.

One intentional divergence from `freeview_consensus.adaptive_relevance_boundary`: that
function also requires Otsu explained variance ≥ 0.85. On this 23-view collection the
appearance split scored 0.79, so FreeView rejected nothing (0/6). FreeView now uses the
same Otsu objective with only a minimum class-separation guard (0.15), which is what the
paper specifies; the seed-review tooling is unchanged.

## GPU runs

All commands ran with `python -I`, `HF_HUB_OFFLINE=1`, bf16 and one process at a time.
Peak VRAM is per process; `elapsed` covers model work, not weight loading.

| Run | Frames | Peak VRAM | Elapsed | Result |
|-----|--------|-----------|---------|--------|
| (a) VGGT features, mixed set (consensus ref) | 23 | 7,258 MiB (7.09 GiB) | 10.99 s | fits |
| (a) VGGT camera poses, mixed set | 23 | 8,083 MiB (7.89 GiB) | 3.46 s | fits, no OOM |
| (a) VGGT camera poses, clean-only oracle | 17 | 7,547 MiB (7.37 GiB) | 2.43 s | fits |
| (b) RobustVGGT fixed-0.4 features, clean ref | 23 | 7,258 MiB | 10.99–12.11 s | rejected 6/6 |
| (c) FreeView features (DINOv2 + VGGT) | 23 | 7,258 MiB | 10.99 s | rejected 5/6 |
| reference sensitivity: RobustVGGT, distractor ref | 23 | 7,258 MiB | 27.45 s | rejected 0/6 |
| (a) VGGT features, chunked 8+8+7 (diagnostic) | 23 | 6,390 MiB (6.24 GiB) | 35.37 s | rejected 0/6 |

No 12 GiB OOM occurred, so the “reduce frames / chunk / pi3” fallback was not needed.
Chunking was still exercised as a fallback check: it lowers peak VRAM but removes the
cross-view global attention that makes the geometry cue discriminative, so the chunked
FreeView run rejected nothing. Chunking is a last resort, not a normal mode.
The earlier Stage B OOM used the full point+depth demo; pose/feature-only VGGT at bf16
fits 23 frames here.

### Filtering metrics

| Rule | Reference | Scene kept | Distractors rejected | False rejections |
|------|-----------|-----------|----------------------|------------------|
| RobustVGGT fixed 0.4 (feature cue) | consensus clean frame | 17/17 (100%) | 6/6 (100%) | 0 |
| RobustVGGT fixed 0.4 | first frame (`clean_00`, clean) | 17/17 | 6/6 | 0 |
| RobustVGGT fixed 0.4 | **distractor_04** | 17/17 | **0/6** | 0 |
| FreeView dual-cue | consensus `clean_15_frame_0091` | 17/17 (100%) | 5/6 (83.3%) | 0 |

FreeView thresholds learned for this collection: appearance 0.5066, geometry 0.5207.
The leaked frame was `distractor_04_set-3f79_img_0001.jpg` (appearance 0.553 > threshold,
geometry −0.018 < threshold). A fixed appearance threshold of 0.65 would reject all six
distractors but also reject one clean view; FreeView chose the retention side of that
trade-off, as the paper predicts.

### Pose agreement (clean-only VGGT used as oracle because COLMAP failed)

Pairwise relative pose over the 17 common clean frames (136 pairs), comparing the
retained set's VGGT poses with clean-only VGGT poses:

| Input to VGGT | Rotation median | R recall @2°/5°/10° | Translation-direction median | T recall @5° |
|---------------|-----------------|---------------------|------------------------------|--------------|
| Mixed 23, no filtering | 0.985° | 86.8% / 100% / 100% | 31.96° | 2.2% |
| RobustVGGT retained 17 | 0.000° | 100% / 100% / 100% | 0.00° | 100% |
| FreeView retained 18 | 2.511° | 45.6% / 85.3% / 100% | 16.78° | 0.0% |

COLMAP 3.10 / pycolmap 0.6.1 on the 17 clean frames registered **2 images and 28
points** (`No good initial image pair found`); no usable reconstruction was produced, so
no COLMAP column is reported. This matches the parent report's note that COLMAP fails on
this clip. Log: `freeview-pilot/logs/colmap_clean17.log`.

## Interpretation

- VGGT is usable here as a pose/feature backbone: 23 frames at bf16 need ~7.3–8.1 GiB,
  well under 12 GiB, when only the aggregator and camera head run.
- RobustVGGT's fixed threshold is excellent on this collection **when the reference is
  clean**, and useless when it is not. FreeView's consensus reference fixes the second
  failure mode.
- FreeView's dual-cue AND rule is the weak point on a set where one distractor is
  moderately similar: the geometry cue rejected it but the appearance cue did not, so it
  survived. One survivor is enough to inflate translation error substantially because
  VGGT's global attention is not robust to a single inconsistent view.
- The pilot therefore does not show FreeView beating RobustVGGT on this clip; it shows
  both mechanisms working, plus the exact trade-off the paper describes. A harder,
  near-distractor photo-tourism-style collection is needed before recommending FreeView
  for the pipeline.

## Artifacts

Runtime (not in git): `/mnt/sharedOs/backrooms-track-a-runtime/freeview-pilot/`

- `LICENSES.md`, `repos/{RobustVGGT,Pi3}`.
- `inputs/manifest.json`, `inputs/manifest_distractor_ref.json`, frame dirs.
- `outputs/full23_{consensus,firstref,distractorref}.npz` — DINOv2 + VGGT features.
- `outputs/full23_{robust,freeview}.json`, `outputs/full23_robust_{firstref,distractorref}.json`.
- `outputs/vggt_poses_{mixed23,clean17,robust,freeview}.npz`.
- `outputs/colmap_clean17/` (failed reconstruction), `logs/colmap_clean17.log`.
- `scripts/{run_colmap.py,compare_poses.py}`.

Reproduce (repo root):

```bash
python3 -I godot_walk/scripts/run_freeview_vggt_pilot.py precheck
P=/mnt/sharedOs/backrooms-track-a-runtime/freeview-pilot
HF_HUB_OFFLINE=1 /home/goya/anaconda3/envs/marker/bin/python -I \
  godot_walk/scripts/run_freeview_vggt_pilot.py features \
  --vggt-root build/vggt --model-path $HOME/.cache/torch/hub/checkpoints/model.pt \
  --dino-model-dir $HOME/.cache/huggingface/hub/models--facebook--dinov2-base/snapshots/f9e44c814b77203eaa57a6bdbbd535f21ede1415 \
  --images-dir $P/inputs/collection --manifest $P/inputs/manifest.json \
  --output $P/outputs/full23_consensus.npz
python3 -I godot_walk/scripts/run_freeview_vggt_pilot.py evaluate \
  --features $P/outputs/full23_consensus.npz --algorithm freeview \
  --output $P/outputs/full23_freeview.json
```

## Checks

- `python3 -m pytest -q godot_walk/scripts`: **1927 passed, 5 skipped, 96 subtests**
  (baseline before this change: 1908 passed, 5 skipped, 94 subtests).
- `python3 godot_walk/scripts/version_table.py check`: exit 0, no failures.
- `python3 godot_walk/scripts/module_chain_versions.py check`: exit 0, `valid: true`.
- `python3 godot_walk/scripts/library_upgrade.py postcheck`: exit 0, no failures.
- `ruff check` and `ruff format --check` on the three new files: clean.

Frozen seed-review files, the room catalog and all source events are unchanged; the only
new tracked paths are the three scripts and this report.

## Follow-ups (not done in #346)

1. Add a third, confidence-weighted cue or a hard veto for views with near-zero geometry
   relevance, so a single leaked near-distractor cannot survive the AND rule.
2. Re-run on a harder collection with distractors drawn from the same scene type
   (photo-tourism style), which is where the paper reports FreeView's advantage.
3. Measure against COLMAP on a clip where COLMAP actually reconstructs, or against a
   VGGT run with bundle adjustment, before any splat-quality claim.
4. Only after filtering passes on a harder set: export poses/depth and compare splats.
   That remains out of scope here.

## Operator note on the RobustVGGT license (2026-12-05)

The operator consulted counsel for the team: RobustVGGT defaults to the MIT license. The
repository root (GitHub contents API, 2026-12-05) has no LICENSE file and GitHub reports no
SPDX license, so MIT is recorded here on the operator's legal advice, not from a file in the
repository. The repo also vendors a `vggt/` directory, which stays under the VGGT License.
The pilot copied no RobustVGGT code, so the results are unaffected.
