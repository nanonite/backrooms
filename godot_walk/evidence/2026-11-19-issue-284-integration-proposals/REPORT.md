# Issue 284 — propose integrations for the new socket variants

Date of latest attempt: 2026-11-23 (restart after #294)
Issue: #284 (child of #265, step 4 of its plan)
Status: **OUTCOME RECORDED — `keep_standalone` (no fit) for #277.** #294 fixed
the v1-only map loader, so the stage now loads
`gmap-2027-gmap-0.14.0.json` and records one proposal. The outcome is
`keep_standalone` with `fit_result.footprint_fits: false`, because the accepted
#277 metadata is `poetics.form_role: "figure"` and this map has no `figure`
cells. `decide-integration` was not run. Everything below the first section is
kept as history.

## 2026-11-23 restart after #294 — outcome recorded

### Scope followed

- Ran only the existing runner stage (`propose-integrations`) for the #277
  variant (`video-d857abe7a94da9d1` /
  `nested-light-corridor-v2-north-south-socket`) against
  `godot_walk/room_catalog/generative_maps/gmap-2027-gmap-0.14.0.json`.
- Inspected every committed structural map read-only for acceptance by the
  stage; exactly one map is accepted (see "Maps the runner accepts" below).
- No `decide-integration`, no `accept-module-metadata`, no
  `refresh-module-metadata`.
- No hand-written proposal. No `catalog.json`, map, module-metadata or frozen
  record was edited. No `layout_eligible` flip. No map was generated, copied or
  converted. `registration_accepted` and `scale_calibrated` stay `false`.
- No model call. No push.

### Command and exact output

```
$ python3 godot_walk/scripts/source_ingestion_runner.py propose-integrations \
    video-d857abe7a94da9d1 \
    --room-id nested-light-corridor-v2-north-south-socket \
    --map godot_walk/room_catalog/generative_maps/gmap-2027-gmap-0.14.0.json
{"appended_sequences": [21]}
exit=0
```

The stage wrote one proposal file and appended one
`integration_proposal_recorded` event:

| Artifact | Path / SHA-256 |
|---|---|
| Proposal | `godot_walk/source_library/sources/video-d857abe7a94da9d1/rooms/nested-light-corridor-v2-north-south-socket/integration_proposals/gmap-2027-gmap-0.14.0/be0653f0d0350fad.json` (`c98614e7ec7704ffb26933f89a9d3a1a01e1e4a4f7cea99c1e9d4bef22d6262e`) |
| Event | `video-d857abe7a94da9d1/events.jsonl`, sequence 21, `integration_proposal_recorded` |
| Map | `godot_walk/room_catalog/generative_maps/gmap-2027-gmap-0.14.0.json` (`24f9300787e941f5565c0a5360e1af2838472c4755a3123ea9caacc53a426f37`) |

Repeating the identical command is a no-op, because the map SHA and module are
already recorded:

```
$ python3 godot_walk/scripts/source_ingestion_runner.py propose-integrations \
    video-d857abe7a94da9d1 \
    --room-id nested-light-corridor-v2-north-south-socket \
    --map godot_walk/room_catalog/generative_maps/gmap-2027-gmap-0.14.0.json
{"appended_sequences": []}
exit=0
```

The ledger stayed at sequence 21; no duplicate proposal was written.

### Recorded outcome — `keep_standalone` (no fit)

The proposal schema's outcome enum is `propose` / `keep_standalone` /
`abstain`. The stage's no-fit outcome is `keep_standalone` with
`fit_result.footprint_fits: false`; `adapter_required` is `null`, so this is
neither a `propose` nor an adapter outcome.

| Field | Value |
|---|---|
| `outcome` | `keep_standalone` (no fit) |
| `fit_result.footprint_fits` | `false` |
| `fit_result.ports_covered` | `null` |
| `fit_result.notes` | `mechanical fit score, not a visual judgement` |
| `cell_id` / `placement` | `null` / `null` |
| `sockets_used` / `targets` | `[]` / `[]` |
| `adapter_required` | `null` |
| `confidence` | `0.0` |
| `rationale` | `Of 0 walkable cells, none admits this module: the footprint fits no cell envelope at any tested rotation or translation.` |

`work_required`, `assumptions` and `unknowns` as recorded:

```json
{
  "work_required": {
    "clearance": ["None proposed."],
    "collision": ["None proposed."],
    "junction": ["None proposed."]
  },
  "assumptions": [
    "No video connectivity inferred",
    "Map coordinates are unregistered and unscaled (registration_accepted=false, scale_calibrated=false)"
  ],
  "unknowns": [
    "Whether a different map, a new module version or an adapter would fit is not assessed."
  ]
}
```

### Why the result is "0 walkable cells"

The accepted #277 record (`module_poetics_v2.0.11.0.json`) carries the parent
room's values, including `poetics.form_role: "figure"`. `plan_propose` sets
`figure_only = True` for an accepted `figure` module, and `_records_for_map`
then keeps only cells whose `role` is `figure`.

`gmap-2027-gmap-0.14.0.json` has 16 cells: 13 `ground`, 2 `threshold` and 1
`void`. It contains **no `figure` cell**, so the stage passed an empty cell
list to `top_fits` and correctly produced the no-fit record above. The room's
footprint is 10.0 × 24.0 m (`shape.area_m2 240.0`).

Observed but **not** a runner outcome and not acted on: cell `c08` has a 10.0 ×
24.0 m envelope, exactly the room's footprint, so a `ground`-role version of
this room might fit that cell at zero slack. No such run was made, and
`form_role` was not changed: that is a metadata/operator decision, not a
worker-side workaround. The stage was used exactly as written.

### Maps the runner accepts

Read-only classification of the 69 committed structural maps (the
non-`.fill.json` files):

| Maps | Schema version | Library-index SHA-256 (prefix) | Loadable by the stage? |
|---|---|---|---|
| 63 | 1 | `147b1cb9daaa` (0.5.0) | No — stale library index |
| 5 | 2 | `147b1cb9daaa` (0.5.0) | No — stale library index |
| 1 | 2 | `e03edc67a97a` (0.11.0) | **Yes** — `gmap-2027-gmap-0.14.0.json` |
| **1** | | | **accepted** |

`gmap-2027-gmap-0.14.0.fill.json` also cites the 0.11.0 index, but it is a
`schema_version 1` map-fill artifact listing per-cell module candidates; it has
no cell envelopes or required ports and is not a structural map, so it is not a
candidate for this stage. No other committed map is bound to catalog 0.11.0,
and map generation is out of scope here.

### Rooms reported outside this stage

| Issue | Room | Status in this attempt |
|---|---|---|
| #172 | `slot-canyon-courtyard-v1` (`video-22909eb734e4d8e2`) | **Standalone.** Operator comment 646 admitted it as an open-world stand-in with no sockets; blocked on the open-world contract (#267). Accepted 0.11.0 metadata exists, with no sockets to integrate. |
| #174 | `snow-garden-courtyard-v2` (`video-d92fc1fa764aa3a2`) | **Standalone.** Same operator decision and the same #267 blocker. Accepted 0.11.0 metadata exists, with no sockets. |
| #275 | `chevron-corridor-v2-north-south-socket` (`video-102caf53423018b7`) | **Metadata not accepted.** Only `module_poetics_v1.json` and `module_poetics_v1.0.11.0.json` exist; there is no accepted v2 record. Operator walk-review 2026-11-23 labelled it `needs-work` (`low_signal`). |
| #278 | `chevron-corridor-v2-north-south-socket` (`video-2671b32f256a4ee7`) | **Metadata not accepted.** Only the v1 drafts exist; no accepted v2 record. Labelled `needs-work`. |
| #279 | `chevron-cross-corridor-v2-north-south-socket` (`video-61b91dbeb9026dc7`) | **Metadata not accepted.** Only the v1 drafts exist; no accepted v2 record. Labelled `needs-work`. |
| #277 | `nested-light-corridor-v2-north-south-socket` (`video-d857abe7a94da9d1`) | **Metadata accepted**; stage ran and recorded `keep_standalone` as above. |

The three unaccepted variants were not run through the stage, per operator
scope; their preconditions (`verified_draft` / `_accepted_draft`) do not admit
them.

### What was not done

- No `decide-integration`; no accept/reject/keep_standalone choice.
- No `accept-module-metadata` and no `refresh-module-metadata`.
- No `layout_eligible` flip, no catalog edit, no snapshot edit, no index edit.
- No map edit, no map generation, no map conversion and no hand-written
  proposal.
- No `registration_accepted` or `scale_calibrated` change.
- No socket pair declared tested; `ports.tested_sockets` is still `[]` with
  `north`/`south` as `untested_sockets`.

### Verification run in this attempt

| Command | Result |
|---|---|
| `python3 godot_walk/scripts/library_upgrade.py postcheck` (before) | exit 1; 42 failures, all `stale for the current library index and not pinned`; seals 1687 checked / 0 problems; pins 0; groups `current 11, for_older_index 136, frozen 71, pinned 0, superseded 8, unbound 71` |
| `propose-integrations` against `gmap-2027-gmap-0.14.0.json` | exit 0, `{"appended_sequences": [21]}` |
| `propose-integrations` repeat (idempotence) | exit 0, `{"appended_sequences": []}` |
| `generative_map.py validate` on `gmap-2027-gmap-0.14.0.json` | `"valid": true`, `"errors": []` |
| `python3 godot_walk/scripts/register_video_sources.py validate` | `{"valid": true, "registered_count": 13}` (exit 0) |
| `python3 -m pytest -q godot_walk/scripts` | `1651 passed, 5 skipped, 94 subtests passed in 305.79s` (exit 0) |
| `python3 godot_walk/scripts/library_upgrade.py postcheck` (after) | exit 1; 42 failures, the **same 42 paths** and the same reason as before; seals 1689 checked / 0 problems; pins 0; groups `current 12, for_older_index 136, frozen 71, pinned 0, superseded 8, unbound 71` |

The 42 postcheck failures are pre-existing stale records (the expected exit 1);
this attempt added none. The `current` group grew by exactly one entry, the new
proposal `…/integration_proposals/gmap-2027-gmap-0.14.0/be0653f0d0350fad.json`.

Long commands ran under explicit external timeouts (900 s for pytest, 180 s for
each postcheck); none hung. The runner and validator invocations returned in a
few seconds.

### Files changed

Added: the proposal
`…/integration_proposals/gmap-2027-gmap-0.14.0/be0653f0d0350fad.json`.
Modified: `godot_walk/source_library/sources/video-d857abe7a94da9d1/events.jsonl`
(sequence 21) and this report. No other file changed.

---

## 2026-11-23 restart before #294 — blocked at the map loader (history)

- Ran only the existing runner stage:
  `python3 godot_walk/scripts/source_ingestion_runner.py propose-integrations …`.
- Scoped the stage to the #277 variant
  (`video-d857abe7a94da9d1` / `nested-light-corridor-v2-north-south-socket`)
  against `gmap-2027-gmap-0.14.0.json`.
- Checked every committed structural map for acceptance by the stage; the
  accepted set is empty (see below).
- `decide-integration` was **not** run. `accept-module-metadata` was **not**
  run. `refresh-module-metadata` was **not** run.
- No proposal was written by hand. No proposal folder or event was created.
- `catalog.json`, every map, every module and every frozen record were left
  unchanged. `layout_eligible` was not flipped;
  `registration_accepted` and `scale_calibrated` stay `false`.
- No map was generated, no map was edited and no map was copied or converted.
- No model call. No push.

## Preconditions that pass for #277

The failure occurs inside the map loop, after all room preconditions have
passed. The ledger for `video-d857abe7a94da9d1` records:

| Sequence | Event | Artifact | Library index |
|---|---|---|---|
| 19 | `module_metadata_derived` | `…/module_poetics_v1.0.11.0.json` | `godot_psx_room_kit-0.11.0.json` |
| 20 | `module_metadata_accepted` | `…/module_poetics_v2.0.11.0.json` (`sha256 e46fe9525905a60b9af616c418aa97a337ca8868ddc24903017d9730b4ca941f`) | 0.11.0 |

`require_admission`, `verified_draft`, `_accepted_draft` and `module_geometry`
therefore all returned before `load_map` was reached.

## Exact blocker — the map loader is version-1-schema only

Command:

```
$ python3 godot_walk/scripts/source_ingestion_runner.py propose-integrations \
    video-d857abe7a94da9d1 --room-id nested-light-corridor-v2-north-south-socket \
    --map godot_walk/room_catalog/generative_maps/gmap-2027-gmap-0.14.0.json
```

Output (exit 1):

```
Traceback (most recent call last):
  File "/mnt/sharedOs/backrooms-workspace/godot_walk/scripts/source_ingestion_runner.py", line 1300, in <module>
    raise SystemExit(main())
  File "/mnt/sharedOs/backrooms-workspace/godot_walk/scripts/source_ingestion_runner.py", line 1291, in main
    sequences = propose_integrations(args.source_id, args.room_id, args.maps)
  File "/mnt/sharedOs/backrooms-workspace/godot_walk/scripts/source_ingestion_runner.py", line 1077, in propose_integrations
    payloads = integration.plan_propose(source_id, room_id, maps, events, root)
  File "/mnt/sharedOs/backrooms-workspace/godot_walk/scripts/module_integration_stages.py", line 178, in plan_propose
    record_map, map_rel, map_sha = load_map(map_path, index_path, index, root)
  File "/mnt/sharedOs/backrooms-workspace/godot_walk/scripts/module_integration_stages.py", line 133, in load_map
    raise WorkflowGateError(f"{relative} fails generative_map.schema.json: {problems[0]}")
source_ingestion_policy.WorkflowGateError: godot_walk/room_catalog/generative_maps/gmap-2027-gmap-0.14.0.json fails generative_map.schema.json: 1 was expected
exit=1
```

Why: `module_integration_stages.py` hard-codes

```
MAP_SCHEMA = "godot_walk/room_catalog/generative_map.schema.json"
```

and that schema pins `schema_version` to `const: 1`. The committed 0.11.0 map
declares `"schema_version": 2`. It validates cleanly against
`generative_map_v2.schema.json` (0 errors), and the project's own validator,
which dispatches on the version (`gmap_validate.py:555`), reports it valid:

```
$ python3 godot_walk/scripts/generative_map.py validate \
    godot_walk/room_catalog/generative_maps/gmap-2027-gmap-0.14.0.json
{"errors": [], "map": "gmap-2027-gmap-0.14.0.json", …, "valid": true}
```

The map is therefore not malformed; the propose-integrations loader simply has
no version-2 branch.

## Maps the runner accepts

Every committed structural map (the non-`.fill.json` files) was inspected
read-only and classified by `schema_version` and library-index SHA-256:

| Maps | Schema version | Library-index SHA-256 (prefix) | Loadable by the current stage? |
|---|---|---|---|
| 63 | 1 | `147b1cb9daaa` (0.5.0) | No — stale library index |
| 5 | 2 | `147b1cb9daaa` (0.5.0) | No — stale library index (and v2 schema) |
| 1 | 2 | `e03edc67a97a` (0.11.0) | No — fails the v1 schema check |
| **0** | | | **yes** |

`gmap-2027-gmap-0.14.0.json` is the only map bound to the current index. A
representative older map fails at the index check (after the v1 schema check
passes), confirming there is no alternative current-index map:

```
$ python3 godot_walk/scripts/source_ingestion_runner.py propose-integrations \
    video-d857abe7a94da9d1 --room-id nested-light-corridor-v2-north-south-socket \
    --map godot_walk/room_catalog/generative_maps/gmap-11-gmap-0.9.0.json
…
source_ingestion_policy.WorkflowGateError: godot_walk/room_catalog/generative_maps/gmap-11-gmap-0.9.0.json was made against a different library index (stale hash)
exit=1
```

## Runner-reported outcomes

None. The stage raised inside `load_map` before `top_fits` ran, so it reported
no `propose`, `adapter_required` or `no_fit`/`keep_standalone` outcome, and no
`work_required`, `assumptions` or `unknowns`. No
`integration_proposal_recorded` event was appended (the ledger still ends at
sequence 20) and no `integration_proposals/` folder was created.

Observed but **not** a runner outcome: the accepted #277 record
(`module_poetics_v2.0.11.0.json`) still has `ports.tested_sockets: []`, with
`north` and `south` listed as `untested_sockets`, and only the closed east/west
`edge-1`/`edge-3` port slots. Passing the loader is therefore necessary but may
not be sufficient for a socket-connected `propose`; the stage's fit would decide
that, and it did not run.

## Rooms reported outside this stage

| Issue | Room | Status in this attempt |
|---|---|---|
| #172 | `slot-canyon-courtyard-v1` (`video-22909eb734e4d8e2`) | **Standalone.** Operator comment 646 admitted it as an open-world stand-in with no sockets; blocked on the open-world contract (#267). Accepted metadata exists at 0.11.0 (`module_poetics_v2.0.11.0.json`) but it has no sockets to integrate. |
| #174 | `snow-garden-courtyard-v2` (`video-d92fc1fa764aa3a2`) | **Standalone.** Same operator decision and the same open-world blocker (#267). Accepted metadata exists at 0.11.0; no sockets. |
| #275 | `chevron-corridor-v2-north-south-socket` (`video-102caf53423018b7`) | **Metadata not accepted.** Only `module_poetics_v1.json` and the derived `module_poetics_v1.0.11.0.json` exist; there is no `module_poetics_v2.0.11.0.json`. Operator walk-review 2026-11-23 labelled it `needs-work` (`low_signal`). |
| #278 | `chevron-corridor-v2-north-south-socket` (`video-2671b32f256a4ee7`) | **Metadata not accepted.** Only the v1 drafts exist; no accepted v2 record. Labelled `needs-work`. |
| #279 | `chevron-cross-corridor-v2-north-south-socket` (`video-61b91dbeb9026dc7`) | **Metadata not accepted.** Only the v1 drafts exist; no accepted v2 record. Labelled `needs-work`. |
| #277 | `nested-light-corridor-v2-north-south-socket` (`video-d857abe7a94da9d1`) | **Metadata accepted** (`module_poetics_v2.0.11.0.json`); stage blocked by the map loader as above. |

The three unaccepted variants were not run through the stage, per the operator
scope; doing so would stop at `verified_draft`/`_accepted_draft` or fit only
closed port slots.

## What was not done

- No `decide-integration`; no accept/reject/keep_standalone choice.
- No `accept-module-metadata` and no `refresh-module-metadata`.
- No `layout_eligible` flip, no catalog edit, no snapshot edit, no index edit.
- No map edit, no map generation, no map conversion and no proposal written by
  hand.
- No `registration_accepted` or `scale_calibrated` change.
- No socket pair declared tested beyond what catalog 0.11.0 already records.

## Blocker and operator decision needed

`propose-integrations` cannot load the only current-index map because
`load_map` validates against the version-1 schema unconditionally. Possible
directions (operator choices, not worker choices):

1. Authorise a follow-up code change that makes `load_map` dispatch on
   `schema_version`, exactly as `gmap_validate.py` and `template_validate.py`
   already do, with tests for a v2 map (this issue's scope says stop rather than
   improvise a stage fix).
2. Or commit a version-1-schema map bound to catalog 0.11.0 (map generation,
   which this issue prohibits).
3. Or defer #284 until one of the above lands.

Once the loader accepts the map, the operator should also confirm whether an
outcome limited to the closed east/west port slots (because the accepted #277
record has no tested north/south socket) is acceptable, or whether the north/
south connector pair must be tested first.

## Verification run in this attempt

| Command | Result |
|---|---|
| `python3 godot_walk/scripts/library_upgrade.py postcheck` (before) | exit 1; 42 failures, all `stale for the current library index and not pinned`; seals 1687 checked / 0 problems; pins 0; groups `current 11, for_older_index 136, frozen 71, pinned 0, superseded 8, unbound 71` |
| `python3 godot_walk/scripts/library_upgrade.py postcheck` (after) | exit 1; 42 failures, same reason; see the after table below |
| `python3 -m pytest -q godot_walk/scripts` | `1649 passed, 5 skipped, 94 subtests passed in 287.18s` (exit 0) |
| `python3 godot_walk/scripts/register_video_sources.py validate` | `{"valid": true, "registered_count": 13}` (exit 0) |
| `propose-integrations` against `gmap-2027-gmap-0.14.0.json` | exit 1, `… fails generative_map.schema.json: 1 was expected` |
| `propose-integrations` against `gmap-11-gmap-0.9.0.json` | exit 1, `… was made against a different library index (stale hash)` |
| `generative_map.py validate` on `gmap-2027-gmap-0.14.0.json` | `"valid": true`, `"errors": []` |
| `git status --short` before this report | clean (no stage wrote anything) |

Postcheck before and after this attempt:

| Field | Before | After |
|---|---|---|
| Exit code | 1 | 1 |
| Failures | 42 | 42 |
| Failure reason | `stale for the current library index and not pinned` | same |
| Seals checked / problems | 1687 / 0 | 1687 / 0 |
| Pins | 0 | 0 |
| `current` | 11 | 11 |
| `for_older_index` | 136 | 136 |
| `frozen` | 71 | 71 |
| `pinned` | 0 | 0 |
| `superseded` | 8 | 8 |
| `unbound` | 71 | 71 |

No change; the only edited file is this report.

Long commands ran under explicit timeouts (180 s per runner call and per
postcheck, 590 s for pytest, 120 s for the map validator and the source
validator); none hung.

## Files changed

Modified: `godot_walk/evidence/2026-11-19-issue-284-integration-proposals/REPORT.md`.
No other file was modified.

---

# Historical record — 2026-11-22 escalation (kept as history)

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
