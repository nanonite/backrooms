# #352 / 349c — Carry each route's splat into Godot

Date: 2026-12-06. Attempt 1/20. Parent: umbrella #349. Inputs read: #350
(`2026-12-06-splat-gap/REPORT.md`, including §8) and #351
(`2026-12-06-dual-route/REPORT.md`, `route-*.json`, `guard-*.json`).
Non-commercial research only.

## Verdict

The downstream chain now runs **end to end on a real route**: alignment → collision →
traversal planning → staged Godot scene → headless load → render capture, with a
verification receipt and a candidate record per route. Two of five trained routes
reach Godot; both **load and render**, both **fail the collision walkway gate**
(`walkway_covers_camera_path` at **0.0 %**, the successor of the #91 20.3 % failure),
and neither yields a traversal plan. The other three routes stop at the alignment
gate, cheaply and by name, because their captures have no walking baseline.

| Route | Alignment | Collision | Traversal | Godot load | Render | Outcome |
|---|---|---|---|---|---|---|
| corridor_corner / vggt | **stopped** | — | — | — | — | `stopped_at_alignment` |
| corridor_x / vggt | **stopped** | — | — | — | — | `stopped_at_alignment` |
| corridor_straight / vggt | **stopped** | — | — | — | — | `stopped_at_alignment` |
| corridor_x / colmap_sequential | ok | checks failed | **no plan** | loads, spawn has no floor | 4 PNGs | `loads_with_errors` |
| corridor_x / colmap_exhaustive | ok | checks failed | **no plan** | loads, spawn has no floor | 4 PNGs | `loads_with_errors` |

No route is walkable. Nothing is admitted to the catalogue, `layout_eligible` is
untouched, and no frozen file changed.

## Pre-run gate (the #346 rule)

Checked before any GPU work and unchanged in shape from #351:

| RAM incl. reclaimable ZFS ARC | VRAM free | Gate |
|---|---|---|
| 45.43 GiB (18.57 MemAvailable + 26.86 ARC) | 10.36 GiB of 11.99 | PASS |

`@playcanvas/splat-transform` 3.9.0 was installed once under the runtime root and
enumerated both adapters (RTX 4070 Ti + llvmpipe); collision generation used the
RTX, peak 446 MiB CPU / 18 MiB GPU. No model training ran in this task, so the
12 GiB-card budget was never in play.

## What was added

Non-frozen scripts only; the pipeline primitives are orchestrated, not cloned.

| Path | Role |
|---|---|
| `godot_walk/scripts/carry_splat_to_godot.py` | reads each clip's `route.json`, runs the chain per trained route, records a per-stage outcome, writes `godot_verification.json` |
| `godot_walk/scripts/splat_carry_steps.py` | thin wrappers around the existing stages, with exit-code classification (`generate_collision.py` exit 1 = ran and failed) |
| `godot_walk/scripts/build_splat_candidate.py` | assembles the route candidate record, `source_provenance[]` and a candidate identity |
| `godot_walk/scripts/verify_staged_scene.gd` | generic headless verifier: scene instantiates, splat imports, collision trimesh builds, splat basis equals the contract, spawn ray lands on the contract floor |
| `godot_walk/scripts/capture_staged_scene.gd` | generic Vulkan capture: four fixed views derived from the contract, PNG hashes, frame rate, video-memory monitor |
| `godot_walk/scripts/import_staged_assets.gd` | builds the PLY/GLB import artifacts with the same GDGS decoder and builder the editor would use (see finding 1) |
| `godot_walk/scripts/test_splat_carry.py` | CPU tests for route selection, naming, outcome classification and candidate identity |

Small, backwards-compatible changes to existing non-frozen scripts:

- `scripts/splat_pipeline/measure_splat_frame.py` — new optional `--core-margin X Y Z`
  (default unchanged) so a capture whose camera path is short can be measured
  deliberately instead of being refused by a window tuned for a walking shot.
  The manifest's `capture` block now records the margin used.
- `scripts/splat_pipeline/stage_godot.sh` — fixed the contract-value reader: `read`
  with the default IFS split each `Transform3D(...)` on its spaces, producing a
  corrupt `.tscn` for every manifest whose values were not `%.7g`-compact. Now
  `mapfile`, with an arity check. Added `--allow-missing-traversal` for a
  visual-only stage, and `scene_manifest.json` records
  `traversal_manifest.present`.
- `godot_walk/scripts/verify_traversal.gd` — optional `--plan=` and `--log=`
  overrides; defaults unchanged, and the accepted corridor battery still passes
  (re-run from this task, log written outside the repo so the committed
  `traversal_run.log` is untouched).
- `godot_walk/scripts/splat_route_events.py` — two append-only event helpers,
  `splat_room_candidate_built` and `splat_godot_verified`.

## Alignment (step 1)

`measure_splat_frame.py` with the chosen 2.40 m clear height (synthetic footage;
`scale_reference.kind = "chosen"`, `scale_calibrated = false`).

| Route | Result |
|---|---|
| corridor_x / colmap_sequential | mpu 2.209021, floor −1.4236 m, ceiling 0.9764 m, 20/20 cameras, camera 1.11 m above the floor |
| corridor_x / colmap_exhaustive | mpu 2.228574, floor −1.3953 m, ceiling 1.0047 m, 20/20 cameras, camera 1.11 m above the floor |
| corridor_x / vggt | `ERROR: only 1178 opaque splats inside the camera-path window (need 5000)` |
| corridor_corner / vggt | `ERROR: only 1055 opaque splats inside the camera-path window (need 5000)` |
| corridor_straight / vggt | `ERROR: only 221 opaque splats inside the camera-path window (need 5000)` |

Why the VGGT routes stop: their cameras barely translate. The decoded COLMAP camera
centres span 0.37 × 0.02 × 0.23 units against a depth-point cloud spanning
3.0 × 0.5 × 4.2 units, i.e. the 20-frame sample is effectively a rotating shot
looking down a corridor. `measure_splat_frame.py`'s core window is a fixed
0.9 × 0.9 × 0.6 window around the camera path, calibrated on a walking capture, so
it admits ~1 % of the splats. That is the cheap stop §8 of #350 asks for: the route
is not silently measured.

Widening the window by hand does **not** rescue it — `--core-margin 5 5 3.3` admits
34 244 opaque splats and then produces
`ContractError: camera heights -5.3065..-2.4026 m do not sit between the floor
(27.7937 m) and the ceiling (30.1937 m); the mapped up axis cannot be right`.
The plane pair it finds is a splat blob, not a room. The option stays available for
a capture where a widened window is coherent; on these three clips it is not.

## Collision (step 2)

`generate_collision.py` (splat-transform 3.9.0, deterministic across repeat runs).

| Route | Triangles | `walkway_covers_camera_path` | Other failing checks | Verdict |
|---|---|---|---|---|
| colmap_sequential | 1 350 | **0.0 %** (20/20 cameras inside solid) | `mesh_normals_face_walkable` 79.0 % (need 80 %) | FAIL |
| colmap_exhaustive | 1 028 | **0.0 %** (20/20 cameras inside solid) | `capsule_clearance` 6/48 samples solid; `mesh_normals_face_walkable` 76.1 % | FAIL |

Eight of eleven checks pass on both: the tool's stages ran, the room is not filled,
a floor is present under all 20 camera positions, splat-obstructed columns are solid,
openings are preserved, the mesh is watertight and inside budget. What fails is the
walkway: the voxelised walls cover the corridor the camera actually travelled, which
is the same defect #91 recorded at 20.3 % and #348 called out as a separate Godot-side
problem. It is not a wiring failure — `--manifest/--ply/--out/--report` all resolved.

## Godot load and capture (steps 3–4)

Both routes were staged and loaded:

- `godot4 --headless` loads `res://assets/<scene>/<scene>.tscn` with no engine errors.
- The GDGS resource imports: **95 582** (sequential) and **99 299** (exhaustive)
  splats, matching `gaussian_count` in `route.json`.
- `GeneratedCollision` builds a real `ConcavePolygonShape3D` (**1 350** / **1 028**
  triangles) from the GLB.
- The splat node's basis equals the contract's rotation × `metres_per_unit` to
  **0.000000** (float32 exact), so the staged scene agrees with the manifest.
- The spawn ray finds **no generated collision surface under `PlayerSpawn`** on
  either route (with the `SafetyNet` excluded from the query). Before exclusion the
  ray landed exactly on the net, 1.275 m below the capsule — the player would fall
  through the floor onto the failsafe. This is the Godot-end confirmation of the
  collision result, from a different mechanism.
- Render capture (Vulkan, RTX 4070 Ti, 1.4.329, 960×540, `DISPLAY=:1`):
  four PNGs per route plus `capture_manifest.json` with per-PNG SHA-256.
  Both routes measured **240.0 fps**, which is the display's refresh ceiling: the
  windowed loop is vsync-bound, so this is headroom, not a budget. Video memory was
  **145.3 MB** (sequential) and **147.9 MB** (exhaustive). A concurrent-load sample
  of the same scene measured 76.7 fps, which bounds the low end.
- The captures show a wallpapered corridor floor, walls and ceiling lights on the
  side the capture saw, and void on the other side. The splat renders; it does not
  cover the room.

Traversal (`verify_traversal.gd`) could not run: `traversal_plan.py` refuses to
plan through solid collision (`the tightest cell on the route is an endpoint; the
route proves nothing` / `spawn cell (16, 3) is not walkable`). No plan was
fabricated, so the four negative controls were not exercised for these routes.

## Candidate records

`candidates/<scene>/route_candidate.json` per route, with
`catalog_admission: "candidate_not_admitted"`, `catalog_entry_written: false`,
`layout_eligible_changed: false`, `registration_accepted: false`,
`scale_calibrated: false`, a `source_provenance[]` list of every receipt and PNG
with its SHA-256, and a `candidate_identity` hashed over that list. The operator
decision is left `pending`: walking the scene is the operator's step, and none of
these candidates passes the gate that would justify asking.

The record uses a splat-specific schema (`splat_route_candidate_v1`) rather than
impersonating the frozen `godot_video_room_completion` v3 candidate, whose required
fields (texture crops, design rounds, standalone mechanics receipt) a splat route
does not have.

## Reference comparison: is this "usable" by the Hunyuan standard?

The accepted reference is `godot_walk/assets/corridor_splat` (mpu 5.128, 10 178
collision triangles, 20.3 % walkway coverage). The Hunyuan room that reached the
catalogue (`industrial-hall-panorama-v3`) passes its standalone mechanics receipt
and covers its full footprint; its collision was **authored**, not voxelised from a
splat. There is no Hunyuan room for these three synthetic clips, so the honest
comparison is:

| | corridor_splat (accepted splat asset) | corridor_x colmap_sequential | Hunyuan room standard |
|---|---|---|---|
| Loads in Godot | yes | **yes** | yes |
| Splat renders the room it saw | yes | **partly** (one side) | n/a (panorama + authored mesh) |
| Collision covers the walked path | 20.3 % | **0.0 %** | authored to cover |
| Traversal battery | passes | no plan | standalone receipt passes |
| Spawn supported by generated floor | yes | **no** | authored spawn |

Verdict on usability: the carried splats are **loadable and renderable but not
walkable**. They are not candidates for admission, and the difference from the
Hunyuan reference is exactly the authored-collision step the splat route does not
have.

## Findings worth carrying forward

1. **`godot4 --headless --path godot_walk --import` does not import in this
   project.** It scans, prints `_update_scan_actions` for every file, and exits 0
   with no `.import` sidecar and no `reimport` step — including for a freshly copied
   PNG. A pristine minimal project imports; a copy of `godot_walk` with `assets/`
   excluded does not, so the cause is in the project content, not the environment.
   `import_staged_assets.gd` therefore performs the two importers' work directly and
   writes Godot's own artifact names, so an editor pass later sees identical files.
   This is a new, unexplained finding; a follow-up should root-cause it before anyone
   relies on `--import` for a new asset.
2. **`stage_godot.sh`'s contract reader was broken for any manifest whose
   transforms contain spaces** (they all do when a value is not `%.7g`-compact).
   Fixed with `mapfile`; the historical corridor asset was staged before this path
   existed, so its accepted scene is unaffected.
3. **Stage F needs a traversal plan to stage a visual scene.** A collision with no
   derivable route can still be looked at, so `--allow-missing-traversal` exists; the
   gap is recorded in `scene_manifest.json` rather than hidden.
4. The ledger is append-only, so it holds one `splat_room_candidate_built` /
   `splat_godot_verified` pair per carry pass (three passes during this attempt). The
   first two passes also recorded `splat_room_candidate_built` for the three routes
   that stop at alignment, with empty hashes; the helper now suppresses events for a
   route that never staged, and each `splat_godot_verified` beside those names the
   stopping stage.

## Artifacts

Runtime (not in git):
`/mnt/sharedOs/backrooms-track-a-runtime/splat-godot/`

- `work/<scene>/` — alignment/collision/traversal manifests, staged `scene.ply`,
  per-stage logs, and the working copies.
- `npm/node_modules/` — pinned `@playcanvas/splat-transform` 3.9.0.

Tracked evidence (`godot_walk/evidence/2026-12-06-splat-godot/`, 5.6 MB on disk,
27 tracked files; the PNGs and GLB are ignored by repo policy and stay local):

- `godot_verification.json` — every route's per-stage outcome and Godot metrics.
- `routes/<scene>/` — `verification.json`, `godot_load.json`,
  `alignment_manifest.json`, `alignment.log`, `collision_benchmark.json`,
  `scene_manifest.json`, `renders/*.png` + `renders/capture_manifest.json`.
  Repo policy ignores `godot_walk/evidence/**/*.png`, `**/captures/` and
  `**/*.glb`, so the PNGs and the collision GLB stay on disk and are bound by
  the SHA-256s in the committed `capture_manifest.json`,
  `collision_benchmark.json` and candidate provenance — the same arrangement the
  #350 gap report proposes for splat captures.
- `candidates/<scene>/route_candidate.json` — the candidate record and identity.

Staged scenes live under `godot_walk/assets/splat_route_*/` for the duration of the
run and are git-ignored; the PLY stays authoritative in the runtime root.

## Reproduce

```bash
cd /mnt/sharedOs/backrooms-workspace
python3 -I godot_walk/scripts/run_vggt_gsplat_pilot.py precheck     # #346 gate
python3 godot_walk/scripts/carry_splat_to_godot.py plan \
  --route-runs /mnt/sharedOs/backrooms-track-a-runtime/splat-route-stage/2026-12-06-dual-route
python3 godot_walk/scripts/carry_splat_to_godot.py run \
  --route-runs /mnt/sharedOs/backrooms-track-a-runtime/splat-route-stage/2026-12-06-dual-route \
  --node-modules /mnt/sharedOs/backrooms-track-a-runtime/splat-godot/npm/node_modules \
  --force
python3 godot_walk/scripts/build_splat_candidate.py \
  --verification godot_walk/evidence/2026-12-06-splat-godot/godot_verification.json \
  --evidence-dir godot_walk/evidence/2026-12-06-splat-godot
```

`run --no-events` regenerates the receipts without appending ledger events.

## Checks

- `python3 -m pytest -q godot_walk/scripts`: **1962 passed, 5 skipped, 96 subtests
  passed** (baseline 1954 from #351 + 8 new CPU tests in `test_splat_carry.py`).
- `python3 -m pytest -q scripts/splat_pipeline/tests/test_pipeline_integration.py
  scripts/splat_pipeline/tests/test_measure_splat_frame.py`: 7 passed — the real
  `stage_godot.sh` still stages a scene through the integration test after the
  contract-reader fix.
- `python3 godot_walk/scripts/version_table.py check`: exit 0.
- `python3 godot_walk/scripts/module_chain_versions.py check`: exit 0,
  `valid: true`.
- `python3 godot_walk/scripts/library_upgrade.py postcheck`: exit 0.
- `ruff check` and `ruff format --check` on the new Python files: clean.
- `godot4 --headless ... verify_traversal.gd` on the accepted corridor scene still
  prints `OK: traversal verified` with the new `--plan/--log` defaults, and the
  committed `traversal_run.log` was not overwritten (the run wrote to `/tmp`).

No frozen file was modified: `catalog.json`, library rooms, `scripts/player.gd`,
`project.godot` and `MATERIAL_LANGUAGE.md` are untouched; no godot-mcp scene-editing
tool was used. No catalog entry and no `layout_eligible` change was made.

## Limitations

- Only `corridor_x` produces a measurable frame; the other two clips cannot be
  judged at all from this route, so "3 of 5 fail" is about measurability here, not
  proven unusability.
- The clear height is a declared 2.40 m for synthetic footage; `scale_calibrated`
  stays false, as #350 requires.
- Frame rate is measured with `process_frame` in a windowed Vulkan session and is
  vsync-capped at 240 fps, so it is a comparison, not a benchmark.
- Video memory is Godot's `RENDER_VIDEO_MEM_USED`, which covers the renderer, not the
  whole process.
- The collision walkway failure is measured from the splat's own voxelisation; this
  task records it, it does not fix it.
