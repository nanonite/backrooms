# #374 — Splat-to-mesh polish route: VGGT mesh, Blender cleanup/material, GLB walk beside the library room

Date: 2026-12-08. Attempt 1/20. Inputs read: #373
(`godot_walk/evidence/2026-12-08-splat-parity-walk/REPORT.md`), the ordered
plan in `2026-12-08-splat-parity-research/PARITY_PROPOSAL.md`, #230/#314
(`docs/BLENDER_GAUSSIAN_SPLAT_RESEARCH_NOTE.md`), and the existing mesh scripts
`extract_mesh.sh`, `mesh_photogrammetry.sh`, `blender_cleanup_mesh.py`,
`decimate_to_glb.py`, `texture_mesh_from_views.py` and `stage_mesh_scene.py`.
Non-commercial research only.

**Verdict: no-go for this mesh as a polish route on the saved input.** Two mesh
candidates were produced from the same saved chevron cross-corridor inputs as
#373 — the 20 registered VGGT cameras, the VGGT point export and the same frame
set; no new video, no Hunyuan, no training run. Both are visibly worse than both
the library room and the #373 splat on the review route:

| Candidate | Geometry | Surface detail | Coverage | Walkability |
|---|---|---|---|---|
| `mesh_chevron_cross_corridor_z_vggt_seed101` (photo-atlas) | Poisson from 150k VGGT points, Blender-cleaned, 181,505 tris | crisp where a surface exists; no streaks | fragmented; 20–40 % of each matched frame is empty | player stands at spawn; 7/20 camera positions have a floor after a normal flip, 0/20 as exported |
| `mesh_chevron_cross_corridor_z_psx_seed101` (material-language variant) | same geometry + non-manifold fill, Smart UV, PSX source textures | large featureless wallpaper/floor blobs | same voids; hole fill closes nothing useful | not re-probed; same floor holes |
| library room A | authored, continuous | wallpaper/trim/lamps continuous | complete | designed walk |
| splat pass `fv101` (#373) | trained Gaussians | streaky surfaces, floaters | one-sided, 100 % dark reverse | 18/18 load checks, 8.4 m route |

The Blender idea is not disproven as a *step* — headless Blender 5.3.1 cleaned,
scaled, UV-mapped, textured and exported GLB exactly as asked, and the result
loads and stands a player. What fails is the input geometry. The saved VGGT
export is a 150k-point, one-directional sample, and Poisson closes observed
space into blobs while leaving unobserved space open. That is the finding this
run contributes to #314/#230: Blender is not the bottleneck.

## 1. What was run

### 1.1 Inputs

The seed101 VGGT freeview scene from #371/#373, reused byte for byte:

| Input | Value |
|---|---|
| Images | 20 × 1920×1080, `train_00…train_14` + `evalnear_*` + `evalfar_*` |
| Sparse model | `…/run/datasets/vggt/sparse/0`, 20 PINHOLE cameras, 150,000 points, **0 tracks** |
| VGGT geometry sidecar | `…/run/datasets/vggt/vggt_geometry.npz` (points, colours, per-point frame and pixel) |
| Frame set | same as #373 (`4c9ced2bfd03a1e7…`) |
| Splat reference | `…/scene/scene.ply`, SHA-256 `96724ee8a67981753ac93471f779172d39ae10bf436b54b210ab04da63e234d7` (= #373 `fv101`) |

### 1.2 Final mesh route

```bash
C=~/anaconda3/envs/nerfstudio/bin/colmap
S=/mnt/sharedOs/backrooms-track-a-runtime/splat-mesh-polish/work/chevron_cross_corridor_z_vggt_freeview_seed101
V=/mnt/sharedOs/backrooms-track-a-runtime/splat-full-extent/2026-12-07-vggt-full/chevron_cross_corridor_z/run/datasets/vggt/vggt_geometry.npz

# surfaces from the saved point export
python scripts/splat_pipeline/poisson_mesh_from_points.py \
  --numpy-geometry "$V" --output "$S/mesh_vggt_poisson.obj" --depth 9

# per-face projection of the 20 registered source frames, Y-up baked in
python scripts/splat_pipeline/texture_mesh_from_views.py \
  --mesh "$S/mesh_vggt_poisson.obj" \
  --reconstruction "$S/dense/sparse" --images "$S/dense/images" \
  --output "$S/textured_mesh" --minimum-textured-fraction 0.2

# headless Blender cleanup, 2.4 m vertical extent (the #373 declared clear height), export GLB
blender --background --python scripts/splat_pipeline/blender_cleanup_mesh.py -- \
  --scene-dir "$S" --input-mesh "$S/textured_mesh/mesh.obj" \
  --textures-dir data/textures --target-tris 500000 --min-footprint 1.5 \
  --doorway-height 2.4

# camera mapping report used by the evidence builder and the floor probe
python scripts/splat_pipeline/stage_mesh_scene.py --scene-dir "$S" \
  --project-dir godot_walk --scene-name mesh_chevron_cross_corridor_z_vggt_seed101
```

`texture_mesh_from_views.py` textured **181,898 / 232,571 faces (78.2 %)** from
all 20 views. Blender removed 49 fragments under 50 faces, kept 17 components,
scaled by **2.714792** and exported **181,505 triangles / 544,061 vertices**,
6.169 × 9.505 × 2.400 m. The material variant used the same mesh with
`--restyle-materials` and a `data/textures`-style directory made from the PSX
source textures (`wallpaper_source_video.png` → front/side, `floor_source_video`
→ floor, `ceiling_source_video` → ceiling):

```bash
blender --background --python scripts/splat_pipeline/blender_cleanup_mesh.py -- \
  --scene-dir /mnt/sharedOs/backrooms-track-a-runtime/splat-mesh-polish/work/chevron_cross_corridor_z_mesh_psx \
  --input-mesh "$S/textured_mesh/mesh.obj" \
  --textures-dir /mnt/sharedOs/backrooms-track-a-runtime/splat-mesh-polish/textures_psx \
  --target-tris 500000 --min-footprint 1.5 --doorway-height 2.4 --restyle-materials
```

### 1.3 The dense-MVS attempt that failed (recorded, not hidden)

The COLMAP dense route was tried first because it would give 1080p geometry
instead of a 150k-point sample. The VGGT model has no tracks, so PatchMatch
refused to start (`no sparse model is provided in the workspace`). A new helper
re-attached the exported VGGT pixels as 2D observations — 149,936 observations,
exactly one per point — and PatchMatch then ran:

```bash
python scripts/splat_pipeline/attach_vggt_point_observations.py \
  --model "$S/dense/sparse" --vggt-geometry "$V" --output "$S/dense/sparse_prior"
$C patch_match_stereo --workspace_path "$S/dense" \
  --PatchMatchStereo.window_radius 5 --PatchMatchStereo.window_step 2 \
  --PatchMatchStereo.geom_consistency 1 --PatchMatchStereo.filter 1 \
  --PatchMatchStereo.write_consistency_graph 1          # 3.2 min, ~2.3 GB VRAM
```

Geometric consistency rejected **96 % of pixels** (only 4.07 % of depth values
survived). A second pass without geometric consistency kept 25–30 % per view;
`stereo_fusion` still produced **0 points** because COLMAP requires the
consistency graph. `fuse_depth_maps.py` fused the photometric maps directly
(545,032 points, 1.7 s), but Poisson from that cloud was a noisy clump with no
readable room, so it was rejected in favour of the VGGT points. This is the
answer to "can the saved dense MVS rescue the mesh?" on this footage: no.

### 1.4 Captures and evidence build

```bash
python godot_walk/scripts/build_mesh_polish_walk.py run \
  --scene-dir "$S" \
  --evidence-dir godot_walk/evidence/2026-12-08-splat-mesh-polish \
  --display :1 --force
python godot_walk/scripts/build_mesh_polish_walk.py variant \
  --source-scene-dir "$S" \
  --variant-glb /mnt/sharedOs/backrooms-track-a-runtime/splat-mesh-polish/work/chevron_cross_corridor_z_mesh_psx/scene.glb \
  --scene-name mesh_chevron_cross_corridor_z_psx_seed101 --label mesh_psx \
  --evidence-dir godot_walk/evidence/2026-12-08-splat-mesh-polish --display :1
```

Five #373 poses at 960×540 and 1920×1080 for the library room, the photo-atlas
mesh and the material variant, plus each mesh scene's own spawn view. FOV 75°,
eye 1.10 m above each scene's own floor, matching #373.

**Godot import caveat.** `godot4 --headless --import` scans new files but writes
no `.import`/`.scn` in this environment (verified with both a new PNG and a cube
GLB; existing assets still load). The mesh scene therefore loads its GLB at run
time with `GLTFDocument` (`godot_walk/scripts/mesh_scene_runtime.gd`), builds a
two-sided trimesh collision body from the same GLB, applies the
`MATERIAL_LANGUAGE.md` profile (unshaded, nearest, no affine), and spawns the
production player. Nothing needs to be imported for the operator launch.

## 2. Assets and hashes

| Asset | SHA-256 / value |
|---|---|
| `scene.glb` (photo-atlas) | `736e4acde04a54b79aec5ae9a81c97103c8e9fffadd64d21f3514e7b444a13e9`, 21,147,892 B |
| `scene.glb` (material variant) | `c0bb2c8bb731f75f2d6b1dd343ece8bf2c237424ce38894467c08f5f76e1e03c`, 22,201,276 B |
| `textured_mesh/mesh.obj` | `997bf54cf95c579d094a4d1075214febf3c567472df3caca2a81ad4c8aa20e7c`, 23,848,599 B |
| `texture_report.json` | `764295d9aa4fa5f330b06d46da8b1ca09291149879ad2648a2cd2e0135b1caf3` |
| runtime scene `.tscn` | `6833cd1e1c4ec12f9b387323aa71ce91744a0a8d9b3e46f4968a20109ec2bd01` |
| `mesh_scene_runtime.gd` | `125981c069c600fa4527a89addd3cf60ec59a601894dae2cc6044d36a0087014` |
| splat `scene.ply` (reference) | `96724ee8a67981753ac93471f779172d39ae10bf436b54b210ab04da63e234d7` |

Full records, including PNG SHA-256s per capture, are in
[`package.json`](package.json), [`package_mesh_psx.json`](package_mesh_psx.json)
and the four `renders/*/capture_manifest.json` files. PNGs stay on disk under
`renders/`; the repository ignores `godot_walk/evidence/**/*.png`.

Provenance: 20 cameras from the same VGGT sparse model as #373, same 20-frame
set, seed101 splat pass, 5,000-step Splatfacto training reused only as the
reference (`scene.ply`); no new training. Runtime work stayed under
`/mnt/sharedOs/backrooms-track-a-runtime/splat-mesh-polish/`.

## 3. Scale and pose fit

The room→mesh similarity is fitted from the 20 registered cameras exactly as
#373 fitted the room→splat map: rotation from the mean camera axes, scale and
translation least squares on the camera centres.

| Quantity | Value |
|---|---:|
| Fitted scale | 0.426093 m per room m |
| Horizontal residual RMS / max | 0.2318 m / 0.6908 m |
| Translation | (-0.7227, -0.6673, 1.6571) m |
| Fitted source floor | -0.6673 m |
| Measured mesh floor used for the eye | -0.610 m |
| Eye height used | 1.10 m (eye y = 0.49 m) |

The mesh is scaled so its **full vertical extent** is 2.400 m, the same declared
clear height #373 used for the splat. That extent includes Poisson blobs above
and below the room, so the actual floor-to-ceiling surface is only about
1.58 m (-0.61 to +0.97 m). The 1.10 m eye is therefore 70 % of the visual room
height, while the splat's 1.10 m eye is 46 % of its 2.4 m contract. This is the
same unresolved scale disagreement #373 documented (0.571 declared-height,
0.629 observed-camera, 0.696 fitted-horizontal), now on the mesh side; the mesh
does not make it better or worse, it makes it visible.

Matched mesh eyes: `spawn`/`reverse` (-2.1439, 0.49, 4.9420);
`lateral_wall_approach` (0.1967, 0.49, 2.7513); `corner` (2.7818, 0.49,
-0.5408); `doorway` (0.4617, 0.49, -1.0803). Library eyes are room coordinates
at y = 1.10. The full pose documents are in [`poses.json`](poses.json) and
`poses/*.json`.

## 4. A/B against the library room and the splat

All views at 960×540; 1920×1080 repeats the same differences. `dark` is the
fraction of pixels at or below 16/255. The mesh scene's background resolves to
pure black, so mesh `dark` = `black` here; the splat's void is 8/9/10, so its
`dark` counts only genuinely dark content. The numbers are not directly
comparable across scenes; the images and the descriptions are.

| View | A: library room | Mesh (photo-atlas) | B: splat `fv101` (#373) |
|---|---|---|---|
| `spawn` | Continuous floor, ceiling grid, wallpaper, crisp light fittings; north opening visible | Floor and wallpaper fragments with source texture; workspace/ceiling missing; 26.5 % black | Room shape recognisable; ceiling lines, wall/floor edges smear; 0 % dark |
| `reverse` | South doorway and wall, lit and continuous | A few wall fragments; 37.6 % black | **100 % dark** |
| `lateral_wall_approach` | Wall filling the frame, wallpaper weave and trim | Eye lands inside/behind a blob; almost entirely black (37.5 %) | Streaks and floaters, no coherent wall; 3.9 % dark |
| `corner` | Two clean planes meeting at the floor | Black frame (37.5 %); no corner | Dense floaters, a purple floater and dark gaps; 0 % dark |
| `doorway` | Clear 2.0 × 2.1 m opening with the next corridor through it | Wall/floor fragment and a bright ceiling edge; 20.3 % black | Smeared wall and bright blob; no opening |
| `spawn_player` | Clean spawn view toward the north opening | Wall fragments and voids at the runtime spawn; 27.8 % black | Heavy black holes and streaks; 6.0 % dark |

The mesh does not reproduce the splat's forward lane either. At the matched
`spawn`, the splat covers the frame with (streaky) surfaces; the mesh covers
about three quarters of it with crisp fragments and leaves the rest empty. At
`reverse`, both fail, but differently: the splat is a single dark field, the
mesh is scattered fragments. At `lateral_wall_approach` and `corner` the mesh is
worse than the splat: the eye is effectively inside a blob and the frame is
black.

Candid summary: the mesh has **no streaking** where it has a surface, and its
source texture is recognisable. That is the one thing it does better. It loses
on coverage, continuity, geometry and viewpoint tolerance, which are the
qualities the operator called "Hunyuan polish".

## 5. The material-language variant

`--restyle-materials` discarded the projected atlas, filled non-manifold
boundaries, Smart-UV-unwrapped and assigned the shared PSX source textures by
face normal, then exported a second GLB. This is the closest match to the
requested "clean/UV-unwrap/texture in Blender following MATERIAL_LANGUAGE.md"
step. It is worse than the atlas:

- the non-manifold fill turns open boundaries into large flat caps, not into
  observed surface;
- Smart UV islands are huge and the 320–380 px source textures stretch into
  featureless fields;
- `spawn` dark falls to 12.8 % and `doorway` to 17.6 %, but the filled caps read
  as untextured blobs and the voids are still there.

Measured frames: [`renders/analysis_mesh_psx.json`](renders/analysis_mesh_psx.json).
No go. The fill is synthetic completion and is labelled as such; it is not used
in the primary candidate.

## 6. Walk scene, collision and the player

The runtime scene builds a two-sided `ConcavePolygonShape3D` from the same GLB
(181,505 faces). A headless probe instantiated the scene and stepped the
production player for 240 physics frames:

```bash
godot4 --headless --path godot_walk --rendering-driver vulkan \
  --script res://scripts/probe_mesh_walk.gd -- \
  --scene=res://generated_mesh_scenes/mesh_chevron_cross_corridor_z_vggt_seed101/scene_runtime.tscn \
  --frames=240
```

| Check | Result |
|---|---|
| Player node | present, survival `CharacterBody3D` |
| Collision body / shapes | present, 1 shape |
| Trimesh faces | 181,505 |
| Mesh surfaces | 20 |
| Frames on floor | **240 / 240** |
| Player origin at rest | y = 0.0966 m (spawn eye 0.49 − 0.5 head offset + capsule settle) |

So the spawn is supported and the operator can walk. The route is not fully
supported: raycasting down at the 20 registered camera positions gives **0/20**
hits as exported (Poisson normals point outward on the closed shell) and
**7/20** after a normal flip, at floor heights -0.517 to -0.623 m under frames
`train_03…train_10`. Beyond that the floor is missing and the player falls. This
is recorded in [`mesh_floor_probe.json`](mesh_floor_probe.json); the staged
`scene_report.json` also says `walkable: false`, which is why the standard
stager would not have written a player. The runtime scene adds the player
deliberately so the operator can walk the part that exists; that is a review
aid, not a claim of walkability.

## 7. Why this route failed here (and what would change it)

1. **The saved VGGT geometry is a sample, not a surface.** The sidecar holds
   7,500 points per frame at 518² (150k total). Per-pixel point maps/depth were
   not saved by the earlier export. Poisson cannot invent the missing walls.
2. **The capture is one-directional.** The walk looks north for 15 m. Reverse,
   lateral and corner surfaces are seen at grazing angles or not at all; the
   mesh's reverse view has no room.
3. **COLMAP dense cannot use this model as saved.** Without tracks PatchMatch
   has no depth prior; with re-attached VGGT observations the geometric filter
   rejects 96 % of pixels and fusion yields zero points.
4. **Scale remains under-determined.** The 2.4 m vertical-extent scaling absorbs
   Poisson blobs and leaves a ~1.58 m visual room.
5. **Blender did its job.** Cleanup, decimation (not needed), UV, material and
   GLB export all worked headless; the failure is upstream.

Recommendation for a future mesh test, in order: save VGGT per-pixel geometry
and confidence (or re-export at a denser stride) from the existing run; capture
the same room with lateral and reverse coverage at 1080p; measure scale from a
known doorway or camera height; then re-run this exact recipe. Without those
inputs, polishing the mesh cannot close the gap.

## 8. Go/no-go

**No-go for replacing the library room or the splat with this mesh.** Keep A
(library) for playable rooms and the splat for the B experiment. #369 stays
untouched. The Blender mesh recipe, the runtime scene, the dense-MVS helper and
the evidence are reusable; the blocker is input coverage, not the toolchain.
The final decision stays with the operator after walking both commands in §9.

## 9. Operator commands and controls

Mesh (photo-atlas, primary):

```bash
godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 \
  res://generated_mesh_scenes/mesh_chevron_cross_corridor_z_vggt_seed101/scene_runtime.tscn
```

Mesh (PSX material variant):

```bash
godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 \
  res://generated_mesh_scenes/mesh_chevron_cross_corridor_z_psx_seed101/scene_runtime.tscn
```

Library reference:

```bash
godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 \
  res://source_library/sources/video-61b91dbeb9026dc7/rooms/chevron-cross-corridor-v2-north-south-socket/room.tscn
```

Controls: **W A S D**, **mouse** look, **Esc** releases the mouse, click to
recapture. No in-scene reset; quit and relaunch to respawn. The mesh spawns
mid-lane facing along the reconstructed walk at eye 0.49 m; walk forward and
back and expect holes. Compare against the library command at the same
resolution. The splat commands are the two in #373 §7.

## 10. Checks run

| Check | Result |
|---|---|
| `python3 -m pytest -q godot_walk/scripts` | **2034 passed, 5 skipped, 96 subtests passed** (2029 before; +5) |
| `~/anaconda3/envs/nerfstudio/bin/python -m pytest -q scripts/splat_pipeline/tests` | **928 passed** (920 before; +8) |
| `python3 godot_walk/scripts/version_table.py check` | exit 0, 44 entries, no failures |
| `python3 godot_walk/scripts/module_chain_versions.py check` | `valid: true`, no errors |
| `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0 |
| Capture count | 5 + 5 + 1 per resolution for the primary, 5 + 1 per resolution for the variant |
| Resolution invariance | mesh dark fractions identical at 960 and 1080 (e.g. spawn 0.265/0.265, doorway 0.203/0.203) |
| Player probe | 240/240 frames on floor, collision 181,505 faces |
| Asset hashes | §2 and `package.json` |

## 11. Constraints honoured

- No edits to `catalog.json`, library rooms, `scripts/player.gd`,
  `project.godot` or `MATERIAL_LANGUAGE.md` (read only).
- No catalogue entry, no `layout_eligible` change, no operator decision written.
- No new video, no Hunyuan, no new training, no #369.
- No push and no issue close.
- Runtime under `/mnt/sharedOs/backrooms-track-a-runtime/splat-mesh-polish/`;
  Python via the conda `nerfstudio` interpreter for pycolmap/open3d/trimesh,
  system `python3` for tests; Blender 5.3.1 and COLMAP 3.10-dev with CUDA.
- GPU guard: PatchMatch stereo peak about 2.3 GB of 12 GB VRAM; all other steps
  are CPU and under a minute. No concurrent GPU job was run.
- The uncommitted picture-set seed342 changes and `events.jsonl` were left
  untouched and are not part of this change.

## 12. What was added

| Path | Role |
|---|---|
| `scripts/splat_pipeline/poisson_mesh_from_points.py` | VGGT points → cleaned normals → Poisson → trimmed mesh |
| `scripts/splat_pipeline/attach_vggt_point_observations.py` | re-attach VGGT per-point pixels as COLMAP 2D observations (needed before any dense MVS on this model) |
| `scripts/splat_pipeline/fuse_depth_maps.py` | manual multi-view fusion of filtered depth maps when COLMAP fusion has no consistency graph |
| `scripts/splat_pipeline/blender_cleanup_mesh.py` | `--restyle-materials`: discard imported materials/UVs, assign shared source textures, Smart UV |
| `scripts/splat_pipeline/mesh_photogrammetry.sh` | `MESH_DOORWAY_HEIGHT` pass-through to the Blender scale step |
| `godot_walk/scripts/mesh_scene_runtime.gd` | runtime GLB loader, PSX unshaded/nearest/cull-disabled profile, two-sided trimesh collision, player spawn |
| `godot_walk/scripts/probe_mesh_walk.gd` | headless floor/collision probe |
| `godot_walk/scripts/build_mesh_polish_walk.py` | the one-command pose fit, runtime scene, captures, analysis, hashes and package |
| `godot_walk/scripts/test_build_mesh_polish_walk.py`, `scripts/splat_pipeline/tests/test_attach_vggt_point_observations.py`, `…/test_fuse_depth_maps.py`, `…/test_mesh_photogrammetry.py` | GPU-free tests |
| `godot_walk/evidence/2026-12-08-splat-mesh-polish/` | this report, `package.json`, `package_mesh_psx.json`, `poses.json`, `mesh_floor_probe.json`, 960/1080 renders, manifests and analyses |
