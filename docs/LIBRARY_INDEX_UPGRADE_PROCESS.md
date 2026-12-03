# A controlled version-upgrade process for library-index-bound artifacts

Status: **proposal for operator review, not implemented.**

Style: ASD-STE100. The sentences are short. One term has one meaning. There are
no idioms.

Issue: #291 (planning). Slice 2 is #292 (implementation). Slice 3 is #309 (kit
module refresh).
Related: #265, #282, #284, #285, #306, #307.
Date: 2026-11-23.

This document is the only deliverable of #291. It changes no code, no schema, no
catalog, no snapshot, no index, no map, no room and no ledger event.

## 0. Current version owner (2026-12-02, #295 phase 9)

The live version number of every versioned artifact now comes from
`godot_walk/room_catalog/version_table.json` (plan
`docs/GLOBAL_VERSION_TABLE_PLAN.md`). The table is the single source for a live
reader. `catalog.json` still owns `catalog_version`, and
`version_table.current_index()` derives the live index path from it.

The consistency check is:

```
python3 godot_walk/scripts/version_table.py check
```

`library_upgrade.py postcheck` carries the same `version_table` block and exits
1 on any check failure. A live script must not name a
`godot_psx_room_kit-<version>.json` index or a hardcoded catalog version. A
history builder reads a named historical index from the table
`history_readers[]`. The test `test_version_table.py` enforces these rules.

Phase 7 (#334) adds one wrapper and one opt-in hook:

```
godot_walk/scripts/check_versions.sh            # table, chain and literal scan
godot_walk/scripts/check_versions.sh --staged   # also guard staged versioned edits
godot_walk/scripts/install_version_hook.sh      # copy the opt-in pre-commit hook
```

The installer never writes to `.git/hooks` on its own and refuses to replace an
existing `pre-commit` hook unless `--force` is passed. A staged edit to a
versioned file must be recorded by a bump receipt or a pending bump. The hook
is local and is not versioned. No `.forgejo` job runs the Python checks.

Phase 10 (#335) adds two classes that do not bind to the catalog:

| Class | Rows | Bump |
|---|---|---|
| `runtime_layer` | Maze door, follower light, follower reverb, surface, exit, rewire, reroll, run save and run-save cache | When that runtime layer changes |
| `process_contract` | Open-scene coverage, scene category, operator label, operator preference, operator label status, seed review receipts, seed review workflow and picture seed review | When that contract changes |

The runtime modules keep their version literal. `version_table.py check` reads
the literal named by `version_field` and fails with `version_mismatch` when it
does not equal the table row.

Tools and policies are not entries. They are `excluded_classes[]` rows with a
reason and a `members[]` list of script and const pairs. A new version const in
a tracked family fails the check with `unclassified_version_const` until it has
a table row or a reasoned exclusion. A table-only change still moves
`table_version` and its pin:

```
python3 godot_walk/scripts/version_table.py bump --table --apply \
  --issue 335 --reason "..." --operator-comment 755
```

Read this document for the refresh and rollback process. Read the version table
for the current version.

## 1. Purpose

`godot_walk/room_catalog/catalog.json` has a version number. The live value is
`0.11.0`.

The system writes derived files. Each derived file records the hash of the
library index that was current when the system wrote it. The content is "bound"
to that index.

A change of the catalog version makes a new library index current. Every file
that records the old hash becomes stale. The system then refuses to use it.

The bump #282 (`0.10.0` to `0.11.0`) shows the problem. Appendix A gives the
measured facts. In short:

- All 15 source drafts, all 11 accepted source records, all 6 kit drafts, all 6
  kit accepted records, all 12 proposals and all 68 committed maps are stale.
- `propose-integrations` stops with `Derived draft is stale for the current
  library index`.
- `derive-module-metadata` stops with `Refusing to overwrite <path>: existing
  content differs from derived content`.
- No stage refreshes a file.

This plan defines one controlled process for a bump. The process has four parts:

1. A preflight check. It runs before the bump. It lists the files that will
   become stale.
2. A refresh rule. A refresh writes a new file. It never overwrites a logged
   file.
3. A postcheck. It runs after the bump. It proves that every file is current or
   deliberately pinned.
4. A rollback rule.

The process keeps the existing operator gates. It adds no new approval surface.

## 2. Terms

| Term | Meaning |
|---|---|
| Library index | The file `godot_walk/room_catalog/library_index/<catalog_id>-<catalog_version>.json`. |
| Catalog version | The value of `catalog_version` in `godot_walk/room_catalog/catalog.json`. |
| Current index | The newest library index whose `catalog_version` equals the catalog version. `current_index()` in `integration_preconditions.py` finds it. |
| Bump | A change of the catalog version that adds one new version. |
| Bound | A file is bound to an index when the file records the SHA-256 of that index. |
| Stale | A file is stale when its recorded index hash is not equal to the hash of the current index. |
| Refresh | The system writes a new versioned file that cites the current index. |
| Supersession record | A ledger event that cites the old file and the new file. It gives the path and the SHA-256 of each file, and the library index of each file. |
| Derived draft | The file `module_poetics_v1.json` in a room folder. |
| Accepted metadata | The file `module_poetics_v2.json` in a room folder. |
| Committed map | A file `gmap-<seed>-<generator_version>.json` in `godot_walk/room_catalog/generative_maps/`. |
| Ledger | The append-only file `godot_walk/source_library/sources/<source_id>/events.jsonl`. |
| Pinned | A file that stays bound to an older index on purpose. The pin register in section 9 records each pin. |
| Operator | The human who approves. The system never approves a decision. |

## 3. Decisions requested

1. Approve the inventory in section 4. It must be the complete list of file
   types that a bump affects.
2. Approve the refresh rule in section 5. A refresh writes a new path. It never
   edits a logged file.
3. Approve the file-name scheme in section 5.2 for refreshed drafts and
   refreshed accepted metadata.
4. Approve the event payloads in section 5.3. The refresh uses the existing
   event types `module_metadata_derived` and `module_metadata_accepted`.
5. Approve that `accept-module-metadata` is the only way to write refreshed
   accepted metadata. The refresh stage never writes accepted metadata.
6. Approve the operator-only list in section 6.
7. Approve the map rule in section 7. A new map needs a new `map_id`, because
   `map_id_for()` does not include the catalog version.
8. Approve the pin register `godot_walk/room_catalog/library_index_pins.json` and
   its schema in section 9.3.
9. Approve the preflight and postcheck command names, inputs and exit codes in
   sections 8 and 9.
10. Approve the rollback rule in section 10.
11. Decide the cell-size question in section 11.2. The operator authorised
    "a 0.11.0 map with larger cells" on 2026-11-22. The generator cannot make a
    larger cell without a code change.
12. Answer the open questions in section 13.

## 4. Inventory of bound artifacts

### 4.1 The binding fields

The system uses these exact field names. Do not rename them.

| Field | Where | Meaning |
|---|---|---|
| `library_index.path` | Draft, accepted metadata, map, map fill | Repository path of the named library index. |
| `library_index.sha256` | Draft, accepted metadata, map, map fill | SHA-256 of that index file. |
| `catalog_snapshot_sha256` | Draft, accepted metadata, proposal, ledger event | SHA-256 of the catalog snapshot. |
| `catalog_snapshot.path` | Map | Repository path of the catalog snapshot. |
| `catalog_snapshot.sha256` | Map | SHA-256 of the catalog snapshot. |
| `library_index_sha256` | Proposal, ledger event, `catalog_pair_admission_decision.json` | Flat SHA-256 of the index. |
| `library_index_path` | `catalog_pair_admission_decision.json` | Repository path of the index. Only the #282 record has this top-level field. |
| `library_index.metadata_records[]` | Map | List of `module_id`, `path`, `sha256` for the metadata the map used. |
| `module_metadata[]` | Map (`gmap-0.13.0` only) | The same list, at the top level. |
| `map_file.name`, `map_file.sha256` | Map fill | The map file this fill belongs to. |
| `scope[].path`, `scope[].sha256` | Operator approval receipt | The files the approval covers. |

The schema `module_poetics.schema.json` sets `additionalProperties: false` on
`library_index` and on `supersedes`. A refresh must not add a field to either
object.

### 4.2 The artifact types

| # | Artifact | Binding | Stale when | Who may refresh |
|---|---|---|---|---|
| 1 | Source derived draft `module_poetics_v1.json` | `library_index.path`, `library_index.sha256`, `catalog_snapshot_sha256`; ledger event `module_metadata_derived` repeats them as `library_index_path`, `library_index_sha256`, `catalog_snapshot_sha256` | `library_index.sha256` ≠ the current index hash, or the event hash ≠ the same value | Worker, with `refresh-module-metadata` |
| 2 | Kit draft `godot_walk/room_catalog/module_poetics/<module_id>-v<version>.json` | The same fields as #1 | The same test | Worker, with `refresh-kit` |
| 3 | Source accepted metadata `module_poetics_v2.json` | The same fields as #1, plus `supersedes.path` and `supersedes.sha256` (the draft it was built from); ledger event `module_metadata_accepted` records `path`, `sha256`, `supersedes` | `library_index.sha256` ≠ the current index hash | Operator only, by `accept-module-metadata` |
| 4 | Kit accepted metadata `<module_id>-v<version>.accepted.json` (the ledger that records it is row 17) | The same fields as #3 | The same test | Operator only, by `accept-kit` |
| 5 | Committed map `gmap-<seed>-<generator_version>.json` | `library_index.path`, `library_index.sha256`, `catalog_snapshot.path`, `catalog_snapshot.sha256`, plus `library_index.metadata_records[]` in 62 of 68 maps and `module_metadata[]` in 5 of 68 maps | `load_map()` finds a different index hash or a different snapshot hash | Nobody. Generate a new map (section 7) |
| 6 | Map fill `gmap-*.fill.json` | `map_file.name`, `map_file.sha256`, `library_index.path`, `library_index.sha256` | The map hash differs, or the index hash differs | Nobody. Generate it with the map |
| 7 | Map drawing `gmap-*.svg` | No field. The file records no hash | It is stale when it is not redrawn with the map. The system cannot detect this | Nobody. Draw it with the map |
| 8 | Catalog snapshot `catalog_snapshots/<catalog_id>-<version>.json` | The library index records `snapshot_path` and `snapshot_sha256` | Never. It is frozen at the bump | Nobody |
| 9 | Library index `library_index/<catalog_id>-<version>.json` | `catalog_version`, `snapshot_sha256` | Never. `write_deterministic()` refuses different content | Nobody |
| 10 | Live catalog `catalog.json` | No binding field | Not applicable. It is the root of the change | Operator only, by a versioned bump |
| 11 | Integration proposal `integration_proposals/<map_id>/<proposal_id>.json` | `library_index_sha256`, `catalog_snapshot_sha256`, `map_id`, `cell_id`, `module.module_id`, `module.version`; event `integration_proposal_recorded` cites `map_sha256` and each proposal `path` and `sha256` | The index hash differs, or the snapshot hash differs | Worker, by a new `propose-integrations` run. Old proposals are never edited |
| 12 | Operator approval receipt `operator_approval_receipts/issue-<n>.json` | `scope[].path`, `scope[].sha256`, `fields` | Never from a bump. A person can invalidate it by editing a file that it pins | Nobody |
| 13 | Hash pin files `*.sha256` (`contract_freeze_v1..v4`, `footstep_materials_v0.1.0`, `module_acoustics_v0.2.0`, `module_acoustics_v0.3.0`) | `<sha256>  <file name>` | Never from a bump | Nobody |
| 14 | Catalog admission evidence `catalog_admission_decision.json`, `catalog_pair_admission_decision.json`, `adaptation_*accepted*.json` | `catalog_version`, `catalog_snapshot_path`, `catalog_snapshot_sha256`, plus the cited decision hashes. The #282 `catalog_pair_admission_decision.json` also records `library_index_path` and `library_index_sha256`. | Never. It records a decision that was made in the past | Nobody |
| 15 | Evidence layout documents `godot_walk/evidence/**/layout_*.json` | `catalog_version`, `catalog_sha256` | Never. They are historical evidence | Nobody |
| 16 | Source ledger `events.jsonl` | No binding of its own. It records the binding of every artifact that it cites. The file is append-only | Never. The system never rewrites an event | Nobody |
| 17 | Kit metadata ledger `godot_walk/room_catalog/module_poetics/decisions.jsonl` | No binding of its own. It records the binding of every kit draft and kit accepted record that it cites. The file is append-only | Never. The system appends a record and never rewrites one | Nobody |

Rows 8, 9, 12, 13, 14, 15, 16 and 17 are frozen. A bump must not touch them. A
refresh must not touch them. A refresh does append one record to the source
ledger (row 16) or to the kit metadata ledger (row 17), because the ledger is the
supersession record of the refresh.

### 4.3 Measured counts at catalog `0.11.0`

| Artifact | Files | Current | Stale |
|---|---|---|---|
| Source derived drafts | 15 | 0 | 15 |
| Source accepted metadata | 11 | 0 | 11 |
| Kit drafts | 6 | 0 | 6 |
| Kit accepted metadata | 6 | 0 | 6 |
| Committed maps | 68 | 0 | 68 |
| Map fill files | 68 | 0 | 68 |
| Map drawings | 68 | Unknown | Unknown |
| Integration proposals | 12 | 0 | 12 |
| Catalog snapshots | 11 | Frozen | 0 |
| Library indices | 7 | 1 | 0 (6 are superseded, not stale) |

The draft bindings are 5 at `0.5.0`, 6 at `0.6.0`, and 1 each at `0.7.0`,
`0.8.0`, `0.9.0` and `0.10.0`. The accepted records are 5 at `0.5.0` and 6 at
`0.6.0`. The kit files, the proposals and the maps are all at `0.5.0`.

#309 measured the six kit drafts after the same bump. Five re-derive with an
empty `content_changed`. `godot_source_textured_large_room_v1` changes
`ports.tested_sockets` and `ports.untested_sockets`, because the #282 pair made
its `hall_end` socket tested. The refresh stage records both fields (rule
5.1.6).

## 5. Refresh rule: supersede, never overwrite

### 5.1 The rule

1. The system must never edit a logged file. The system must never delete a
   logged file.
2. To refresh a file, the system writes a new file at a new path.
3. The new path must contain the catalog version. The file name then shows the
   binding.
4. The system appends one ledger event. The event cites the old file and the new
   file. It gives the path, the SHA-256 and the library index of each file.
5. The newest event decides. `derived_event()` and `accepted_event()` return the
   last matching event. No change to the reader is necessary.
6. The event must list every content field that changed, in `content_changed`.
   A catalog change can change a content field. Example: a new tested socket
   changes `ports.tested_sockets`.
7. The operator must read `content_changed` before the operator accepts the new
   record.
8. A refresh must not change a content field that the catalog change does not
   explain. If such a change appears, the stage must stop and report it.

Why the rule must be strict: five parts of the repository detect a changed file
by its hash.

- `integration_artifact_citations.py` reports `<source_id>: <event> cites
  <path> but its bytes changed`.
- `integration_preconditions._accepted_draft()` reports `Accepted metadata
  changed after it was logged`.
- Map `library_index.metadata_records[]` pins each metadata file by `path` and
  `sha256`. A changed `module_poetics_v2.json` breaks every map that pins it.
- Operator approval receipts pin files by `path` and `sha256`.
- The hash pin files `.sha256` pin frozen files.

A new path keeps all five checks valid. An edit breaks at least one of them.

### 5.2 File names

| Artifact | Current name | Proposed name after a refresh |
|---|---|---|
| Source draft | `module_poetics_v1.json` | `module_poetics_v1.<catalog_version>.json` |
| Source accepted metadata | `module_poetics_v2.json` | `module_poetics_v2.<catalog_version>.json` |
| Kit draft | `<module_id>-v<version>.json` | `<module_id>-v<version>.<catalog_version>.json` |
| Kit accepted metadata | `<module_id>-v<version>.accepted.json` | `<module_id>-v<version>.<catalog_version>.accepted.json` |

Example: `module_poetics_v1.0.11.0.json` and `module_poetics_v2.0.11.0.json`.

Rules for the names:

- The name `module_poetics_v2.json` stays reserved for the first accepted
  record. The new name must never be equal to it.
- `integration_artifact_citations.py` checks the exact pattern
  `*/module_poetics_v2.json`. Slice 2 must extend the check to
  `*/module_poetics_v2.*.json`, and must add the two new draft patterns.
- `draft_path()` returns a fixed name. `versioned_draft_path()` returns the
  versioned name. Both live in `module_poetics_paths.py`, because the accept
  path, the refresh stages and the newest-only lookup all need them.

The stage that writes the versioned draft is `refresh-module-metadata` for a
source room and `refresh-kit` for an authored kit module. Both stages keep the
old bytes and append one supersession record. The operator accepts the refreshed
draft with `accept-module-metadata` (source room) or `accept-kit` (kit module).
`accept-kit` reads the versioned kit draft for the catalog version when it
exists. It never falls back to the fixed `-v1.json` draft after a refresh, so a
stale record can never be accepted by downgrade.

`module_poetics.py validate --index <index>` follows the same newest-only rule.
For each indexed module it reads the versioned draft whose name contains the
index's `catalog_version`; only when that file is absent does it read the fixed
first-draft name. The resolved record must still cite the requested index path,
index SHA-256 and catalog snapshot SHA-256, so a fixed draft bound to another
index fails instead of silently passing. A symlinked draft and two indexed
modules that resolve to one draft path are reported as errors. This keeps every
old index bound to its own drafts while the current index reads the refreshed
records (#317).

### 5.3 Event payloads

Draft refresh. Event type: `module_metadata_derived`. The type stays the same.
`derived_event()` already reads this type, so `verified_draft()` needs no change.
The nested `supersedes` object uses the same key names as the top-level fields.
One reader can then read both levels in the same way.

```json
{
  "module_id": "video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1",
  "version": 1,
  "draft_path": "godot_walk/source_library/sources/video-102caf53423018b7/rooms/chevron-corridor-v2-north-south-socket/module_poetics_v1.0.11.0.json",
  "draft_sha256": "<sha256 of the new draft>",
  "library_index_path": "godot_walk/room_catalog/library_index/godot_psx_room_kit-0.11.0.json",
  "library_index_sha256": "<sha256 of the 0.11.0 index>",
  "catalog_snapshot_sha256": "<sha256 of the 0.11.0 snapshot>",
  "supersedes": {
    "draft_path": "godot_walk/source_library/sources/video-102caf53423018b7/rooms/chevron-corridor-v2-north-south-socket/module_poetics_v1.json",
    "draft_sha256": "<sha256 of the old draft>",
    "library_index_path": "godot_walk/room_catalog/library_index/godot_psx_room_kit-0.7.0.json",
    "library_index_sha256": "<sha256 of the 0.7.0 index>"
  },
  "content_changed": ["ports.tested_sockets"],
  "reason": "Refresh for catalog 0.11.0. The #282 bump made the north socket tested."
}
```

Accepted metadata refresh. Event type: `module_metadata_accepted`. The existing
`supersedes` key keeps its meaning: the draft that the record was built from. The
old accepted record goes under a new key, `supersedes_accepted`. This avoids a
name collision with the existing payload.

```json
{
  "module_id": "video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1",
  "version": 1,
  "path": "godot_walk/source_library/sources/video-102caf53423018b7/rooms/chevron-corridor-v2-north-south-socket/module_poetics_v2.0.11.0.json",
  "sha256": "<sha256 of the new accepted record>",
  "reason": "<operator reason>",
  "supersedes": {
    "path": "godot_walk/source_library/sources/video-102caf53423018b7/rooms/chevron-corridor-v2-north-south-socket/module_poetics_v1.0.11.0.json",
    "sha256": "<sha256 of the refreshed draft>"
  },
  "supersedes_accepted": {
    "path": "godot_walk/source_library/sources/video-102caf53423018b7/rooms/chevron-corridor-v2-north-south-socket/module_poetics_v2.json",
    "sha256": "<sha256 of the old accepted record>",
    "library_index_path": "godot_walk/room_catalog/library_index/godot_psx_room_kit-0.6.0.json",
    "library_index_sha256": "<sha256 of the 0.6.0 index>"
  },
  "content_changed": ["ports.tested_sockets"]
}
```

Kit draft refresh (#309). The kit metadata ledger
`godot_walk/room_catalog/module_poetics/decisions.jsonl` is the kit equivalent of
the source ledger. One record is one flat JSON object. `event_type` uses the same
two type names. The first kit refresh supersedes the fixed `-v1.json` draft that
no earlier record cited. A legacy `accept-kit` line has no `event_type`; the
loader reads it as `module_metadata_accepted`.

```json
{
  "event_type": "module_metadata_derived",
  "module_id": "godot_early_pocket_single_west_v1",
  "version": 1,
  "draft_path": "godot_walk/room_catalog/module_poetics/godot_early_pocket_single_west_v1-v1.0.11.0.json",
  "draft_sha256": "<sha256 of the new draft>",
  "library_index_path": "godot_walk/room_catalog/library_index/godot_psx_room_kit-0.11.0.json",
  "library_index_sha256": "<sha256 of the 0.11.0 index>",
  "catalog_snapshot_sha256": "<sha256 of the 0.11.0 snapshot>",
  "supersedes": {
    "draft_path": "godot_walk/room_catalog/module_poetics/godot_early_pocket_single_west_v1-v1.json",
    "draft_sha256": "<sha256 of the old draft>",
    "library_index_path": "godot_walk/room_catalog/library_index/godot_psx_room_kit-0.5.0.json",
    "library_index_sha256": "<sha256 of the 0.5.0 index>"
  },
  "content_changed": [],
  "reason": "<worker reason>"
}
```

Kit accepted metadata. `accept-kit` appends the same flat record with
`event_type: "module_metadata_accepted"`, the accepted `path` and `sha256`, and
`supersedes_accepted` when a prior accepted record exists. The old accepted
record keeps its bytes.

### 5.4 The order of a refresh

1. Preflight passes (section 8).
2. The operator makes the bump. The system writes the new snapshot and the new
   index.
3. The worker runs the new refresh stage for one room or one kit module. It
   writes the versioned draft and appends the `module_metadata_derived` record.
   The command is `refresh-module-metadata <source_id> --room-id <room>` for a
   source room and `refresh-kit --module-id <module_id>` for a kit module.
4. The operator runs `accept-module-metadata` for a source room, or `accept-kit`
   for a kit module. It writes the versioned accepted record and appends the
   `module_metadata_accepted` record.
5. The worker runs `propose-integrations` with a map that cites the current
   index.
6. The operator runs `decide-integration`.
7. The worker runs the postcheck (section 9).

A room that stays `keep_standalone` stops after step 4.

## 6. Operator-only steps

These steps stay operator-only. The system must refuse them without an operator
approval that cites an issue comment.

| Step | Command or field | Why |
|---|---|---|
| Accept module metadata | `accept-module-metadata` | Writes the authoritative record that proposals use |
| Accept kit metadata | `accept-kit` | Writes the kit accepted record and its ledger record |
| Decide an integration | `decide-integration` | Records an operator choice. `plan_decide()` already refuses a missing choice or reason |
| Change `layout_eligible` | `catalog.json` module field | Changes which modules may be placed. It is a catalog change and needs a new catalog version |
| Change `registration_accepted` | `catalog.json` top-level field | Approves the visual and scale registration of the whole kit |
| Change `scale_calibrated` | `catalog.json` top-level field | Approves real-world scale |
| Bump the catalog | `catalog_version` | The root of the change |
| Edit the pin register | `library_index_pins.json` | Decides that a stale file stays stale |
| Roll back a bump | `catalog.json` | Reverses a decision |

The first two already carry "Operator only" in their `--help` text. The rest are
catalog edits. No stage writes `catalog.json` for a bump. The #282 worker made
the edit by hand, and the operator approved it in comment 697.

A worker may not do any of these steps, even when a test passes.

## 7. Map rule

1. An old map stays valid for its own index. Its `library_index.sha256` and
   `catalog_snapshot.sha256` still name the index and the snapshot that it used.
   The files that it names are frozen, so the map stays correct.
2. The system must never edit a map. The system must never rebind a map by
   changing `library_index`.
3. A map is rebound only by generating a new map. The generator is
   `godot_walk/scripts/generative_map.py`. It writes the map, the fill file and,
   with `--svg`, the drawing.
4. `load_map()` must keep its refusal. A map that cites another index is not
   usable by `propose-integrations`. This refusal is correct. It is the reason
   that #284 stopped.
5. A new map must have a new `map_id`. `map_id_for(seed, version)` returns
   `gmap-<seed>-<version>` and does not include the catalog version. A
   regeneration with the same seed and the same generator version produces the
   same file name. `plan_write()` then refuses the write, because the bytes
   differ. Measured: the bytes always differ, because `library_index.sha256`
   differs.
6. The operator must choose one of these options for the new `map_id`:
   - a new seed for the new map. The old seed and the old map stay.
   - a change to `map_id_for()` so that the name includes the catalog version.
     This is a code change and needs its own test.
7. Old maps stay in `godot_walk/room_catalog/generative_maps/`. The system must
   not delete them.
8. A map that is not current is not "stale" in the sense of section 2. It is
   "for an older index". The postcheck reports it in its own group.

### 7.1 Validating a committed map (#307)

A committed map is immutable history, so validation reads the library view the
map was built from, not the live one:

1. `gmap_validate._load_library_for_validation()` calls
   `gmap_library.load_pinned_library(document)`. That function verifies the
   index named by `library_index.path` and builds every module from the record
   the map lists in `library_index.metadata_records` (`{module_id, path,
   sha256}`), not from the newest accepted record the live library reads.
2. A cell whose `metadata_record` differs from the pinned record still fails
   with `stale_metadata_record`. So does a pinned record whose hash no longer
   matches (`check_records`), a module cell the map did not pin, and an altered
   library index (`stale_index_hash`).
3. The newest-only rule of #304 is unchanged for generation:
   `gmap_library.load_library()` and
   `module_metadata_lookup.resolve_accepted_metadata()` still read only the
   newest accepted record for the catalog version of the index in use, with no
   fallback to an older catalog version and no fallback to a v1 draft.
   `generative_map.generate()`, `gmap_build` and every other generator path use
   `load_library()`.
4. A newly generated map pins the records generation resolved, so a map that is
   valid when written stays valid when the library is upgraded. A library
   upgrade never rewrites a map and never invalidates one for being bound to its
   own index.

## 8. Preflight check, before a bump

Command (proposed for slice 2):

```
python3 godot_walk/scripts/library_upgrade.py preflight \
  --candidate <path to the proposed catalog.json>
```

The command reads the candidate catalog and the live catalog. It changes no
existing file. It writes one new report file (section 8.3) and prints the same
JSON to standard output.

### 8.1 What the preflight computes

1. It builds the candidate index in memory, with
   `library_index.build_index_document()`. It hashes the canonical bytes with
   `canonical_bytes()` and `sha256_bytes()`. This is the exact index hash that
   `build_index()` will write.
2. It lists every artifact in the classes of section 4.2.
3. It groups the artifacts:
   - `will_become_stale`: the file is bound to the current index hash.
   - `already_stale`: the file is bound to an older index hash.
   - `frozen`: the file is one of rows 8, 9, 12, 13, 14, 15 or 16.
   - `unbound`: the file has no binding field.
4. It reports the candidate diff: the version change, the module count change,
   the pair count change and the changed catalog fields.
5. It reports the seals that will break. A seal is a hash pin, an approval
   receipt, a map `metadata_records[]` entry or a ledger citation that names a
   file whose bytes would change. A correct refresh changes no seal, because it
   writes a new path.
6. It names the stage that binds each stale class to the index in use. The
   worker stages are `refresh-module-metadata` for a source draft and
   `refresh-kit` for a kit draft. The operator stages are
   `accept-module-metadata` and `accept-kit`.

### 8.2 Exit codes

| Code | Meaning |
|---|---|
| 0 | The report is complete. No hazard. The bump may proceed. |
| 1 | A hazard exists. The bump must not proceed. |
| 2 | The input is not valid. Example: the candidate is not a catalog. |

The hazards are:

1. The candidate version equals the current version.
2. A snapshot or an index already exists for the candidate version with
   different bytes.
3. A file in the pin register is missing, or its hash changed.
4. A seal names a file whose bytes the bump would change.
5. The candidate removes a module, a socket or a connector pair that a frozen
   artifact cites.

### 8.3 The report

The preflight writes its report to
`godot_walk/evidence/<date>-issue-<n>-library-upgrade/PREFLIGHT.json`. It uses
`write_deterministic()`, so it never overwrites a different report. The operator
attaches the report to the issue before the bump.

## 9. Postcheck, after a bump

Command (proposed for slice 2):

```
python3 godot_walk/scripts/library_upgrade.py postcheck \
  [--pins godot_walk/room_catalog/library_index_pins.json]
```

### 9.1 What the postcheck proves

For every artifact in the classes of section 4.2, the postcheck must show one of
these states:

| State | Test |
|---|---|
| `current` | The recorded index hash equals `sha256_file(current_index)`. |
| `pinned` | The file appears in the pin register with the same path, the same SHA-256 and a reason. |
| `frozen` | The file is one of rows 8, 9, 12, 13, 14, 15, 16 or 17. |
| `for_older_index` | A map, section 7, or an integration proposal, section 9.4. Section 7 says an old map stays valid for its own index, and section 9.4 says a proposal stays valid while the index it cites is present and unchanged. The postcheck lists them, and does not fail on them. |
| `superseded` | A draft or an accepted record that a newer record of the same type names in `supersedes` or `supersedes_accepted`, when the newest target is `current`. The old bytes stay on disk and no stage reads them (#292 gap 2, extended to kit modules by #309). |

The postcheck must also prove the seals:

1. Every `*.sha256` file still matches its target.
2. Every operator approval receipt still matches every `scope[]` entry.
3. Every map `metadata_records[]` and `module_metadata[]` entry still matches.
4. Every ledger citation with a hash still matches. The source ledgers and the
   kit metadata ledger are both checked.
5. `validate_decision_event_coverage()` passes.
6. `register_video_sources.py validate` passes.

### 9.2 Exit codes

| Code | Meaning |
|---|---|
| 0 | Every artifact is current, pinned, frozen, superseded or for an older index. Every seal holds. |
| 1 | At least one artifact is stale and not pinned, or one seal is broken. The report names each one. |
| 2 | The current index is missing or invalid. |

### 9.3 The pin register

Path: `godot_walk/room_catalog/library_index_pins.json`. A new file, not
implemented in this slice.

```json
{
  "schema_version": 1,
  "pins": [
    {
      "path": "godot_walk/source_library/sources/<source_id>/rooms/<room_id>/module_poetics_v2.json",
      "sha256": "<sha256>",
      "library_index_sha256": "<sha256 of the index it is bound to>",
      "reason": "The operator decided this room stays standalone (#172, #174).",
      "issue": 291,
      "approved_by": "operator",
      "date": "2026-11-23"
    }
  ]
}
```

Rules for the register:

1. A pin needs a reason and an issue number.
2. A pin is an operator decision (section 6).
3. A pin must not cover an artifact that `propose-integrations` needs for a
   planned integration. A pinned draft blocks that room.
4. The register is itself hash-pinned in the postcheck report, so a later change
   is visible.
5. A pin does not change any artifact. It only records a decision.

### 9.4 Immutable history: integration proposals (#307)

An `integration_proposals/<map>/*.json` file is a decided record, not a view of
the live library, so the postcheck reports it as `for_older_index` rather than
a failure when all of these hold:

1. its `library_index_sha256` is not the current index hash;
2. that index file is present under `godot_walk/room_catalog/library_index/`
   and still hashes to `library_index_sha256`;
3. the map named by its `map_id` exists and is bound to the same
   `library_index.sha256` and `catalog_snapshot.sha256`.

`INTEGRATION_PROPOSAL` is listed in
`library_upgrade_inventory.IMMUTABLE_HISTORY_CLASSES` for this reason. An
unknown, missing or altered cited index still fails. A proposal whose map is
missing or bound to another index or snapshot still fails. A proposal that
cites the current index and names an intact map is `current`. Nothing is
edited and no pin is written.

## 10. Rollback rule

### 10.1 Roll back a bump

1. The system must not edit `catalog.json` back to an old version number. A
   version number must never have two different contents. The index file name is
   fixed for a version: `index_file_name()` returns
   `<catalog_id>-<catalog_version>.json`. `write_deterministic()` refuses to
   write different bytes at that name. A second snapshot for the same version
   therefore cannot get its own index. `current_index()` then fails closed: it
   finds no matching index, or it finds the old index and
   `load_verified_index()` reports `Snapshot hash changed since indexing`.
2. To roll back, the operator writes a new version whose content equals the last
   good content. Example: `0.12.0` with the content of `0.10.0`. The system then
   writes snapshot `0.12.0` and index `0.12.0`.
3. The old files stay. The system must not delete `0.10.0` or `0.11.0`.
4. The operator writes an evidence report. The report cites the reason and the
   issue comment.
5. Files that were refreshed for `0.11.0` become bound to an older index after
   the rollback. They are not edited. A later refresh supersedes them.

### 10.2 Roll back a refresh

1. The system cannot roll back a refresh by deletion. The ledger is append-only,
   and the old file stays.
2. If the operator rejects a refreshed record, the operator records the
   rejection. The worker then refreshes again against the current index, and the
   new event supersedes the rejected one.
3. The postcheck reports the rejected file as `stale`. The pin register must not
   hide it. The reason is that a rejected file is not a deliberate pin.
4. The system must keep the supersession chain. A reader can follow
   `supersedes` and `supersedes_accepted` back to the first record.

## 11. Versioning

### 11.1 The rules

1. `catalog_version` is a string in `catalog.json`. No schema limits its format.
   The repository uses `MAJOR.MINOR.PATCH`.
2. One bump adds exactly one new version, one new snapshot and one new index.
3. A version, a snapshot and an index are immutable after the commit. The
   checksum file or the `snapshot_sha256` field proves this.
4. A file name that contains a catalog version is immutable after the commit.
5. The system never rewrites an event. The sequence numbers must stay contiguous.
6. Analysis groups artifacts by the index they cite. It must not mix two indices
   in one comparison.
7. The current index is always the newest index whose version equals the live
   version. Exactly one index may exist for one version.

### 11.2 The cell-size question

The operator authorised "a 0.11.0 map with larger cells" on 2026-11-22. The
current generator cannot do this.

- `gmap_build.py:221` sets `lattice.unit_m` to the constant `1.0`. There is no
  command-line option.
- The largest cell in every committed map is 16 x 16 m.
- The six footprint bounding boxes in #284 run from 10 x 24 m to 20 x 16 m.
  Every one is larger than 16 x 16 m in at least one direction.
- A larger cell needs a code change to `unit_m` or to the shape stages. That
  change is not part of this slice.

The operator must choose:

1. Approve a generator change that makes larger cells. It needs its own issue,
   its own tests and a new `generator_version`.
2. Or accept that these six rooms stay `keep_standalone` under the current
   generator.
3. Or approve smaller room variants.

## 12. Quality check

Before the postcheck may declare a bump complete, a person checks these points.

1. Run the preflight on the candidate catalog. Keep the report.
2. Confirm that the preflight exit code is 0.
3. Make the bump. Confirm that the commit adds exactly one snapshot and one
   index, and changes no other frozen file.
4. Refresh one room. Confirm three points. The old draft is byte-identical. The
   new draft exists at a new path. The new event cites both hashes and both
   indices.
5. Run the postcheck. Confirm that each artifact is `current`, `pinned`, `frozen`
   or a map for an older index.
6. Confirm that `content_changed` is empty, or that the operator approved each
   entry.
7. Confirm that the full test suite passes and that
   `register_video_sources.py validate` returns `{"valid": true}`.

The quality check must fail closed. A missing report, a missing pin reason or a
missing operator approval stops the bump.

## 13. Phases and the tests for slice 2

Slice 2 is #292. It implements the process. It writes no map and no catalog bump.

### 13.1 Phases

| Phase | Work | Done when |
|---|---|---|
| 0 | Add `library_index_pins.json` and its schema. | The loader rejects a pin without a reason, an issue or `approved_by`. |
| 1 | Add `library_upgrade.py preflight`. | The report lists every class. The command writes no repository file except its report. Exit codes follow section 8.2. |
| 2 | Add `library_upgrade.py postcheck`. | Exit 1 on one unpinned stale draft. Exit 0 when the same draft is pinned. |
| 3 | Add the refresh stage for drafts: `refresh-module-metadata`. | It writes a versioned draft. It appends one `module_metadata_derived` event with `supersedes` and `content_changed`. A second run changes nothing. |
| 4 | Extend `accept-module-metadata` for a refreshed draft. | It writes `module_poetics_v2.<catalog_version>.json` and appends `supersedes_accepted`. Old bytes are unchanged. |
| 5 | Extend `integration_artifact_citations.py`. | It checks the versioned draft and accepted names. |
| 6 | Add the `map_id` decision from section 7.6. | Either a new-seed rule with a test, or `map_id_for()` includes the catalog version. |
| 7 | Run the process on one real room. | The postcheck passes for that room, and the report is in `godot_walk/evidence/`. |
| 8 | #309: add the kit refresh stage and the kit ledger rules. | `refresh-kit` writes a versioned kit draft and one ledger record. `accept-kit` reads the newest kit draft and writes `supersedes_accepted`. The postcheck reports a superseded kit draft as `superseded`, not stale. |

Phases 1 and 2 need no schema change. Phases 3 and 4 reuse the existing event
types. Phase 5 must land in the same commit as phase 4, or the citation check
will ignore the new accepted name.

### 13.2 The exact tests for slice 2

New file `godot_walk/scripts/test_library_upgrade.py`:

| Test | What it proves |
|---|---|
| `test_preflight_lists_will_become_stale_and_already_stale` | The report separates the two groups, and every class in section 4.2 is present. |
| `test_preflight_computes_the_future_index_hash` | The hash equals `sha256_file()` of the index that `build_index()` writes for the same candidate. |
| `test_preflight_writes_no_repository_file` | A full tree hash before and after the call is equal, except the report path. |
| `test_preflight_fails_when_the_candidate_version_is_already_used` | Exit 1, and the report names the version. |
| `test_preflight_fails_when_a_pin_hash_changed` | Exit 1, and the report names the pin. |
| `test_preflight_reports_a_removed_connector_pair` | Exit 1 when the candidate removes a pair that a frozen artifact cites. |
| `test_postcheck_passes_when_every_artifact_is_current_or_pinned` | Exit 0 on the ideal tree. |
| `test_postcheck_fails_on_one_unpinned_stale_draft` | Exit 1, and the report names the exact path. |
| `test_postcheck_reports_an_old_map_as_for_older_index` | An old map does not fail the postcheck. |
| `test_postcheck_fails_when_a_sha256_pin_file_disagrees` | Exit 1, and the report names the pin file. |
| `test_postcheck_fails_when_an_approval_receipt_scope_hash_changed` | Exit 1. |
| `test_pin_register_rejects_a_pin_without_a_reason` | The loader raises. |
| `test_pin_register_rejects_a_pin_without_an_issue` | The loader raises. |
| `test_pin_register_rejects_a_pin_with_a_wrong_sha256` | The loader raises, or the postcheck reports the pin as broken. |
| `test_refresh_writes_a_versioned_draft` | The new path contains the catalog version. |
| `test_refresh_keeps_the_old_draft_bytes` | The old file hash is unchanged. |
| `test_refresh_logs_one_supersession_record_with_both_hashes_and_both_indices` | The event payload has the four hashes and the two index paths. |
| `test_refresh_is_idempotent` | A second run adds no event and changes no file. |
| `test_refresh_refuses_to_write_through_a_symlink` | `DeterministicWriteError` is raised. |
| `test_refresh_stops_when_the_module_is_not_in_the_current_index` | `WorkflowGateError` is raised. |
| `test_refresh_records_content_changed_for_a_new_tested_socket` | `content_changed` equals `["ports.tested_sockets"]`. |
| `test_verified_draft_uses_the_newest_derived_event` | After a refresh, `verified_draft()` accepts the new draft against the current index. |
| `test_verified_draft_still_rejects_the_old_draft` | Before a refresh, the old draft raises the stale error. |
| `test_accept_after_refresh_writes_the_versioned_accepted_path` | The new path exists. |
| `test_accept_after_refresh_keeps_the_old_accepted_bytes` | The old `module_poetics_v2.json` hash is unchanged. |
| `test_accept_after_refresh_records_supersedes_accepted` | The event has both hashes and both indices. |
| `test_citation_checker_flags_an_uncited_versioned_accepted_file` | `SourceLibraryError` names the path. |
| `test_citation_checker_flags_a_versioned_accepted_file_whose_bytes_changed` | The message contains `bytes changed`. |
| `test_citation_checker_still_accepts_the_first_accepted_record` | No regression for `module_poetics_v2.json`. |
| `test_propose_after_refresh_and_accept_uses_the_current_map` | A proposal is written, and its `library_index_sha256` equals the current index hash. |
| `test_propose_still_rejects_a_map_bound_to_an_older_index` | `WorkflowGateError` contains `stale hash`. |
| `test_map_generation_refuses_a_rebound_seed` | The same seed and generator version against a new index raises `DeterministicWriteError`. |
| `test_map_generation_with_a_new_seed_binds_the_current_index` | The new map cites the current index. |

Additions to `godot_walk/scripts/test_module_integration_stages.py`:

| Test | What it proves |
|---|---|
| `test_status_offers_refresh_when_the_draft_is_stale` | `available_stages()` returns the refresh stage, not `propose-integrations`. |
| `test_status_hides_refresh_when_the_draft_is_current` | The refresh stage is absent. |
| `test_decide_is_unchanged_by_a_refresh` | The operator gate still requires a recorded proposal with a matching hash. |

#309 kit-module additions to `godot_walk/scripts/test_library_upgrade.py`:

| Test | What it proves |
|---|---|
| `test_preflight_lists_a_kit_draft_and_its_refresh_stage` | The preflight lists a stale kit draft and names `refresh-kit` and `accept-kit`. |
| `test_refresh_kit_writes_a_versioned_draft` | The new kit path contains the catalog version and cites the index in use. |
| `test_refresh_kit_keeps_the_old_draft_bytes` | The fixed `-v1.json` draft is byte-identical after the refresh. |
| `test_refresh_kit_logs_one_supersession_record_with_both_hashes_and_both_indices` | One ledger record cites both files, both hashes and both indices. |
| `test_refresh_kit_is_idempotent` | A second run adds no record and changes no file. |
| `test_refresh_kit_after_a_second_bump_follows_the_chain` | A second refresh supersedes the first refreshed draft, and the postcheck follows the chain to the newest path. |
| `test_refresh_kit_refuses_a_source_module` | A source module needs the runner refresh stage. |
| `test_refresh_kit_stops_when_the_module_is_not_in_the_current_index` | A removed kit module cannot be refreshed. |
| `test_refresh_kit_records_content_changed_when_a_socket_becomes_tested` | The kit refresh records both port lists, like the source refresh. |
| `test_refresh_kit_refuses_a_draft_that_does_not_match_its_recorded_index` | A hand-edited draft is not refreshed. |
| `test_postcheck_reports_a_superseded_kit_draft_as_superseded` | The old kit draft is history, not a failure. |
| `test_accept_kit_after_refresh_writes_the_versioned_accepted_path` | `accept-kit` writes the versioned accepted name. |
| `test_accept_kit_after_refresh_records_supersedes_accepted` | The ledger record cites the old accepted record, and its bytes do not change. |
| `test_postcheck_reports_a_superseded_kit_accepted_record` | After the operator accepts, the old kit accepted record is `superseded` and the new one is `current`. |
| `test_accept_kit_after_a_second_bump_refuses_without_a_new_refresh` | No downgrade to an older draft. |
| `test_accept_kit_refuses_a_versioned_draft_that_is_not_logged` | An unlogged versioned draft is refused. |
| `test_postcheck_fails_when_a_kit_ledger_citation_changed` | A kit ledger citation is a seal. |

### 13.3 The exact commands

```
cd godot_walk/scripts
python3 -m pytest -q test_library_upgrade.py test_module_integration_stages.py test_library_index.py test_module_poetics.py
```

```
timeout 900 python3 -m pytest -q godot_walk/scripts
```

```
python3 godot_walk/scripts/register_video_sources.py validate
```

```
ruff check godot_walk/scripts
```

The pass conditions:

1. The new tests pass.
2. The full suite passes. The baseline is 1606 passed and 5 skipped.
3. `validate` returns `{"valid": true, "registered_count": 13}`.
4. `ruff check` reports no finding that is not in the baseline. The baseline on
   2026-11-23 is 129 findings, mostly `E402`. The worker must record the
   baseline before the change.
5. The postcheck exits 0 on the live repository, or exits 1 with a report that
   names only deliberate work for #292.

## 14. Open questions

1. Who approves a pin: the operator only, or any reviewer?
2. Must a refresh of accepted metadata always follow a refresh of the draft, or
   may the operator accept the first draft again?
3. Does a refresh need a single issue per room, or one issue per bump?
4. Must the preflight run on every bump, including a patch bump with no module
   change?
5. Does the system need a `pinned` state inside the artifact, or is the external
   register sufficient?
6. For a rebound map, does the operator prefer a new seed or a change to
   `map_id_for()`?
7. Does the 16 x 16 m cell limit in section 11.2 get its own issue, or does it
   stay in #285?
8. May an old map be deleted after every current proposal cites a newer map?
   This plan says no.
9. Does the postcheck run in CI, or only by hand before a commit?

## 15. Kit module refresh (#309)

Appendix A counts six authored kit drafts and six kit accepted records. Before
#309 no stage refreshed a kit file: `refresh-module-metadata` needs a source room
and `accept-module-metadata` needs a source room, so a catalog bump left the kit
records stale and unusable under the newest-only lookup of #304.

#309 adds the kit equivalent of the section 5 refresh:

| Item | Where |
|---|---|
| Kit draft refresh stage | `godot_walk/scripts/kit_metadata_refresh.py`, `module_poetics.py refresh-kit` |
| Kit metadata ledger loader and append | `godot_walk/scripts/kit_metadata_ledger.py` |
| Newest-only kit draft selection and `supersedes_accepted` | `module_metadata_accept.py` |
| Kit ledger class, frozen state and citation seals | `library_upgrade_inventory.py` |
| Kit supersession in the postcheck | `library_upgrade.py` |
| Versioned kit draft and accepted names shared by both paths | `godot_walk/scripts/module_poetics_paths.py` |

The command is:

```
python3 godot_walk/scripts/module_poetics.py refresh-kit \
  --index godot_walk/room_catalog/library_index/<catalog_id>-<version>.json \
  --module-id <module_id> \
  --reason "<reason>"
```

The rules:

1. The stage derives the module from the index in use. It writes
   `<module_id>-v<version>.<catalog_version>.json` and keeps the old draft bytes.
2. It appends one `module_metadata_derived` record to
   `godot_walk/room_catalog/module_poetics/decisions.jsonl`. The record cites both
   files, both hashes and both indices.
3. It refuses a content change that the catalog change does not explain. A new
   tested socket is explained, so `content_changed` lists both port lists.
4. A second run is idempotent: the newest draft already cites the index in use.
5. `accept-kit` reads the versioned draft for the catalog version when it exists.
   It never downgrades to the fixed `-v1.json` draft. It writes
   `<module_id>-v<version>.<catalog_version>.accepted.json`, appends a
   `module_metadata_accepted` record and, after a prior accepted record, records
   `supersedes_accepted` and `content_changed`.
6. The postcheck reports the old draft and the old accepted record as
   `superseded` when the newest target is `current`. The newest-only reader of
   #304 is unchanged: it reads the versioned accepted name for the catalog
   version and never an older record.
7. No catalog, snapshot, index, map, fill, drawing, shape room or accepted record
   is written by the refresh stage. The operator accepts with `accept-kit`.

The carry-over values are copied unchanged from each module's current accepted
kit record. `godot_walk/evidence/2026-11-25-issue-309/accept_kit_carry_over.sh`
holds the six commands. The worker did not run them.

## 16. Widening the template contract to twelve modules (#308)

Chevron v2 (`video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1`)
was admitted in catalog `0.11.0` but had no module profile, surface palette, T6
overlay or measured acoustic record. #306 could only commit a
`module-metadata-map-projection-0.1.0` file for it and the map template read
that projection alongside the strict records.

#308 measured the module and widened the contract. The change follows section 5:
new files and versions only, no pinned file edited.

| Item | Before | After |
|---|---|---|
| Module count | 11 | 12 |
| Module profile | none | `godot_walk/source_library/sources/video-102caf53423018b7/rooms/chevron-corridor-v2-north-south-socket/module_profile_v1.json` |
| Surface palette | none | the same room's `module_surface_palette_v1.json` |
| T6 overlay | none | the same room's `module_profile_t6_v1.json` |
| Measured acoustics | none | `module_acoustics_v0.4.0.json`, a measured additive overlay for the twelfth module |
| Probe output | none | `godot_walk/evidence/2026-11-25-issue-308/module_acoustics_probe_results_chevron_v2.json` |
| Strict metadata | projection `module-metadata-map-projection-0.1.0` | `module-metadata-1.0.0` at the canonical source-room path |
| Surface coverage report | `…coverage_v0.1.0.json` | `…coverage_v0.2.0.json` |
| Surface mapping table | `…mapping_v0.1.0.md` | `…mapping_v0.2.0.md` |

The rules that keep the change valid:

1. `module_acoustics_v0.2.0.json` and its probe output stay byte-identical and
   pinned. They remain authoritative for the original eleven modules.
2. `module_acoustics_v0.4.0.json` is an additive overlay. It lists only the
   twelfth module and says so in `relationship_to_v0.2.0`. A duplicate module
   key across the two documents is an error, never a precedence choice.
3. The eleven existing profiles, descriptors, T6 overlays and strict metadata
   records are unchanged. Their detached `.sha256` pins still match.
4. The issue-217 approval receipt still pins
   `module_surface_palette_mapping_v0.1.0.md`. The widened mapping is written to
   `module_surface_palette_mapping_v0.2.0.md`, so the receipt seal holds.
5. `gmap_template.consolidated_records()` reads strict records only. The
   map-projection version and its reader are retired.
6. No catalog, snapshot or index version changes. Chevron v2 already exists in
   the `0.11.0` index, so no bump and no operator acceptance stage is needed.
   `accept-module-metadata`, `accept-kit` and `decide-integration` are untouched.

The measured values, the probe settings and the before/after checks are in
`godot_walk/evidence/2026-11-25-issue-308/REPORT.md`.

## 17. Rebuilding the full strict chain (#311)

Issue #311 applied the section 5 rule to the whole strict module chain. #310
left eleven modules and chevron v2 bound to older indexes and older accepted
poetics. The operator approved rebuilding all twelve on catalog `0.12.0` under
new versioned names (approval comment 723 on #311). No chain-1 file was edited;
the old chain stays as history.

| Artifact | Chain 1 (history) | Chain 2 (current) | Version field |
|---|---|---|---|
| Source-room profile | `module_profile_v1.json` | `module_profile_v2.json` | `module-profile-0.2.0` |
| Kit profile | `<module_id>-v1.json` | `<module_id>-v2.json` | `module-profile-0.2.0` |
| Source-room T6 overlay | `module_profile_t6_v1.json` | `module_profile_t6_v2.json` | `module-profile-t6-0.2.0` |
| Kit T6 overlay | `<module_id>-t6-v1.json` | `<module_id>-t6-v2.json` | `module-profile-t6-0.2.0` |
| Source-room descriptor | `module_surface_palette_v1.json` | `module_surface_palette_v2.json` | `module-surface-palette-0.2.0` |
| Kit descriptor | `<module_id>-v1_surface_palette_v1.json` | `<module_id>-v2_surface_palette_v2.json` | `module-surface-palette-0.2.0` |
| Acoustic record | `v0.2.0` (11) + `v0.4.0` (chevron v2) | `module_acoustics_v0.5.0.json` (all 12) | schema 5 |
| Strict metadata | `module_metadata.json` / `<module_id>-v1.json` | `module_metadata_v2.json` / `<module_id>-v2.json` | `module-metadata-1.1.0` |
| Surface coverage report | `coverage_v0.2.0.json` | `coverage_v0.3.0.json` | `...-0.3.0` |
| Surface mapping table | `mapping_v0.2.0.md` | `mapping_v0.3.0.md` | heading `(0.3.0)` |

The rules that keep the rebuild valid:

1. One index in use: every chain-2 record resolves through
   `godot_psx_room_kit-0.12.0.json` and its accepted poetics. `expected_profiles()`
   uses `resolve_accepted_metadata()`, so a missing or stale newest record is an
   error, never a fallback to 0.11.0 or the v1 draft.
2. The measured values are copied, not re-measured. `module_acoustics_v5.py`
   reads the frozen `v0.2.0` and `v0.4.0` modules, proves every probe input
   still matches, and records `measurement_carry_forward.values_changed: false`
   per module. The reason: the 0.12.0 accepted poetics keep the scene,
   footprint, ceiling hint and floor height identical. The only vocabulary
   change is chevron v2's `carpet` -> `carpet_floor` style tag, which changes
   the acoustic tag and palette resolution, not the measurement.
3. Generators write only when the target is missing. The profile builder uses
   `plan_write`; the T6, descriptor and acoustic builders use
   `write_deterministic`; the strict metadata builder refuses to overwrite an
   existing record and reports a new-name bump instead. A rebuild is therefore
   a version bump, never an edit.
4. Readers and validators use the chain-2 names only: `module_surface_palette`,
   `module_profile_t6`, `module_metadata`, `template_module_contract`,
   `template_validate` and `gmap_template` no longer glob chain-1 names.
5. `module_chain_versions.py check` fails loudly when any module is missing a
   chain-2 file or when a chain-2 file still names a superseded index, snapshot,
   poetics record, profile, T6 overlay, descriptor or acoustic document.
6. Committed maps are history. `gmap_validate` checks each map against the
   strict records the map itself pins (`gmap_template.consolidated_records(...,
   references=document["module_metadata"])`), so a chain bump never invalidates
   an old map and never rewrites one. New map generation reads the newest
   chain-2 records only.
7. The reissued approvals live in `operator_approval_receipts/issue-311.json`,
   citing #311 comment 723. It re-approves the unchanged acoustic values, the
   chain-2 T6 mood/role values and the mapping-table-derived material fields.
   The #216, #217 and #219 receipts remain frozen and valid; #217 keeps pinning
   `mapping_v0.1.0.md`, which is still byte-identical.

The per-file hashes, changed values and before/after checks are in
`godot_walk/evidence/2026-11-26-issue-311/REPORT.md`.


## 18. Chain 3 on catalog 0.14.0 and the wooden hall (#318)

Issue #318 applied the same section 5 rule again after catalog `0.13.0`/`0.14.0`
admitted the wooden-verdure-hall socket module. Chain 2 was bound to `0.12.0`,
so all twelve chain-2 modules and the newly admitted wooden module were rebuilt
on one index, `godot_psx_room_kit-0.14.0.json`. No chain-1 or chain-2 file was
edited; they stay as history.

| Artifact | Chain 2 (history) | Chain 3 (current) | Version field |
|---|---|---|---|
| Source-room profile | `module_profile_v2.json` | `module_profile_v3.json` | `module-profile-0.3.0` |
| Kit profile | `<module_id>-v2.json` | `<module_id>-v3.json` | `module-profile-0.3.0` |
| Source-room T6 overlay | `module_profile_t6_v2.json` | `module_profile_t6_v3.json` | `module-profile-t6-0.3.0` |
| Kit T6 overlay | `<module_id>-t6-v2.json` | `<module_id>-t6-v3.json` | `module-profile-t6-0.3.0` |
| Source-room descriptor | `module_surface_palette_v2.json` | `module_surface_palette_v3.json` | `module-surface-palette-0.3.0` |
| Kit descriptor | `<module_id>-v2_surface_palette_v2.json` | `<module_id>-v3_surface_palette_v3.json` | `module-surface-palette-0.3.0` |
| Acoustic record | `v0.5.0` (12) | `module_acoustics_v0.6.0.json` (13) | schema 6 |
| Strict metadata | `module_metadata_v2.json` / `<module_id>-v2.json` | `module_metadata_v3.json` / `<module_id>-v3.json` | `module-metadata-1.2.0` |
| Surface coverage report | `coverage_v0.3.0.json` | `coverage_v0.4.0.json` | `...-0.4.0` |
| Surface mapping table | `mapping_v0.3.0.md` | `mapping_v0.4.0.md` | heading `(0.4.0)` |

Rules that keep this rebuild honest:

1. The twelve chain-2 modules copy their measured values unchanged from
   `module_acoustics_v0.5.0.json`. The wooden hall had no earlier measurement;
   it was probed once headless with the same `room_acoustic_probe.gd` (#205)
   method through `probe_module_acoustics_v3.gd`. The probe result is committed
   under `godot_walk/evidence/2026-11-27-issue-318/` and copied unchanged.
2. No new operator approval receipt was created. The operator direction for
   #318 requests the version update but supplies no approval comment, and a
   receipt requires one. The #311 receipt remains byte-identical and keeps
   pinning chain-2 files. Chain-3 records therefore carry only field approvals
   that still match their own source paths (for example the #218 lighting and
   scale locks); chain-2 material, T6 and acoustic approvals stay attached to
   the frozen chain-2 records. This is a deliberate loss of forward approval
   scope, not an invented one.
3. `module_chain_versions.py check` now checks chain 3 on `0.14.0` and requires
   thirteen modules. `module_acoustics_v5.py` keeps a local `chain2_profiles()`
   derivation so the frozen `v0.5.0` document remains reproducible.
4. The wooden hall's accepted style tags include `red_carpet`, which is not in
   the acoustic precedence table. Its acoustic tag is therefore `default` with
   empty evidence, and its surface palette stays `null` rather than borrowing a
   palette that was never mapped to a wooden room. The headless probe values are
   measured; the palette and absorption values remain unknown.
5. The new map `gmap-3547-gmap-0.14.0` was generated with the current generator,
   the `0.14.0` index and `--large-cells`. It pins chain-3 metadata and places
   the debris module first so the shared `module_socket_closed` negative control
   is exercised.

The commands, receipts and limits are in
`godot_walk/evidence/2026-11-27-issue-318/REPORT.md`.


## 19. The one-command bump flow (#295 phase 6b)

Phase 6a added the sanctioned bump command. Phase 6b adds the worker refresh and
the operator accept script, so one catalog bump is one reviewed sequence and no
file is edited by hand.

### 19.1 The three commands

```
# 1. Operator only: write the new catalog, snapshot, index and pending receipt.
python3 godot_walk/scripts/version_table.py bump \
  --entry live_catalog --version 0.16.0 --issue <issue> \
  --reason "<text>" --operator-comment <comment-id> \
  --candidate candidate.json --apply

# 2. Worker: run every worker stage that the pending bump still needs.
python3 godot_walk/scripts/version_table.py bump --refresh <table_version>

# 3. Worker: write, never run, the operator accept script.
python3 godot_walk/scripts/version_table.py bump --accept-script <table_version>
```

After the operator runs the generated script, the worker runs `bump --refresh`
once more and then `bump --complete <table_version>`.

### 19.2 What `bump --refresh` runs

The command reads the pending receipt and refuses a receipt that is not
`pending` or that is not the current `table_version`. It then runs, in order:

1. `library_upgrade.py postcheck` for the before and after state. The report is
   written to a temporary directory, outside the repository.
2. `refresh-module-metadata` for every stale source room.
3. `refresh-kit` for every stale kit module.
4. The chain rebuild for every admitted module: profile, T6, descriptor,
   acoustics, metadata, coverage and mapping at the next chain token. The table
   `chain_releases[]` row and the chain entries move with the files, and the
   table pin is rewritten.
5. `propose-integrations` for every map that already cites the new index. A map
   for an older index is left as history (the `for_older_index` rule); the stage
   records that it skipped instead of regenerating a map.

Every stage is idempotent: a refreshed draft or chain file that already has the
right bytes is left alone, and a stage that has nothing to do reports `skipped`.

The chain rebuild proves first that the new accepted record is a
value-preserving carry-over of the old one. It rewrites binding fields and
sibling references only. A changed content field needs a fresh derivation, so
the stage stops instead of hiding the change.

A catalog bump has two worker passes because the chain reads accepted metadata:

- pass 1 refreshes the drafts, then leaves the chain `deferred` because the new
  catalog has no accepted record yet;
- the operator runs the accept script;
- pass 2 sees the accepted records and rebuilds the chain.

The receipt `pending[]` list shrinks on each pass. `bump --complete` still
refuses while the check reports any `pending` row.

### 19.3 The operator accept script

The script is written under
`godot_walk/evidence/<date>-bump-<table_version>/accept_bump_<version>.sh`. It
contains one `accept-module-metadata` command for every stale source room and
one `accept-kit` command for every stale kit module, each with the poetics
values copied from the stale accepted record and a new `--reason`. It starts
with `set -euo pipefail` and `cd "$(dirname "$0")/../../.."`.

Each integration proposal that still needs a per-proposal decision is a comment
marked `DECISION NEEDED`. Those are not batched (D10 intent); the script contains
no `decide-integration` command.

The worker writes the script and never runs it.

### 19.4 The guard

`version_table_refresh.py`, `version_table_accept_script.py` and
`chain_rebuild.py` import no accept or decide function and start no subprocess.
The test `test_the_tool_cannot_reach_an_operator_command` parses their source
and fails on `accept_module_metadata`, `accept_kit`, `decide_integration`,
`plan_accept`, `plan_decide`, a `layout_eligible` write or `subprocess`.

### 19.5 The evidence and tests

The phase 6b report is
`godot_walk/evidence/2026-12-02-issue-295-phase6b/REPORT.md`. The tests build a
copy of the repository data, bump `0.15.0` to `0.16.0`, run the whole sequence
and check:

- the versioned drafts and chain files exist, and the old files keep their
  bytes;
- the accept script lists every module and no other executable command;
- the accept commands never run from the tool;
- `pending[]` shrinks as accepts are simulated;
- `bump --complete` refuses until the check is clean.

The live repository was not bumped in phase 6b. The first live bump remains a
separate operator-approved step.


## Appendix A: Measured facts

Source: a read-only scan of this repository on 2026-11-23, at catalog `0.11.0`.
The current index is
`godot_walk/room_catalog/library_index/godot_psx_room_kit-0.11.0.json`, with
SHA-256 `e03edc67a97ae01b9383cb6ebb3f5043caa75387d0e342c43d8f504dc26c9da6`.
The current snapshot is
`godot_walk/room_catalog/catalog_snapshots/godot_psx_room_kit-0.11.0.json`, with
SHA-256 `e4b0d7319d56c0eefc80ce01a5c7289de413480f9b24cbe91f19acdf01ca9f4a`.

| Fact | Value |
|---|---|
| Catalog versions with a snapshot | 10 (`0.2.0` to `0.11.0`), plus `fixture-kit-1.0.0` |
| Catalog versions with a library index | 7 (`0.5.0` to `0.11.0`) |
| Modules in index `0.11.0` | 21 |
| Connector pairs in index `0.11.0` | 3 |
| Modules in index `0.5.0` | 11 |
| Connector pairs in index `0.5.0` | 2 |
| Sources | 13 |
| Room folders | 22 |
| Source drafts `module_poetics_v1.json` | 15. All 15 are stale. |
| Source accepted `module_poetics_v2.json` | 11. All 11 are stale. |
| Kit drafts `*-v1.json` | 6. All 6 are stale. |
| Kit accepted `*.accepted.json` | 6. All 6 are stale. |
| Committed maps | 68. All 68 cite index `0.5.0`. |
| Map fill files | 68. All 68 cite index `0.5.0`. |
| Map drawings `*.svg` | 68. No binding field. |
| Maps with `library_index.metadata_records[]` | 62 of 68. The six without it are the three `gmap-0.1.0` maps and the three `gmap-0.2.0` maps. |
| Maps with top-level `module_metadata[]` | 5 of 68 (all `gmap-0.13.0`) |
| Maps with `schema_version` 1 | 63 |
| Maps with `schema_version` 2 | 5 (all `gmap-0.13.0`) |
| Integration proposals | 12. All 12 cite index `0.5.0`. |
| Ledger events `module_metadata_derived` | 15 |
| Ledger events `module_metadata_accepted` | 11 |
| Ledger events `integration_proposal_recorded` | 3 |
| Ledger events `integration_proposal_decided` | 0 |
| Largest cell in any committed map | 16 x 16 m |
| `lattice.unit_m` in every committed map | `1.0` (constant at `gmap_build.py:221`) |
| Operator approval receipts | 4. None pins a `module_poetics_v*.json`. |
| Catalog admission decisions | 14. One cites a library index (the #282 record). The other 13 cite a snapshot only. |
| Hash pin files `*.sha256` | 7 |
| Test baseline for the three relevant files | 80 passed |
| Test baseline for the whole suite (#284) | 1606 passed, 5 skipped |

## Appendix B: Worked example, the #282 bump

Commit `d1360df` made catalog `0.10.0` into `0.11.0`. It is the example that the
plan must handle.

What the commit added:

1. `catalog_version`: `0.10.0` to `0.11.0`.
2. One `tested_connector_pairs` record,
   `chevron_v2_north__large_room_hall_end_v1`.
3. `test_status` changed to `tested` on two sockets, and `tested_connectors`
   named the new pair on both.
4. Snapshot `godot_psx_room_kit-0.11.0.json`. Its SHA-256 starts with
   `e4b0d731`. Appendix A gives the full value.
5. Index `godot_psx_room_kit-0.11.0.json` with 21 modules and 3 pairs. Its
   SHA-256 starts with `e03edc67`. Appendix A gives the full value.
6. `catalog_pair_admission_decision.json`, which cites the approval comment, the
   pair, the placement, the two hashes and four #281 evidence files by hash.

What it made stale: the 68 maps, the 12 proposals, the 15 drafts, the 11
accepted records, the 6 kit drafts and the 6 kit accepted records. Appendix A
gives the counts.

What it did not change: no map, no draft, no accepted record, no proposal, no
`layout_eligible`, no `registration_accepted`, no `scale_calibrated`.

The #284 escalation shows the result. Six admitted rooms could not run
`propose-integrations`, for three reasons:

1. Every draft was bound to `0.6.0` to `0.10.0`.
2. Every map was bound to `0.5.0`.
3. The drafts listed no tested sockets, because the drafts were older than the
   catalog.

The operator chose option 1 on 2026-11-22: fresh derivation plus a `0.11.0` map
with larger cells. Section 11.2 shows that the second part needs a generator
change.

## Appendix C: The code points this plan depends on

| Code point | File and line | Behaviour |
|---|---|---|
| `current_index()` | `godot_walk/scripts/integration_preconditions.py:34` | Picks the newest index whose version equals the live version. Raises when there is none. |
| `verified_draft()` | `godot_walk/scripts/integration_preconditions.py:149` | Raises `Derived draft is stale for the current library index` at line 161. |
| `derived_event()` | `godot_walk/scripts/integration_preconditions.py:131` | Returns the last `module_metadata_derived` event for the module and version. |
| `accepted_event()` | `godot_walk/scripts/integration_preconditions.py:140` | Returns the last `module_metadata_accepted` event. |
| `plan_derive()` | `godot_walk/scripts/module_integration_stages.py:44` | Calls `plan_write()` on the fixed draft path. Raises on different content. |
| `plan_accept()` | `godot_walk/scripts/module_integration_stages.py:73` | Refuses when the target file exists or an accepted event already exists. |
| `load_map()` | `godot_walk/scripts/module_integration_stages.py:109` | Raises `stale hash` at line 121 and `different catalog snapshot` at line 123. |
| `plan_propose()` | `godot_walk/scripts/module_integration_stages.py:148` | Calls `verified_draft()` at line 154, even when accepted metadata exists. |
| `plan_decide()` | `godot_walk/scripts/module_integration_stages.py:192` | Refuses a missing choice or reason. |
| `plan_write()` | `godot_walk/scripts/deterministic_json.py:95` | Raises `Refusing to overwrite <path>: existing content differs from derived content`. |
| `write_deterministic()` | `godot_walk/scripts/deterministic_json.py:116` | Creates a new file with `O_EXCL`. Returns `unchanged` for identical bytes. |
| `build_index_document()` | `godot_walk/scripts/library_index.py:183` | Returns the index document from a catalog. Pure function. |
| `index_file_name()` | `godot_walk/scripts/library_index.py:208` | Returns `<catalog_id>-<catalog_version>.json`. One fixed name per version. |
| `load_verified_index()` | `godot_walk/scripts/library_index.py:232` | Raises `Snapshot hash changed since indexing` at line 239. |
| `draft_path()` | `godot_walk/scripts/module_poetics.py:49` | Returns `module_poetics_v1.json` for a source room, or a kit path. |
| `uncited_integration_artifacts()` | `godot_walk/scripts/integration_artifact_citations.py:26` | Checks the exact pattern `*/module_poetics_v2.json`. |
| `append_event()` | `godot_walk/scripts/register_video_sources.py:343` | Appends one event under a file lock. The payload is free-form. |
| `validate_decision_event_coverage()` | `godot_walk/scripts/source_event_reconciliation.py:188` | Fails on an uncited decision file or a changed hash. |
| `map_id_for()` | `godot_walk/scripts/gmap_build.py:135` | Returns `gmap-<seed>-<version>`. It ignores the catalog version. |
| `generate()` | `godot_walk/scripts/generative_map.py:51` | Writes the map, the fill file and an optional SVG. Refuses different content. |
| `lattice.unit_m` | `godot_walk/scripts/gmap_build.py:221` | Fixed at `1.0`. No option exists. |

## Appendix D: The approval sheet

### D.1 Decisions the operator must approve

Write "approved" or "rejected" next to each item. The detail is in the section
that the item names.

1. The artifact inventory is complete (section 4).
2. A refresh writes a new path and never edits a logged file (section 5.1).
3. The refreshed file names are `module_poetics_v1.<catalog_version>.json` and
   `module_poetics_v2.<catalog_version>.json` (section 5.2).
4. A refresh reuses the event types `module_metadata_derived` and
   `module_metadata_accepted`, with the payloads in section 5.3.
5. `accept-module-metadata` is the only writer of refreshed accepted metadata
   (section 5.4).
6. The operator-only list is complete (section 6).
7. A new map needs a new `map_id` (section 7.6).
8. The pin register `library_index_pins.json` is approved (section 9.3).
9. The preflight and postcheck commands and exit codes are approved
   (sections 8 and 9).
10. The rollback rule is approved (section 10).
11. The cell-size direction is chosen (section 11.2).
12. The open questions in section 14 are answered.

### D.2 The tests for #292

The authoritative list is section 13.2. The count is 36 tests:

- 33 tests in the new file `godot_walk/scripts/test_library_upgrade.py`.
- 3 tests added to `godot_walk/scripts/test_module_integration_stages.py`.

The commands:

```
cd godot_walk/scripts
python3 -m pytest -q test_library_upgrade.py test_module_integration_stages.py test_library_index.py test_module_poetics.py
```

```
timeout 900 python3 -m pytest -q godot_walk/scripts
```

```
python3 godot_walk/scripts/register_video_sources.py validate
```

```
ruff check godot_walk/scripts
```

The #292 slice is done when these five conditions hold:

1. The new suite passes.
2. The full suite passes with no new failure. The baseline is 1606 passed and 5
   skipped.
3. `validate` returns `{"valid": true, "registered_count": 13}`.
4. `ruff check` reports no finding that is not in the recorded baseline.
5. The postcheck exits 0 on the live repository, or it exits 1 with a report
   that names only artifacts that #292 deliberately leaves for later work.

No test may pass by editing a catalog, a snapshot, an index, a map or a logged
record.
