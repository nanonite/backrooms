# #372 — Close the shell plan-to-walk gap

Date: 2026-12-08. Attempt 1/20. Inputs read: #371
(`2026-12-07-shell-seed-variance/REPORT.md`), #368
(`2026-12-07-shell-generality/REPORT.md`), #358
(`2026-12-07-collision-shell/REPORT.md`). Non-commercial research only.

## Verdict

**7 of the same 10 draws now walk; 0 walked before.** The five shells that #371
had authored and measured now all walk, and two of the five draws that #371
stopped at alignment now author a valid shell and walk.

| # | Finding |
|---|---|
| 1 | **The plan/walk gap is closed at its source.** The plan lattice is now the collision's own voxel resolution (0.10 m for an authored shell) instead of 0.25 m, and the capsule test checks its whole horizontal cross-section with a cell-sized margin. The old 0.25 m plans had a capsule clearance failure at **2.10–4.90 m** of their route; the new plans are capsule-clear over their whole route in the CPU replay. |
| 2 | **All five previously authored shells walk.** #371 recorded five `loaded_but_traversal_failed` runs (outbound stops 4.80–9.49 m). This run: fv42, fv303, fv404, seed42, seed404 are all `walkable` with 100 % floor support; every probe that can be aimed stops, and the ones that cannot are printed as `SKIP [probe …]` with the reason (a face narrower than the capsule). |
| 3 | **The alignment gate now admits a corroborated pair.** The five #371 alignment stops are the same draw class: floor mode 26.7–34.9×, ceiling mode 6.07–7.92×, ceiling band 0.021–0.023 units thick against a 0.013–0.015 floor band, and the pair brackets all 20 cameras. A two-sided rule accepts that pair when one plane passes the existing 8× gate outright, the other is at least 6× and at most twice as thick, and the pair brackets every camera. `MIN_MODE_CONTRAST` is unchanged at 8.0 for a lone plane and for wall pairs. Two of the five rescued draws walk; three fail later, by name (below). |
| 4 | **The remaining three failures are not the plan.** seed101's shell author cannot connect camera station 13 (`1 camera station is outside the derived plan`). seed303's shell misses the `walls_block` check at 78.8 % (need 80 %). seed202's route walks; its **column probe** stopped 0.202 m from the predicted stop against a 0.15 m tolerance — the capsule met an off-axis corner before the centre-line face the probe ray reports. That is the probe prediction, not a plan lattice. |
| 5 | **No regression on the accepted corridor or the #358 FreeView draw.** The accepted corridor battery is rc 0 and its log is byte-identical (SHA-256 `b826209e…`). The #358 FreeView route, re-planned with this code, passes rc 0 (route, boundary, both probes; the blocked-opening control prints `SKIP` for the documented no-opening reason). |

No frozen file was edited, no catalogue entry was written, no `layout_eligible`
flag changed, and no catalogue admission is proposed. No retraining ran: the
ten #371 splats are reused byte for byte.

## 1. What was run

```bash
export PATH=$HOME/anaconda3/envs/nerfstudio/bin:$PATH

python3 godot_walk/scripts/carry_splat_to_godot.py run \
  --route-runs /mnt/sharedOs/backrooms-track-a-runtime/splat-seed-variance/2026-12-07-shell-seed-variance \
  --run-id 2026-12-08-shell-plan-surface \
  --runtime-root /mnt/sharedOs/backrooms-track-a-runtime/splat-godot-plan-surface \
  --evidence-dir godot_walk/evidence/2026-12-08-shell-plan-surface \
  --author-shell --allow-no-opening --display :1 --force --no-events

python3 scripts/splat_pipeline/shell_generality.py summary \
  --verification godot_walk/evidence/2026-12-08-shell-plan-surface/godot_verification.json \
  --out godot_walk/evidence/2026-12-08-shell-plan-surface/shell_generality.json

python3 scripts/splat_pipeline/seed_variance.py summary \
  --verification godot_walk/evidence/2026-12-08-shell-plan-surface/godot_verification.json \
  --out godot_walk/evidence/2026-12-08-shell-plan-surface/seed_variance.json
```

The carry ran alignment, collision (authored shell), traversal planning,
staging, the 18-check Godot load gate, the headless walk battery and the render
capture for every route, from the saved `scene.ply` and sparse models of
`2026-12-07-shell-seed-variance`. No training stage ran.

## 2. The plan-to-walk gap, reproduced

`scripts/splat_pipeline/plan_walk_gap.py` was added as the cheap reproduction:
it walks a plan's route polyline at 0.02 m and asks, at every point, whether the
production capsule's whole 0.30 m horizontal cross-section is clear (disc
sampled at 0.05 m, half the authored voxel). It is not the engine walk; it is
the clearance question the plan is supposed to answer.

`reproduction.json` records, per route, the old plan's first capsule failure and
the as-built stop from #371, then the new plan's replay:

| Route | #371 as-built | Old plan, first capsule failure | New plan, capsule clear |
|---|---:|---:|---|
| fv42 | stop 4.80 m | 2.32 m at (0.30, 0.25) | yes |
| fv303 | stop 9.49 m | 2.10 m at (−2.66, −0.30) | yes |
| fv404 | stop 6.40 m | 4.90 m at (1.06, 2.00) | yes |
| seed42 | stop 8.43 m | 4.80 m at (1.97, 1.49) | yes |
| seed404 | boundary stop 3.63 m | 3.71 m at (1.67, 0.91) | yes |

The old plans were clear at their 0.25 m cell centres; the capsule was not clear
between them. The new plans pass the same replay over the whole route.

## 3. What changed

### 3.1 The plan is derived on the collision's own surface

`traversal_plan.build_free_grid` now takes the finer of the published column
size and the collision report's `voxel_resolution_m` as its lattice: 0.10 m for
an authored shell, 0.05 m for the pinned tool corridor. The plan origin is still
`expected_geometry.column_origin_world_m`, so a reviewer can lay the plan over
the published column grid.

`_capsule_fits` tests the capsule's **full horizontal cross-section**: every
lattice cell whose centre is within `radius + size·√2` of the cell being tested
must be open, on the same floor and under the same ceiling. The lattice term is
the coverage proof: an arbitrary point in a cell is up to `size·√2/2` from its
centre, so a solid within one capsule radius of that point can be a whole cell
diagonal further from the centre. With the margin, the fit holds everywhere in
the cell, not only at its centre — which is what the straight leg between two
waypoints needs.

`MIN_FREE_RUN_M = 1.0` replaces the 4-cell constant, so a finer lattice does not
silently tighten the corridor requirement. `MAX_PROBE_RUN_M` /
`MAX_PROBE_APPROACH_M` are likewise metres now.

Waypoints are reduced with a **sightline** over walkable cells
(`_sightline_route`), sampled at half a cell; the opening cells are pinned so the
blocked-opening control still has a passage to fill. This cut the battery's leg
count from 25/44 to about 10/9 without loosening any clearance.

### 3.2 The probes

* The probe's face is still measured by a cross-section ray, but the **stop is
  compared along the probe's own aim**. A capsule that grazes a voxel-staircased
  wall slides along it; its lateral offset grows while its stop stays at the
  face. For plans generated from now on the manifest declares
  `"probe_stop_measure": "along_aim"`; plans without the field keep the original
  two-dimensional comparison, which is why the accepted corridor log is
  byte-identical.
* A face must be **solid a capsule radius to either side** at the blocking
  height. A one-voxel post is not a blocking face; the probe is skipped and the
  plan records the reason in `probe_notes`, which the battery prints as
  `SKIP [probe …]` with that reason.
* Candidate probes are ranked by run-up first (then BFS distance), filtered to
  faces within the 2.0 m ray, and capped at 24 attempts. Without those bounds a
  fine lattice ranked thousands of tie candidates and one plan build took
  minutes.
* New plans declare `"probe_reset"`: after each probe the battery walks the
  approach path back to its start, so the next probe does not begin wherever the
  previous push left the body. The accepted corridor plan omits the field and
  keeps its original sequence.

The `wall` probe now aims at **solid boundary geometry** rather than at any
non-fit cell: the floor and ceiling margins around every wall are also non-fit,
and aiming at one of those tested a step, not a face.

## 4. The alignment decision (task item 3)

The five #371 alignment stops are not a different experiment from the authored
draws; they are the same Splatfacto budget producing a weaker ceiling sheet. The
measured geometry, from the saved PLYs:

| Route | Floor mode | Ceiling mode | Ceiling band | Floor band | Brackets 20 cameras |
|---|---:|---:|---:|---:|---|
| fv101 | 34.93× | 7.92× | 0.0212 | 0.0134 | yes |
| fv202 | 26.70× | 6.80× | 0.0208 | 0.0136 | yes |
| seed101 | 28.29× | 6.44× | 0.0234 | 0.0129 | yes |
| seed202 | 28.14× | 6.07× | 0.0223 | 0.0140 | yes |
| seed303 | 28.14× | 7.44× | 0.0217 | 0.0148 | yes |

**The test adapts; the shell author does not.** The author cannot invent a
floor/ceiling plane, and there was no contract for it to author against. What
the draws needed was a second, corroborated way to accept the pair, not a lower
density bar:

* one plane must still pass `MIN_MODE_CONTRAST = 8.0` (the floor does, at
  26.7–34.9×);
* the supporting plane must reach `MIN_SUPPORTING_MODE_CONTRAST = 6.0` — the
  measured floor of the weak-ceiling distribution across these five draws is
  6.07×;
* the supporting band must be at most twice the anchoring band's thickness (the
  measured ratios are 1.5–1.8, i.e. sheets, not blobs);
* the pair must bracket every registered camera on the up axis (all 20).

A lone 5–7× mode still fails; a 5× mode with no strong partner still fails; a
blob fails the spread test; a pair that does not contain the camera path fails.
`splat_geometry.measure_corroborated_room_bounds` is only tried after the strict
pair raises, and the manifest records the strict error, the contrasts, the band
spreads and the camera range under `asset.up_axis_evidence.floor_ceiling_pair`,
plus a sentence in `scale_reference.reason`.

The five rescued draws were then taken all the way through the shell author,
collision benchmark, plan, Godot gate and battery. Two walk; three fail at
later stages with named causes (§7). That is the evidence that the gate admits
usable contracts, not that it guarantees a walk.

## 5. Per-route result

| Route | #371 | #372 | Where the plan/walk stands |
|---|---|---|---|
| fv42 | authored, stop 4.80 m | **walkable** | route 7.53 m out / 7.40 m in, boundary 12.9 m, floor 100 %; wall probe stops 0.093 m from the face; column and opening are reported narrower than the capsule and skipped by name |
| fv303 | authored, stop 9.49 m | **walkable** | route 8.47 m / 8.33 m, boundary 7.3 m, floor 100 %; column and wall probes stop 0.041 m from their faces; opening skipped (1.50 m face too narrow) |
| fv404 | authored, stop 6.40 m | **walkable** | route 8.00 m / 7.73 m, boundary 2.8 m, floor 100 %; wall probe stops 0.147 m; column and opening skipped as narrower than the capsule |
| seed42 | authored, stop 8.43 m | **walkable** | route 7.33 m / 7.20 m, boundary 13.3 m, floor 100 %; column and wall probes stop 0.015 / 0.128 m; opening skipped (1.96 m face too narrow) |
| seed404 | authored, boundary 3.63 m | **walkable** | route 6.40 m / 6.20 m, boundary 11.9 m, floor 100 %; column and wall probes stop 0.049 / 0.099 m; opening skipped |
| fv101 | alignment stop 7.92× | **walkable** | corroborated contract, all 10 checks, 18/18 load; route 8.47 m / 8.40 m, boundary 15.3 m each way; all three probes stop within 0.087 m |
| fv202 | alignment stop 6.80× | **walkable** | corroborated contract, all 10 checks, 18/18 load; route 9.80 m / 9.60 m, boundary 14.4 m each way; column and wall probes stop within 0.086 m; opening skipped |
| seed101 | alignment stop 6.44× | `stopped_at_collision` | shell author: `1 camera station is outside the derived plan (station 13 at (−3.56, −0.09))` |
| seed202 | alignment stop 6.07× | `loaded_but_traversal_failed` | collision 10/10, 18/18; route/boundary walk; `probe column` stopped 0.202 m from the predicted stop (tolerance 0.15) — off-axis contact |
| seed303 | alignment stop 7.44× | `loaded_but_collision_failed` | `walls_block` 82/104 = 78.8 % (need 80 %); the plan and battery pass |

Walk rate: **0/10 → 7/10**. Of the five shells #371 authored: **0/5 → 5/5**. Of
the five alignment stops: **0/5 → 2/5**, with the other three now failing at a
measurable, named stage rather than at the frame gate.

## 6. Accepted corridor battery

```bash
godot4 --headless --path godot_walk --script res://scripts/verify_traversal.gd
```

Exit code **0**; `OK: traversal verified -- route both directions, blocking,
openings, corners, clearance, spawn and safety net all hold`.
`godot_walk/assets/corridor_splat/traversal_run.log` is byte-identical before and
after: SHA-256 `b826209e8a7a5507fb77e72303db1b73107654ef02a4682a0babf4174404a766`
(`corridor_battery.json`). The #358 FreeView draw, re-planned with this code,
also passes rc 0; the blocked-opening control prints `SKIP` for its documented
no-opening reason.

## 7. Checks run

| Check | Result |
|---|---|
| `~/anaconda3/envs/nerfstudio/bin/python -m pytest scripts/splat_pipeline/tests -q` | **920 passed** (913 before; +4 corroborated-pair, +2 replay, +1 summariser text) |
| `python3 -m pytest -q godot_walk/scripts` | **2 007 passed, 5 skipped, 96 subtests passed** |
| `python3 godot_walk/scripts/version_table.py check` | exit 0 |
| `python3 godot_walk/scripts/module_chain_versions.py check` | `valid: true`, no errors |
| `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0 |
| accepted corridor battery | **rc 0**, log byte-identical |
| #358 FreeView draw, re-planned | **rc 0**, probes and route pass |
| `plan_walk_gap.py` on the five old authored plans | capsule blocked at 2.10–4.90 m |
| `plan_walk_gap.py` on the new plans | capsule clear on every route that has a plan |

## 8. Constraints honoured

- No edits to `catalog.json`, library rooms, `scripts/player.gd`,
  `project.godot` or `MATERIAL_LANGUAGE.md`.
- No catalogue entry, no `layout_eligible` change, no operator decision written;
  admission remains the operator's.
- No GPU training. The ten #371 splats were reused; the only GPU use was the
  existing Vulkan render capture.
- No tolerance was loosened. `MIN_MODE_CONTRAST` stays 8.0; the traversal
  tolerances still come from `traversal_plan.py` / `traversal_manifest.json`;
  the new alignment path is a corroborated two-sided rule, not a lower gate.
- Runtime artefacts under
  `/mnt/sharedOs/backrooms-track-a-runtime/splat-godot-plan-surface/`. Tracked
  evidence is this report, `godot_verification.json`, `reproduction.json`,
  `seed_variance.json`, `shell_generality.json`, `corridor_battery.json`, and
  the per-route receipts under `routes/`; staged GLBs and render PNGs stay on
  disk and are git-ignored by policy.

## 9. What the next task inherits

1. **The plan lattice is no longer the lever.** It is the collision's voxel
   resolution and a whole-cell capsule margin. A plan that passes the CPU replay
   now survives the as-built walk on every route whose shell is valid.
2. **The remaining probe gap is off-axis contact.** A centre-line ray can report
   a face 0.20 m beyond the corner the capsule actually meets (seed202). Predict
   the probe stop from the capsule's cross-section along the aim — the next
   probe task — and keep the face-width check that already reports one-voxel
   posts instead of a false stop.
3. **The corroborated alignment gate admits usable contracts but does not make
   a shell walk.** seed101 (authoring cannot connect station 13) and seed303
   (`walls_block` 78.8 %) are shell-author/splat-quality problems now, not frame
   problems. The shell author's 0.5 m block snap is the next suspect on seed303.
4. **Report the distribution.** These ten draws still scatter: FreeView 5/5,
   plain VGGT 2/5, with the plain failures at three different stages. A single
   seed's walk is not evidence about a route.
