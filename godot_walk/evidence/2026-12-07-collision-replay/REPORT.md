# #357 — Collision 1/5: replay and diagnose

Date: 2026-12-07. Attempt 1/20. Parent research: #356
(`2026-12-07-collision-proposals`). Inputs read: `PROPOSALS.md` §4 step 1,
#352 (`2026-12-06-splat-godot`), #91 (`2026-10-05-e2e-gate`), #355
(`2026-12-07-vggt-full`). Non-commercial research only.

## Verdict

The replay reproduces #356's probe counts exactly. The staged-collider parity
failure on the #355 FreeView route is a **staging bug, not a collision-geometry
bug**: `stage_godot.sh` used the contract's basis *columns* as *rows* for the
collision node (the splat node immediately above it transposes them correctly).
The resulting transform is still a rotation, so the scene imported, rendered and
collided; the room was simply laid on its side, which put the spawn ray's floor
**1.8799 m below the contract floor** — exactly the number #355 recorded.

Fixed staging now stages the FreeView route with a correct node transform, and
the headless Godot verifier passes all **18 checks** with the floor at
**−0.9768 m** (contract −0.8405 m, delta −0.1363 m, limit 0.25 m). The route's
collision acceptance still fails on walkway coverage (85 %, need 90 %) and floor
support (55 %), so this fix removes a false staging failure but does **not**
make #355 pass. Backend/shell work remains per `PROPOSALS.md` §4 step 2.

No frozen file was edited, no catalogue entry was written, no
`layout_eligible` flag changed, and no GPU job ran.

## 1. Read-only replay command

```bash
# Every pinned route + the known-good parity reference
python3 scripts/splat_pipeline/replay_collision.py fixtures

# One route
python3 scripts/splat_pipeline/replay_collision.py probes \
  --manifest <alignment_manifest.json> \
  --voxel <collision.voxel.json> \
  --cameras <positions.json> \
  [--expect <counts.json>] [--json <out.json>]

# One staged collider against its contract
python3 scripts/splat_pipeline/replay_collision.py parity \
  --manifest <alignment_manifest.json> \
  --glb <collision.collision.glb> \
  --scene <staged.tscn>
```

The command reads the production `VoxelOctree`, `FrameContract` and
`collision_node_transform`, and writes nothing unless `--json` is passed. Probe
heights come from `probe_replay` (`chest = floor + 1.00 m`, `floor = floor +
0.05 m`), matching `traversability.py`'s constants.

Fixtures live in `scripts/splat_pipeline/fixtures/collision_replay/`:

- `index.json` pins the published free / in-grid solid / outside counts for all
  five routes and the known-good parity entry.
- `voxels/` holds the four saved octrees that are not already committed in the
  repository (#352 ×2, #355 ×2); #91 uses
  `godot_walk/assets/corridor_splat/collision/`.
- `cameras/` holds the 20-station (#352, #355) and 192-station (#91) world
  camera paths, re-derived read-only from the runtime COLMAP model and
  nerfstudio dataparser transform each manifest names.
- `make_fixtures.py` regenerates them and **refuses** to write a fixture whose
  replay disagrees with the research record.

## 2. Pinned probe counts (replayed, exact match)

Probes are at camera XZ. `reported` is the historic receipt's
`solid + outside` count (outside reads as solid to `VoxelOctree.is_solid`).

| Route | Chest free / solid / outside | Chest reported | Floor free / solid / outside | Floor reported |
|---|---:|---:|---:|---:|
| #352 COLMAP sequential | 0 / 0 / 20 | 20/20 (100 %) | 0 / 0 / 20 | 20/20 (100 %) |
| #352 COLMAP exhaustive | 0 / 0 / 20 | 20/20 (100 %) | 0 / 0 / 20 | 20/20 (100 %) |
| #91 `corridor_splat` | 39 / 107 / 46 | 153/192 (79.7 %) | 0 / 146 / 46 | 192/192 (100 %) |
| #355 VGGT cross | 16 / 1 / 3 | 4/20 (20 %) | 5 / 12 / 3 | 15/20 (75 %) |
| #355 VGGT cross FreeView | 17 / 0 / 3 | 3/20 (15 %) | 9 / 8 / 3 | 11/20 (55 %) |

These reproduce the #356 chest counts (0/0/20, 0/0/20, 39/107/46, 16/1/3,
17/0/3) and the #84/#352/#355 receipt percentages (100 %, 100 %, 20.3 %/100 %,
80 %/75 %, 85 %/55 %).

## 3. Outside the grid is a separate failure

- **#352 is entirely outside the voxel grid** at both heights. Its “100 %
  floor support” means every floor probe is outside-grid space that the format
  calls solid; it is not evidence of a floor under the walked route, and its
  chest count is 0 free and 0 occupied.
- **#91** is 46/192 outside at both heights; its genuine floor support is
  146/192 (76 %), not 100 %.
- **#355** has 3/20 outside at both heights in both routes (the same three
  stations). Its floor support is 75 % (plain VGGT) and 55 % (FreeView) once
  outside is excluded.

The replay reports this split explicitly, so “outside” can no longer be read as
“solid collision” in a receipt.

## 4. Staged collider parity

### Known-good asymmetric GLB

Reference: the admitted #91 scene (`godot_walk/scenes/corridor.tscn`) and its
collision GLB, whose 9.2 × 9.6 × 3.0 m engine-frame extent is non-cubic and
whose transform #85 exercised. Replay:

```
body=GeneratedCollision basis_delta=0.000000 origin_delta=0.000000 m
floor_hit=-1.143 contract_floor=-1.2710 delta=0.128 m  PASS
```

The −1.143 m floor is the same value #85's walk receipt records
(`spawn: floor -1.1430 m`), so the CPU ray matches the Godot ray.

### #355 FreeView, as staged by #355

```
body=GeneratedCollision basis_delta=1.000000 origin_delta=4.965630 m
floor_hit=-2.7203 contract_floor=-0.8405 delta=-1.8799 m  FAIL
```

−1.8799 m is exactly the `spawn_floor_matches_contract` delta in
`godot_walk/evidence/2026-12-07-vggt-full/routes/.../godot_load.json`
(`floor_y=-2.7203 contract_floor=-0.8405`).

### Mechanism

`stage_godot.sh` read `basis_columns` (columns of the contract rotation) into a
numpy array and multiplied it by the engine-frame rotation **without
transposing**:

```python
rot_full = np.array(basis)              # rows are actually columns
collision_basis = rot_full @ engine_rot.T   # = Rᵀ·E, not R·E
```

The splat node three lines above does `np.array(basis).T` and is correct. So
the collision node received the transpose of the expected transform, and its
translation was permuted the same way (`Rᵀ·origin` instead of `R·origin`):

| | expected (contract) | staged by #355 |
|---|---|---|
| basis | `[[0,-1,0],[0,0,1],[-1,0,0]]` | `[[0,0,1],[-1,0,0],[0,-1,0]]` |
| origin | `(-3.4598, 0.0482, 0.0547)` | `(0.0482, 0.0547, -3.4598)` |

The staged basis maps world `y` from **engine x**, so the engine-frame floor
plane is no longer horizontal. The rotated shell's lowest point is
`-max(engine_x) + 0.0547 = -2.775 + 0.0547 = -2.7203 m`, which is exactly what
the verifier's downward ray reports. The mesh itself is fine: under the correct
transform its floor under the spawn is −0.9768 m, 0.136 m from the contract
floor and inside the 0.25 m tolerance. The same collision benchmark passed 12
of its checks; nothing in a triangle count or shape check could see this.

## 5. Fix and verifier change

- `scripts/splat_pipeline/stage_godot.sh`: transpose `basis_columns` before
  composing the collision basis, with the failure recorded inline.
- `godot_walk/scripts/verify_staged_scene.gd`: two new checks —
  `collision_transform_matches_manifest` (basis and origin against
  `collision_node_transform`, 1e-3 tolerances) and `spawn_floor_body` (the ray
  must land on `GeneratedCollision`, not merely on something).
- `scripts/splat_pipeline/tests/test_stage_godot_transform.py` runs the real
  staging script and compares the emitted `Transform3D` with
  `collision_params.collision_node_transform`, including a named regression
  against the historical transpose.

## 6. Post-fix verification

Re-staged the #355 FreeView route with the fixed script (runtime assets only;
`godot_walk/assets/splat_route_*/` is git-ignored) and replayed:

```
body=GeneratedCollision basis_delta=0.000000 origin_delta=0.000000 m
floor_hit=-0.9768 contract_floor=-0.8405 delta=-0.1363 m  PASS
```

Headless Godot (`godot_walk/scripts/verify_staged_scene.gd`) on the same scene:
**18 checks passed, 0 failed**, including

```
OK collision_transform_matches_manifest: basis_delta=0.000000 origin_delta=0.000000 m
OK spawn_floor_body: body=GeneratedCollision
OK spawn_floor_hit: floor_y=-0.9768 contract_floor=-0.8405
OK spawn_floor_matches_contract: delta=-0.1363 m (limit 0.25)
```

The receipt is `godot_verification_postfix.json` beside this report. The
collision acceptance result is unchanged: FreeView still fails
`walkway_covers_camera_path` (17/20 = 85 %) and `floor_supported` (11/20 = 55 %)
once outside-grid probes are separated, so #355 remains a backend problem.

## 7. Checks run

| Check | Result |
|---|---|
| `conda run -n nerfstudio python -m pytest scripts/splat_pipeline/tests -q` | **871 passed** |
| `python3 -m pytest -q godot_walk/scripts` | **1994 passed, 5 skipped, 96 subtests passed** |
| `python3 godot_walk/scripts/version_table.py check` | exit 0 |
| `python3 godot_walk/scripts/module_chain_versions.py check` | `valid: true`, no errors |
| `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0 |
| `python3 scripts/splat_pipeline/replay_collision.py fixtures` | 5 routes + 1 parity, **MATCH** |
| `godot4 --headless … verify_staged_scene.gd` (post-fix FreeView) | **PASS, 18 checks** |

## 8. Constraints honoured

- No edits to `catalog.json`, library rooms, `scripts/player.gd`,
  `project.godot` or `MATERIAL_LANGUAGE.md`.
- No catalogue entry and no `layout_eligible` change; operator approval is
  untouched.
- Runtime work stayed under `/mnt/sharedOs/backrooms-track-a-runtime/`; repo
  evidence is the small JSON/Markdown above plus ~120 KB of voxel/camera
  fixtures.
- No GPU job ran, so the #346 RAM/VRAM pre-check was not required.
- Working tree committed; not pushed; issue not closed.
