# #373 — Splat vs Hunyuan/library-room polish parity: matched A/B captures and operator walk package

Date: 2026-12-08. Attempt 1/20. Inputs read:
`2026-12-08-splat-parity-research/PARITY_PROPOSAL.md`, #372
(`2026-12-08-shell-plan-surface/REPORT.md`), #371
(`2026-12-07-shell-seed-variance/REPORT.md`) and #355
(`2026-12-07-vggt-full/REPORT.md`). Non-commercial research only.

**Step 1 only.** This is a review hand-off: matched A/B captures, shell
overlays and a versioned operator walk package. No repair, no retraining, no
hybrid, no cleanup, no #369, no catalogue or `layout_eligible` change.

## Verdict

**Both saved passes walk; neither holds up visually against the library room
along the review route.** The 7/10 automatic traversal result was real but it
is not a visual result. At the five matched poses the splat passes are
coherent only when looking straight down the reconstructed lane from its south
end. The reverse look is empty, the lateral wall and the corner are floaters,
and the source room's north doorway is not reproduced. The shell is sound in
the places the walk battery tests and visibly wider than the splat's visual
content, so the operator can walk where there is nothing to see.

| # | Finding |
|---|---|
| 1 | **Surface continuity fails away from the forward lane.** At 1.5 m from the lateral partition (A: crisp wallpaper and trim) both passes render streaks, floaters and dark gaps, not a wall. At the room corner both render floaters and a purple artifact. The doorway view is a smeared wall/bright blob instead of a 2.0 x 2.1 m opening. `fv101` and `fv202` fail the same way; the seed is not the variable. |
| 2 | **Coverage is one-sided at the spawn end.** At the matched spawn position, looking forward renders a plausible room, but the **reverse look is 100 % background** in both passes (all pixels at or below 16/255) while the shell overlay covers that direction with a solid surface. The library room shows its south doorway and wall. This is the clearest view of the "path band supplies walkable area beyond observed surfaces" risk from #372. |
| 3 | **The actual staged spawn is worse than the matched one.** The staged Player has identity yaw, so the operator's first frame faces across the reconstructed lane. Both passes show heavy black holes and streaks there (6.0 % / 2.8 % of pixels at or below 16/255); the library spawn is clean. |
| 4 | **The doorway is not the source doorway.** The shell-only renders show a wall across the lane at the north end. The only opening the `fv101` shell has is off-axis near world (6.30, 1.51); `fv202`'s opening probe is skipped because no face in its 2.0 m ray is a capsule diameter wide. The library room's north doorway is 2.0 x 2.1 m at room (0, -10.15). |
| 5 | **The intended-resolution test does not reproduce the old black tiles.** At 1920 x 1080, none of the 18 images contains a pure-black tile component, and none has a black border void. The failure at 1080p is the same streaking and floater breakup, rendered larger; the reverse frame is still 100 % dark. The #355 black-tile defect was on `corridor.tscn`, not on these two passes. |
| 6 | **Traversal receipts reproduce.** Fresh runs: 18/18 load checks; `fv101` route 8.47 m out / 8.40 m back, boundary 15.26 / 15.20 m, 100 % floor support; `fv202` route 9.80 / 9.60 m, boundary 14.40 / 14.53 m, 100 %. Probes stop 0.012–0.087 m from their planned faces. The only skip is `fv202`'s opening probe, with its reason recorded. |
| 7 | **The reconstruction is not an isometric copy of the library room.** The fitted horizontal scale is 0.696 / 0.695 m per room metre, but the declared 2.4 m clear height gives 0.571 on a 4.2 m room, and the observed camera height gives 0.628. The camera path is 9.83–9.85 m for a 15 m source walk. Fitted horizontal residuals are 0.385 m RMS and 1.13 m worst case. `walls_measured` is false in both contracts. |

The operator should walk the package and decide. Nothing here recommends a
repair; the ordered plan's next step (#369) was not started.

## 1. What was run

```bash
python3 godot_walk/scripts/build_parity_walk.py run \
  --evidence-dir godot_walk/evidence/2026-12-08-splat-parity-walk \
  --runtime-root /mnt/sharedOs/backrooms-track-a-runtime/splat-parity-walk \
  --display :1 --force
```

Ten Godot capture jobs, 60 PNGs, every pose in every scene:

| Job | Scene | Camera | Resolution | Shell |
|---|---|---|---|---|
| `library_960`, `library_1080` | chevron cross-corridor v2 | the room's own Player/Head/Camera3D | 960x540 / 1920x1080 | none |
| `fv101_960`, `fv101_1080` | staged `Scene.ply` + collision | free camera | 960x540 / 1920x1080 | none |
| `fv101_960_shell` | same | free camera | 960x540 | x-ray overlay over the splat |
| `fv101_960_shellonly` | same | free camera | 960x540 | collision only, splat hidden |
| `fv202_*` | same pattern | free camera | 960x540 / 1920x1080 | same |

The library captures use the room's own camera so its PSX material treatment
is part of A. FOV is 75 degrees in both scenes — the production player camera's
default, i.e. what the operator sees. The matched poses and the fitted transforms
are in [`poses.json`](poses.json); the capture manifests are under
[`renders/`](renders) and the measured black/dark statistics in
[`renders/analysis.json`](renders/analysis.json).

Staged assets and collision meshes were reused byte for byte from #372. No
training stage ran. Only the render captures and the headless load/traversal
receipts ran.

## 2. How the poses were matched

The synthetic footage is a 15.0 m walk along the library room's z axis
(z = +9 to -6) at 1.6 m, rendered at 1920x1080 and FOV 70, then 20 of its 96
frames were registered. The room is 16.0 m wide, 20.0 m deep and 4.2 m high,
with floor y = 0 and an authored spawn at (0, 0.6, 8.4) whose player eye is
1.10 m. See
[`capture-chevron_cross_corridor_z.json`](../2026-12-07-vggt-full/capture-chevron_cross_corridor_z.json).

For each saved pass, the 20 registered cameras were mapped to world metres
through the saved alignment manifest and matched to their known source frames.
The cameras' mean forward/up axes fix the rotation (room +x -> camera right,
room +y -> up, room +z -> backwards), and scale plus translation are a least
squares fit to the camera centres. The eye height is then set **per scene**:
1.10 m above that scene's own floor, not by applying the horizontal scale to
room y. That is the comparison the task asks for, and it keeps the capture at
the production player's eye.

| Route | Fitted scale | Horizontal residual RMS / max | Source floor mapped | Contract / generated floor |
|---|---:|---:|---:|---:|
| `fv101` | 0.696304 m per room m | 0.385 m / 1.128 m | -1.021 m | -0.913 / -0.853 m |
| `fv202` | 0.694668 m per room m | 0.384 m / 1.126 m | -1.011 m | -0.904 / -0.844 m |

The five matched poses and where each landed:

| Pose | Room (x, z), heading | `fv101` eye (m) | `fv202` eye (m) |
|---|---|---|---|
| `spawn` | (0, 8.4), north | (-7.756, 0.247, -0.076) | (-8.114, 0.256, 0.178) |
| `reverse` | (0, 8.4), south | (-7.756, 0.247, -0.076) | (-8.114, 0.256, 0.178) |
| `lateral_wall_approach` | (3.0, 1.5), east | (-2.944, 0.247, 1.996) | (-3.314, 0.256, 2.245) |
| `corner` | (5.5, -8.0), toward (8, -10) | (3.677, 0.247, 3.714) | (3.292, 0.256, 3.959) |
| `doorway` | (0, -7.0), north | (2.967, 0.247, -0.113) | (2.584, 0.256, 0.141) |
| `spawn_player` | each scene's own staged spawn | (-0.303, 0.247, -0.054) | (-0.677, 0.256, 0.201) |

`spawn_player` is context, not a matched location. Both matched spawn eyes sit
about 0.8 m beyond the dense observed splat bound, but the room is in front of
the camera so the forward frame still renders; the reverse frame is where the
missing coverage shows.

## 3. A-versus-B difference table

All views at 960x540; 1080p repeats the same differences. "Dark" is the
fraction of pixels at or below 16/255; pure black (<= 3/255) is zero everywhere.

| View | A: library room | B: `fv101` | B: `fv202` | Difference / likely cause |
|---|---|---|---|---|
| `spawn` | Continuous floor, ceiling grid, wallpaper, crisp light fittings; north opening visible. | Room shape and lighting are recognisable, but ceiling lines and wall/floor edges smear and the floor edge breaks into a hard white streak. | Same as `fv101`; slightly more ceiling smear. | Nearest-view quality is usable at a glance, but shared edges are already view-dependent, not surfaces. |
| `reverse` | South doorway and wall, lit and continuous. | **100 % dark** (0.0 % black, 1.000 dark). | **100 % dark**. | No reconstruction behind the first camera. The shell still covers the direction (§4). |
| `lateral_wall_approach` | Wall filling the frame, wallpaper weave and trim visible. | Streaks and floaters; no coherent wall surface. 3.9 % dark. | Streaks and floaters; 1.8 % dark. | The partition is not reconstructed as a surface. The shell has a wall there. |
| `corner` | Two clean wall planes meeting at the floor; trim and light. | Dense floaters, a purple floater and dark gaps; no corner. | Same, slightly tighter. | Corner geometry and view coverage are missing. |
| `doorway` | A clear 2.0 x 2.1 m opening with the next corridor visible through it. | Smeared wall and a bright blob; no doorframe or opening. | Same. | The source doorway is not reproduced; the shell's only opening is off-axis. |
| `spawn_player` | Clean spawn view toward the north opening. | Heavy black holes and streaks across the first frame; 6.0 % dark. | 2.8 % dark. | The staged identity yaw faces across the lane, where coverage is weakest. The operator should turn before judging. |

The same pattern appears at 1920x1080 and in both seeds. This is a
representation/view-coverage result, not a seed result.

## 4. Shell overlay: what is invisible

Each route has an x-ray overlay at every pose (`renders/960/<route>_shell/`)
and a collision-only view with the splat hidden (`renders/960/<route>_shellonly/`).

- **Spawn/reverse.** The shell-only tunnel is enclosed and the reverse
  shell-only frame is a solid orange field, i.e. the collision has a surface
  close behind the matched spawn. The splat renders nothing there. This is a
  walkable-looking edge with no visual counterpart.
- **Lateral wall and corner.** The shell-only views show the partition/wall
  faces and the room corner; the splat views at the same poses are floaters or
  dark gaps. The floor support is real; the visible wall is not.
- **Doorway.** The shell-only view shows a wall across the lane. The `fv101`
  plan's opening probe stops at (6.30, 1.51), off the lane and about 1.6 m to
  the side of the room's authored doorway line. `fv202`'s opening probe is
  skipped with: "no face within the 2.0 m probe ray is at least a capsule
  diameter wide". A wall the splat smears and the shell treats as solid is
  exactly the invisible-barrier case this pose was chosen to expose.
- **Spawn view.** The shell-only spawn tunnel confirms the player will not fall
  through the visual void at the matched spawn; the operator can walk there and
  turn around to see nothing. That is a review finding, not a collision bug.

## 5. Intended-play-resolution test

`project.godot` sets no explicit window size, so "intended play resolution" is
taken as **1920x1080**, the native 1080p target used by the capture work that
produced this source. Every pose was re-rendered at 1920x1080 (18 images: 6
library, 6 `fv101`, 6 `fv202`).

| Measure | 960x540 | 1920x1080 |
|---|---|---|
| Pure-black tile components | 0 in 42 images | 0 in 18 images |
| Black border void | 0 | 0 |
| Highest dark fraction (non-reverse) | 6.0 % (`fv101` spawn) | 6.7 % (`fv101` spawn) |
| Reverse view | 100 % dark | 100 % dark |

The earlier "black tiles above ~960x540" defect was measured on
`corridor.tscn` (#355). It is **not** reproduced on these two chevron passes at
1920x1080: the resolve is clean of pure-black tiles. The splat defect that
persists is geometric — streaking, floaters and one-sided coverage — and it is
just as visible at 1080p as at 540p. Full-size PNGs stay on disk under
`renders/1080/`; their hashes are in the capture manifests and
`package/hashes.json`.

## 6. Traversal and load receipts

Both routes were re-run from the staged scenes, not copied from #372. The
as-built block of each re-run log matches the saved #372 block; on one earlier
rerun one line inside a negative control differed by one floating-point digit
(`max_step 0.001` vs `0.000`), which is recorded per route in
`package/receipts/<route>/probes.json`.

| Route | Load | Route out / in | Boundary out / back | Floor support | Probe stops (error vs face) | Skips |
|---|---|---:|---:|---:|---|---|
| `fv101` | 18/18 | 8.47 / 8.40 m | 15.26 / 15.20 m | 100 % | column 0.031 m, wall 0.012 m, opening 0.087 m | none |
| `fv202` | 18/18 | 9.80 / 9.60 m | 14.40 / 14.53 m | 100 % | column 0.086 m, wall 0.074 m | opening — no face at least a capsule diameter wide in the 2.0 m ray |

The negative controls are still part of the battery (missing collision, wrong
transform, blocked opening, safety-net landing), so the pass is not a node
presence check.

## 7. The operator walk package

Location: [`package/`](package), package version **1.0.0**, schema
`operator_walk_package_v1`, content SHA-256
`d9d34b1cfa36a1fe39d94bb6ac916e52cb251310cd33153efc9918bbc1a6dc30`.

Launch (also inside `package/README.md`):

```bash
godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 \
  res://assets/splat_route_chevron_cross_corridor_z_vggt_freeview_seed101/splat_route_chevron_cross_corridor_z_vggt_freeview_seed101.tscn

godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 \
  res://assets/splat_route_chevron_cross_corridor_z_vggt_freeview_seed202/splat_route_chevron_cross_corridor_z_vggt_freeview_seed202.tscn
```

Controls: **W A S D** to move (4.0 m/s), **mouse** to look, **Esc** to release
the mouse, click to recapture. There is **no in-scene reset key**; quit and
relaunch to respawn at the traversal spawn marker. No jump binding is
implemented in the production player.

Spawn and eye (from each traversal manifest):

| Route | Spawn marker | Player origin | Supporting floor | Eye | Eye above floor |
|---|---|---:|---:|---:|---:|
| `fv101` | (-0.303, -0.413, -0.054) | (-0.303, -0.253, -0.054) | -0.853 m | 0.247 m | 1.100 m |
| `fv202` | (-0.677, -0.404, 0.201) | (-0.677, -0.244, 0.201) | -0.844 m | 0.256 m | 1.100 m |

The staged Player carries an identity rotation, so its first view faces world
-Z, across the reconstructed lane. The operator should turn about 90 degrees to
look along the lane; the `spawn_player` capture records the un-turned view.

Asset identity (full records in `package/walk_package.json` and
`package/hashes.json`):

| Asset | `fv101` | `fv202` |
|---|---|---|
| `scene.ply` SHA-256 | `96724ee8a67981753ac93471f779172d39ae10bf436b54b210ab04da63e234d7` | `55bd05052fba4f48946ea4ab3a119092cc47de58e292b2fd4413343f28247806` |
| splat count | 294,041 | 282,654 |
| collision GLB SHA-256 | `5610f72470cb3f51bb2ed625a00405e33007e0eac59ba0a91e7972ef2d74c764` | `0ddb84869b183f47e6d31fd85556aba9ab4fc2b4b1643eb3bb2b7293f2a6a1c8` |
| alignment manifest SHA-256 | `d9f6c9f15201fa52ec323ed163df9002f534f285d88d82328345c506e1ee5bd4` | `96321cf82c79ae261832fafd1c32c7214d7bdfad7d286611b6e50cbd833dcf78` |
| traversal manifest SHA-256 | `33ff249a07fb000462682450bf8586cf216a70e23e0fc0107567dd2736e3cd03` | `61803876c34e9eadc80c60593a618953d6e47cd6feb2a68faea315f97d7d3bdd` |

Provenance carried in the package: seed 101 / 202, 5,000 training steps,
72.44 / 70.04 s training, the same 20-frame set (SHA-256
`4c9ced2bfd03a1e74243133b8b98d634abdd82f4eef4f527fa541e2e4a6b7528`), the same
sparse VGGT model, and the source route records. The `saved/` receipts are the
#372 acceptance receipts; the `rerun_*` files are this package's fresh runs.

## 8. Alignment and scale status

| Quantity | `fv101` | `fv202` |
|---|---:|---:|
| Clear height (declared) | 2.400 m | 2.400 m |
| raw reconstruction clear height | 0.42066 units | 0.42165 units |
| metres per reconstruction unit | 5.70536 | 5.69195 |
| floor / ceiling | -0.913 / 1.487 m | -0.904 / 1.496 m |
| camera span along the lane | 9.854 m | 9.831 m |
| 20-camera observed eye height above floor | 0.947–1.100 m | 0.946–1.099 m |
| walls measured | no | no |
| scale status | chosen, not measured | chosen, not measured |

Three scale estimates disagree, which is why a "matched" pose can be off by up
to 1.1 m:

- **declared clear height:** 2.4 / 4.2 = **0.571** per room metre;
- **observed camera height:** mean 1.006 m / source 1.6 m = **0.629**;
- **fitted horizontal path:** **0.696**;
- **endpoint path ratio:** 9.85 / 15.0 = **0.657**.

A uniform 0.696 scale would put the source floor at y = -1.021 (fv101), 0.11 m
below the contract floor and 0.17 m below the generated shell surface, and the
4.2 m room would be 2.92 m tall rather than the declared 2.4 m. The captures
therefore use each scene's own floor and the player eye, not a single global
scale. The fitted horizontal residual (0.385 m RMS, 1.13 m worst camera) is the
honest uncertainty of a matched viewpoint. `scale_calibrated` remains false;
this report does not claim metric accuracy.

## 9. Checks run

| Check | Result |
|---|---|
| `python3 -m pytest -q godot_walk/scripts` | **2029 passed, 5 skipped, 96 subtests passed** (2007 before; +22 for the three new parity test modules) |
| `~/anaconda3/envs/nerfstudio/bin/python -m pytest scripts/splat_pipeline/tests -q` | **920 passed** |
| `python3 godot_walk/scripts/version_table.py check` | exit 0, no failures |
| `python3 godot_walk/scripts/module_chain_versions.py check` | `valid: true`, no errors |
| `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0 |
| `fv101` / `fv202` load receipts | 18/18 checks each |
| `fv101` / `fv202` traversal batteries | rc 0 each, 100 % floor support |
| capture determinism check | same scene/pose/camera at 960 and 1080 writes the resolution in the manifest; the black-tile analysis reads every PNG header |

## 10. Constraints honoured

- No edits to `catalog.json`, library rooms, `scripts/player.gd`,
  `project.godot` or `MATERIAL_LANGUAGE.md`.
- No catalogue entry, no `layout_eligible` change, no operator decision written.
- No repair, no retraining, no hybrid, no cleanup and no #369 work.
- No push and no issue close.
- Capture PNGs are on disk under `renders/` and are git-ignored by the
  repository's existing `godot_walk/evidence/**/*.png` policy; their SHA-256s
  are in each `capture_manifest.json` and in `package/hashes.json`, so the
  committed evidence can verify the local files.

## 11. What was added

| Path | Role |
|---|---|
| `godot_walk/scripts/parity_poses.py` | fits the room-to-pass similarity from the 20 registered cameras and maps the five room poses |
| `godot_walk/scripts/parity_capture.py` | Godot job runner, PNG header check and the black/dark/tile measurement |
| `godot_walk/scripts/parity_package.py` | receipt parsing and the versioned `operator_walk_package_v1` document |
| `godot_walk/scripts/build_parity_walk.py` | the one-command reproducer for poses, captures, receipts and the package |
| `godot_walk/scripts/capture_named_poses.gd` | renders an explicit pose list at a fixed SubViewport size; `--camera=player` uses the library room's own camera; `--shell` adds the x-ray collision overlay; `--hide-splat` renders the shell alone |
| `godot_walk/scripts/test_parity_*.py` | 22 GPU-free tests for the pose fit, the capture measurement and the package document |
| `godot_walk/evidence/2026-12-08-splat-parity-walk/` | this report, `poses.json`, 60 renders + 10 capture manifests, `renders/analysis.json`, and `package/` |

Runtime logs and the Godot import/capture work stay under
`/mnt/sharedOs/backrooms-track-a-runtime/splat-parity-walk/`. Staged splat and
collision assets remain under the git-ignored
`godot_walk/assets/splat_route_chevron_cross_corridor_z_vggt_freeview_seed*/`.

## 12. What the operator should decide

Walk both launch commands, turn at spawn, hug the lateral wall, try to walk out
of the north end, and compare against the library captures. The decision
should be recorded against the two `candidate_identity` hashes (the
`scene.ply` hashes above) in `package/walk_package.json`'s
`operator_decision.write_here` field.

If the answer is "keep A for playable rooms", this evidence is sufficient to
say the two saved passes do not close the visual gap. If the operator wants a
next attempt, the ordered plan's step 2 (one cleaned-PLY repair, one better
1080p capture, then a hybrid if close surfaces still break) is the place to
start; this run does not begin it.
