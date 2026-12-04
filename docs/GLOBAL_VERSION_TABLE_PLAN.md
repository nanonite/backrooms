# One global version table for every versioned artifact
Status: **proposal for operator review, not implemented.**
Style: ASD-STE100. The sentences are short. One term has one meaning. There are
no idioms.
Issue: #295 (planning). This plan is the design deliverable of #295. The run also
writes one evidence note. The plan changes no code, no schema, no catalog, no
snapshot, no index, no map, no room, no pin, no receipt, no ledger event and no
frozen file.
Related: #291, #294, #304, #307, #308, #309, #310, #311, #317, #318, #319.
Date: 2026-11-30.
Measured at: catalog `0.15.0`, library index
`godot_walk/room_catalog/library_index/godot_psx_room_kit-0.15.0.json`
(`dc4dd1170b7e5c30c5624f16cde515ca10342222d6ca4bd8914a02970d399312`).

## 1. Purpose
The repository has many version numbers. They are read from many places. They
drift. Measured examples at catalog `0.15.0`:
- The catalog is `0.15.0`. The map generator is `gmap-0.14.0`. The library
  index generator is `library-index-0.1.0`.
- The profile file is chain `v4`, but its `profile_version` is
  `module-profile-0.3.0`.
- The strict metadata file is chain `v4`, but its `metadata_version` is
  `module-metadata-1.2.0`.
- The acoustic record is `v0.7.0`. The surface coverage report file is
  `v0.6.0` and its `report_version` is `module-surface-palette-coverage-0.6.0`.
  The mapping table is `v0.6.0`.
- Live code still names the retired `0.5.0` index in five places (#307 section
  8.5; re-measured in section 9 below).
- #311 edited four schema files in place. #311 also found that 0 of 12 admitted
  modules were on the newest chain; 11 legacy chain-1 files were bound to
  `0.5.0`/`0.11.0` (section 10).

The operator rule is one global version table. Any change upgrades the whole
table. Newest only. No downgrade. No per-artifact version selection. A
versioned bump is the single sanctioned edit path for every versioned file.

This plan defines:
1. The inventory of every versioned artifact class, and where its version is
   stored and read today.
2. The table format and its owner.
3. The single bump command.
4. The rules for frozen files, hash pins, immutable snapshots, approval
   receipts and committed maps.
5. The rules to migrate or retire artifacts that are already committed on an
   older version.
6. The consistency check, its exit codes, and its place in the postcheck.
7. Phases that are small enough for one loop each.
8. The operator decisions that must be made before a phase issue is filed.

## 2. Terms
| Term | Meaning |
|---|---|
| Global version table | The JSON file `godot_walk/room_catalog/version_table.json`. It is the single source for the current version of every versioned artifact class. |
| Table version | The integer `table_version` in the table. It increases by one on every bump. It is not the catalog version. |
| Entry | One row in `entries[]`. An entry names one artifact class, its current path, its version field, its current version and its current SHA-256. |
| Artifact class | A group of files with the same version rule, for example `library_index` or `module_metadata`. |
| Versioned file | A file whose bytes or name carry a version, or whose entry in the table carries a version. |
| Current version | The value in the table entry. It is the only version a live reader may use. |
| Bump | One operator-approved change that increases `table_version` by one and refreshes every dependent entry and file. |
| Refresh | A write of a new versioned file that cites the new table version. A refresh never edits a logged file. |
| Live reader | Code that reads an artifact for generation, acceptance or validation of current work. |
| History reader | Code that reads an artifact only to validate or reproduce a committed historical record. It must not feed current generation. |
| History artifact | A file for an older version that stays on disk, is never edited and is never read by a live reader. |
| Frozen artifact | A file whose bytes must never change. The table stores its SHA-256. An example is a catalog snapshot or an approval receipt. |
| Seal | A hash that proves a file did not change. Examples: a `*.sha256` file, a receipt `scope[]` hash, a map `metadata_records[]` hash. |
| Canonical schema | The versioned schema file that holds the contract, for example `schemas/module_metadata-1.2.0.schema.json`. |
| Generated alias | The stable schema path that readers use, for example `module_metadata.schema.json`. The bump command generates it from the canonical schema. |
| Retired literal | A version string that live code must not contain, for example an index path with `0.5.0`. |
| Drift | A disagreement between an artifact and the table, or between two artifacts that must agree. |
| Batch accept | One operator-run command that writes several `accept-module-metadata` or `accept-kit` records after one operator approval. |
| Operator | The human who approves. The system never approves a decision. |

"Any change upgrades the whole table" means one point. The table reads and
checks every entry at every bump. The table version increases. Dependent
artifacts are refreshed in the same bump. It does not mean every artifact must
carry the same version string. A JSON schema has an integer `schema_version`.
A catalog has a semantic version. The table holds both. The table version
proves that they were checked together.

## 3. Decisions requested
1. Approve the table as the single source. The path is
   `godot_walk/room_catalog/version_table.json` (section 5).
2. Approve one `table_version` integer plus one version string per entry. Do not
   use one shared version string for every artifact (section 5.2).
3. Approve the table schema and the entry fields in section 5.3.
4. Approve the single bump command `version_table.py bump` in section 6. Only
   the operator may run `bump --apply`.
5. Approve the canonical-schema plus generated-alias model in section 8.2. It
   removes the in-place schema edits that #311 made.
6. Approve the rule that history is kept, never edited and never read by live
   code (section 7).
7. Approve the migration of `library_index_pins.json` into the table
   (section 7.6).
8. Approve the consistency check and its exit codes (section 11).
9. Approve that the check is blocking in `library_upgrade.py postcheck` and in
   the repository pre-commit/CI path (section 11.4).
10. Approve the phases in section 14.
11. Approve the batch-accept script in section 15.3.
12. Decide how the historical issue-195 batch and the historical acoustic v0.2
    builder read the `0.5.0` index (section 9, decisions D2 and D3).
13. Decide the map `map_id` rule for a rebound map (section 16, D11).
14. Decide the scope of the runtime layers and process contracts (section 4.8,
    D19).
15. Answer the open questions in section 17.

## 4. Inventory of versioned artifacts
### 4.1 How to read the tables
Each row gives one artifact class. `Stored at` gives the file and line that
hold the version today. `Read at` gives the code and line that read it today.
The current values are measured on 2026-11-30. A line number can move when a
file changes. The class ID is stable.

### 4.2 Catalog and binding artifacts
| ID | Artifact | Current value | Stored at | Read at |
|---|---|---|---|---|
| `live_catalog` | `godot_walk/room_catalog/catalog.json` | `catalog_version` = `0.15.0` | `catalog.json:4` | `integration_preconditions.py:34-45` (`current_index()`); `library_index.py:183` builds the index from it |
| `catalog_snapshot` | `catalog_snapshots/godot_psx_room_kit-<version>.json` | `catalog_version` = `0.15.0` | `catalog_snapshots/godot_psx_room_kit-0.15.0.json:4` | `library_index.py:232-...` (`load_verified_index()`); `integration_preconditions.py:34` selects it through the index |
| `library_index` | `library_index/godot_psx_room_kit-<version>.json` | `catalog_version` = `0.15.0`; `index_generator_version` = `library-index-0.1.0` | `godot_walk/room_catalog/library_index/godot_psx_room_kit-0.15.0.json:2-3` and `:115` | `integration_preconditions.py:34-56`; `library_index.py:232-259`; `module_integration_stages.py:144-152` |
| `library_index_pins` | `godot_walk/room_catalog/library_index_pins.json` | `schema_version` = `1`; `pins` = `[]` | `library_index_pins.json:2-3` | `library_index_pins.py:69-108`; `library_upgrade.py:503-530` |
| `catalog_evidence` | `catalog_admission_decision.json`, `catalog_pair_admission_decision.json`, `adaptation_*accepted*.json` | Decision records; some record `catalog_version` | `godot_walk/room_catalog/` | `library_upgrade_inventory.py:113-150`; frozen |

### 4.3 Schema contracts
| ID | Schema file | Version const | Stored at | Read at |
|---|---|---|---|---|
| `map_schema` | `generative_map.schema.json` (v1) and `generative_map_v2.schema.json` (v2) | `schema_version` = `1` and `2` | `generative_map_v2.schema.json:24`; v1 schema has the const in `properties.schema_version` | `template_validate.py:65-68` and `:596`; `module_integration_stages.py:43` and `:126-152`; `gmap_validate.py:59` and `:557` |
| `map_fill_schema` | `generative_map_fill.schema.json` | `schema_version` = `1` | `generative_map_fill.schema.json:11` | `generative_map.py:48` (`FILL_SCHEMA`) |
| `poetics_schema` | `module_poetics.schema.json` | `schema_version` = `1` | `module_poetics.schema.json:13` | `module_poetics.py:43`; `module_metadata_accept.py:151` |
| `profile_schema` | `module_profile.schema.json` | `schema_version` = `1`; `template_ref.version` = `generation-template-0.1.0` | `module_profile.schema.json:30`, `:55` | `template_validate.py:36` and `:243-245`; `module_metadata.py:852` |
| `t6_schema` | `module_profile_t6.schema.json` | `schema_version` = `1`; `profile_version` = `module-profile-t6-0.3.0` | `module_profile_t6.schema.json:9-10` | `template_validate.py:37` and `:266`; `module_metadata.py:853`; `module_profile_t6.py:23` |
| `descriptor_schema` | `module_surface_palette.schema.json` | `schema_version` = `1`; `descriptor_version` = `module-surface-palette-0.3.0` | `module_surface_palette.schema.json:8-9` | `module_surface_palette.py:23` and `:229`; nested copy at `module_metadata.schema.json:115-118` |
| `metadata_schema` | `module_metadata.schema.json` | `metadata_version` = `module-metadata-1.2.0`; nested `descriptor_version` = `module-surface-palette-0.3.0` | `module_metadata.schema.json:8`, `:115-118` | `module_metadata.py:25` and `:850-856` |
| `receipt_schema` | `operator_approval_receipt.schema.json` | `schema_version` = `operator-approval-receipt-1.0.0`; `issue_id` enum | `operator_approval_receipt.schema.json:9-10`, `:54` | `operator_approval_receipts.py:14-19` |
| `proposal_schema` | `integration_proposal.schema.json` | `schema_version` = `1` | `integration_proposal.schema.json:14` | `integration_records.py:14`; `module_integration_stages.py:26` and `:196` |
| `lighting_schema` | `lighting_scale_overlay.schema.json` | `schema_version` = `1`; `profile_version` = `lighting-scale-overlay-0.1.0` | `lighting_scale_overlay.schema.json:9-10` | `lighting_scale_overlay.py:15`; `module_metadata.py:856` |
| `shape_room_schema` | `shape_room.schema.json` | `schema_version` = `1` | `shape_room.schema.json:14` | `shape_room.py:39` |
| `video_adaptation_schema` | `video_adaptation.schema.json` | `schema_version` = `1`; `contract_version` = `1.0.0` | `video_adaptation.schema.json:21-23` | `video_adaptation_evidence.py:21` |
| `source_manifest_schema` | `source_library/source_manifest.schema.json`, `_v2`, `_v3` | `schema_version` = `1`, `2`, `3` | `godot_walk/source_library/source_manifest.schema.json:8`; `source_manifest_v2.schema.json:21`; `source_manifest_v3.schema.json:24` | `template_validate.py:31-35` and `:154-156` |
| `material_palette_schema` | `material_palettes/material_palette*.schema.json` | `schema_version` = `1`, `2`, `3` | `material_palette.schema.json`; `_v2`; `_v3` | `gmap_palette_registry.py:20-36` and `:299` |
| `layout_schema` | `layout.schema.json` | `schema_version` = `1` | `layout.schema.json:14` | No live reader found in `godot_walk/scripts`. Marked unverified. |

### 4.4 Metadata chain
| ID | Artifact | Current value | Stored at | Read at |
|---|---|---|---|---|
| `source_draft` | `.../rooms/<room>/module_poetics_v1.<catalog_version>.json` | `0.15.0` (16 files) | File name; binding fields `library_index.path`, `library_index.sha256`, `catalog_snapshot_sha256` in each record | `gmap_library.py:87-96`; `module_metadata_lookup.py:82-108`; `module_poetics_paths.py:38-52` |
| `source_accepted` | `.../rooms/<room>/module_poetics_v2.<catalog_version>.json` | `0.15.0` (16 files) | Same fields as `source_draft`; `supersedes.path` and `supersedes.sha256` | `module_metadata_lookup.py:82-108`; `module_poetics_paths.py:54-68` |
| `kit_draft` | `room_catalog/module_poetics/<module_id>-v<version>.<catalog_version>.json` | `0.15.0` (6 files) | Same fields as `source_draft` | `gmap_library.py:87-96`; `module_poetics_paths.py:44-52` |
| `kit_accepted` | `room_catalog/module_poetics/<module_id>-v<version>.<catalog_version>.accepted.json` | `0.15.0` (6 files) | Same fields as `source_accepted` | `module_metadata_lookup.py:82-108`; `module_poetics_paths.py:61-68` |
| `source_ledger` | `source_library/sources/<source_id>/events.jsonl` | Append-only | Each event records `library_index_path`, `library_index_sha256`, `catalog_snapshot_sha256` | `library_upgrade.py:351-415`; `source_event_reconciliation.py` |
| `kit_ledger` | `room_catalog/module_poetics/decisions.jsonl` | Append-only | Each event records the same binding fields | `library_upgrade.py:351-415`; `module_poetics.py` accept path |
| `module_profile` | `module_profile_v4.json` or `<module_id>-v4.json` | File chain `v4`; `profile_version` = `module-profile-0.3.0` | `backfill_module_profiles.py:100-103`; `module_profile.py:23` and `:62` | `template_validate.py:36` and `:243` checks only `schema_version` 1. No code checks the exact `profile_version` value today. `module_chain_versions.py:52-64` checks the snapshot and poetics binding, not this field. |
| `module_profile_t6` | `module_profile_t6_v4.json` or `<module_id>-t6-v4.json` | File chain `v4`; `profile_version` = `module-profile-t6-0.3.0` | `module_profile_t6.py:23` and `:153-160` | `template_validate.py:37` and `:266`; `module_chain_versions.py:71-84` |
| `module_descriptor` | `module_surface_palette_v4.json` or `<module_id>-v4_surface_palette_v4.json` | File chain `v4`; `descriptor_version` = `module-surface-palette-0.3.0` | `module_surface_palette.py:14` and `:46-54` | `module_surface_palette.py:386-398`; `module_chain_versions.py:85-96` |
| `module_acoustics` | `module_acoustics_v0.7.0.json` | `generator_version` = `module-acoustics-0.7.0`; `schema_version` = `7` | `module_acoustics_v7.py:15` and `:22` | `module_surface_palette.py:21`; `module_chain_versions.py:34` and `:104-118` |
| `surface_coverage` | `module_surface_palette_coverage_v0.6.0.json` | File `v0.6.0`; `report_version` = `module-surface-palette-coverage-0.6.0` | `module_surface_palette.py:25-27` and `:351` | `module_surface_palette.py:407-417` |
| `surface_mapping` | `module_surface_palette_mapping_v0.6.0.md` | Heading `(0.6.0)` | `module_surface_palette.py:28-30` and `:360-362` | `module_surface_palette.py:418-421`; `operator_approval_receipts.py:17-28` |
| `module_metadata` | `module_metadata_v4.json` or `<module_id>-v4.json` | File chain `v4`; `metadata_version` = `module-metadata-1.2.0` | `module_metadata.py:31-32` and `:95-120` | `template_validate.py` metadata path; `module_chain_versions.py:104-121` |

### 4.5 Generators, palettes and documents
| ID | Artifact | Current value | Stored at | Read at |
|---|---|---|---|---|
| `map_generator` | `gmap-0.14.0` | `GENERATOR_VERSION_V14` | `gmap_build.py:31`; written at `:274-276` | `gmap_build.py:142-145` (`map_id_for`); map document `generator_version`; `gmap_validate.py` |
| `map_generator_default` | `gmap-0.2.0` (drift) | `default=GENERATOR_VERSION_V2` | `generative_map.py:136` | The CLI default; it does not equal the newest generator |
| `shape_room_generator` | `shape-room-0.10.0` | `GENERATOR_VERSION_V10` | `shape_room_rng.py:8-20` | `shape_room_rng.py:58-105` (`version_for_map`); `shape_room.py:105` |
| `palette_registry` | `material_palettes/palettes-0.3.0.json` | `registry_version` = `0.3.0`; `schema_version` = `3` | `godot_walk/room_catalog/material_palettes/palettes-0.3.0.json:922` | `gmap_palette_registry.py:33-36` and `:76-77`; `gmap_palette.py:42-43`; `module_surface_palette.py:20` |
| `palette_registry_default` | `0.2.0` (drift) | `registry_version: str = "0.2.0"` | `gmap_palette_registry.py:120` | The default of `spec_surface_materials()`; it does not equal the newest registry |
| `generation_template` | `generation-template-0.1.0` | `TEMPLATE_VERSION` | `gmap_template.py:14`; `module_profile.py:24`; `template_batch_ingest.py:53` | `gmap_template.py:123`; `module_profile.py` profile `template_ref` |
| `library_index_generator` | `library-index-0.1.0` | `INDEX_GENERATOR_VERSION` | `library_index.py:29` | `library_index.py:183-201` |
| `material_docs` | `PALETTES.md`, `PALETTES_0_2_0.md`, `PALETTES_0_3_0.md`, `MATERIAL_LANGUAGE.md`, `LIGHT_LANGUAGE.md` | Title or file name; no machine field | `godot_walk/room_catalog/` | `module_surface_palette.py`; `gmap_palette_registry.py`; human review |

### 4.6 History, seals and evidence
| ID | Artifact | Version stored at | Read at | Class |
|---|---|---|---|---|
| `committed_map` | `generative_maps/gmap-<seed>-<generator_version>.json` | `schema_version`, `generator_version`, `map_id`, `library_index.path/sha256`, `catalog_snapshot.path/sha256`, `library_index.metadata_records[]` | `gmap_library.py:172-208` (`load_pinned_library`); `gmap_validate.py:557`; `module_integration_stages.py:144-152` | History |
| `map_fill` | `generative_maps/gmap-*.fill.json` | `schema_version`, `map_file.name/sha256`, `library_index.path/sha256` | `generative_map.py`; `gmap_fill.py` | History |
| `map_drawing` | `generative_maps/gmap-*.svg` | No version and no hash | Human review only | History |
| `integration_proposal` | `.../integration_proposals/<map_id>/<proposal_id>.json` | `library_index_sha256`, `catalog_snapshot_sha256`, `map_id`, `module.module_id/version` | `integration_records.py`; `library_upgrade.py:461-501` | History |
| `approval_receipt` | `operator_approval_receipts/issue-<n>.json` | `schema_version`, `scope[].path/sha256`, `source.issue_id/comment_id` | `operator_approval_receipts.py:14-28`; `library_upgrade_inventory.py:290-355` | Frozen |
| `hash_pin` | `contract_freeze_v1..v4.sha256`, `footstep_materials_v0.1.0.json.sha256`, `module_acoustics_v*.json.sha256` | `<sha256>  <file name>` | `library_upgrade_inventory.py:252-266` | Frozen |
| `catalog_admission` | `catalog_admission_decision.json`, `catalog_pair_admission_decision.json`, `adaptation_*accepted*.json` | `catalog_version`, `catalog_snapshot_path/sha256`, cited decision hashes | `library_upgrade_inventory.py:113-150` | Frozen |
| `evidence_layout` | `godot_walk/evidence/**/layout_*.json` | `catalog_version`, `catalog_sha256` | `library_upgrade_inventory.py:113-150` | Frozen |
| `contract_freeze` | `contract_freeze_v1..v4.json` | `schema_version` and contract fields | `library_upgrade_inventory.py:252-266` | Frozen |
| `footstep_materials` | `footstep_materials_v0.1.0.json` | `schema_version` and version in the name | `library_upgrade_inventory.py:252-266` | Frozen |

### 4.7 Measured current state
These counts are from a read-only run on 2026-11-30.
| Check | Result |
|---|---|
| `library_upgrade.py postcheck` | exit 0; 0 failures; 0 seal problems |
| Postcheck groups | `current` 44; `for_older_index` 163; `frozen` 88; `pinned` 0; `superseded` 162; `unbound` 75 |
| `template_validate.py` | `{"valid": true, "generative_maps": 74, "errors": []}` |
| `module_chain_versions.py check` | `{"valid": true, "errors": []}` |
| `module_poetics.py validate` with the default `0.5.0` index | `{"draft_count": 11, "errors": [], "valid": true}` |
| Committed maps | 148 JSON files |
| Integration proposals | 15 JSON files |
| Approval receipts | 5 files: issues 216, 217, 218, 219, 311 |
| Chain-4 files | 12 kit profiles, 9 source-room profiles, 12 kit T6, 9 source-room T6, 12 kit descriptors, 9 source-room descriptors, 12 kit metadata, 9 source-room metadata |
| Acoustic records | `v0.2.0` (11 modules), `v0.3.0` (6), `v0.4.0` (1), `v0.5.0` (12), `v0.6.0` (13), `v0.7.0` (15) |
| Coverage reports | `v0.1.0` to `v0.6.0` |
| Mapping tables | `v0.1.0` to `v0.6.0` |

The chain file count and the module count differ because kit modules and source
rooms use different directories. The current chain has 15 admitted modules.

### 4.8 Other versioned classes
These classes carry a version, but they are not part of the catalog-to-map
binding chain. The plan records them so the inventory is complete. The operator
decides their scope in D19.
| ID | Class | Version stored at | Read at | Proposed handling |
|---|---|---|---|---|
| `runtime_layer` | Maze runtime layers: door, follower light and reverb, surface, exit, rewire, reroll, run save | `maze_doors.py:44` (`maze-door-0.1.0`); `maze_follower.py:29-30`; `maze_surface.py:27`; `maze_exit.py:42`; `maze_rewire.py:38`; `maze_reroll.py:54`; `maze_run_save.py:46-47` | The same modules read their layer version when they write or validate a runtime document | Add `runtime_layer` entries. They do not bind to the catalog. They bump when a runtime layer changes. |
| `process_contract` | Open-scene coverage, scene category, operator label, operator preference, seed review | `open_scene_contract_v1.py:24-25`; `scene_category_v1.py:24-25`; `operator_label_records.py:27-28`; `seed_review_receipts.py:26` | The same modules; the schemas are in `godot_walk/room_catalog/` | Add `process_contract` entries. They are evidence contracts, not generation inputs. |
| `tool_provenance` | Freeview tools, footstep tools, surface-variant tools | `freeview_embedding_cache.py:23-24`; `footstep_audit.py:37`; `generate_footstep_audio.py:38`; `generate_surface_variants.py:29`; `run_freeview_consensus.py:45-47` | The tool reports | Out of scope. The version describes a tool, not a committed artifact. Record the reason. |
| `policy` | Source-ingestion guard, GPU guard | `source_ingestion_preflight.py:28`; `psx_design_round_resources.py:19` | The policy checks | Out of scope. The version describes a policy, not a committed artifact. Record the reason. |

The table can hold all of these in one file with a `scope` field. A
`runtime_layer` entry has `newest_only: true` for the runtime reader. A
`process_contract` entry has `owner: operator`. A `tool_provenance` or `policy`
class is not an entry. It is listed in `excluded_classes[]` with a reason, so a
new class cannot appear without a decision.

D19 decision: include the `runtime_layer` and `process_contract` rows, and
record `tool_provenance` and `policy` as `excluded_classes[]` rows with a reason.
The runtime modules keep their literals; the check asserts each literal equals
its table row. A version const in one of these families that has no row and no
exclusion fails with `unclassified_version_const`.

## 5. The global version table
### 5.1 Location and owner
The table is `godot_walk/room_catalog/version_table.json`. It sits beside the
catalog because it describes the catalog and its derived files. It also records
the runtime and process contracts that the operator includes (section 4.8). It
has a JSON schema, `godot_walk/room_catalog/version_table.schema.json`. The
operator owns the table. A worker may prepare a bump. A worker may not apply a
bump.

The table is hash-pinned by `godot_walk/room_catalog/version_table.json.sha256`.
The bump command writes the pin. The check verifies the pin. A later edit to
the table without a new pin fails.

### 5.2 Version model
The table has one integer `table_version`. Each entry has one `version` string.
The integer proves that all entries were checked in one bump. The string is the
value that the artifact carries.

This model is necessary because the artifacts do not use one numbering scheme:
- `catalog_version` is `MAJOR.MINOR.PATCH`.
- `schema_version` for a map is the integer `2`.
- `metadata_version` is `module-metadata-1.2.0`.
- A profile file uses chain `v4`, but its `profile_version` is `0.3.0`.
A single shared string would force a false value into at least one artifact.

### 5.3 Table format
The proposed shape is:
```json
{
  "schema_version": 1,
  "table_version": 1,
  "catalog_id": "godot_psx_room_kit",
  "approved_by": "operator",
  "issue": 295,
  "comment_id": 0,
  "date": "2026-11-30",
  "entries": [
    {
      "id": "catalog",
      "class": "live_catalog",
      "path": "godot_walk/room_catalog/catalog.json",
      "version_field": "catalog_version",
      "version": "0.15.0",
      "sha256": "<sha256>",
      "owner": "operator",
      "bump": "operator",
      "reader": "integration_preconditions.current_index",
      "newest_only": true,
      "history_only": false
    },
    {
      "id": "module_metadata",
      "class": "module_metadata_record",
      "version_field": "metadata_version",
      "version": "module-metadata-1.2.0",
      "file_version": "v4",
      "path_globs": [
        "godot_walk/room_catalog/module_metadata/*-v4.json",
        "godot_walk/source_library/sources/*/rooms/*/module_metadata_v4.json"
      ],
      "owner": "worker",
      "bump": "worker_write_then_operator_accept",
      "reader": "module_chain_versions.check",
      "newest_only": true,
      "history_only": false
    }
  ],
  "chain_releases": [
    {
      "chain_id": "chain-4",
      "catalog_version": "0.15.0",
      "current": true,
      "profile_file_version": "v4",
      "profile_version": "module-profile-0.3.0",
      "t6_file_version": "v4",
      "t6_version": "module-profile-t6-0.3.0",
      "descriptor_file_version": "v4",
      "descriptor_version": "module-surface-palette-0.3.0",
      "acoustics_file_version": "v0.7.0",
      "acoustics_version": "module-acoustics-0.7.0",
      "metadata_file_version": "v4",
      "metadata_version": "module-metadata-1.2.0",
      "coverage_file_version": "v0.6.0",
      "mapping_file_version": "v0.6.0"
    }
  ],
  "known_versions": {
    "live_catalog": ["0.2.0", "0.3.0", "0.4.0", "0.5.0", "0.6.0", "0.7.0", "0.8.0", "0.9.0", "0.10.0", "0.11.0", "0.12.0", "0.13.0", "0.14.0", "0.15.0"],
    "library_index": ["0.2.0", "0.3.0", "0.4.0", "0.5.0", "0.6.0", "0.7.0", "0.8.0", "0.9.0", "0.10.0", "0.11.0", "0.12.0", "0.13.0", "0.14.0", "0.15.0"]
  },
  "frozen": [
    {
      "path": "godot_walk/room_catalog/contract_freeze_v1.json",
      "sha256": "<sha256>",
      "reason": "Contract freeze. Never edited.",
      "since_table_version": 1
    }
  ],
  "exceptions": [
    {
      "path": "godot_walk/source_library/batches/issue-195.json",
      "retired_literal": "godot_psx_room_kit-0.5.0.json",
      "reason": "The issue-195 batch is a historical replay. It must read the index it recorded.",
      "issue": 295,
      "approved_by": "operator",
      "expires": "never"
    }
  ]
}
```
The entry fields are:
| Field | Meaning |
|---|---|
| `id` | Stable key. It does not change when a path or version changes. |
| `class` | One class from section 4. |
| `path`, `path_glob` or `path_globs` | The artifact, the set of artifacts, or the set of artifact globs. |
| `version_field` | The JSON field that holds the version, or `file_name`. |
| `version` | The current value that the field must contain. |
| `file_version` | The chain token in the file name when the file name carries a different token from the version field. |
| `sha256` | The current hash for a single live file. |
| `owner` | `operator`, `worker` or `worker_then_operator`. |
| `bump` | The bump class. Examples: `operator`, `worker_write_then_operator_accept`, `new_file_only`. |
| `reader` | The function that reads it. |
| `newest_only` | `true` when a live reader may read only this version. |
| `history_only` | `true` when no live reader may read it. |
| `canonical_path` | The versioned canonical schema file, when the class uses a generated alias. |
| `alias_path` | The stable schema path that readers use. |
| `alias_sha256` | The hash of the generated alias. |

The `known_versions` map lists every version that may exist on disk. A file
whose version is not in the list is a leftover. The check fails it. A file
whose version is in the list but is not current is history. No live reader may
read it.

### 5.4 What is not in the table
The table does not list every historical file. It lists one entry per class and
a `known_versions` list. History files are found by their class glob and their
version. This keeps the table small while the check still sees every file.
The table does not store map SVGs, because an SVG has no version and no hash.
The map JSON is the record. The SVG is a view.

## 6. The single bump command
### 6.1 Command
```
python3 godot_walk/scripts/version_table.py bump \
  --entry <entry-id> \
  --version <new-version> \
  --issue <issue> \
  --reason "<text>" \
  --operator-comment <comment-id> \
  [--candidate <catalog.json>] \
  [--plan | --apply]
```
`--plan` is the default. It writes no file. It prints every action and every
file that will change. `--apply` writes the table and the class-specific files.
Only the operator may pass `--apply`. The command refuses to run when
`APPROVED_BY` is not `operator` or when the operator comment is missing.

### 6.2 What one bump does
1. It refuses a dirty worktree, except for the candidate file and the files
   that the bump will write.
2. It loads and validates the table.
3. It runs `library_upgrade.py preflight` against the candidate catalog. A
   hazard stops the bump.
4. It increments `table_version` by one.
5. It writes the class-specific new file:
   - `live_catalog`: the new catalog, the new snapshot and the new index.
   - `*_schema`: the new canonical schema and the generated alias.
   - a chain entry: the new chain files for the current catalog version.
   - a palette entry: the new registry file and its docs.
6. It updates the entry `version`, `sha256` and `path`.
7. It writes `version_table.json.sha256`.
8. It writes a bump receipt
   `godot_walk/room_catalog/version_table_receipts/<table_version>.json`.
   The receipt cites the old and new table hash, the operator comment, the
   reason, and every file the bump wrote.
9. It runs `version_table.py check`. The bump is complete only when the check
   exits 0.
10. It prints the worker refreshes and operator accepts that the new table
    still needs. The bump stays `state: pending` until they are complete.

### 6.3 What one bump must refuse
- A version string that is already in `known_versions` and is not the current
  version. A version must never have two contents.
- A new file at an existing path with different bytes.
- A missing operator comment.
- A change to a `frozen` file.
- A change to a `history_only` file.
- A schema alias that differs from its canonical file.
- A bump that increments more than one entry version but does not refresh the
  dependent chain files.
- A bump that leaves a live entry on an older version.

### 6.4 Worker refresh and operator accept
The bump command does not run `accept-module-metadata`, `accept-kit`,
`decide-integration`, or a `layout_eligible` change. Those steps stay operator
only. The bump prints them as pending work. The check fails until they are
done. The operator can run one batch-accept script (section 15.3) for the
mechanical accepts.

## 7. Frozen, pinned, immutable and history artifacts
### 7.1 Frozen files
A frozen file never changes. Examples: `contract_freeze_v1..v4.json`,
`footstep_materials_v0.1.0.json`, every `*.sha256`, every approval receipt,
every catalog admission decision and every evidence layout document.
The table stores the SHA-256. The check verifies it. The bump command refuses to
write a frozen file. A frozen file has no live reader. A history reader may
read it only to validate a historical record.

### 7.2 Immutable snapshots and indexes
One catalog version has one snapshot and one index. The names are fixed:
`<catalog_id>-<version>.json`. The bytes are immutable after the commit.
`write_deterministic()` refuses different bytes at the same path. A second
snapshot for one version therefore cannot get its own index. The table records
the current snapshot and index. Older snapshots and indexes are history. The
check fails a snapshot or an index whose version is not in `known_versions`, or
whose bytes differ from the value in the table for the current version.

### 7.3 Approval receipts
A receipt is frozen. It records `scope[].path` and `scope[].sha256`. The bump
command must not edit a receipt and must not edit a file that a receipt pins.
If a bump changes a pinned file, the check fails with
`receipt_scope_changed`. A new approval writes a new receipt file. The table
records every receipt path and hash in `frozen[]`. The receipt schema's
`issue_id` enum is generated from the receipt files and the table, not edited in
place.

### 7.4 Committed maps
A committed map is history. It pins its own `library_index`, its
`catalog_snapshot` and its `library_index.metadata_records[]`. A bump never
edits a map, a fill file or a drawing. A new map for a new index gets a new
`map_id`. The table records the current `map_generator` version and the map
schema. Old maps are `for_older_index`. The check does not fail them when:
1. the cited index is present and still hashes to the value the map records;
2. the cited snapshot is present and still hashes to the value the map records;
3. every pinned metadata record still matches its path and hash.
The check fails a map that cites an unknown index, a changed snapshot, or a
metadata record that no longer matches. It fails a map whose
`generator_version` is not in `known_versions`.

### 7.5 Migration of existing artifacts
The migration is a one-time `adopt` step. It writes the first table at
`table_version 1` and records the current state. It does not rename or rewrite a
file.
1. Every current live artifact gets an entry with its current version and hash.
2. Every frozen file gets a `frozen[]` record with its hash.
3. Every existing version in a class glob goes into `known_versions`.
4. Every chain-1, chain-2 and chain-3 file goes into history through its
   `chain_releases` row. Chain 4 is current.
5. Every `library_index_pins.json` pin is reviewed. A pin that covers a live
   artifact is removed in a table bump. A pin that covers a true frozen
   artifact moves to `frozen[]` with a reason.
6. Every hardcoded retired literal is either replaced by a table read or
   listed in `exceptions[]` with a reason and an operator approval.
7. The four schema files from #311 get canonical versioned copies and generated
   aliases. Their current bytes do not change. Only the path model changes.

The migration is a normal table bump. It has one operator comment, one bump
receipt and one check run. It changes no historical bytes.

### 7.6 The pin register
`library_index_pins.json` lets a stale artifact stay stale on purpose. That
rule conflicts with the operator rule that no file lingers on an old version.
The plan proposes to retire the register for versioned artifacts:
1. A pin is not a version. It is a frozen decision. Move each valid pin to
   `frozen[]` in the table with a reason, an issue and an operator approval.
2. A pin that covers an artifact a live reader needs is not valid. The check
   fails it.
3. The table check reads `frozen[]` and replaces the postcheck pin lookup.
4. The pin register file stays as a frozen historical file after the move. No
   code writes it.

If the operator rejects this, the fallback is to keep the register but add
`table_version` to every pin. A bump then invalidates every pin. The operator
must re-approve each pin in the same bump. This is more work for the operator,
so the plan recommends retirement.

## 8. Per-class bump and refusal rules
### 8.1 The rule table
| Class | What bumps it | Who rewrites | Leftover old file is detected by | In-place edit is refused by |
|---|---|---|---|---|
| `live_catalog` | A catalog content change or a version change | Operator, with `bump --apply` | The table has one catalog path; a second catalog candidate is a bump input, not a live file | The table hash; a git diff without a `table_version` change |
| `catalog_snapshot` | The catalog bump | Operator, with `bump --apply` | A snapshot version not in `known_versions`; two snapshots for one version | `write_deterministic`; the table hash |
| `library_index` | The catalog bump | Operator, with `bump --apply` | An index version not in `known_versions`; two indexes for one version | `write_deterministic`; the table hash |
| `map_schema` | A map contract change | Worker writes the canonical schema; operator approves the bump | A schema file not in `known_versions`; a map that cites an unknown schema | The alias hash; the canonical hash |
| `map_fill_schema` | A fill contract change | Worker writes the canonical schema; operator approves | Same as `map_schema` | Same as `map_schema` |
| `poetics_schema` | A poetics contract change | Worker writes the canonical schema; operator approves | Same as `map_schema` | Same as `map_schema` |
| `profile_schema` | A profile contract change | Worker writes the canonical schema; operator approves | Same as `map_schema` | Same as `map_schema` |
| `t6_schema` | A T6 contract change | Worker writes the canonical schema; operator approves | Same as `map_schema` | Same as `map_schema` |
| `descriptor_schema` | A descriptor contract change | Worker writes the canonical schema; operator approves | Same as `map_schema` | Same as `map_schema` |
| `metadata_schema` | A metadata contract change | Worker writes the canonical schema; operator approves | Same as `map_schema` | Same as `map_schema` |
| `receipt_schema` | A new receipt issue or a receipt contract change | Worker regenerates the enum; operator approves | A receipt issue not in the generated list | The schema alias hash; the receipt hash |
| `source_draft` | A catalog bump | Worker runs `refresh-module-metadata` | A versioned draft whose catalog version is not current and not in `known_versions` | The file hash; the ledger event hash |
| `source_accepted` | A catalog bump | Operator runs `accept-module-metadata` | Same as `source_draft` | Same as `source_draft` |
| `kit_draft` | A catalog bump | Worker runs `refresh-kit` | Same as `source_draft` | Same as `source_draft` |
| `kit_accepted` | A catalog bump | Operator runs `accept-kit` | Same as `source_draft` | Same as `source_draft` |
| `module_profile` | A chain bump | Worker runs `backfill_module_profiles.py build` | A `-vN` profile whose `N` is not the current chain and is not a history chain | `module_chain_versions.check`; the table hash |
| `module_profile_t6` | A chain bump | Worker runs `module_profile_t6.py build` | Same as `module_profile` | Same as `module_profile` |
| `module_descriptor` | A chain bump | Worker runs `module_surface_palette.py build` | Same as `module_profile` | Same as `module_profile` |
| `module_acoustics` | A chain bump | Worker runs the current acoustic builder | An acoustic file whose version is not the current chain and not in `known_versions` | The `.sha256` pin; the table hash |
| `surface_coverage` | A chain bump | Worker runs `module_surface_palette.py build` | A coverage file whose version is not current; a `report_version` that differs from the file version | The table hash |
| `surface_mapping` | A chain bump | Worker runs `module_surface_palette.py build` | A mapping file whose version is not current; a heading that differs from the file version | The table hash; the receipt scope |
| `module_metadata` | A chain bump | Worker runs `module_metadata.py` | A `-vN` record whose `N` is not the current chain | `module_chain_versions.check`; the table hash |
| `map_generator` | A generator code change | Worker writes the code; operator approves the bump | A map whose `generator_version` is unknown | The table hash; the source constant |
| `shape_room_generator` | A shape generator code change | Worker writes the code; operator approves | A layout whose generator version is unknown | The table hash; the source constant |
| `palette_registry` | A palette change | Worker writes the new registry and docs; operator approves | A registry version not in `known_versions` | The table hash |
| `generation_template` | A template change | Worker writes the new template; operator approves | A `template_ref.version` that is not current | The table hash; the schema const |
| `library_index_generator` | An index builder change | Worker writes the code; operator approves | An index with an unknown `index_generator_version` | The table hash |
| `committed_map` | A new map only | Worker generates a new map | A map with an unknown `generator_version`; a map bound to an unknown index | Never edit; the map hash is a seal |
| `integration_proposal` | A new proposal only | Worker runs `propose-integrations` | A proposal bound to an unknown index | Never edit; the event hash |
| `approval_receipt` | A new receipt only | Operator issues a new receipt | A receipt hash mismatch | Frozen; the table hash |
| `hash_pin` | A new pin only | Operator | A target hash mismatch | Frozen; the table hash |

### 8.2 Schema canonical files and generated aliases
The four schema files that #311 edited in place are:
`module_metadata.schema.json`, `module_profile_t6.schema.json`,
`module_surface_palette.schema.json` and
`operator_approval_receipt.schema.json`.

The plan proposes this model for every schema contract:
1. The canonical file is versioned:
   `godot_walk/room_catalog/schemas/<name>-<version>.schema.json`.
2. The stable path stays as an alias: `godot_walk/room_catalog/<name>.schema.json`.
3. The bump command writes the canonical file and copies it byte-for-byte to
   the alias.
4. The table records `canonical_path`, `alias_path` and `alias_sha256`.
5. A reader uses the alias path. It does not hardcode a version.
6. The old canonical file stays as history after the first bump under this model.
   A history validator may read it.
7. An edit to the alias without a bump fails `schema_alias_drift`. An edit to
   the canonical file without a bump fails `schema_canonical_changed`.

This model keeps `$ref` paths stable. It also removes the in-place edit that
#311 made. The schema `$id` can stay stable, because the alias path is stable.
The version const inside the schema changes only when the bump writes a new
canonical file and regenerates the alias.

For the receipt schema, the `issue_id` enum is generated from the receipt files
and the table. It is not hand-edited. `operator_approval_receipts.py:16`
(`APPROVED_ISSUE_IDS`) and the two enum lines in the schema move to the table.

### 8.3 What a worker may write
A worker may:
- write a new canonical schema file;
- write a new chain record;
- write a new draft;
- write a new acoustic record;
- write a new coverage or mapping report;
- write a new map;
- write a new proposal;
- write a new table proposal, but not apply it.

A worker may not:
- edit `catalog.json`;
- edit a snapshot, an index, a receipt, a pin or a frozen file;
- edit an accepted metadata record;
- edit a committed map, a fill file or a drawing;
- apply a table bump.

## 9. The five live hardcoded `0.5.0` references
The #307 report listed five live paths. The line numbers moved since #307. The
current lines are below.

| # | File and line | What it does today | Move to the table | Test | Operator decision |
|---|---|---|---|---|---|
| 1 | `module_poetics.py:44` (`DEFAULT_INDEX`) | The default index for `validate`, `kit` and `refresh` (`:257`, `:259`, `:266`). It names `godot_psx_room_kit-0.5.0.json`. | Replace with `version_table.current_index()`. The CLI default becomes the current index. An explicit `--index` still reads a named history index. | `test_module_poetics.py`: default `validate` reads the current index; an explicit `--index 0.5.0` still reads the old index. | D1: approve that the default moves to current. |
| 2 | `template_batch_ingest.py:50` (`LIBRARY_INDEX_PATH`) | Validates and replays the issue-195 batch against `0.5.0` (`:324`, `:370`). | Read the index from the batch descriptor `godot_walk/source_library/batches/issue-195.json`. Add a `library_index` field to the descriptor. The table lists the batch in `exceptions[]` with the reason. | `test_template_batch_ingest.py`: the replay uses the recorded index; a missing field fails loudly. | D2: keep the historical replay, or retire it. |
| 3 | `module_acoustics.py:34` (`INDEX`) | The legacy `generate` command loads the `0.5.0` library (`:251`). | Replace with `version_table.current_index()`. The legacy `generate` output `module_acoustics.json` is history. The v0.2.0 and later builders keep their own explicit versions. | `test_module_acoustics.py`: `generate` uses the current index; the history outputs do not change. | D3: approve the current index for the legacy command, or retire it. |
| 4 | `module_acoustics_v2.py:12` and `:50` | Imports `INDEX` from `module_acoustics` and loads the `0.5.0` library. | Remove the import. Add an explicit `index_path` argument to `mapping_document()`. The v0.2.0 builder is history-only; it reads the `0.5.0` index from the table `exceptions[]` or from the caller. | `test_module_acoustics_v2.py`: the builder reads the recorded index; a missing index fails. | D3: keep the v0.2.0 rebuild path, or retire it. |
| 5 | `backfill_module_profiles.py:54` (`INDEX`) and `:55` (`CATALOG_VERSION`) | The live profile builder and `module_chain_versions.py:28` import these constants. | Replace with `version_table.current_index()` and `version_table.current_catalog_version()`. Move `CHAIN3_INDEX` (`:56`) and `FROZEN_INDEX` (`:57`) to `chain_releases[]` history rows. `module_chain_versions.py:28` imports the table function, not a constant. | `test_module_chain_versions.py` and `test_module_profiles.py`: the current chain reads the table; a fixture with an old index fails. | D1: approve that the current chain reads the table only. |

The map-bound reads stay as they are:
- `gmap_module_rules.py:333` and `gmap_palette.py:277` load
  `document["library_index"]["path"]`. That is the map's own index. It is by
  design (#307 section 7.1, section 8.5). The table must not override it.
- The legacy map validation in `gmap_validate.py` reads the index that the map
  cites. It is by design.
- `gmap_library.load_pinned_library()` (`:172-208`) reads the map's pinned
  records. It is by design.

A live reader that is not map-bound must use the table. A map-bound reader must
use the map. The check distinguishes the two classes.

## 10. The #311 schema edits and the chain drift
### 10.1 The four schema files edited in place
#311 changed these files in place:
| File | Old value | New value at #311 | Current value | Move to the table |
|---|---|---|---|---|
| `module_metadata.schema.json` | `metadata_version` 1.0.0; nested descriptor 0.1.0 | 1.1.0; 0.2.0 | 1.2.0; 0.3.0 | New canonical `schemas/module_metadata-1.2.0.schema.json`; generated alias; table entry `metadata_schema`. |
| `module_profile_t6.schema.json` | `profile_version` 0.1.0 | 0.2.0 | 0.3.0 | New canonical `schemas/module_profile_t6-0.3.0.schema.json`; generated alias; table entry `t6_schema`. |
| `module_surface_palette.schema.json` | `descriptor_version` 0.1.0 | 0.2.0 | 0.3.0 | New canonical `schemas/module_surface_palette-0.3.0.schema.json`; generated alias; table entry `descriptor_schema`. |
| `operator_approval_receipt.schema.json` | `issue_id` enum 216-219 | 216-219 + 311 | same | Generate the enum from the receipt files and `approval_issues[]` in the table; table entry `receipt_schema`. |

The four generator modules that #311 also edited in place are
`module_profile.py` (`PROFILE_VERSION`), `module_profile_t6.py`
(`PROFILE_VERSION`), `module_surface_palette.py` (`DESCRIPTOR_VERSION`) and
`module_metadata.py` (`METADATA_VERSION`). Their constants move into the
`chain_releases[]` row. `module_chain_versions.py` reads the row. It does not
import a version constant.

### 10.2 The chain drift
#311 measured that 0 of 12 admitted modules were on the newest chain. The 11
legacy chain-1 files were bound to `0.5.0`/`0.11.0`. The chevron v2 module was
also stale. #311 built chain 2 for 12 modules. #318 built chain 3 for 13
modules. #317 built chain 4 for 15 modules.

The table must prevent the next drift:
1. `chain_releases[]` has one row for each chain. Only one row has
   `current: true`.
2. A chain row records every version token: profile file, profile contract, T6
   file, T6 contract, descriptor file, descriptor contract, acoustic file,
   acoustic contract, metadata file, metadata contract, coverage file and
   mapping file.
3. `module_chain_versions.py` reads the current row. It checks every admitted
   module for every current chain file. It rejects any file that cites a
   non-current row.
4. The table check scans the chain globs. A chain file whose token is not in
   the current row and not in a history row fails with `leftover_chain_file`.
5. A module that has no current chain file fails with `missing_chain_file`.
6. A chain rebuild is a table bump. The worker writes the new chain files. The
   operator accepts the new metadata. The table moves `current` to the new row
   only after the accepts are complete.

Current chain-4 values to record:
`profile v4 / module-profile-0.3.0`; `t6 v4 /
module-profile-t6-0.3.0`; `descriptor v4 / module-surface-palette-0.3.0`;
`acoustics v0.7.0 / module-acoustics-0.7.0`; `metadata v4 /
module-metadata-1.2.0`; `coverage v0.6.0`; `mapping v0.6.0`.

The coverage drift is a concrete example: the `v0.5.0` file carried a
`report_version` at `module_surface_palette.py:351` of
`module-surface-palette-coverage-0.4.0`. Issue #328 fixed it with a versioned
bump: `v0.6.0` carries `module-surface-palette-coverage-0.6.0`, and the `v0.5.0`
file stays as history. The table row must record both the file version and the
field version. The check fails when they differ.

The profile record has a related gap. `module_profile.schema.json:31-34` accepts
any string that matches `^module-profile-[0-9]+\.[0-9]+\.[0-9]+$`. No code
checks the exact value. `module_chain_versions.py` checks the T6, descriptor and
metadata versions, but it does not check the profile version. The table row
adds the exact value and the check reads it. This is how the table closes a gap
that the current chain guard cannot see.

## 11. The consistency check
### 11.1 Command
```
python3 godot_walk/scripts/version_table.py check \
  [--base <git-ref>] \
  [--report <path>] \
  [--strict]
```
The command reads the table, the repository and the git diff. It writes no
repository file except an optional report. It prints JSON to standard output.

### 11.2 What the check proves
| Check | Failure code |
|---|---|
| The table exists and matches `version_table.schema.json`. | `table_invalid` |
| The table hash matches `version_table.json.sha256`. | `table_hash_changed` |
| Every entry's `version` equals the value in the artifact. | `version_mismatch` |
| Every versioned file has a version in `known_versions` or in a current entry. | `leftover_version` |
| Every frozen file matches its table hash. | `frozen_changed` |
| Every schema alias matches its canonical schema. | `schema_alias_drift` |
| Every current chain file matches the current `chain_releases[]` row. | `chain_drift` |
| Every admitted module has every current chain file. | `missing_chain_file` |
| Every `library_upgrade.py postcheck` artifact is current, pinned, frozen, superseded or for an older index. | `binding_stale` |
| Every receipt `scope[]` hash matches. | `receipt_scope_changed` |
| Every map's pinned records and cited index and snapshot still match. | `map_seal_changed` |
| No live code contains a retired literal outside `exceptions[]`. | `retired_literal` |
| Every runtime-layer, process-contract, tool and policy version const has a table row or a reasoned exclusion. | `unclassified_version_const` |
| A changed versioned file is accompanied by a `table_version` increase and a matching table row. | `in_place_edit` |
| No live reader imports a `history_only` module or reads a `history_only` path. | `history_read` |

### 11.3 Exit codes
| Code | Meaning |
|---|---|
| 0 | Every artifact agrees with the table. Every seal holds. |
| 1 | At least one artifact disagrees with the table, or one seal is broken. The report names each failure with a code, a path, the expected value and the found value. |
| 2 | The table is missing or invalid. The input is not valid. |

The check must fail closed. A missing table is exit 2. The check must not treat a
missing table as "not applicable". A missing report from a bump is a failure.

### 11.4 Place in the postcheck
`library_upgrade.py postcheck` calls `version_table.check()` before it collects
the library artifacts. It adds a `version_table` block to `POSTCHECK.json`:
```json
{
  "version_table": {
    "table_version": 3,
    "entries_checked": 45,
    "failures": [],
    "exit_code": 0,
    "runtime_layers": [],
    "process_contracts": []
  }
}
```
The postcheck returns 1 when the table check returns 1. It returns 2 when the
table check returns 2. The existing artifact groups stay unchanged. The
postcheck report is not complete unless the table block is present.
`runtime_layers` and `process_contracts` list every row of those classes with
its id, path, version and version field.

The same check runs in two more places:
1. A pre-commit hook runs `version_table.py check --base HEAD`. It blocks a
   commit that edits a versioned file without a table bump.
2. A CI job runs `version_table.py check --base origin/main --strict`. The
   current CI is Rust only (`.forgejo/workflows/ci.yml`). The plan adds a
   Python job or a separate `scripts/check_versions.sh` that the CI calls.

## 12. Versioning
### 12.1 The rules
1. `table_version` is a positive integer. It increases by one on every bump.
2. Each entry has one current `version` string. The string format is
   `[0-9A-Za-z][0-9A-Za-z._-]*`.
3. One bump writes one new version per changed class. It does not reuse a
   version for different content.
4. A version, a snapshot and an index are immutable after the commit.
5. A file name that contains a version is immutable after the commit.
6. The system never rewrites an event. The sequence numbers stay contiguous.
7. A live reader reads only the current entry. It has no fallback to an older
   version and no per-artifact `--version` selection.
8. A history reader reads a named historical file. It is not a live reader and
   must not feed generation.
9. A bump refreshes every dependent artifact. An artifact that records a
   version must not stay on the old value.
10. A doc, palette or template version is a table entry. A change to it is a
    bump. The bump does not have to change the catalog version, but it does
    change `table_version`.
11. The table is the only source for current versions. Live code must not
    hardcode a version path, a version const or an index name.
12. If a required value is absent, the reader fails. It does not guess and it
    does not fall back.

### 12.2 What "any change upgrades all" means in practice
A schema-only change does this:
1. The worker writes a new canonical schema and a table proposal.
2. The operator runs `bump --entry metadata_schema --version 1.3.0 --apply`.
3. `table_version` increases.
4. The bump writes the generated alias.
5. The chain rows that cite the metadata contract are marked pending.
6. The worker refreshes the chain files.
7. The operator accepts the new metadata.
8. The check passes. The old schema and the old chain files are history.

A catalog change does the same, plus the new snapshot and index. A palette-only
change does the same for the palette entry and every map generator that cites
it. The `table_version` is the proof that all of these steps happened in one
approved change.

### 12.3 No downgrade
A reader may not select an older version. A writer may not write an older
version over a newer one. A rollback is a new version with the old content
(plan section 10 of `docs/LIBRARY_INDEX_UPGRADE_PROCESS.md`). The table records
the new version. The old files stay as history.

## 13. Quality check
Before the operator approves a bump, a person checks these points. The check
must fail closed.
1. The table schema validation passes.
2. `version_table.py check` exits 0.
3. `library_upgrade.py preflight` exits 0 on the candidate catalog.
4. The bump adds exactly one new snapshot and one new index. It changes no
   frozen file.
5. Every entry is `current`. No live entry is on an older version.
6. Every frozen file hash matches. Every receipt scope hash matches.
7. Every map that cites an older index is still sealed and is reported as
   `for_older_index`.
8. Every retired literal is gone from live code, or it is in `exceptions[]`
   with an operator approval.
9. `python3 -m pytest -q godot_walk/scripts` passes.
10. `python3 godot_walk/scripts/template_validate.py` returns
    `{"valid": true}`.
11. `python3 godot_walk/scripts/module_chain_versions.py check` returns
    `{"valid": true}`.
12. The bump receipt exists and cites the operator comment.
A missing item stops the bump.

## 14. Phases
Each phase is one issue and one loop. Each phase leaves the repository valid.
Phase 0 is the approval of this plan. No phase starts before the operator
approves the plan and the phase scope.

| Phase | Scope | Files | Tests | Risk | Operator gate |
|---|---|---|---|---|---|
| 0 | Approve this plan. | `docs/GLOBAL_VERSION_TABLE_PLAN.md` | None. | None. | Operator approval. |
| 1 | Add the table schema, an empty table and the loader. Add `version_table.py show` and `adopt --dry-run`. | `godot_walk/room_catalog/version_table.schema.json`, `version_table.json`, `godot_walk/scripts/version_table.py`, `godot_walk/scripts/test_version_table.py` | Load a valid table. Reject a duplicate id. Reject an unknown class. Reject a malformed hash. `adopt --dry-run` is idempotent. | Low. | Approve the initial table content. |
| 2 | `adopt --apply` at `table_version 1`. Record every current artifact, every frozen file and every known version. Add the check in report-only mode to the postcheck. | `version_table.json`, `version_table.py`, `library_upgrade.py`, `test_version_table.py`, `test_library_upgrade.py` | The live check exits 0 after the baseline. A fixture with a wrong version exits 1. A fixture with a changed frozen file exits 1. The postcheck report has a `version_table` block. | Low to medium. | Approve the baseline and the exceptions. |
| 3a | Move the live index reads to the table: `module_poetics.py`, `backfill_module_profiles.py`, `module_chain_versions.py`. | Those three files, plus `test_module_poetics.py`, `test_module_profiles.py`, `test_module_chain_versions.py`, `test_version_table.py` | The default poetics command reads the current index. The chain check reads the table. A fixture with an old index fails. | Medium. | D1. |
| 3b | Move the history-only reads: `template_batch_ingest.py`, `module_acoustics.py`, `module_acoustics_v2.py`. Add the batch index field. | Those three files, `godot_walk/source_library/batches/issue-195.json`, tests | The issue-195 replay reads its recorded index. The v0.2.0 builder reads its recorded index. A missing field fails loudly. | Medium. | D2 and D3. |
| 4 | Add canonical schema files and generated aliases for the four #311 schemas. Generate the receipt issue list from the table. | The four schemas, new `schemas/*.schema.json`, `version_table.py`, `module_metadata.py`, `template_validate.py`, `operator_approval_receipts.py`, tests | Alias equals canonical. An alias edit fails. An in-place canonical edit fails. The receipt enum matches the receipt files. | High. | Approve the schema version numbers. |
| 5 | Add `chain_releases[]` and make the chain check table-driven. Fix the coverage `report_version`. | `version_table.py`, `module_chain_versions.py`, `module_surface_palette.py`, `test_module_chain_versions.py`, `test_module_surface_palette.py` | Chain 4 passes. A v3 profile fails. A coverage `report_version` mismatch fails. | Medium. | Approve the chain-4 row. |
| 6 | Add `bump --plan` and `bump --apply` for the catalog path only. | `version_table.py`, `library_upgrade.py`, tests | A dry run writes nothing. An apply writes one snapshot and one index and increments `table_version`. A second apply of the same version fails. An in-place edit fails. | High. | Operator runs the apply on a test candidate. |
| 7 | Make the check blocking in the postcheck and add the pre-commit/CI hook. Add the retired-literal scan. | `version_table.py`, `library_upgrade.py`, `scripts/check_versions.sh`, `.forgejo/workflows/ci.yml`, tests | The postcheck exits 1 on drift. The hook blocks an in-place edit. The literal scan finds the five old refs unless they are fixed or listed. | Medium. | Approve blocking enforcement. |
| 8 | Retire `library_index_pins.json` for versioned artifacts. Move valid pins to `frozen[]`. Add the batch-accept script. | `library_index_pins.py`, `version_table.py`, `module_metadata_accept.py`, `module_poetics.py`, tests | A live artifact with a pin fails. A frozen artifact with a reason passes. The batch accept writes N records with one approval and no integration decision. | High. | Operator runs the batch accept. |
| 9 | Remove the old constants and update the docs. | `backfill_module_profiles.py`, `module_poetics.py`, `module_acoustics.py`, `module_acoustics_v2.py`, `template_batch_ingest.py`, `docs/LIBRARY_INDEX_UPGRADE_PROCESS.md`, `docs/GLOBAL_VERSION_TABLE_PLAN.md` | No retired literal in live code. The full suite passes. The postcheck exits 0. | Low. | Review. |
| 10 | Record the runtime layers and the process contracts. Record the excluded tool and policy classes with a reason. | `version_table.json`, `version_table.py`, `test_version_table.py` | The table lists every runtime layer and process contract. A new unclassified version const fails. | Low. | D19. |

Phase 1 and phase 2 do not change behavior. Phase 3 changes default reads. Phase
4 changes schema paths. Phase 5 changes the chain guard. Phase 6 adds the bump.
Phase 7 enforces the check. Phase 8 removes pins. Phase 9 removes the old
constants.

Status at 2026-12-02 (phase 9, #329): phase 1 (#320), phase 2 (#321), phase 2b
(#323), phase 3a (#324), phase 3b (#325), phase 4 (#326), phase 5 (#327 and
#328) and phase 9 (#329) are done. Phase 6a (#330) adds the bump plan, apply and
complete. Phase 6b (#331) adds the worker refresh and the operator accept
script.

Status at 2026-12-03 (phase 7, #334): phase 7 is done. `library_upgrade.py
postcheck` exits 1 on any `version_table.py check` failure. `check_versions.sh`
runs the table check, the module-chain check and the retired-literal scan. The
installer copies the opt-in pre-commit hook and never writes to `.git/hooks` on
its own.

Status at 2026-12-03 (phase 10, #335): phase 10 is done. `runtime_layer` and
`process_contract` rows record every runtime layer and process contract without
binding them to the catalog. `excluded_classes[]` records tool provenance and
policy versions with a reason. The check fails a new tracked version const until
it is classified. Phase 8 stays deferred (Amendment 1, A1.1). The history text
above is kept.

Status at 2026-12-04 (phase 8, #336): phase 8 is done. `library_index_pins.json`
is a frozen historical file and the table no longer has a live pin entry. The
check fails a pin on a live artifact and passes a pin on a frozen artifact;
`frozen_records()` is the migration helper. `version_table.py accept-pending`
writes every pending source and kit accepted record from one operator approval,
refuses a draft that does not re-derive, and never decides an integration or
changes `layout_eligible`. The operator runs it; the worker only wrote and
tested it.

## 15. Operator-only steps and batchable accepts
### 15.1 Steps that stay operator-only
| Step | Why |
|---|---|
| `accept-module-metadata` | It writes the authoritative record that proposals use. |
| `accept-kit` | It writes the kit accepted record and its ledger record. |
| `decide-integration` | It records a design choice. |
| `layout_eligible` | It changes which modules may be placed. It is a catalog change. |
| `registration_accepted` and `scale_calibrated` | They approve visual and scale registration. |
| `catalog_version` bump | The catalog is the root of the change. |
| `version_table.py bump --apply` | The table is the single source. |
| Schema version approval | A contract change affects every consumer. |
| Pin retirement or migration | A pin is an operator decision. |
| Approval receipt issuance | A receipt records a human approval. |

### 15.2 Accepts that can be batched
`accept-module-metadata` and `accept-kit` are mechanical when these conditions
hold:
1. The draft is current for the table.
2. The draft re-derives byte-identically, or every `content_changed` entry has
   an operator approval.
3. The operator has approved the chain or the bump in the issue.
4. No `decide-integration` or `layout_eligible` change is part of the batch.

When the conditions hold, one script can write both classes:
```
python3 godot_walk/scripts/version_table.py accept-pending \
  --issue <issue> \
  --reason "<text>" \
  --operator-comment <comment-id> \
  [--dry-run]
```
The script:
1. Lists every pending draft and every pending accepted record.
2. Prints the draft hash, the index, the snapshot and `content_changed`.
3. Refuses if one draft does not re-derive and has no approved
   `content_changed`.
4. Writes the accepted records and the ledger events in one run.
5. Updates the table entries.
6. Prints a summary.
The operator runs it once. It does not decide an integration and it does not
change `layout_eligible`.

### 15.3 Accepts that cannot be batched
`decide-integration` stays per map and per module. A single decision can change
the maze layout. It must have its own evidence and its own operator comment.
`registration_accepted` and `scale_calibrated` stay one catalog bump after a
human review. They can be one bump, but not one automated decision.

## 16. Operator decisions
Each decision has a recommendation. The operator may accept or change it.
| ID | Decision | Recommendation |
|---|---|---|
| D1 | Does the default `module_poetics` command read the current index? | Yes. The default reads the table. An explicit `--index` reads history. |
| D2 | Does the issue-195 batch replay stay? | Keep it. Make the index explicit in the batch descriptor. List it in `exceptions[]`. Do not let it read a live default. |
| D3 | Do the legacy acoustic v0.1.0 and v0.2.0 builders stay? | Keep them as history-only builders with an explicit index argument. Do not import a live constant. |
| D4 | One shared version string or one `table_version` plus per-entry versions? | One `table_version` plus per-entry versions. A shared string cannot represent a schema integer and a catalog semantic version. |
| D5 | Where does the table live? | `godot_walk/room_catalog/version_table.json` with a schema and a `.sha256`. |
| D6 | Schema files: in-place edit or canonical plus alias? | Canonical versioned file plus generated stable alias. This removes the #311 in-place edit. |
| D7 | Retire `library_index_pins.json`? | Yes, for versioned artifacts. Move valid pins to `frozen[]` with a reason. Keep the old file frozen. |
| D8 | Is the table check blocking? | Yes. Blocking in the postcheck, the pre-commit hook and CI. |
| D9 | Who may bump a non-catalog entry? | The operator only. A worker may prepare a plan. |
| D10 | Batch the mechanical accepts? | Yes, with `accept-pending`. Keep `decide-integration` per proposal. |
| D11 | New seed or versioned `map_id` for a rebound map? | Use a new seed now. A versioned `map_id` is a code change and its own issue. |
| D12 | What does the baseline do with the current drift? | Record it in `exceptions[]` with an issue and an operator approval. Fix it phase by phase. Do not hide it. |
| D13 | The coverage `report_version` says `0.4.0` in a `v0.5.0` file. | Fix it in phase 5. The check fails the mismatch after phase 5. |
| D14 | The map CLI default is `gmap-0.2.0`. | Change the default to the current generator in phase 5 or phase 6. Record the old default as history. |
| D15 | The receipt `issue_id` enum is hand-edited. | Generate it from the receipt files and the table. |
| D16 | Does a schema-only change bump the catalog version? | No. It bumps `table_version` and the schema entry. The catalog version changes only when the catalog changes. |
| D17 | Does a doc or palette change bump the table? | Yes, if the doc or palette is a table entry. Any change upgrades the table. |
| D18 | How much history does the table list? | One `known_versions` list per class plus one `chain_releases[]` row per chain. Do not list every historical file. Git holds the bytes. |
| D19 | Does the table include the runtime layers and process contracts in section 4.8? | Include `runtime_layer` and `process_contract` rows. Exclude tool provenance and policy versions with a recorded reason. |

## 17. Open questions
1. Does the operator want the table to be a JSON file, or a small generated
   Markdown table plus a JSON file? **Recommendation:** JSON is the source. A
   generated Markdown view is optional.
2. Does the operator want `version_table.py` to replace
   `library_upgrade.py postcheck`, or to sit inside it? **Recommendation:** sit
   inside it. Keep one postcheck command and one report.
3. Does a bump require a clean worktree? **Recommendation:** yes, except for the
   candidate and the files that the bump writes. This makes the in-place edit
   check reliable.
4. Does the table need a cryptographic signature? **Recommendation:** a
   `.sha256` pin is sufficient for this repository. A signature is a separate
   security decision.
5. May a worker write a canonical schema file without an operator approval?
   **Recommendation:** yes, as a proposal. The table row stays pending until the
   operator approves.
6. May a history reader live in the same module as a live reader?
   **Recommendation:** no. Put history readers in a `*_history.py` module or
   behind an explicit flag. The check can then scan imports.
7. Does an old map need revalidation on every bump? **Recommendation:** no. It
   pins its own index and snapshot. The postcheck validates it on demand and
   reports it as `for_older_index`.
8. Does a new map need a new `map_id` rule now? **Recommendation:** keep the
   new-seed rule for this plan. Open a separate issue for a versioned
   `map_id_for()`.
9. Does the table cover the `splat_walk` Rust crate versions and the Godot
   project version? **Recommendation:** no. This table covers the catalog,
   schema, metadata, map and palette pipeline, plus the runtime layers and
   process contracts in section 4.8. A Rust crate version is a separate release
   process.
10. Does an old approval receipt stay valid after a chain rebuild?
    **Recommendation:** it stays valid only for the files it pins. It does not
    approve the new files. A new receipt is needed for a new chain if the
    operator wants forward approval.
11. Does the check run on a machine without `git`? **Recommendation:** the check
    uses the table hashes when `git` is absent. The in-place edit check is
    weaker there. CI and the pre-commit hook always have `git`.
12. How does the table handle a file that is both history and a seal target?
    **Recommendation:** the seal wins. A frozen file is in `frozen[]` with a
    hash. It is not a live entry.

## Appendix A: Current drift measured on 2026-11-30
| Drift | Value measured | Source |
|---|---|---|
| Live code names the `0.5.0` index | 5 references | Section 9; #307 section 8.5 |
| Coverage file version vs `report_version` | file `v0.5.0`, field `0.4.0` | `module_surface_palette.py:25-27`, `:351` |
| Map CLI default vs newest generator | default `gmap-0.2.0`, newest `gmap-0.14.0` | `generative_map.py:136`, `gmap_build.py:31` |
| Palette registry default vs newest registry | default `0.2.0`, newest `0.3.0` | `gmap_palette_registry.py:120`, `:33` |
| Chain file token vs contract version | file `v4`, profile `0.3.0`, metadata `1.2.0` | `backfill_module_profiles.py:100-103`, `module_profile.py:23`, `module_metadata.py:31-32` |
| Profile `profile_version` has no exact check | Any `module-profile-X.Y.Z` passes | `module_profile.schema.json:31-34`; `module_chain_versions.py` |
| Schema consts edited in place | 4 files | Section 10.1; #311 diff |
| Modules on the newest chain before #311 | 0 of 12 | #311 REPORT section 0 |
| Broken seals at the current tree | 0 | Postcheck run on 2026-11-30 |

## Appendix B: Commands that this plan uses
```
python3 godot_walk/scripts/version_table.py adopt --dry-run
python3 godot_walk/scripts/version_table.py adopt --apply
python3 godot_walk/scripts/version_table.py check
python3 godot_walk/scripts/version_table.py check --base HEAD
python3 godot_walk/scripts/version_table.py bump --entry catalog --version 0.16.0 --issue <n> --reason "<text>" --operator-comment <id> --candidate <catalog.json>
python3 godot_walk/scripts/version_table.py bump --entry catalog --version 0.16.0 --issue <n> --reason "<text>" --operator-comment <id> --candidate <catalog.json> --apply
python3 godot_walk/scripts/version_table.py accept-pending --issue <n> --reason "<text>" --operator-comment <id> --dry-run
python3 godot_walk/scripts/library_upgrade.py preflight --candidate <catalog.json> --issue <n>
python3 godot_walk/scripts/library_upgrade.py postcheck
python3 godot_walk/scripts/module_chain_versions.py check
python3 godot_walk/scripts/template_validate.py
python3 -m pytest -q godot_walk/scripts
```

## Appendix C: Code points this plan depends on
| Point | File and line |
|---|---|
| Current index selection | `integration_preconditions.py:34-56` |
| Index build and verification | `library_index.py:183-259` |
| Index file naming | `library_index.py:208-230` |
| Upgrade inventory classes | `library_upgrade_inventory.py:33-71` |
| Upgrade preflight and postcheck | `library_upgrade.py:79-662` |
| Pin register | `library_index_pins.py:22-115` |
| Map schema newest-only | `module_integration_stages.py:43`, `:126-152` |
| Schema dispatch | `template_validate.py:31-68`, `:596` |
| Metadata resolution | `module_metadata_lookup.py:82-108` |
| Pinned map validation | `gmap_library.py:172-208` |
| Chain guard | `module_chain_versions.py:28-164` |
| Versioned poetics names | `module_poetics_paths.py:19-68` |
| Profile builder | `backfill_module_profiles.py:54-103` |
| Acoustic builders | `module_acoustics.py:34-251`; `module_acoustics_v2.py:12-50`; `module_acoustics_v7.py:15-22` |
| Surface reports | `module_surface_palette.py:14-30`, `:351`, `:360` |
| Strict metadata | `module_metadata.py:25-32`, `:95-120` |
| Map generator | `gmap_build.py:17-31`, `:274-276` |
| Palette registry | `gmap_palette_registry.py:20-36`, `:120`; `gmap_palette.py:42-43` |
| Template version | `gmap_template.py:14`; `module_profile.py:24`; `template_batch_ingest.py:53` |
| Receipt rules | `operator_approval_receipts.py:14-28` |
| Frozen and history readers | `library_upgrade_inventory.py:60-71`, `:252-355` |

## Appendix D: Approval sheet
| # | Item | Approved |
|---|---|---|
| 1 | The table is the single source at `godot_walk/room_catalog/version_table.json`. | |
| 2 | One `table_version` integer plus one version string per entry. | |
| 3 | The entry fields in section 5.3. | |
| 4 | The bump command in section 6. | |
| 5 | Canonical schema plus generated alias in section 8.2. | |
| 6 | History is kept, never edited and never read by live code. | |
| 7 | Pin retirement in section 7.6. | |
| 8 | The check and exit codes in section 11. | |
| 9 | The check is blocking in the postcheck, the pre-commit hook and CI. | |
| 10 | The phases in section 14. | |
| 11 | The batch accept in section 15.3. | |
| 12 | D1, D2, D3, D6, D7, D8, D11, D13 and D19. | |
| 13 | The open questions in section 17. | |

## Amendment 1 (2026-11-30): adversarial review result
The operator asked for an adversarial review of this plan. This amendment
replaces the parts of sections 6, 8, 11.4, 14, 16 and 17 that it names. Where
this amendment and an earlier section disagree, this amendment wins.

### A1.1 Scope: build the cheap part first
Phases 1 to 5 stay (table, baseline, five 0.5.0 reads, canonical schemas,
table-driven chain check). Phases 6, 7, 8 and 10 are **deferred**. The operator
re-approves each deferred phase after phase 5 lands and the check has run on
real changes. No issue for a deferred phase is filed before then. Phase 9
(remove old constants) stays, but only the constants that phases 3a, 3b and 5
replaced.

### A1.2 Pending state (replaces section 6.2 step 9 and section 6.4 conflict)
A bump has two states, `pending` and `complete`.
- `pending`: the table is written. Worker refreshes and operator accepts are
  not finished. The check reports each unfinished file as `pending`, exit code
  0, and prints the bump id.
- `complete`: every dependent file is refreshed and accepted. Any other state
  fails.
- A `pending` bump older than 7 days, or older than the next bump, fails the
  check (exit 1). A second bump cannot start while one is `pending`.
This removes the contradiction between a bump that needs `check` exit 0 and a
check that fails until the accepts are done.

### A1.3 "Any change upgrades all" (replaces D16 and D17)
The operator rule stands in full. Any change to a versioned artifact bumps the
whole live set: the catalog version, the table entry and every dependent chain
file move together in one bump. A schema-only or palette-only change is **not**
a smaller bump. The check fails a live entry whose version is not the current
table version for its class. D16 and D17 are withdrawn. The integer
`table_version` stays as the proof that one bump moved every entry.

### A1.4 No second source of truth (new rule)
`catalog.json` stays the owner of `catalog_version`. The table does not store a
copy of it. `version_table.current_catalog_version()` reads `catalog.json`.
`current_index()` derives the index path from that value. The table stores only
what `catalog.json` cannot say: schema versions, chain rows, frozen records,
exceptions. This removes the risk that table and catalog disagree. Phase 1
(#320) is unaffected: the empty table has no catalog entry, and the loader
exposes the two functions in phase 3a.

### A1.5 Enforcement is stated honestly (replaces D8, D9 and section 11.4)
- Operator-only is a **convention plus a receipt**, not a technical lock. The
  plan does not claim otherwise. The table check verifies that a bump receipt
  exists and cites an operator comment id. It does not verify authorship.
- The `.sha256` pin is tamper-evidence for accidents, not security.
- The pre-commit hook and CI are **not** part of phases 1 to 5. `.git/hooks`
  is local and `.forgejo` is Rust-only. The check runs in `library_upgrade.py
  postcheck` and in `python3 -m pytest -q godot_walk/scripts`
  (a test that calls `version_table.check()`). Every loop already runs both.
  A hook or CI job is a separate decision after phase 5.

### A1.6 Exceptions expire (replaces D12 detail)
Each `exceptions[]` row names the phase issue that removes it. The check fails
a row whose phase issue is closed while the row remains. A row with no phase
issue is invalid.

### A1.7 Revised decisions
| ID | Status |
|---|---|
| D1, D2, D3, D4, D5, D6, D7, D11, D13, D14, D15, D18 | unchanged |
| D8 | changed: check blocks in postcheck and pytest only (A1.5) |
| D9 | changed: operator-only by convention and receipt (A1.5) |
| D10 | deferred with phase 8 |
| D12 | changed: expiring exceptions (A1.6) |
| D16, D17 | withdrawn: any change bumps the whole live set (A1.3) |
| D19 | done in phase 10 (#335): runtime layers and process contracts are rows; tool provenance and policy are excluded classes |
| D20 (new) | `catalog.json` owns `catalog_version`; the table derives it (A1.4) |
| D21 (new) | A bump has `pending` and `complete` states (A1.2) |

### A1.8 Revised phase list
| Phase | Status |
|---|---|
| 0 | approved |
| 1 (#320) | in progress, unchanged |
| 2 | unchanged, check in report-only mode |
| 3a, 3b | unchanged, table functions derive from `catalog.json` (A1.4) |
| 4 | unchanged |
| 5 | unchanged, plus the `pending` state (A1.2) |
| 6, 7, 8 | deferred (A1.1); 6 and 7 are done |
| 9 | reduced to constants replaced in 3a, 3b and 5 |
| 10 | done (#335): runtime layers and process contracts recorded |

Status update (2026-12-02, phase 9 #329): phases 1, 2, 2b, 3a, 3b, 4, 5 and 9
are done.

Status update (2026-12-03, phase 7 #334): phase 7 is done. The postcheck now
blocks on any `version_table.py check` failure. `check_versions.sh` runs the
table check, the module-chain check and the retired-literal scan. The opt-in
pre-commit hook is installed only by `install_version_hook.sh`; nothing writes
to `.git/hooks` on its own.

Status update (2026-12-03, phase 10 #335): phase 10 is done. The table records
every runtime layer and process contract, `excluded_classes[]` records tool
provenance and policy versions with a reason, and the check fails a new tracked
version const until it has a row or an exclusion. Phase 8 stays deferred (A1.1).

## Amendment 2 (2026-11-30): rebase on the #321 baseline and #322
The operator asked for this plan to be updated now that #321 is the baseline for
version control. #320 (phase 1) and #321 (phase 2) are done (commits 1e764a9 and
589c093). Where this amendment and an earlier section disagree, this amendment
wins.

### A2.1 What #321 built (verified by reading the commit and running its tests)
- The table has 27 entries, 50 `frozen[]` records and 5 `known_versions`
  classes. `table_version` is 1. `comment_id` is 755 (the Amendment 1 approval).
- `version_table.py` has `show`, `adopt`, `current_catalog_version()`,
  `current_index()` and `check()`. `check()` is report-only in the postcheck.
- There is no catalog, snapshot or index entry that copies `catalog_version`.
  Exceptions rows must name the removing phase issue (A1.6).

### A2.2 Gaps in the baseline
| # | Gap | Fix | Phase |
|---|---|---|---|
| G1 | The `library_index_generator` entry stores the literal path `godot_psx_room_kit-0.15.0.json`. It is a stored copy of a catalog-derived value (A1.4). It goes stale on the next catalog bump. | Derive the path with `current_index()`. The entry keeps the generator version only. | 3a |
| G2 | `exceptions[]` is empty. The five 0.5.0 references and the #311 schema edits are live drift (D12 says to record them). | Record each with the phase issue that removes it: 3a for refs 1 and 5, 3b for refs 2 to 4, 4 for the schema edits. | 2b (small) |
| G3 | `chain_releases[]` is empty. | Add the chain-4 row. | 5 (unchanged) |
| G4 | `version_table.py` has no `check` command. | Add `check` with exit codes 0, 1 and 2 (section 11.3). | 2b |
| G5 | The `comment_id` is not verifiable offline. | Accept as a convention (A1.5). No fix. | none |

Phase 2b is one small issue that fixes G2 and G4 before phase 3.

### A2.3 #322 (common version record pilot)
#322 is blocked by #321. It is a read-only exporter and check for one catalog
and library index pair, with a record of `artifact_id`, `revision`,
`schema_version`, `producer_version`, `sha256` and `inputs`. The format is
shared with Ligature and Failure Atlas.
- #322 reads the catalog version from `catalog.json` and the index identity from
  `current_index()`. It must not add a second reader. It uses the phase 3a
  functions. **Order: phase 3a, then #322.**
- The common record is an export view. It is not the table. The table stays the
  single source for this repository. #322 must not store a version the table
  already stores.
- Native version values stay (section 5.2). The record reports `unknown`
  explicitly where the old record gives no evidence.
- The cross-project field meanings are #322's decision. This plan does not
  define them.

### A2.4 Revised phase order
| Phase | Status |
|---|---|
| 1 (#320), 2 (#321) | done |
| 2b | new: record exceptions (G2), add the `check` CLI (G4) |
| 3a | index reads to the table, fix G1 |
| 322 | after 3a: common record pilot |
| 3b, 4, 5, 9 | unchanged (Amendment 1) |
| 6, 7, 8, 10 | deferred (Amendment 1) |

Status update (2026-12-02, phase 9 #329): phase 1, phase 2, phase 2b, phase 3a,
phase 322, phase 3b, phase 4, phase 5 and phase 9 are done. Phase 6, phase 7,
phase 8 and phase 10 stay deferred.

Status update (2026-12-03, phase 7 #334): phase 7 is done. The postcheck blocks,
`check_versions.sh` runs every version check, and the pre-commit hook is opt-in
through `install_version_hook.sh`.

Status update (2026-12-03, phase 10 #335): phase 10 is done. Phase 8 stays
deferred.
