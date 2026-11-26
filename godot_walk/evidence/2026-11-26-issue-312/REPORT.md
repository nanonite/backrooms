# Issue 312 — fix embedded chevron player taking over generated map walkthroughs

Date: 2026-11-26
Issue: #312 (related #285)
Status: **worker scope done.** The assembly now owns the only walkthrough player,
camera and position overlay. Both #285 maps pass the new runtime ownership check
and the issue-183 headless checks. The operator walk, collisions/feel check and
the chevron v2 listening pass are still pending.

## 1. Confirmed cause

`godot_walk/source_library/sources/video-102caf53423018b7/rooms/chevron-corridor-v1/room.gd`
calls `_spawn_player()` unconditionally from `_ready()` (line 32). The v2 socket
variant extends that script and adds no override, no `@export` switch and no
guard:

- `chevron-corridor-v1` declares none of the assembly's `MODULE_SWITCHES`
  (`connector_open`, `spawn_embedded_player`, `include_player`,
  `enable_environment`, `apply_psx_preset`).
- `chevron-corridor-v2-north-south-socket/room.gd` only overrides metadata,
  boundaries, baseboards and sockets. It inherits the same unconditional
  `_ready()`.
- `GenerativeMapAssembly._apply_module_switches()` sets only properties a scene
  actually declares, so it cannot turn off the chevron player. The debris rock
  variant does declare `spawn_embedded_player`, which is why only the chevron
  module injected an extra player.

Each placed chevron therefore entered the tree with its own `CharacterBody3D`,
`Camera3D`, `CanvasLayer` and `pos X:...` label. Its `_physics_process` and
`_unhandled_input` also ran beside the assembly player. That explains the opening
view inside the chevron module, the overlapping position labels and movement
operating an embedded controller. The headless shape-room checks still pass
because they validate geometry, not viewer ownership.

The library room scripts are cited by frozen adaptation evidence
(`adaptation_catalog_v1.json` dependencies `3e8c0b…` for v1 and `51f80c…` for
v2). They were **not edited**. No catalog, index, snapshot, map, metadata or
evidence hash was changed, so the sanctioned library upgrade workflow was not
needed.

## 2. Fix

Changed files:

| File | Change |
|---|---|
| `godot_walk/scripts/generative_map_assembly.gd` | Adds `strip_embedded_viewers` (true everywhere except the negative control) and `_strip_embedded_viewers()`. After a module enters the tree, any `CharacterBody3D` it spawned and any remaining `Camera3D` are removed before a frame is drawn. The module's own input callbacks are disabled first, so its R-reset handler cannot reach the freed player. Modules that expose `spawn_embedded_player` are still switched off first, exactly as before. |
| `godot_walk/scripts/capture_diagonal_passage.gd` | Reads the assembly's root `Player`, not the last `CharacterBody3D` in the tree, so a module can never supply the capture camera. |
| `godot_walk/scripts/capture_landmark_rooms.gd` | Reads the assembly's root `Player`, not the first matching node anywhere, for the same reason. |
| `godot_walk/scripts/test_issue312_player_ownership.gd` | New headless runtime regression check. |

Standalone room behaviour is untouched: the strip runs only on a module
instantiated by the assembly, and the test confirms a directly instantiated
chevron v2 scene still spawns its own one player, one camera and one overlay.

## 3. Runtime regression check

Command for each map:

```bash
timeout 300 godot4 --headless --path godot_walk \
  --script res://scripts/test_issue312_player_ownership.gd -- \
  --map=res://room_catalog/generative_maps/<MAP>.json \
  --rooms=res://room_catalog/shape_rooms/<MAP>/index.json \
  --out=res://evidence/2026-11-26-issue-312/runtime_issue312_<MAP_ID>.json
```

The check asserts:

- exactly one `CharacterBody3D`, one `Camera3D` and one position overlay in the
  whole assembled tree, all belonging to `assembly.player`;
- the assembly camera is current and the player starts at `spawn_position`
  (measured spawn error 0.0 m on both maps);
- the generated spawn cell is a generated room, not a module;
- each placed module room contains zero players, cameras and overlays;
- the one player is teleported inside each module and the counts, current camera
  and floor height are checked again (chevron `c13` and debris `c12` on both
  maps);
- standalone chevron v2 still has one player, one camera and one overlay;
- a negative control rebuilds each map with the strip disabled, and the same
  detector must find the extra player, camera and overlay.

Results, both exit 0:

| Map | Result | Positive | Module visits | Standalone | Negative control |
|---|---|---|---|---|---|
| `gmap-3001-gmap-0.14.0` | **PASS** | players 1, cameras 1, overlays 1, embedded 0, spawn error 0.0 m, camera current | `c12` debris y=-0.9, `c13` chevron y=-0.9; 1/1/1 throughout | 1/1/1 | detected 2 players, 1 embedded camera, 1 embedded overlay |
| `gmap-3158-gmap-0.14.0` | **PASS** | players 1, cameras 1, overlays 1, embedded 0, spawn error 0.0 m, camera current | `c12` debris y=0.6, `c13` chevron y=2.1; 1/1/1 throughout | 1/1/1 | detected 2 players, 1 embedded camera, 1 embedded overlay |

Runtime reports are committed at
`godot_walk/evidence/2026-11-26-issue-312/runtime_issue312_gmap-3001.json` and
`runtime_issue312_gmap-3158.json`.

## 4. Headless checks

Issue-183 geometry/assembly check, exact commands from #285 §5:

| Map | Result |
|---|---|
| `gmap-3001-gmap-0.14.0` | **PASS** (exit 0): rooms 12, edges 27/28, closed 3/3, flood 14/14, modules 2/2 landed/open/aperture-clear, wall_coplanar 0, reveal_faces 0, diagonal 16 edges / 48 stopped, floor_missing 0/91776, joint_uncovered 0/4263, ramp 4/4, palette_mismatch 0, all negative controls failed as expected |
| `gmap-3158-gmap-0.14.0` | **PASS** (exit 0): rooms 13, edges 30/30, closed 1/1, flood 15/15, modules 2/2 landed/open/aperture-clear, wall_coplanar 0, reveal_faces 0, diagonal 20 edges / 56 stopped, floor_missing 0/116351, joint_uncovered 0/4099, ramp 2/2, palette_mismatch 0, diagonal_links 1, lane_sweeps 12/12, all negative controls failed as expected |

Walkthrough smoke check (120 frames, headless, the operator scene command) exited
0 for both maps with `MAZE_RUN start` and no script errors.

| Check | Result |
|---|---|
| `python3 -m pytest -q godot_walk/scripts` | **1707 passed, 5 skipped, 94 subtests passed, 0 failed** (300.30 s) |
| `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0, 0 failures; current 44, for_older_index 155, frozen 77, pinned 0, superseded 78, unbound 73; seals 2129 / 0 problems |
| `python3 godot_walk/scripts/register_video_sources.py validate` | `{"valid": true, "registered_count": 13}` |

The postcheck is byte-for-byte the same shape as the #285 run: no frozen or
pinned artifact was touched and no seal broke.

## 5. Recaptured visual evidence

All renders used `DISPLAY=:1`, Vulkan, and the guarded capture scripts documented
in `CLAUDE.md`. Captures are under
`godot_walk/evidence/2026-11-26-issue-312/captures/` (gitignored, workstation
only).

| Map | Capture | Views | What was checked |
|---|---|---|---|
| 3158 | `capture_diagonal_passage.gd` | 12 | `c03`, `c08` and `dp00` diagonal doorways, 3 views each; passage frames and floor are continuous, no missing faces |
| 3001 | `capture_walk_envelope.gd` at chevron `c13` (25, -0.4, -28) | 8 | chevron wallpaper, carpet and drop ceiling; black doorway visible ahead; only one position label |
| 3001 | `capture_walk_envelope.gd` at debris `c12` (30, -0.4, 70) | 8 | rock floor, textured wall band and ceiling ribs; only one position label |
| 3158 | `capture_walk_envelope.gd` at chevron `c13` (33, 2.6, 53) | 8 | chevron wall/carpet/ceiling at the elevated module; black doorway visible ahead; only one position label |
| 3158 | `capture_walk_envelope.gd` at debris `c12` (7, 1.1, -6) | 8 | rock floor and textured walls; only one position label |

The captured position labels now read the assembly player's coordinates
(`X:25.00 Y:-0.90 Z:-28.00`, `X:33.00 Y:2.10 Z:53.00`, etc.), and the chevron
views show the black doorway rather than the inside of an embedded module
player. Captures are not approval.

## 6. What the operator still decides

- Walk `gmap-3001-gmap-0.14.0` and `gmap-3158-gmap-0.14.0` at `DISPLAY=:1`,
  entering and leaving both the chevron (`c13`) and debris (`c12`) rooms;
  confirm movement, collisions and camera stay correct through the joints.
- Listen to the chevron v2 carpet in `c13` on both maps and record whether the
  acoustics match the visual carpet (`operator_listening` is still `pending`).
- Approve the two maps. A capture, a clean log or a passing headless check is
  not approval.

No push. #312 stays open. `registration_accepted`, `scale_calibrated` and
`layout_eligible` were not changed.
