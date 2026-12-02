# Issue #295 phase 9: remove the remaining index literals and update the docs

Date: 2026-12-02
Issue: #329 (phase 9 of #295)
Catalog: `godot_walk/room_catalog/catalog.json` = `0.15.0`
Index: `godot_walk/room_catalog/library_index/godot_psx_room_kit-0.15.0.json`
(`dc4dd1170b7e5c30c5624f16cde515ca10342222d6ca4bd8914a02970d399312`)

No operator-only command ran. This run did not run `accept-module-metadata`,
`accept-kit` or `decide-integration`. It did not edit a frozen file, a catalog
snapshot, the catalog, or a module schema contract. Map-bound readers are
unchanged.

## 1. Leftover list measured before the edit

```
grep -rn "godot_psx_room_kit-[0-9]" godot_walk/scripts --include=*.py |
  grep -v "/test_"
```

| File and line | Version | Kind |
|---|---|---|
| `module_acoustics_v7.py:17` | `0.15.0` | live current builder, stale on the next bump |
| `module_acoustics_v6.py:57` | `0.14.0` | history builder |
| `backfill_module_profiles.py:58` (`CHAIN3_HISTORY_INDEX`) | `0.14.0` | explicit history argument |
| `backfill_module_profiles.py:61` (`FROZEN_HISTORY_INDEX`) | `0.5.0` | explicit history argument |
| `module_acoustics_v4.py:45` (`EXTENSION_INDEX`) | `0.11.0` | history builder |
| `module_acoustics_v5.py:51` (`INDEX`) | `0.12.0` | history builder |

No other non-test script held a `godot_psx_room_kit-<semver>.json` literal.
`test_*.py` scripts still name fixed historical indexes on purpose.

## 2. Backfill history arguments confirmed

- `expected_profiles_v3()` reads `CHAIN3_HISTORY_INDEX` (`0.14.0`). Its callers
  are `module_acoustics_v6.mapping_document()` (the history v0.6.0 builder) and
  `test_module_acoustics_v6.py` / `test_module_profiles.py`. No live builder
  calls it. The live `expected_profiles()` reads `version_table.current_index()`.
- `frozen_legacy_profiles()` reads `FROZEN_HISTORY_INDEX` (`0.5.0`). Its
  callers are `legacy_profiles()` (the pinned v0.2.0 acoustic path through
  `module_acoustics_v2.py`) and `test_module_profiles.py`. No live builder calls
  it.
- Both constants stay. They are explicit history arguments, as the issue
  states.

## 3. Changes

### 3.1 Current acoustics builder derives its index

`module_acoustics_v7.py` no longer has `INDEX`. `build_document()` calls
`version_table.current_index(root)[0]`. The v0.7.0 output is byte-identical for
catalog `0.15.0`. A new test asserts the source index equals the current index
path.

### 3.2 History acoustics builders take an explicit index

- `module_acoustics_v4.py`: `EXTENSION_INDEX` removed. `mapping_document`,
  `generate` and `check` take `index_path` as the first argument. No default.
- `module_acoustics_v5.py`: `INDEX` removed. `chain2_profiles`,
  `mapping_document`, `generate` and `check` take `index_path`. No default.
- `module_acoustics_v6.py`: `INDEX` removed. `mapping_document`, `generate` and
  `check` take `index_path`; the value also feeds `expected_profiles_v3()`.
  No default.
- `module_acoustics.py` resolves the index for `generate-v4/v5/v6` and
  `check-v4/v5/v6` through `version_table.history_reader_index()`. An explicit
  `--index` still overrides it. The legacy v0.1.0 and v0.2.0 commands still
  require `--index`.

### 3.3 The table records the history readers

`version_table.json` has a new `history_readers[]` array with five rows:

| Script | Historical index | Catalog |
|---|---|---|
| `backfill_module_profiles.py` | `godot_psx_room_kit-0.14.0.json` | `0.14.0` |
| `backfill_module_profiles.py` | `godot_psx_room_kit-0.5.0.json` | `0.5.0` |
| `module_acoustics_v4.py` | `godot_psx_room_kit-0.11.0.json` | `0.11.0` |
| `module_acoustics_v5.py` | `godot_psx_room_kit-0.12.0.json` | `0.12.0` |
| `module_acoustics_v6.py` | `godot_psx_room_kit-0.14.0.json` | `0.14.0` |

`version_table.schema.json` adds the `history_reader` definition and the
required top-level `history_readers[]` array. `version_table_adopt.py` emits an
empty array for a fresh baseline. `version_table.check()` now fails a missing
script, a missing artifact, a catalog-version disagreement, a current-index
artifact and a duplicate row.

The `0.11.0` index is an intermediate index inside chain 1, not a
`chain_releases[]` boundary. The row records it without changing the phase 5
chain rows.

The table pin was refreshed after the edit:
`version_table.json.sha256` = `c7c6c4af878e7bb4c29bc63af4c7be1f58506704cf670c10d6eff2ec7316f3b0`.
The table keeps `table_version` 1 and `comment_id` 755. No version bump ran.

### 3.4 New literal test

`test_version_table.py::test_no_live_script_names_a_hardcoded_library_index`
scans every non-test script in `godot_walk/scripts`. It fails when a
`godot_psx_room_kit-<semver>.json` literal appears outside the allow-list. The
allow-list is the table `history_readers[]` paths. The only allowed live-tree
literal holder that remains is `backfill_module_profiles.py` (two history
arguments). The v4, v5 and v6 rows stay in the table so the CLI lookup works;
those scripts no longer contain a literal.

Two more tests:
- `test_history_readers_name_only_historical_indexes` checks every row names an
  existing historical index and `check()` exits 0.
- `test_v4_to_v6_builders_resolve_their_history_index_from_the_table` checks the
  lookup for each builder and refuses the current index.

### 3.5 Docs

- `docs/LIBRARY_INDEX_UPGRADE_PROCESS.md` has a new "Current version owner"
  section. It points at `version_table.json`, `current_index()`,
  `version_table.py check`, the postcheck block, and the literal test. The
  history text below it is unchanged.
- `docs/GLOBAL_VERSION_TABLE_PLAN.md` marks phases 1, 2, 2b, 3a, 3b, 4, 5 and 9
  done at 2026-12-02, in section 14, A1.8 and A2.4. Phases 6, 7, 8 and 10 stay
  deferred. No history text was removed.

## 4. Byte checks

`sha256sum` of every `module_acoustics*` output before and after the edit is
identical. The before/after files were collected with:

```
find godot_walk -type f -name 'module_acoustics*' \
  -not -path '*/__pycache__/*' -not -path '*/scripts/*'
```

| Output | SHA-256 |
|---|---|
| `module_acoustics.json` | `d0a8499db265743da45577e9c50066864d049a9f70c827e663e287fef0511175` |
| `module_acoustics_v0.2.0.json` | `df3da6150273f9164b6671194da378514f4dba772211ce3782c8cbfc956a8462` |
| `module_acoustics_v0.3.0.json` | `a5ce08d0b8e8d367e14e3d9c843ded59c8de34389cf54ce7f841e5a322d5009d` |
| `module_acoustics_v0.4.0.json` | `b9440d55537bf1cbadf5911c4468bd9fa3d5294fc6adbbf9d5d95df5aa5eb464` |
| `module_acoustics_v0.5.0.json` | `4ad04a2d0b1e84e364634b1bd96e56607d0896d5e045c15fc81ed170d723c343` |
| `module_acoustics_v0.6.0.json` | `a8cd94d14bffa883a4dbecb222569de2efba01993d4c523a8d1fdb531630ae35` |
| `module_acoustics_v0.7.0.json` | `a2f49dbd92bbd5abee04c3ac8c80d033a53f4240b9437e5b93dc7d22d97c5c02` |

Each detached `.sha256` pin is unchanged. The v4, v5, v6 and v7 `check()`
rebuild and compare the whole document, so the equality is also proved by the
tests.

## 5. Checks run

| Command | Result |
|---|---|
| `python3 -m pytest -q godot_walk/scripts` | `1838 passed, 5 skipped, 94 subtests passed` |
| `python3 godot_walk/scripts/version_table.py check` | exit 0, no failures, `table_version` 1, 27 entries |
| `python3 godot_walk/scripts/module_chain_versions.py check` | `{"valid": true, "errors": []}`, exit 0 |
| `python3 godot_walk/scripts/library_upgrade.py postcheck --report /tmp/opencode/postcheck.json` | exit 0, `version_table` block exit 0 |
| `python3 godot_walk/scripts/module_acoustics.py check-v4` | `{"valid": true, "errors": []}` |
| `python3 godot_walk/scripts/module_acoustics.py check-v5` | `{"valid": true, "errors": []}` |
| `python3 godot_walk/scripts/module_acoustics.py check-v6` | `{"valid": true, "errors": []}` |
| `python3 godot_walk/scripts/module_acoustics.py check-v7` | `{"valid": true, "errors": []}` |
| `ruff check` on the changed Python files | two pre-existing findings only (`module_acoustics_v6.py` import order; unused `data` in `module_acoustics_v7.py`); no new finding |

## 6. Other findings

- The plan did not list `module_acoustics_v7.py:17`; it was live and would go
  stale on the next catalog bump. Fixed here.
- `module_acoustics_v2.py` and `module_acoustics.py` no longer hold a
  `0.5.0` literal. Phase 3b already made the v0.2.0 read explicit. Nothing was
  left to remove there.
- Tests keep historical index literals. The test is a record of the version it
  reproduces, not a live reader.
- `module_acoustics_v4.py` reads the `0.11.0` index, which is not a
  `chain_releases[]` boundary. This run does not add a chain row for it; the
  `history_readers[]` row records the read.

## 7. Scope status

The in-scope part of #295 ends here. #295 stays open for the deferred phases 6,
7, 8 and 10. #329 is ready for review.
