# Issue 284 — propose integrations for the new socket variants (blocked)

Date: 2026-11-22
Issue: #284 (child of #265, step 4 of its plan)
Status: **BLOCKED — the propose-integrations stage rejects every admitted room
and every committed generative map. No proposal record was written. Operator
decision required.**

## Scope followed

- Only the existing runner stage was used:
  `python3 godot_walk/scripts/source_ingestion_runner.py propose-integrations …`.
- `decide-integration` was **not** run.
- No proposal was written by hand.
- `catalog.json`, every map, every module and every frozen record were left
  unchanged. `layout_eligible` stays `false` for every module;
  `registration_accepted` and `scale_calibrated` stay `false` in the catalog.
- No map was generated.
- No model call was made.
- No push.

## Current facts used by the stage

| Item | Value |
|---|---|
| Live catalog | `godot_psx_room_kit` `0.11.0` |
| Current library index | `godot_walk/room_catalog/library_index/godot_psx_room_kit-0.11.0.json` |
| Current index SHA-256 | `e03edc67a97ae01b9383cb6ebb3f5043caa75387d0e342c43d8f504dc26c9da6` |
| Current snapshot | `godot_walk/room_catalog/catalog_snapshots/godot_psx_room_kit-0.11.0.json` |
| Current snapshot SHA-256 | `e4b0d7319d56c0eefc80ce01a5c7289de413480f9b24cbe91f19acdf01ca9f4a` |
| Catalog flags | `registration_accepted: false`, `scale_calibrated: false` |

The catalog records the #282 pair as tested
(`chevron_v2_north__large_room_hall_end_v1`). Every module is still
`layout_eligible: false`.

## Candidate maps selected, and why

All 68 committed structural maps in `godot_walk/room_catalog/generative_maps/`
(the non-`.fill.json` files) were inspected read-only. Three map families
(`gmap-11`, `gmap-39`, `gmap-69`) contain all six 16 x 16 cells — the largest
walkable cells in the whole committed set — and those cells have the port
topology the variants were designed for:

| Candidate map | Cell | Cell envelope | Required ports | Why it was the intended candidate |
|---|---|---|---|---|
| `gmap-11-gmap-0.9.0.json` | `c03` | 16 x 16 (x -16..0, z -3..13) | 2 opposite east/west `level_doorway_2m_v1` | Largest through cell (16 x 16): matches the two-socket through variants (#275, #277). |
| `gmap-39-gmap-0.9.0.json` | `c05` | 16 x 16 (x -8..8, z 6..22) | 3 `level_doorway_2m_v1` ports (north, south, west) | Largest T-junction cell (16 x 16): matches the #278 T variant. |
| `gmap-69-gmap-0.9.0.json` | `c03` | 16 x 16 (x -4..12, z -16..0) | 4 `level_doorway_2m_v1` ports (all sides) | Largest four-port cell (16 x 16): matches the #279 cross variant. |

`gmap-11-gmap-0.9.0.json` was used in every exact command below. The other two
would fail at the same precondition (see Blocker 1), before their cells are
read.

### The intended cells are still too small

The module footprints in the derived drafts are:

| Room | Footprint bounding box | Draft bound to index |
|---|---|---|
| #275 `chevron-corridor-v2-north-south-socket` | 12.0 x 20.0 m | 0.7.0 |
| #277 `nested-light-corridor-v2-north-south-socket` | 10.0 x 24.0 m | 0.8.0 |
| #278 `chevron-corridor-v2-north-south-socket` | 16.0 x 20.0 m | 0.9.0 |
| #279 `chevron-cross-corridor-v2-north-south-socket` | 16.0 x 20.0 m | 0.10.0 |
| #172 `slot-canyon-courtyard-v1` | 15.0 x 18.0 m | 0.6.0 |
| #174 `snow-garden-courtyard-v2` | 20.0 x 16.0 m | 0.6.0 |

The largest cell anywhere in the committed maps is 16 x 16 m
(`gmap-11`/`gmap-39`/`gmap-69`). The mechanical fit only tries yaw 0/90/180/270
and 1 m lattice translations (`integration_fit.py`), so no cell can contain any
of these six footprints. Even a refreshed, current-index map of the existing
shapes would therefore return `keep_standalone` for all six.

## Blocker 1 — every derived draft is stale for the current library index

`propose-integrations` requires the room's `module_poetics_v1.json` draft to be
bound to the current library index (`verified_draft`,
`integration_preconditions.py:161`). The drafts were derived when their room
was admitted, against indices 0.6.0–0.10.0. Re-deriving against 0.11.0 is
refused because the draft path already exists with different content.

Exact command and output, representative of all six rooms:

```
$ python3 godot_walk/scripts/source_ingestion_runner.py propose-integrations \
    video-102caf53423018b7 --room-id chevron-corridor-v2-north-south-socket \
    --map godot_walk/room_catalog/generative_maps/gmap-11-gmap-0.9.0.json
Traceback (most recent call last):
  File "/mnt/sharedOs/backrooms-workspace/godot_walk/scripts/source_ingestion_runner.py", line 1276, in <module>
    raise SystemExit(main())
                     ^^^^^^
  File "/mnt/sharedOs/backrooms-workspace/godot_walk/scripts/source_ingestion_runner.py", line 1267, in main
    sequences = propose_integrations(args.source_id, args.room_id, args.maps)
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/mnt/sharedOs/backrooms-workspace/godot_walk/scripts/source_ingestion_runner.py", line 1063, in propose_integrations
    payloads = integration.plan_propose(source_id, room_id, maps, events, root)
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/mnt/sharedOs/backrooms-workspace/godot_walk/scripts/module_integration_stages.py", line 154, in plan_propose
    draft, draft_rel, _ = verified_draft(events, entry, index_sha, root)
                          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/mnt/sharedOs/backrooms-workspace/godot_walk/scripts/integration_preconditions.py", line 161, in verified_draft
    raise WorkflowGateError("Derived draft is stale for the current library index")
source_ingestion_policy.WorkflowGateError: Derived draft is stale for the current library index
exit=1
```

The same exact failure (exit 1, same final line) was produced for all six rooms:

| Source | Room | Result |
|---|---|---|
| `video-102caf53423018b7` | `chevron-corridor-v2-north-south-socket` | `Derived draft is stale for the current library index` |
| `video-d857abe7a94da9d1` | `nested-light-corridor-v2-north-south-socket` | `Derived draft is stale for the current library index` |
| `video-2671b32f256a4ee7` | `chevron-corridor-v2-north-south-socket` | `Derived draft is stale for the current library index` |
| `video-61b91dbeb9026dc7` | `chevron-cross-corridor-v2-north-south-socket` | `Derived draft is stale for the current library index` |
| `video-22909eb734e4d8e2` | `slot-canyon-courtyard-v1` | `Derived draft is stale for the current library index` |
| `video-d92fc1fa764aa3a2` | `snow-garden-courtyard-v2` | `Derived draft is stale for the current library index` |

Refreshing the draft through the existing runner is refused:

```
$ python3 godot_walk/scripts/source_ingestion_runner.py derive-module-metadata \
    video-102caf53423018b7 --room-id chevron-corridor-v2-north-south-socket
deterministic_json.DeterministicWriteError: Refusing to overwrite
/mnt/sharedOs/backrooms-workspace/godot_walk/source_library/sources/video-102caf53423018b7/rooms/chevron-corridor-v2-north-south-socket/module_poetics_v1.json:
existing content differs from derived content
exit=1
```

No supported stage refreshes a logged draft. Deleting or rewriting a draft,
or writing a v2 draft by hand, would be a worker-side decision that the issue
does not authorise.

## Blocker 2 — every committed map is stale for the current library index

Even with a current draft, `load_map` (`module_integration_stages.py:120-122`)
rejects maps whose `library_index.sha256` differs from the current index.
All 68 committed structural maps were generated against
`godot_psx_room_kit-0.5.0.json`; none was regenerated after catalog 0.6.0–0.11.0.

Read-only check against the current index:

```
$ cd godot_walk/scripts && python3 - <<'PY'
import sys; sys.path.insert(0, '.')
from pathlib import Path
from integration_preconditions import current_index
from module_integration_stages import load_map
from source_ingestion_policy import WorkflowGateError
root = Path('../..').resolve()
index_path, index, sha = current_index(root)
print('current index:', index_path.name, sha)
try:
    load_map(Path('godot_walk/room_catalog/generative_maps/gmap-11-gmap-0.9.0.json'),
             index_path, index, root)
except WorkflowGateError as error:
    print('load_map error:', error)
PY
current index: godot_psx_room_kit-0.11.0.json e03edc67a97ae01b9383cb6ebb3f5043caa75387d0e342c43d8f504dc26c9da6
load_map error: godot_walk/room_catalog/generative_maps/gmap-11-gmap-0.9.0.json was made against a different library index (stale hash)
```

The map's `catalog_snapshot.sha256` check that follows would fail for the same
reason (0.5.0 snapshot vs 0.11.0 snapshot).

## Blocker 3 — the new sockets are untested in the drafts that exist

For #277, #278 and #279 the catalog records `tested_connectors: []`, so the
current library index has no connector pair for them. The #275 variant's north
socket became tested in the catalog under #282, but its logged draft still lists
north and south as untested because the draft predates #282:

```
$ cd godot_walk/scripts && python3 - <<'PY'
import sys; sys.path.insert(0, '.')
from pathlib import Path
from module_poetics import tested_socket_map
from integration_preconditions import current_index
_, index, _ = current_index(Path('../..').resolve())
for module in index['modules']:
    if module['source_id'] and 'v2-north' in (module['room_dir'] or ''):
        print(module['module_id'], tested_socket_map(module, index['connector_pairs']))
PY
video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1 {'north': [{'pair_id': 'chevron_v2_north__large_room_hall_end_v1', 'placement_scope': 'pair'}]}
video_2671b32f256a4ee7_chevron_corridor_v2_north_south_socket_v1 {}
video_61b91dbeb9026dc7_chevron_cross_corridor_v2_north_south_socket_v1 {}
video_d857abe7a94da9d1_nested_light_corridor_v2_north_south_socket_v1 {}
video_ccf9722164a0bdc8_debris_window_rock_north_socket_v1 {'north': [{'pair_id': 'issue168_industrial_hall_south__debris_rock_north_v1', 'placement_scope': 'exact_pair_only'}]}
```

In each logged draft the `tested_sockets` list is empty. `module_geometry`
(`integration_records.py`) builds socket geometry only from
`ports.tested_sockets`; untested sockets are not available to the fit. The
drafts still carry east/west `port_slots` (the closed walls), so a mechanical
fit could only ever join ports to those slots as adapter work — not to the
authored north/south openings. That would describe an opening on a closed wall
and is not a valid basis for a proposal.

## Runner-reported outcomes

None. The stage raised before the first map was loaded, so it reported no
`propose`, `adapter_required` or `no_fit`/`keep_standalone` outcome, and no
`work_required`, `assumptions` or `unknowns`. No
`integration_proposal_recorded` event was appended and no
`integration_proposals/` folder was created for any room in this issue.

## Rooms that stay standalone (#172, #174)

| Room | Module | Why it stays standalone |
|---|---|---|
| #172 `slot-canyon-courtyard-v1` | `video_22909eb734e4d8e2_slot_canyon_courtyard_v1` | Open-world stand-in. Operator comment 646 (2026-11-17) admitted it as a standalone module with no sockets; it stays standalone until the open-world contract (#267) lands. `layout_eligible` is `false`. |
| #174 `snow-garden-courtyard-v2` | `video_d92fc1fa764aa3a2_snow_garden_courtyard_v2` | Open-world stand-in with the same operator decision and the same open-world blocker (#267). `layout_eligible` is `false`. |

Both were run through the stage for completeness and both stopped at the same
stale-draft precondition. Neither has sockets, so neither can produce a
socket-connected proposal even after the draft/map blockers are resolved; they
were only ever in scope for the standalone outcome.

The base (non-variant) corridor rooms #173, #175, #176 and #177 are also
`layout_eligible: false` with no sockets. Their socket variants are the four
rooms listed above.

## What was not done

- No `decide-integration`; no accept/reject/keep_standalone choice.
- No `layout_eligible` flip, no catalog edit, no snapshot edit, no index edit.
- No map edit and no map generation.
- No `registration_accepted` or `scale_calibrated` change.
- No accepted module metadata (`module_poetics_v2.json`) written.
- No socket pair was declared tested beyond what catalog 0.11.0 already records.

## Operator decision needed

The stage cannot be run under catalog 0.11.0 without a supported way to obtain
artifacts that cite the current index. The possible directions are operator
choices, not worker choices:

1. Authorise fresh module-metadata derivation for the six rooms under 0.11.0
   (for example a new draft path or a v2 draft), and fresh generative maps
   bound to 0.11.0 with cells large enough for these footprints (which overlaps
   #285).
2. Or direct that this stage stays blocked until #285 generates a 0.11.0 map,
   then revisit the stale-draft rule separately.
3. Or authorise a different integration scope for the new rooms (for example
   smaller footprints or a new room variant).

## Verification run in this attempt

| Command | Result |
|---|---|
| `python3 godot_walk/scripts/register_video_sources.py validate` | `{"valid": true, "registered_count": 13}` |
| `python3 -m pytest -q godot_walk/scripts` | `1606 passed, 5 skipped, 94 subtests passed in 302.58s` (exit 0) |
| All six `propose-integrations` invocations | exit 1, `WorkflowGateError: Derived draft is stale for the current library index` |
| Read-only `load_map` check against the current index | `… was made against a different library index (stale hash)` |
| `git status --short` before this report | clean (no stage wrote anything) |

Long commands were run under explicit `timeout` values (120 s for each runner
call, 580 s for pytest); none hung.

## Files changed

Added: `godot_walk/evidence/2026-11-19-issue-284-integration-proposals/REPORT.md`.
No other file was modified.
