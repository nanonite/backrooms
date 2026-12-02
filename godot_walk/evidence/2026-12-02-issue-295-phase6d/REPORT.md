# Issue #295 phase 6d: version-independent tests and the chain-4 history row

Date: 2026-12-02
Issue: #333
Catalog: `godot_walk/room_catalog/catalog.json` = `0.16.0` (unchanged)
Table: `godot_walk/room_catalog/version_table.json` at `table_version 2`
(chain-5 current, chain-4 restored as history)

No operator-only command ran. This run did not run `bump --apply`,
`bump --refresh`, `bump --complete`, `accept-module-metadata`, `accept-kit` or
`decide-integration`, and did not edit `catalog.json`. The table pin was
refreshed against operator comment 755.

## 1. Tests no longer pin the live version

The bump, refresh, version-record, profile and chain tests now derive their
starting point from the live catalog/table and simulate `current -> next
minor`:

- `test_version_table_bump.py`: catalog and schema bump targets come from
  `catalog.json` and the current table entry; table-version, snapshot, index
  and receipt paths are derived.
- `test_version_table_refresh.py`: the fixture catalog target, receipt version,
  poetry draft token, chain token and expected chain row all come from the
  current table. A second refresh/receipt is derived rather than hardcoded.
- `test_version_record.py`: the current index path, catalog revision and table
  version are read from the live catalog and table.
- `test_module_profiles.py`, `test_module_chain_versions.py` and
  `test_module_acoustics_v7.py`: current profile/T6/acoustic paths and version
  tokens come from the current `chain_releases[]` row. Chain-4 expectations
  remain explicit history assertions.
- `test_version_table.py`: the coverage path/version, chain row, pending bump
  version and live table version are derived from the table. The chain-4 row
  keeps its explicit `0.15.0` / `v4` / `v0.6.0` history values.

## 2. The chain release row is history

The first live bump replaced the chain-4 row instead of keeping it. The table
again holds one row per chain:

| Chain | Catalog | Current |
|---|---|---|
| chain-1 | 0.5.0 | false |
| chain-2 | 0.12.0 | false |
| chain-3 | 0.14.0 | false |
| chain-4 | 0.15.0 | false |
| chain-5 | 0.16.0 | true |

`chain_rebuild._record_chain_release` now turns the prior current row into
history and appends the new row. Re-running the same rebuild updates the
current row in place, so it never duplicates or drops a row.
`test_a_rebuild_never_drops_a_prior_chain_row` covers both transitions.

The table was rewritten through `deterministic_json.canonical_bytes` and
re-pinned with comment 755. `table_version` stays 2 because this restores a row
inside the committed bump; it adds no new artifact version.

## 3. Current-chain readers and generated files

Making the tests read the current chain exposed that several live readers and
the chain-5 outputs still assumed chain-4:

- `backfill_module_profiles.py` derives the profile token from the current
  chain row instead of the retired `CHAIN_VERSION = 4` constant.
- `template_validate.py` discovers the current profile and T6 tokens from the
  table.
- `module_acoustics_v7.py` writes/checks the current acoustics path, cites the
  previous chain row as `supersedes`, and keeps its detached pin current.
- `template_module_contract.py` validates the current acoustics document.
- `version_table_bump.py` derives the old file-name token from the current
  path, so a chain file whose contract version and file token differ can still
  bump.
- `module_profile_t6.py` can build one T6 file from a specific profile path;
  the chain rebuild uses that, so a second rebuild is byte-idempotent.

The chain-5 T6 and consolidated metadata files were regenerated from the
current chain-5 profiles, T6 files and acoustics (`module_acoustics_v0.8.0.json`)
so the current chain is internally consistent. The missing detached pin for
`module_acoustics_v0.8.0.json` was written from the committed bytes. No catalog
snapshot, index or frozen file changed.

## 4. Verification

```
python3 -m pytest -q godot_walk/scripts
# 1867 passed, 5 skipped, 94 subtests passed

python3 godot_walk/scripts/version_table.py check
# exit 0, 27 entries, no failures, table_version 2

python3 godot_walk/scripts/module_chain_versions.py check
# exit 0, valid

python3 godot_walk/scripts/library_upgrade.py postcheck
# exit 0, version_table block exit_code 0
```

`ruff check` passes on every changed Python file.
