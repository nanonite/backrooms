# #353 / 349d — Selection rule, recommendation record and final dual-route report

Date: 2026-12-06. Attempt 1/20. Parent: umbrella #349. Inputs read: #350
(`2026-12-06-splat-gap/REPORT.md`, including §8), #351
(`2026-12-06-dual-route/REPORT-349b.md`, `route-*.json`, `guard-*.json`) and
#352 (`2026-12-06-splat-godot/REPORT.md`, `godot_verification.json`,
`routes/*`, `candidates/*`). Non-commercial research only.

> #351's reconstruction-stage report lives beside this file as
> `REPORT-349b.md` (renamed unchanged). This file is the #349d final report for
> the dual-route work.

## Verdict

The selection rule is written down and unit-tested GPU-free. Applied to the
committed #352 run, it returns **BLOCKED**, not a recommendation:

- **No route is walkable.** The Godot gate eliminates all five trained routes.
- The two `corridor_x` COLMAP routes reach Godot, load structurally and render,
  but fail the collision walkway at **0.0 %** (0 of 20 camera positions
  traversable, need 90 %) and therefore have no traversal plan. This is the
  successor of #91's 20.3 % failure.
- The three VGGT routes stop at alignment because their captures have no walking
  baseline (1 055, 1 178 and 221 opaque splats inside the camera-path window,
  need 5 000). They cannot be judged at all from this route.
- The comparison is **not INCONCLUSIVE**: route quality is 19.82–24.45 dB, well
  above the 15 dB poor-quality threshold (#348's `gopro_fpv` is 11.92 / 12.27 dB).
- The route worth tuning is **`corridor_x` / `colmap_sequential`**: it reaches
  the furthest stage, has the best aggregate PSNR (24.45 dB / 0.662 SSIM) and
  fails one collision check by one point (79.0 % walkable normals against an
  80 % threshold), whereas `colmap_exhaustive` fails three.
- **Nothing is recommended for admission.** The recommendation record is
  `godot_walk/evidence/2026-12-06-splat-godot/route_recommendation.json`, its
  operator decision is `pending`, and `accepted`, `catalog_entry_written` and
  `layout_eligible_changed` are all `false`.

The blocker to name is **collision**, not quality and not alignment. The
options are ranked in the follow-up list below: (a) authored collision as for
Hunyuan rooms, (b) carve the walkway from the voxel mesh using the camera path,
(c) walking-baseline capture for the VGGT clips.

No frozen file was modified, no catalog entry was written and no
`layout_eligible` flag was flipped.

## What this stage writes

| Path | Role |
|---|---|
| `godot_walk/scripts/splat_route_selection.py` | the rule: Godot gate, quality ordering, INCONCLUSIVE flag, tuning record, recommendation record writer |
| `godot_walk/scripts/test_splat_route_selection.py` | 19 GPU-free tests, including three against the committed #352 evidence |
| `godot_walk/evidence/2026-12-06-splat-godot/route_recommendation.json` | the recommendation record for the #352 run (small, committed) |
| `godot_walk/evidence/2026-12-06-dual-route/REPORT.md` | this final report |
| `godot_walk/evidence/2026-12-06-dual-route/REPORT-349b.md` | #351's stage report, renamed only |

The stage writes **only** the recommendation record. It does not write
`catalog.json`, a library room, a candidate acceptance, or any ledger event.

## The selection rule

### 1. Godot-end results gate first

The gate is evaluated in this order, and no quality comparison crosses a failed
gate:

| Gate | Passes when | Recorded from |
|---|---|---|
| `loads` | scene loads, instantiates, imports the splat and has a positive splat count and matching alignment basis | `godot_load.json` structural checks |
| `walkable` | the collision benchmark passed **and** `spawn_floor_hit` hit a collision surface | `collision_benchmark.json`, `godot_load.json` |
| `traversal` | the traversal battery passed against a plan | `traversal_passed` |

`spawn_floor_hit` is classified under **walkable**, not **loads**. A scene that
renders but whose collision has no floor under the spawn has loaded; the useful
blocker to report is collision, and this is exactly the #352 `corridor_x` case.
An alignment failure is named `alignment` before any of the three gate
dimensions, because a route that never aligned was never carryable.

### 2. Then quality

Among routes that pass the gate, the rule prefers the higher aggregate PSNR,
then aggregate SSIM, then far PSNR, then near PSNR. Scene name breaks a complete
tie. The quality numbers are the #351 per-route `eval` block, carried into
`godot_verification.json`.

### 3. INCONCLUSIVE when both are poor

If no route passes the gate and every measured route is below
`INCONCLUSIVE_PSNR_DB = 15.0`, the clip is marked **INCONCLUSIVE** rather than
awarding a "least bad" route. The threshold sits above #348's real-world
`gopro_fpv` floor (11.92 dB VGGT, 12.27 dB COLMAP) and below the 19.82 dB of the
weakest usable synthetic route, so it separates "the splat is not the object
being judged" from "the splat is poor but visible". A single poor measured route
is recorded as `blocked`, not `inconclusive`, because there is no second route
to be inconclusive about.

### 4. Recording the route worth tuning

When no route passes the gate, the rule records the route worth tuning by
furthest stage reached (including stages that ran and failed their checks), then
quality. This is a tuning pointer, not a recommendation for admission.

### 5. Operator boundary

The record always carries:

```json
"operator_decision": {
  "status": "pending",
  "accepted": false,
  "walked": false,
  "catalog_entry_written": false,
  "layout_eligible_changed": false
}
```

The operator walks each result and approves it. The stage recommends; it never
accepts anything.

## Recommendation applied to the #352 run

`route_recommendation.json` reports:

| Clip | Status | Blocker | Route worth tuning |
|---|---|---|---|
| corridor_corner | `blocked` | alignment | `splat_route_corridor_corner_vggt` |
| corridor_straight | `blocked` | alignment | `splat_route_corridor_straight_vggt` |
| corridor_x | `blocked` | collision | `splat_route_corridor_x_colmap_sequential` |
| **Overall** | **`blocked`** | **collision** | **`splat_route_corridor_x_colmap_sequential`** |

The overall record names the collision blocker with the ranked options
`authored_collision` (1), `carve_walkway_from_voxel_mesh` (2) and
`walking_baseline_capture` (3). No scene is listed in `recommended_scenes`.

## Per-clip, per-route results

### Reconstruction (#351 / 349b)

| Clip | Route | Registered | Points3D | Reprojection median / p95 | Aggregate PSNR / SSIM | Far PSNR / SSIM | Gaussians | Trained |
|---|---|---|---|---|---|---|---|---|
| corridor_corner | vggt | 20/20 posed | 150 000 exported | 0.002 / 0.010 px | 20.80 / 0.668 | 19.58 / 0.651 | 121 410 | yes |
| corridor_corner | colmap_sequential | 2/20 (0.10) | 461 | — | — | — | — | no (80 % guard) |
| corridor_corner | colmap_exhaustive | 2/20 (0.10) | 29 | — | — | — | — | no (80 % guard) |
| corridor_x | vggt | 20/20 posed | 150 000 exported | 0.004 / 0.095 px | 19.82 / 0.477 | 18.84 / 0.450 | 161 528 | yes |
| corridor_x | colmap_sequential | 20/20 (1.00) | 2 184 | 0.796 / 2.174 px | **24.45 / 0.662** | **23.08 / 0.623** | 95 582 | yes |
| corridor_x | colmap_exhaustive | 20/20 (1.00) | 2 344 | 0.806 / 2.175 px | 24.35 / 0.660 | 22.83 / 0.616 | 99 299 | yes |
| corridor_straight | vggt | 20/20 posed | 150 000 exported | 0.002 / 0.019 px | 23.12 / 0.588 | 22.57 / 0.552 | 162 871 | yes |
| corridor_straight | colmap_sequential | 13/20 (0.65) | 668 | — | — | — | — | no (80 % guard) |
| corridor_straight | colmap_exhaustive | 2/20 (0.10) | 43 | — | — | — | — | no (80 % guard) |

### Godot end (#352 / 349c)

| Clip / route | Alignment | Loads | Walkable (collision) | Traversal | Godot outcome | Render |
|---|---|---|---|---|---|---|
| corridor_corner / vggt | **FAIL** — 1 055 opaque splats in window | not run | not run | not run | `stopped_at_alignment` | — |
| corridor_corner / colmap seq | — | — | — | — | not carried (not trained) | — |
| corridor_corner / colmap exh | — | — | — | — | not carried (not trained) | — |
| corridor_x / vggt | **FAIL** — 1 178 opaque splats in window | not run | not run | not run | `stopped_at_alignment` | — |
| corridor_x / colmap seq | ok — 20/20 cameras, mpu 2.209, floor −1.424 m | **PASS** structural; spawn floor **FAIL** | **FAIL** — walkway 0.0 % (0/20), normals 79.0 % (need 80 %) | **no plan** — narrowest cell is an endpoint | `loads_with_errors` | 4 PNGs, 87.0 fps, 145.3 MB video memory |
| corridor_x / colmap exh | ok — 20/20 cameras, mpu 2.229, floor −1.395 m | **PASS** structural; spawn floor **FAIL** | **FAIL** — walkway 0.0 % (0/20), capsule 6/48 solid, normals 76.1 % | **no plan** — spawn cell not walkable | `loads_with_errors` | 4 PNGs, 240.1 fps, 147.9 MB video memory |
| corridor_straight / vggt | **FAIL** — 221 opaque splats in window | not run | not run | not run | `stopped_at_alignment` | — |
| corridor_straight / colmap seq | — | — | — | — | not carried (not trained) | — |
| corridor_straight / colmap exh | — | — | — | — | not carried (not trained) | — |

The frame rate is vsync-capped and is a comparison, not a benchmark. The two
COLMAP routes pass 8 and 7 of the 10 recorded collision checks respectively; the
walkway failure is the common, decisive one. Eight of the collision checks are
about the mesh being a plausible room; the walkway check is about the room being
the one the camera walked, which is the usability definition.

## Remaining gaps before a splat room can enter the catalogue

1. **Collision walkway.** 0 of 20 camera positions are traversable at 1.00 m
   above the floor; the requirement is 90 %. The voxelised walls cover the
   travelled corridor. Until this is repaired, no splat route can pass the
   Godot gate, no traversal plan exists, and the operator has nothing to walk.
2. **Spawn floor.** `spawn_floor_hit` fails on both `corridor_x` routes: the
   scene loads and renders, but there is no collision surface under the player
   spawn. This is a symptom of the same collision mesh defect, not a separate
   rendering failure.
3. **VGGT has no walking baseline.** The three VGGT captures barely translate
   (camera centres span 0.37 × 0.02 × 0.23 units against a 3.0 × 0.5 × 4.2 unit
   point cloud). They stop cheaply at alignment instead of being silently
   measured, but they also cannot be judged usable or unusable.
4. **Scale is declared, not calibrated.** Both measurable routes use a chosen
   2.40 m clear height and keep `scale_calibrated = false`, as #350 requires.
   Catalogue admission needs a calibrated scale, not a declared one.
5. **Only one synthetic clip is measurable end-to-end.** Three 4 s synthetic
   1080p clips, one 5 000-step budget, one seed. The #348 GoPro clip is 720p and
   fails the Stage A 1080p+ gate, so there is no real-world end-to-end result.
6. **No ground-truth geometry and a narrow held-out set.** Reprojection error is
   internal consistency, and the near/far blocks are 0.2–1.0 s apart. Quality is
   a route-to-route comparison, not an absolute usability guarantee.
7. **Operator walk and catalogue workflow.** The candidate records are
   `candidate_not_admitted` with `operator_decision.status = pending`. The
   operator has not walked a result, no candidate has been reviewed, and no
   catalog entry or `layout_eligible` change has been made.

## Proposed follow-up issues, ranked

1. **Author collision for the splat route, as for Hunyuan rooms.** Keep the splat
   as the visual surface and build the walkable shell independently, reusing the
   authored-collision workflow that already works for Hunyuan rooms. Acceptance:
   `walkway_covers_camera_path` ≥ 90 %, `spawn_floor_hit` passes, traversal
   battery passes on `corridor_x` / `colmap_sequential`, and the Godot gate in
   this rule flips to pass. This is first because it is proven, deterministic and
   does not depend on the voxeliser learning a corridor it currently fills in.
2. **Carve the walkway from the voxel mesh using the camera path.** If the splat's
   own collision must be preserved, remove the voxels that cover the camera path
   and re-run the collision benchmark. Acceptance is the same as issue 1. This is
   second because #91 (20.3 %) and #352 (0.0 %) both show the current voxel
   pipeline placing solid walls over the walked route; it needs an algorithm
   change, not a parameter tweak.
3. **Walking-baseline capture for the VGGT clips.** Capture real camera
   translation at 1080p or better, at least one clip, and rerun #349b/#349c. This
   removes the alignment blocker but deliberately does not fix the walkway
   defect; it makes the VGGT route judgeable.
4. **Rerun #349b/#349c and reapply this rule after issue 1 or 2.** Regenerate
   `godot_verification.json` and `route_recommendation.json`, confirm the record
   moves from `blocked` to `recommended` (or `inconclusive` if quality collapses),
   and only then hand a route to the operator for a walk.
5. **Calibrate scale for splat rooms.** Replace the declared 2.40 m clear height
   with a measured scale reference before any candidate sets
   `scale_calibrated = true`. Catalogue admission depends on it.
6. **Real 1080p+ capture end-to-end.** Shoot and run one real capture through
   Stage A, #349b and #349c; the current 720p captures are rejected at Stage A
   validation, and INT-4 (#109) cannot run end-to-end without 1080p+ input.

## Checks

- `python3 -m pytest -q godot_walk/scripts`: **1981 passed, 5 skipped, 96
  subtests passed** (baseline 1962 from #352 + 19 new CPU tests in
  `test_splat_route_selection.py`).
- `python3 -m pytest -q godot_walk/scripts/test_splat_route_selection.py`:
  **19 passed**.
- `python3 godot_walk/scripts/version_table.py check`: exit 0, 44 entries, no
  failures.
- `python3 godot_walk/scripts/module_chain_versions.py check`: exit 0,
  `valid: true`, no errors.
- `python3 godot_walk/scripts/library_upgrade.py postcheck`: exit 0,
  `decision_event_coverage: true`, no failures.
- `ruff check` and `ruff format --check` on the two new Python files: clean.
- Recommendation record regenerated from the committed #352 evidence with:
  ```bash
  python3 godot_walk/scripts/splat_route_selection.py \
    --verification godot_walk/evidence/2026-12-06-splat-godot/godot_verification.json \
    --evidence-dir godot_walk/evidence/2026-12-06-splat-godot \
    --out godot_walk/evidence/2026-12-06-splat-godot/route_recommendation.json
  ```
- No GPU was used, so the #346 RAM/VRAM pre-check was not applicable to this
  stage. No model was trained.
- No frozen file, catalog entry, library room or `layout_eligible` flag was
  touched. No godot-mcp scene-editing tool was used.

## Limitations

- The rule is applied to three clips and five trained routes. The 15 dB
  INCONCLUSIVE threshold is a documented engineering boundary, not a fitted
  value; it is deliberately above #348's GoPro floor and below the weakest
  synthetic route.
- `loads` is structural. A scene that loads with a failed spawn-floor probe is
  recorded as loaded and blocked at `walkable`; this is the interpretation the
  #352 result needs, and it is pinned by a test.
- The Godot table inherits #352's limitations: frame rate is vsync-capped, video
  memory is Godot's renderer counter, and the clear height is declared.
- #351's stage report was renamed to `REPORT-349b.md` so this final report can
  occupy the path the task names. Its content is unchanged.
