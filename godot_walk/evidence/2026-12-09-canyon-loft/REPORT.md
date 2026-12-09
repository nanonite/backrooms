# #378 — Lofted slot canyon: one continuous ring sweep from the #376 stations

Date: 2026-12-09. Attempt 1/20. Non-commercial research only.

Status: **experimental candidate, pending operator review.** Nothing was
registered, calibrated, admitted to the catalog, pushed or closed.
`registration_accepted=false`, `scale_calibrated=false` and
`operator_approved=false` everywhere. The frozen files listed below are
byte-unchanged.

## Verdict

**The stacked box slabs are gone. A single 2 214-triangle lofted mesh now
carries the whole slot:** 79 cross-section rings swept along the same 20 #376
stations and centreline as `slot-canyon-measured-v1`, stitched into wall strips
with an open top, and used unchanged as the collision mesh. The mesh has no
panel seams and no stair-stepped 1.5 m ledge; its wall faces meet at 59.39°
(maximum, at the measured waist→upper overhang) instead of the 90° box edges,
and consecutive path samples meet at 23.01° (maximum, where the measured width
profile opens into the chamber) instead of a stepped seam. The floor-to-wall
junction is a deliberate 90°.

**The candidate is still an authored interpretation, not a reconstruction.**
The measured floor band is 0.24 m wider than the waist band; representing that
under the vertical wall would create a reflex undercut with a >140° floor edge,
so the loft keeps the measured waist width down to the floor and records the
floor band as a reference (section 3). The path, wall height and rim remain the
authored extension of #377.

## Inputs read

- [`../2026-12-09-measured-canyon-room/REPORT.md`](../2026-12-09-measured-canyon-room/REPORT.md)
  and the `slot-canyon-measured-v1` room (`room.gd`, `geometry_spec.json`,
  `test_room.gd`, captures).
- [`../2026-12-09-vggt-measure-openworld/REPORT.md`](../2026-12-09-vggt-measure-openworld/REPORT.md)
  and its `measurement/A.json` (#376).
- The `video-22909eb734e4d8e2` source-library entry, including the accepted
  `slot-canyon-courtyard-v1` room.
- `godot_walk/room_catalog/MATERIAL_LANGUAGE.md` (read only), the pinned
  `scripts/player.gd` / `scenes/player.tscn`, and the project PSX compositor.
- Physically Based Rendering (pbr-book.org): triangle meshes, texture mapping
  and filtering, and the Monte Carlo/AO background were read as the underlying
  math reference; only triangle-mesh shape and texture-mapping choices were
  applied here. No offline integration or baking is claimed.

No bulk ingestion, no new VGGT run, no Hunyuan run, no catalog change.

## 1. What the mesh is

`rooms/slot-canyon-loft-v1/loft_mesh.gd` builds one `ArrayMesh` from the 20
station records shared with #377:

| Parameter | Value |
|---|---:|
| Stations | 20 (`geometry_spec.json` copies the #377 station records) |
| Path interpolation | uniform Catmull-Rom, endpoint tangents reflected from the two adjacent stations |
| Samples between stations | 4 |
| Rings | 79 (the 77 Catmull-Rom samples plus one 0.5 m end ring at each end) |
| Ring vertices | 15 (7 left-wall points, floor centre, 7 right-wall points) |
| Ring segments | 14 |
| Corridor triangles | 2 184 |
| End caps | 30 triangles |
| **Total triangles** | **2 214** |
| Mesh surfaces | 4 (`floor`, `lower`, `upper`, `cap`) |
| Mesh bounds (AABB) | 14.66 × 4.40 × 16.33 m |
| Collision triangles | 2 214 (the same faces) |

The ring profile is the measured slot section:

- **Rim** at the per-station authored wall height (3.6285–4.4018 m, #376
  visible height + 0.55 m rim allowance) with a 0.12 m outward lip.
- **Upper wall** from the waist top (1.5 m) narrowing to the measured upper
  half-width at the shoulder (2.25 m) — the measured overhang.
- **Waist wall** vertical at the measured waist width 0.0–1.5 m.
- **Floor** across the waist width at y = 0, with the centreline carried by the
  ring's floor-centre vertex.
- **Open top**: the ring stops at the two rim vertices; there is no ceiling.

Consecutive rings are stitched into quads (two triangles each); the floor,
lower wall and upper wall use different surfaces so the nearest-filtered
swatches can change at 1.5 m without a geometry seam. UVs are continuous metric
coordinates (u = arc length / tile, v = section distance / tile; 2.4 m wall tile,
3.0 m floor tile), so the box version's per-panel UV restart is gone. The start
and end are closed by fan caps 0.5 m beyond the first and last station so the
spawn and the end stations are inside the playable tube.

### Diagonals and the tight U-turn

The authored path is the same 152°, 3.5 m-radius U-turn as #377. On the inside
of that turn the corridor can be 4.8 m wide at the end stations, so consecutive
rings are closer at the inner edge than at the centreline. The quad builder
picks, per quad, the diagonal that leaves the larger pair of triangle areas
(`_add_quad`), which avoids near-collinear sliver triangles at the inner edge.
The 4-sample spacing is the largest sampling that stays free of self-folding
inner quads with the measured width ramp; 6 and 8 samples were tried and
rejected because the floor strip folds where the width growth cancels the inner
arc advance. That is a limitation of sweeping a widening measured section
around a 3.5 m turn, not a hidden repair.

## 2. Smoothness metric

Computed in the builder from the committed triangle winding and independently
recomputed from the committed `ArrayMesh` in the headless receipt. Angles are
the maximum dihedral between adjacent faces of the stated class (0° = coplanar,
90° = right angle).

| Class | Max angle | Reading |
|---|---:|---|
| All corridor faces | **90.00°** | the intentional floor→wall junction |
| Floor→wall junction | **90.00°** | a vertical wall meeting a flat floor; not a seam |
| Wall faces (cross-section crease) | **59.39°** | the measured waist→upper overhang ledge |
| Wall faces (along the path) | **23.01°** | the measured width ramp into the chamber |
| Floor faces | 0.00° | flat floor |

For comparison, the #377 room is 243 rotated `BoxMesh` slabs: every face pair
inside a box is 90°, and every box-against-box junction is a separate, stepped
seam at the 1.5 m ledge. The loft has one continuous wall surface; the only
90° is the normal floor/wall corner, and the overhang is a single continuous
59° ledge rather than stacked boxes.

## 3. Profile fidelity and the one documented departure

The station records, authored path and matched poses are **byte-identical to
`slot-canyon-measured-v1/geometry_spec.json`**; the generator asserts this
before writing and the verifier re-checks it.

| Quantity | #376 / #377 value | Loft |
|---|---:|---:|
| Waist width median (0.5–1.5 m) | 3.5006 m | 3.5006 m (exact) |
| Upper width median (1.5–3.0 m) | 1.3982 m | 1.3982 m (exact) |
| Visible wall height median | 3.6354 m | used as the per-station lower bound |
| Authored wall height | 3.6285–4.4018 m | same |
| Path length / sinuosity | 20.1795 m / 1.282128 | same |
| Net turn | 145.496° | same |
| Ceiling | none | none |

**Floor band departure.** The measured floor band (0–0.5 m) has a median width
of 3.7416 m, ~0.24 m wider than the waist band. A floor wider than the wall
base is an undercut: the floor-to-wall dihedral would exceed 140° (a reflex
knife edge), which is the same jagged-edge class the loft is meant to remove.
The loft therefore uses the measured **waist** width as the visible floor and
records the floor band in the spec as a measurement reference, not geometry
(`loft.floor_band_simplification`). If the operator prefers the wider floor, the
honest options are a deliberate undercut (accept the 140° lip) or a separate
bounded-outdoor floor contract; neither is changed here.

## 4. Collision

Collision is the **same loft mesh**: every visual triangle is a
`ConcavePolygonShape3D` face (`backface_collision=true`, 6 642 vertices /
2 214 triangles) on a single `StaticBody3D` named `LoftCollision`. No VGGT
point, mesh or depth map is read, copied or used as a collider. A separate
safety-net box sits 3.1 m below the envelope only as a fall-through guard, and
it is labelled as such; it is not the walkable floor.

The headless test proves with physics queries at all 20 stations: the player
capsule is clear, side rays at 1.0 m hit at the waist half-width, rays at 2.0 m
hit the overhang inside the waist, floor rays hit everywhere, sky rays miss,
and disabling the single loft body makes the floor and wall rays miss and
recover when re-enabled.

## 5. Captures

Nine poses (five matched views, four walk steps) at the **1.10 m eye height**,
the pinned `Player/Head/Camera3D` (`fov=75`, `near=0.05`, `far=4000`) and the
project PSX compositor, rendered for all three scenes from the same loft spec
pose list:

| Scene | Output | Manifest |
|---|---|---|
| `slot-canyon-loft-v1` | `rooms/slot-canyon-loft-v1/captures/` (tracked) | `captures/capture_manifest.json` |
| `slot-canyon-measured-v1` | `evidence/2026-12-09-canyon-loft/captures/measured/` (local) | `captures/measured/capture_manifest.json` |
| `slot-canyon-courtyard-v1` | `evidence/2026-12-09-canyon-loft/captures/courtyard/` (local) | `captures/courtyard/capture_manifest.json` |

The three manifests are pose-for-pose identical (ids, positions, targets,
camera). Per-pose image difference (`provenance/capture_comparison.json`, all
nine poses):

| Pair | Mean absolute RGB difference | Reading |
|---|---:|---|
| loft vs measured | **21.16 / 255** | same slot profile and path, different wall construction |
| loft vs courtyard | **24.58 / 255** | different width, path, overhang and materials |
| measured re-render vs #377 captures | 0.081 / 255 | renderer nondeterminism only |

The measured scene was re-rendered from the same fixture for an apples-to-apples
comparison. Its nine PNGs are not byte-identical to the #377 captures (0/9
hashes), but the mean absolute difference is 0.081/255 with a maximum of 12
levels — GPU rasterisation/antialiasing noise, not a scene change. The loft and
measured captures therefore differ by one to two orders of magnitude more than
the renderer's own noise.

The matched #373/#377 convention is the same: 1.10 m eye, 1 152×648,
`fov=75`, player camera. The #373 pose fit is not re-run because these poses are
the #377 set, which already uses the #373 eye-height convention.

Captures are observations, not approval. The operator should walk all three
scenes (section 11).

### Capture guard block (recorded, not hidden)

The shared capture guard (`check_capture_headroom`) refused the renders because
an unrelated long-running `qemu-system-x86_64` PSOC VM is named in its
active-job probe. `nvidia-smi` showed no compute process, ~1.3 GiB / 12.0 GiB
VRAM used and 0–6 % utilisation before/after each run. The task-378 operator
direction explicitly permits render captures on the GPU at `DISPLAY=:1`, so the
three short renders were run directly and recorded in
[`provenance/render_matched.json`](provenance/render_matched.json): all
`return_code=0`, loft 4.32 s (peak child RSS 534 MiB), measured 3.02 s,
courtyard 2.57 s. The room carries the same block in
`capture_resource_run.json`. This is a **guard block, not a clean guard
receipt**.

## 6. Mechanical checks

Run on 2026-12-09.

| Check | Command | Result |
|---|---|---|
| Loft room test | `godot4 --headless --path godot_walk --script res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v1/test_room.gd` | `SLOT_CANYON_LOFT_TESTS_PASSED`, exit 0 |
| Mesh receipt | `godot4 --headless --path godot_walk --script res://evidence/2026-12-09-canyon-loft/fixture/dump_loft_mesh.gd -- --out=res://evidence/2026-12-09-canyon-loft/provenance/mesh_metrics.json` | 2 214 triangles, 4 surfaces, same-mesh collision, exit 0 |
| Spec determinism | `python3 godot_walk/evidence/2026-12-09-canyon-loft/scripts/generate_loft_spec.py --check` | `MATCH 4d12d05e…`, exit 0 |
| Candidate verifier | `python3 godot_walk/evidence/2026-12-09-canyon-loft/scripts/verify_candidate.py --require-captures` | `PASS issue-378 …`, exit 0 |
| Verifier mutation tests | `python3 -m pytest -q godot_walk/evidence/2026-12-09-canyon-loft/scripts/test_verify_candidate.py` | 56 passed |
| Hash ledger | `python3 …/generate_pinned_hashes.py --check` | `MATCH`, exit 0 |
| Godot scripts suite | `python3 -m pytest -q godot_walk/scripts` | **2 071 passed, 5 skipped, 96 subtests** (409.6 s) |
| Splat pipeline suite | `/home/goya/anaconda3/envs/nerfstudio/bin/python -m pytest -q scripts/splat_pipeline/tests` | **937 passed** (132.7 s) |
| Version table | `python3 godot_walk/scripts/version_table.py check` | exit 0 |
| Module chain versions | `python3 godot_walk/scripts/module_chain_versions.py check` | exit 0, `valid: true` |
| Library upgrade postcheck | `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0 |
| Ruff | `ruff check` / `ruff format --check` on the new Python files | clean |

The room test asserts: spec station count 20; byte-identical stations and poses
versus #377; waist/upper medians; sinuosity; ring vertex count 8–16; ring count
> station count; exact triangle count from the ring arithmetic; one
`ArrayMesh` and no `BoxMesh`; nearest-filtered swatched surfaces with UVs; the
recomputed dihedral agrees with the builder metadata within 0.5°; wall and
longitudinal dihedrals below the smooth-wall bounds; the floor-wall junction is
85–95°; collision is the same double-sided concave mesh; the capsule is clear
at all stations; waist and overhang rays hit; sky rays miss; floor rays hit at
every station; the negative control empties and recovers the collider; the
player settles, teleports to all stations, walks forward and resets with `R`.

The verifier additionally checks the pinned ledger, the candidate's absence
from `catalog.json`, the absence of decision/adaptation records, the mesh
receipt bounds, the capture PNG sizes and the three-way pose equality.

## 7. Pinned identities

The full ledger is [`provenance/pinned_hashes.json`](provenance/pinned_hashes.json)
(16 candidate, 10 evidence, 9 measurement-input and 5 frozen files). Key
SHA-256 prefixes:

| Artifact | SHA-256 |
|---|---|
| `geometry_spec.json` | `4d12d05e5991714d…` |
| `loft_mesh.gd` | `f6e6b6c48fc6e4cb…` |
| `room.gd` | `a4cb1af9689c7cec…` |
| `room.tscn` | `91b533784dd7e246…` |
| `test_room.gd` | `ba6b3128190cdde7…` |
| loft `capture_manifest.json` | `b9322b0020e4b72e…` |
| `provenance/mesh_metrics.json` | `bbf1d43180382e93…` |
| `provenance/render_matched.json` | `226f611625bc7913…` |
| #376 `measurement/A.json` | `518defc9e175e32d…` |
| #377 measured `geometry_spec.json` | `ccc7fa9509b2f10e…` |
| frozen `catalog.json` | `fffa4e49157e0364…` |
| frozen `scripts/player.gd` | `67746b987e8db645…` |
| frozen `project.godot` | `a84e5567df657859…` |
| frozen `MATERIAL_LANGUAGE.md` | `0e479479da8069ec…` |

## 8. What the captures show (observations only)

- The loft spawn view is one continuous funnel: floor, waist wall and overhang
  are single textured surfaces with no box seams or stepped ledge. The measured
  box scene at the same pose shows the 1.5 m ledge as a row of separate box
  tops and visible panel seams.
- The overhang is continuous but still a strong measured ledge: the 59° crease
  is visible as a warm band above the dark waist wall. This is the measured
  slot profile, not a mesh step.
- The floor is the waist-width floor (3.50 m), so the loft is slightly narrower
  at the very bottom than the measured floor band (3.74 m). The measured box
  scene keeps the wider floor.
- Affine texture mapping and vertex snapping on the larger continuous faces are
  strongly visible up close; the swatch texture is stretched across each
  triangle. This is the PSX look inherited from the project shader, not a
  geometry gap.
- The tight U-turn reads as a curved slot with the sky strip opening over the
  bend; the courtyard at the same pose is a wide orthogonal room with a 7 m
  wall.

## 9. Limitations

- The measurements are still a declared-scale aid (±13 %), the visible wall
  height is a lower bound, and the VGGT path drifts. The loft inherits all of
  it through the #377 stations.
- The floor band is deliberately not represented (section 3).
- The 4-sample path spacing is the safe maximum for this width ramp and turn
  radius; finer sampling folded the inner floor strip. The mesh is therefore
  2 214 triangles rather than a higher-resolution sweep.
- The 59° overhang crease is inherent to the measured waist→upper narrowing
  over 0.75 m; a smoother overhang would need a slower measured transition or
  a wider upper band, neither of which the data supports.
- The start of the corridor has no visible sky strip until the first bend
  because the overhang above the spawn blocks it; that is the measured slot,
  not a missing opening.
- The guard block means the renders were not gated by the shared capture guard.
  The block and the direct-run receipt are recorded.
- Agents cannot judge appearance. The mechanical checks are not approval.

## 10. Pending the operator

- Walk the loft, the measured box room and the courtyard and decide whether the
  continuous loft is the right next step for #379–#381.
- Decide whether the missing floor-band width matters, and whether a deliberate
  undercut or a wider floor should be staged instead.
- Decide whether the 59° overhang ledge and the authored 20 m U-turn are
  acceptable.
- Any acceptance, catalog admission, integration, registration or scale claim
  remains a separate operator workflow. This report does not decide it.

## 11. Reproduce and walk

```bash
cd /mnt/sharedOs/backrooms-workspace

# Operator walk (GPU / DISPLAY=:1 if needed)
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v1/room.tscn
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/room.tscn
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v1/room.tscn

# 1. Regenerate / verify the loft spec
python3 godot_walk/evidence/2026-12-09-canyon-loft/scripts/generate_loft_spec.py
python3 godot_walk/evidence/2026-12-09-canyon-loft/scripts/generate_loft_spec.py --check

# 2. Room mechanical test
godot4 --headless --path godot_walk --script \
  res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v1/test_room.gd

# 3. Mesh receipt (triangle count, dihedrals, same-mesh collision)
godot4 --headless --path godot_walk --script \
  res://evidence/2026-12-09-canyon-loft/fixture/dump_loft_mesh.gd -- \
  --out=res://evidence/2026-12-09-canyon-loft/provenance/mesh_metrics.json

# 4. Matched renders (the shared guard currently blocks on the qemu VM;
#    the operator direction permits direct renders at DISPLAY=:1)
python3 godot_walk/evidence/2026-12-09-canyon-loft/scripts/render_matched.py \
  --loft-out res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v1/captures \
  --measured-out res://evidence/2026-12-09-canyon-loft/captures/measured \
  --courtyard-out res://evidence/2026-12-09-canyon-loft/captures/courtyard \
  --report godot_walk/evidence/2026-12-09-canyon-loft/provenance/render_matched.json \
  --allow-unguarded
python3 godot_walk/evidence/2026-12-09-canyon-loft/scripts/capture_comparison.py

# 5. Hash ledger, verifier and mutation tests
python3 godot_walk/evidence/2026-12-09-canyon-loft/scripts/generate_pinned_hashes.py
python3 godot_walk/evidence/2026-12-09-canyon-loft/scripts/verify_candidate.py --require-captures
python3 -m pytest -q godot_walk/evidence/2026-12-09-canyon-loft/scripts/test_verify_candidate.py

# 6. Required suites
python3 -m pytest -q godot_walk/scripts
/home/goya/anaconda3/envs/nerfstudio/bin/python -m pytest -q scripts/splat_pipeline/tests
python3 godot_walk/scripts/version_table.py check
python3 godot_walk/scripts/module_chain_versions.py check
python3 godot_walk/scripts/library_upgrade.py postcheck
```

Runtime artifacts: the measured and courtyard renders, the loft render copy and
the receipts are kept at `/mnt/sharedOs/backrooms-track-a-runtime/canyon-loft/`
per the operator direction. The evidence PNGs are local-only under the
repository evidence ignore rule; the loft review renders are tracked in the room
folder. GPU lock files and transient logs are not committed.

## 12. Files

| File | Purpose |
|---|---|
| `rooms/slot-canyon-loft-v1/geometry_spec.json` | Generated loft spec: #377 stations/poses, ring and material parameters |
| `rooms/slot-canyon-loft-v1/loft_mesh.gd` | Continuous ring-sweep builder, triangulation, UVs, metrics |
| `rooms/slot-canyon-loft-v1/room.gd`, `room.tscn` | Standalone PSX walk scene, same-mesh collision, spawn/reset |
| `rooms/slot-canyon-loft-v1/test_room.gd` | Headless mechanical acceptance |
| `rooms/slot-canyon-loft-v1/captures/**` | 9 tracked review renders + manifest |
| `rooms/slot-canyon-loft-v1/capture_resource_run.json` | Guard block + direct render receipt |
| `fixture/loft_capture.gd` | One capture harness for all three scenes |
| `fixture/dump_loft_mesh.gd` | Headless mesh receipt (triangles, dihedrals, collision) |
| `scripts/generate_loft_spec.py` | Deterministic spec generator |
| `scripts/render_matched.py` | Matched three-scene renders + receipt |
| `scripts/capture_comparison.py` | Pose equality + per-pose image difference |
| `scripts/generate_pinned_hashes.py` | Generated hash ledger |
| `scripts/verify_candidate.py`, `scripts/test_verify_candidate.py` | Read-only verifier + 56 mutation tests |
| `provenance/*.json` | Render receipt, mesh metrics, comparison, pinned hashes |

No frozen file was modified: `catalog.json`, the library rooms,
`scripts/player.gd`, `godot_walk/project.godot`, `scenes/player.tscn` and
`MATERIAL_LANGUAGE.md` are untouched. No catalog entry or `layout_eligible`
change was made. The candidate directory contains no `adaptation_candidate.json`,
`operator_review.json`, `catalog_admission_decision.json` or accepted
adaptation.
