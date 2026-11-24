# Issue 299 — loopiness walk experiment prototype (variants A, B, C-proxy)

Date: 2026-11-24
Issue: #299 (implements the approved note `docs/LOOPINESS_WALK_EXPERIMENT.md`
from #298)
Status: **prototype, tests and evidence are ready; the issue stays open for the
operator walks.**

The prototype is opt-in behind `--loopiness=`. With no flag, the walk is the
current build: the follower keeps its normal cadence, the door re-roll keeps its
normal rule, no experiment driver is added, no marker or proxy is created and no
experiment log is written.

Nothing in the committed maps, shape rooms, `catalog.json`, library rooms,
`scripts/player.gd` or `project.godot` was edited. The map file hashes in
`runtime_issue299.json` are equal before and after the headless run.

## 1. What the prototype adds

| Piece | Path | Scope |
| --- | --- | --- |
| Experiment driver and modes | `godot_walk/scripts/maze_loopiness_experiment.gd` | A0, A1, B, C-proxy |
| Append-only event log and seal | `godot_walk/scripts/maze_loopiness_log.gd` | JSONL, chained state hash |
| Assembly opt-in | `godot_walk/scripts/generative_map_assembly.gd` | one hook; no flag = old path |
| Headless test | `godot_walk/scripts/test_issue299_loopiness.gd` | all three required checks |

Every accepted change is a runtime overlay. The committed map is only read. Each
record is written one JSON object per line with `schema_version: 1`,
`event_index`, `base`, `prev_state_hash` and `state_hash`. The state hash uses
the same canonical JSON bytes as `maze_mutation.py`, so the files replay with the
existing CLI:

```bash
python3 godot_walk/scripts/maze_mutation.py replay \
  --map godot_walk/room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json \
  --log godot_walk/evidence/2026-11-24-issue-299/loopiness-A1-test.jsonl
```

## 2. The "saw it" predicate

All modes use the note's predicate and no timer:

```text
saw(target)  = target in visited_cells
left(target) = saw(target) and player_cell != target
               and cell_is_hidden(base_map, player_cell, target)
```

Visibility is the existing bounded graph walk (`maze_visibility.gd`, depth 2).
The trigger is evaluated on a cell entry, not on a clock. Rejected changes are
not written in these three modes because the approved routes cannot reach the
guards; a refused change leaves the log untouched rather than malformed.

## 3. Variant A0 — observe the near-repeat pair

**Trigger.** Enter `c02`, then enter `c11`. Two `room_entered` trigger records,
no mutation.

**Walk command** (run from the repository root):

```bash
godot4 --path godot_walk --rendering-driver vulkan --resolution 1280x720 \
  res://scenes/generative_map_walkthrough.tscn -- \
  --map=res://room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json \
  --rooms=res://room_catalog/shape_rooms/gmap-2060-gmap-0.14.0/index.json \
  --loopiness=A0 \
  --loopiness-log=res://evidence/2026-11-24-issue-299/operator-loopiness-A0.jsonl
```

**Route.** Spawn at `c00` → `c02` (look at ceiling, lamps, size) → `c00` →
`c01` → `c03` → `dp00` → `c06` → `c11` (look at the same details). Stop after
`c11`.

**Expected log.** Exactly two `room_entered` trigger records, for `c02` and
`c11`; no `follower_edit`. The follower is off in this mode.

**Record in the verdict.** Which detail told you the rooms were different:
ceiling, lamps, size or light?

## 4. Variant A1 — move the one detail

**Trigger.** The first cell entry where `saw(c02) and saw(c11) and left(c02) and
left(c11)` holds. On the approved route this is the return entry to `c03` (the
same cell as the note's example mutation). At `c11` the player is still in the
second room, and at `c06`/`dp00` the second room is still visible; `c03` is the
first entry where both rooms are hidden.

**Change.** One surface variant on `c02`: `ceiling` `clean` → `worn`. Nothing
else changes — not the envelope, floor, wall, trim, lamps, passages, spawn,
exit or palette.

**Walk command:**

```bash
godot4 --path godot_walk --rendering-driver vulkan --resolution 1280x720 \
  res://scenes/generative_map_walkthrough.tscn -- \
  --map=res://room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json \
  --rooms=res://room_catalog/shape_rooms/gmap-2060-gmap-0.14.0/index.json \
  --loopiness=A1 \
  --loopiness-log=res://evidence/2026-11-24-issue-299/operator-loopiness-A1.jsonl
```

**Route.** `c00` → `c02` → `c00` → `c01` → `c03` → `dp00` → `c06` → `c11` →
back `c06` → `dp00` → `c03` (trigger fires on entry to `c03`) → `c01` → `c00`
→ `c02`. Look at the `c02` ceiling on the second visit.

**Expected log.** One `room_entered` trigger for `c03`, then one
`follower_edit` with `change.class = "surface_variant"`,
`change.layer_version = "maze-surface-0.1.0"`,
`before.ceiling = "clean"`, `after.ceiling = "worn"`,
`target.cell_id = "c02"`, `stream = "loopiness-a:near-repeat"`. The
`validation.checks` list contains `saw_target`, `left_target`,
`target_hidden`, `forced_experiment_target`, `not_current_cell`,
`not_spawn_or_exit`. There is no branching `draw`.

**Record in the verdict.** On returning to `c02`, do you doubt which room had
the clean ceiling? Does the second visit feel like a loop?

## 5. Variant B — findable door re-roll (gmap-279)

**Trigger.** The normal door crossing and `E` open. This mode changes no rule.
The re-roll commit remains the existing `maze_door_runtime.gd` behaviour.

**Findability aid.** At load the driver prints the `MAZE_DOORS` plan statistics
and the usable crossings, and places one small unlit marker on each usable
door. A door the enumerator rejected is never marked. On `gmap-279` the load
output is:

```text
MAZE_DOORS stats={ "doors": 16, "generated": 15, "library": 1, "leaf_capable": 14, "eligible_crossings": 3 } eligible=3 usable=2 crossings=[{ "threshold_id": "c02|c11", "from_cell": "c11", "to_cell": "c02" }, { "threshold_id": "c06|c11", "from_cell": "c06", "to_cell": "c11" }]
```

**Walk command:**

```bash
godot4 --path godot_walk --rendering-driver vulkan --resolution 1280x720 \
  res://scenes/generative_map_walkthrough.tscn -- \
  --map=res://room_catalog/generative_maps/gmap-279-gmap-0.13.0.json \
  --rooms=res://room_catalog/shape_rooms/gmap-279-gmap-0.13.0/index.json \
  --loopiness=B \
  --loopiness-log=res://evidence/2026-11-24-issue-299/operator-loopiness-B.jsonl
```

**Route.** Spawn at `c00` → `c04` → `c06` → cross the marked ramp door into
`c11` (the door latches behind you) → turn around and press `E` near the
latched door → walk back through `c06` and compare the route.

**Expected log.** One `door_lock`, one `player_opened_door` trigger and one
`door_reroll` with the existing `rewire` block. The copied records are
renumbered into the single experiment log; the re-roll itself is unchanged.

The reference 2060 walk with `--loopiness=B` prints the same plan shape and
`usable=0`, so no marker is placed and no door latches:

```bash
godot4 --path godot_walk --rendering-driver vulkan --resolution 1280x720 \
  res://scenes/generative_map_walkthrough.tscn -- \
  --map=res://room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json \
  --rooms=res://room_catalog/shape_rooms/gmap-2060-gmap-0.14.0/index.json \
  --loopiness=B \
  --loopiness-log=res://evidence/2026-11-24-issue-299/operator-loopiness-B-2060.jsonl
```

**Record in the verdict.** Was the change noticed at the door or only on the
route? Did the route feel like a loop, recognisable or random?

## 6. Variant C-proxy — landmark moved behind the player

**Object.** One unlit column mesh (2.0 m tall, radius 0.25 m) with a static
cylinder collider. It is an experiment object, not the map landmark and not a
library module. It starts at `c00` offset `(-4.5, 0, -1)` from the room centre
so it does not share the spawn point.

**Trigger.** `saw(c00) and left(c00) and cell_is_hidden(player_cell, c00) and
cell_is_hidden(player_cell, c04)`. The note requires both the source and the
destination to be hidden. Under the existing depth-2 visibility the first route
cell where both are hidden is `c11`; at `c03`/`c04` either `c00` or the
destination `c04` is still visible. The move therefore fires on entering `c11`.

**Change.** The proxy moves from `c00` (9.5, 0, 4.0) to `c04` (9.0, 0, 42.0).
No map, cell, passage, doorway, layer, spawn or exit changes.

**Walk command:**

```bash
godot4 --path godot_walk --rendering-driver vulkan --resolution 1280x720 \
  res://scenes/generative_map_walkthrough.tscn -- \
  --map=res://room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json \
  --rooms=res://room_catalog/shape_rooms/gmap-2060-gmap-0.14.0/index.json \
  --loopiness=C-proxy \
  --loopiness-log=res://evidence/2026-11-24-issue-299/operator-loopiness-C.jsonl
```

(`--loopiness=C` is the short alias; both select the same mode.)

**Route.** Spawn at `c00`; look at the proxy column. Walk `c00` → `c01` →
`c03` → `dp00` → `c06` → `c11` (the move fires on entry to `c11`). Walk back
`c11` → `c06` → `dp00` → `c03` → `c04` and look for the column. Then return to
`c00`; the column is gone.

**Expected log.** One `room_entered` trigger for `c11`, then one
`follower_edit` with `change.class = "landmark_move"`,
`change.layer_version = "landmark-proxy-0.1.0-experiment"`,
`target.cell_id = "c00"`, `before/after` naming `c00`/`c04` and the transform,
and `validation.checks` with `exception_active`,
`exception:operator_landmark_move_experiment_299`, `scope_single_landmark`,
`scope_single_event`, `saw_landmark`, `left_landmark`, `target_hidden`,
`exit_reachable`, `pinned_route`, `forced_experiment_target`. The door runtime
is disabled in this mode, so no re-roll can happen in the same run.

**Record in the verdict.** Does the absence of the object at `c00` create
loopiness, or the moved object at `c04`? Does the proxy act as a landmark at
all? Record a negative result too.

## 7. Reversibility

The runtime keeps the before/after pair of the last change. Reversal is itself
an overlay event:

- A1 calls `set_cell_surface_variants("c02", before)` and appends a `repair`
  record whose `before` is the worn value and whose `after` is the clean value.
- C moves the proxy back to `c00` and appends the same `repair` shape.
- B reverses through the existing run save: the stored `door_reroll` is the
  state and the latch/unlock records replay through `maze_door_runtime.gd`.

The note's "remove the event and replay" reversal is exercised by
`state_hash_without_experiment_changes()`: the headless test drops the
experiment's own mutation records and gets back the initial state hash for A1
and C.

## 8. Headless checks

Command (explicit timeout 300 s):

```bash
timeout 300 godot4 --headless --path godot_walk \
  --script res://scripts/test_issue299_loopiness.gd
```

Result: `ISSUE299_LOOPINESS: PASS a0=ok a1=ok b=ok c=ok flag_off=ok
map_2060=unchanged map_279=unchanged`.

The test covers exactly the three required properties:

1. **Trigger only after "saw it".**
   - A1 does not fire on `c00→c01→c03→dp00→c06→c11` (only `c11` seen) or on
     `c00→c02→c00→c01→c03` (only `c02` seen). It fires only on the return entry
     to `c03` after both are hidden.
   - C does not fire while `c04` is the current cell. It fires at `c11` when
     both `c00` and `c04` are hidden.
2. **Change is logged and reversible.**
   - A1 records one trigger plus one `surface_variant` mutation; the room shows
     a worn ceiling; `repair` restores clean; replay without the experiment
     mutations returns the initial state hash.
   - C records one trigger plus one `landmark_move`; the proxy is in `c04`;
     `repair` returns it to `c00`; replay without the experiment mutations
     returns the initial state hash.
   - B records a relayed `door_lock`; the findability list is exactly
     `c02|c11` and `c06|c11`; the door eligibility rule is not changed.
3. **Flag off = no change.**
   - The empty mode installs no driver, leaves an already-enabled follower
     enabled, leaves no `maze_loopiness_experiment` meta and adds no marker.
     A selected mode disables the autonomous follower. Both map hashes are
     unchanged. A no-flag walk emits no `MAZE_DOORS` experiment line.

Runtime receipt: `runtime_issue299.json` in this directory.

The test logs are also suitable for Python replay:

```text
loopiness-A0-test.jsonl  replay ok, state hash 1c0d8d8c3486bde7..., no overrides
loopiness-A1-test.jsonl  replay ok, cell_overrides c02
loopiness-B-test.jsonl   replay ok, door_overrides c06|c11 = latched
loopiness-C-test.jsonl   replay ok, cell_overrides c00
```

## 9. Verification runs

All commands were run from the repository root with explicit timeouts.

| Check | Command (timeout) | Result |
| --- | --- | --- |
| Map validator, 2060 | `timeout 180 python3 godot_walk/scripts/generative_map.py validate godot_walk/room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json` | `{"valid": true, "errors": []}` (exit 0) |
| Map validator, 2027 | `timeout 180 python3 ... gmap-2027-gmap-0.14.0.json` | `{"valid": true, "errors": []}` (exit 0) |
| Map validator, 279 | `timeout 180 python3 ... gmap-279-gmap-0.13.0.json` | `{"valid": true, "errors": []}` (exit 0) |
| Python suite | `timeout 900 python3 -m pytest -q godot_walk/scripts` | `1653 passed, 5 skipped, 94 subtests passed in 283.98s` (exit 0) |
| Issue 299 headless | `timeout 300 godot4 --headless ... test_issue299_loopiness.gd` | PASS, all modes, map hashes unchanged |
| Issue 183, 2060 | `timeout 480 godot4 --headless ... test_issue183_shape_rooms.gd -- --map=...2060... --rooms=...2060...` | PASS: 14 rooms, 34/34 edges, flood 16/16, `ramp_thresholds=1/1 ramp_step_cm=0.0` |
| Issue 183, 2027 | `timeout 480 godot4 --headless ... test_issue183_shape_rooms.gd -- --map=...2027... --rooms=...2027...` | PASS: 14 rooms, 32/32 edges, flood 15/15, `ramp_thresholds=1/1 ramp_step_cm=0.0` |
| Flag-off smoke | `timeout 120 godot4 --headless --quit-after 60 ...` with no `--loopiness` | exit 0, no experiment output |
| B smoke | `timeout 120 godot4 --headless --quit-after 120 ... --loopiness=B` on 279 | exit 0, `MAZE_DOORS ... usable=2` printed |
| A0/A1/C smoke | `timeout 90 godot4 --headless --quit-after 60 ... --loopiness=<mode>` on 2060 | exit 0, no script errors |

The two issue 183 runtime receipts are
`runtime_issue183_gmap-2060.json` and `runtime_issue183_gmap-2027.json`.

## 10. Files changed

- `godot_walk/scripts/maze_loopiness_experiment.gd` — new opt-in driver.
- `godot_walk/scripts/maze_loopiness_log.gd` — new append-only overlay log.
- `godot_walk/scripts/generative_map_assembly.gd` — one opt-in install hook.
- `godot_walk/scripts/test_issue299_loopiness.gd` — new headless test.
- `godot_walk/evidence/2026-11-24-issue-299/` — this report, the runtime
  receipt, the four test logs and the two issue-183 receipts.

Not changed: committed maps, shape rooms, `room_catalog/catalog.json`, library
rooms, snapshots, `scripts/player.gd`, `project.godot`, `scripts/generative_map.py`
and any generator source. No `git stash`, no commit, no push. The issue stays
open for the operator walks.
