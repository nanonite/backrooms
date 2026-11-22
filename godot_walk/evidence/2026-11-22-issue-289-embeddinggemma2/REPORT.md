# Issue #289 — EmbeddingGemma 2 feasibility spike for room and aesthetic classification

Worker spike, 2026-11-22. Chainlink task 289, attempt 1/20.

Status: **computed feasibility evidence only**. No training, no fine-tuning, no
catalog admission, no gating, no push, no issue close. The operator still walks
and approves each map. Every numeric result below comes from the files in this
folder; none of them is an aesthetic verdict.

## 1. What was verified before using the model

Read first, and recorded in [`model_card_facts.md`](model_card_facts.md):

- <https://huggingface.co/google/embeddinggemma-2>
- <https://huggingface.co/docs/transformers/main/en/model_doc/embedding_gemma2>

Key corrections to the issue text:

- The model is **real and runnable here**: `google/embeddinggemma-2`, snapshot
  `f9972ac22e696a105c482202646979e33e4b5a1e`, `model.safetensors` 1.49 GB,
  ungated, **Apache 2.0**.
- **270M is not a second checkpoint.** It is the same 740M checkpoint with the
  vision and audio towers disabled (`vision_config=None`, `audio_config=None`).
  Effective sizes: text 270M, text+image 440M, text+audio 570M, full 740M.
- Inputs verified: text (8,192 tokens), images (280 soft tokens each by default,
  configurable 70/140/280/560/1120), video (1 fps, 32 frames and 140 tokens per
  frame by default), audio (mono 16 kHz, 25 tokens/s, ~327 s ceiling), and
  interleaved mixtures. Output is 768-d, MRL-truncatable to 512/256/128.
- Precision: **bf16 or fp32, never fp16** (the card says fp16 can return NaN or
  silently degraded embeddings). This run used bf16.

Measured locally: 744.37M parameters, weights 1.49 GB, CUDA resident at bf16.

## 2. Environment and resource guard

| Item | Value |
|---|---|
| GPU | NVIDIA GeForce RTX 4070 Ti, 11.591 GiB total |
| Guard | `scripts/splat_pipeline/resource_budget.py` `VRAM_HEADROOM_FRACTION=0.20` |
| Free before load | 10.314 GiB; usable after 20% headroom **8.251 GiB** |
| Required for this spike | 4.0 GiB (weights + towers + CUDA context) |
| Verdict | **pass** |
| Free after load | 8.910 GiB (76.9% of total still free) |
| Python / runtime | 3.12.3, torch 2.15.0+cu132, transformers 5.24.0, sentence-transformers 6.3.0 |

Receipt: [`resource/guard_receipt.json`](resource/guard_receipt.json);
versions: [`resource/runtime.json`](resource/runtime.json),
[`requirements.txt`](requirements.txt). `preflight_hardware.py` also exited 0
with CUDA PASS; its WebGPU FAIL is unrelated to this CUDA-only spike.

No other GPU job was running when the model loaded (about 1.1 GiB was already
held by the desktop). The load used about 1.4 GiB of additional VRAM.

## 3. Inputs actually embedded

Manifest: [`manifest.json`](manifest.json). All sources are existing repository
captures; no new Godot renders were made.

| Group | Modules | Captures | Basis |
|---|---:|---:|---|
| Operator-accepted | 8 | 34 | an `operator_review.json` or `*accepted*.json` says accepted |
| Task-designated accepted | 1 | 9 | `slot-canyon-courtyard-v2`, per the issue-289 direction; **no receipt file exists** |
| Pending review | 8 | 37 | no operator acceptance record found |
| **Total images** | **17** | **80** | |

Audio: 18 WAVs from #276 (walk, reverb on/off, synthetic tone+clip, spatial3d,
duplicates). Video: 9 four-second clips (5 corridor clips, 2 Antelope Canyon,
1 verdure found-footage, 1 Bill Viola). Spectrogram images: the 3 synthetic
ffmpeg renders from #280.

There are **no explicit operator-rejected rooms** in the repository. "Pending
review" is the contrast group here, not a rejection. That distinction matters
for every "rejected" number below.

Storage follows the one-versioned-JSON-per-module decision (#226):
[`embeddings/<module>.v1.json`](embeddings/) each carry model id, module id,
label, module text, one text vector and one vector per capture. Separate
`results/*.json` files hold the analyses.

## 4. Method

No model was trained. Each input was embedded with
`SentenceTransformer("google/embeddinggemma-2")`, bf16, mean pooling and L2
normalisation. Similarity is cosine. Classification is **zero-shot**:
nearest room centroid, nearest style centroid, or cosine to a text anchor.
"Drift" is `1 - cosine` between the same camera pose in two variants.

## 5. Image results

### 5.1 Nearest neighbours and style centroids

- Nearest other capture is the **same module** for 33/80 images (41.25%). It is
  the **same visual style** for 80% of images. The gap is caused by variant
  siblings: v1/v2/v3 canyon, v1/v2 chevron, v1/v2 industrial, v1/v2 snow.
- Leave-one-image-out **style** classification: **77.5% top-1, 100% top-3**,
  mean top-1 minus top-2 margin 0.068. All top-1 errors are
  `chevron-corridor` ↔ `chevron-cross-corridor`, which are near-identical
  yellow chevron rooms.
- Leave-one-module-out **exact module/version** classification: **0% top-1,
  0% top-3**. This is expected and is a finding: the embedding encodes the
  room style, not which variant of that room it is. Do not use it to identify
  a version.

Files: [`results/nearest_neighbours.json`](results/nearest_neighbours.json),
[`results/styles.json`](results/styles.json),
[`results/centroids.json`](results/centroids.json).

### 5.2 Accepted versus pending is not a quality signal

Two binary tests, rank AUC:

| Positive set | Image-level AUC | Module-level AUC | Reading |
|---|---:|---:|---|
| Accepted including task-designated v2 | **0.209** | **0.319** | worse than chance |
| Operator-accepted only | **0.189** | **0.278** | worse than chance |

The direction is inverted: pending variants are often *closer* to accepted-room
centroids because they are variants of accepted rooms. The accepted set also
mixes seven visually different styles, so a single "accepted centroid" is not a
coherent visual class.

Aesthetic text anchors agree. Mean cosine differences
(accepted minus pending) were all tiny:

| Anchor | Accepted − pending |
|---|---:|
| warm natural cinematic | +0.003 |
| flat blocky game texture | −0.003 |
| bright sterile fluorescent | −0.006 |
| dark claustrophobic | −0.002 |
| outdoor open sky | −0.003 |
| repetitive industrial | −0.012 |

**Do not use zero-shot EmbeddingGemma 2 as an aesthetic quality gate.**

File: [`results/quality_separation.json`](results/quality_separation.json),
[`results/text_anchors.json`](results/text_anchors.json).

### 5.3 Text anchors

Seven hand-written style anchors, e.g. "a sunlit slot canyon with orange
sandstone walls and a narrow strip of sky" and "a wooden hall with tall sash
windows and green foliage outside".

- Module-centroid top-1: **82.35% (14/17)**.
- Image-level top-1: **75% (60/80)**.
- Mean top-1 margin is only **0.021** (minimum 0.00024). The correct anchor
  usually wins, but often by a hair.

Failures:

- One `chevron-corridor-v1` source was classified as `chevron-cross-corridor`.
- One `chevron-cross-corridor-v2` was classified as `chevron-corridor`.
- `wooden-verdure-hall-v1` scored **0.685** for its own anchor, just behind
  `chevron-cross-corridor` at **0.700** and `chevron-corridor` at **0.698**.
  The room's render is dark red/brown wood; the text anchor's "green foliage"
  is a weak visual cue at capture scale.

### 5.4 Module/provenance text does not retrieve its own images

Each module's adaptation-candidate text (source video, crop roles, rationale)
was embedded and compared with all room image centroids.

- Own-centroid top-1: **3/17 (17.65%)**.
- Rank of own centroid was typically 9–11 for chevron, verdure and nested
  corridor; canyon and industrial did better.

This is a negative result for using provenance prose alone as a retrieval key.
Provenance text is useful metadata, not a substitute for image embeddings.

## 6. Drift score for generated variants

Matched camera poses only. Raw drift is `1 - cosine`, so 0 is identical.

| Pair | Poses | Mean drift | Max drift |
|---|---:|---:|---:|
| canyon v1 → v2 | 4 | 0.01341 | 0.01927 |
| canyon v1 → v3 | 4 | 0.01972 | 0.04085 |
| **canyon v2 → v3** | **9** | **0.00512** | **0.01504** |

Context:

- Within-module mean pairwise distance is 0.093 (v1), 0.072 (v2), 0.070 (v3)
  — i.e. different views inside one room differ far more than the v2→v3 pose
  drift.
- v2's nearest other room centroid is **v3** (cosine 0.99864), and v3's nearest
  is **v2**. No other room is closer.
- Mean v2-to-other-room-centroid distance is 0.13675, so normalized v2→v3
  drift is **0.0374** (3.7% of a cross-room move).

**Proposed, provisional drift bands (operator review only, not a gate):**

- local variant, no flag: matched-pose mean < 0.02 **and** max < 0.05;
- review: mean ≥ 0.02 or max ≥ 0.05;
- room-scale change candidate: mean ≥ 0.10.

The observed v2→v3 and v1→v2 pairs sit inside the "local variant" band. These
bands are based on one room family and must be recalibrated after more variants.

File: [`results/drift.json`](results/drift.json). Visual check:
[`captures/contact_sheet_canyon_drift.png`](captures/contact_sheet_canyon_drift.png).

## 7. Audio versus the #276/#280 spectrogram comparison

18 clips, 153 pairs. Three distance views: model embedding cosine distance,
model-free log-spectrum cosine distance from the same WAV, and the #276
measurement Euclidean distance (peak dBFS, RMS dBFS, spectral centroid).

| Rank correlation across pairs | ρ |
|---|---:|
| Embedding vs log-spectrum | **0.6835** |
| Embedding vs #276 measurement | **0.6391** |
| Log-spectrum vs #276 measurement | **0.7710** |

The model-free comparison is the strongest of the three. Focused pairs:

| Pair type | Embedding distance | Log-spectrum distance |
|---|---:|---:|
| Reverb on vs reverb off (4 pairs) | 0.0312 | 0.0176 |
| Synthetic tone+clip vs footsteps (32 pairs) | **0.1232** | **0.9491** |
| Byte-identical repeat captures | 0.0000 | 0.0000 |

The synthetic-vs-footsteps result is the important one: log-spectrum calls the
two sounds almost maximally different, while the audio embedding calls them
only 0.12 apart. The embedding compresses spectral difference heavily. The
reverb on/off difference is also visible but small in both.

The three #280 spectrogram **images** embedded to identical vectors (pairwise
distance 0.0), matching the identical WAVs. I viewed the production spectrogram
directly: 0–2 s harmonic tone bands near 900/1800 Hz, 2–4 s clipped broadband
energy up to Nyquist, 0–80 dB scale.

**Conclusion:** audio embeddings can **complement** semantic audio search
(speech/music/impact), but they **cannot replace** the #276 numeric
measurements and #280 spectrogram for reverb or acoustic tuning. Keep the
ffmpeg path as primary.

File: [`results/audio_comparison.json`](results/audio_comparison.json).

## 8. Video clips

Nine 4-second clips. The model accepted `{"video": path}` directly and used its
default sampling.

- Mean cosine between a whole-video embedding and the mean of four 1 fps frame
  embeddings: **0.9474**. The video encoder is effectively pooled frames.
- Antelope Canyon clips: nearest module is `slot-canyon-courtyard-v1`, rank 1
  for the expected canyon style, correct text anchor.
- The five Backrooms corridor clips cluster tightly (pairwise 0.006–0.011),
  nearest `chevron-corridor-v2`, and all choose the chevron anchor.
- The long verdure found-footage clip **fails** room identity: rank 11 for the
  verdure style, nearest `industrial-hall-panorama-v3`, chevron anchor. It is a
  multi-shot 581 s video, not a single-room capture, so a 4 s excerpt is not a
  fair single-room query.

**Use:** video input is technically practical for clip-level triage and
whole-walkthrough drift. Do not treat a multi-shot clip embedding as a room
identity. Default 1 fps / 32 frames is cheap on this GPU.

File: [`results/video_comparison.json`](results/video_comparison.json).

## 9. What I viewed

All **80 embedded captures** were assembled into four contact sheets and viewed,
not just passed to the model:
[accepted](captures/contact_sheet_accepted.png),
[task-designated v2](captures/contact_sheet_task_designated.png),
[pending](captures/contact_sheet_pending.png),
[canyon drift](captures/contact_sheet_canyon_drift.png).
The intake check found **0 blank images**. The production #280 spectrogram was
viewed separately.

Observations: all captures are valid **1152×648** renders with the position HUD
in the top-left. Accepted rooms are visually distinct (yellow chevron, orange
canyon, dark red wood/verdure with green windows, grey industrial, dark nested
corridor, bright snow garden). Pending captures are mostly the same rooms with
small changes; canyon v3 adds thin wall slats that are barely visible at walking
scale. Several industrial v1/v2 captures (`roof_grid`, `far_boundary`) are
overexposed/blurred; they remain valid images, but they are a capture-quality
confound, not a model result.

The four contact sheets and video-frame PNGs are under `captures/`, which the
repository's root `.gitignore` excludes (`godot_walk/evidence/**/*.png`). They
remain in the working tree for review; no image bytes are committed.

## 10. Recommendation

1. **No fine-tune and no linear probe yet.** 80 images / 17 modules / 7 styles,
   no explicit rejected set, and the accepted-vs-pending AUC is 0.21 image-level
   / 0.32 module-level (inverse).
   A probe would learn style or variant identity, not operator aesthetics.
   Revisit only with ≥200 independent room-level labels, ≥20 operator-rejected
   rooms, and group-aware splits by source video and room family. Try a frozen
   embedding + logistic regression before any finetune.
2. **Use zero-shot embeddings for ranking, not admission.** Style retrieval is
   useful (77.5% top-1, 100% top-3); exact version identity is not (0%).
   Text anchors are usable but low-margin; keep a human in the loop.
3. **Use the drift score as a variant monitor.** Report per-pose matched drift
   and the normalized score. The v2→v3 variant is local (mean 0.0051,
   normalized 0.037). Do not gate on it; flag for operator review using the
   provisional bands in §6.
4. **Keep #276/#280 audio measurement primary.** Audio embeddings are a
   semantic complement only. They compress the synthetic-vs-footsteps
   difference from 0.95 (log-spectrum) to 0.12.
5. **Video is viable for clip-level triage**, with the multi-shot caveat. It is
   not a room-identity tool.
6. **Do not use provenance text alone as a retrieval key** (17.65% own-centroid
   top-1). Pair it with image embeddings or metadata filters.

## 11. Limits and blockers

- No explicit operator-rejected rooms existed, so "rejected" was approximated
  by "pending review". This makes the quality AUC an upper-bound test that the
  model failed; it is not a fair accepted-vs-rejected benchmark.
- `slot-canyon-courtyard-v2` is called accepted in the operator direction but
  its candidate JSON still says `candidate_pending_review` and it has no
  acceptance receipt. It is reported separately throughout.
- Only one generated-variant family (canyon v1/v2/v3) supports the drift
  analysis. The drift bands are provisional.
- The model card and Transformers page were read on 2026-11-22. No weights were
  unavailable; nothing blocked the run.
- Some captures carry a HUD overlay and capture-quality problems; no attempt
  was made to crop or "improve" them, because that would change the input.

## 12. Checks and reproduction

```bash
# from this folder
PYTHON=/tmp/opencode/eg2-py312/bin/python ./run_all.sh
```

The scripts run in this order: unit tests, manifest, embeddings, contact sheets,
image metrics, video frames, video metrics, audio metrics. Exact environment:
[`requirements.txt`](requirements.txt).

Checks performed:

- `python -m unittest -v test_spike` → 12 passed.
- `python build_manifest.py` → 17 modules, 80 images, 18 audio, 9 videos,
  3 spectrograms.
- `python embed_all.py` → same counts, `vram_after=8.91 GiB`, guard pass.
- `python contact_sheets.py` → 80 images, 0 blank.
- `python compute_metrics.py`, `audio_metrics.py`, `video_metrics.py` → wrote
  the JSON files cited above.
- `git status --porcelain` → only
  `godot_walk/evidence/2026-11-22-issue-289-embeddinggemma2/` is new.
- No frozen or hash-pinned file was edited: `scripts/player.gd`,
  `project.godot`, library room scenes, `room_catalog/catalog.json`,
  `MATERIAL_LANGUAGE.md`, `PALETTES.md` are unchanged. No catalog entry, no
  gate, no training, no push, no issue close.
