# Issue 328 — coverage version bump to v0.6.0

Date: 2026-12-02
Worker: chainlink task 328, attempt 1
Issue: #328 (split from #327)
Status: **worker changes complete. Issue stays open for operator review.**

## 0. Result

`module_surface_palette.py build` generated a new coverage report,
`godot_walk/room_catalog/module_surface_palette_coverage_v0.6.0.json`, whose
`report_version` is `module-surface-palette-coverage-0.6.0`. The file's modules
and counts are byte-for-byte the v0.5.0 payload except for `report_version`.

The v0.5.0 file and every older coverage file are untouched and remain history.
The version table now records the v0.6.0 path, file version and SHA-256, the
chain-4 row carries `coverage_file_version: v0.6.0`, and the #327 exception row
has been removed. The table was re-pinned under operator comment 755.

No operator-only step was needed: no `accept-module-metadata`, `accept-kit`,
`decide-integration`, new approval receipt, or catalog bump was involved.

## 1. Coverage artifact

| Field | v0.5.0 (history) | v0.6.0 (current) |
|---|---|---|
| File | `module_surface_palette_coverage_v0.5.0.json` | `module_surface_palette_coverage_v0.6.0.json` |
| `report_version` | `module-surface-palette-coverage-0.4.0` | `module-surface-palette-coverage-0.6.0` |
| SHA-256 | unchanged | `6f73d9a9fe1ab75af2e7da1a7543cebf9df207d8fde8627c4ff234ca50e72406` |
| Modules / surfaces | 15 / 60 | 15 / 60 |
| Counts | 44 resolved, 15 null, 1 bespoke, 0 unresolved | same |

A direct JSON comparison confirms `report_version` is the only differing key
between v0.5.0 and v0.6.0.

## 2. Every citer of the coverage version

Updated in this change:

| File | Citation | Change |
|---|---|---|
| `godot_walk/scripts/module_surface_palette.py:25-27` | `REPORT_PATH` | v0.5.0 to v0.6.0 |
| `godot_walk/scripts/module_surface_palette.py:351` | `coverage_report()["report_version"]` | 0.4.0 to 0.6.0 |
| `godot_walk/scripts/version_table_adopt.py:100` | `SINGLE_CHAIN_ENTRIES` coverage path | v0.5.0 to v0.6.0 |
| `godot_walk/room_catalog/version_table.json` chain-4 row | `coverage_file_version` | v0.5.0 to v0.6.0 |
| `godot_walk/room_catalog/version_table.json` `surface_coverage` entry | `path`, `file_version`, `version`, `sha256` | all moved to v0.6.0 |
| `godot_walk/room_catalog/version_table.json` `exceptions[]` | #327 drift row | removed (drift is gone) |
| `godot_walk/room_catalog/version_table.json.sha256` | table pin | re-pinned after the edit |
| `godot_walk/scripts/version_table.py:580` | docstring example name | now describes the two version values without the stale filename |
| `godot_walk/scripts/test_version_table.py:579-718` | `COVERAGE_PATH`, literal, exception and pending fixtures | moved to v0.6.0 with synthetic mismatch fixtures |
| `godot_walk/scripts/test_version_table.py:401-407` | live-baseline exception assertion | now asserts no live exception rows |
| `godot_walk/scripts/test_module_chain_versions.py:33` | copied chain fixture path | v0.5.0 to v0.6.0 |
| `docs/GLOBAL_VERSION_TABLE_PLAN.md:24-26`, `:154`, `:198`, `:303`, `:648-653` | measured inventory, 5.3 example table, current values and drift example | updated to the v0.6.0 state |
| `godot_walk/room_catalog/module_surface_palette_README.md:20-23` | current mapping/coverage paths | v0.4.0 to v0.6.0 |

Checked and left unchanged as history:

| File | Citation | Reason |
|---|---|---|
| `godot_walk/room_catalog/module_surface_palette_coverage_v0.5.0.json` | `report_version` 0.4.0 | Versioned history; never edited in place |
| `godot_walk/room_catalog/module_surface_palette_coverage_v0.4.0.json` and older | historical coverage payloads | Frozen history |
| `docs/LIBRARY_INDEX_UPGRADE_PROCESS.md:986` | chain-2/chain-3 coverage pair | Historical rebuild record |
| `docs/GLOBAL_VERSION_TABLE_PLAN.md:885` | decision D13, "fix it in phase 5" | Dated decision register; records the plan made before #328 |
| `docs/GLOBAL_VERSION_TABLE_PLAN.md:934-938` | Appendix A drift measured on 2026-11-30 | Dated measurement snapshot; #328 fixed the drift after it |
| `godot_walk/evidence/2026-11-27-issue-318/INVENTORY.json`, `.../REPORT.md` | v0.4.0 coverage evidence | Historical evidence |
| `godot_walk/evidence/2026-11-30-issue-295/REPORT.md:100` | v0.4.0 drift finding | Historical evidence |
| `godot_walk/scripts/operator_approval_receipts.py:31` | mapping `v0.5.0` path | Mapping history, not coverage |

## 3. Checks

| Check | Result |
|---|---|
| `python3 godot_walk/scripts/module_surface_palette.py build` | exit 0; validated 15 modules |
| `python3 godot_walk/scripts/module_surface_palette.py check` | exit 0; validated 15 modules |
| `python3 godot_walk/scripts/version_table.py check` | exit 0; 27 entries checked, 0 failures |
| `python3 godot_walk/scripts/module_chain_versions.py check` | `{"valid": true, "errors": []}` |
| `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0; 0 failures, 0 seal problems |
| `python3 -m pytest -q godot_walk/scripts` | exit 0; 1833 passed, 5 skipped, 94 subtests passed |
| `python3 -m ruff check` on changed Python files | one pre-existing BLE001 at `module_surface_palette.py:281`; unchanged by this task |

## 4. Build and pin procedure

```bash
python3 godot_walk/scripts/module_surface_palette.py build
# git diff showed only the new coverage file; descriptors and the v0.6.0
# mapping table were already current and were not rewritten.
sha256sum godot_walk/room_catalog/module_surface_palette_coverage_v0.6.0.json
# 6f73d9a9fe1ab75af2e7da1a7543cebf9df207d8fde8627c4ff234ca50e72406
cd godot_walk/room_catalog && sha256sum version_table.json > version_table.json.sha256
python3 godot_walk/scripts/version_table.py check
```

The table's `comment_id` remains 755. The table pin now matches the edited
table. `v0.5.0` and older coverage files were not opened for writing.

## 5. Operator notes

None. The coverage class is worker-written and read by
`module_chain_versions.check`; no new acceptance command is required. Issue #328
and #295 stay open for review, per direction.
