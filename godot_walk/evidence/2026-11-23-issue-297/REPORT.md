# Issue 297 — the gmap-2060 stairwell is not flush with the door

Date: 2026-11-23
Issue: #297 (operator walk of `gmap-2060-gmap-0.14.0`, follow-up to #296)
Status: **DONE for the worker scope.** The one stair/ramp connection in the map
is now walkable without jumping. The issue stays open for the operator re-walk.

## 1. Which connection

`gmap-2060-gmap-0.14.0` has exactly one non-level direct connection:

| field | value |
| --- | --- |
| edge | `c03:p2` → `c09:p0` |
| kind | `ramp` |
| lower cell | `c03`, `floor_y = 0.0` |
| upper cell | `c09`, `floor_y = 1.5` |
| ramp | `rise_m = 1.5`, `run_m = 3.25`, `width_m = 2.2`, `angle_deg = 24.775141` |
| door plane | `x = 0`, `z = 28.5`, normal `[-1,0]` on `c03`, `[1,0]` on `c09` |

The other elevated cell, `c12` (`floor_y = 1.5`), is connected to `c09` at level
(`c09:p1` → `c12:p0`), and the two diagonal passages (`dl00`, `dl01`) are at
level. So the operator's "stairwell between two rooms" is the `c03` ↔ `c09`
ramp.

## 2. Measured gap

### The generated specs are flush

In the committed shape-room specs the ramp starts on the door plane and rises to
the upper floor:

- `c03.json`: `ramps[0].start_xz = [0.0, 28.5]` (the `c03:p2` door),
  `direction_xz = [1.0, 0.0]` (into the lower room), `rise_m = 1.5`,
  `run_m = 3.25`.
- `c03.json`: `c03:p2.sill_height_m = 1.5`.
- `c09.json`: `floor_y = 1.5`, `c09:p0.sill_height_m = 0.0` (local).

At the door plane (`x = 0`) the ramp top is `y = 1.5` and the upper floor is
`y = 1.5`. The spec-level gap is **0.0 m**, and the shipped map passes the old
elevation checks (`elevation_ramp_rise`, `elevation_ramp_run`,
`elevation_ramp_angle`, `elevation_ramp_fit`, `elevation_room_clearance`).

### The assembled collider is not flush

The gap is added at assembly time by the shared floor-seam rule
(`godot_walk/scripts/shape_room_builder.gd`, `_add_floor_seam`). Every open
doorway gets a floor seam box centred on the doorway with a half-reach of
`SEAM_REACH = 0.1 m`, whose top is that room's floor. On the **upper** side of a
ramp this box reaches `SEAM_REACH = 0.1 m` past the door plane into the lower
room, at the upper floor height:

- ramp surface `0.1 m` into `c03`: `1.5 − 1.5 × 0.1 / 3.25 = 1.4538462 m`
- seam top: `1.5 m`
- **step at the seam edge: 0.0461538 m ≈ 4.6 cm**

The measured walkable-surface step is **5.5 cm at 70°**, at `x = 0.12`,
`z = 27.8` (the first sampled point after the 0.1 m seam edge). A downward
raycast profile along `z = 28.5` before the fix:

```text
x=0.00  floor 1.500 (header above; seam top)
x=0.05  floor 1.500  WalkableFloor   <- upper-room seam, 0.1 m into c03
x=0.10  floor 1.500  WalkableFloor   <- seam edge
x=0.15  floor 1.431  Ramp_c03_p2
...
x=3.25  floor 0.000  WalkableFloor
```

The player capsule (radius 0.3, height 1.2) contacts the square seam edge with
normal `(0.820, 0.572)`, i.e. **55° from vertical**. `player.gd` is a plain
`CharacterBody3D`: it has **no step-up code** (only `floor_snap_length = 0.3`,
which snaps *down*), so `move_and_slide` treats anything steeper than the
engine's default `floor_max_angle` (45°) as a wall. A simulated walk with no
jump input stops at `x = 0.346`, `y = 1.9716`, **0.35 m before the door**, and
never enters `c09` — matching the operator report.

`player.gd` was read only and is unchanged.

## 3. Rule fixed

`godot_walk/scripts/shape_room_builder.gd`, `_add_floor_seam`:

```gdscript
if String(doorway.get("vertical", "level")) == "ramp" and float(doorway.get("sill", 0.0)) <= EPSILON:
	# Upper side of a ramp: the ramp already reaches the door threshold ...
	return
```

A ramp doorway records `vertical = "ramp"` on both sides and a sill only on
the lower side (`sill_height_m = rise`); the upper side has `sill = 0`. The
upper side therefore adds no floor seam: the ramp surface, which reaches the
door plane exactly at the upper floor, is the threshold. The lower side keeps
its seam at the lower floor, below the ramp, where it cannot be walked on. This
is a rule in the shared builder, so it holds for every map, every seed and every
ramp, not only `gmap-2060`.

Drops are deliberately unchanged: for a `drop` the upper-side seam is the
intended ledge lip. The condition only matches `ramp`.

## 4. Why no shape rooms or maps were regenerated

The committed shape-room specs and the map data are already flush (section 2).
The gap existed only in the assembled collision seam, so the cause is not in the
shape rooms and no shape room, map, `.fill.json`, `.svg`, `catalog.json`,
snapshot or library room was touched. No generator seed or map id changed.

## 5. Checks added

### 5.1 Map validator (Python)

`godot_walk/scripts/gmap_elevation.py`: new `ramp_door_flush_errors`, called by
`elevation_errors`, reports `elevation_ramp_door_flush` when a map's ramp does
not end at the shared door point or when its `rise_m` does not span the full
floor difference. Missing ports report `elevation_ramp_door_missing`.
`generative_map.py validate` therefore fails on a stair/ramp that cannot meet
the door sill.

Unit tests in `godot_walk/scripts/test_gmap_elevation.py`:
`test_ramp_threshold_must_be_flush_with_the_door` (moves the upper port off the
door point) and `test_ramp_rise_must_span_the_floor_difference` (shortens the
declared rise), both assert the new code is raised.

### 5.2 Assembled-surface validator (headless Godot)

`godot_walk/scripts/issue297_ramp_checks.gd`, `check_ramp_thresholds`: samples
the *assembled* walkable surface with downward rays every 2 cm across the door
plane (three lanes) and fails on any rise steeper than the player can walk
(45°, `CharacterBody3D` default `floor_max_angle`; `player.gd` adds no
step-up). It reports the worst slope ratio and the worst step in metres. This
is the check that fails on the pre-fix geometry: `worst_slope = 2.77`,
`worst_step = 5.5 cm`.

It is wired into the existing shape-room validator run
(`godot_walk/scripts/test_issue183_shape_rooms.gd`), so the operator's requested
`issue183` run reports `ramp_thresholds=N/N ramp_step_cm=...` for any map with
ramps.

### 5.3 Headless traversal test

`godot_walk/scripts/test_issue297_ramp_traversal.gd` drives a
`CharacterBody3D` with the player capsule (`player.tscn`: radius 0.3, height
1.2), `floor_snap_length = 0.3` and `SPEED = 4.0` from the ramp foot up into the
upper room. It **never sets an upward velocity**, so a jump cannot help; success
requires crossing the door plane by 0.6 m and standing on the upper floor.
It also runs a negative control that lays the pre-fix upper-side seam (a
`0.2 × 0.12 × width` slab at the upper floor, reaching `0.1 m` into the lower
room) over the door and requires the walker to be blocked. The test runs the
surface validator too.

## 6. Verification

All Godot commands were run with `--headless`. Timeouts are explicit.

| Check (timeout) | Result |
| --- | --- |
| `python3 godot_walk/scripts/generative_map.py validate godot_walk/room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json` (180 s) | `{"valid": true, "errors": []}` (exit 0) |
| `python3 godot_walk/scripts/generative_map.py validate godot_walk/room_catalog/generative_maps/gmap-2027-gmap-0.14.0.json` (180 s) | `{"valid": true, "errors": []}` (exit 0) |
| `timeout 900 python3 -m pytest -q godot_walk/scripts` (900 s) | `1653 passed, 5 skipped, 94 subtests passed in 285.89s` (exit 0) |
| `godot4 --headless … test_issue183_shape_rooms.gd` — `gmap-2060-gmap-0.14.0` (480 s) | PASS, 14 rooms, 34/34 edges, flood 16/16, `ramp_thresholds=1/1 ramp_step_cm=0.0` |
| `godot4 --headless … test_issue183_shape_rooms.gd` — `gmap-2027-gmap-0.14.0` (480 s) | PASS, 14 rooms, 32/32 edges, flood 15/15, `ramp_thresholds=1/1 ramp_step_cm=0.0` |
| `godot4 --headless … test_issue183_shape_rooms.gd` — `gmap-279-gmap-0.13.0` (480 s) | PASS, `ramp_thresholds=3/3 ramp_step_cm=0.0` |
| `godot4 --headless … test_issue183_shape_rooms.gd` — `gmap-2-gmap-0.12.0` (480 s) | PASS, `ramp_thresholds=1/1 ramp_step_cm=0.0` |
| `godot4 --headless … test_issue297_ramp_traversal.gd` — `gmap-2060-gmap-0.14.0` (300 s) | PASS: `ramps=1 thresholds=1/1 samples=609 worst_slope=0.46 walks=1/1 control_blocked=true` |
| `godot4 --headless … test_issue297_ramp_traversal.gd` — `gmap-2027-gmap-0.14.0` (300 s) | PASS, same shape |
| Pre-fix run of the same test (builder change temporarily removed, then restored) | FAIL: `6 cm step at (0.12, 27.8) (70 deg)`, walker stopped 0.35 m before the door, `thresholds=0/1 walks=0/1` |

Runtime receipts:
`runtime_gmap-2060-gmap-0.14.0.json` and
`runtime_gmap-2027-gmap-0.14.0.json` in this directory.

Lint: `ruff check` on the two changed Python files reports one finding, the
pre-existing unsorted import block at the top of `gmap_elevation.py` (I001),
which this change does not touch; the added code itself is clean.
`ruff format --check` would reformat many pre-existing lines across the whole
file, so no formatter rewrite was applied (it would bury the fix in unrelated
churn).

`test_issue201_elevation.gd` still reports its pre-existing, unrelated failures
on `gmap-0.14.0` maps: it expects a `WallRiser` between two directly connected
cells at different floors even though `generative_map_assembly.gd`
(`_add_risers` → `_has_direct_connection`) deliberately builds none, and it
flags the ramp-step visual boxes as coplanar with the side walls. Both are
present before this change on `gmap-2027-gmap-0.14.0` as well; the ramp
traversal inside that test reported `ramp_edges=1/1` before and after. They are
not caused by, and do not affect, this fix.

## 7. Files changed

- `godot_walk/scripts/shape_room_builder.gd` — rule fix (upper ramp seam).
- `godot_walk/scripts/gmap_elevation.py` — `ramp_door_flush_errors` validator.
- `godot_walk/scripts/test_gmap_elevation.py` — two validator unit tests.
- `godot_walk/scripts/test_issue183_shape_rooms.gd` — runs the new validator.
- `godot_walk/scripts/issue297_ramp_checks.gd` — new assembled-surface check.
- `godot_walk/scripts/test_issue297_ramp_traversal.gd` — new traversal test.
- `godot_walk/evidence/2026-11-23-issue-297/` — this report and runtime JSON.

Not changed: `godot_walk/scripts/player.gd`, `godot_walk/project.godot`,
`room_catalog/catalog.json`, library rooms, committed maps, shape rooms,
snapshots, accepted decisions (including the #277 decide-integration record and
the event ledger). `decide-integration`, `accept-module-metadata` and
`refresh-module-metadata` were not run. No `git stash`, no push, issue not
closed.
