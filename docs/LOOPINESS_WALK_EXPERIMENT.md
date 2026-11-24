# Walk experiment: which mutations evoke loopiness

Status: **proposal for operator review, not implemented.**

Style: ASD-STE100. The sentences are short. One term has one meaning. There are
no idioms.

Issue: #298. Related: #295, #209, #223, #231, #232, #234, #235, #236, #237,
#238, #239, #296, #297.

Date: 2026-11-24.

This document is the only deliverable of #298. It changes no code, no schema, no
generator, no map, no catalog, no snapshot, no index and no frozen file. It
starts no prototype. The operator approves this note before any code is written.

## 1. Purpose

The operator walked `gmap-2060-gmap-0.14.0`. The operator reported "loopiness".
The map has no landmark. The operator asked two questions:

1. Does the absence of a landmark cause the loopiness?
2. Does a landmark move, after the player has seen it and left the room, cause
   the same feeling?

The design hypothesis is:

> A change registers only if the player saw the thing that changed. A change
> that happens before the first sight, or while the player watches, does not
> produce the same doubt.

Therefore every trigger in this experiment is tied to "the player saw it". No
trigger uses a timer. A trigger uses a visited cell, a visibility check and a
"left the cell" check.

This note defines three variants:

- **A. Near-repeat rooms.** Two rooms on one route look the same. One small
  detail differs.
- **B. Findable door re-roll.** The existing door re-roll is made findable for
  the test. The player knows which door will re-roll.
- **C. Landmark moved behind the player.** One landmark moves after the player
  has seen it and left the room.

For each variant this note gives:

- the trigger;
- exactly what changes;
- how the change is logged in the event-log model of
  `docs/MAZE_DYNAMICS_PROPOSAL.md`;
- what stays pinned;
- what the operator should notice;
- the exact Godot walk command.

Section 5 lists what already exists in code and what does not. The operator
needs that list before the operator picks a variant.

### 1.1 Scope guard

In scope: the design of the three variants, their triggers, their log records,
their pin lists, their walk commands and the reversible operator exception for
variant C.

Out of scope: code, schema, generator, committed maps, shape rooms, catalog,
snapshot, index, frozen files, new assets and any prototype.

The map `gmap-2060-gmap-0.14.0` is only read. No regeneration is allowed. No
generator version is selected or downgraded for this experiment. Section 10
explains the one existing 0.13.0 fixture that variant B needs.

## 2. Terms

| Term | Meaning |
|---|---|
| Loopiness | The feeling that the player has been in this place before, or that the route is a loop. The operator judges this feeling. |
| Saw it | The player entered the cell, or the cell was in `visible_cells(player_cell)`, and the player then left the cell. The cell is hidden at the moment of the change. |
| Dwell | The time the player spent in a cell or in view of a thing. Dwell is an observation. Dwell is not a timer and never feeds a draw. |
| Event log | The ordered, append-only record defined in `docs/MAZE_DYNAMICS_PROPOSAL.md` section 3. |
| Base map | The committed map JSON. The experiment only reads it. |
| Overlay | The runtime difference from the base map. The overlay is never written into the map. |
| Pinned | An item that the experiment must not change. |
| Near-repeat | Two rooms on one route that look the same at first look and differ in one small detail. |
| Findable | The operator can see which door will re-roll before the crossing. |
| Usable re-roll | A crossing whose departed component has at least two hard-valid candidates and at least one candidate in the current tier. Door-level eligible is not enough. |
| Landmark | The map-level figure of layer `landmark:gmap-0.7.0` and its cell. It is a room shape, not a prop. |
| Proxy landmark | A runtime object that stands for a landmark in the experiment. It is not the map landmark. |
| Operator exception | A permission for one run. The operator grants it. The system records it. The system can reverse it. |
| Walk | One run of `res://scenes/generative_map_walkthrough.tscn` on one committed map. |

## 3. Decisions requested

1. Approve variant A in two steps. Step A0 is an observation of the existing
   near-repeat pair. Step A1 applies one small detail change after the player
   has seen both rooms.
2. Approve the A1 change. The recommendation is one surface variant on `c02`:
   the ceiling changes from `clean` to `worn`. The alternative is one lamp on
   `c11` that changes from `on` to `dead`.
3. Approve the forced-target rule for A1 and C. The experiment names the cell.
   The runtime does not draw the target from a keyed rank.
4. Decide the B map. Variant B has no usable re-roll on
   `gmap-2060-gmap-0.14.0`. The measured reason is in section 4.3. The choices
   are:
   - run B on `gmap-279-gmap-0.13.0`, the existing working fixture;
   - wait for a 0.14.0 map with a usable crossing;
   - grant a one-run 0.14.0 exception and name the rule that changes.
   The recommendation is the first choice.
5. Approve the B findability prototype. It prints the usable crossings at load
   and marks the door. It is off by default. It changes no rule.
6. Decide the C method. The map landmark is a room shape. A literal landmark
   move is a room rebuild, not a small change. The choices are:
   - C-literal on a landmarked map, with the rebuild;
   - C-proxy on `gmap-2060-gmap-0.14.0`, with one runtime landmark object;
   - defer C.
   The recommendation is C-proxy for the first walk, because `gmap-2060` has no
   landmark and C-literal is not small.
7. Approve the operator exception for C in section 9.4. The exception permits
   one landmark-class move in one run. The default rule stays "landmarks are
   excluded from edits".
8. Approve the logging rule. No schema change is needed. Variant C uses the
   existing `follower_edit` event with a new `change.class` value
   `landmark_move`. Variants A and B use their existing classes and event types.
9. Approve that the follower is off for A0 and B, and forced for A1 and C. The
   current build always runs the follower and has no switch. The switch is the
   smallest prototype.
10. Approve the version names in section 10.

## 4. The test map and the measured facts

### 4.1 The map

Source: a read-only scan of the committed map and the shape-room index on
2026-11-24.

| Fact | Value |
|---|---|
| Map id | `gmap-2060-gmap-0.14.0` |
| Generator version | `gmap-0.14.0` |
| Seed | `2060` |
| Attempt | `0` |
| Cells | 19 |
| Walkable cells | 16 (9 `ground`, 4 `threshold`, 3 `figure`) |
| Void cells | 3 (`c14`, `c15`, `c16`) |
| Library modules | 2: `c12` (column module, `floor_y = 1.5`), `c13` (industrial hall, `floor_y = 0.0`) |
| Figure cells | 3: `c00`, `c10`, `c13` |
| Spawn cell | `c00` |
| Exit cell | `c10`; threshold `c08|c10` |
| Map landmark | None. The map has no `landmark` key. Every `cell.landmark` is `null`. The named landmark stream also draws none for this seed. |

The map is a tree with two diagonal links. The level graph is:

```text
c00 - c01 - c03 - c04 - c05 - c07 - c08 - c10
              |     |     |     |
              |     |     +--- c06 - c11
              |     +-- c05 - c13
              +-- c09 - c12
diagonal: c03 - dp00 - c06
diagonal: c04 - dp01 - c08
```

The ramp is `c03 <-> c09`. The drop is `c00 -> c02`. The drop is pinned by the
proposal and is not part of a re-roll.

### 4.2 The near-repeat pair

The map has one useful near-repeat pair: `c02` and `c11`. Both are `dead_end`
box rooms in the `backrooms_yellow` palette. Both have the same floor, wall and
trim materials, and the same `wear = 1`.

The measured differences are:

| Item | `c02` | `c11` |
|---|---|---|
| Envelope | 20 x 16 m | 12 x 20 m |
| Area | 224 m2 | 140 m2 |
| Ceiling | clean | worn |
| Floor | worn | worn |
| Wall | clean | clean |
| Trim | worn | worn |
| Light tier | normal | dim |
| Lamps | 12 | 10 |
| Dead lamps | 2 (indices 2 and 11) | 8 (indices 0, 1, 2, 3, 5, 6, 8, 9) |
| Flicker lamps | 1 (index 9) | 0 |
| Ceiling height | 4.2 m | 4.5 m |

`c02` is a dead end off the spawn. `c11` is a dead end off `c06`. A single walk
can see both:

```text
c00 -> c02 -> c00 -> c01 -> c03 -> dp00 -> c06 -> c11
```

The pair is not a duplicate module. The map has two different library modules
(`c12`, `c13`) and neither is placed twice. The pair is a near-repeat by
material, primitive and function.

### 4.3 The door re-roll

The door runtime and the re-roll enumerator are implemented. The eligibility
rule is the proposal rule: a closable leaf, a bridge, a departed component of 3
to 8 cells, the exit outside the target, and at least two hard-valid candidates
with one in the tier.

On `gmap-2060-gmap-0.14.0` the measured result is:

| Step | Result |
|---|---|
| Door plan | 1 door-level eligible crossing: `c01 -> c03`, threshold `c01\|c03` |
| Target | 3 cells: `c00`, `c01`, `c02` |
| Passage universe | 2 passages: `c00-c01`, `c00-c02` |
| Hard-valid candidates | 0 |
| Enumerator reason | `no_candidate_in_tier` |
| Runtime latch | Fails. The capture reports `no_latchable`. |

The reason is structural. The target is a 3-cell lobe. The only two internal
passages are the two arms of the lobe. Removing either arm disconnects the
target, so no candidate passes the connected check. A larger target on this
map contains the exit cell `c10`, and the exit exclusion rejects it. So
**variant B cannot run on `gmap-2060-gmap-0.14.0` under the current rules.**

The working fixture is `gmap-279-gmap-0.13.0`. The measured result there is:

| Direction | Threshold | Target | Shortlist | Edit range |
|---|---|---|---|---|
| `c06 -> c11` | `c11:e0` (ramp) | 5 cells: `c00`, `c01`, `c04`, `c05`, `c06` | 2 | 1 to 2 |
| `c11 -> c02` | `c02:p2` (level) | 6 cells: `c00`, `c01`, `c04`, `c05`, `c06`, `c11` | 2 | 1 |

The `c06 -> c11` case is the readable test. The player walks into the `c11`
dead end over the ramp. The door latches behind the player. The player turns
around. The player presses `E`. The 5-cell side behind the door rewires.

The test `test_issue236_rewire.gd` passes on `gmap-279-gmap-0.13.0`. The door
plan reports 3 door-level eligible crossings. Only 2 are usable re-rolls.

### 4.4 The landmark

| Fact | Value |
|---|---|
| `gmap-2060-gmap-0.14.0` landmark | None |
| Committed maps with a placed landmark | 15 of 70 |
| Committed 0.14.0 maps with a placed landmark | 0 of 2 |
| Nearest landmarked map for a C-literal walk | `gmap-2-gmap-0.13.0`: dodecagon at `c02` |
| Landmark cells in one map | At most one. `landmark_errors` reports `multiple_landmarks` for two. |

The landmark is the room. `shape_room_landmark.py` builds the polygon outline
and the interior raster from the landmark record. The landmark room is not a
prop that a runtime transform can move.

## 5. What exists in code and what does not

This section is a read-only audit. It uses the current tree.

### 5.1 The event log

| Piece | Path | State | Use |
|---|---|---|---|
| Event envelope, keyed draw, fold, state hash | `godot_walk/scripts/maze_mutation.py` | Implemented and tested | Reference model for all variants |
| Trigger kinds | `maze_mutation.py:66-77` | Implemented | A, B, C triggers |
| Mutation event types | `maze_mutation.py:79-96` | Implemented | A, B, C records |
| Replay CLI | `maze_mutation.py:1213` | Implemented | Check a walk log |
| GDScript door/re-roll log | `maze_doors.gd`, `maze_rewire_runtime.gd` | Implemented in memory | B |
| GDScript follower log | `maze_follower_runtime.gd:293-318` | Implemented in memory | A, C |
| Run save | `maze_run_save.py`, `maze_run_save.gd` | Implemented | B; partial for A and C |

The gaps are:

1. The Godot runtime does not use `maze_mutation.py`. The GDScript drivers
   build their own event envelopes. The Python planner modules do use
   `maze_mutation.py`.
2. `generative_map_assembly.run_save()` exports only the door log
   (`generative_map_assembly.gd:252-255`). Follower edits are not in the save.
3. The walkthrough has no save key. `_unhandled_key_input` binds only `R`
   (`generative_map_assembly.gd:1002-1004`).
4. There is no runtime writer for an append-only JSONL file.

So A1 and C can be logged in the Python model, but the current runtime does not
persist their follower edits. The prototype in section 12 must fix this for A1
and C. Variant B already persists its events through the run save.

### 5.2 The follower

| Piece | Path | State | Use |
|---|---|---|---|
| Edit classes | `maze_follower.py:47`, `maze_follower_runtime.gd:19` | `reverb`, `lamp_state`, `lamp_flicker`, `wear`, `surface_variant` | A |
| Visibility predicate | `maze_visibility.gd:17`, `maze_follower.py:157` | Implemented | A, C |
| Hidden check | `maze_follower.py:188` | Implemented | A, C |
| Target must be visited and hidden | `maze_follower.py:623-664` | Implemented | A, C |
| Landmark excluded | `maze_follower.py:646`, `maze_follower_runtime.gd:166` | Implemented | C needs the exception |
| Landmark excluded at the assembly | `generative_map_assembly.gd:423, 437, 474` | Implemented | C needs the exception |
| Cadence | `maze_follower.py:1041`, `maze_follower_runtime.gd:439` | Distinct visited cells | A, C |
| Dwell | None | Missing | The trigger predicate does not need it. Dwell is operator-side. |
| Forced target | None | Missing | A1 and C need it. The current target is a keyed rank. |
| Follower off switch | None | Missing | A0 and B need it. `generative_map_assembly.gd:137-141` always adds the follower. |
| Landmark move class | None | Missing | C needs it. |
| Prop system | None | Missing. The proposal lists `prop_moved` as future work in section 5.2. | C-literal and C-proxy need a new object. |

The follower's current trigger is a cadence beat on distinct visited cells. The
target is a visited cell that is hidden now. That is close to "saw it and left",
but it is not the same predicate. The cadence beat can fire without the player
having seen the target's detail. The experiment needs the explicit predicate in
section 6.

### 5.3 The door re-roll

| Piece | Path | State | Use |
|---|---|---|---|
| Stream name | `maze_reroll.py:55`, `maze_reroll.gd:17` | `door-reroll:gmap-0.13.0` | B |
| Algorithm version | `maze_reroll.py:54`, `maze_reroll.gd:16` | `rewire-1` | B |
| Enumerator | `maze_reroll.py:688-1192`, `maze_reroll.gd` | Implemented | B |
| Runtime latch and open | `maze_door_runtime.gd:80-242` | Implemented | B |
| Runtime prepare and commit | `maze_rewire_runtime.gd:56-309` | Implemented | B |
| Rejected event | `maze_rewire_runtime.gd:268-309` | Implemented | B |
| Findability report | None | Missing | B needs it |
| Door marker | None | Missing | B needs it |

The stream name is the reserved name in the base map. It stays
`door-reroll:gmap-0.13.0` for a 0.14.0 map. It is not a generator version.

### 5.4 The landmark

| Piece | Path | State | Use |
|---|---|---|---|
| Landmark draw | `gmap_landmark.py:14, 50` | Implemented at generation | C-literal |
| Landmark room spec | `shape_room_landmark.py` | Implemented at generation | C-literal |
| Landmark contract | `gmap_landmark_rules.py:139-` | Implemented | C-literal |
| Runtime landmark move | None | Missing | C-literal needs it |
| Landmark exclusion in the proposal | `docs/MAZE_DYNAMICS_PROPOSAL.md:107, 567, 1522-1528` | Decided | C-literal needs the exception |

The proposal excludes the landmark from edits in three places:

- The layer table says "Excluded from edits; operator-approved figure".
- The pinned table says "Landmark cells and the landmark figure".
- The edit menu says the landmark is not in the menu, and "the landmark is a
  map-level figure, not a prop".

Variant C needs an explicit exception. Section 9.4 defines it.

### 5.5 Near-repeat support

There is no module duplication and no near-repeat detector. `gmap_modules.py`
places a library module in a cell that fits its footprint. The map uses each
module once. There is no similarity metric. The `c02` / `c11` pair is an
accident of the seed, not a generator feature.

So A0 is an observation of the base map. A1 needs a forced target. Neither
needs a generator change.

## 6. The event-log rule for all three variants

### 6.1 State

The model is the proposal model:

```text
O_0 = empty overlay
O_n = fold_events(base, E[1..n])
E   = append-only ordered event log
```

The base map is never rewritten. `event_index` is the only ordering that feeds a
draw. `occurred_at_utc` is bookkeeping and never feeds a draw.

### 6.2 Trigger records

Use the existing trigger record. No new trigger kind is needed.

| Trigger | Use | Required fields |
|---|---|---|
| `room_entered` | A0, A1, C | `player_cell`, `from_cell` |
| `player_opened_door` | B | `player_cell`, `from_cell` |
| `debug` | Operator start and stop markers | `player_cell` |

A trigger record has no `change` and changes no state. It occupies an
`event_index` so the sequence is explicit.

### 6.3 The "saw it" predicate

The experiment uses this predicate:

```text
saw(target)    = target is in visited_cells(E[1..n])
left(target)   = saw(target)
                 and player_cell != target
                 and cell_is_hidden(base_map, player_cell, target)
```

`visited_cells()` already exists in `maze_mutation.py:1067`. `cell_is_hidden()`
already exists in `maze_follower.py:188` and `maze_visibility.gd:46`.

The predicate is evaluated when a trigger fires. It is not evaluated on a
timer. The trigger event records `visibility.player_cell`,
`visibility.visible_cells` and `visibility.target_hidden`.

Dwell is optional. If the prototype measures dwell, the value goes in the
evidence file for the walk, not in the event schema. A later schema change can
add a dwell field. This note does not request that change.

### 6.4 Forced targets

A1 and C use a forced target. The operator or the prototype names the cell. The
runtime does not draw a target rank.

The event still gets an `event_index`. The event records the forced target in
`validation.checks` as `forced_experiment_target`. It records no branching
`draw`. This follows the proposal rule for a forced event: the index preserves
order, and a forced event has no branching draw to record.

### 6.5 Rejected changes

A rejected change is logged with the same `event_index` and
`validation.outcome = "rejected"` plus a reason. It changes no state. It is
evidence that the check ran.

### 6.6 Where the log lives

The log is not committed to the map folder. For this experiment the log goes to
the walk evidence folder:

```text
godot_walk/evidence/<walk-date>-issue-298/loopiness-<variant>.jsonl
```

The prototype must write one record per line, append-only. The run save stays
the runtime mechanism for B.

## 7. Variant A: near-repeat rooms

### 7.1 A0: observation first

A0 tests the base map with no mutation. It answers: do `c02` and `c11` already
feel like the same room?

**Trigger.** The player enters `c02`, then later enters `c11`. Two
`room_entered` trigger records are written. No mutation is written.

**What changes.** Nothing. The measured difference is in the base map: `c02`
has a clean ceiling and a normal light tier; `c11` has a worn ceiling and a dim
light tier.

**How it is logged.** Two trigger records:

```jsonc
{"record_kind": "trigger", "event_type": "room_entered",
 "trigger": {"kind": "room_entered", "player_cell": "c02", "from_cell": "c00"},
 "visibility": {"player_cell": "c02", "target_hidden": false,
                "visible_cells": ["c02"]}}
```

and the same record for `c11`. The base light and surface records are read from
the map and the shape-room spec. No overlay record is written.

**What stays pinned.** Everything. A0 is read-only.

**What the operator should notice.** On entry to `c11`, does the room feel like
`c02`? Which detail told the operator that this is a different room: the
ceiling, the lamps, the size or the light? Write the detail down before the
second room.

The follower must be off for A0. The current build always runs it. If the
operator cannot turn it off, the operator must ignore the follower edits and
the log must show them.

### 7.2 A1: move the one detail

A1 removes the detail that told the two rooms apart. The player has seen both
rooms. The player leaves `c11`. The first room, `c02`, changes after the player
is out of sight.

**Trigger.** The next `room_entered` after `left(c11)` and `left(c02)` holds:

```text
saw(c02) and saw(c11) and left(c02) and left(c11)
```

The trigger is not a timer. The trigger is the first cell entry that satisfies
the predicate.

**What changes.** One surface variant on `c02`:

| Field | Before | After |
|---|---|---|
| `ceiling` | `clean` | `worn` |
| `floor` | `worn` | `worn` |
| `trim` | `worn` | `worn` |
| `wall` | `clean` | `clean` |

The result is a `c02` whose ceiling matches `c11`. The alternative is one lamp
on `c11`: lamp index 4 or 7 changes from `on` to `dead`. The lamp change makes
the darker room darker. The surface change is closer to "a stain moved".

A stain position cannot be moved. The surface layer has whole-surface variants
`clean`, `worn` and `damaged`. It has no stain prop. The note uses the surface
variant because it is the existing small detail.

**How it is logged.**

1. One `room_entered` trigger record for the cell that satisfies the predicate.
2. One `follower_edit` mutation record:

```jsonc
{
  "record_kind": "mutation",
  "event_type": "follower_edit",
  "event_index": 9,
  "event_id": "mut-gmap-2060-gmap-0.14.0-000009",
  "base": {"map_id": "gmap-2060-gmap-0.14.0", "seed": 2060, "attempt": 0},
  "trigger": {"kind": "room_entered", "player_cell": "c03", "from_cell": "c06"},
  "target": {"cell_id": "c02"},
  "stream": "follower:gmap-0.13.0",
  "change": {
    "class": "surface_variant",
    "layer_version": "maze-surface-0.1.0",
    "before": {"ceiling": "clean", "floor": "worn", "trim": "worn", "wall": "clean"},
    "after":  {"ceiling": "worn",  "floor": "worn", "trim": "worn", "wall": "clean"}
  },
  "visibility": {"player_cell": "c03", "target_hidden": true,
                 "visible_cells": ["c03", "c09"]},
  "validation": {"outcome": "accepted",
                 "checks": ["saw_target", "left_target", "target_hidden",
                            "forced_experiment_target", "not_current_cell",
                            "not_spawn_or_exit"]}
}
```

The `change.class` is an existing value. The event type is existing. No schema
change is needed.

**What stays pinned.** The two cells, their envelopes, their floor heights,
their doorways, the passage graph, the exit cell and threshold, the spawn cell,
the palette, the wear, the other surfaces, the lamps and the base map.

**What the operator should notice.** Return to `c02`. The ceiling is now worn.
Does the operator doubt which room had the clean ceiling? Does the operator
think `c02` and `c11` are the same room? Does the second visit to `c02` feel
like a loop?

### 7.3 Command and route

Current command:

```bash
godot4 --path godot_walk --rendering-driver vulkan --resolution 1280x720 \
  res://scenes/generative_map_walkthrough.tscn -- \
  --map=res://room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json \
  --rooms=res://room_catalog/shape_rooms/gmap-2060-gmap-0.14.0/index.json
```

Route:

1. Spawn at `c00`. Walk to `c02`. Look at the ceiling, the lamps and the size.
2. Return to `c00`.
3. Walk `c00 -> c01 -> c03 -> dp00 -> c06 -> c11`. Look at the same details.
4. Return to `c06`, then walk back to `c02`.

A0 stops at step 4. A1 needs the prototype flag `--loopiness=A1` after the
operator approves it. The current build has no such flag. Without the flag the
follower edits on its own cadence, not at the A1 trigger.

## 8. Variant B: findable door re-roll

### 8.1 What the mechanism does

The door re-roll changes the passage graph behind the player. It does not change
the door, the cells or the cell layers. The player crosses a door. The door
latches behind the player. The player opens the door. The side behind the door
is the same rooms with a different passage set.

The mechanism is implemented. The rule is the proposal rule. This experiment
does not change the rule. It only makes the door findable and records the walk.

### 8.2 Trigger

The trigger is the crossing of a usable door. The trigger record is a
`player_opened_door` record. The crossing is not a timer.

The latch happens in `maze_door_runtime.gd:80-143`. The open happens in
`maze_door_runtime.gd:192-216`. The re-roll commits when the door opens. The
player must press `E` near the latched door.

### 8.3 What changes

On the working fixture `gmap-279-gmap-0.13.0`, the readable case is
`c06 -> c11`.

| Item | Before | After |
|---|---|---|
| Threshold | `c11:e0`, a ramp door | The same door, frame and leaf |
| Target | `c00`, `c01`, `c04`, `c05`, `c06` | The same cells |
| Passages | `c00-c01`, `c00-c04`, `c04-c05`, `c04-c06` | `c00-c01`, `c00-c04`, `c04-c06`, `c05-c06` |
| Doorways | `c04-c05` open | `c04-c05` closed; `c05-c06` opened |
| Edit distance | 0 | 2 |
| Retained fraction | 1.0 | 0.75 |

The exact candidate is in `godot_walk/fixtures/maze_rewire_v1.json`, case
`seed279_c06_c11`. The event's `rewire` block is the authority.

On `gmap-2060-gmap-0.14.0` there is no change. Section 4.3 gives the measured
reason. The runtime logs a rejected `door_reroll` event and does not latch.

### 8.4 How it is logged

At the latch, one accepted `door_lock` record. At the open, one accepted
`door_reroll` record with the `rewire` block:

- `stream = door-reroll:gmap-0.13.0`
- `draw.purpose = rewire-1:choose`
- `rewire.passages_before`, `rewire.passages_after`,
  `rewire.pinned_passages`
- `rewire.doorways`
- `rewire.edit_distance`, `rewire.retained_fraction`
- `rewire.shape_before`, `rewire.shape_after`
- `rewire.candidate_count`, `rewire.shortlist_size`,
  `rewire.chosen_rank`
- `validation.checks` with R0 to R11 and F0 to F2
- `visibility`

On `gmap-2060-gmap-0.14.0` the record is:

```jsonc
{"record_kind": "mutation", "event_type": "door_reroll",
 "target": {"threshold_id": "c01|c03", "from_cell": "c01", "to_cell": "c03"},
 "validation": {"outcome": "rejected", "reason": "no_candidate_in_tier",
                "checks": ["no_candidate_in_tier"]}}
```

The rejected record does not change state. The door does not latch.

### 8.5 What stays pinned

The current cell, the `B` side, the door frame and leaf, every cell id and
envelope, every per-cell layer, the library modules, the landmark, the exit
cell and threshold, the spawn cell, the vertical passages, the footprint and
the base map.

### 8.6 Findability

The current build has no findability aid. The operator cannot see which door
will re-roll. The door plan knows the door-level eligible crossings. The
enumerator knows which of them are usable. The two lists are different:

| Map | Door-level eligible | Usable re-roll |
|---|---|---|
| `gmap-2060-gmap-0.14.0` | 1 (`c01 -> c03`) | 0 |
| `gmap-279-gmap-0.13.0` | 3 | 2 (`c06 -> c11`, `c11 -> c02`) |

The smallest findability prototype is:

1. At load, print `MAZE_DOORS` plan statistics and the list of usable crossings.
2. Put one small, unlit marker on the usable door. The marker is an experiment
   object. It is not a map layer.
3. Turn the report and the marker off by default. They run only with
   `--loopiness=B`.

The prototype must not change the eligibility rule. If the list is empty, the
report says so. It must not pick a door that the enumerator rejected.

### 8.7 What the operator should notice

The door is the same. The route behind it is not. The rooms are recognisable.
The operator should record:

- whether the change was noticed at the door or only on the route;
- whether the route felt like a loop;
- whether the place felt recognisable or random;
- whether the player doubted the memory of the route.

### 8.8 Command and route

The 2060 command is the reference command. It will not re-roll:

```bash
godot4 --path godot_walk --rendering-driver vulkan --resolution 1280x720 \
  res://scenes/generative_map_walkthrough.tscn -- \
  --map=res://room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json \
  --rooms=res://room_catalog/shape_rooms/gmap-2060-gmap-0.14.0/index.json
```

Route on 2060: `c00 -> c01 -> c03`. The door `c01|c03` is door-level eligible.
The enumerator rejects the target. The log shows `no_candidate_in_tier`.

The working command is the existing 0.13.0 fixture:

```bash
godot4 --path godot_walk --rendering-driver vulkan --resolution 1280x720 \
  res://scenes/generative_map_walkthrough.tscn -- \
  --map=res://room_catalog/generative_maps/gmap-279-gmap-0.13.0.json \
  --rooms=res://room_catalog/shape_rooms/gmap-279-gmap-0.13.0/index.json
```

Route on 279:

1. Spawn at `c00`. Walk `c00 -> c04 -> c06`.
2. Cross the ramp door into `c11`. The door latches behind the player.
3. Turn around. Stand near the latched door. Press `E`.
4. The `c06` side of the door is now rewired. Walk back and compare.

The 279 walk is not a generator downgrade. It is the existing fixture for the
`door-reroll:gmap-0.13.0` mechanism. The 2060 command stays the reference for
the experiment map. If the operator forbids a 0.13.0 walk, variant B waits for a
0.14.0 map with a usable crossing.

## 9. Variant C: landmark moved behind the player

### 9.1 The problem with the literal landmark

The map landmark is a room shape:

- `gmap_landmark.py` draws a regular polygon and its ports.
- `shape_room_landmark.py` builds the polygon outline and the interior raster.
- `shape_room_spec.py:494-559` writes the landmark room spec.
- `gmap_landmark_rules.py` enforces one landmark per map and its facet ports.

A literal "move the landmark" therefore means one of two things:

1. Move the landmark room to another cell. This needs a destination cell with a
   compatible polygon envelope and compatible ports. A compatible cell is rare:
   14 of the 15 landmarked maps have no second cell with the same envelope. One
   old `gmap-0.7.0` map has one candidate, and its ports are not checked. The
   rule also allows at most one landmark cell.
2. Move the landmark inside its own cell. This moves the room walls and ports.
   It is a room rebuild, not a small detail.

Both are structural. Neither is the "small enough to doubt memory" change in the
operator's hypothesis. `gmap-2060-gmap-0.14.0` also has no landmark at all.

So this note separates two methods.

### 9.2 C-literal

C-literal moves the real map landmark. It is the direct test of the operator's
question. It is the expensive method.

**Trigger.** The player has seen the landmark and left it:

```text
saw(landmark_cell) and left(landmark_cell)
```

The trigger is the next `room_entered` that satisfies the predicate. No timer.

**What changes.** The landmark record and the room. The source cell returns to
its generated shape. The destination cell becomes the landmark room. If the
destination is the same cell, the landmark room shifts by a small offset. The
route and the exit must stay valid.

**How it is logged.** One `follower_edit` with
`change.class = "landmark_move"`, `change.layer_version =
"landmark:gmap-0.7.0+experiment-c"`, `before` and `after` holding the cell id,
the class and the transform. The event stores the exception id. It stores
`validation.checks` with `exception_active`, `scope_single_landmark`,
`scope_single_event`, `saw_landmark`, `left_landmark`, `target_hidden`,
`exit_reachable` and `pinned_route`.

**What stays pinned.** Everything except the one landmark record and its room.
The base map, the cell ids, the envelopes of the other cells, the passages, the
exit, the spawn, the modules and every per-cell layer stay pinned.

**Feasibility.** C-literal cannot run on `gmap-2060-gmap-0.14.0`. The map has no
landmark. C-literal on `gmap-2-gmap-0.13.0` has the landmark at `c02` and no
compatible destination cell. So C-literal is a rebuild test, not a small-detail
test.

### 9.3 C-proxy

C-proxy moves a runtime landmark object. It is the small-detail test. It is the
recommended first C method.

**What the object is.** One distinctive object. The recommendation is one
unlit column mesh, 2.0 m tall, with a simple collider. It stands at a fixed
point in room `c00`. It is not the map landmark. It is not a library module. It
is one experiment object.

**Trigger.** The player has seen the object in `c00` and has left `c00`:

```text
saw(c00) and left(c00) and object_visible_from(player_cell) == false
```

The trigger is the next `room_entered`. No timer.

**What changes.** The object moves from `c00` to `c04`. `c04` is a large ground
room on the route. The player has not seen `c04` at the moment of the move, so
the object is not seen to move. The source room `c00` is unchanged except that
the object is gone. The destination room `c04` is unchanged except that the
object is there.

**How it is logged.** One `follower_edit` with
`change.class = "landmark_move"`, `change.layer_version =
"landmark-proxy-0.1.0-experiment"`, `before = {"cell_id": "c00", "object":
"proxy-1", "transform": [...]}` and `after = {"cell_id": "c04", "object":
"proxy-1", "transform": [...]}`. The target is `c00`. The event stores the
exception id and the `saw` and `left` checks.

**What stays pinned.** The map, every cell, every passage, every doorway, the
exit, the spawn, the modules and every per-cell layer. Only the proxy transform
changes.

**Feasibility.** The proxy needs one runtime object and a small collision
handle. The proposal lists `prop_moved` as future work (M13). This proxy is the
smallest use of that idea. It needs no map, catalog or generator change.

### 9.4 The reversible operator exception

The default rule stays: the landmark is excluded from edits. The exception is
for one run and one object.

**Name.** `operator_landmark_move_experiment_298`.

**Grant.** The operator grants the exception by starting the walk with the
experiment flag. The flag names the landmark (or the proxy) and the destination.
The event records the exception id and the issue number.

**Scope.**

- One landmark or one proxy object.
- One move.
- One destination cell.
- Only after `saw` and `left`.
- Only while the source and the destination are hidden.
- Only on a map where the experiment flag is active.

**Limits.**

- No map write. The base map bytes and hash stay the same.
- No exit, spawn or passage edit.
- No other follower edit in the same run.
- No door re-roll in the same run.
- No library module edit.
- The landmark class and the object identity stay the same.
- `exit_reachable` and `pinned_route` must pass before and after the move.
- A failed check writes a rejected event and changes no geometry.

**Reversal.**

The event is the only state. To reverse the move:

1. Remove the event from the run log, or load the save from before the event.
2. Replay the log. For C-literal, the source room is rebuilt from the base map
   and the destination override is removed. For C-proxy, the proxy returns to
   its base transform.

The exception ends at the end of the run. The system never writes the exception
into a map, a policy, a default or a committed file. A new run starts with the
default rule: landmarks are excluded.

### 9.5 What the operator should notice

- The room is the same. The landmark is not.
- Does the operator doubt the memory of the room, or think that the maze
  changed?
- Does the absence of the landmark create loopiness, or does the moved
  landmark create it?
- Does the object act as a landmark at all? A proxy can fail this test. Record
  that result.

### 9.6 Command and route

The 2060 command is the reference command. C cannot run on this map today
because the map has no landmark and the proxy does not exist:

```bash
godot4 --path godot_walk --rendering-driver vulkan --resolution 1280x720 \
  res://scenes/generative_map_walkthrough.tscn -- \
  --map=res://room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json \
  --rooms=res://room_catalog/shape_rooms/gmap-2060-gmap-0.14.0/index.json
```

The C-literal command on the nearest landmarked map is:

```bash
godot4 --path godot_walk --rendering-driver vulkan --resolution 1280x720 \
  res://scenes/generative_map_walkthrough.tscn -- \
  --map=res://room_catalog/generative_maps/gmap-2-gmap-0.13.0.json \
  --rooms=res://room_catalog/shape_rooms/gmap-2-gmap-0.13.0/index.json
```

C-literal route on `gmap-2-gmap-0.13.0`:

1. Spawn at `c00`. Walk `c00 -> c01 -> c02`.
2. Look at the dodecagon landmark room.
3. Leave `c02` for `c03` or `c04`.
4. The move fires after `c02` is hidden. Return to `c02` and compare.

C-proxy route on 2060:

1. Spawn at `c00`. Look at the proxy column.
2. Walk `c00 -> c01 -> c03`.
3. The move fires when the trigger predicate holds and `c00` and `c04` are
   hidden.
4. Walk to `c04`. The proxy is there. Return to `c00`. The proxy is gone.

The prototype flag for C is not in the current build. The operator approves the
method and the flag before the walk.

## 10. Versioning

1. This note is version `loopiness-experiment-0.1.0`.
2. The experiment stream names are `loopiness-a:near-repeat`,
   `loopiness-b:findable-reroll` and `loopiness-c:landmark-move`.
3. The stream names are not map layer versions. They do not change
   `gmap-0.14.0`, `schema_version`, the catalog version, the library index, the
   snapshot or any frozen hash.
4. The event schema stays `schema_version: 1`. No new event type is needed.
   Variant C uses the existing `follower_edit` event with a new `change.class`
   value. `change.class` is a pattern, not an enum
   (`maze_mutation.py:63, 585-601`).
5. A later change that adds `dwell_ms` or `exception_id` to the event envelope
   is a schema change for #223. It is not part of this experiment.
6. No generator version is selected, downgraded or regenerated for this
   experiment. The 279 walk is the existing fixture for the 0.13.0 re-roll
   mechanism. It is not a downgrade of the 2060 map.
7. The committed map, the shape rooms, the catalog, the snapshot, the index and
   the frozen files stay unchanged after every walk.

## 11. Quality check

The note is ready for review when all of these hold.

1. The operator read `docs/MAZE_DYNAMICS_PROPOSAL.md` section 2, 4.3, 5.2, 5.3
   and 5.4 before this note.
2. The per-variant trigger uses a visited cell and a hidden check. No trigger
   uses a timer.
3. The per-variant log record uses the existing event envelope. No new event
   type is requested.
4. The per-variant pin list names every item in the proposal pin tables that
   the variant could touch.
5. The B section says that `gmap-2060-gmap-0.14.0` has no usable re-roll and
   gives the measured reason.
6. The C section says that `gmap-2060-gmap-0.14.0` has no landmark and gives
   the measured reason.
7. The C exception is one run, one object and one move. The reversal rule is
   explicit.
8. The commands use the committed map and the committed room index. The paths
   exist.
9. `python3 godot_walk/scripts/generative_map.py validate
   godot_walk/room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json` returns
   `{"valid": true}` within 180 s.
10. `timeout 900 python3 -m pytest -q godot_walk/scripts` passes.
11. `git status --short` shows only `docs/LOOPINESS_WALK_EXPERIMENT.md`.
12. The issue stays open for operator approval. No push is made.

## 12. Phases

| Phase | Work | Done when |
|---|---|---|
| 0 | Operator review of this note. | The operator approves A, B and C, or records the changes. |
| 1 | Smallest prototype: one experiment driver and one `--loopiness=` flag. | The flag can turn the follower off, force one A1 or C target, print the usable B crossings and write one JSONL log. The flag off is the current behavior. |
| 2 | A0 walk. | The log has the two `room_entered` records. The operator records the detail that told the rooms apart. |
| 3 | A1 walk. | The log has one `follower_edit` with the surface change. The operator records the return visit. |
| 4 | B walk on the approved map. | The log has one `door_lock` and one `door_reroll`. The operator records the reveal. |
| 5 | C decision and walk. | The operator chooses C-literal, C-proxy or defer. The exception is recorded in the event. |
| 6 | Evidence and verdict. | The evidence folder holds the logs and the operator verdict. No production code changes. |

Phase 1 is one prototype. It does not include a generator change, a map change,
a catalog change or a new asset. The C proxy needs one small mesh. The operator
approves that mesh before phase 5.

## 13. Open questions

1. Is the accidental `c02` / `c11` pair a good enough near-repeat? Or does the
   operator want a map with the same module twice? That needs generator work.
2. Is a forced target acceptable for A1 and C? Or must the target be drawn from
   a keyed rank?
3. Must the follower be fully off for A0 and B? Or is a logged follower edit
   acceptable noise?
4. For B, is a 0.13.0 fixture walk allowed? Or must B wait for a 0.14.0 map
   with a usable crossing?
5. For C, is a proxy object acceptable? Or is only the real landmark a valid
   test?
6. Does "saw it" mean the player entered the room, or is a view from the
   doorway enough? The visibility predicate uses a graph walk. The experiment
   needs one rule.
7. Is dwell useful? What counts as enough dwell? The value is operator-side.
8. Does the C exception survive a save and restore? This note says no. The
   exception ends with the run.
9. Where does the walk log live: the run save, a separate JSONL file, or both?
   This note says both for B and a separate JSONL for A and C.
10. What is the acceptance test: one operator walk, two walks, or a recorded
    comparison? The note assumes one walk per variant and one operator verdict.

## Appendix A: Exact commands

Common form:

```bash
godot4 --path godot_walk --rendering-driver vulkan --resolution 1280x720 \
  res://scenes/generative_map_walkthrough.tscn -- \
  --map=res://room_catalog/generative_maps/<map>.json \
  --rooms=res://room_catalog/shape_rooms/<map-id>/index.json
```

| Variant | Map | Room index |
|---|---|---|
| A0, A1, B reference, C reference | `gmap-2060-gmap-0.14.0` | `shape_rooms/gmap-2060-gmap-0.14.0/index.json` |
| B working fixture | `gmap-279-gmap-0.13.0` | `shape_rooms/gmap-279-gmap-0.13.0/index.json` |
| C-literal nearest landmark | `gmap-2-gmap-0.13.0` | `shape_rooms/gmap-2-gmap-0.13.0/index.json` |

The note does not add flags to the current build. The flags in sections 7 and 9
belong to the prototype in phase 1.

## Appendix B: Code points

| Topic | Path and line |
|---|---|
| Event kinds and types | `godot_walk/scripts/maze_mutation.py:66-96` |
| Keyed draw | `maze_mutation.py:323-348` |
| Forced event rule | `docs/MAZE_DYNAMICS_PROPOSAL.md` section 3.3 |
| Fold and state hash | `maze_mutation.py:764-820` |
| Replay CLI | `maze_mutation.py:1213-1248` |
| Follower classes | `maze_follower.py:47`, `maze_follower_runtime.gd:19` |
| Follower target rule | `maze_follower.py:623-664` |
| Landmark exclusion | `maze_follower.py:646`, `maze_follower_runtime.gd:166` |
| Landmark exclusion at the assembly | `generative_map_assembly.gd:423, 437, 474` |
| Visibility | `maze_visibility.gd:17-50`, `maze_follower.py:157-201` |
| Door latch | `maze_door_runtime.gd:80-143` |
| Door open and commit | `maze_door_runtime.gd:192-216` |
| Re-roll streams | `maze_reroll.py:54-56`, `maze_reroll.gd:16-17` |
| Re-roll enumeration | `maze_reroll.py:688-1192` |
| Runtime prepare and commit | `maze_rewire_runtime.gd:71-149` |
| Run save | `maze_run_save.gd:20-60`, `maze_run_save.py` |
| Door-only run save | `generative_map_assembly.gd:252-255` |
| Drivers always added | `generative_map_assembly.gd:137-161` |
| Reset key only | `generative_map_assembly.gd:1002-1004` |
| Landmark draw | `gmap_landmark.py:14-60` |
| Landmark room spec | `shape_room_landmark.py:53-95`, `shape_room_spec.py:494-559` |
| Landmark contract | `gmap_landmark_rules.py:139-` |
| Proposal landmark row | `docs/MAZE_DYNAMICS_PROPOSAL.md:107` |
| Proposal landmark pin | `docs/MAZE_DYNAMICS_PROPOSAL.md:567` |
| Proposal landmark menu | `docs/MAZE_DYNAMICS_PROPOSAL.md:1522-1528` |

## Appendix C: Measured counts

### C.1 The 2060 map

| Item | Value |
|---|---|
| Cells | 19 |
| Walkable cells | 16 |
| Ground cells | 9 |
| Threshold cells | 4 |
| Figure cells | 3 |
| Void cells | 3 |
| Modules | 2 |
| Landmarks | 0 |
| Edges | 20 (17 `direct`, 3 `closed_visible`) |
| Door-level eligible crossings | 1 |
| Usable re-rolls | 0 |
| Exit cell | `c10` |
| Spawn cell | `c00` |

### C.2 The 279 fixture

| Item | Value |
|---|---|
| Cells | 17 (14 non-void, 3 void) |
| Door-level eligible crossings | 3 |
| Usable re-rolls | 2 |
| `c06 -> c11` target | 5 cells |
| `c06 -> c11` shortlist | 2 |
| `c06 -> c11` edit range | 1 to 2 |
| `c11 -> c02` target | 6 cells |
| `c11 -> c02` shortlist | 2 |
| `c11 -> c02` edit range | 1 |

### C.3 Landmark presence

| Item | Value |
|---|---|
| Committed maps scanned | 70 |
| Maps with a placed landmark | 15 |
| Landmarked maps with a second cell of the same envelope | 1 (an old `gmap-0.7.0` map; ports not checked) |
| 0.14.0 maps scanned | 2 |
| 0.14.0 maps with a placed landmark | 0 |
| Landmarks per map | At most 1 |

### C.4 The near-repeat pair

| Item | `c02` | `c11` |
|---|---|---|
| Primitive | `dead_end` | `dead_end` |
| Primitive class | `box` | `box` |
| Palette | `backrooms_yellow` | `backrooms_yellow` |
| Wear | 1 | 1 |
| Floor | worn | worn |
| Ceiling | clean | worn |
| Wall | clean | clean |
| Trim | worn | worn |
| Light tier | normal | dim |
| Lamps | 12 | 10 |
| Dead lamps | 2 | 8 |
| Flicker lamps | 1 | 0 |
| Ceiling height | 4.2 m | 4.5 m |
