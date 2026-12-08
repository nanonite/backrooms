# #375 — Blender 5.3.1 splat cleanup + canonical exporter → GDGS: test on the saved fv101/fv202 passes

Date: 2026-12-09. Attempt 1/20. Inputs read: #373
(`2026-12-08-splat-parity-walk/REPORT.md`), #374
(`2026-12-08-splat-mesh-polish/REPORT.md`), `docs/BLENDER_GAUSSIAN_SPLAT_RESEARCH_NOTE.md`
and its 2026-12-08 addendum, and the two saved #373 passes. Non-commercial
research only.

**Verdict: the Blender → Godot splat loop is now closed, and the cleanup makes
the walk worse, not better.** A free GPL add-on (Splat Rig 0.1.1) already
exports canonical 3DGS PLY from Blender 5.3.1, so no paid add-on or port of one
was needed; the repository ships a small companion add-on for crop/floaters and
a headless driver. The exported files are canonical and faithful (positions,
colour and SH bit-identical; 62 properties, 15 SH coefficients), load in GDGS,
and stand a player on the unchanged collision shell. But the cleanup itself
removes the only splats that cover the off-lane views: at the room corner the
dark fraction rises from 0 % to 13.7 % (crop) and 41.1 % (crop + floaters) on
`fv101`, and the reverse view stays 100 % dark in every variant. That is the
finding: the exporter was the missing tool, but it cannot supply coverage the
capture does not have. The operator walks and decides.

| # | Finding |
|---|---|
| 1 | **The premise is confirmed, but not by the named add-ons.** "MAD Gaussian Splat Exporter" and "PointCloud & Splat Exporter" still return no artefact. SplatPort is paid on Superhive ($1, account required) and Splatlight is 4.2–5.2 only; neither was downloaded. Splat Rig 0.1.1 (GPL-3.0-or-later, free, 48 KB) installs on Blender 5.3.1 and round-trips standard 3DGS PLY with no attribute loss. Full table in [`docs/BLENDER_SPLAT_EXPORTER_ADDONS_2026-12-09.md`](../../../docs/BLENDER_SPLAT_EXPORTER_ADDONS_2026-12-09.md). |
| 2 | **KIRI 3DGS Render 5.1.0 does not run on 5.3.** It registers, but its importer calls Blender's PLY import and then requires a mesh; 5.3 returns a `GAUSSIAN_SPLAT` point cloud, so it stops with "Imported object from scene.ply is not a mesh". Its exporter depends on KIRI's own modifiers. Porting it would be a rewrite of its import path, and a working free exporter makes that unnecessary. |
| 3 | **The exports are canonical.** 62 float properties in the reference order, 15 SH coefficients (45 `f_rest_*`), finite values, unit quaternions, alpha in (0, 1). Positions, `f_dc_*` and `f_rest_*` are bit-identical to the source; log-scale is bit-identical; alpha differs by at most 9.8e-7 (logit clamping of 304 saturated splats); rotation differs only by the source's non-unit quaternion length (orientation error 4.2e-15). |
| 4 | **The cleaned scenes are geometrically where the originals are.** GDGS subtracts the loaded PLY's mean, so each cleaned node carries `M*(kept centroid − source centroid)` (2.27–2.91 m). The measured world AABB of the cleaned splat is 13.8 × 3.4 × 11.6 m and lands exactly on the Blender report's kept bounds; the original AABB was 23.0 × 45.9 × 37.5 m (`fv101`) and 37.8 × 43.3 × 64.3 m (`fv202`), i.e. the floaters were most of the cloud's extent. |
| 5 | **Cleanup loses coverage.** Crop removes 96,717 bounds splats and 100 extent splats (`fv101`, 33.0 %); the floater stage removes another 11,111 (5.6 %). At the corner the removed splats are not distant outliers only — they are the only pixels there. Doorway 0 % → 2.6 % → 11.7 % dark; lateral wall 3.9 % → 6.1 % → 8.1 %; spawn_player 6.0 % → 12.1 % → 15.9 %. |
| 6 | **One thing the cleanup does improve.** The forward `spawn` lane loses some streaking and reads slightly cleaner (visual check of the PNGs), at 0.4–1.3 % dark instead of 0 %. That is a noise-for-holes trade, not a polish result; it is the operator's call whether it is worth it. |
| 7 | **The reverse view is unchanged at 100 % dark in all variants.** Cleanup cannot create the south side the capture never saw. The library room remains complete. |
| 8 | **Resolution invariance holds.** The cleaned scenes' dark fractions at 1920×1080 differ from 960×540 by at most 1.0 point (e.g. corner 13.7 % → 14.0 %); no black tiles at either resolution. |

## 1. What was run

```bash
# 1. add-on verification and installation (see docs/BLENDER_SPLAT_EXPORTER_ADDONS_2026-12-09.md)
blender --command extension install-file -r user_default --enable splat_rig-0.1.1.zip
blender --command extension build --source-dir scripts/blender_splat_cleanup_addon
blender --command extension install-file -r user_default --enable blender_splat_cleanup-0.1.0.zip

# 2. cleanup + canonical export, four exports (two routes x two variants)
python3 godot_walk/scripts/build_blender_splat_cleanup_walk.py run \
  --evidence-dir godot_walk/evidence/2026-12-09-blender-splat-cleanup \
  --runtime-root /mnt/sharedOs/backrooms-track-a-runtime/blender-splat-cleanup \
  --force --no-godot          # Blender runs only

# 3. staging, GDGS import, load verification and AABB probe (run once per scene)
godot4 --headless --path godot_walk --script res://scripts/import_staged_assets.gd -- \
  --scene-dir=res://assets/<scene>
godot4 --headless --path godot_walk --script res://scripts/verify_staged_scene.gd -- \
  --scene=res://assets/<scene>/<scene>.tscn \
  --manifest=res://assets/<scene>/alignment_manifest.json --out=<receipt>.json
godot4 --headless --path godot_walk --script res://scripts/probe_splat_aabb.gd -- \
  --scene=res://assets/<scene>/<scene>.tscn --out=<aabb>.json

# 4. 66 matched renders (7 scenes at 960x540, 4 of them again at 1920x1080)
python3 godot_walk/scripts/build_blender_splat_cleanup_walk.py captures \
  --evidence-dir godot_walk/evidence/2026-12-09-blender-splat-cleanup \
  --runtime-root /mnt/sharedOs/backrooms-track-a-runtime/blender-splat-cleanup \
  --display :1 --finish
```

The single `run` subcommand does all four steps; the capture chunks exist so a
long run can be resumed without redoing Blender. The Blender work is
`scripts/splat_pipeline/blender_splat_cleanup_run.py`, which calls the same
`clean_and_export` function as the add-on's operator.

## 2. Add-ons: what exists, what runs

Full record in [`docs/BLENDER_SPLAT_EXPORTER_ADDONS_2026-12-09.md`](../../../docs/BLENDER_SPLAT_EXPORTER_ADDONS_2026-12-09.md).

| Add-on | Licence | Version tested | Result on 5.3.1 |
|---|---|---|---|
| Splat Rig | GPL-3.0-or-later | 0.1.1 (`a3976e2`, zip SHA-256 `a692b270…`) | imports native splats, exports canonical PLY, near-lossless round trip |
| 3DGS Render (KIRI) | GPL-2.0-or-later | 5.1.0 (`0a1030f`) | registers; import fails ("Imported object … is not a mesh"); exporter needs KIRI modifiers |
| GDGS Splat Cleanup (this repo) | GPL-3.0-or-later | 0.1.0 (zip SHA-256 `cda74197…`) | installs, cleans through a GN modifier, exports the verified PLY |
| SplatPort | GPL-3.0-or-later | listing | paid ($1) on Superhive; account checkout; not obtained |
| Splatlight | GPL | listing | 4.2–5.2; $0 Gumroad needs an account/email; not obtained |
| SplatGen Pro | paid | listing | not bought |
| "MAD Gaussian Splat Exporter", "PointCloud & Splat Exporter" | — | — | no artefact found under either name |

No paid product was bought and no paid or restrictive code was copied. The
repository add-on was written from the public 3DGS layout and Blender's own
importer attribute names.

## 3. Export verification

`godot_walk/scripts/blender_splat_verify.py` reads the bytes. Source counts are
294,041 (`fv101`) and 282,654 (`fv202`).

| Variant | Splats out | Removed bounds / extent / floater | Properties | SH | Positions / colour / SH | alpha Δ | logit Δ |
|---|---:|---|---:|---:|---|---:|---:|
| `fv101` crop | 197,224 | 96,717 / 100 / 0 | 62 | 15 | bit-identical | 9.8e-7 | 5.3e-3 |
| `fv101` floaters | 186,113 | 96,717 / 100 / 11,111 | 62 | 15 | bit-identical | 9.8e-7 | 5.3e-3 |
| `fv202` crop | 194,681 | 87,885 / 88 / 0 | 62 | 15 | bit-identical | 9.8e-7 | 5.0e-3 |
| `fv202` floaters | 182,992 | 87,885 / 88 / 11,689 | 62 | 15 | bit-identical | 9.8e-7 | 4.7e-3 |

The alpha delta is the logit clamp at 1−1e-6 for the 304 (`fv101`) saturated
splats; the visible alpha difference is below 1e-6. The logit delta only covers
unsaturated splats; a large raw logit is already alpha = 1. Rotations were
normalised on import (source norms 0.575–2.576), so orientation is compared and
matches to 4.2e-15.

Reproducibility: the four PLY SHA-256s are in the staged manifests; a rerun of
the same parameters after the add-on refactor produced the same
`fv101_floater` bytes (`49f7448f…`).

## 4. Staging and centroid compensation

Each cleaned scene is a new git-ignored asset directory
`splat_route_…_blender_<variant>` containing the cleaned `scene.ply`, the
*byte-identical* collision GLB, the unchanged alignment manifest, and a `.tscn`
copied from the source with only the splat node origin changed.

| Scene | Splat SHA-256 | Node translation (m) | World AABB (m) | Load checks |
|---|---|---|---:|---|
| `fv101` original | `96724ee8…` | 0, 0, 0 | 23.01 × 45.94 × 37.52 | 18/18 (#373) |
| `fv101` crop | `6e7afa70…` | −2.272, −0.001, −0.374 | 13.82 × 3.40 × 11.57 | **18/18** |
| `fv101` floaters | `49f7448f…` | −2.485, −0.018, −0.433 | 13.82 × 3.40 × 11.56 | **18/18** |
| `fv202` original | `55bd0505…` | 0, 0, 0 | 37.76 × 43.29 × 64.31 | 18/18 (#373) |
| `fv202` crop | `56925803…` | −2.674, −0.030, −0.137 | 14.05 × 3.40 × 11.54 | **18/18** |
| `fv202` floaters | `b40352c1…` | −2.910, −0.052, −0.194 | 13.76 × 3.40 × 11.53 | **18/18** |

The cleaned AABBs match the Blender reports' kept bounds to millimetres, which
is the direct check that the centroid compensation is right. The collision
transform check still passes with zero delta because the manifest origin and
the GLB were not touched.

## 5. A/B at the #373 poses

Poses are #373's matched set unchanged (`poses.json`), eye 1.10 m above each
scene's own floor, FOV 75°. "Dark" is the fraction of pixels at or below 16/255;
no pure-black tiles and no border voids occur in the 66 captures.

| View | Library | `fv101` | `fv101` crop | `fv101` floaters | `fv202` | `fv202` crop | `fv202` floaters |
|---|---:|---:|---:|---:|---:|---:|---:|
| `spawn` | 0.0 % | 0.0 % | 0.4 % | 0.6 % | 0.0 % | 1.0 % | 1.3 % |
| `reverse` | 0.0 % | **100 %** | **100 %** | **100 %** | **100 %** | **100 %** | **100 %** |
| `lateral_wall_approach` | 0.0 % | 3.9 % | 6.1 % | 8.1 % | 1.8 % | 2.0 % | 4.6 % |
| `corner` | 0.0 % | 0.0 % | 13.7 % | 41.1 % | 0.2 % | 13.3 % | 52.5 % |
| `doorway` | 0.0 % | 0.0 % | 2.6 % | 11.7 % | 0.0 % | 2.6 % | 8.8 % |
| `spawn_player` | 0.0 % | 6.0 % | 12.1 % | 15.9 % | 2.8 % | 6.1 % | 11.0 % |

Visual check of the PNGs (the numbers alone can mislead in both directions):

- **Corner.** The original is a dense field of green and purple streaks with no
  corner; the crop keeps streaks at the edges and opens a black void in the
  middle; the floater variant is mostly black with a few surviving blobs. The
  removed splats were the only content at that view.
- **Spawn.** The forward lane is recognisable in all versions; the floater
  variant loses some streaking but opens black holes in the ceiling grid and
  walls. That is a plausible "cleaner" reading on a quick look; the doorway and
  corner show its cost.
- **Doorway and lateral wall.** Both cleanups add dark breakup where the
  original at least smeared colour; neither creates the source doorway.
- **Reverse.** 100 % dark everywhere. The shell still has a surface there; the
  splat does not.

## 6. Why the cleanup hurts on this input

The bounds stage removes 33 % of both clouds. Those splats are far outside the
observed room — the original world AABB is 45 m tall for a 2.4 m room — but the
same reconstruction has almost no observations off the forward lane, so the
far-field streaks are also the only pixels in the lateral/corner directions.
The voxel floater stage then removes sparse splats inside the room, which is
exactly where a thin wall surface or a ceiling grid cell lives. The result is
the pattern in §5: slightly less noise where the lane is dense, substantially
more void where it is not.

This is consistent with #373 (one-sided coverage) and #374 (the VGGT mesh has
no surface where the capture did not look). The toolchain is no longer the
bottleneck: a canonical export loads and walks. Coverage is.

## 7. Operator walk package

Location: [`package/`](package), schema
`blender_splat_cleanup_walk_package_v1`, version 1.0.0. Full commands, hashes
and the decision field are in [`package/walk_package.json`](package/walk_package.json)
and [`package/README.md`](package/README.md).

```bash
# library reference
godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 \
  res://source_library/sources/video-61b91dbeb9026dc7/rooms/chevron-cross-corridor-v2-north-south-socket/room.tscn

# original fv101 / fv202 (#373)
godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 \
  res://assets/splat_route_chevron_cross_corridor_z_vggt_freeview_seed101/splat_route_chevron_cross_corridor_z_vggt_freeview_seed101.tscn
godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 \
  res://assets/splat_route_chevron_cross_corridor_z_vggt_freeview_seed202/splat_route_chevron_cross_corridor_z_vggt_freeview_seed202.tscn

# cleaned fv101 crop / floaters
godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 \
  res://assets/splat_route_chevron_cross_corridor_z_vggt_freeview_seed101_blender_crop/splat_route_chevron_cross_corridor_z_vggt_freeview_seed101_blender_crop.tscn
godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 \
  res://assets/splat_route_chevron_cross_corridor_z_vggt_freeview_seed101_blender_floater/splat_route_chevron_cross_corridor_z_vggt_freeview_seed101_blender_floater.tscn

# cleaned fv202 crop / floaters
godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 \
  res://assets/splat_route_chevron_cross_corridor_z_vggt_freeview_seed202_blender_crop/splat_route_chevron_cross_corridor_z_vggt_freeview_seed202_blender_crop.tscn
godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 \
  res://assets/splat_route_chevron_cross_corridor_z_vggt_freeview_seed202_blender_floater/splat_route_chevron_cross_corridor_z_vggt_freeview_seed202_blender_floater.tscn
```

Controls: **W A S D** move (4.0 m/s), **mouse** look, **Esc** releases the
mouse, click recaptures. There is no in-scene reset key; quit and relaunch to
respawn. Spawn, floor and eye are unchanged from #373 (eye 1.10 m above each
scene's floor; `fv101` eye 0.247 m, floor −0.853 m; `fv202` eye 0.256 m, floor
−0.844 m). Turn about 90° at spawn: the staged Player's identity yaw faces across
the lane.

The staged asset directories are git-ignored (`godot_walk/assets/splat_route_*`);
the committed evidence carries their manifests, splat hashes, receipts and
renders. Re-running the builder recreates them.

## 8. Checks run

| Check | Result |
|---|---|
| `python3 -m pytest -q godot_walk/scripts` | **2049 passed, 5 skipped, 96 subtests passed** (2034 before; +15) |
| `~/anaconda3/envs/nerfstudio/bin/python -m pytest -q scripts/splat_pipeline/tests` | **937 passed** (928 before; +9) |
| `python3 godot_walk/scripts/version_table.py check` | exit 0, 44 entries, no failures |
| `python3 godot_walk/scripts/module_chain_versions.py check` | `valid: true`, no errors |
| `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0 |
| Canonical PLY verification (4 exports) | 62 properties / 15 SH, positions+colour+SH bit-identical, alpha Δ ≤ 9.8e-7 |
| GDGS load verification (4 cleaned scenes) | **18/18** checks each |
| AABB probe | cleaned AABB equals the Blender kept bounds to mm |
| Captures | 66 PNGs (7 scenes × 6 at 960×540, 4 × 6 at 1920×1080), 0 black tiles |
| Add-on install | extension built and installed from disk; operator clean+export reproduced the evidence byte for byte |

## 9. Constraints honoured

- No edits to `catalog.json`, library rooms, `scripts/player.gd`,
  `project.godot` or `MATERIAL_LANGUAGE.md`.
- No catalogue entry, no `layout_eligible` change, no operator decision written.
- No retraining, no repair, no Hunyuan, no #369, no new video.
- No paid product bought; no paid/restrictive code copied; Splat Prep was not
  downloaded. Licences checked before use; Splat Rig and KIRI are GPL.
- Runtime work under
  `/mnt/sharedOs/backrooms-track-a-runtime/blender-splat-cleanup/`; Python via
  the `nerfstudio` conda env for the pipeline tests, system `python3` for the
  Godot-side tests.
- The uncommitted `picture-set-a4effead88352b11` seed342 files were left
  untouched and are not part of this change.
- No push and no issue close.

## 10. What was added

| Path | Role |
|---|---|
| `scripts/blender_splat_cleanup_addon/` | Blender 5.3 extension: native import, crop/extent/opacity/voxel-floater mask via a Geometry Nodes modifier, canonical 3DGS PLY writer, operators |
| `scripts/splat_pipeline/blender_splat_cleanup_run.py` | headless driver used by the evidence builder |
| `scripts/splat_pipeline/tests/test_blender_splat_cleanup.py` | 9 GPU-free tests, including equivalence with `splat_cleanup` |
| `godot_walk/scripts/blender_splat_verify.py` | byte-level canonical-layout and round-trip verifier |
| `godot_walk/scripts/blender_splat_stage.py` | stages a cleaned scene, applies the centroid translation, imports and verifies it |
| `godot_walk/scripts/probe_splat_aabb.gd` | measures the world AABB the renderer will draw |
| `godot_walk/scripts/build_blender_splat_cleanup_walk.py` | one-command Blender → verify → stage → capture → package; resumable capture subcommand |
| `godot_walk/scripts/test_blender_splat_*.py`, `test_build_blender_splat_cleanup_walk.py` | 15 GPU-free tests |
| `docs/BLENDER_SPLAT_EXPORTER_ADDONS_2026-12-09.md` | add-on candidates, licences, versions, hashes, test results |
| `godot_walk/evidence/2026-12-09-blender-splat-cleanup/` | this report, `poses.json`, 4 verification reports, 4 staged manifests, 4 load receipts + 6 AABB receipts, 66 renders + manifests, `renders/analysis.json`, `package/` |
