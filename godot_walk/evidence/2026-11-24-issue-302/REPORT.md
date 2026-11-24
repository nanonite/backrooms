# Issue 302 — propose integrations: chevron-corridor v2 vs gmap-2060

Date: 2026-11-24
Issue: #302 (prerequisite for #285)
Status: **OUTCOME RECORDED — `propose`, with adapter work required, to cell
`c02` of `gmap-2060-gmap-0.14.0`.** `decide-integration` was not run.

## Scope followed

- Ran only the existing runner stage `propose-integrations` for
  `video-102caf53423018b7` / `chevron-corridor-v2-north-south-socket` against
  `godot_walk/room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json`.
- Did not run `decide-integration`, `accept-module-metadata` or
  `refresh-module-metadata`.
- No catalog, map, shape-room, module-metadata or frozen file was edited. No
  `layout_eligible` flip, no hand-written proposal, no model call, no push. The
  Chainlink issue stays open.
- Only the stage's own writes exist: one proposal file and one
  `integration_proposal_recorded` event.

## Preconditions

| Item | Value |
|---|---|
| Accepted metadata | `module_poetics_v2.0.11.0.json`, sha256 `c7a7ebd085955b074711c38af98dd198f6df529721ba7bff9ca3f34b78bd54fe` |
| Metadata acceptance | event sequence 20, `module_metadata_accepted`, 2026-11-24T22:50:53Z (commit `5d080ba`) |
| Ledger before the stage | 20 events; last was the acceptance above |
| Module | `video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1`, version 1 |
| Shape | `box`, footprint 12.0 × 20.0 m (240 m²), ceiling 3.6 m, `rectilinear: true` |
| Poetics | `form_role: "ground"`, `rarity_tier: 1` |
| Ports | `north` tested (pair `chevron_v2_north__large_room_hall_end_v1`, `placement_scope: "pair"`); `south` untested; port slots `edge-1` / `edge-3` on the 20 m long edges |
| Map | schema_version 2, `map_id` `gmap-2060-gmap-0.14.0`, sha256 `b5e1cd84fb633f5efb8088f6a910d9cd8fecdc90cbbf65be3187c4dda5fcc2ec`, library index 0.11.0 (`e03edc67a97a…`), catalog snapshot 0.11.0 (`e4b0d7319d56…`) |
| Map contents | 19 cells: 9 `ground`, 4 `threshold`, 3 `figure`, 3 `void` |
| Map validation | `generative_map.py validate` → exit 0, `"valid": true`, `"errors": []` |

## Command and exact output

```
$ python3 godot_walk/scripts/source_ingestion_runner.py propose-integrations \
    video-102caf53423018b7 \
    --room-id chevron-corridor-v2-north-south-socket \
    --map godot_walk/room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json
{"appended_sequences": [21]}
exit=0
```

Repeating the identical command is a no-op, because the map SHA and module are
already recorded:

```
$ python3 godot_walk/scripts/source_ingestion_runner.py propose-integrations \
    video-102caf53423018b7 \
    --room-id chevron-corridor-v2-north-south-socket \
    --map godot_walk/room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json
{"appended_sequences": []}
exit=0
```

The ledger stayed at 21 events (21 lines); no duplicate proposal was written.

### Artifacts written by the stage

| Artifact | Path / SHA-256 |
|---|---|
| Proposal | `godot_walk/source_library/sources/video-102caf53423018b7/rooms/chevron-corridor-v2-north-south-socket/integration_proposals/gmap-2060-gmap-0.14.0/f24999b2e463f03c.json` (`7aaa3ab03c84cb3a61c634cad2dcfb2bbf97cd9e8b400a0f75615f7c97141e63`) |
| Event | `video-102caf53423018b7/events.jsonl`, sequence 21, `integration_proposal_recorded` |
| Map (unchanged) | `godot_walk/room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json` (`b5e1cd84…`), matches the event's `map_sha256` |

`events.jsonl` sha256 after the append:
`8de0f846e70504ee9443e8feda317358007abd18b7936000c4fb8e73b8c8a4ec`.

## Recorded outcome — `propose` (adapter required)

| Field | Value |
|---|---|
| `outcome` | `propose` |
| `cell_id` | `c02` (`ground`, envelope 20 × 16 m = 320 m², `ceiling_range_m [2.6, 4.8]`) |
| `placement` | `position_xz [28.0, -6.0]`, `yaw_deg 90` |
| `fit_result.footprint_fits` | `true` |
| `fit_result.ports_covered` | `false` |
| `adapter_required` | `edge-3` for required port `c02:p0`; "no source opening is implied" |
| `sockets_used` / `targets` | `[]` / `[]` |
| `confidence` | `0.475` |
| `rationale` | "At yaw 90 and translation (28.0, -6.0) the placed footprint lies inside the envelope of cell c02; 0 of 1 required ports match tested sockets and 1 need adapter work. Mechanical score 0.475 (envelope slack 80.0 m2 of 320.0 m2)." |

`work_required` as recorded:

```json
{
  "clearance": [
    "Verify clearance around the new opening at port slot edge-3 for port c02:p0."
  ],
  "collision": [
    "Author matching collision for the adapter opening at port slot edge-3."
  ],
  "junction": [
    "Test bidirectional traversal across the adapter at port c02:p0."
  ]
}
```

`assumptions`:

```json
[
  "No video connectivity inferred",
  "Map coordinates are unregistered and unscaled (registration_accepted=false, scale_calibrated=false)",
  "Adapter work requires a new module version, separate collision, bidirectional traversal tests and operator review"
]
```

`unknowns`:

```json
[
  "Light, scale and the connecting geometry beyond this module are not derived."
]
```

`evidence`:

```json
[
  "godot_walk/source_library/sources/video-102caf53423018b7/rooms/chevron-corridor-v2-north-south-socket/module_poetics_v2.0.11.0.json",
  "godot_walk/room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json",
  "godot_walk/room_catalog/catalog_snapshots/godot_psx_room_kit-0.11.0.json"
]
```

## Why `c02` is the only cell the stage can fit

The accepted metadata is `form_role: "ground"`, so `plan_propose` did **not**
restrict the scan to `figure` cells. All 16 non-void cells were tested at yaw
0/90/180/270 and every 1 m lattice translation.

Read-only replay of the stage's own `best_fit_for_cell` over those cells:

| Cell | Role | Required ports | Footprint fits | Fit produced |
|---|---|---|---|---|
| `c02` | ground | 1 (`c02:p0`) | yes | **yes** — yaw 90, translation (28, -6), adapter `edge-3` |
| `c03` | ground | 4 | yes | no |
| `c04` | ground | 3 | yes | no |
| `c09` | ground | 2 | yes | no |
| `c11` | ground | 1 (`c11:p0`) | yes | no |
| all others | ground/threshold/figure | 1–5 | no | no |

A cell only yields a proposal when **every** required port is covered by either
a tested socket (same compatibility type, equal outward normal, placed within
0.5 m) or a port slot whose placed edge contains the port. The room's only
tested socket is `north` at local (0, −10) with normal (0, −1), and it is
approved only in the exact pair `chevron_v2_north__large_room_hall_end_v1`
(`placement_scope: "pair"`). A read-only replay of the stage's coverage shows
`north` matches one required port in exactly one placement (`c04:p0` at yaw 0,
translation (9, 42)), but `c04` needs its other two ports covered as well, so
that placement is not a fit. No cell can cover all of its own ports.

The room's port slots are the two 20 m long edges (`edge-1` at x = +6, normal
+x; `edge-3` at x = −6, normal −x), and a cell yields a record only when one
placement covers its whole port set. Only `c02` meets that: its sole port
`c02:p0` sits at (21, 0) with normal (0, 1), and at yaw 90 the room occupies
x ∈ [18, 38], z ∈ [−12, 0] inside `c02`, where `edge-3` lands on the line
z = 0 with normal (0, 1), containing (21, 0). That is an **adapter** cover, not
a tested socket, which is why `ports_covered: false`.

`c03` and `c04` have ports on multiple edges (including short and diagonal
edges), `c09` has two ports, one on each long edge, and `c11`'s only port lies
on a 12 m short edge. The module's slots only follow its 20 m long edges, and
its single tested `north` socket can cover at most one port, so every placement
in those cells leaves at least one port uncovered and produces no record.

## What was not done

- No `decide-integration`; no accept/reject/keep_standalone choice.
- No `accept-module-metadata` and no `refresh-module-metadata`.
- No `layout_eligible` flip, no catalog edit, no snapshot edit, no index edit.
- No map edit, map generation or map conversion. The map SHA is unchanged.
- No socket pair declared tested; `ports.tested_sockets` still lists only
  `north`, and `south` stays untested.
- No `registration_accepted` or `scale_calibrated` change (both stay `false`).

## Verification run in this attempt

| Command | Result |
|---|---|
| `python3 godot_walk/scripts/library_upgrade.py postcheck` (before) | exit 1; **42** failures, all `stale for the current library index and not pinned`; seals 1738 checked / 0 problems; groups `current 16, for_older_index 136, frozen 71, pinned 0, superseded 8, unbound 72` |
| `propose-integrations` against `gmap-2060-gmap-0.14.0.json` | exit 0, `{"appended_sequences": [21]}` |
| `propose-integrations` repeat (idempotence) | exit 0, `{"appended_sequences": []}`; ledger still 21 events |
| `python3 godot_walk/scripts/generative_map.py validate …gmap-2060-gmap-0.14.0.json` | exit 0, `"valid": true`, `"errors": []` |
| `python3 godot_walk/scripts/register_video_sources.py validate` | exit 0, `{"valid": true, "registered_count": 13}` |
| `python3 -m pytest -q godot_walk/scripts` | exit 0, `1653 passed, 5 skipped, 94 subtests passed in 324.70s` |
| `python3 godot_walk/scripts/library_upgrade.py postcheck` (after) | exit 1; **42** failures — 0 new, 0 gone, the same paths and the same reason; seals 1740 checked / 0 problems; groups `current 17, for_older_index 136, frozen 71, pinned 0, superseded 8, unbound 72` |

The postcheck exit 1 is the known baseline of 42 stale records for the current
library index. The only movement is `current 16 → 17` and seals `1738 → 1740`,
which is this stage's new proposal and event; no stale record was added or
removed.

## State left for review

```
M  godot_walk/source_library/sources/video-102caf53423018b7/events.jsonl   (+1 event, seq 21)
?? godot_walk/source_library/sources/video-102caf53423018b7/rooms/chevron-corridor-v2-north-south-socket/integration_proposals/
?? godot_walk/evidence/2026-11-24-issue-302/REPORT.md
```

No other working-tree change.

## Notes for #285

- The mechanical stage offers `propose` for `c02` only, and that proposal
  depends on authored adapter geometry at the module's `edge-3` long-edge slot.
  Whether that adapter is worth building, or the room should be kept standalone
  or abstained, is the operator's `decide-integration` call and was not made
  here.
- `c02` gives 80 m² of slack (320 m² envelope vs 240 m² module) at yaw 90.
- The map's three `figure` cells (`c00`, `c10`, `c13`) do not fit this 12 × 20
  footprint, so the room cannot take a figure/landmark cell in this map.
- Its `north` socket is tested only for the exact pair with
  `godot_source_textured_large_room_v1` / `hall_end`; `south` remains untested,
  and `north` aligns with only one required port (`c04:p0`) in one placement,
  never with a cell's full port set.
