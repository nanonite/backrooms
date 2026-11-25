# Issue 309 — kit module refresh and accept path for catalog upgrades

Date: 2026-11-25
Issue: #309 (the #292 gap 6 named in the #306 report, section 4)
Status: **implemented; the six authored kit drafts are refreshed for catalog
0.11.0; no accepted record, catalog, map, shape room or frozen file was
written.**

## 1. Scope followed

- Read first: `godot_walk/evidence/2026-11-25-issue-306/REPORT.md` sections 2 and
  4, `godot_walk/evidence/2026-11-22-issue-292-library-upgrade/REPORT.md`, and
  `docs/LIBRARY_INDEX_UPGRADE_PROCESS.md`.
- The kit equivalent of the #292 `refresh-module-metadata` stage exists. It
  writes a derived draft bound to the library index in use, keeps the old bytes,
  and appends one append-only supersession record. It makes no content change
  that the catalog bump does not explain.
- The existing `accept-kit` step stays the operator acceptance path. It now reads
  the newest logged kit draft (the versioned draft after a refresh) and records
  `supersedes_accepted` and `content_changed` when a prior accepted record
  exists. It never falls back to a fixed older draft.
- Preflight, postcheck and stale rules cover kit modules and the kit ledger. The
  newest-only lookup rule of #304 is unchanged.
- `accept-kit`, `accept-module-metadata` and `decide-integration` were **not**
  run.
- No catalog, committed map, fill, drawing, shape room, accepted record or
  frozen file was edited. No map was generated. No push.

## 2. The exact kit module list (confirmed from the #306 inventory)

The #306 inventory table rows 1 to 6 are the six authored kit modules. The live
0.11.0 index independently confirms the same list: it has 21 modules and exactly
six with `source_id: null`.

| # | module_id | current accepted kit record |
|---:|---|---|
| 1 | `godot_early_pocket_pass_through_v1` | `godot_walk/room_catalog/module_poetics/godot_early_pocket_pass_through_v1-v1.accepted.json` |
| 2 | `godot_early_pocket_single_west_v1` | `..._single_west_v1-v1.accepted.json` |
| 3 | `godot_early_pocket_three_way_v1` | `..._three_way_v1-v1.accepted.json` |
| 4 | `godot_later_bay_column_bounded_v1` | `..._later_bay_column_bounded_v1-v1.accepted.json` |
| 5 | `godot_source_textured_large_room_hall_end_v1` | `..._source_textured_large_room_hall_end_v1-v1.accepted.json` |
| 6 | `godot_source_textured_large_room_v1` | `..._source_textured_large_room_v1-v1.accepted.json` |

## 3. What changed

| Item | Where |
|---|---|
| Kit metadata ledger: flat append-only records, typed `module_metadata_derived` / `module_metadata_accepted`, legacy accept lines read as accepted | `godot_walk/scripts/kit_metadata_ledger.py` |
| Kit refresh stage: versioned kit draft, reproducibility check, explained content check, one ledger record | `godot_walk/scripts/kit_metadata_refresh.py`, `module_poetics.py refresh-kit` |
| Shared diff and supersession helpers (used by source and kit paths) | `godot_walk/scripts/module_metadata_diff.py` |
| Shared draft and accepted name rules (no import cycle) | `godot_walk/scripts/module_poetics_paths.py` |
| Newest-only kit draft selection, `supersedes_accepted`, `content_changed` | `godot_walk/scripts/module_metadata_accept.py` |
| Kit ledger artifact class (frozen append-only), ledger citation seals | `godot_walk/scripts/library_upgrade_inventory.py` |
| Kit supersession map (explicit `supersedes` / `supersedes_accepted` links, transitive), kit classes in the superseded rule, preflight refresh-stage map | `godot_walk/scripts/library_upgrade.py` |
| Process document sections 4.2, 4.3, 5.2, 5.3, 5.4, 6, 8.1, 9.1, 9.2, 13.1, 13.2 and new section 15 | `docs/LIBRARY_INDEX_UPGRADE_PROCESS.md` |
| Tests | `godot_walk/scripts/test_library_upgrade.py` (17 kit tests) |

The ledger is `godot_walk/room_catalog/module_poetics/decisions.jsonl`, the
append-only record that `accept-kit` already used. The diff adds six lines and
removes none. No existing line is edited.

## 4. The refresh runs (drafts only)

Index in use:
`godot_walk/room_catalog/library_index/godot_psx_room_kit-0.11.0.json`
(SHA-256 `e03edc67a97ae01b9383cb6ebb3f5043caa75387d0e342c43d8f504dc26c9da6`).

Each command:
`python3 godot_walk/scripts/module_poetics.py refresh-kit --index ... --module-id <id> --reason "<reason>"`.

| # | module_id | ledger sequence | new draft | `content_changed` |
|---:|---|---:|---|---|
| 1 | `godot_early_pocket_pass_through_v1` | 7 | `...-v1.0.11.0.json` | `[]` |
| 2 | `godot_early_pocket_single_west_v1` | 8 | `...-v1.0.11.0.json` | `[]` |
| 3 | `godot_early_pocket_three_way_v1` | 9 | `...-v1.0.11.0.json` | `[]` |
| 4 | `godot_later_bay_column_bounded_v1` | 10 | `...-v1.0.11.0.json` | `[]` |
| 5 | `godot_source_textured_large_room_hall_end_v1` | 11 | `...-v1.0.11.0.json` | `[]` |
| 6 | `godot_source_textured_large_room_v1` | 12 | `...-v1.0.11.0.json` | `["ports.tested_sockets", "ports.untested_sockets"]` |

Five drafts re-derive with no content change. The sixth gains the `hall_end`
tested socket that the #282 pair made tested, so both port lists change. Its
derived eligibility flips to `layout_eligible_derived: true` on acceptance.

The six fixed `-v1.json` drafts are byte-identical to HEAD. No accepted record
was written.

## 5. Operator accept script (not run)

`godot_walk/evidence/2026-11-25-issue-309/accept_kit_carry_over.sh` holds six
runnable `accept-kit` commands. No command was executed.

- Every poetics value is copied unchanged from that module's current accepted
  kit record. Only `--reason` is new. All six accepted records have empty
  `unique_details`, so no `--unique-detail` flag appears.
- Each command was validated in memory against its refreshed draft with
  `accepted_record` + `check_schema`: all six produce a schema-valid
  `operator_accepted` record whose `poetics` equals the current accepted
  record exactly.
- `accept-kit` selects the refreshed versioned draft for every module (checked
  read-only through `_newest_draft`).

## 6. Preflight and postcheck, before and after

Both commands were run against the live catalog. The candidate is the live
`catalog.json`, so the expected `candidate_version_already_used` hazard stays
(both exits are 1 by design).

| Command | Before | After |
|---|---|---|
| `library_upgrade.py preflight` (`PREFLIGHT-before.json` / `PREFLIGHT-after.json`) | exit 1, hazard `candidate_version_already_used` | exit 1, same hazard |
| groups | 186 already_stale, 35 will_become_stale, 71 frozen, 72 unbound | 186 already_stale, 41 will_become_stale, 72 frozen, 71 unbound |
| kit classes | 6 drafts, 7 accepted (incl. `decisions.jsonl`) | 12 drafts, 6 accepted, 1 kit ledger |
| `library_upgrade.py postcheck` (`POSTCHECK-before.json` / `POSTCHECK-after.json`) | exit 1, 24 failures | exit 1, 18 failures |
| groups | 35 current, 26 superseded, 71 frozen, 72 unbound, 136 for_older_index | 41 current, 32 superseded, 72 frozen, 71 unbound, 136 for_older_index |
| seals | 1813 checked, 0 broken | 1849 checked, 0 broken |
| `decision_event_coverage` | true | true |

Failure classes:

| Class | Before | After | Owner |
|---|---:|---:|---|
| `kit_derived_draft` stale | 6 | **0** | fixed by this task |
| `kit_accepted_metadata` stale | 6 | 6 | operator: run `accept_kit_carry_over.sh` |
| `integration_proposal` stale | 12 | 12 | #307 (no current map) |

So this task removes the six kit draft failures and adds the six refreshed
drafts to `current`. The six kit accepted failures remain operator-only work.

Both reports were re-run after the final code edit and are identical to the
stored JSON (preflight `identical: true`, postcheck `identical: true`).

## 7. Validators

| Command | Result |
|---|---|
| `python3 godot_walk/scripts/register_video_sources.py validate` | `{"valid": true, "registered_count": 13}` |
| `python3 godot_walk/scripts/module_metadata.py --check` | exit 0 |
| `python3 godot_walk/scripts/template_validate.py` | `{"valid": true, "source_manifests": 46, "module_profiles": 22, "generative_maps": 70, "errors": []}` |
| `python3 godot_walk/scripts/module_poetics.py validate` | `{"valid": true, "draft_count": 11, "errors": []}` |
| `ruff check godot_walk/scripts` | 130 findings, the same count and the same list as HEAD `e59a280` (0 new; 0 removed) |

## 8. Tests

Before (HEAD `e59a280`, `timeout 590 python3 -m pytest -q godot_walk/scripts`):
**4 failed, 1656 passed, 5 skipped, 94 subtests passed** (411.82 s).

After (`timeout 590 python3 -m pytest -q godot_walk/scripts`):
**4 failed, 1673 passed, 5 skipped, 94 subtests passed** (331.95 s). The +17
passed are the new kit tests. The failure set is identical.

The four failures were also reproduced on a clean `git archive HEAD` copy in a
temporary directory (same four tests fail), so they are not caused by the
working tree:

```
python3 -m pytest -q \
  test_generative_map.py::test_gmap_014_large_cells_cover_every_socket_variant_footprint \
  test_template_schema.py::test_committed_maps_still_validate_unchanged \
  test_library_upgrade.py::test_map_generation_refuses_a_rebound_seed \
  test_library_upgrade.py::test_map_generation_with_a_new_seed_binds_the_current_index
→ 4 failed
```

The focused runs are:

- `python3 -m pytest -q test_library_upgrade.py -k kit` → 17 passed.
- `python3 -m pytest -q test_library_upgrade.py test_module_poetics.py
  test_module_integration_stages.py test_module_metadata_lookup.py
  test_library_index.py` → 141 passed, the same 2 known #307 failures
  (`test_map_generation_refuses_a_rebound_seed`,
  `test_map_generation_with_a_new_seed_binds_the_current_index`).

The before failures are the known #307 list recorded in the #306 report section
6.3:

| #307 test | After this task |
|---|---|
| `test_generative_map.py::test_gmap_014_large_cells_cover_every_socket_variant_footprint` | still fails (stale `(12, 20)` footprint expectation; #307) |
| `test_template_schema.py::test_committed_maps_still_validate_unchanged` | still fails (committed 0.14.0 maps pin old metadata; #307) |
| `test_library_upgrade.py::test_map_generation_refuses_a_rebound_seed` | still fails (synthetic bump has no accepted 0.11.x records; #307) |
| `test_library_upgrade.py::test_map_generation_with_a_new_seed_binds_the_current_index` | still fails for the same fixture reason; #307 |

No #307 failure is fixed by this task, and this task adds no failure.

## 9. Files changed

Code (new, 4): `godot_walk/scripts/kit_metadata_ledger.py`,
`godot_walk/scripts/kit_metadata_refresh.py`,
`godot_walk/scripts/module_metadata_diff.py`,
`godot_walk/scripts/module_poetics_paths.py`.

Code (changed, 7): `module_poetics.py`, `module_metadata_accept.py`,
`module_metadata_refresh.py`, `module_metadata_lookup.py`, `gmap_library.py`,
`library_upgrade.py`, `library_upgrade_inventory.py`.

Tests (changed, 3): `test_library_upgrade.py`,
`test_module_integration_stages.py`, `test_module_metadata_lookup.py`.

Drafts (new, 6): the six
`godot_walk/room_catalog/module_poetics/<module_id>-v1.0.11.0.json`.

Ledger: `godot_walk/room_catalog/module_poetics/decisions.jsonl` (+6 lines, no
edit, no delete).

Docs: `docs/LIBRARY_INDEX_UPGRADE_PROCESS.md`.

Evidence (this directory): `REPORT.md`, `accept_kit_carry_over.sh`,
`PREFLIGHT-before.json`, `PREFLIGHT-after.json`, `POSTCHECK-before.json`,
`POSTCHECK-after.json`.

No catalog, snapshot, index, map, fill, drawing, shape room, accepted record or
hash-pinned/frozen artifact was edited. No push.

## 10. Judgement calls recorded for the operator

1. **One kit ledger, not a second file.** The plan already names
   `module_poetics/decisions.jsonl` as the kit accepted-metadata record (section
   4.2 row 4). #309 appends typed `module_metadata_derived` records to it and
   classifies it as its own frozen append-only artifact class
   (`kit_metadata_ledger`). The preflight and postcheck now list it as `frozen`;
   its citations are seal-checked like a source ledger. A legacy line without
   `event_type` is read as `module_metadata_accepted`, so the six existing lines
   stay valid and byte-identical.
2. **The first kit refresh supersedes an unlogged fixed draft.** Unlike a source
   room, a kit module had no `module_metadata_derived` record at all. The stage
   takes the fixed `-v1.json` draft as the predecessor after proving it equals a
   derivation from its own recorded index (0.5.0), and cites it in `supersedes`.
   That is what lets the postcheck report the old file as `superseded`.
3. **Newest-only for drafts.** `accept-kit` reads the versioned kit draft for the
   current catalog version when it exists, even when that record is unusable, and
   never falls back to the fixed draft. A second bump without a new refresh
   therefore refuses instead of accepting an older draft.
4. **`content_changed` for the sixth module.** `godot_source_textured_large_room_v1`
   gains a tested socket in 0.11.0, so the refresh lists both
   `ports.tested_sockets` and `ports.untested_sockets`, the same rule that the
   #292 report recorded for a source draft. The operator must read that field
   before running the carry-over accept script.
5. **Preflight report addition.** The preflight now names the worker and operator
   stage for each stale class (`refresh_stages`). This is additive; the group
   lists and exit codes are unchanged.
6. **#307 is untouched.** The map fixtures, the committed-map rule and the stale
   footprint expectation are not changed. Their four failures stay.
