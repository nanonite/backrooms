# #358 — Collision 2/5: authored bounded shell on the FreeView route

Date: 2026-12-07. Attempt 1/20. Parent research: #356
(`2026-12-07-collision-proposals`) §3 proposal 1 and §4 step 2. Inputs read:
#357 (`2026-12-07-collision-replay`), #355 (`2026-12-07-vggt-full`), #352
(`2026-12-06-splat-godot`). Non-commercial research only.

## Verdict

The authored shell is implemented, wired into the collision stage and the
Godot carry, and proven on the #355 FreeView route.

* **All eleven acceptance checks pass**: the ten Python checks plus the Godot
  `spawn_floor_hit`, which lands on `GeneratedCollision` at **−0.7805 m**
  against the contract floor **−0.8405 m** (delta 0.0600 m, limit 0.25).
* **Walkway 19/20 (95 %)** and **genuine floor 20/20 (100 %)**. The one solid
  station is the column the splat itself shows obstructed at chest height
  (−3.45, 0.03); it is left solid rather than carved free.
* **The headless traversal battery passes**: the route is walked out and back,
  both blocking probes are stopped, clearance and spawn hold, and the
  missing-collision, wrong-transform and safety-net negatives are all
  rejected. The **blocked-opening** negative is **not exercised**: the
  observed plan is one open region with a >4 m free span at its tightest route
  cell, so there is no doorway to block. The plan records that explicitly
  (`opening_cells: []`, `--allow-no-opening`) and the battery prints `SKIP`
  with the reason. No opening was invented to fill the gap.
* Godot structural load: **18 checks, 0 failed**. Carry outcome: **walkable**.

No frozen file was edited, no catalogue entry was written, no `layout_eligible`
flag changed, and no GPU job ran for the collision itself (the render capture
used the existing Vulkan display).

## 1. What was added

| File | Role |
|---|---|
| `scripts/splat_pipeline/shell_spec.py` | the authored spec: footprint rectangles, floor/ceiling planes, obstacles, declared openings, and `validate_openings`, which proves a declared gap is free |
| `scripts/splat_pipeline/shell_geometry.py` | spec → one boolean solid in the engine frame → occupancy and mesh; refused unless the planes match the contract and the solid is two-manifold |
| `scripts/splat_pipeline/shell_author.py` | derive a candidate-local spec from the splat's floor/obstruction columns and the walked camera path |
| `scripts/splat_pipeline/voxel_writer.py` | format-1.1 sparse voxel writer (the reader existed; the mesh and the occupancy must come from the same array) |
| `scripts/splat_pipeline/build_collision_shell.py` | `author` / `build` CLI and the candidate-local geometry record |
| `scripts/splat_pipeline/splat_cameras.py` | the camera-path loader, moved out of `generate_collision.py` so the shell author can use it without a cycle |
| `scripts/splat_pipeline/generate_collision.py` | `--author-shell` / `--shell-spec`; same `validate()` harness and the same report |
| `godot_walk/scripts/splat_carry_steps.py`, `carry_splat_to_godot.py` | pass the shell flags through and carry the spec, the record and the `verdict.passed` benchmark |
| `scripts/splat_pipeline/fixtures/collision_shell/` | straight, cross, and L-with-post-and-doorway specs |
| `scripts/splat_pipeline/tests/test_collision_shell.py` | 22 tests: writer round trips, three fixtures through every check, doorway/post behaviour, occupancy↔mesh agreement, spec refusals, authoring, CLI |

## 2. The geometry

`build_collision_shell.py build` writes `<stem>.voxel.json` / `.bin` and
`<stem>.collision.glb` from one boolean solid, plus
`<stem>.shell_geometry.json` (the record that names the spec, its evidence,
the build receipts and the files).

| Constant | Value | Reason recorded in the code |
|---|---:|---|
| voxel edge | 0.10 m | two triangles per exposed face; the FreeView plan at 5 cm would emit roughly four times the 200 000-triangle budget |
| floor surface | contract floor + 0.06 m | the floor probe is at +0.05 m and must read the slab, not the first cavity voxel |
| cavity top | contract ceiling, quantised down one voxel | 2.30 m clear here, still 1.8 m above the spawn |
| wall/slab thickness | 0.30 m | at least one voxel of solid between the cavity surface and the grid box |

The mesh is the boundary of the **solid**, not of the room: unit faces between
solid and empty voxels (no T-junctions, so the surface is closed and
two-manifold by construction) plus the six quads of the grid box. The grid box
is load-bearing — `collision_mesh_world.open_at` reads closed-shell parity, and
a room-only surface inverts every "is this height solid" answer. Signed volume
is +354 m³, with 0 boundary and 0 non-manifold edges.

The occupancy is written by `voxel_writer.py` from the same array. It is the
first writer in the repository: #357's replay read `.voxel.json` files the
pinned tool produced, and this stage has to export its own. A round-trip test
uses an asymmetric solid because a leaf-bit permutation round-trips through the
reader while describing a different room.

## 3. How the FreeView plan was authored

`shell_author.py` derives the spec; nothing is hand-picked and every step's
count is in the record.

1. **Surface evidence**: floor-supported, splat-open columns at 0.25 m
   (`splat_columns`, the same classifier the wall/opening checks use).
2. **Route evidence**: a 1.0 m half-width band along the walked camera path.
   Nine of the 20 FreeView stations have **no floor column at all**; a camera
   station cannot be inside a wall, so the band is the only evidence there.
3. One-cell holes filled (12 cells).
4. Aggregated to 0.5 m blocks, kept when at least half their cells are open
   (135 cells added, 0 removed). A 0.25 m splat-dropout notch must not become a
   tooth the walker catches — the first battery run failed exactly there.
5. Splat-obstructed columns left solid (59 of the 105 fall inside plan ∪ band).
6. Largest component (163 island cells dropped), diagonal-only contacts removed
   (4), planes from the contract, no interior walls, so **no opening is
   declared**.

Result: 1 058 authoring cells, **66.1 m²** of floor, 91 rectangles, 19/20
stations covered (the blocked one is reported as blocked, not hidden).

## 4. Acceptance

`collision_benchmark.json` (`verdict.passed: true`):

| Check | Result |
|---|---|
| `stages_applied` | exterior-fill and carve equivalents recorded as ran, with the reason each is exact for an authored plan |
| `room_not_filled` | navigable volume 56.3 % of the observed room |
| `floor_supported` | 20/20 camera positions (genuine, in-grid) |
| `walkway_covers_camera_path` | **19/20 = 95.0 %** (need 90 %) |
| `walls_block` | 105/105 splat-obstructed columns solid (100 %, need 80 %) |
| `openings_preserved` | 797/968 navigable columns splat-open (82.3 % precision, need 60 %); 84.4 % recall reported |
| `capsule_clearance` | 0/48 samples blocked, 1.80 m clear at the spawn |
| `mesh_watertight` | 0 boundary, 0 non-manifold, 0 degenerate |
| `mesh_normals_face_walkable` | 82 532/82 544 = 100.0 % (the 12 inverted triangles are the grid box's outside, where the format calls outside-grid space solid) |
| `within_budget` | 82 544 triangles; build peak 61 MB CPU, 0 MB GPU |
| `spawn_floor_hit` (Godot) | `body=GeneratedCollision`, floor −0.7805 m, delta 0.0600 m |

Determinism: the build run twice gives byte-identical voxel and GLB files.

## 5. Traversal battery

`traversal_manifest.json`: 51 × 41 cells at 0.25 m, 2 000 tested, 968 open at
1.00 m, 614 walkable with 1.25 m clearance, 564 reachable from the spawn; 10
waypoints, probes into the wall and the interior column.

`traversal_run.log` (headless, 240 fps render capture afterwards):

```
== as_built: the corridor as authored
    spawn: floor -0.7805 m, capsule bottom -0.7805 m, drop 0.0000 m
    spawn: headroom 2.201 m (required 1.250 m)
  OK route_outbound / route_inbound / boundary_out / boundary_back / low_clearance
  OK probe column, probe wall (stopped within the plan's 0.150 m tolerance)
  OK [negative missing_collision], [negative wrong_transform], [negative safety_net_landing]
  SKIP [negative blocked_opening]: the plan records no opening ...
OK: traversal verified -- route both directions, blocking, corners, clearance, spawn
    and safety net all hold; not exercised: blocked_opening (no opening in this plan)
```

**The no-opening finding.** The plan's tightest interior route cell has 5 of 8
neighbours walkable and a 4.35 × 5.55 m free span: the observed plan is one
open region, not a doorway. The planner refuses to call that an opening
(`NoOpeningError`); `--allow-no-opening` accepts the route and records the gap,
and `verify_traversal.gd` prints `SKIP` by name. Dropping a box there would be
walked around, so treating it as a pass would be a false positive. The obvious
alternative — authoring a corridor wall inside the observed open floor to
manufacture a doorway — is exactly the "invented visible opening" the
proposals' kill criterion forbids, and is not done.

## 6. Fixes outside the new modules

Each was needed for an honest gate, and each has a test:

* **`traversal_plan.py`** — `_narrowest_run` excluded route endpoints (the
  farthest reachable cell is often a pocket narrower than any passage, and that
  refused #355's plan outright), requires a passage (`MAX_PINCH_OPENNESS`), and
  raises the distinct `NoOpeningError`. Probe tolerances are now derived from
  the collision's own voxel resolution and the battery's arrival tolerance
  instead of constants tuned on the 5 cm corridor mesh.
* **`stage_godot.sh`** — the Player is placed on the collision's floor under the
  spawn marker, measured from the staged GLB, not at `contract floor + 0.6`.
  The old rule started the capsule 6 cm inside an authored floor and left it
  hovering 0.128 m above the tool's corridor mesh.
* **`verify_traversal.gd`** — ceiling probe reach extended by 5 cm (a surface
  exactly at the old reach was missed by float rounding) and the explicit
  `SKIP` for a plan with no opening.
* **`carry_splat_to_godot.py`** — `_benchmark_passed` read a top-level `passed`
  the benchmark does not have, so every #355 route was recorded
  `collision_passed: false`. It reads `verdict.passed` now.

## 7. Checks run

| Check | Result |
|---|---|
| `conda run -n nerfstudio python -m pytest scripts/splat_pipeline/tests -q` | 897 passed (includes the 22 new shell tests) |
| `python3 -m pytest -q godot_walk/scripts` | 1995 passed, 5 skipped, 96 subtests passed |
| `python3 godot_walk/scripts/version_table.py check` | exit 0 |
| `python3 godot_walk/scripts/module_chain_versions.py check` | `valid: true` |
| `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0 |
| `godot4 --headless … verify_staged_scene.gd` | 18 checks, 0 failed |
| `godot4 --headless … verify_traversal.gd` | pass, opening case skipped by name |
| authored-shell build determinism | byte-identical on rerun |

## 8. Constraints honoured

- No edits to `catalog.json`, library rooms, `scripts/player.gd`,
  `project.godot` or `MATERIAL_LANGUAGE.md`.
- No catalogue entry and no `layout_eligible` change; admission remains the
  operator's decision.
- Runtime artefacts under `/mnt/sharedOs/backrooms-track-a-runtime/`
  (`splat-godot-shell/`). The tracked evidence is this report plus the
  JSON/log receipts under
  `routes/splat_route_chevron_cross_corridor_z_vggt_freeview/`; the staged GLB
  and the render PNGs stay on disk because evidence GLBs and PNGs are
  git-ignored by policy.
- No GPU work for the collision; the #346 RAM/VRAM pre-check was not required
  for it (the existing render capture used the Vulkan display).
- Working tree committed; not pushed; issue not closed.
