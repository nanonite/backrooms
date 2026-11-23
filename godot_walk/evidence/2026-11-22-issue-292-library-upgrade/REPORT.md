# Issue 292 — library-index refresh stage, preflight and postcheck

Date: 2026-11-22
Issue: #292 (slice 2 of the plan in `docs/LIBRARY_INDEX_UPGRADE_PROCESS.md`, #291)
Status: **implemented; the six socket-variant drafts are refreshed; no accepted
metadata, map, catalog or eligibility change.**

## Scope followed

- The approved plan (`docs/LIBRARY_INDEX_UPGRADE_PROCESS.md`, commit e5e058c)
  and the operator choices of 2026-11-22 were implemented.
- A refreshed draft gets a new versioned path. The old draft keeps its bytes.
  One `module_metadata_derived` event records the supersession.
- `accept-module-metadata`, `decide-integration`, every `layout_eligible` flip
  and every catalog edit stay operator-only and were not run.
- No catalog, snapshot, index, map, fill, drawing, accepted record or frozen
  file was edited. No map was generated. No push.

## Delivered

| Item | Where |
|---|---|
| Versioned draft and accepted names, and the versioned path helpers | `godot_walk/scripts/module_poetics.py` |
| Refresh stage: supersede a stale draft, never overwrite it | `godot_walk/scripts/module_metadata_refresh.py`, `source_ingestion_runner.py refresh-module-metadata` |
| Accept a refreshed draft (`supersedes_accepted`, versioned accepted name) | `module_integration_stages.py plan_accept` |
| Preflight command | `godot_walk/scripts/library_upgrade.py preflight` |
| Postcheck command | `godot_walk/scripts/library_upgrade.py postcheck` |
| Read-only artifact inventory and seal checks | `godot_walk/scripts/library_upgrade_inventory.py` |
| Pin register loader | `godot_walk/scripts/library_index_pins.py` |
| Pin register file and schema (empty: no pin is approved) | `godot_walk/room_catalog/library_index_pins.json`, `library_index_pins.schema.json` |
| Citation check for versioned draft and accepted names | `godot_walk/scripts/integration_artifact_citations.py` |
| Runner status offers `refresh-module-metadata` for a stale draft | `module_integration_stages.py available_stages` |
| Tests | `godot_walk/scripts/test_library_upgrade.py` (34), `test_module_integration_stages.py` (+3) |

## The refresh of the six socket-variant drafts

Current index: `godot_walk/room_catalog/library_index/godot_psx_room_kit-0.11.0.json`
(SHA-256 `e03edc67a97ae01b9383cb6ebb3f5043caa75387d0e342c43d8f504dc26c9da6`).

Each command was
`python3 godot_walk/scripts/source_ingestion_runner.py refresh-module-metadata <source_id> --room-id <room> --reason "<reason>"`.

| Issue | Source / room | Old index | New draft | Event sequence | `content_changed` |
|---|---|---|---|---|---|
| #275 | `video-102caf53423018b7` / `chevron-corridor-v2-north-south-socket` | 0.7.0 | `module_poetics_v1.0.11.0.json` | 19 | `ports.tested_sockets`, `ports.untested_sockets` |
| #277 | `video-d857abe7a94da9d1` / `nested-light-corridor-v2-north-south-socket` | 0.8.0 | `module_poetics_v1.0.11.0.json` | 19 | none |
| #278 | `video-2671b32f256a4ee7` / `chevron-corridor-v2-north-south-socket` | 0.9.0 | `module_poetics_v1.0.11.0.json` | 19 | none |
| #279 | `video-61b91dbeb9026dc7` / `chevron-cross-corridor-v2-north-south-socket` | 0.10.0 | `module_poetics_v1.0.11.0.json` | 17 | none |
| #172 (needed by #284) | `video-22909eb734e4d8e2` / `slot-canyon-courtyard-v1` | 0.6.0 | `module_poetics_v1.0.11.0.json` | 15 | none |
| #174 (needed by #284) | `video-d92fc1fa764aa3a2` / `snow-garden-courtyard-v2` | 0.6.0 | `module_poetics_v1.0.11.0.json` | 20 | none |

Only #275 has a content change. The #282 bump made its north socket tested, so
that socket moved from `ports.untested_sockets` to `ports.tested_sockets`. The
other five drafts re-derive with the same content; only the binding fields
(`library_index`, `catalog_snapshot_sha256`) changed. That is the measured
result of catalog 0.11.0: the new sockets of #277, #278 and #279 are still
untested in the catalog.

## Verification

| Command | Result |
|---|---|
| `python3 -m pytest -q test_library_upgrade.py` (from `godot_walk/scripts`) | 34 passed |
| `python3 -m pytest -q test_library_upgrade.py test_module_integration_stages.py test_library_index.py test_module_poetics.py` | 117 passed |
| `timeout 600 python3 -m pytest -q godot_walk/scripts` | 1643 passed, 5 skipped, 94 subtests passed (baseline 1606 + 37 new: 34 in the new file, one of them the `superseded` test explained below, plus 3 in `test_module_integration_stages.py`) |
| `python3 godot_walk/scripts/register_video_sources.py validate` | `{"valid": true, "registered_count": 13}` |
| `ruff check godot_walk/scripts` | 129 findings, the same count as the recorded baseline |
| `library_upgrade.py postcheck --report godot_walk/evidence/2026-11-22-issue-292-library-upgrade/POSTCHECK.json` | exit 1; `POSTCHECK.json` names only work that #292 deliberately leaves for later (see below) |

### Postcheck result

`POSTCHECK.json` groups: 6 `current` (the six refreshed drafts), 6 `superseded`
(their fixed-name predecessors), 136 `for_older_index` (68 maps and 68 fills,
all bound to index 0.5.0), 71 `frozen`, 70 `unbound` and 0 `pinned`.
1634 seals were checked and none is broken. `decision_event_coverage` is true.

The 44 failures are all outside this issue:

| Class | Files | Why it is left for later |
|---|---|---|
| Source accepted metadata | 11 | Only `accept-module-metadata` (operator) may write a refreshed record. |
| Source derived draft | 9 | Rooms outside #275/#277/#278/#279/#172/#174. |
| Kit accepted metadata | 6 | Operator-only path. |
| Kit derived draft | 6 | No `refresh-module-metadata` path is defined for kit drafts in the approved plan; the plan's refresh stage names source rooms. |
| Integration proposal | 12 | A new `propose-integrations` run needs a current map. No map is generated in this slice. |

## Plan gaps and decisions recorded

The operator direction says to record where the plan is ambiguous or wrong
against the code. These are the exact items.

1. **`content_changed` for a newly tested socket (plan section 5.3 and test
   `test_refresh_records_content_changed_for_a_new_tested_socket`).** The plan
   shows `["ports.tested_sockets"]`. Rule 5.1.6 requires every content field
   that changed. A socket that becomes tested also leaves
   `ports.untested_sockets`, and the measured diff for #275 is
   `["ports.tested_sockets", "ports.untested_sockets"]`. The stage records both,
   and the test asserts both. Listing only the first would break rule 5.1.6.

2. **The postcheck has no state for a superseded file (plan section 9.1).**
   Section 5.1 says a refresh never deletes or edits the old file, and section
   9.1 lists only `current`, `pinned`, `frozen` and `for_older_index`. A literal
   reading reports every superseded file as stale, so no refreshed repository
   can ever reach exit 0, which contradicts section 12.6 and appendix D.2.5. The
   postcheck therefore reports a fifth group, `superseded`: a file that a newer
   ledger event of the same type replaces, when that newer file is `current`.
   The old file is still byte-identical and no stage reads it. A test covers the
   group (`test_postcheck_reports_a_superseded_draft_as_superseded`); it is the
   34th test in the new file.

3. **Preflight hazard for an unreadable artifact.** The section 8.2 hazard list
   has no code for an artifact the inventory cannot read. The preflight reports
   `artifact_unreadable` as a hazard, because exit 0 claims that the report is
   complete.

4. **Preflight exit 2 covers a missing live index.** Section 8.2 defines exit 2
   as invalid input and gives one example. A missing or invalid live index makes
   the future-index comparison impossible, so the preflight returns exit 2 for
   that case too and says so in the report.

5. **`gmap_library` cannot see versioned files (follow-up, not changed here).**
   `gmap_library.accepted_path()` and `module_poetics.draft_path()` return the
   fixed names. A map generated after a refresh would read the fixed old draft
   and the fixed old accepted record, not the refreshed ones. The approved plan
   lists no change for `gmap_library`, and this slice generates no map. It needs
   its own issue before #284 generates a map from refreshed metadata.

6. **Kit drafts have no refresh stage.** The plan's phase 3 says
   "`refresh-module-metadata`" for "drafts"; the approved payload (section 5.3)
   and the filename scheme (section 5.2) cover kit drafts, but kit drafts have no
   ledger event of their own, so a supersession record cannot cite them. This
   slice refreshes source-room drafts only and reports the six stale kit drafts
   in the postcheck.

## What was not done

- No `accept-module-metadata`, no `decide-integration`.
- No catalog, snapshot or index edit; no `layout_eligible`, `registration_accepted`
  or `scale_calibrated` change.
- No map, fill or drawing generated or edited.
- No pinned artifact; the register is empty, because a pin is an operator
  decision.
- No hash-pinned or frozen file edited.
- No push.
