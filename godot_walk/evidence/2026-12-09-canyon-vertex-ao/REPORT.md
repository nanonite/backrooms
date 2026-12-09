# #381 — Canyon mesh 4/4: vertex-colour baked ambient occlusion

Date: 2026-12-09. Attempt 1/20. Non-commercial research only.

Status: **experimental candidate, pending operator review.** Nothing was
registered, calibrated, admitted to the catalog, pushed or closed.
`registration_accepted=false`, `scale_calibrated=false` and
`operator_approved=false` everywhere. The frozen files listed below are
byte-unchanged. The captures are observations, not approval.

## Verdict

**The #380 loft now carries an offline Monte Carlo ambient-occlusion and warm
top-light bake in its per-vertex colour channel, multiplied into the unshaded
nearest-filtered swatches.** The bake moves no geometry: the mesh is still the
#380 **2 882 triangles**, 25 vertices per ring, 60 rings, with the same
same-mesh collider, the same 13 % width band and the same capsule clearance.
The room is the new `slot-canyon-vertex-ao-v1`; the #380 room is untouched.

The bake is a 1 502-vertex grid (60 × 25 + 2 cap centres). It traces the
committed triangle shell with cosine-weighted hemisphere sampling (96 AO
rays/vertex), a 60° sky cone (24 rays/vertex), a 5-ray sun cone and a gentle
height/normal "topness" term. The result is a linear RGB multiplier in
**0.718 … 1.585** (mean **0.920**), with AO **0.000 … 1.000** (mean **0.157**,
σ **0.196**) and a warm top signal `mean(r − b)` that is **0.116** higher in the
top decile than in the bottom decile. The darkest baked luminance is **0.757**,
so the multiplier cannot itself produce a pure-black vertex.

The visual statement needs care. The swatches are unshaded, the derived crops
are already dark, and the panorama supplies most of the apparent light, so the
bake reads as a soft **low-frequency relight**: the fixed-pose stills change by
a mean absolute RGB of **3.96/255** (up to **5.92** on `west_wall_strata`), and
the luminance-gradient detail proxy moves from **5.583** to **5.756** (×1.031).
Near-black pixels (`max channel < 24`) in the nine matched poses fall from
**2 460 274** in the #377 measured room to **51 009** in #381 — the pure-black
box-slab regions are replaced by soft dark rock, and no frame contains a pure
black pixel. Vertices do not need to be black for the bake to be visible: the
wall base is darker than the rim by design, and the rim is warmed.

The operator decides whether this soft baked light is the right direction before
#382 (research only).

## Inputs read

- [`../2026-12-09-canyon-displace/REPORT.md`](../2026-12-09-canyon-displace/REPORT.md)
  and the `slot-canyon-displace-v1` room (the before scene: #380 spec, builder,
  captures, mesh receipt, guard block).
- [`../2026-12-09-canyon-uv/REPORT.md`](../2026-12-09-canyon-uv/REPORT.md) and
  `slot-canyon-loft-uv-v1` (the #379 arc-length UV run).
- [`../2026-12-09-canyon-loft/REPORT.md`](../2026-12-09-canyon-loft/REPORT.md)
  and `slot-canyon-loft-v1` (the #378 loft).
- [`../2026-12-09-measured-canyon-room/REPORT.md`](../2026-12-09-measured-canyon-room/REPORT.md)
  and `slot-canyon-measured-v1` (the #377 box-slab reference with the pure-black
  regions this task replaces).
- [`../2026-12-09-vggt-measure-openworld/REPORT.md`](../2026-12-09-vggt-measure-openworld/REPORT.md)
  and `measurement/A.json` (#376); the 20 stations and matched poses are
  asserted byte-identical before the #381 spec is written.
- The accepted `slot-canyon-courtyard-v1` swatches and `crop_manifest.json`;
  the two #379 derived sheets are copied into the new room unchanged and pinned
  by hash. No source PNG is edited.
- `godot_walk/room_catalog/MATERIAL_LANGUAGE.md` (read only), the pinned
  `scripts/player.gd` / `scenes/player.tscn`, and the project PSX compositor.
- Physically Based Rendering, 4th edition (pbr-book.org, contents verified):
  **§2 Monte Carlo Integration** — §2.1 the estimator and §2.3 sampling by
  inversion (the cosine-weighted hemisphere law) — **§6.5 Triangle Meshes**
  (the shell and its two-sided intersection), **§10.1 Texture Sampling and
  Antialiasing**, **§10.2 Texture Coordinate Generation** and **§10.3 Texture
  Interface and Basic Textures** (why a vertex multiplier preserves the #379 UV
  run and nearest filtering). The book is an offline renderer; only the
  integration and sampling math is imported. No Blender/VGGT model is
  downloaded and no offline renderer is run.

No bulk ingestion, no model download, no catalog change.

## 1. Method

### 1.1 Bake geometry

`dump_bake_geometry.gd` rebuilds the committed loft from the #381 spec with the
same builder the room uses, then writes one unique record per grid id:

- 60 rings × 25 ring vertices = **1 500** grid points;
- two cap-centre ids = **1 502** vertices;
- the **2 882** triangle ids already used by the builder;
- area-weighted smooth vertex normals (the sum of incident face normals,
  normalised) and the loft surface label.

The normals point into the corridor for the walls and floor (the same side the
camera sees) and outward at the two end caps. The bake traces the shell
two-sided, so the opposite wall always occludes; the cap centres are included
but are not visible from inside the tube.

### 1.2 Monte Carlo ambient occlusion

For each vertex `p` with inward normal `n`:

```
omega_i ~ cosine-weighted hemisphere around n     (PBRT §2.3 inversion)
AO      = 1 - (1/N) * sum_i V(p + n*eps, omega_i)
```

with `N = 96`, `eps = 0.002 m`, `max distance = 60 m`, a PCG64 generator seeded
with **381** and an independent draw per vertex. `V` is a two-sided
Möller–Trumbore test against every triangle; self-hits are rejected by the
normal offset and `t > eps`. This is the canonical ambient-occlusion estimator:
the cosine factor is in the sampling density, so the mean visibility is the AO.

### 1.3 Warm top light

A second 24-ray cone (60° half-angle) around world +Y gives `sky`, and five
rays in a 6° cone around a high sun direction `(0.28, 0.90, 0.34)` give a soft
`sun` visibility. The vertex colour is then built from four bounded terms:

```
topness = clamp(0.65 * height/4.402 + 0.35 * max(n.y, 0), 0, 1)
light   = 0.60*AO + 0.25*sky + 0.15*topness
gain    = 0.74 + 0.82*light                       # 0.74 .. 1.56
sun     = 0.14 * max(n·sun_dir, 0)^1.2 * sun_vis * (1.0, 0.82, 0.60)
warm    = 0.05 + 0.09*topness
tint    = (1 + 0.55*warm, 1 + 0.10*warm, 1 - 0.75*warm)
colour  = clamp(gain * tint + sun, 0, 4)
```

The ambient term is deliberately lifted (`0.74` floor) so the slot's deep
geometry is *soft occlusion*, not black; the warm term is strongest on high,
up-facing vertices. The full field and every constant are recorded in the spec
and in `ao_bake.json`, and the verifier recomputes each colour from its own
`ao`, `sky`, `sun`, `topness` and normal to 2e-4.

### 1.4 Applying it

`loft_mesh.gd` reads `ao_bake.json`, builds a `PackedColorArray` indexed by grid
id, and calls `SurfaceTool.set_color` for every triangle corner. The material
keeps its nearest-filtered albedo texture and `SHADING_MODE_UNSHADED`, and adds
`vertex_color_use_as_albedo = true`, `vertex_color_is_srgb = false`. The UVs,
the swatch sheets, the collision faces and the PSX compositor are unchanged.

## 2. Bake measurements

`provenance/bake_geometry.json` and the room's `ao_bake.json`:

| Quantity | Value |
|---|---:|
| Grid vertices | 1 502 (60 × 25 + 2 caps) |
| Triangles traced | 2 882 |
| AO samples / vertex | 96 |
| Sky-cone samples / vertex | 24 |
| Sun-cone samples / vertex | 5 |
| Seed | 381 |
| AO min / max / mean / σ | 0.000 / 1.000 / 0.157 / 0.196 |
| Sky visibility mean | 0.276 |
| Sun visibility mean | 0.312 |
| Colour min / max / mean | 0.718 / 1.585 / 0.920 |
| Luminance min / max / mean | 0.757 / 1.523 / 0.933 |
| Warm top decile minus bottom decile (`r − b`) | 0.116 |
| Vertices with AO < 0.6 | 96.4 % |

Per surface (from the same bake records):

| Surface | Vertices | AO mean | AO min | Sky mean | Luminance range |
|---|---:|---:|---:|---:|---|
| Floor | 240 | 0.189 | 0.021 | 0.212 | 0.817 … 1.386 |
| Lower wall | 600 | 0.069 | 0.000 | 0.108 | 0.757 … 1.433 |
| Upper wall / overhang | 660 | 0.225 | 0.000 | 0.452 | 0.782 … 1.523 |
| Cap centres | 2 | 0.547 | 0.094 | 0.250 | 0.885 … 1.364 |

The low lower-wall AO is the point of the slot: a 1.4–2.4 m floor between 3.6 m
walls sees only a narrow sky cone. The upper wall is brighter because the
overhang opens toward the rim. The floor sits between the two and is warmest
near the entry where the camera walks.

## 3. Geometry, collision and walkability are unchanged

The bake is a colour-channel write only. `mesh_metrics.json` and the room test
confirm:

| Quantity | #380 | #381 |
|---|---:|---:|
| Triangles | 2 882 | 2 882 |
| Ring vertices / rings | 25 / 60 | 25 / 60 |
| Surfaces | floor / lower / upper / cap | same |
| Collision faces | 2 882, double-sided `ConcavePolygonShape3D` | same |
| Vertex hash | unchanged (`mesh_vertex_hash_sha256`) | unchanged |
| New colour hash | white | `mesh_colour_hash_sha256` |
| Max wall cross-section dihedral | 57.90° | 57.90° |
| Max longitudinal dihedral | 17.54° | 17.54° |
| Floor-wall dihedral | 90.00° | 90.00° |
| Waist width deviation | 1.98 % | 1.98 % |
| Overhang width deviation | 3.36 % | 3.36 % |
| Capsule blocked (58 rings + 20 stations) | 0 | 0 |
| Teleport / forward / lead walk / reset | pass | pass |

The room test additionally proves the colour hash changes when the bake is
supplied, that the geometry hash does not, that every surface carries
`ARRAY_COLOR` of the right length, and that a white (no-bake) build has a
different colour hash.

## 4. Captures: with and without the bake

Nine fixed poses (five matched views, four walk steps) at the 1.10 m eye
height, the pinned camera and the project PSX compositor:

| Scene | Room | Output | Manifest |
|---|---|---|---|
| Before (#380, bake off) | `slot-canyon-displace-v1` | `evidence/2026-12-09-canyon-vertex-ao/captures/before/` (local) | `captures/before/capture_manifest.json` |
| After (#381, bake on) | `slot-canyon-vertex-ao-v1` | `rooms/slot-canyon-vertex-ao-v1/captures/` (tracked) | `captures/capture_manifest.json` |

The two manifests are pose-for-pose identical (ids, positions, targets, camera,
capture-pose spec SHA-256). Per-pose differences, detail energy and near-black
counts are in
[`provenance/capture_comparison.json`](provenance/capture_comparison.json):

| Pose | Mean abs RGB diff | Changed pixels | Detail before → after | Ratio | Near-black #377 → #380 → #381 |
|---|---:|---:|---|---:|---|
| `spawn_up_corridor` | 5.24 | 75.3 % | 5.806 → 5.654 | 0.974 | 299 578 → 5 426 → 5 691 |
| `walk_01_forward` | 5.31 | 76.2 % | 5.734 → 5.638 | 0.983 | 306 608 → 5 555 → 5 647 |
| `west_wall_strata` | 5.92 | 82.7 % | 5.353 → 5.695 | 1.064 | 407 771 → 0 → 79 |
| `open_sky_slot` | 3.56 | 54.6 % | 5.645 → 5.951 | 1.054 | 280 175 → 997 → 1 003 |
| `bend_exit` | 2.13 | 35.7 % | 5.564 → 6.041 | 1.086 | 202 606 → 14 012 → 14 047 |
| `walk_00_entry` | 4.98 | 74.2 % | 5.372 → 6.222 | 1.158 | 280 989 → 7 698 → 9 469 |
| `walk_01_mid` | 4.33 | 64.2 % | 5.904 → 5.446 | 0.922 | 273 649 → 1 415 → 1 581 |
| `walk_02_turn` | 2.59 | 42.2 % | 5.519 → 5.737 | 1.039 | 226 736 → 13 131 → 13 195 |
| `walk_03_exit` | 1.57 | 26.6 % | 5.353 → 5.425 | 1.013 | 182 162 → 222 → 297 |
| **All** | **3.96** | — | **5.583 → 5.756** | **1.031** | **2 460 274 → 48 456 → 51 009** |

The proxy is mixed by pose: the entry and bend views gain high-frequency
shading as the bake separates wall layers; `walk_01_mid` loses a little where
the bake darkens a broad wall face. The mean is positive (×1.031). This is not
a claim of "better"; it is a measurement of the relight.

**The #377 black-region question.** The #377 box-slab captures have 0.27–0.55
near-black fractions per pose and tens of thousands of exact `0,0,0` pixels.
#380 already lifted the swatch black point; #381 adds the baked soft occlusion.
The nine matched poses now hold **51 009** near-black pixels in total versus
**2 460 274** for #377, and **zero** pure-black pixels in every #381 capture.
The small rise from #380 (48 456 → 51 009, +2 553) is the AO darkening deep
wall bands; it is reported, not hidden.

## 5. Capture guard block (recorded, not hidden)

The shared capture guard (`check_capture_headroom`) still refused the renders
because an unrelated long-running `qemu-system-x86_64` PSOC VM is named in its
active-job probe. The task-381 operator direction explicitly permits render
captures on the GPU at `DISPLAY=:1`, so the two short renders were run directly
and recorded in
[`provenance/render_before_after.json`](provenance/render_before_after.json)
and in the room's `capture_resource_run.json`:
`before_displace_380` exit 0 in 4.22 s (peak child RSS 536 668 KiB),
`after_vertex_ao_381` exit 0 in 2.77 s (peak child RSS 540 420 KiB). This is a
**guard block, not a clean guard receipt**.

## 6. Mechanical checks

Run on 2026-12-09.

| Check | Command | Result |
|---|---|---|
| Room test | `godot4 --headless --path godot_walk --script res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-vertex-ao-v1/test_room.gd` | `SLOT_CANYON_VERTEX_AO_TESTS_PASSED`, exit 0 |
| Bake geometry | `godot4 --headless --path godot_walk --script res://evidence/2026-12-09-canyon-vertex-ao/fixture/dump_bake_geometry.gd -- --out=res://evidence/2026-12-09-canyon-vertex-ao/provenance/bake_geometry.json` | 1 502 vertices, 2 882 triangles, exit 0 |
| Mesh receipt | `godot4 --headless --path godot_walk --script res://evidence/2026-12-09-canyon-vertex-ao/fixture/dump_ao_mesh.gd -- --out=res://evidence/2026-12-09-canyon-vertex-ao/provenance/mesh_metrics.json` | 2 882 triangles, 4 surfaces, colour 0.718…1.585, AO σ 0.196, capsule 0/58, width max 3.36 %, exit 0 |
| Spec determinism | `python3 godot_walk/evidence/2026-12-09-canyon-vertex-ao/scripts/generate_ao_spec.py --check` | `MATCH ef4476a8…`, exit 0 |
| Bake determinism | `python3 godot_walk/evidence/2026-12-09-canyon-vertex-ao/scripts/bake_vertex_ao.py --check` | `MATCH 8c6dbb4f…`, exit 0 |
| Evidence tests | `python3 -m pytest -q godot_walk/evidence/2026-12-09-canyon-vertex-ao/scripts` | **64 passed** |
| Candidate verifier | `python3 godot_walk/evidence/2026-12-09-canyon-vertex-ao/scripts/verify_candidate.py --require-captures` | `PASS issue-381 …`, exit 0 |
| Hash ledger | `python3 godot_walk/evidence/2026-12-09-canyon-vertex-ao/scripts/generate_pinned_hashes.py --check` | `MATCH fa8ed306…`, exit 0 |
| Capture comparison | `python3 godot_walk/evidence/2026-12-09-canyon-vertex-ao/scripts/capture_comparison.py --check` | `MATCH 236fc306…`, exit 0 |
| Godot scripts suite | `python3 -m pytest -q godot_walk/scripts` | **2 071 passed, 5 skipped, 96 subtests** |
| Splat pipeline suite | `/home/goya/anaconda3/envs/nerfstudio/bin/python -m pytest -q scripts/splat_pipeline/tests` | **937 passed** |
| Version table | `python3 godot_walk/scripts/version_table.py check` | exit 0 |
| Module chain versions | `python3 godot_walk/scripts/module_chain_versions.py check` | exit 0 |
| Library upgrade postcheck | `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0 |
| Ruff | `ruff check` / `ruff format --check` on the new Python files | clean |

The room test asserts the spec, one `ArrayMesh` and no `BoxMesh`, 2 882
triangles, the 25/60 ring layout, nearest-filtered unshaded swatches with
`vertex_color_use_as_albedo`, the unchanged UV run, the strata field, the two
build hashes, the AO bake issue/seed/spec hash/dense ids, the soft colour range,
the warm top delta, the upper band being brighter than the lower band, the
same-mesh collision, the 13 % width band, capsule clearance, and the
settle/teleport/walk/reset checks.

The verifier additionally recomputes every baked colour from the documented
formula, recomputes the bake statistics from the vertex records, checks the
bake's geometry and spec hashes, the surface colour statistics and material
flags, the pinned ledger, the candidate's absence from `catalog.json`, the
before/after pose equality, the #377 near-black reduction, PNG sizes, and the
render-receipt guard block and labels.

## 7. Pinned identities

The full ledger is [`provenance/pinned_hashes.json`](provenance/pinned_hashes.json)
(20 candidate, 15 evidence, 38 measurement-input and 5 frozen files). Key
SHA-256 values:

| Artifact | SHA-256 |
|---|---|
| `geometry_spec.json` | `ef4476a8ebbf3fbca5ed1306fe6aebba3c9a32edb23d29a7bd546e0ac1f37811` |
| `ao_bake.json` | `8c6dbb4f4b8e96e29e472e6a84c9eac713a3986a557c8df1cb9d85f204cfaff7` |
| `loft_mesh.gd` | `45fb27bfc9a88be844d849f9355abd07933ef21994fa3bb6a9e3df52e74dbe44` |
| `room.gd` | `588b5dd1493be3e794e076260f7a29c58cccb88627382367c374a98e188774ea` |
| `room.tscn` | `b3cf14acddc99c5b51c3a83f71cc66c08356a6b00ee07ed342399e3958ba2fb2` |
| `test_room.gd` | `1cffb189772adb130eba48f47d4e52ed9cbf0a28488d31115d7b1b66cd48b9d4` |
| `textures/wall_section_sheet.png` | `45967184785e39c0ee1ef80c77d948ae3a255ba29203a7f2b5c75a68a96546a7` |
| `textures/floor_sheet.png` | `41d0024643f3b11aea160dc60d6dfedf2d9f5b3a009fbda190642aaa439f2c1b` |
| `textures/swatch_atlas_manifest.json` | `79338d5f0db00dc570110767049c7be37e4ca10a8d3edc01a24c2288bfd51c22` |
| `captures/capture_manifest.json` | `3735eeb37736b4edeaf5e6777651e660be1ca0c55eb911d9ef2fc28a56e9f97b` |
| `provenance/bake_geometry.json` | `9621f31ab0b0c1425082ae331c308a701a9a6f5b5dfda9af287f40baa755cae1` |
| `provenance/mesh_metrics.json` | `4088c24c69720f1600593bae72c437628eb39753369ce0056a694735e3b80933` |
| `provenance/capture_comparison.json` | `236fc306216dacf1422c2bd31440ac3eea41b9e823d09db4e3424000e62b1f17` |
| `provenance/render_before_after.json` | `a263c3ca5f6ceb2a1a26d6f64091f8f30d652f7ee5a01879df9750da776bbcb2` |
| frozen `catalog.json` | `fffa4e49157e0364…` |
| frozen `scripts/player.gd` | `67746b987e8db645…` |
| frozen `project.godot` | `a84e5567df657859…` |
| frozen `scenes/player.tscn` | `2fc7064e58713029…` |
| frozen `MATERIAL_LANGUAGE.md` | `0e479479da8069ec…` |

## 8. What the captures show (observations only)

- The entry and spawn views darken toward the floor and along the lower wall,
  with a warmer, brighter rim and floor near the camera. The baked gradient
  follows the wall section, not the texture tiles.
- `west_wall_strata` gains the clearest shading: the wall no longer reads as a
  uniformly dark crop; the baked occlusion separates the lower wall from the
  warmer overhang. Its near-black count goes 0 → 79, from the extra darkening,
  while detail energy rises ×1.064.
- `open_sky_slot` keeps the bright sky and warm rim; the bake mostly adds
  contrast on the left wall and the floor edge.
- `walk_01_mid` is the one pose where the gradient proxy drops (×0.922): a
  broad, texture-dominated wall face is darkened without new high-frequency
  structure. That is an honest limit of a per-vertex bake on a 25-vertex ring.
- No frame contains a pure `(0,0,0)` pixel. The darkest max-channel value is
  11/255, the same as the #380 before scene; the bake adds no new black point.
- The floor keeps its #379 swatch run; the bake does not alter UVs or nearest
  filtering.

## 9. Limitations

- The bake is per vertex on a 60 × 25 grid, so the AO gradient is limited to the
  ring spacing (0.30–0.54 m vertically, 0.33 m along the path). A 2 882-triangle
  PSX mesh cannot carry fine contact shadows; the detail is low-frequency.
- The slot's narrow geometry means the canonical AO is genuinely low (mean
  0.157). The ambient floor (0.74) and the warm term are an artistic lift, not a
  physical radiance solution. No multi-bounce light transport is solved.
- The mesh normals are smooth averages; at the floor-wall edge and the cap
  rings they blend wall and floor faces. The cap centres and the end rings are
  not visible from the walkable tube, so their bake is not curated.
- The swatch materials are unshaded and dark; the bake multiplies them, so the
  darkest crop texels can still reach 17–22/255 after darkening. They are not
  pure black, but they are near-black. The #377 pure-black regions are gone.
- The 60° sky cone is a stylised sky visibility, not the panorama's actual
  radiance. The warm sun colour is authored, not measured.
- The bake is deterministic on this machine with numpy 1.26.1 / PCG64; the
  full-mesh `--check` is the reproducibility gate. It takes about 1.5–2 minutes
  because the ray caster is a transparent numpy Möller–Trumbore loop, not an
  optimised BVH.
- The guard block means the renders were not gated by the shared capture guard.
  The block and the direct-run receipt are recorded.
- Agents cannot judge appearance. The mechanical checks, the 3.96/255 image
  difference and the near-black reduction are not approval.
- The #377 measurement caveats remain: ±13 % declared scale, lower-bound wall
  height, VGGT path drift, and the authored 20 m U-turn.

## 10. Pending the operator

- Walk the #381 after scene and the #380 before scene at the same spawn, then
  decide whether the baked soft occlusion is the right lighting direction for
  the canyon.
- Decide whether the ambient lift (0.74 floor) should be lower for more
  contrast or higher for a softer, flatter PS1 look.
- Decide whether the warm top falloff is strong enough or should be pushed
  further at the rim.
- Any acceptance, catalog admission, integration, registration or scale claim
  remains a separate operator workflow. This report does not decide it.
- #382 is research only; no model download or pipeline run is part of this
  report.

## 11. Reproduce and walk

```bash
cd /mnt/sharedOs/backrooms-workspace

# Operator walk (GPU / DISPLAY=:1 if needed)
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-vertex-ao-v1/room.tscn
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-displace-v1/room.tscn
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-uv-v1/room.tscn
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v1/room.tscn
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/room.tscn

# 1. Rebuild / verify the deterministic spec
python3 godot_walk/evidence/2026-12-09-canyon-vertex-ao/scripts/generate_ao_spec.py
python3 godot_walk/evidence/2026-12-09-canyon-vertex-ao/scripts/generate_ao_spec.py --check

# 2. Dump the exact bake geometry, then bake the vertex colours
godot4 --headless --path godot_walk --script \
  res://evidence/2026-12-09-canyon-vertex-ao/fixture/dump_bake_geometry.gd -- \
  --out=res://evidence/2026-12-09-canyon-vertex-ao/provenance/bake_geometry.json
python3 godot_walk/evidence/2026-12-09-canyon-vertex-ao/scripts/bake_vertex_ao.py
python3 godot_walk/evidence/2026-12-09-canyon-vertex-ao/scripts/bake_vertex_ao.py --check

# 3. Room mechanical test
godot4 --headless --path godot_walk --script \
  res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-vertex-ao-v1/test_room.gd

# 4. Mesh + AO receipt
godot4 --headless --path godot_walk --script \
  res://evidence/2026-12-09-canyon-vertex-ao/fixture/dump_ao_mesh.gd -- \
  --out=res://evidence/2026-12-09-canyon-vertex-ao/provenance/mesh_metrics.json

# 5. Fixed-pose before/after renders (the shared guard blocks on the qemu VM;
#    the operator direction permits direct renders at DISPLAY=:1)
python3 godot_walk/evidence/2026-12-09-canyon-vertex-ao/scripts/render_before_after.py \
  --before-out res://evidence/2026-12-09-canyon-vertex-ao/captures/before \
  --after-out res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-vertex-ao-v1/captures \
  --report godot_walk/evidence/2026-12-09-canyon-vertex-ao/provenance/render_before_after.json \
  --allow-unguarded
python3 godot_walk/evidence/2026-12-09-canyon-vertex-ao/scripts/capture_comparison.py
python3 godot_walk/evidence/2026-12-09-canyon-vertex-ao/scripts/capture_comparison.py --check

# 6. Evidence tests, ledger and candidate verifier
python3 -m pytest -q godot_walk/evidence/2026-12-09-canyon-vertex-ao/scripts
python3 godot_walk/evidence/2026-12-09-canyon-vertex-ao/scripts/generate_pinned_hashes.py
python3 godot_walk/evidence/2026-12-09-canyon-vertex-ao/scripts/verify_candidate.py --require-captures

# 7. Required suites
python3 -m pytest -q godot_walk/scripts
/home/goya/anaconda3/envs/nerfstudio/bin/python -m pytest -q scripts/splat_pipeline/tests
python3 godot_walk/scripts/version_table.py check
python3 godot_walk/scripts/module_chain_versions.py check
python3 godot_walk/scripts/library_upgrade.py postcheck
```

Runtime artifacts: the before renders live under the evidence ignore rule; the
after review renders are tracked in the room folder. GPU lock files and
transient logs are not committed.

## 12. Files

| File | Purpose |
|---|---|
| `rooms/slot-canyon-vertex-ao-v1/geometry_spec.json` | Generated #381 spec: #380 geometry/UV/strata, new `vertex_ao` block and bake provenance |
| `rooms/slot-canyon-vertex-ao-v1/ao_bake.json` | Deterministic 1 502-vertex AO/sky/sun/colour bake with statistics |
| `rooms/slot-canyon-vertex-ao-v1/loft_mesh.gd` | #380 builder plus `ARRAY_COLOR` application and bake-geometry export |
| `rooms/slot-canyon-vertex-ao-v1/room.gd`, `room.tscn` | Standalone PSX walk scene; `vertex_color_use_as_albedo`, same-mesh collision |
| `rooms/slot-canyon-vertex-ao-v1/test_room.gd` | Headless acceptance: geometry, bake, colour range, warmth, width band, capsule sweep, walk |
| `rooms/slot-canyon-vertex-ao-v1/textures/*.png` | Copied #379 derived sheets (byte-identical) |
| `rooms/slot-canyon-vertex-ao-v1/textures/swatch_atlas_manifest.json` | Copied #379 sheet manifest |
| `rooms/slot-canyon-vertex-ao-v1/captures/**` | 9 tracked review renders + manifest |
| `rooms/slot-canyon-vertex-ao-v1/capture_resource_run.json` | Guard block + direct render receipt |
| `evidence/2026-12-09-canyon-vertex-ao/fixture/dump_bake_geometry.gd` | Exact bake geometry and mesh hash dump |
| `evidence/2026-12-09-canyon-vertex-ao/fixture/dump_ao_mesh.gd` | Independent mesh, colour, width and capsule receipt |
| `evidence/2026-12-09-canyon-vertex-ao/fixture/ao_capture.gd` | Matched-capture harness |
| `evidence/2026-12-09-canyon-vertex-ao/scripts/generate_ao_spec.py` | Deterministic #381 spec generator |
| `evidence/2026-12-09-canyon-vertex-ao/scripts/bake_vertex_ao.py` | Numpy Monte Carlo AO/sky/sun bake with `--check` |
| `evidence/2026-12-09-canyon-vertex-ao/scripts/render_before_after.py` | Guarded/direct before/after renderer |
| `evidence/2026-12-09-canyon-vertex-ao/scripts/capture_comparison.py` | Pose match, image difference, detail proxy and #377 near-black reference |
| `evidence/2026-12-09-canyon-vertex-ao/scripts/verify_candidate.py` | Read-only candidate verifier |
| `evidence/2026-12-09-canyon-vertex-ao/scripts/test_*.py` | Bake-math and verifier mutation tests |
| `evidence/2026-12-09-canyon-vertex-ao/scripts/generate_pinned_hashes.py` | Pin ledger |
| `evidence/2026-12-09-canyon-vertex-ao/provenance/*.json` | Bake geometry, mesh, render, comparison and ledger receipts |
