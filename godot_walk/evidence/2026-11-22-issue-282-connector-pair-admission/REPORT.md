# Issue 282 — catalog: record the chevron-v2 north / large-room hall_end pair as tested

Date: 2026-11-22
Issue: #282 (child of #265). Operator approval: issue comment 697 (2026-11-22).
Evidence: `godot_walk/evidence/2026-11-19-issue-281-connector-pair/REPORT.md` (#281).
Status: **catalog 0.11.0 written; pair recorded as tested; no eligibility, map or integration change.**

## Operator authorisation and scope

Comment 697 approves recording the #175-variant north socket to
`godot_source_textured_large_room_v1` `hall_end` pair as tested
(`operator_status: approved`), exactly as the "What a catalog change would be"
section of the #281 report describes, and requires the recorded limitations to
be cited. It keeps `layout_eligible` false for every module,
`registration_accepted` and `scale_calibrated` false, and leaves eligibility
flips to a separate later decision (#285).

## What changed

Only `godot_walk/room_catalog/catalog.json` changed, plus the two new
version-bound artifacts. The change is one new catalog version after the
latest (0.10.0 → **0.11.0**); no existing entry, snapshot or index was edited.

1. `catalog_version`: `"0.10.0"` → `"0.11.0"`.
2. One appended `tested_connector_pairs` record
   `chevron_v2_north__large_room_hall_end_v1`
   (`mechanical_status: tested_pair`, `operator_status: approved`,
   `compatibility_type: level_doorway_2m_v1`,
   `from = [chevron v2 module, "north"]`,
   `to = ["godot_source_textured_large_room_v1", "hall_end"]`,
   A origin `(23.06, 0, 0)`, A yaw 90, B origin `(0, 0, 0)`).
   Evidence cites the #281 `REPORT.md`, `connector_pair_contract.json`,
   `mechanics/traversal.json` and `captures/capture_manifest.json`, plus this
   folder's `REPORT.md` and `catalog_pair_admission_decision.json`.
3. The two participating sockets only:
   - `video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1`
     socket `north`: `test_status` `untested` → `tested`;
     `tested_connectors` `[]` → `["chevron_v2_north__large_room_hall_end_v1"]`.
   - `godot_source_textured_large_room_v1` socket `hall_end`:
     `test_status` added as `tested` (the socket had no status field);
     `tested_connectors` added as
     `["chevron_v2_north__large_room_hall_end_v1"]`.
   The chevron `south` socket stays `test_status: untested` and is not listed.
4. New immutable snapshot
   `godot_walk/room_catalog/catalog_snapshots/godot_psx_room_kit-0.11.0.json`
   is an exact byte copy of the new catalog.
   SHA-256 `e4b0d7319d56c0eefc80ce01a5c7289de413480f9b24cbe91f19acdf01ca9f4a`.
5. New immutable library index
   `godot_walk/room_catalog/library_index/godot_psx_room_kit-0.11.0.json`,
   built with the existing stage
   `python3 godot_walk/scripts/library_index.py build --snapshot <0.11.0 snapshot>`
   → `module_count: 21`, `pair_count: 3`, `status: created`.
   SHA-256 `e03edc67a97ae01b9383cb6ebb3f5043caa75387d0e342c43d8f504dc26c9da6`.
6. New decision record `catalog_pair_admission_decision.json` in this folder,
   binding the approval comment, the pair, the placement, the recorded
   limitations, the snapshot and index hashes, and the four #281 evidence
   artifacts by path and SHA-256.

No room registration was needed: both modules were already registered under
their existing source manifests, and a connector pair is not a room. The new
index is what `integration_preconditions.current_index()` resolves for catalog
0.11.0, so the existing registration path needs no new record for this change.
No ledger event was written, because no decision artifact under a source room
folder was created or changed.

### Recorded limitations (required by comment 697)

The pair record and the decision record both cite:

- appearance, lighting, scale and audio are not shown by the mechanical pair
  test, and the operator has not judged them for this pair;
- the independently authored jamb thicknesses overlap by about **0.06 m**
  inside the doorway frame, and no shared jamb geometry was authored;
- source-video connectivity is not established (the connection is an authored
  game connection);
- traversal is proven for one straight path along `z = 0` only;
- `scale_calibrated`, `registration_accepted` and `layout_eligible` stay false.

## What deliberately did not change

- `layout_eligible`: unchanged. The chevron variant keeps `false`; the
  large-room module keeps its absent field (no new eligibility claim is added).
  No module became layout eligible.
- `registration_accepted` and `scale_calibrated`: `false` at the catalog
  top level, in the decision record and in the pair record.
- No existing catalog entry, no existing snapshot, no existing library index
  and no hash-pinned file was edited. `git diff --name-only` for the tracked
  tree lists only `godot_walk/room_catalog/catalog.json`; every other change is
  a new file.
- The chevron `south` socket, the large-room `observed_openings` entry, the
  module profiles, poetics drafts, metadata snapshots, source manifests and
  ledger events are untouched.
- No map was generated and no integration decision was made.

### Note on descriptive socket text

Comment 697 asks to flip only the two sockets' `test_status` and
`tested_connectors` lists. The chevron `north` socket's `closure_behavior`
string and the chevron module's `integration_scope` string still reproduce the
0.7.0 declaration wording ("untested", "UNTESTED"). They were deliberately left
byte-identical under that instruction; the appended pair record and the
socket `test_status`/`tested_connectors` fields are authoritative for tested
status, and a later catalog version may reword the descriptive text.

## Verification

All commands run from `/mnt/sharedOs/backrooms-workspace` (repo root).

| Command | Result |
|---|---|
| `godot4 --headless --path godot_walk --script res://evidence/2026-11-19-issue-281-connector-pair/test_connector_pair.gd -- --report=/tmp/opencode/issue282_traversal_recheck.json` | exit 0, `ISSUE281_CONNECTOR_PAIR_TESTS_PASSED` (same 16 result lines as #281; the `--report` override is required because the test refuses to overwrite the committed `mechanics/traversal.json`) |
| `python3 godot_walk/scripts/register_video_sources.py validate` | `{"valid": true, "registered_count": 13}` |
| `python3 godot_walk/scripts/template_validate.py` | `{"valid": true, "source_manifests": 46, "module_profiles": 22, "generative_maps": 68, "errors": []}` |
| `python3 godot_walk/scripts/library_index.py build --snapshot godot_walk/room_catalog/catalog_snapshots/godot_psx_room_kit-0.11.0.json` | `{"index": "…/godot_psx_room_kit-0.11.0.json", "module_count": 21, "pair_count": 3, "status": "created"}` |
| `python3 -m pytest -q godot_walk/scripts` | `1606 passed, 5 skipped, 94 subtests passed in 291.78s (0:04:51)`, exit 0 |

The live `catalog.json` still passes
`issue149_layout_core.load_catalog_snapshot()` (scene presence, socket sizes,
unique ids, and existence of every dependency, provenance, visual asset and
pair-evidence path), and `integration_preconditions.current_index()` resolves
the new 0.11.0 index.

## Files added

- `godot_walk/room_catalog/catalog_snapshots/godot_psx_room_kit-0.11.0.json`
- `godot_walk/room_catalog/library_index/godot_psx_room_kit-0.11.0.json`
- `godot_walk/evidence/2026-11-22-issue-282-connector-pair-admission/catalog_pair_admission_decision.json`
- `godot_walk/evidence/2026-11-22-issue-282-connector-pair-admission/REPORT.md`

Modified: `godot_walk/room_catalog/catalog.json` (new version only).
