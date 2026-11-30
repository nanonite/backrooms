# Issue #319: a free module socket left a black opening off the map

Date: 2026-11-29
Worker: chainlink task 319, attempt 1
Operator report: after walking `gmap-3001-gmap-0.14.0`, `gmap-3158-gmap-0.14.0`
and `gmap-3547-gmap-0.14.0`, the one backrooms room with several columns always
lets the player run through a black opening and fall off the map.

## 0. Result

| Item | Before | After |
|---|---|---|
| Root cause | The placed module's second socket stayed open | The runtime caps every free socket |
| Columned room | `chevron corridor v2` (three pillars inherited from v1) | unchanged library room |
| Affected openings | `c13:south` in gmap-3001/gmap-3158; `c13:south` in gmap-3547/gmap-3328 | capped by a wall panel + collider |
| Regression check | none for free module sockets | `issue319_socket_seal_checks.gd` inside `test_issue183_shape_rooms.gd` |
| Frozen library rooms | — | not edited |
| `scripts/player.gd`, `project.godot`, `catalog.json`, `MATERIAL_LANGUAGE.md` | — | not edited |

The operator's "room with several columns" is the **chevron corridor**. The
chevron v1 room builds three `Pillar_*` boxes (`PILLAR_CENTERS` in
`source_library/sources/video-102caf53423018b7/rooms/chevron-corridor-v1/room.gd`);
the v2 north/south-socket variant inherits that geometry and only replaces the
four boundary walls. The kit's `godot_later_bay_column_bounded_v1` is also
columned, but it declares a single `east` socket, so it has no free opening; the
maps rerun here that place it (`gmap-11`, `gmap-2060`) report `free_sockets=0`
and pass. Older `gmap-1`/`gmap-2`/`gmap-32`/`gmap-36` place the same single-socket
`east` entry, so they have no free socket either.

## 1. The room and the opening

The map generator places each module as a leaf cell using exactly one socket and
records that socket in `cells[].module.socket_id`. The through-room variants
declare **two** open sockets:

| Module | Sockets | Connected socket | Free socket | Maps |
|---|---|---|---|---|
| `video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1` | `north`, `south` | `north` | `south` | `gmap-3001`, `gmap-3158` |
| `video_c9115d943f6c3fe4_wooden_verdure_hall_v2_north_south_socket_v1` | `north`, `south` | `north` | `south` | `gmap-3547` (0.14.0), `gmap-3328` (0.12.0) |
| `video_ccf9722164a0bdc8_debris_window_rock_north_socket_v1` | `north` | `north` | — | all debris maps |

Free-socket world positions:

| Map | Cell | Socket | World centre | Cell floor |
|---|---|---|---|---|
| `gmap-3001` | c13 | south | (25.00, -38.02) | -1.5 |
| `gmap-3158` | c13 | south | (33.00, 63.02) | 1.5 |
| `gmap-3547` | c13 | south | (64.02, -10.50) | 1.5 |
| `gmap-3328` | c13 | south | (9.50, 25.02) | 0.0 |

Each free socket is a real 2.0 m x 2.1 m hole: the library room builds only the
side returns, the lintel and the matching colliders (`room.gd::_build_opening` /
`_build_opening_wall`). There is no map cell, no floor collider and no light
beyond it, so the hole renders black and the module floor simply ends.

## 2. Root cause

1. `chevron-corridor-v2-north-south-socket/room.gd` and
   `wooden-verdure-hall-v2-north-south-socket/room.gd` both declare
   `connector_open_ids = ["north", "south"]`. Both openings are built as gaps.
2. The generator gives the module cell only one required port, so only the north
   socket is joined to a shape room. The south socket has no port, no edge and no
   neighbour.
3. `generative_map_assembly.gd` opened the sockets with the scene's exported
   `connector_open` switch. The chevron and wooden-hall variants expose no such
   switch (their openings are unconditional), so nothing ever closed the far
   side. That is the unsealed doorway the operator ran through.

This is an assembly placement fault, not a library-room geometry fault: a
two-socket room is legitimate as a through-connector, and fixing it inside the
frozen scene would break its accepted standalone form.

## 3. Fix

`godot_walk/scripts/generative_map_assembly.gd`:

- New `seal_module_sockets` runtime pass (default `true`). After a module is
  placed, `_seal_free_sockets` treats a socket as connected when it is the
  placement socket **or** its world centre lands on one of the cell's
  `required_ports` (0.05 m tolerance). Every other socket gets a cap.
- `_add_socket_cap` adds, in the module's local frame, a wall panel over the
  opening: clear size plus 0.1 m into each return and into the lintel, 0.4 m
  thick and set 0.1 m into the module so it covers the full wall the opening was
  cut from, with a `StaticBody3D` and `BoxShape3D`. The panel uses the module
  boundary's render layer and a solid PSX-safe backrooms colour, so a textured
  wall's box UVs cannot sample a dark tile and still read as a hole.
- `socket_cap_count()` exposes the cap count for the headless checks.

No library scene, catalog, material language, player script or project setting
was edited. No shape-room file was regenerated — the generated maps and
`shape_rooms/` are byte-identical.

## 4. Regression check

New `godot_walk/scripts/issue319_socket_seal_checks.gd`, wired into
`test_issue183_shape_rooms.gd` for every map the test runs on:

- It recomputes the connected-socket set independently from the assembly
  (placement socket + required-port match).
- For every remaining free socket it stands the player capsule 0.4 m beyond the
  socket plane, at 0.45 m, 1.05 m and 1.75 m above the floor and at -30 %, 0 %
  and +30 % of the opening half-width. A sealed socket must touch a non-floor
  collider at all nine probes; otherwise the check fails with
  `free socket <id> is unsealed; a player can walk through the black opening
  and fall off the map`.
- New negative control `module_socket_unsealed`: builds the same map with
  `seal_module_sockets = false` and requires the check to report the free socket
  as open. This is the pre-fix state and proves the check can fail.

The existing `check_flood` already proves each module cell is reachable from the
spawn (`flood_cells=14/14`, `15/15`, `16/16` in the runs below), so a cap on
every free socket means no spawn-reachable path can use one to leave the volume
or fall below the floor. A floor-only flood cannot express this bug: the escape
is through an empty aperture over the void, not across a walkable sample.

## 5. Before / after

### Headless (before, via the negative control on `gmap-3001`)

`checks/runtime_gmap-3001-gmap-0.14.0.json`:

```json
"module_socket_unsealed": {"applicable": true, "failed_as_expected": true,
  "failures": 1, "first_failure": "c13: free socket south is unsealed; a player
  can walk through the black opening and fall off the map", "free_sockets": 1,
  "sealed": 0}
```

The same report's positive check after the fix:

```json
"socket_seals": {"cap_nodes": 1, "failures": [], "free_sockets": 1,
  "modules": 2, "sealed": 1}
```

### Renders

The capture script is `godot_walk/scripts/capture_issue319_socket_caps.gd`.
`--seal=0` removes the caps after assembly to reproduce the old open end.
Captures are gitignored by repo rule and stay local at
`godot_walk/evidence/2026-11-29-issue-319/captures/`:

| Map | Before (open) | After (sealed) |
|---|---|---|
| gmap-3001 chevron | `gmap-3001-gmap-0.14.0_c13_south_face_open.png` | `gmap-3001-gmap-0.14.0_c13_south_face_sealed.png` |
| gmap-3001 wide | `..._c13_south_wide_open.png` | `..._c13_south_wide_sealed.png` |
| gmap-3158 chevron | `gmap-3158-gmap-0.14.0_c13_south_face_open.png` | `gmap-3158-gmap-0.14.0_c13_south_face_sealed.png` |
| gmap-3547 wooden hall | `gmap-3547-gmap-0.14.0_c13_south_face_open.png` | `gmap-3547-gmap-0.14.0_c13_south_face_sealed.png` |

Before: a black rectangle cut into the wall, floor ending at the sill. After: a
solid pale wall panel flush in the opening, with the module's header and returns
unchanged.

## 6. Checks run

| Check | Result |
|---|---|
| `python3 -m pytest -q godot_walk/scripts` | 1753 passed, 5 skipped, 94 subtests passed |
| `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0, 2558 seals, 0 problems |
| `python3 godot_walk/scripts/register_video_sources.py validate` | `{"valid": true, "registered_count": 13}` |
| `test_issue183_shape_rooms.gd` gmap-3001 | PASS, `free_sockets=1/1 sealed socket_caps=1` |
| `test_issue183_shape_rooms.gd` gmap-3158 | PASS, `free_sockets=1/1 sealed socket_caps=1` |
| `test_issue183_shape_rooms.gd` gmap-3547 | PASS, `free_sockets=1/1 sealed socket_caps=1` |
| `test_issue183_shape_rooms.gd` gmap-3328 (older wooden hall) | PASS, `free_sockets=1/1 sealed socket_caps=1` |
| `test_issue183_shape_rooms.gd` gmap-11 (column-bounded + debris) | PASS, `free_sockets=0/0` |
| `test_issue183_shape_rooms.gd` gmap-2060 (column-bounded + industrial hall) | PASS, `free_sockets=0/0` |
| `test_issue168_two_room_walkthrough.gd` | PASS |

## 7. Affected maps

- `gmap-3001-gmap-0.14.0` — chevron corridor v2, `c13:south` (the columned room
  from the operator report).
- `gmap-3158-gmap-0.14.0` — chevron corridor v2, `c13:south`.
- `gmap-3547-gmap-0.14.0` — wooden-verdure hall, `c13:south` (same assembly
  fault, no columns).
- `gmap-3328-gmap-0.12.0` — committed older map with the wooden-verdure hall,
  `c13:south`; fixed by the same runtime pass.

Maps with the single-socket `godot_later_bay_column_bounded_v1` or the
debris-window rock room are unaffected (`free_sockets=0`). The second chevron v2
variant (`video_2671b32f256a4ee7_...`) exists in the library but is not placed as
a module in any committed map.

The operator still verifies by walking the maps; this report does not claim
operator approval.
