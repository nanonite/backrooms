# #380 — Canyon mesh 3/4: strata displacement and bounded subdivision

Date: 2026-12-09. Attempt 1/20. Non-commercial research only.

Status: **experimental candidate, pending operator review.** Nothing was
registered, calibrated, admitted to the catalog, pushed or closed.
`registration_accepted=false`, `scale_calibrated=false` and
`operator_approved=false` everywhere. The frozen files listed below are
byte-unchanged. The before/after captures are observations, not approval.

## Verdict

**The flat #379 wall spans now carry a deterministic horizontal-layer relief and
the mesh is still inside the PSX triangle budget.** The ring grows from 15 to 25
vertices (bounded wall subdivision) and the path is sampled at three rings per
station interval instead of four, so the mesh is **2 882 triangles** versus the
#379 **2 214** (+30.2 %, 96.1 % of the 3 000-triangle budget). The same
2 882-face mesh is the collider.

A value-noise strata field moves wall vertices laterally by at most **14.4 cm**
(mean square 7.6 cm), with layer spacing 0.90 m and a short soft ledge on each
layer. It is deterministic: the GDScript and Python implementations agree on all
25 spec probes to 1e-9, and two builds of the same spec hash identically. The
offset is faded to zero at the floor and at both caps, so the walked floor, the
floor-wall right angle and the cap seals do not move.

The width and walkability constraints hold:

- All 20 stations measured at the 1.0 m waist and 2.0 m overhang rays: the
  largest width deviation is **3.36 %** (waist 1.98 %), inside the declared
  **±13 %** scale band.
- The 0.3 m × 1.2 m player capsule is unblocked at **all 58 corridor rings**
  and at all 20 station centres.
- Full lead traversal and station teleport checks still settle on the floor.

The visual gain needs a careful statement. The before/after stills differ
(mean abs RGB **2.12/255**, up to **3.07** on the open-sky pose), and the wall
silhouette and overhang now show layered steps. But the project swatch materials
are **unshaded** and low-contrast, so a luminance-gradient "detail energy" proxy
is almost flat (**×1.0008**). The geometry now has the relief; how much of it
reads is mostly a **#381 (baked AO) and in-motion** question. The operator
decides whether the direction is worth walking.

## Inputs read

- [`../2026-12-09-canyon-uv/REPORT.md`](../2026-12-09-canyon-uv/REPORT.md) and
  the `slot-canyon-loft-uv-v1` room (the before scene: #379 spec, builder,
  captures, UV runs).
- [`../2026-12-09-canyon-loft/REPORT.md`](../2026-12-09-canyon-loft/REPORT.md)
  and `slot-canyon-loft-v1` (the #378 loft).
- [`../2026-12-09-measured-canyon-room/REPORT.md`](../2026-12-09-measured-canyon-room/REPORT.md)
  and the `slot-canyon-measured-v1` box-slab room.
- [`../2026-12-09-vggt-measure-openworld/REPORT.md`](../2026-12-09-vggt-measure-openworld/REPORT.md)
  and `measurement/A.json` (#376); the 20 stations and matched poses are
  asserted byte-identical to #379 and #377 before the spec is written.
- The accepted `slot-canyon-courtyard-v1` swatches and `crop_manifest.json`;
  the two derived #379 sheets are copied into the new room and verified by
  hash. No source PNG is edited.
- `godot_walk/room_catalog/MATERIAL_LANGUAGE.md` (read only), the pinned
  `scripts/player.gd` / `scenes/player.tscn`, and the project PSX compositor.
- Physically Based Rendering, 4th edition (pbr-book.org, contents verified):
  **§6.5 Triangle Meshes** (mesh shape and triangulation), **§10.1 Texture
  Sampling and Antialiasing**, **§10.2 Texture Coordinate Generation** (why
  the UV run is unchanged by lateral movement), **§10.3 Texture Interface and
  Basic Textures** and **§2 Monte Carlo Integration** (the mathematical
  background for the value noise and for the AO baking scheduled in #381). No
  offline renderer choice is imported; no integration or baking is claimed
  here.

No bulk ingestion, no VGGT run, no model download, no catalog change.

## 1. Bounded subdivision

`loft_mesh.gd` keeps the #379 ring topology but splits every wall span:

| Wall span | Segments added | Result |
|---|---:|---|
| floor edge → measured 1.5 m waist | 5 | 0.30 m vertical samples |
| waist → 2.25 m shoulder | 2 | 0.375 m samples |
| shoulder → authored rim | 3 | ~0.54 m samples |

Per side this is 11 wall vertices (10 segments) instead of 6. With the three
floor-interior vertices the ring is **25 vertices / 24 segments**. The path is
sampled at **3 rings per station interval** (58 real rings plus the two 0.5 m
end-extension rings = 60), because the wall detail carries the visual budget and
the path curvature is already smooth at 0.35 m spacing.

| Quantity | #379 | #380 |
|---|---:|---:|
| Ring vertices | 15 | 25 |
| Rings (incl. end extensions) | 79 | 60 |
| Corridor triangles | 2 184 | 2 832 |
| Cap triangles | 30 | 50 |
| **Total triangles** | **2 214** | **2 882** |
| Budget use | 73.8 % | 96.1 % |
| Floor triangles | 624 | 472 |
| Lower-wall triangles | 468 | 1 180 |
| Upper-wall triangles | 1 092 | 1 180 |

The surface labels are derived from the actual point heights, not from an
index list, so the left wall (emitted rim-first) cannot swap its lower/upper
parts. The lower/upper split is still exactly the measured 1.5 m waist:
`lower.max_v == upper.min_v == 0.3125` in the receipt.

## 2. Deterministic strata field

`strata_offset(u, y)` is a value-noise field with a vertical layer profile:

```
phase  = 0.06 m * value_noise(4u, 0, seed+17)
layer  = ledge_profile(frac((y + phase) / 0.90))
offset = 0.135*layer + 0.010*grain(u*5, y*8) + 0.002*fine(u*13, y*20)
```

- **Horizontal layering:** the layer term has a 0.90 m vertical period and only
  a 0.06 m path-dependent phase wobble, so the layers stay near-horizontal. The
  measured mean absolute height gradient is **4.77×** the path gradient
  (`horizontal_gradient_ratio`), above the 1.4 check bound.
- **Soft ledges, not steps:** each layer rises over 70 % of its period, drops
  through a short 16 % ledge and returns to zero. The profile is continuous at
  the wrap, so stacked layers never step.
- **Bounded and protected:** wall points move along the ring lateral direction
  only. The offset is multiplied by `clamp(0.11 · |x| / 0.147, 0.05, 1.0)`, so
  every point moves by at most 11 % of its own measured half-width. Two walls
  therefore change a width by at most 11 %, inside the declared 13 % band.
  The upper overhang gets less relief than the waist instead of a fixed
  amplitude.
- **Floor and caps:** the offset fades to zero over the lowest 0.18 m and over
  the first/last 5 % of the path; the floor, the floor edge, the floor-wall
  right angle (90°), the walked width and both cap rings are untouched.
- **Determinism:** `generate_displace_spec.py` mirrors the GDScript field
  bit-for-bit (32-bit integer hash, no trigonometric noise). The spec carries
  25 `(u, y, offset)` probes; the headless room test recomputes them from
  `loft_mesh.gd` and asserts ≤1e-6 agreement. Two builds of the same spec
  produce the same vertex hash.

Measured on the committed mesh:

| Quantity | Value |
|---|---:|
| Displaced wall points | 1 120 |
| Max outward offset | 0.1441 m |
| Max inward offset | 0.1441 m |
| RMS offset | 0.0758 m |
| Lowest displaced height | 0.18 m |
| Strata layer spacing | 0.90 m |
| Applied bound | 0.147 m |

## 3. Geometry, collision and smoothness

| Parameter | Value |
|---|---:|
| Stations | 20 (identical to #377/#379) |
| Path samples / corridor rings | 58 |
| Ring vertices / segments | 25 / 24 |
| Total triangles | 2 882 |
| Mesh bounds (AABB) | 14.66 × 4.40 × 16.46 m |
| Collision | the same 2 882 faces as one double-sided `ConcavePolygonShape3D` |
| Max wall cross-section dihedral | 57.90° (the measured waist overhang) |
| Max longitudinal dihedral | 17.54° |
| Floor-wall dihedral | 90.00° |
| Max lower-wall / upper-wall surface dihedral | 48.43° / 57.90° |

The independent room test also recomputes the wall maximum from the committed
mesh; it sees the lower/upper waist crease and the triangulation diagonals of
the warped quads, reaching **77.3°** and staying below the 80° rock-facet
bound (and the 90° floor-wall junction). The section/path metrics above stay at
the #379 bounds. The quads are now non-planar; the splitter prefers the
flatter diagonal when both diagonals are healthy, so the triangulation itself
does not add a spurious hard facet.

## 4. Width profile, capsule and walkability

`provenance/mesh_metrics.json` contains a 40-row width table (20 stations ×
2 sides) probed against the live collider at the 1.0 m waist and 2.0 m overhang
heights, with the profile reference interpolated from the same station anchors
the builder uses.

| Probe set | Max deviation | Reference | Bound |
|---|---:|---:|---:|
| Waist (1.0 m), all stations | 1.98 % | measured half-waist | 13 % |
| Overhang (2.0 m), all stations | 3.36 % | interpolated profile half-width | 13 % |
| Both | **3.36 %** | — | 13 % |

The worst row is station 1, side +1: the 2.0 m ray measures 1.0444 m against a
1.0104 m reference (+3.36 %). The 1.0 m waist ray is 1.7535 m against 1.7195 m
(+1.98 %).

Walkability (`test_room.gd`):

| Check | Result |
|---|---|
| Capsule at every corridor ring centre (58) | 0 blocked |
| Capsule at every station centre (20) | 0 blocked |
| Teleport-settle at every station | on floor |
| 50-step forward walk from spawn | on floor, distance in bounds |
| 90-step lead traversal from station 2 | on floor, travelled forward |
| R reset | returns to safe spawn |
| Missing-collider negative control | rays clear, then recover |

## 5. Captures: triangle count versus visual gain

Nine fixed poses (five matched views, four walk steps) at the 1.10 m eye height,
the pinned camera and the project PSX compositor:

| Scene | Room | Output | Manifest |
|---|---|---|---|
| Before (#379) | `slot-canyon-loft-uv-v1` | `evidence/2026-12-09-canyon-displace/captures/before/` (local) | `captures/before/capture_manifest.json` |
| After (#380) | `slot-canyon-displace-v1` | `rooms/slot-canyon-displace-v1/captures/` (tracked) | `captures/capture_manifest.json` |

The two manifests are pose-for-pose identical (ids, positions, targets, camera,
capture-pose spec SHA-256 `2e85a2c1…`). Per-pose image differences and the
luminance-gradient detail proxy are in
[`provenance/capture_comparison.json`](provenance/capture_comparison.json):

| Pose | Mean abs RGB diff | Detail energy before → after | Ratio |
|---|---:|---|---:|
| `spawn_up_corridor` | 2.70 | 5.845 → 5.807 | 0.994 |
| `walk_01_forward` | 2.27 | 5.706 → 5.729 | 1.004 |
| `west_wall_strata` | 1.27 | 5.363 → 5.348 | 0.997 |
| `open_sky_slot` | 3.07 | 5.626 → 5.648 | 1.004 |
| `bend_exit` | 1.87 | 5.556 → 5.568 | 1.002 |
| `walk_00_entry` | 2.23 | 5.384 → 5.380 | 0.999 |
| `walk_01_mid` | 2.14 | 5.887 → 5.902 | 1.003 |
| `walk_02_turn` | 2.24 | 5.502 → 5.528 | 1.005 |
| `walk_03_exit` | 1.31 | 5.350 → 5.352 | 1.000 |
| **All** | **2.12** | **5.580 → 5.585** | **1.001** |

**Reading the table honestly:** 24–41 % of pixels change per pose (the geometry
does move), and the spawn/open-sky views show the wall and rim silhouette
stepping into layers. But the high-frequency luminance energy is essentially
flat. The swatch material is `SHADING_MODE_UNSHADED` and the source crops are
low-contrast, so a still frame has almost no shading to reveal a 14 cm relief.
The triangle cost (+668 faces, +30 %) is therefore not justified by still-image
detail alone; the case for it is geometric relief, parallax while walking, and
the #381 AO bake that can shade these layers. That is the operator's call.

## 6. Capture guard block (recorded, not hidden)

The shared capture guard (`check_capture_headroom`) refused the renders because
an unrelated long-running `qemu-system-x86_64` PSOC VM is named in its
active-job probe. `nvidia-smi` showed ~1.3 GiB / 12.0 GiB VRAM used and 0–5 %
utilisation around the runs. The task-380 operator direction explicitly permits
render captures on the GPU at `DISPLAY=:1`, so the two short renders were run
directly and recorded in
[`provenance/render_before_after.json`](provenance/render_before_after.json):
`before_loft_uv_379` exit 0 in 4.22 s (peak child RSS 534 460 KiB),
`after_displace_380` exit 0 in 2.77 s (peak child RSS 536 388 KiB). The room
carries the same block in `capture_resource_run.json`. This is a **guard block,
not a clean guard receipt**.

## 7. Mechanical checks

Run on 2026-12-09.

| Check | Command | Result |
|---|---|---|
| Room test | `godot4 --headless --path godot_walk --script res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-displace-v1/test_room.gd` | `SLOT_CANYON_DISPLACE_TESTS_PASSED`, exit 0 |
| Mesh receipt | `godot4 --headless --path godot_walk --script res://evidence/2026-12-09-canyon-displace/fixture/dump_displace_mesh.gd -- --out=res://evidence/2026-12-09-canyon-displace/provenance/mesh_metrics.json` | 2 882 triangles, 4 surfaces, capsule 0/58, width max 3.36 %, exit 0 |
| Spec determinism | `python3 godot_walk/evidence/2026-12-09-canyon-displace/scripts/generate_displace_spec.py --check` | `MATCH 2e85a2c1…`, exit 0 |
| Field/verifier tests | `python3 -m pytest -q godot_walk/evidence/2026-12-09-canyon-displace/scripts` | 92 passed |
| Candidate verifier | `python3 godot_walk/evidence/2026-12-09-canyon-displace/scripts/verify_candidate.py --require-captures` | `PASS issue-380 …`, exit 0 |
| Hash ledger | `python3 godot_walk/evidence/2026-12-09-canyon-displace/scripts/generate_pinned_hashes.py --check` | `MATCH`, exit 0 |
| Capture comparison | `python3 godot_walk/evidence/2026-12-09-canyon-displace/scripts/capture_comparison.py --check` | `MATCH`, exit 0 |
| Godot scripts suite | `python3 -m pytest -q godot_walk/scripts` | **2 071 passed, 5 skipped, 96 subtests** |
| Splat pipeline suite | `/home/goya/anaconda3/envs/nerfstudio/bin/python -m pytest -q scripts/splat_pipeline/tests` | **937 passed** |
| Version table | `python3 godot_walk/scripts/version_table.py check` | exit 0 |
| Module chain versions | `python3 godot_walk/scripts/module_chain_versions.py check` | exit 0 |
| Library upgrade postcheck | `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0 |
| Ruff | `ruff check` / `ruff format --check` on the new Python files | clean |

The room test asserts the spec values, one `ArrayMesh` and no `BoxMesh`,
2 882 triangles, the 25/60 ring layout, nearest-filtered swatched surfaces, the
unchanged UV run (`lower.max_v == upper.min_v == 0.3125`, ≥40 distinct `u`), the
strata seed/spacing/bound, the spec probe match, two-build hash determinism,
horizontal-gradient dominance, untouched floor/caps, the same double-sided
collision mesh, the 13 % width band at every station, capsule clearance at all
rings and stations, waist/overhang/sky/floor rays, the collider negative
control, and the settle/teleport/walk/reset checks.

The verifier additionally checks the #379 spec and source hashes in the
derived-from block, the copied swatch manifest and sheets, the absence of pure
black, the pinned ledger, the candidate's absence from `catalog.json`, the
before/after pose equality, capture PNG sizes, and the presence of the strata
and width/capsule receipts. It does not require a particular detail-energy
ratio; the still-image finding above is reported, not hidden.

## 8. Pinned identities

The full ledger is [`provenance/pinned_hashes.json`](provenance/pinned_hashes.json)
(19 candidate, 12 evidence, 28 measurement-input and 5 frozen files). Key
SHA-256 values:

| Artifact | SHA-256 |
|---|---|
| `geometry_spec.json` | `2e85a2c19517b9230f2482c29bb213f82ff6bbbbace8a147057167c99f3d44e0` |
| `loft_mesh.gd` | `137da52c6242df7213935ceaff562610b62d94a79936a5d39b0169f351a915b7` |
| `room.gd` | `e317933fe7c651744f0e024ffb50ed9b2f8b4f6ca0fb18f6c749c4c693d88a66` |
| `room.tscn` | `fbfe62ea15e9daf20befa81a13220bdf0d71a6d731bc8f3f95bf6ad49c1f8b48` |
| `test_room.gd` | `fefc5a97b8981c0449216ed362197c990bfb91b1705661fafd20ecfebd627b1a` |
| `textures/wall_section_sheet.png` | `45967184785e39c0ee1ef80c77d948ae3a255ba29203a7f2b5c75a68a96546a7` |
| `textures/floor_sheet.png` | `41d0024643f3b11aea160dc60d6dfedf2d9f5b3a009fbda190642aaa439f2c1b` |
| `textures/swatch_atlas_manifest.json` | `79338d5f0db00dc570110767049c7be37e4ca10a8d3edc01a24c2288bfd51c22` |
| loft `captures/capture_manifest.json` | `2d5b12df9c3b132152bfe1b631e7e268ccbeca37856e44c95a0c40f651f7ec02` |
| `provenance/mesh_metrics.json` | `9424161fdbf3893036442c2be78b79a73cbda395be2376d9598c51b09209fe81` |
| `provenance/render_before_after.json` | `d67b3ef5cd72b5a01e45d9e1e7ff7efe57cd9f384750298ed8c3fa024f9b6f7d` |
| `provenance/capture_comparison.json` | `d44d355d95c1a9c86aad3854022c2b475833385c796cb1f04e984928c9885eb2` |
| frozen `catalog.json` | `fffa4e49157e0364…` |
| frozen `scripts/player.gd` | `67746b987e8db645…` |
| frozen `project.godot` | `a84e5567df657859…` |
| frozen `scenes/player.tscn` | `2fc7064e58713029…` |
| frozen `MATERIAL_LANGUAGE.md` | `0e479479da8069ec…` |

## 9. What the captures show (observations only)

- The spawn and walk views show layered wall relief: the lower wall now breaks
  into horizontal ridges instead of a smooth tube, and the far wall receives a
  stepped silhouette. The effect is strongest near the camera because the
  lateral offset is largest at the waist.
- The `open_sky_slot` pose shows the rim and overhang edge stepping into soft
  layers against the sky. This is the clearest read of the strata in a still.
- The `west_wall_strata` close-up remains soft and dark: the source crop is a
  shadowed wall, the material is unshaded, and the relief is visible mainly as
  texture warp. A mirror axis from the #379 sheet is still faintly present; it
  is a source-treatment symmetry, not a mesh seam.
- The floor is unchanged: the bottom of the wall is pinned at 0.18 m and the
  floor vertices are never displaced. The floor-wall corner is still 90°.
- The overhang is no longer a single smooth crease: the displaced waist edge
  reaches a 77.3° local crease where the lower wall meets the upper overhang.
  It is still below the 90° floor-wall junction and the room test bounds it.

## 10. Limitations

- The swatch materials are unshaded, so geometry relief has little surface
  shading in the still captures. The detail-energy proxy is ×1.0008. The
  visible gain in stills is silhouette and texture warp; the AO bake scheduled
  in #381 is the natural next step to shade these layers.
- The 0.90 m layer spacing is a low-poly exaggeration of the source strata, not
  a measured layer thickness. The source crops are too soft to recover real
  bedding thickness.
- The lateral amplitude (13.5 % component, 14.4 cm measured peak) is bounded by
  the 13 % width band, not by a geological measurement. On the narrow upper
  overhang the width scaling reduces it to at most 11 % of that local width.
- The path is sampled at three rings per station interval, coarser than #379's
  four. The longitudinal metric is better (17.54° versus 23.01°), so this did
  not introduce path faceting, but it does mean the wall relief has 0.35 m
  longitudinal resolution.
- The room test recomputes a 77.3° wall maximum including the lower/upper waist
  crease and warped-quad diagonals; the metadata section/path metrics do not
  count those cross-surface edges. Both are reported.
- The #377 measurement caveats remain: ±13 % declared scale, lower-bound wall
  height, VGGT path drift, and the authored 20 m U-turn.
- The guard block means the renders were not gated by the shared capture guard.
  The block and the direct-run receipt are recorded.
- Agents cannot judge appearance. The mechanical checks and the 2.12/255 image
  difference are not approval.

## 11. Pending the operator

- Walk the after scene and the #379 before scene at the same spawn, then decide
  whether the layered relief is the right direction for #381–#382.
- Decide whether the still-image detail (unshaded) is acceptable or whether the
  strata should wait for the #381 AO bake before the next candidate.
- Decide whether the 0.90 m layer spacing and the 14 cm peak offset are the
  right visual exaggeration, or whether a finer/fainter field is preferable.
- Any acceptance, catalog admission, integration, registration or scale claim
  remains a separate operator workflow. This report does not decide it.

## 12. Reproduce and walk

```bash
cd /mnt/sharedOs/backrooms-workspace

# Operator walk (GPU / DISPLAY=:1 if needed)
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-displace-v1/room.tscn
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-uv-v1/room.tscn
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v1/room.tscn
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/room.tscn

# 1. Rebuild / verify the deterministic spec
python3 godot_walk/evidence/2026-12-09-canyon-displace/scripts/generate_displace_spec.py
python3 godot_walk/evidence/2026-12-09-canyon-displace/scripts/generate_displace_spec.py --check

# 2. Room mechanical test
godot4 --headless --path godot_walk --script \
  res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-displace-v1/test_room.gd

# 3. Mesh receipt (triangles, dihedrals, strata stats, width table, capsule sweep)
godot4 --headless --path godot_walk --script \
  res://evidence/2026-12-09-canyon-displace/fixture/dump_displace_mesh.gd -- \
  --out=res://evidence/2026-12-09-canyon-displace/provenance/mesh_metrics.json

# 4. Fixed-pose before/after renders (the shared guard currently blocks on the
#    qemu VM; the operator direction permits direct renders at DISPLAY=:1)
python3 godot_walk/evidence/2026-12-09-canyon-displace/scripts/render_before_after.py \
  --before-out res://evidence/2026-12-09-canyon-displace/captures/before \
  --after-out res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-displace-v1/captures \
  --report godot_walk/evidence/2026-12-09-canyon-displace/provenance/render_before_after.json \
  --allow-unguarded
python3 godot_walk/evidence/2026-12-09-canyon-displace/scripts/capture_comparison.py

# 5. Field/verifier tests, ledger and candidate verifier
python3 -m pytest -q godot_walk/evidence/2026-12-09-canyon-displace/scripts
python3 godot_walk/evidence/2026-12-09-canyon-displace/scripts/generate_pinned_hashes.py
python3 godot_walk/evidence/2026-12-09-canyon-displace/scripts/verify_candidate.py --require-captures

# 6. Required suites
python3 -m pytest -q godot_walk/scripts
/home/goya/anaconda3/envs/nerfstudio/bin/python -m pytest -q scripts/splat_pipeline/tests
python3 godot_walk/scripts/version_table.py check
python3 godot_walk/scripts/module_chain_versions.py check
python3 godot_walk/scripts/library_upgrade.py postcheck
```

Runtime artifacts: the before renders, the after render copy and the receipts
are kept under the repository evidence ignore rule; the after review renders
are tracked in the room folder. GPU lock files and transient logs are not
committed.

## 13. Files

| File | Purpose |
|---|---|
| `rooms/slot-canyon-displace-v1/geometry_spec.json` | Generated #380 spec: #379 stations/poses/UV run, 25/60 ring layout, subdivision and strata blocks, probe table |
| `rooms/slot-canyon-displace-v1/loft_mesh.gd` | Bounded wall subdivision, deterministic strata field, same continuous sweep |
| `rooms/slot-canyon-displace-v1/room.gd`, `room.tscn` | Standalone PSX walk scene, same-mesh collision, spawn/reset |
| `rooms/slot-canyon-displace-v1/test_room.gd` | Headless acceptance: subdivision, determinism, width band, capsule sweep, walk |
| `rooms/slot-canyon-displace-v1/textures/*.png` | Copied #379 derived wall/floor sheets (byte-identical) |
| `rooms/slot-canyon-displace-v1/textures/swatch_atlas_manifest.json` | Copied #379 sheet manifest |
| `rooms/slot-canyon-displace-v1/captures/**` | 9 tracked review renders + manifest |
| `rooms/slot-canyon-displace-v1/capture_resource_run.json` | Guard block + direct render receipt |
| `evidence/2026-12-09-canyon-displace/fixture/dump_displace_mesh.gd` | Independent mesh, strata, width and capsule receipt |
| `evidence/2026-12-09-canyon-displace/fixture/displace_capture.gd` | Matched-capture harness |
| `evidence/2026-12-09-canyon-displace/scripts/generate_displace_spec.py` | Deterministic spec generator with the Python field mirror |
| `evidence/2026-12-09-canyon-displace/scripts/render_before_after.py` | Guarded/direct before/after renderer |
| `evidence/2026-12-09-canyon-displace/scripts/capture_comparison.py` | Pose match, image difference and detail proxy |
| `evidence/2026-12-09-canyon-displace/scripts/verify_candidate.py` | Read-only candidate verifier |
| `evidence/2026-12-09-canyon-displace/scripts/test_*.py` | Field/verifier tests |
| `evidence/2026-12-09-canyon-displace/scripts/generate_pinned_hashes.py` | Pin ledger |
| `evidence/2026-12-09-canyon-displace/provenance/*.json` | Mesh, render, comparison and ledger receipts |
