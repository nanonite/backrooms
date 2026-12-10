# #391 — Texture resolution research: pointer

Date: 2026-12-10. Attempt 1/20. **Non-commercial research only.**

Status: **stub.** This directory carries no experiment, capture, room or ledger.
The deliverable is the research note:

* [`docs/research/issue-391-texture-resolution.md`](../../../docs/research/issue-391-texture-resolution.md)

## What the note contains

* **Verdict.** The measured-loft wall is not short of a high-resolution source;
  it uses **0.39 unique source px per output texel** because its swatch is a
  100×160 px crop (1.7 % of one 1280×720 frame) enlarged 2.56x. Multi-frame
  projection onto the existing loft, sampling at 1.0 source px per texel at the
  shipped 108.8 px/m, is the only route that closes that without inventing
  detail. Multi-frame SR is a ~2x second-order lever; single-image SR,
  panorama SR, procedural and inpainting are invented detail on the #386
  metric; the 512×256 Hunyuan panorama stays a style/colour reference.
* **Licences** (mvs-texturing BSD-3, COLMAP BSD-3, xatlas MIT, OpenMVS
  AGPL-3.0, Real-ESRGAN BSD-3, SwinIR/BasicVSR++ Apache-2.0, SphereSR
  unlicensed) and **GPU fit** on the 12 GB card (with the BasicVSR++ 1080p
  memory arithmetic that rules it out untiled).
* **Acceptance metric** reusing #386's `high_frequency_metrics`:
  `unique_source_px_per_output_texel ≥ 1.0` on both axes, and
  `hf_explained_fraction ≥ 0.639` — the measured #386 480-rung value for a
  source that genuinely meets the sheet density — with the energy ratio held
  in [0.8, 1.3]. A leave-one-view-out variant gives a field metric where no
  truth exists.
* **What the downloaded ground truth can validate:**
  `/mnt/sharedOs/backrooms-track-a-runtime/resolution-ladder/` holds seven CC0
  8192² stills (controlled truth, can score the metric exactly), ten #386
  rungs, 52 recovered sheets (the exact baselines to beat), and four 1080p
  h264 clips (two of them — `paradise-cave-vietnam`, CC BY-NC-SA, and
  `les-dessous-de-la-defense`, Public Domain Dedication — unused by #386).
  It cannot validate the real canyon wall's absolute px/m, the generated
  panorama, or a 4K capture.
* **Smallest experiment.** Zero downloads, zero installs, CPU only, no room
  edits: a 4.8 m × 4.8 m wall patch at 108.8 px/m (512²), with step 0 a
  pose/px-m diagnostic that can falsify the route before any code is written.

## Guardrails observed

No catalog entry, frozen file (`catalog.json`, `scripts/player.gd`,
`project.godot`, `scenes/player.tscn`, `MATERIAL_LANGUAGE.md`), library room or
material contract was edited. No asset, weight or package was downloaded or
installed. No Hunyuan, VGGT, MoGe, super-resolution or inpainting run was made.
No LiDAR or cave-survey route is proposed. `docs/research/issue-390-360-stitching.md`
and its evidence directory were not touched.

`registration_accepted=false`, `scale_calibrated=false`,
`operator_approved=false` — this is research, not an admitted room.
