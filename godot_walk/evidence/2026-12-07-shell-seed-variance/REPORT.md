# #371 — Shell seed variance: plain VGGT vs FreeView over five training seeds each

Date: 2026-12-07 (run finished 2026-12-08 UTC). Attempt 1/20. Inputs read: #368
(`2026-12-07-shell-generality/REPORT.md`), #358
(`2026-12-07-collision-shell/REPORT.md`), #357 and #355
(`2026-12-07-vggt-full/REPORT.md`). Non-commercial research only.

## Verdict

**The #355 route difference was training variance, not a filtering effect.** The
two #355 routes trained byte-identical input (the FreeView filter rejected 0 of
20 frames, and every staged frame and sparse-model file hashes the same). This
task retrained that input ten times — five seeds under the plain VGGT label and
the same five under the FreeView label — and **no draw walked**:

| # | Finding |
|---|---|
| 1 | **0 of 10 draws walked.** Five stopped at alignment (the splat's floor is not a sheet by the 8.0× density test); five authored a shell that passed 10/10 Python checks and 18/18 Godot load checks and then failed the as-built walk — outbound stops at 4.80–9.49 m, and one that passed outbound failed the boundary leg after 3.63 m. |
| 2 | **Outcomes do not separate by route; they scatter within each label.** Plain VGGT produced three alignment stops and two authored-but-unwalkable shells; FreeView produced two and three. Same seeds, same input, different stage of failure. |
| 3 | **The labels are statistically indistinguishable.** Mean PSNR 18.446 dB (plain) vs 18.422 dB (FreeView), a 0.0245 dB gap, against a 0.628 dB seed-to-seed spread inside a label — the seed spread is **25.6× the between-label gap**. SSIM behaves the same (0.4126 vs 0.4101, spread 0.0432). |
| 4 | **Same seed is not a repeat.** Four runs exist at the default seed 42 on this input — #355 plain VGGT, #355 FreeView, and this task's `vggt_seed42` and `vggt_freeview_seed42`. They produced four different splats (277 511, 276 715, 275 588, 276 982 Gaussians) and four different walks: stop at 5.80 m, pass, stop at 8.43 m, stop at 4.80 m. A seed does not make Splatfacto reproducible in this build. |
| 5 | **What to fix is the plan-to-walk gap**, not the filter and not the seed. A shell that passes all ten cell-level checks and the Godot gate still fails the capsule walk because plan clearance is measured on a 0.25 m lattice while the capsule collides with a 0.10 m voxel surface, and a one-voxel post (0.10 m, narrower than the 0.60 m capsule) is not a blocking face. Nothing else is filed. |

No frozen file was edited, no catalogue entry was written, no `layout_eligible`
flag changed, and no catalogue admission is proposed. The accepted corridor
battery is unchanged (rc 0, log byte-identical).

## 1. What was run

```bash
export PATH=$HOME/anaconda3/envs/nerfstudio/bin:$PATH

# #346 RAM/VRAM pre-check (passed: 10.29 GiB free VRAM, 21.82 GiB available RAM
# plus 25.04 GiB reclaimable ARC)
python3 godot_walk/scripts/splat_seed_stage.py precheck

python3 godot_walk/scripts/splat_seed_stage.py run \
  --source-route /mnt/sharedOs/backrooms-track-a-runtime/splat-full-extent/2026-12-07-vggt-full/chevron_cross_corridor_z/route.json \
  --run-id 2026-12-07-shell-seed-variance \
  --runtime-root /mnt/sharedOs/backrooms-track-a-runtime/splat-seed-variance \
  --seeds 42,101,202,303,404 --routes vggt,vggt_freeview --steps 5000 \
  --nerfstudio-bin $HOME/anaconda3/envs/nerfstudio/bin

python3 godot_walk/scripts/carry_splat_to_godot.py run \
  --route-runs /mnt/sharedOs/backrooms-track-a-runtime/splat-seed-variance/2026-12-07-shell-seed-variance \
  --run-id 2026-12-07-shell-seed-variance \
  --runtime-root /mnt/sharedOs/backrooms-track-a-runtime/splat-godot-seed-variance \
  --evidence-dir godot_walk/evidence/2026-12-07-shell-seed-variance \
  --author-shell --allow-no-opening --display :1 --force --no-events

python3 scripts/splat_pipeline/shell_generality.py summary \
  --verification godot_walk/evidence/2026-12-07-shell-seed-variance/godot_verification.json \
  --out godot_walk/evidence/2026-12-07-shell-seed-variance/shell_generality.json

python3 scripts/splat_pipeline/seed_variance.py summary \
  --verification godot_walk/evidence/2026-12-07-shell-seed-variance/godot_verification.json \
  --out godot_walk/evidence/2026-12-07-shell-seed-variance/seed_variance.json
```

`splat_seed_stage.py` is new in this task. It reuses the #355 route's retained
frame set and sparse model without re-exporting VGGT, refuses to run unless the
two labels' inputs hash the same, and retrains the same 5 000-step Splatfacto
budget with an explicit seed. `train_splatfacto.sh` gained a `--seed` flag that
sets both `--machine.seed` and `--pipeline.datamanager.train-cameras-sampling-seed`;
omitting it leaves nerfstudio's defaults (both 42) exactly as before.

## 2. The input really was identical

`input_evidence.json` records this before any training:

- FreeView rejected **0 of 20** frames (`rejected_frame_ids: []`).
- Both labels' staged frame sets have the same **20 PNG SHA-256 hashes**.
- Both labels' sparse models carry the same three files, byte for byte:
  `cameras.bin 4e34a0f12de9…`, `images.bin fa0bab6796c0…`,
  `points3D.bin 95d5036e8885…` (each label has its own export directory; the
  files inside are identical).
- The stage refuses to run if either comparison fails (`SeedStageError`), so a
  cross-label comparison here is one variable: the training draw.

The retained set is the #355 20-frame protocol from
`chevron_cross_corridor_z`: training indices 0,5,…,70, near held-out 75/80, far
held-out 85/90/95, all on the 96-frame 1080p walking capture.

## 3. Per-seed result

"Where" is the first stage that failed. `—` means the stage was never reached.
PSNR/SSIM are the 5 held-out views (near+far) scored from the `ns-eval`
montages, the same scorer as #355.

| Label | Seed | PSNR | SSIM | Gaussians | Walkway | Python | Godot | Plan (walkable/reachable) | Outcome | Where it fails |
|---|---:|---:|---:|---:|---:|---|---|---|---|---|
| vggt | 42 | 18.568 | 0.418 | 275 588 | 95 % | 10/10 | 18/18 | 790 / 707 | `loaded_but_traversal_failed` | walk outbound 8.43 m; inbound 9.41 m |
| vggt | 101 | 18.435 | 0.412 | 272 598 | — | — | — | — | `stopped_at_alignment` | floor contrast 6.44× < 8.0 |
| vggt | 202 | 18.541 | 0.430 | 263 604 | — | — | — | — | `stopped_at_alignment` | floor contrast 6.07× < 8.0 |
| vggt | 303 | 18.029 | 0.387 | 285 084 | — | — | — | — | `stopped_at_alignment` | floor contrast 7.44× < 8.0 |
| vggt | 404 | 18.657 | 0.416 | 276 101 | 90 % | 10/10 | 18/18 | 676 / 659 | `loaded_but_traversal_failed` | outbound passed 7.30 m; boundary out 3.63 m |
| vggt_freeview | 42 | 18.186 | 0.394 | 276 982 | 95 % | 10/10 | 18/18 | 588 / 516 | `loaded_but_traversal_failed` | walk outbound 4.80 m; inbound 0.97 m |
| vggt_freeview | 101 | 18.213 | 0.401 | 294 041 | — | — | — | — | `stopped_at_alignment` | floor contrast 7.92× < 8.0 |
| vggt_freeview | 202 | 18.442 | 0.414 | 282 654 | — | — | — | — | `stopped_at_alignment` | floor contrast 6.80× < 8.0 |
| vggt_freeview | 303 | 18.460 | 0.409 | 279 712 | 90 % | 10/10 | 18/18 | 664 / 576 | `loaded_but_traversal_failed` | walk outbound 9.49 m; inbound 6.22 m |
| vggt_freeview | 404 | 18.808 | 0.432 | 261 219 | 90 % | 10/10 | 18/18 | 710 / 639 | `loaded_but_traversal_failed` | walk outbound 6.40 m (boundary out 2.22 m) |

Every authored shell passed all ten Python checks (`verdict.passed: true`) and
all 18 Godot load checks with the spawn on `GeneratedCollision`. Their authored
footprints were 1 078–1 334 cells, the camera band supplied 14.0–19.2 % of the
plan, 11–12 of the 20 stations were band-only, and 18–19 of 20 stations had
splat floor. None of the ten runs is walkable.

### Alignment stops are the same kind of draw

The five alignment stops are not a different experiment: they are the same
Splatfacto budget failing the floor/ceiling sheet test (`MIN_MODE_CONTRAST`,
8.0× the axis background density). The measured contrasts are 6.07–7.92×, i.e.
these splats do have a floor layer, just not a sharp enough one to author
against. The shell author is never reached for these five (recorded with
`authoring.attempted: false` and the exact detail, as in #368 §5).

## 4. Route or seed?

`seed_variance.json` groups the runs by label and pairs them by seed:

| Reading | Value |
|---|---|
| Walkable, plain VGGT | 0 / 5 |
| Walkable, FreeView | 0 / 5 |
| Stopped at alignment, plain / FreeView | 3 / 2 |
| Authored but unwalkable, plain / FreeView | 2 / 3 |
| PSNR mean, plain / FreeView | 18.446 / 18.422 dB |
| PSNR spread inside plain / FreeView | 0.628 / 0.621 dB |
| Between-label gap ÷ within-label spread | **0.0245 dB vs 0.628 dB (25.6×)** |
| Paired seeds with the same outcome | 4 / 5 |
| Paired seed with a different outcome | seed 303: alignment (plain) vs authored-but-unwalkable (FreeView), 0.43 dB apart |

Both labels contain runs that stop at alignment and runs that author and then
fail the walk, so the outcome does not separate by route; it scatters across
seeds. The one seed pair that disagrees is not a filter effect either — the
inputs are the same bytes, so the difference is the draw.

### Same seed is not a repeat

This is the check that makes the reading unavoidable. Four runs were trained at
nerfstudio's default seed 42 on this input:

| Run | PSNR | Gaussians | As-built walk |
|---|---:|---:|---|
| #355 plain VGGT (default seed) | 18.612 | 277 511 | stop after 5.80 m (#368) |
| #355 FreeView (default seed) | 18.571 | 276 715 | **passed** |
| #371 `vggt_seed42` | 18.568 | 275 588 | stop after 8.43 m |
| #371 `vggt_freeview_seed42` | 18.186 | 276 982 | stop after 4.80 m |

Four same-seed draws, four splats, four different walks. So the #355 FreeView
pass is one draw from a distribution whose pass rate is low: **1 of 12** runs on
this byte-identical input (#355's plain and FreeView routes plus these ten)
walked. `--machine.seed` fixes the torch init and the camera-sampling order, not
the CUDA reduction order or gsplat's densification decisions, so this build is
not run-to-run reproducible.

## 5. The plan-to-walk gap

All five authored shells passed the ten Python checks and the Godot gate and
still failed the walk. The concrete disagreement:

1. **Clearance is measured on the plan lattice, not the capsule surface.** The
   traversal plan samples a 0.25 m grid at 1.00 m test height and calls a cell
   walkable when its centre has clearance. The authored collision is a 0.10 m
   voxel solid. A plan cell can read walkable while the voxel face beside it
   pinches the 0.30 m-radius capsule; the walk stops at the first such face —
   outbound at 4.80–9.49 m, or on the boundary leg at 3.63 m after outbound
   passed — well inside a plan with 588–790 walkable cells.
2. **A one-voxel post is not a wall.** The shell author leaves splat-obstructed
   columns solid, and some are one 0.10 m voxel wide — narrower than the 0.60 m
   capsule. Blocking probes aimed at such a post slide past it instead of
   stopping. In the FreeView-303 run the probe column and probe wall came to
   rest 0.156 and 0.159 m from the planned face against a 0.15 m tolerance, i.e.
   just outside the band by less than one voxel. A probe that assumes a face
   wider than the capsule cannot test a one-voxel post.

The fix named for 2/3 and the next collision task: derive plan clearance from
the voxel surface the capsule actually collides with (or inflate the plan by the
capsule radius and test the surface), and make probes target a face wider than
the capsule or report "post narrower than the capsule" instead of a stop-distance
failure. Nothing else is filed by this task.

## 6. Accepted corridor battery

```bash
godot4 --headless --path godot_walk --script res://scripts/verify_traversal.gd
```

Exit code **0**; the result line is
`OK: traversal verified -- route both directions, blocking, openings, corners, clearance, spawn and safety net all hold`.
`godot_walk/assets/corridor_splat/traversal_run.log` is byte-identical before
and after: SHA-256 `b826209e8a7a5507fb77e72303db1b73107654ef02a4682a0babf4174404a766`
(`corridor_battery.json`).

## 7. Checks run

| Check | Result |
|---|---|
| `~/anaconda3/envs/nerfstudio/bin/python -m pytest scripts/splat_pipeline/tests -q` | **913 passed** (903 before, +8 seed-variance, +2 training-seed) |
| `python3 -m pytest -q godot_walk/scripts` | **2 007 passed, 5 skipped, 96 subtests passed** (+12 stage tests) |
| `python3 godot_walk/scripts/version_table.py check` | exit 0 |
| `python3 godot_walk/scripts/module_chain_versions.py check` | `valid: true`, no errors |
| `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0 |
| `godot4 --headless … verify_staged_scene.gd` on the five authored shells | 18/18 each; spawn on `GeneratedCollision` |
| `godot4 --headless … verify_traversal.gd` (accepted corridor) | **rc 0**, log unchanged |
| #346 RAM/VRAM pre-check before the GPU job | passed (10.29 GiB free VRAM; 32 GiB RAM incl. ARC) |

## 8. Constraints honoured

- No edits to `catalog.json`, library rooms, `scripts/player.gd`,
  `project.godot` or `MATERIAL_LANGUAGE.md`.
- No catalogue entry, no `layout_eligible` change, no operator decision; nothing
  is recommended for admission.
- Runtime artefacts under
  `/mnt/sharedOs/backrooms-track-a-runtime/splat-seed-variance/` and
  `/mnt/sharedOs/backrooms-track-a-runtime/splat-godot-seed-variance/`.
  Tracked evidence is this report, `input_evidence.json`, `run_config.json`,
  `godot_verification.json`, `shell_generality.json`, `seed_variance.json`,
  `corridor_battery.json`, the per-route receipts and the candidate records,
  under `godot_walk/evidence/2026-12-07-shell-seed-variance/`.
  Staged GLBs and render PNGs stay on disk and are git-ignored by policy.
- GPU training ran ten times, 5 000 steps each, under the #346 gate; peak VRAM
  2.29–2.46 GiB per training. The render captures used the existing Vulkan
  display.
- Working tree committed; not pushed; issue not closed.

## 9. What the next task inherits

1. **Do not treat a single seed's walk as evidence about a route.** #355's
   FreeView pass does not reproduce at the same seed, and no route label
   predicts the outcome. Any future route comparison needs several seeds and
   should report the distribution, not one run.
2. **Do not expect a fresh Splatfacto run to be measurable.** Five of ten draws
   did not survive the floor/ceiling sheet test, so the same input can yield no
   calibrated contract at all. If a shell is required, the splat stage needs a
   pass-quality gate (or a fixed, denser budget) before authoring is attempted.
3. **Fix the plan-to-walk gap first.** Cell clearance on a 0.25 m lattice is not
   capsule clearance on the 0.10 m voxel surface, and one-voxel posts are not
   blocking faces. Until that is closed, a 10/10 + 18/18 shell is not evidence
   that the route walks.
