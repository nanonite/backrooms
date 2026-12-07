# #355 — VGGT at full extent: walking-baseline 1080p captures, RobustVGGT, and the Godot gate

Date: 2026-12-07. Attempt 1/20. Parent: none. Inputs read: #345
(`2026-12-05-freeview-vggt`), #346 (`2026-12-05-freeview-pilot`), #347
(`2026-12-05-vggt-gsplat`), #348 (`2026-12-05-vggt-gsplat-multiclip`), #351
(`2026-12-06-dual-route/REPORT-349b.md`), #352
(`2026-12-06-splat-godot/REPORT.md`) and #353
(`2026-12-06-dual-route/REPORT.md`). Non-commercial research only.

## Verdict

VGGT is **no longer blocked by the walking baseline**. On two Godot-rendered
1080p captures of accepted corridors, each a real 15.0 m forward walk with heavy
overlap, VGGT posed **20/20** frames and trained a splat from all 20 on both
sources (20.05 dB / 0.486 SSIM and 18.61 dB / 0.408 SSIM aggregate). The
previous blocker — camera centres spanning 0.37 × 0.02 × 0.23 units on a
rotating shot — is gone.

Four other findings decide the verdict:

1. **COLMAP failed to register both captures.** Sequential and exhaustive both
   produced a 2/20 model (213 / 46 points on the first source, 117 / 124 on the
   second), below the 80 % guard, so **there is no COLMAP-trained control splat
   to score**. The control is absent because it failed, not because it was
   skipped. On these repetitive-wallpaper corridors VGGT is the only route that
   reconstructs at all. This is consistent with #346/#347, where COLMAP
   registered 2/17 and 2/20 on corridor clips.
2. **FreeView and RobustVGGT filtering are no-ops on a coherent capture.** Both
   rules rejected **0 of 20** frames on both sources, so their routes are the
   same reconstruction as plain VGGT; the small PSNR spread between them
   (0.04–0.44 dB) is Splatfacto training nondeterminism, not a filtering effect.
   Neither changes the verdict.
3. **The Godot gate still blocks every route, but one source now reaches it.**
   The cross-corridor source passes alignment, loads structurally, renders and
   produces a collision mesh. Its walkway coverage is **80.0 %** (plain VGGT) and
   **85.0 %** (FreeView), against a 90 % requirement — up from **0.0 %** in #352.
   Normals-facing-walkable reached **79.84 %** against 80 %. The corridor source
   stops because the scale/axis contract cannot place the camera path inside the
   room it measured; the cross-corridor RobustVGGT route stops earlier, when no
   floor/ceiling surface pair passes the density check.
4. **Nothing is recommended for admission.** The #353 selection rule writes
   `blocked` at the collision blocker, `recommended_scenes: []`, one route worth
   tuning, and `operator_decision.status = pending` with `accepted`,
   `catalog_entry_written` and `layout_eligible_changed` all `false`.

The honest summary: giving VGGT a real walking baseline fixed the *pose*
problem and materially improved the *collision* problem (0 % → 80–85 % walkway),
but did not make a route walkable. The remaining blocker is the collision
contract, not VGGT's coverage.

## Sources

Two walking captures were rendered from accepted corridor assets, read-only,
1080p, along a real path. Frame provenance is in
`capture-chevron_corridor_z.json` and `capture-chevron_cross_corridor_z.json`
(per-frame SHA-256, camera position and look target).

| Source | Asset | Catalogue state | Frames | Travel | Resolution | Frame-set SHA-256 |
|---|---|---|---|---|---|---|
| chevron_corridor_z | `video_2671b32f256a4ee7` chevron corridor v2 (north/south socket) | `layout_eligible: true` | 96 | 15.0 m forward | 1920 × 1080 | `fd46a82784caeabd…` |
| chevron_cross_corridor_z | `video_61b91dbeb9026dc7` chevron cross corridor v2 (north/south socket) | `layout_eligible: true` | 96 | 15.0 m forward | 1920 × 1080 | `4c9ced2bfd03a1e7…` |

Both rooms are the catalogue's layout-eligible v2 through-variants (their own
`room.gd` metadata still calls the sockets "pending operator review"; the
catalogue is the layout authority, and this task does not claim either room's
operator approval). They are rendered read-only; nothing about them was edited.

Both walks run along the room's unobstructed central lane at 1.6 m eye height:
south (z = +9) to north (z = −6), looking along the travel direction, 0.158 m
between consecutive frames and ≈1.6 m between every tenth frame. The frames
were rendered with `capture_walking_path.gd`, a fixed-size `SubViewport` so the
window manager cannot change the frame size, and the HUD/player overlays are
hidden.

The route protocol uses 20 of the 96 frames exactly as #347/#348/#351: train
indices 0,5,…,70 (15 frames), near held-out 75,80 (2), far held-out 85,90,95 (3).
Training views cover the first ~11 m of the walk; the held-out far block is the
last 1.6 m and the end wall, about 2.4 m beyond the last training view, so it is
genuine extrapolation.

### What was not used, and why

- **The real GoPro clip is 720p only.** `data/videos/GoPro Awards_ Haunting FPV
  Drone Flight Through Abandoned Building.mp4` is 1280×720; there is no 1080p
  version in `data/videos/` or the source library, so it fails the Stage A
  1080p+ gate (#348) and was not used.
- **A 1080p render of the corridor splat is not clean.** Rendering
  `corridor.tscn` (and `corridor_splat.tscn`) at 1920×1080 produces scattered
  blocky black tiles that are absent at 960×540 — a tile-grid resolve defect in
  the GDGS compositor above ~960×540, documented here rather than shipped. The
  two 1080p sources are therefore the accepted **mesh** corridor rooms, which
  render cleanly at native 1080p. The splat renderer defect is a separate
  follow-up.
- The two mesh corridors share the same wallpaper asset family, which is the
  likely reason COLMAP's SIFT matching fails on both (next section).

## Routes on the same frames

Same 20 frames, same dense VGGT export (bf16, `--depth-chunk 4`, 150 000-point
ceiling), same 5 000-step Splatfacto budget, `--eval-mode filename`, same
near/far held-out scoring. The `#346` memory gate passed before each clip
(corridor: 45.74 GiB RAM incl. reclaimable ARC, 10.36 GiB free VRAM; cross:
48.46 GiB, 10.38 GiB). VGGT export peaked at 8 765 MiB torch / 10 568 MiB
process; training peaked at 2.2–2.3 GiB.

| Clip | Route | Status | Registered | Points3D | Reprojection median / p95 (px) | Aggregate PSNR / SSIM | Near PSNR / SSIM | Far PSNR / SSIM | Gaussians |
|---|---|---|---|---|---|---|---|---|---|
| chevron_corridor_z | vggt | trained | 20/20 (1.00) | 150 000 | 0.004 / 0.017 | **20.05 / 0.486** | 21.04 / 0.492 | 19.39 / 0.482 | 304 830 |
| chevron_corridor_z | vggt_freeview | trained | 20/20 (1.00) | 150 000 | 0.004 / 0.017 | 20.09 / 0.485 | 21.11 / 0.490 | 19.41 / 0.482 | 300 307 |
| chevron_corridor_z | robustvggt | trained | 20/20 (1.00) | 150 000 | 0.004 / 0.017 | 19.61 / 0.444 | 20.62 / 0.459 | 18.93 / 0.434 | 301 391 |
| chevron_corridor_z | colmap_sequential | skipped | 2/20 (0.10) | 213 | 0.369 / 1.143 | — | — | — | — |
| chevron_corridor_z | colmap_exhaustive | skipped | 2/20 (0.10) | 46 | 1.882 / 3.249 | — | — | — | — |
| chevron_cross_corridor_z | vggt | trained | 20/20 (1.00) | 150 000 | 0.004 / 0.058 | **18.61 / 0.408** | 21.10 / 0.450 | 16.95 / 0.380 | 277 511 |
| chevron_cross_corridor_z | vggt_freeview | trained | 20/20 (1.00) | 150 000 | 0.004 / 0.058 | 18.57 / 0.408 | 20.83 / 0.445 | 17.06 / 0.383 | 276 715 |
| chevron_cross_corridor_z | robustvggt | trained | 20/20 (1.00) | 150 000 | 0.004 / 0.058 | 18.46 / 0.402 | 20.67 / 0.443 | 16.98 / 0.375 | 276 560 |
| chevron_cross_corridor_z | colmap_sequential | skipped | 2/20 (0.10) | 117 | 0.172 / 0.573 | — | — | — | — |
| chevron_cross_corridor_z | colmap_exhaustive | skipped | 2/20 (0.10) | 124 | 0.169 / 0.565 | — | — | — | — |

**COLMAP.** Both matchers found 139 verified pairs with ~187 mean inliers on
the first source, and correct intrinsics were checked separately (focal
1371 px for the 70° FOV, PINHOLE) without improving registration; the mapper
builds a 2-image/213-point model and then reports *no good initial image pair*
for the rest. On a flat corridor with a repeating chevron wallpaper, SIFT
matches are geometrically ambiguous, so the control route cannot form a
multi-view model. A COLMAP-quality number does not exist for these sources and
is not invented here.

**Filters.** FreeView learned appearance/geometry thresholds 0.806/— and the
RobustVGGT fixed-threshold baseline (0.4) scored every view above it; both
rejected 0 frames (`filter.noop = true`). The filter reports are in the runtime
root (`run/filter/*_report.json`).

## Godot gate and #353 selection

Each trained route was carried through the #352 chain: alignment →
voxel collision → traversal plan (or visual-only staging) → staged scene →
headless structural load → Vulkan render capture. The launch used the runtime's
pinned `@playcanvas/splat-transform` 3.9.0 and `DISPLAY=:1`. `--no-events` was
used because these captures are not registered video sources; the ledger was not
touched and no candidate identity was minted against a fake source.

| Scene | Alignment | Loads (structural) | Walkable (collision) | Traversal | Godot result |
|---|---|---|---|---|---|
| splat_route_chevron_corridor_z_vggt | **FAIL** — camera path −1.45…−0.12 m, floor 5.22 m, ceiling 7.62 m | not reached | not reached | not reached | `stopped_at_alignment` |
| splat_route_chevron_corridor_z_vggt_freeview | **FAIL** — path −0.79…0.55 m, floor 5.98 m, ceiling 8.38 m | not reached | not reached | not reached | `stopped_at_alignment` |
| splat_route_chevron_corridor_z_robustvggt | **FAIL** — path −2.14…−0.75 m, floor 5.03 m, ceiling 7.43 m | not reached | not reached | not reached | `stopped_at_alignment` |
| splat_route_chevron_cross_corridor_z_vggt | ok | PASS 12 checks; `spawn_floor_hit` FAIL | **FAIL — walkway 80.0 %** (16/20), floor support 75 %, capsule 5/48 solid, normals 78.4 % | no plan | `loads_with_errors`, 4 PNGs, 221.6 fps, 295 MB |
| splat_route_chevron_cross_corridor_z_vggt_freeview | ok | PASS 14 checks; `spawn_floor_matches_contract` FAIL | **FAIL — walkway 85.0 %** (17/20), floor support 55 %, capsule PASS, normals 79.84 % | no plan | `loads_with_errors`, 4 PNGs, 240.0 fps, 289 MB |
| splat_route_chevron_cross_corridor_z_robustvggt | **FAIL** — surface mode on axis z peaks at 7.47× background | not reached | not reached | not reached | `stopped_at_alignment` |

Frame rate is vsync-capped at 240 fps and is a comparison, not a benchmark. The
renders show the corridor, floor, ceiling lights and end doorway; the splat
renders the room it saw, with the usual streak/floaters.

### Interpretation of the alignment failures

All three corridor-source routes fail with the same shape of error: the measured
floor/ceiling plane pair sits ~5 m *above* the camera path, so
`FrameContract.validate()` refuses the mapped up axis. Widening `--core-margin`
to 2 or 4 units does not move the floor (measured explicitly), so this is not a
window-too-small problem; the up-axis/plane inference picks the wrong surface for
that reconstruction. On the cross source the same reconstruction chain succeeds,
and one route (`robustvggt`) fails on a different axis-mode check, showing the
alignment step is sensitive to per-splat nondeterminism rather than to the
source. This is a scale/axis-contract gap, and it is the reason one source
cannot be judged at the Godot end at all.

The two routes that reach Godot improve the collision materially: #352's VGGT
routes never reached collision, and its COLMAP routes covered **0.0 %** of the
walked path. With a real 15 m walking baseline the same voxel pipeline covers
**80–85 %**, just under the 90 % requirement, and the FreeView route's
capsule-clearance check passes. The defect is still real — 3 of 20 camera
stations are inside solid collision — but it is now a boundary failure, not a
total one.

### Selection rule (#353)

`splat_route_selection.py` applied to `godot_verification.json` returns:

| Clip | Status | Blocker | Route worth tuning |
|---|---|---|---|
| chevron_corridor_z | `blocked` | alignment | `splat_route_chevron_corridor_z_vggt` |
| chevron_cross_corridor_z | `blocked` | collision | `splat_route_chevron_cross_corridor_z_vggt` |
| **Overall** | **`blocked`** | **collision** | **`splat_route_chevron_cross_corridor_z_vggt`** |

`route_recommendation.json` carries `recommended_scenes: []`, the ranked options
`authored_collision` (1), `carve_walkway_from_voxel_mesh` (2),
`walking_baseline_capture` (3), and the pending operator decision. The rule
picks the plain-VGGT cross route for tuning on aggregate PSNR (18.61 dB), even
though the FreeView route is 5 points ahead on walkway and 1.5 points ahead on
normals; if the collision is repaired, the tuning pointer should be revisited.

## Do the baseline and RobustVGGT change the verdict?

No. The filters only remove inconsistent views, and a coherent walking capture
has none: both rejected 0/20 on both sources. Their trained splats differ from
plain VGGT only by training nondeterminism (0.04–0.44 dB). On the cross source
the FreeView splat happened to reach a better collision (85 % vs 80 %, capsule
clearance PASS) purely because its trained geometry placed fewer voxels over the
path; that is not a filtering effect and should not be read as one.

What *did* change the verdict is the walking baseline itself: VGGT moved from
"alignment blocker, unjudgeable" to "poses 20/20, trains, reaches Godot on one
source, collision 80–85 %". That is the fair run the task asked for, and it
still does not produce a walkable room. The next lever is collision, not
filtering and not longer clips.

## Remaining gaps

1. **Collision walkway is 5–10 points short.** 90 % is required; the best route
   reaches 85 %. Three camera stations still sit inside solid collision, and
   `mesh_normals_face_walkable` is 0.16 points under 80 % on the best route.
   This is the same voxel-over-the-path defect #91/#352 recorded, now bounded.
2. **No COLMAP control number.** COLMAP could not register either repetitive
   corridor. The VGGT-vs-COLMAP quality comparison from #348 therefore cannot be
   repeated on these sources; it needs a capture with non-repeating texture
   (or a SIFT-friendly matcher), which is a source choice, not a VGGT result.
3. **Scale and up-axis inference is fragile.** One of two sources fails the
   contract on all routes, and one cross route fails on a per-splat mode check.
   The clear height stays a declared 2.40 m and `scale_calibrated = false`.
4. **Only two sources, one seed, one 5 000-step budget.** The far block is the
   last 1.6 m of a 15 m corridor; there is no ground-truth geometry, and
   reprojection error is internal consistency, not accuracy.
5. **The splat renderer has a 1080p defect.** Black tiles above ~960×540 prevent
   a native-1080p walking capture of the accepted splat asset, so the sources are
   mesh corridors. Root-causing the GDGS resolve is a separate task.
6. **No real 1080p+ footage end-to-end.** The GoPro source is 720p; INT-4 (#109)
   still needs a real 1080p capture.
7. **Operator walk and catalogue workflow.** All six candidates are
   `candidate_not_admitted` with `operator_decision.status = pending`. No route
   was admitted, no catalog entry was written and no `layout_eligible` flag was
   changed.

## What was added

| Path | Role |
|---|---|
| `godot_walk/scripts/capture_walking_path.gd` | generic polyline render capture: reads a world-space path JSON, renders fixed-size 1080p frames, writes a per-frame SHA-256 manifest |
| `godot_walk/scripts/make_walking_capture.py` | driver and two presets; validates frame count, resolution and hashes, writes capture provenance |
| `godot_walk/scripts/splat_full_extent_stage.py` | the four-route stage on a capture: plain VGGT, FreeView-filtered VGGT, RobustVGGT-filtered VGGT, COLMAP sequential/exhaustive; writes a #351-compatible `route.json` |
| `godot_walk/scripts/test_make_walking_capture.py` | 7 GPU-free tests |
| `godot_walk/scripts/test_splat_full_extent_stage.py` | 6 GPU-free tests |
| `godot_walk/evidence/2026-12-07-vggt-full/capture-*.json` | per-frame capture provenance (small; the PNGs stay in the runtime root) |
| `godot_walk/evidence/2026-12-07-vggt-full/routes/**` | per-route alignment, collision, scene manifests, load receipts and render manifests |
| `godot_walk/evidence/2026-12-07-vggt-full/candidates/**` | `splat_route_candidate_v1` records, `candidate_not_admitted` |
| `godot_walk/evidence/2026-12-07-vggt-full/godot_verification.json` | the carried Godot receipts |
| `godot_walk/evidence/2026-12-07-vggt-full/route_recommendation.json` | the #353 selection record |

Runtime artifacts (not in git):
`/mnt/sharedOs/backrooms-track-a-runtime/vggt-full/captures/<clip>/frames/` (96
frames each) and
`/mnt/sharedOs/backrooms-track-a-runtime/splat-full-extent/2026-12-07-vggt-full/`
(training runs, eval montages, filter reports) and
`/mnt/sharedOs/backrooms-track-a-runtime/splat-godot-full/` (carry work dirs).
`RobustVGGT` stays at its existing clone
`/mnt/sharedOs/backrooms-track-a-runtime/freeview-pilot/repos/RobustVGGT`
(commit `a1dd6310`); only its algorithm is reused, via the #346 recreated
fixed-threshold contract, and nothing is vendored into the repository.

## Reproduce

```bash
cd /mnt/sharedOs/backrooms-workspace
python3 godot_walk/scripts/make_walking_capture.py chevron_corridor_z \
  --out-dir /mnt/sharedOs/backrooms-track-a-runtime/vggt-full/captures/chevron_corridor_z/frames \
  --frames 96 --evidence godot_walk/evidence/2026-12-07-vggt-full
python3 godot_walk/scripts/make_walking_capture.py chevron_cross_corridor_z \
  --out-dir /mnt/sharedOs/backrooms-track-a-runtime/vggt-full/captures/chevron_cross_corridor_z/frames \
  --frames 96 --evidence godot_walk/evidence/2026-12-07-vggt-full
python3 godot_walk/scripts/splat_full_extent_stage.py run \
  --capture chevron_corridor_z=/mnt/sharedOs/backrooms-track-a-runtime/vggt-full/captures/chevron_corridor_z/frames \
  --capture chevron_cross_corridor_z=/mnt/sharedOs/backrooms-track-a-runtime/vggt-full/captures/chevron_cross_corridor_z/frames \
  --runtime-root /mnt/sharedOs/backrooms-track-a-runtime/splat-full-extent \
  --vggt-python /home/goya/anaconda3/envs/marker/bin/python \
  --model-path $HOME/.cache/torch/hub/checkpoints/model.pt \
  --dino-model-dir $HOME/.cache/huggingface/hub/models--facebook--dinov2-base/snapshots/f9e44c814b77203eaa57a6bdbbd535f21ede1415 \
  --colmap-python /home/goya/anaconda3/envs/nerfstudio/bin/python \
  --nerfstudio-bin /home/goya/anaconda3/envs/nerfstudio/bin
python3 godot_walk/scripts/carry_splat_to_godot.py run \
  --route-runs /mnt/sharedOs/backrooms-track-a-runtime/splat-full-extent/2026-12-07-vggt-full \
  --runtime-root /mnt/sharedOs/backrooms-track-a-runtime/splat-godot-full \
  --evidence-dir "$PWD/godot_walk/evidence/2026-12-07-vggt-full" \
  --run-id 2026-12-07-vggt-full --no-events --force \
  --node-modules /mnt/sharedOs/backrooms-track-a-runtime/splat-godot/npm/node_modules --display :1
python3 godot_walk/scripts/splat_route_selection.py \
  --verification godot_walk/evidence/2026-12-07-vggt-full/godot_verification.json \
  --evidence-dir godot_walk/evidence/2026-12-07-vggt-full \
  --out godot_walk/evidence/2026-12-07-vggt-full/route_recommendation.json
```

## Checks

- `python3 -m pytest -q godot_walk/scripts`: **1994 passed, 5 skipped, 96
  subtests passed** (baseline 1981 from #353 + 13 new CPU tests).
- `python3 godot_walk/scripts/version_table.py check`: exit 0.
- `python3 godot_walk/scripts/module_chain_versions.py check`: exit 0,
  `valid: true`, no errors.
- `python3 godot_walk/scripts/library_upgrade.py postcheck`: exit 0.
- `ruff check` and `ruff format --check` on the five new Python files: clean.
- Two frame captures validated at 96 frames / 1920×1080 each.

No frozen file was modified: `catalog.json`, library rooms, `scripts/player.gd`,
`godot_walk/project.godot` and `MATERIAL_LANGUAGE.md` are untouched. No
godot-mcp scene-editing tool was used on a library room; the captures render the
rooms read-only. No catalog entry and no `layout_eligible` change was made.

## Limitations

- The near/far held-out blocks are the last ~1.6 m of a single 15 m walk, and the
  cross-corridor far PSNR (16.95 dB) shows that extrapolating to the end wall is
  hard; quality is a route-to-route comparison, not an absolute usability claim.
- FreeView and RobustVGGT are exercised only on distractor-free captures, where
  their rejection rule has nothing to remove. Their value on corrupted input is
  #346's result, not this task's.
- The RobustVGGT route is the #346 recreated fixed-threshold baseline, not the
  cvlab-kaist demo executed under `facebook/VGGT-1B`. The repo has no LICENSE
  file (operator states MIT per counsel) and its `vggt/` is the Meta VGGT
  license; it was cloned and read at commit `a1dd6310`, not vendored. Its
  `robust_vggt.py` cannot run unmodified against the project's VGGT checkout:
  it unpacks `predictions, aggregated_tokens = model(images)`, while this VGGT
  returns a single `predictions` dict, so the demo would need a port of its
  attention hook to the aggregator. On a coherent capture the recreated
  fixed-threshold rule rejects nothing, so the port would not change this
  verdict.
- The 1080p splat-renderer defect is reported, not fixed; all 1080p sources are
  mesh renders.
- Frame rate is vsync-capped and video memory is Godot's renderer counter.
