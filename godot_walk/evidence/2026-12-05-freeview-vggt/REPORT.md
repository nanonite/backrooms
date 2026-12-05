# #345 FreeView (arXiv 2610.33656) + VGGT/pi3 as COLMAP replacement or guide

Date: 2026-12-05. Research only: no model run, no weights downloaded, no package installed.
Only GitHub metadata and READMEs were fetched (urllib, generic User-Agent, no credentials).

## Verdict: PILOT (recreate FreeView on top of RobustVGGT code)

FreeView itself has no code link in the paper text and no repository found (web search and
GitHub). Its direct predecessor RobustVGGT has official code, and FreeView is a small
addition to it. Recreating FreeView is a modest task; the real risk is 12 GB VRAM, not code.

## What exists

| Piece | Status | License / notes |
|-------|--------|-----------------|
| FreeView (2610.33656) | paper only; no repo found | Kookmin Univ.; training-free filter in front of VGGT/pi3 |
| RobustVGGT (cvlab-kaist/RobustVGGT) | official code, CVPR'26, last push 2026-02-22 | no SPDX license reported by GitHub (must read LICENSE before reuse); demo inference only, evaluation code not released; torch 2.5.1 + CUDA 12.1 |
| VGGT (facebookresearch/vggt) | code + weights | custom "VGGT License" (Meta, v1 2025-07-29, with Acceptable Use Policy); original weights facebook/VGGT-1B reported CC-BY-NC-4.0 elsewhere; a separate commercial checkpoint exists. Non-commercial research use is fine here but must be confirmed from LICENSE.txt and the model card |
| pi3 (yyfz/Pi3) | code + weights (Pi3, Pi3X on Hugging Face) | GitHub reports BSD-3-Clause for the repo; README says dual-licensed by component (read it before use) |

## Local evidence (the important finding)

`godot_walk/evidence/2026-10-05-e2e-gate/` already tried VGGT on this machine:
- VGGT is installed at `$HOME/vggt` with a 5.0 GB `model.pt` in the torch hub cache.
- VGGT hit CUDA out of memory at Stage B on 12 GiB (peak GPU 11,757 MiB for room_large
  with 50 frames; 11,805 MiB for corridor_x with 31 frames).
- GLOMAP was absent and its install failed; COLMAP 3.10 and gsplat 1.4.0 exist in conda
  env nerfstudio; brush-cli was unusable (no wgpu adapter).
So any pilot must stay well under 31 frames per pass, use bf16/fp16, and may need chunking.
Issue #210 also noted VGGT late-layer features as a relevance signal.

## What FreeView adds over RobustVGGT (to recreate)

1. Reference selection by collection-level consensus (RobustVGGT needs a clean reference).
2. Adaptive per-collection rejection threshold (RobustVGGT uses a fixed one: 0.05 for the
   attention variant, 0.65 for the feature variant).
3. Combines a visual cue (DINOv2) and a geometric cue from the backbone; a view is
   rejected only when both reject it.
Reference numbers come from the RobustVGGT page and the FreeView text; I did not verify them.

## Pilot plan (needs operator go-ahead; GPU)

1. Clean set: 12-20 overlapping frames from video-51abd379f94b8f84 (corridor_corner).
2. Distractors: 4-8 frames from unrelated registered sources, labelled as distractors.
3. Run (a) VGGT alone, (b) RobustVGGT filtering, (c) recreated FreeView filtering, in bf16,
   one process at a time under the existing RAM/VRAM guard; record peak VRAM and time.
4. Metrics: distractor rejection, clean-view retention, pose agreement against COLMAP where
   COLMAP succeeds on the same frames.
5. Only if (4) passes, export poses + points for gsplat and compare splat quality. The paper
   reports pose recall and filtering, not splat quality, so "better splat" is untested.

## Risks

- 12 GB VRAM (see Oct OOM). Mitigations: fewer frames, bf16, chunked inference, pi3 as alternative.
- RobustVGGT license unknown; recreate rather than copy if it cannot be reused.
- The curated picture sets (#341) are non-overlapping and are not valid inputs here.
- VGGT camera output is feed-forward and may be less accurate than a converged COLMAP;
  the hypothesis that it is easier to get working than tuned COLMAP is unproven.
