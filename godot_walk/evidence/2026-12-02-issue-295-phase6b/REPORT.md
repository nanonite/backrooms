# Issue #295 phase 6b: bump refresh and the operator accept script

Date: 2026-12-02
Issue: #331 (phase 6b of #295)
Catalog: `godot_walk/room_catalog/catalog.json` = `0.15.0` (unchanged)
Table: `godot_walk/room_catalog/version_table.json` at `table_version 1`
(unchanged)

No operator-only command ran. This run did not run `accept-module-metadata`,
`accept-kit`, `decide-integration` or a `layout_eligible` change, did not run
`bump --apply` or `bump --refresh` on the live repository, and did not change
`catalog.json`, a snapshot, a library index, a receipt or any live table
content. The table schema and content are unchanged, so the comment-755 pin was
not re-pinned.

## 1. What was added

- `godot_walk/scripts/version_table_refresh.py` runs the worker stages of a
  pending catalog bump.
- `godot_walk/scripts/version_table_accept_script.py` writes the one operator
  accept script.
- `godot_walk/scripts/chain_rebuild.py` rebuilds the chain at the next token.
- `godot_walk/scripts/version_table.py` dispatches the new
  `bump --refresh <table_version>` and `bump --accept-script <table_version>`
  modes.
- `godot_walk/scripts/module_surface_palette.py` derives the descriptor chain
  token from the profile file name, so a rebuilt chain finds its descriptor.
- `godot_walk/scripts/test_version_table_refresh.py` runs the full sequence on a
  copy of the repository data.
- `docs/LIBRARY_INDEX_UPGRADE_PROCESS.md` section 19 describes the one-command
  flow.

```
python3 godot_walk/scripts/version_table.py bump --refresh <table_version>
python3 godot_walk/scripts/version_table.py bump --accept-script <table_version>
```

## 2. What `bump --refresh` runs

The command reads the pending receipt for `table_version` and refuses a receipt
that is not `pending`, is not the current table, or is not a `live_catalog`
bump. It then runs, in order:

1. `library_upgrade.py postcheck` for the before and after state. Both reports
   are written to a temporary directory and never enter the repository.
2. `refresh-module-metadata` for every stale source room in the receipt.
3. `refresh-kit` for every stale kit module in the receipt.
4. The chain rebuild for every admitted module: profile, T6, descriptor,
   acoustics, metadata, coverage and mapping at the next chain token, then the
   `chain_releases[]` row, the chain entries and the table pin.
5. `propose-integrations` for every map that already cites the new index. A map
   for an older index is left alone; the stage reports
   `for_older_index: no committed map cites the new library index`.

Every stage is idempotent. An identical draft or chain file is left alone, and a
second run reports `skipped` when there is nothing to do. The command records
the stages, the written paths and the shrunken `pending[]` list in the receipt.

The chain stage is a guarded rebind. It proves first that the accepted record
for the new catalog is a value-preserving carry-over of the old one, then
rewrites the snapshot, the library index and the sibling references, and moves
the chain row (`chain-4` to `chain-5`). A changed content field stops the stage
instead of hiding the change.

## 3. The two-pass catalog sequence

The chain reads accepted metadata, so a catalog bump has two worker passes:

1. `bump --apply` writes the catalog, snapshot, index and a `pending` receipt.
2. `bump --refresh` pass 1 writes the refreshed drafts. It records the chain
   stage as `deferred` because the new catalog has no accepted record yet.
3. `bump --accept-script` writes the operator script. The operator runs it.
4. `bump --refresh` pass 2 sees the accepted records and rebuilds the chain.
5. `bump --complete` verifies the table check is clean and marks the receipt
   `complete`.

`bump --complete` still refuses while any `pending` row remains. This keeps the
Amendment 1, A1.2 rule intact.

## 4. The operator accept script

The script is written under
`godot_walk/evidence/<date>-bump-<table_version>/accept_bump_<version>.sh`.
It contains:

- one `accept-module-metadata` command per stale source room, with a
  `# <module_id> (accepted record: <path>)` comment;
- one `accept-kit --index <new index> --module-id <module_id>` command per stale
  kit module;
- one `# DECISION NEEDED: <proposal> ... Run decide-integration per proposal;
  do not batch.` comment per pending integration proposal.

The script starts with `set -euo pipefail` and
`cd "$(dirname "$0")/../../.."`. It contains no executable
`decide-integration` command. The tool writes it and never runs it.

## 5. The guard

`version_table_refresh.py`, `version_table_accept_script.py` and
`chain_rebuild.py` start no subprocess and call no accept, decide or
`layout_eligible` function. The test
`test_the_tool_cannot_reach_an_operator_command` parses their source and fails
on `accept_module_metadata`, `accept_kit`, `decide_integration`, `plan_accept`,
`plan_decide`, a `layout_eligible` write or `subprocess`.

## 6. Tests

`godot_walk/scripts/test_version_table_refresh.py` copies the room catalog, the
source library, the probe results, the picture set and the frozen evidence into
`tmp_path`, then stubs the video and frame media so source validation can run
without copying the media bytes. No test reads or writes the live catalog,
table, snapshot, index, receipt or evidence.

| Test | Proves |
|---|---|
| `test_refresh_writes_versioned_drafts_and_keeps_the_old_files` | 16 source drafts and 6 kit drafts at `.0.16.0.`; old drafts and old chain files keep their bytes; the chain is deferred before accepts; `pending[]` shrinks |
| `test_a_second_refresh_writes_nothing_new` | the stages are idempotent |
| `test_refresh_refuses_a_completed_or_foreign_bump` | a missing receipt is refused |
| `test_accept_script_lists_every_module_and_nothing_else` | exactly 16 source commands, 6 kit commands and 15 decision comments; no executable `decide-integration`; the `cd` line is present |
| `test_the_full_sequence_completes_only_after_the_accepts` | complete refuses before accepts; after simulated accepts the chain rebuild writes the new files, the old chain files keep their bytes, `module_chain_versions.py check` is empty, `version_table.py check` exits 0 with no `pending`, and complete succeeds |
| `test_pending_shrinks_as_accepts_are_simulated` | `pending[]` is smaller after the accepted records exist |
| `test_the_tool_cannot_reach_an_operator_command` | the guard above |
| `test_the_chain_row_tokens_move_one_step` | `v4` to `v5`, `v0.7.0` to `v0.8.0`, `v0.6.0` to `v0.7.0`, `chain-4` to `chain-5`, catalog `0.16.0` |

The accept commands are simulated by the test helper `simulate_accepts`. It
calls the operator functions so the fixture reaches the second pass. The tool
under test never calls them.

## 7. Checks run

- `python3 -m pytest -q godot_walk/scripts` - 1862 passed, 5 skipped, 94
  subtests passed.
- `python3 godot_walk/scripts/version_table.py check` - exit 0, no failures.
- `python3 godot_walk/scripts/module_chain_versions.py check` - valid, no
  errors.
- `python3 godot_walk/scripts/library_upgrade.py postcheck` - exit 0, no
  failures, `version_table` block exit 0.
- `python3 -m ruff check` on the new scripts and the new test - clean. The
  edited `module_surface_palette.py` reports one pre-existing `BLE001` on an
  unrelated `except Exception`; this change does not touch that line.

## 8. Limits and open points

- The chain rebuild is a rebind, not a fresh derivation. It stops when the new
  accepted record changes a content field, because that needs an operator
  decision. For a value-preserving catalog bump it writes the same mechanical
  content under the new versioned names.
- `propose-integrations` only runs for a map that already cites the new index.
  After a bump no committed map does, so the stage records `for_older_index` and
  writes nothing. Regenerating a map is a map-generation step, not a refresh
  step (section 7 of the process doc).
- The first live bump is a separate operator-approved step. This issue ran the
  sequence only on a copy.
