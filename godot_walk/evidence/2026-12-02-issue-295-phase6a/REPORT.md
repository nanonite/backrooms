# Issue #295 phase 6a: the single sanctioned versioned-edit command

Date: 2026-12-02
Issue: #330 (phase 6a of #295)
Catalog: `godot_walk/room_catalog/catalog.json` = `0.15.0` (unchanged)
Table: `godot_walk/room_catalog/version_table.json` at `table_version 1`
(unchanged; no live bump ran)

No operator-only command ran. This run did not run `accept-module-metadata`,
`accept-kit` or `decide-integration`, did not apply a bump to the live
repository, and did not change `catalog.json`, a catalog snapshot, a library
index, a frozen file or any existing versioned schema content. The table schema
and content are unchanged, so the comment-755 pin was not re-pinned.

## 1. What was added

`godot_walk/scripts/version_table_bump.py` implements the bump and the
completion transition. `godot_walk/scripts/version_table.py` dispatches the new
`bump` subcommand.

```
python3 godot_walk/scripts/version_table.py bump \
  --entry <entry-id> --version <new-version> --issue <n> \
  --reason "<text>" --operator-comment <id> \
  [--candidate <catalog.json>] [--plan|--apply]

python3 godot_walk/scripts/version_table.py bump --complete <table_version>
```

`--plan` is the default. It builds the complete action list in memory and
prints it as JSON. The only write it can cause is `library_upgrade.py
preflight`'s report, and that report is written to a temporary directory
outside the repository. The repository tree is byte-identical after a plan.

`--apply` writes, in order:

1. the class-specific files;
2. `version_table.json` with `table_version` incremented by exactly one;
3. `version_table.json.sha256`;
4. `version_table_receipts/<table_version>.json` in `state: pending`.

The receipt records the old and new table hash, the operator comment, the
reason, the entry's old and new version, every file the bump wrote, the paths
that are still pending, and the worker/operator work split.

`bump --complete <table_version>` refuses while the check reports any failure or
any `pending` item, then rewrites the receipt with `state: complete` and
`completed_date`. A second bump cannot start while a receipt is `pending`
(Amendment 1, A1.2).

## 2. Class-specific writes

| Entry class | What `--apply` writes |
|---|---|
| `live_catalog` (logical id; `catalog.json` owns the version per A1.4) | the candidate bytes at `catalog.json`, a new snapshot in `catalog_snapshots/`, a new index in `library_index/`, and `known_versions.live_catalog` |
| schema classes with `canonical_path` | a new `room_catalog/schemas/<name>-<version>.schema.json` with the version const updated, a byte-identical regenerated alias, updated `sha256`, `alias_sha256` and `canonical_path`; the old canonical stays as history |
| single versioned file (`module_acoustics`, `surface_coverage`, `surface_mapping`, `palette_registry`, ...) | a new versioned file name with the version field updated, the old file kept as history, updated `path`/`sha256`/`file_version` |
| current chain row (acoustics, coverage, mapping) | the matching `*_file_version` token (and `acoustics_version`) moves with the file so the row is never left on the old token |

The catalog path runs `library_upgrade.py preflight` on the candidate first; a
hazard stops the bump. A catalog bump also derives the pending paths from the
preflight groups (worker drafts, operator accepts) and classifies each as
`worker`, `operator` or `refresh`. After writing, the check's own chain failures
for the new catalog are added to the pending list and the receipt is rewritten
before the final check, so a fresh catalog bump exits 0 with explicit `pending`
rows (A1.2) instead of claiming the chain is finished.

Glob chain families (`module_profile`, `module_profile_t6`, `module_descriptor`,
`module_metadata`) carry an integer chain token (`-v4`) that is not the
artifact version. The bump refuses to guess a new token; those remain worker
builds for 6b. Single-file chain records are handled as above.

## 3. Refusals implemented

- dirty worktree outside the candidate and the files the bump writes;
- a missing/zero operator comment;
- a version already in `known_versions` that is not the current version, or a
  version equal to the current one;
- a version that does not move forward;
- new bytes at an existing path (an identical existing file is tolerated);
- a frozen entry path or a `history_only` entry;
- an in-place edit, a frozen edit, an alias/canonical drift, or any other
  failing check before the bump (the check must exit 0 before writing);
- a candidate `catalog_version` that does not match `--version` for a catalog
  bump, or a candidate `catalog_id` that does not match the table;
- a second bump while a receipt is `pending`;
- `bump --complete` while the check still reports `pending` or a blocking
  failure.

## 4. Tests

`godot_walk/scripts/test_version_table_bump.py` builds a throw-away copy of the
repository data in `tmp_path` (room catalog, the JSON/Markdown source library
data, the checked history-reader scripts, the template proposal and the frozen
evidence files). No test reads or writes the live catalog, table, snapshot,
index or receipt.

| Test | Proves |
|---|---|
| `test_plan_writes_nothing` | the plan prints every file and the tree is byte-identical, with no receipt directory |
| `test_plan_prints_the_pending_worker_and_operator_work` | the plan names the worker and operator stages |
| `test_apply_writes_one_snapshot_one_index_and_one_receipt` | apply writes exactly one snapshot, one index and one receipt, increments `table_version`, pins the table, and the check exits 0 |
| `test_apply_increments_table_version_by_exactly_one` | one bump, one increment |
| `test_schema_apply_keeps_the_old_canonical_and_syncs_the_alias` | new canonical, old canonical kept, alias regenerated |
| `test_a_chain_file_bump_moves_the_current_chain_row` | a coverage file bump moves the chain row token |
| `test_a_second_apply_of_the_same_version_fails` | a version never has two contents |
| `test_an_in_place_edit_is_refused` | an edited versioned file stops the bump |
| `test_a_frozen_change_is_refused` | an edited frozen file stops the bump |
| `test_a_second_bump_while_one_is_pending_is_refused` | A1.2 |
| `test_new_bytes_at_an_existing_path_are_refused` | no overwrite of an existing versioned path |
| `test_a_dirty_worktree_is_refused` | unrelated dirt stops apply |
| `test_a_missing_operator_comment_is_refused` | `--operator-comment 0` is refused |
| `test_a_catalog_candidate_version_must_match_the_request` | candidate/version agreement |
| `test_complete_refuses_while_the_check_reports_pending` | `--complete` cannot skip refreshes |
| `test_complete_marks_a_finished_bump_complete` | `pending -> complete` after a clean check |

## 5. Checks run

```
python3 -m pytest -q godot_walk/scripts
python3 godot_walk/scripts/version_table.py check
python3 godot_walk/scripts/module_chain_versions.py check
python3 godot_walk/scripts/library_upgrade.py postcheck
```

Results: the full script suite passed (1854 passed, 5 skipped, 94 subtests);
the three repository checks exited 0. The bump tests were re-run after the
final edit (16 passed).

## 6. Handover

The live apply remains operator-only and has not run. The first live apply
(`catalog 0.15.0 -> next`) is a separate approved step, as the issue directs.
`#330` and `#295` stay open.
