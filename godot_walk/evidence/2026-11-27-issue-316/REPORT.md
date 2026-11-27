# Issue #316: refresh library metadata for catalog 0.14.0

Date: 2026-11-27
Worker: chainlink task 316, attempt 1
Operator direction (2026-11-27): all versions should be updated. Carry forward
approved values only where justified and provenance permits. Do not invent
operator decisions. Do not alter frozen artifacts.
Plan of record: `docs/LIBRARY_INDEX_UPGRADE_PROCESS.md` sections 5, 6, 7 and 9,
and the #310/#311 precedent.

## 0. Result

The live catalog was already at `0.14.0` (#313). This task binds the metadata to
it through the sanctioned versioned refresh and acceptance workflow.

| Item | Count |
|---|---|
| Source drafts refreshed to `module_poetics_v1.0.14.0.json` | 15 |
| Kit drafts refreshed to `…-v1.0.14.0.json` | 6 |
| Accepted records carried forward to `…0.14.0.accepted` / `module_poetics_v2.0.14.0.json` | 19 |
| Old records now `superseded` (bytes unchanged) | 118 |
| Poetics values changed | 0 |
| Mechanical values changed | 1 (`ports.tested_sockets` on chevron v2) |
| Pins written | 0 |
| Frozen files edited | 0 |
| Committed maps edited or invalidated | 0 |

`library_upgrade.py postcheck` moved from exit `1` (118 stale, 0 seal problems)
to exit `0` (0 failures, 2292 seals checked, 0 seal problems). No pin was
needed: every prior record became `superseded` behind a current versioned
record.

Three modules have no accepted metadata and stay pending because no approved
poetics exist to carry forward. No value was invented. See section 6.

## 1. Inventory before the refresh

Current index: `godot_walk/room_catalog/library_index/godot_psx_room_kit-0.14.0.json`
(SHA-256 `1a7b73b0…e4257`). Snapshot:
`godot_walk/room_catalog/catalog_snapshots/godot_psx_room_kit-0.14.0.json`
(SHA-256 `9e0724d1…9d04`).

`POSTCHECK_BEFORE.json` recorded 118 stale artifacts across 19 modules:

| Class | Stale |
|---|---|
| Source accepted metadata | 37 |
| Source derived drafts | 45 |
| Kit accepted metadata | 18 |
| Kit derived drafts | 18 |

The 0.13.0 and 0.14.0 bumps (#313) added the wooden-verdure socket module and one
tested pair. No 0.12.0-bound metadata record had been refreshed since #310/#311,
so the refresh goes directly from `0.12.0` to `0.14.0`.

The one source draft already current before this task was the wooden-verdure
draft, which #313 derived after the `0.14.0` bump under the fixed
`module_poetics_v1.json` name.

## 2. Refresh (worker stage, plan section 5.4 step 3)

Commands:

```
python3 godot_walk/scripts/source_ingestion_runner.py refresh-module-metadata \
  <source_id> --room-id <room> --reason '<reason>'
python3 godot_walk/scripts/module_poetics.py refresh-kit \
  --index godot_walk/room_catalog/library_index/godot_psx_room_kit-0.14.0.json \
  --module-id <module_id> --reason '<reason>'
```

Fifteen source rooms and six kit modules were refreshed. Each stage wrote one
new versioned draft and appended one `module_metadata_derived` event. No old
draft was edited. A second run returns `{"appended_sequence": null}` and writes
nothing (checked on one source room and one kit module).

`content_changed` is empty for 20 of the 21 refreshed modules. The exception is
`video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1`, whose
`ports.tested_sockets` gains the `wooden_verdure_north__chevron_v2_north_v1`
pair admitted at `0.14.0`. The pair is catalog data approved in #313 comment
733; the change is explained by the catalog change and by no other field.

## 3. Acceptance carry-forward (plan section 5.4 step 4)

The operator direction for this task is explicit: "all versions should be
updated" and "carry forward previously accepted values only where valid and
provenance permits". The `0.12.0` accepted records were operator-accepted in
#310 (comment 724) after operator approval comment 720. This task therefore ran
the sanctioned `accept-module-metadata` and `accept-kit` stages for the 19
modules that have an approved `0.12.0` record.

Every poetics value is copied unchanged from the operator-accepted `0.12.0`
record: `form_role`, `rarity_tier`, `apollonian`, `dionysian`, `style_tags`,
`surface_salience`, `unique_details` and `poetics_status`. Each new ledger
record cites the superseded `0.12.0` accepted record in `supersedes_accepted`
with its path, SHA-256 and library index, and records the recomputed
`content_changed`.

`CHECKS.json` proves, per module:

1. `poetics_carried_unchanged` is true.
2. The only accepted-record content change is
   `ports.tested_sockets` on chevron v2.
3. The 0.14.0 index and snapshot are the recorded binding.
4. The accepted record supersedes the 0.14.0 draft.
5. The ledger event cites the 0.12.0 accepted record and the same
   `content_changed` list.

This is the one policy point a reviewer should confirm: `accept-module-metadata`
and `accept-kit` are normally operator-only (plan section 6). They were run here
under the operator's explicit all-versions direction, with values carried
unchanged and provenance recorded. If the operator prefers to sign each record
again, the ledger chain supports a later refresh-and-accept; nothing was pinned
or hidden.

## 4. Postcheck (plan section 9)

`POSTCHECK.json`: exit `0`.

| State | Count |
|---|---|
| `current` | 41 (16 source drafts, 13 source accepted, 6 kit drafts, 6 kit accepted) |
| `superseded` | 118 (all prior drafts and accepted records; bytes unchanged) |
| `for_older_index` | 159 (72 maps, 72 fills, 15 proposals) |
| `frozen` | 83 (snapshots, indexes, receipts, hash pins, admission evidence, ledgers) |
| `unbound` | 73 (live catalog, 72 drawings) |
| `pinned` | 0 |
| failures | 0 |

Seals: 2292 checked, 0 problems. `decision_event_coverage` is true. The pin
register is unchanged and still empty.

Old maps and proposals are reported `for_older_index`, not stale. They keep
their own index and snapshot and were not edited (plan section 7 and 9.4).
Frozen snapshots, indexes, approval receipts, hash-pin files, admission
evidence, evidence layouts and both ledgers keep their recorded history; the
ledgers gained append-only records only.

## 5. Current-index resolution

`verify_carry_forward.py` (read-only) proves that `gmap_library.load_library()`
resolves all 22 indexed modules through the 0.14.0 index, and that the
generation path reads the new 0.14.0 accepted record for every accepted module.
The three pending modules resolve with no accepted metadata and stay
`layout_usable: false`, as before. `CHECKS.json` lists each module.

The strict chain checks still pass because they read their own `0.12.0` library
view and the `0.12.0` accepted records remain immutable history:
`module_chain_versions.py check` returns `{"valid": true, "errors": []}`.

## 6. Pending decisions (not inferred)

| Module | Why pending |
|---|---|
| `video_2671b32f256a4ee7_chevron_corridor_v2_north_south_socket_v1` | Never accepted. Its `0.14.0` draft is fresh; no approved poetics exist to carry forward. |
| `video_61b91dbeb9026dc7_chevron_cross_corridor_v2_north_south_socket_v1` | Same: never accepted. |
| `video_c9115d943f6c3fe4_wooden_verdure_hall_v2_north_south_socket_v1` | #313 D5 poetics sign-off still pending (comment 735/739). Its `0.14.0` draft was already current and was not touched. |

Accepting these needs operator poetics. No value was guessed. The two socket
variants appear only in the two committed `0.11.0`-bound maps, which pin their
older draft records and stay valid for their own index. No current-index map or
proposal needs them.

## 7. Checks

| Check | Result |
|---|---|
| `pytest -q godot_walk/scripts` | 1707 passed, 5 skipped, 94 subtests |
| `pytest -q test_library_upgrade.py test_module_integration_stages.py test_library_index.py test_module_poetics.py` | 140 passed |
| `library_upgrade.py postcheck` | exit 0, 0 failures, 0 seal problems |
| `verify_carry_forward.py` | exit 0, 22/22 modules resolved, 0 problems |
| `register_video_sources.py validate` | `{"valid": true, "registered_count": 13}` |
| `module_chain_versions.py check` | `{"valid": true, "errors": []}` |
| `template_validate.py` | 72 maps, `errors: []` |
| `module_metadata.py --check` | exit 0 |
| `module_profile_t6.py check` | `{"valid": true}` |
| `module_surface_palette.py check` | 12 modules, exit 0 |
| `backfill_module_profiles.py check` | `{"valid": true}` |
| `ruff check godot_walk/scripts` | 130 findings, pre-existing baseline (no script changed) |
| `ruff check verify_carry_forward.py` | clean |

Known pre-existing gap, unchanged: `module_poetics.py validate --index
<0.14.0 index>` exits 1 with 42 errors because `validate_drafts()` reads only
the fixed first-draft name (`module_poetics_v1.json`), never the versioned
draft. This is the same #310 section 5.5 gap and is not a regression.

## 8. Files changed

Modified (append-only ledgers, 40 added lines total):

```
godot_walk/room_catalog/module_poetics/decisions.jsonl                  +12
godot_walk/source_library/sources/video-102caf53423018b7/events.jsonl    +4
godot_walk/source_library/sources/video-22909eb734e4d8e2/events.jsonl    +2
godot_walk/source_library/sources/video-2671b32f256a4ee7/events.jsonl    +3
godot_walk/source_library/sources/video-61b91dbeb9026dc7/events.jsonl    +3
godot_walk/source_library/sources/video-b9161c467ed2d30a/events.jsonl    +2
godot_walk/source_library/sources/video-ccf9722164a0bdc8/events.jsonl    +8
godot_walk/source_library/sources/video-d857abe7a94da9d1/events.jsonl    +4
godot_walk/source_library/sources/video-d92fc1fa764aa3a2/events.jsonl    +2
```

New: 15 source drafts, 6 kit drafts, 19 accepted records, and this evidence
folder (`REPORT.md`, `INVENTORY.json`, `CHECKS.json`, `POSTCHECK_BEFORE.json`,
`POSTCHECK.json`, `verify_carry_forward.py`).

No file was deleted. No catalog, snapshot, index, map, map fill, drawing,
proposal, receipt, pin file or evidence layout was edited.

## 9. Review notes

1. Confirm the carry-forward acceptance authority in section 3. Values are
   unchanged; only the binding and the supersession chain are new.
2. The chevron v2 `ports.tested_sockets` change follows catalog `0.14.0`. Its
   `layout_usable` value stays true and the new pair is the only new pair.
3. The three pending modules in section 6 still need operator poetics.
4. No push. #316 stays open for review.
