# #392 — Capture-to-texture plan: pointer

Date: 2026-12-10. Attempt 1/20. **Non-commercial research only.**

Status: **stub.** This directory carries no experiment, capture, room or ledger.
The deliverable is the research note:

* [`docs/research/issue-392-capture-to-texture-plan.md`](../../../docs/research/issue-392-capture-to-texture-plan.md)

## What the note contains

* **Verdict.** One route: 12–16 stationary 2:1 panoramas along 5–7 m → spherical
  or rig SfM → the existing #378–#385 loft spec → multi-frame projection onto
  the loft's own triangles → per-surface PSX palette → compositor. Six stages,
  ten gates; the first three (capture, retained pixels, poses) can stop the
  route before any blending code is written.
* **Why it is a merge of #390 and #391.** #390 supplies the capture protocol,
  the three SfM arms, the pose/scale gates and the translated-panorama
  requirement (one sphere has zero stereo baseline). #391 supplies the density
  target (1.0 unique source px per output texel at 108.8 px/m), the projection
  method (Waechter/MeshTextureMapping), and the three texture gates.
* **Acceptance metrics** reuse the #386 ladder: M1
  `unique_source_px_per_output_texel ≥ 1.0` on both axes; M2
  `hf_explained_fraction ≥ 0.639` with energy ratio in [0.8, 1.3]; M3
  leave-one-out ≥2× the single-frame arm; M4 nine-pose frame correlation
  ≥0.915 versus `gt8k` (a saturating sanity check, not the acceptance
  criterion).
* **Station contract, both dialects.** `general_loft_mesh.gd` takes
  `waist_half_width_m` and `ceiling_height_m`; the canyon `loft_mesh.gd` takes
  full `waist_width_m`/`upper_width_m` and `authored_wall_height_m`. Copying one
  into the other halves or doubles the corridor — the note makes the round-trip
  fixture a required step.
* **GPU/licence fit.** 12.28 GB card, 8 GiB floor, 11.41 GB free measured; the
  plan is CPU except an optional serial dense stage (measured 11,441 MiB peak in
  #376 leaves <1 GB). Only one software authorization is needed: PyCOLMAP
  4.2.1 cp312 wheel, 38,191,187 B, BSD-3-Clause. COLMAP 4.2.1 has a
  `mesh_texturer` CLI but no Linux release binary; OpenMVS (AGPL-3.0) is
  avoided.
* **Smallest experiment.** One new operator-owned 1080p+ 12–16 station corridor
  capture, zero network transfer, with a zero-authorization fallback on the
  already-local 1080p slot-canyon clip that tests stages C–F only.
* **Candid limits.** No translated 360 SfM run and no projection/fusion code
  exists in the repo; all capture sources are 720p; the hall's generated
  512 × 256 panorama cannot be fixed by projection; stitch seams at the poles
  and handheld exposure drift are unquantified.

## Guardrails observed

No catalog entry, frozen file (`catalog.json`, `scripts/player.gd`,
`project.godot`, `scenes/player.tscn`, `MATERIAL_LANGUAGE.md`), library room or
material contract was edited. No capture, reconstruction, model inference,
asset, weight or package was downloaded or installed. No LiDAR or cave-survey
route is proposed. `docs/research/issue-390-360-stitching.md`,
`docs/research/issue-391-texture-resolution.md` and their evidence directories
were not touched.

`registration_accepted=false`, `scale_calibrated=false`,
`operator_approved=false` — this is research, not an admitted room.
