# Issue 301 — R starts a fresh run (full state reset)

Date: 2026-11-24
Issue: #301 (“R after a run has ended should start a fresh run, not only teleport
to spawn”)
Status: **implemented and tested; the issue stays open for the operator walk.**

Before this change, `KEY_R` in `godot_walk/scripts/generative_map_assembly.gd`
only called `_reset_player()`: position, yaw, velocity and head. The exit/run-end
state, the mutation overlay, the door re-roll state, the follower edits and the
loopiness experiment all survived. R now calls `restart_run()`.

## 1. What “fresh run” means here

R starts a **new run of the same map with the same seed and the same attempt**.
The seed and the attempt are not advanced; no new map is generated. The run state
returns to exactly what a second, untouched load of the same map produces:

| State | Reset to |
| --- | --- |
| Exit / run end (`maze_exit_runtime.gd`) | `ended = false`, empty run log, empty counters, end card hidden (`shown = false`, `show_count = 0`, no values) |
| Player pose | the existing `_reset_player()` hook: spawn position, spawn yaw, zero velocity, zero head pitch |
| Mutation overlay and event log | empty follower `cell_overrides` / `edit_events`, empty door `door_events`, empty cue events, empty `run_log` copies |
| Door re-roll state (`maze_rewire_runtime.gd`) | pending/blocked/accepted lists empty, `branch_epoch = 0`, `reroll_serial = 0`, passage state back to the committed map, derived rooms rebuilt from the base specs, room cache entries and hit/miss counters cleared |
| Door leaf state (`maze_door_runtime.gd`) | all leaves removed, every door `open`, door event log empty |
| Follower edits (`maze_follower_runtime.gd`) | every recorded edit replayed backwards through the existing assembly override setters (reverb, lamp state/flicker, wear, surface variant), then visits, overrides and the event log cleared |
| Cues (`maze_follower_cues.gd`, `maze_follower_audio.gd`) | pending cue dropped, cue log and audio play log cleared, clock zeroed, base map re-read |
| Loopiness experiment (`maze_loopiness_experiment.gd`) | its own change reverted (the append-only JSONL keeps its chain and records a `repair`), visits and trigger bookkeeping cleared, proxy back at `c00`, B markers re-placed |
| Runtime enables | restored to the values captured at load, so a loopiness mode that switched the follower or the doors off stays off |
| Run id | a new id is minted (`run-<map_id>-<unix>-<serial>`) and stamped on every run-log record; `MAZE_RUN restart run_id=… previous_run_id=…` is printed |

R **during** a run and R **after** the run ended both do this. The end card no
longer blocks the restart: it is hidden and the run continues on the same map.

The loopiness JSONL is append-only by design (#299), so its file is not
truncated. The experiment *state* is reset, the chain stays valid, and the
revert is written as a `repair` record. The run log is the per-run log that
carries the new `run_id`.

## 2. Why the scene is not reloaded

No single clean whole-run reset hook existed. The pieces that did exist are
reused (`_reset_player`, the re-roll driver’s `_reset_runtime`, the experiment’s
`revert_last_change`, the end card’s `hide_card`), and the missing per-runtime
hooks were added next to the state they own. The scene is therefore **not**
reloaded. A `reload_current_scene()` would re-read the same command-line
arguments, but it cannot be driven from a headless `SceneTree` script and it
would hide any reset that is incomplete behind a fresh node tree. Instead, the
headless test proves that the in-place reset result equals a second, untouched
load, field by field.

## 3. Code changes

| File | Change |
| --- | --- |
| `godot_walk/scripts/generative_map_assembly.gd` | `run_id` / `run_serial` / `run_baseline`; `install_runtimes()` (the old `_ready` driver block, callable from tests); `restart_run()`; `run_runtime()`, `capture_run_baseline()`; `MAZE_RUN` console line; `KEY_R` calls `restart_run()` |
| `godot_walk/scripts/maze_exit_runtime.gd` | `run_id` on every record, `reset_run()`, `begin_run()` |
| `godot_walk/scripts/maze_door_runtime.gd` | `reset_run()`: free leaves, open every door, clear the log |
| `godot_walk/scripts/maze_rewire_runtime.gd` | public `reset_run()`, door refresh from the committed map, room-cache reset, surface tagging on rebuilt rooms |
| `godot_walk/scripts/maze_follower_runtime.gd` | `reset_run()` and `_revert_edit()` |
| `godot_walk/scripts/maze_follower_cues.gd` | `reset_run()` |
| `godot_walk/scripts/maze_follower_audio.gd` | `reset_run()`: stop, clear the play log and clock |
| `godot_walk/scripts/maze_loopiness_experiment.gd` | `reset_for_new_run()` |
| `godot_walk/scripts/maze_room_cache.gd` | `reset()` clears entries and hit/miss counters |
| `godot_walk/scripts/maze_end_card.gd` | `reset()` |
| `godot_walk/scripts/test_issue301_restart.gd` | new headless test (five scenarios) |
| `godot_walk/evidence/2026-11-24-issue-301/` | this report and `runtime_issue301.json` |

Not changed: `scripts/player.gd`, `project.godot`, every committed map, every
shape room, `room_catalog/`, the library rooms, and the out-of-scope `KEY_R`
handlers in `issue149_generated_walkthrough.gd`, `issue165_transfer_room.gd` and
`issue168_two_room_walkthrough.gd`.

## 4. Operator walk (gmap-2060)

Run from the repository root:

```bash
godot4 --path godot_walk --rendering-driver vulkan --resolution 1280x720 \
  res://scenes/generative_map_walkthrough.tscn -- \
  --map=res://room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json \
  --rooms=res://room_catalog/shape_rooms/gmap-2060-gmap-0.14.0/index.json
```

What to do:

1. Walk around for a while (the follower edits a room after the fifth distinct
   room; the console shows `MAZE_RUN start run_id=…`).
2. **R during the run.** The player is back at spawn and the run restarts. The
   console prints `MAZE_RUN restart run_id=… previous_run_id=…` with a new id,
   the same `map=`, `seed=2060` and `attempt=0`. Walk the same route again: the
   follower’s earlier edits are gone (the first edit lands on the same cell with
   the same change), and no earlier door/cue events remain.
3. Walk to the exit cell and cross the threshold. The `RUN ENDED` card appears.
4. **R after the run ended.** The card disappears, the player is at spawn, and
   the console prints another `MAZE_RUN restart` line with a new run id. The run
   is playable again on the same map and seed.

Note on gmap-2060: its only eligible door crossing (`c01|c03`) currently has no
re-roll candidate that also passes the walking visibility gate, so the live door
effect on this map is a rejected `door_lock` record in the log. R clears that
record too. The accepted re-roll path (latch, re-roll, derived rooms) is covered
by the headless test on `gmap-32`, where `c00|c01` latches and the open accepts a
re-roll.

## 5. Headless test

```bash
timeout 400 godot4 --headless --path godot_walk \
  --script res://scripts/test_issue301_restart.gd \
  -- --out=res://evidence/2026-11-24-issue-301/runtime_issue301.json
```

Result:

```text
ISSUE301_RESTART: PASS mid_run=ok after_end=ok loopiness_a1=ok loopiness_c=ok door_reroll=ok map=unchanged
```

The test builds a **fresh** assembly and a **live** assembly from the same files,
mutates the live one, presses R through the real `_unhandled_key_input` handler,
and compares the full snapshot of the restarted live assembly with the untouched
fresh one. The compared snapshot covers the player pose, the exit run log/card,
the follower visits/overrides/edits, the door snapshot (plan, states, leaves,
events), the re-roll snapshot (epoch, revivals, pending/blocked/accepted, cache
stats), the cue state, every generated room (reverb, lamp states and seeds, wear,
surface variants) and the loopiness state. Run ids are expected to differ and
are excluded from the comparison; the test separately asserts that every new
log record carries the new id.

| Scenario | Mutation before R | Asserted |
| --- | --- | --- |
| `mid_run` | player pose, one real follower edit, one logged door crossing, a pending/blocked/accepted re-roll state | R during the run; state equals a fresh load; seed/attempt unchanged |
| `after_end` | same, then `force_end()` (card shown, run log written) | R after run end; card hidden, `ended = false`, state equals a fresh load |
| `loopiness_a1` | the #299 A1 route changes `c02`’s ceiling | the change is reverted, the log chain still validates, state equals a fresh A1 load |
| `loopiness_c` | the #299 C route moves the proxy to `c04` | proxy back at `c00`, state equals a fresh C load |
| `door_reroll` (gmap-32) | `c00|c01` latches, the open accepts a re-roll (`branch_epoch = 1`, three derived cells) | leaves removed, doors open, door log empty, derived rooms rebuilt, `branch_epoch = 0`, state equals a fresh gmap-32 load |

`runtime_issue301.json` is the machine receipt. The 2060 map hash is equal
before and after (`b5e1cd84…`), as is the gmap-32 hash (`087d2497…`).

## 6. Verification runs

All commands were run from the repository root with explicit timeouts.

| Check | Command (timeout) | Result |
| --- | --- | --- |
| Map validator, 2060 | `timeout 180 python3 godot_walk/scripts/generative_map.py validate godot_walk/room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json` | `"valid": true`, `"errors": []` (exit 0) |
| Map validator, 2027 | `timeout 180 python3 godot_walk/scripts/generative_map.py validate godot_walk/room_catalog/generative_maps/gmap-2027-gmap-0.14.0.json` | `"valid": true`, `"errors": []` (exit 0) |
| Python suite | `timeout 900 python3 -m pytest -q godot_walk/scripts` | `1653 passed, 5 skipped, 94 subtests passed in 282.72s` (exit 0) |
| Issue 301 restart | `timeout 400 godot4 --headless --path godot_walk --script res://scripts/test_issue301_restart.gd -- --out=res://evidence/2026-11-24-issue-301/runtime_issue301.json` | PASS, all five scenarios, both map hashes unchanged (run three times) |
| Issue 183, 2060 | `timeout 480 godot4 --headless --path godot_walk --script res://scripts/test_issue183_shape_rooms.gd -- --map=…2060… --rooms=…2060…` | PASS: 14 rooms, 34/34 edges, flood 16/16, `ramp_thresholds=1/1 ramp_step_cm=0.0` |
| Issue 183, 2027 | `timeout 480 godot4 --headless … --map=…2027… --rooms=…2027…` | PASS: 14 rooms, 32/32 edges, flood 15/15, `ramp_thresholds=1/1 ramp_step_cm=0.0` |
| Issue 299 loopiness | `timeout 300 godot4 --headless --path godot_walk --script res://scripts/test_issue299_loopiness.gd` | PASS a0/a1/b/c/flag_off, both map hashes unchanged |
| Issue 299 evidence | `git checkout -- godot_walk/evidence/2026-11-24-issue-299/` | run after the test; the four rewritten JSONL logs are back to the committed bytes (#300), `git status` for that directory is clean |

Supporting regressions touched by the same runtimes (all exit 0):

| Check | Map | Result |
| --- | --- | --- |
| Issue 232 follower edit | 2060 | `PASS`, including `live_edit=lamp_flicker@c02` |
| Issue 233 exit threshold | 32 | `PASS`, `run_end=1 card_shows=1 actions=0` |
| Issue 234 doors | 32 | `PASS`, `latched=1 opened=1 leaves=1` |
| Issue 235 re-roll enumerator | none | `PASS` |
| Issue 236 re-roll runtime | 279 | `PASS` |
| Issue 237 save/restore | 279 | `PASS` |
| Issue 238 follower surfaces | 2060 | `PASS`, `runtime_edits=3` |
| Issue 239 follower cues | 2060 | `PASS`, `cues=6` |
| Issue 247 door key | 32 | `PASS` (`c00|c01 from 4.77 m -> open`) |

Issues 232–247 were run on the maps their fixtures and runtime paths support
(`gmap-32`, `gmap-279`, `gmap-2060`); on 2060 issue 247 reports its expected
`SKIP no door latches on this map` because of the missing re-roll candidate noted
above.

## 7. Files changed

Modified scripts:

- `godot_walk/scripts/generative_map_assembly.gd`
- `godot_walk/scripts/maze_exit_runtime.gd`
- `godot_walk/scripts/maze_end_card.gd`
- `godot_walk/scripts/maze_door_runtime.gd`
- `godot_walk/scripts/maze_rewire_runtime.gd`
- `godot_walk/scripts/maze_follower_runtime.gd`
- `godot_walk/scripts/maze_follower_cues.gd`
- `godot_walk/scripts/maze_follower_audio.gd`
- `godot_walk/scripts/maze_loopiness_experiment.gd`
- `godot_walk/scripts/maze_room_cache.gd`

New:

- `godot_walk/scripts/test_issue301_restart.gd`
- `godot_walk/evidence/2026-11-24-issue-301/REPORT.md`
- `godot_walk/evidence/2026-11-24-issue-301/runtime_issue301.json`

No `git stash`, no commit, no push. The issue stays open for the operator walk.
