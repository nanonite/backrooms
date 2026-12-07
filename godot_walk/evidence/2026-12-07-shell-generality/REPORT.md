# #368 — Shell generality 1/3: every measurable route through the #358 author

Date: 2026-12-07. Attempt 1/20. Inputs read: #358
(`2026-12-07-collision-shell/REPORT.md`), #357
(`2026-12-07-collision-replay/REPORT.md`), #355
(`2026-12-07-vggt-full/REPORT.md`), #352
(`2026-12-06-splat-godot/REPORT.md`). Non-commercial research only.

## Verdict

The authored shell is **not yet general**: it produces a valid, walkable plan on
two of the four routes whose reconstruction can be measured, and on none of the
two #352 COLMAP scenes once the acceptance checks are read honestly.

| # | Finding |
|---|---|
| 1 | All four measurable routes are authored and built. Two #355 cross-corridor routes (plain VGGT and FreeView) pass all ten Python checks and the 18-check Godot gate. Both #352 COLMAP routes fail `room_not_filled` (154.7 % / 176.2 % of the observed room) because their cameras sit outside the measured column grid and the footprint band follows them into unobserved space. |
| 2 | Re-staging the #352 scenes with the #357 fix removes the old confound. The staged collision node now matches the contract (`basis_delta=0`, `origin_delta=0 m`) and the spawn ray lands on `GeneratedCollision` at the authored floor (+0.0600 m from the contract floor). The former "spawn has no floor" was the transposed basis, not the geometry. |
| 3 | The walkway score is circular on every route: `shell_author` builds a 1.0 m half-width band along the same camera stations `walkway_covers_camera_path` scores. The per-station evidence now records how much of the score depends on it. It is **dominant** on #352 (19/20 and 20/20 stations outside the observed grid; the band supplies 53 %/54 % of the footprint) and **partial** on #355 (3/20 outside, 10–11/20 covered only by the band; 15–18 % of the footprint). |
| 4 | Collision-check pass does not imply a walkable plan. Plain VGGT cross passes 10/10 Python checks and 18/18 Godot checks, but its traversal battery fails the as-built walk after 5.80 m of a 15 m route. FreeView, from the same source and the same author, passes the battery. This is a plan-vs-mesh disagreement for 2/3, not a collision-check failure. |
| 5 | Authoring is never refused on a measurable route. The other seven routes fail earlier, at alignment, by name and with a reason (see §5); the shell author is not reached. |

No frozen file was edited, no catalogue entry was written, no `layout_eligible`
flag changed, and no GPU training ran. The shell build is CPU geometry; the only
GPU use was the existing Vulkan render capture.

## 1. What was run

Both #352 and #355 route records were carried through the #358 chain with
`--author-shell --allow-no-opening`, into a new runtime root and evidence
directory. The fixed `stage_godot.sh` is the one in the tree (the #357 commit),
so the #352 scenes were re-staged by this run.

```bash
export PATH=$HOME/anaconda3/envs/nerfstudio/bin:$PATH

python3 godot_walk/scripts/carry_splat_to_godot.py run \
  --route-runs /mnt/sharedOs/backrooms-track-a-runtime/splat-route-stage/2026-12-06-dual-route \
  --run-id 2026-12-07-shell-generality \
  --runtime-root /mnt/sharedOs/backrooms-track-a-runtime/splat-godot-shell-generality \
  --evidence-dir /mnt/sharedOs/backrooms-workspace/godot_walk/evidence/2026-12-07-shell-generality \
  --author-shell --allow-no-opening --display :1 --force --no-events

python3 godot_walk/scripts/carry_splat_to_godot.py run \
  --route-runs /mnt/sharedOs/backrooms-track-a-runtime/splat-full-extent/2026-12-07-vggt-full \
  --run-id 2026-12-07-shell-generality \
  --runtime-root /mnt/sharedOs/backrooms-track-a-runtime/splat-godot-shell-generality \
  --evidence-dir /mnt/sharedOs/backrooms-workspace/godot_walk/evidence/2026-12-07-shell-generality \
  --author-shell --allow-no-opening --display :1 --force --no-events

python3 scripts/splat_pipeline/shell_generality.py summary \
  --verification godot_walk/evidence/2026-12-07-shell-generality/godot_verification.json \
  --out godot_walk/evidence/2026-12-07-shell-generality/shell_generality.json
```

The two carry summaries were concatenated into the one `godot_verification.json`
before the summary command; the per-route receipts are unchanged. `--no-events`
kept the source-library ledgers untouched.

`splat_pipeline/shell_generality.py` is new in this task: it reads the carry
receipts and reports, per route, the footprint derivation, the ten checks, the
walkway/floor metrics, the traversal plan and the Godot gate. It is read-only
and writes only the summary JSON. `shell_author.py` now also records, per
station, whether the station is inside the observed column bounds and whether
the splat shows floor under it; those two counts are what make the circularity
measurable instead of a caveat.

## 2. Re-staging #352 with the #357 fix

The old #352 receipt recorded the spawn ray 1.8799 m below the contract floor
and "no floor"; #357 showed the collision node had the contract basis
transposed. This run re-staged both COLMAP scenes from their `route.json`
records through the fixed `stage_godot.sh`:

| Route | Staged basis / origin delta | Spawn floor (staged) | Contract floor | Delta | Body |
|---|---|---:|---:|---:|---|
| colmap_sequential | 0.000000 / 0.000000 m | −1.3636 m | −1.4236 m | +0.0600 m | `GeneratedCollision` |
| colmap_exhaustive | 0.000000 / 0.000000 m | −1.3353 m | −1.3953 m | +0.0600 m | `GeneratedCollision` |

Both pass `collision_transform_matches_manifest`, `spawn_floor_body`,
`spawn_floor_hit` and `spawn_floor_matches_contract`; the Godot gate is **18/18
on both**. The re-staging removes the old confound: the #352 result is now a
collision-plan result (`room_not_filled`), not a missing-floor result.

## 3. Per-route result

All four measurable routes use the 0.25 m authoring lattice and the same
1.0 m camera band. "Band" is the share of the final footprint that came from
the camera band before hole fill, snap and component pruning; "outside" and
"band-only" count the 20 camera stations.

| Route | Footprint | Band | Stations outside / band-only | 10 checks | Walkway | Floor | Traversal | Godot | Outcome |
|---|---|---:|---:|---:|---|---:|---|---|---|---|
| #352 corridor_x colmap_sequential | 381 cells, 23.8 m² | 202 (53.0 %) | 19 / 20 | **9/10** — `room_not_filled` 154.7 % | 20/20 (100 %) | 20/20 | plan 290 walkable / 289 reachable; battery fails probes | 18/18 | `loaded_but_collision_failed` |
| #352 corridor_x colmap_exhaustive | 391 cells, 24.4 m² | 211 (54.0 %) | 20 / 20 | **9/10** — `room_not_filled` 176.2 % | 20/20 (100 %) | 20/20 | plan 294 / 292; battery fails walk and probes | 18/18 | `loaded_but_collision_failed` |
| #355 chevron_cross_corridor_z vggt | 1 230 cells, 76.9 m² | 190 (15.5 %) | 3 / 10 | **10/10** | 19/20 (95 %) | 20/20 | plan 725 / 616; battery fails as-built walk | 18/18 | `loaded_but_traversal_failed` |
| #355 chevron_cross_corridor_z vggt_freeview | 1 058 cells, 66.1 m² | 193 (18.2 %) | 3 / 11 | **10/10** | 19/20 (95 %) | 20/20 | plan 614 / 564; **battery passes**, opening skipped | 18/18 | `walkable` |

The one solid station in both #355 plans is the column the splat itself shows
obstructed at chest height, the same one #358 reported; it is left solid rather
than carved free. The blocked-opening case is recorded as `SKIP` with the
reason: the plan is one open region and has no doorway to block.

### #352: the footprint is the camera path, not the room

The #352 reconstruction measured 168 / 150 splat-open floor columns inside the
observed grid, but its 20 cameras sit at the edge of, or beyond, that grid:
19/20 and 20/20 stations are outside the column bounds and 20/20 have no splat
floor evidence. The author's band therefore supplies 202 / 211 of the 381 / 391
plan cells. The resulting cavity is 54.6 / 56.0 m³ against an observed room
volume of 35.3 / 31.8 m³: **154.7 % / 176.2 %**, which is exactly what
`room_not_filled` reports. The walkway and floor scores are 100 % because the
shell was built under those stations, not because the reconstruction shows a
floor there.

That is not a defect in the #357 staging fix; it is the evidence boundary of
these captures. The camera path is outside the part of the splat that was
measured as a room, so an honest author cannot tell floor from unobserved space
there. #352 remains a backend problem, not a staging problem.

### #355: enough observed floor for two of the six routes

The cross-corridor plans are mostly observed floor (921 / 944 open columns;
band 15–18 % of the footprint). Three stations are outside the column grid in
both, and 10–11 more are covered only by the band (one further station is the
splat-obstructed column), so the walkway score is still partly the author
scoring its own input. The non-circular checks are healthy:
`walls_block` 103/103 and 105/105, `openings_preserved` 82.3 % precision,
`room_not_filled` 67.5 % / 56.3 %, mesh watertight and inside budget.

## 4. Traversal and the circularity, per route

**Circularity** — every route's `walkway_covers_camera_path` scores the camera
path that `shell_author` used to build the band. A station can pass because the
author placed footprint under it. This task records the degree:

| Route | Rating | Why |
|---|---|---|
| #352 sequential | dominant | 19/20 stations outside the observed grid; band 53 % of the plan; 100 % walkway |
| #352 exhaustive | dominant | 20/20 stations outside; band 54 %; 100 % walkway |
| #355 cross vggt | partial | 3/20 outside (the same three #357 found), 10 band-only; band 15.5 % |
| #355 cross freeview | partial | 3/20 outside, 11 band-only; band 18.2 % |

The non-circular part of the score is the splat comparison: `walls_block`,
`openings_preserved`, `room_not_filled`, and the floor columns the plan actually
covers. Those are what separate the two #355 passes from the two #352 failures.

**Traversal** — the plan is derived from the authored mesh, so it is not an
independent test either, but the walk is:

- **#355 FreeView**: passes. Route out and back, both blocking probes, the
  missing-collision / wrong-transform / safety-net negatives all hold; the
  blocked-opening case prints `SKIP` for the documented no-opening reason.
- **#355 plain VGGT**: fails the as-built walk. Outbound stops after 5.80 m at
  waypoint `[37, 28]`; boundary, low-clearance and inbound legs also stop short.
  The negative controls still fail for their own reasons, so the battery is
  discriminating. The 10/10 collision checks and 18/18 load checks are not a
  contradiction: the plan's cell-level clearance is not a guarantee that the
  capsule can move through the actual 0.25 m voxel surface. This is the
  route-specific plan/walk disagreement that 2/3 has to address.
- **#352 sequential**: the outbound/inbound/boundary/low-clearance legs pass,
  but both probes fail. The "column" probe walks through a one-cell (0.25 m)
  interior post (the capsule slides around it) and the wall probe stops 0.210 m
  from a planned 0.150 m stop. The probe model assumes a blocking face wider
  than the capsule; a single-voxel post is not one.
- **#352 exhaustive**: the as-built route itself stops after 3.54 m, and the
  probes fail the same way. The leaky footprint and the one-cell posts are the
  visible causes; no attempt was made to tune the route into a pass.

## 5. Where authoring is never reached

Seven of the eleven trained routes stop at **alignment**, before the shell
author. This is the honest failure boundary for "every measurable route":

| Route | Alignment stop |
|---|---|
| #352 corridor_x vggt | `only 1178 opaque splats inside the camera-path window (need 5000)` |
| #352 corridor_corner vggt | `only 1055 ... (need 5000)` |
| #352 corridor_straight vggt | `only 221 ... (need 5000)` |
| #355 chevron_corridor_z vggt | camera heights −1.4486..−0.1175 m not between floor 5.2204 m and ceiling 7.6204 m — mapped up axis cannot be right |
| #355 chevron_corridor_z vggt_freeview | camera heights −0.7916..0.5488 m not between floor 5.9811 m and ceiling 8.3811 m |
| #355 chevron_corridor_z robustvggt | camera heights −2.1421..−0.7491 m not between floor 5.0288 m and ceiling 7.4288 m |
| #355 chevron_cross_corridor_z robustvggt | `floor/ceiling surface mode peaks at only 7.47x the background density` |

The first three are the #352 rotating-shot VGGT captures, where the core window
admits about 1 % of the splats. The three #355 corridor routes stop because the
measured floor/ceiling pair cannot contain the camera path (the mapped up axis
moves the room under the cameras); the RobustVGGT cross route has no surface pair
above the density threshold. The shell author has no role in these: there is no
contract to author against. The summary records them with
`authoring.attempted: false` and the exact stage detail, so a reader cannot
mistake them for shell failures.

## 6. Accepted corridor battery

The accepted #85 corridor battery was re-run unchanged:

```bash
godot4 --headless --path godot_walk --script res://scripts/verify_traversal.gd
```

Exit code **0**; the result line is
`OK: traversal verified -- route both directions, blocking, openings, corners, clearance, spawn and safety net all hold`.
`godot_walk/assets/corridor_splat/traversal_run.log` is byte-identical before
and after: SHA-256 `b826209e8a7a5507fb77e72303db1b73107654ef02a4682a0babf4174404a766`,
and `git diff` on it is empty. The receipt is `corridor_battery.json`.

## 7. Checks run

| Check | Result |
|---|---|
| `~/anaconda3/envs/nerfstudio/bin/python -m pytest scripts/splat_pipeline/tests -q` | **903 passed** (897 before, +5 summary tests, +1 authoring test) |
| `python3 -m pytest -q godot_walk/scripts` | **1 995 passed, 5 skipped, 96 subtests passed** |
| `python3 godot_walk/scripts/version_table.py check` | exit 0 |
| `python3 godot_walk/scripts/module_chain_versions.py check` | `valid: true`, no errors |
| `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0 |
| `godot4 --headless ... verify_staged_scene.gd` on the four authored routes | 18/18 checks each; spawn on `GeneratedCollision` |
| `godot4 --headless ... verify_traversal.gd` (accepted corridor) | **rc 0**, log unchanged |
| authored-shell build determinism | byte-identical on rerun (recorded in each benchmark) |

## 8. Constraints honoured

- No edits to `catalog.json`, library rooms, `scripts/player.gd`,
  `project.godot` or `MATERIAL_LANGUAGE.md`.
- No catalogue entry, no `layout_eligible` change, no operator decision
  written; admission remains the operator's.
- Runtime artefacts under
  `/mnt/sharedOs/backrooms-track-a-runtime/splat-godot-shell-generality/`.
  Tracked evidence is this report, `godot_verification.json`,
  `shell_generality.json`, `corridor_battery.json`, the per-route JSON/log
  receipts and the candidate records. Staged GLBs and render PNGs stay on disk
  and are git-ignored by policy.
- No GPU training; the shell build is CPU geometry. The render capture used the
  existing Vulkan display.
- Working tree committed; not pushed; issue not closed.

## 9. What 2/3 inherits

1. **Do not count the #352 walkway pass.** Its floor and walkway are authored
   under cameras the reconstruction never measured. The honest result is the
   `room_not_filled` failure. If a shell is to be built for those captures, the
   camera path must first be placed inside the measured room, or the unobserved
   extension must be an explicitly named authored extension, not a silent band.
2. **Fix the plan/walk disagreement.** Plain VGGT cross passes the collision
   checks but the capsule cannot walk the planned route; FreeView can. The plan's
   cell clearance and the actual voxel surface need one more check (a walked
   route is the only one that would have caught it).
3. **Reconsider the probe targets.** A 0.25 m post is not a wall for a 0.6 m
   capsule: the #352 column probe slides past it. Probes should target a face
   wider than the capsule, or the battery should report "post narrower than the
   capsule" instead of a stop-distance failure.
4. **Keep the circularity counts.** `stations_outside_observed_bounds` and
   `stations_covered_by_route_band_only` are now in every shell record; a future
   report can reject a walkway pass that depends on them without re-deriving the
   camera path.
