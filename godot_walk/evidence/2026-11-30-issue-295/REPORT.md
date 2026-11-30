# Issue 295 — plan for one global version table
Date: 2026-11-30
Worker: chainlink task 295, attempt 1
Issue: #295
Status: **planning complete. No implementation. Issue stays open for operator
review.**
Operator direction: planning only. Write `docs/GLOBAL_VERSION_TABLE_PLAN.md` and
this evidence note. Do not change code, schemas, catalogs, maps, pins, receipts
or frozen files.

## 0. Result
`docs/GLOBAL_VERSION_TABLE_PLAN.md` is written. It is a proposal for operator
review. It defines:
1. The inventory of every versioned artifact class, with the file and line that
   store and read each version today.
2. One table format at `godot_walk/room_catalog/version_table.json`, one
   `table_version`, and one version string per entry.
3. The single bump command `version_table.py bump`.
4. The rules for frozen files, hash pins, immutable snapshots, approval
   receipts and committed maps.
5. The migration of existing artifacts by a one-time `adopt` bump.
6. The consistency check, its exit codes and its place in the postcheck.
7. Ten implementation phases (1-10) plus phase 0, each small enough for one
   loop.
8. Nineteen operator decisions and twelve open questions, each with a
   recommendation.

No file other than the plan and this note was created or changed. No code, no
schema, no catalog, no snapshot, no index, no map, no pin, no receipt, no ledger
event and no frozen file was edited.

## 1. Inputs read
- Issue #295 and all three comments (716, 718, 721).
- `docs/LIBRARY_INDEX_UPGRADE_PROCESS.md`, sections 1-18 and Appendices A-D.
- `godot_walk/evidence/2026-11-25-issue-307/REPORT.md`, section 8.5.
- `godot_walk/evidence/2026-11-25-issue-310/REPORT.md`, sections 0, 5.5, 6, 8.
- `godot_walk/evidence/2026-11-26-issue-311/REPORT.md`, sections 0, 1, 6, 8, 9.
- #294 evidence: commit `33bccbc` and the newest-only map schema change in
  `module_integration_stages.py`.
- `godot_walk/evidence/2026-11-23-issue-296/REPORT.md` and
  `godot_walk/evidence/2026-11-19-issue-284-integration-proposals/REPORT.md`
  for the #294 after-effect.
- Code: `template_validate.py`, `module_integration_stages.py`,
  `library_upgrade.py`, `library_upgrade_inventory.py`, `library_index.py`,
  `library_index_pins.py`, `module_chain_versions.py`, `gmap_library.py`,
  `module_metadata_lookup.py`, `module_poetics.py`, `module_poetics_paths.py`,
  `template_batch_ingest.py`, `module_acoustics.py`,
  `module_acoustics_v2.py`, `backfill_module_profiles.py`,
  `module_profile.py`, `module_profile_t6.py`, `module_surface_palette.py`,
  `module_metadata.py`, `module_acoustics_v7.py`, `gmap_build.py`,
  `generative_map.py`, `gmap_palette.py`, `gmap_palette_registry.py`,
  `gmap_template.py`, `shape_room_rng.py`, `operator_approval_receipts.py`,
  `gmap_validate.py`, `integration_preconditions.py`.
- Schemas under `godot_walk/room_catalog/` and
  `godot_walk/source_library/source_manifest*.schema.json`.

## 2. Findings recorded in the plan
### 2.1 Live hardcoded `0.5.0` references
Re-measured line numbers at this tree:
| # | File and line | Use |
|---|---|---|
| 1 | `godot_walk/scripts/module_poetics.py:44` | `DEFAULT_INDEX` for `validate`, `kit`, `refresh` (`:257`, `:259`, `:266`) |
| 2 | `godot_walk/scripts/template_batch_ingest.py:50` | `LIBRARY_INDEX_PATH` for the issue-195 replay (`:324`, `:370`) |
| 3 | `godot_walk/scripts/module_acoustics.py:34` | `INDEX` for the legacy `generate` command (`:251`) |
| 4 | `godot_walk/scripts/module_acoustics_v2.py:12` and `:50` | Imports `INDEX` and loads the library |
| 5 | `godot_walk/scripts/backfill_module_profiles.py:54` | `INDEX`; `:55` `CATALOG_VERSION`; `module_chain_versions.py:28` imports `INDEX` |

The numbers moved since #307 section 8.5. For example, the acoustics `INDEX` was
line 28 and is now line 34. The backfill `INDEX` was line 42 and is now line 54.

The map-bound reads stay as they are: `gmap_module_rules.py:333` and
`gmap_palette.py:277` load `document["library_index"]["path"]`. `gmap_validate`
and `gmap_library.load_pinned_library()` read the map's own index and pinned
records. These are by design (#307 sections 7.1 and 8.5).

### 2.2 In-place schema edits from #311
#311 changed four schema files in place:
- `module_metadata.schema.json`: `metadata_version` 1.0.0 to 1.1.0, nested
  descriptor 0.1.0 to 0.2.0.
- `module_profile_t6.schema.json`: `profile_version` 0.1.0 to 0.2.0.
- `module_surface_palette.schema.json`: `descriptor_version` 0.1.0 to 0.2.0.
- `operator_approval_receipt.schema.json`: `issue_id` enum 216-219 to
  216-219 + 311.
Current values are 1.2.0, 0.3.0, 0.3.0 and 216-219 + 311. The plan replaces
this pattern with a versioned canonical schema and a generated stable alias.

### 2.3 Chain drift
#311 measured 0 of 12 admitted modules on the newest chain. The 11 legacy
chain-1 files were bound to `0.5.0`/`0.11.0`. #311 built chain 2, #318 built
chain 3 for 13 modules and #317 built chain 4 for 15 modules. The current
chain-4 versions are:
`profile v4 / module-profile-0.3.0`; `t6 v4 /
module-profile-t6-0.3.0`; `descriptor v4 / module-surface-palette-0.3.0`;
`acoustics v0.7.0 / module-acoustics-0.7.0`; `metadata v4 /
module-metadata-1.2.0`; `coverage v0.5.0`; `mapping v0.6.0`.

### 2.4 Additional drift found while verifying
These are recorded in the plan:
- `module_surface_palette.py:25-27` names the coverage file `v0.5.0`, but
  `:351` writes `report_version` `module-surface-palette-coverage-0.4.0`.
- `generative_map.py:136` defaults `--generator-version` to `gmap-0.2.0`, while
  the newest generator is `gmap-0.14.0` (`gmap_build.py:31`).
- `gmap_palette_registry.py:120` defaults `registry_version` to `0.2.0`, while
  the newest registry is `0.3.0` (`:33`).
- `module_profile.schema.json:31-34` accepts any
  `module-profile-X.Y.Z`. No code checks the exact `profile_version` value for a
  profile record. `module_chain_versions.py` checks the T6, descriptor and
  metadata versions, but not the profile version.
- The chain file token is `v4`, but the contract versions are `0.3.0` (profile),
  `0.3.0` (T6), `0.3.0` (descriptor) and `1.2.0` (metadata).

## 3. Verification
### 3.1 Read-only checks run
| Command | Result |
|---|---|
| `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0; 0 failures; 0 seal problems; groups `current` 44, `for_older_index` 163, `frozen` 88, `pinned` 0, `superseded` 162, `unbound` 75 |
| `python3 godot_walk/scripts/template_validate.py` | `{"valid": true, "generative_maps": 74, "errors": []}` |
| `python3 godot_walk/scripts/module_chain_versions.py check` | `{"valid": true, "errors": []}` |
| `python3 godot_walk/scripts/module_poetics.py validate` (default `0.5.0`) | `{"draft_count": 11, "errors": [], "valid": true}` |
| `git status --short` before the commits | clean |

### 3.2 Tests
No code was touched, so no pytest run was made. The operator direction says to
run `python3 -m pytest -q godot_walk/scripts` only if code is touched. This
attempt touched no code.

### 3.3 Unverified claims
- `layout.schema.json` has no live reader in `godot_walk/scripts`. The plan
  marks this class unverified.
- The #311 chain-drift count is taken from the #311 REPORT, not re-measured
  from the pre-#311 tree. The current tree passes the chain guard.
- Counts of historical files are measured at this tree. They can change when a
  new version is added.
- The plan's proposed command names, paths and fields are proposals. They do not
  exist in code today.

## 4. Files touched
- `docs/GLOBAL_VERSION_TABLE_PLAN.md` (new)
- `godot_walk/evidence/2026-11-30-issue-295/REPORT.md` (new)

No code, schema, catalog, snapshot, index, map, pin, receipt, ledger or frozen
file was changed. No `git stash`. No push. No issue close. No operator-only
stage was run.

## 5. Review items
1. Approve or change the table location and format (section 5 of the plan).
2. Approve or change the canonical-schema plus generated-alias model (section
   8.2). It removes the in-place edit pattern from #311.
3. Decide the historical issue-195 batch and the legacy acoustic v0.2 builder
   (D2 and D3).
4. Decide whether to retire `library_index_pins.json` (D7).
5. Approve the blocking check (D8) and the phases (section 14).
6. Approve the batch-accept script (section 15.3).
7. Answer the open questions in section 17.
