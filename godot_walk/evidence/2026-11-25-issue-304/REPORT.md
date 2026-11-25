# Issue 304 — accepted module metadata is resolved for the index in use

Date: 2026-11-25
Issue: #304 (found by #303; feeds #285; helper for #295)
Status: **STOPPED at the critical safety check.** The lookup fix is
implemented and unit-tested, but the two committed catalog-0.11.0 maps
(`gmap-2027-gmap-0.14.0`, `gmap-2060-gmap-0.14.0`) no longer validate and can
not be regenerated from their recorded seed, index and generator version under
the operator rule. No committed map was edited. The issue stays open; the
blocker is reported in section 6 and needs an operator decision.

## 1. What changed

### 1.1 One shared lookup helper (reuse this for #295)

New module `godot_walk/scripts/module_metadata_lookup.py`:

```python
resolve_accepted_metadata(
    entry: dict,
    catalog_version: str,
    index_sha256: str,
    root: Path = ROOT,
) -> AcceptedMetadata
```

`AcceptedMetadata` carries `path`, `record`, `catalog_version`, `reason`, and
`found` (`record is not None`). Every reader should use this function instead
of naming a metadata file itself.

The rule:

1. The versioned name for the index's catalog version is the only newest
   candidate: `module_poetics_v2.<catalog_version>.json` for a source room, or
   `<module_id>-v<version>.<catalog_version>.accepted.json` for a kit module.
2. The fixed first-accepted name (`module_poetics_v2.json` or
   `<module_id>-v<version>.accepted.json`) is read only when its
   `library_index.sha256` equals the index in use. This keeps indexes that
   predate versioned names valid without reading a record for another index.
3. A record counts only when `metadata_status == "operator_accepted"`.
4. There is no fallback to the v1 draft and no fallback to an older catalog
   version. If the newest candidate exists but is stale or malformed, the
   module is not usable; the helper does not downgrade.
5. `reason` states exactly why no record was accepted.

### 1.2 `gmap_library.py`

- `load_library()` passes the index document, its catalog version and its
  SHA-256 to `load_module()`.
- `load_module()` calls the shared helper. `metadata_record` is the accepted
  record read, or `None`.
- `layout_usable` is `accepted record found and layout_eligible_derived`.
- New `LibraryModule.usability_reason` records the lookup reason. It is empty
  when an accepted record was read.
- `metadata_records(library)` lists only the records actually read. A module
  with no accepted record for the index contributes no pin.

The old fixed-name helpers `ACCEPTED_SOURCE_NAME` and `resolve_record` are
gone. `gmap_library.accepted_path` remains as a re-export for
`backfill_module_profiles.py`.

### 1.3 Tests

New `godot_walk/scripts/test_module_metadata_lookup.py` (7 tests):

| Test | Contract |
|---|---|
| `test_versioned_accepted_record_for_the_index_is_read` | the `module_poetics_v2.0.11.0.json` file is read |
| `test_missing_accepted_record_means_not_usable` | a draft alone is not accepted metadata; reason recorded |
| `test_an_older_version_is_never_read` | an older file is deliberately invalid JSON; the lookup never opens it |
| `test_a_fixed_name_bound_to_another_index_is_not_usable` | a first-accepted record for another index is rejected |
| `test_the_first_accepted_record_is_read_when_it_is_bound_to_this_index` | pre-versioned indexes still work |
| `test_an_unusable_versioned_record_never_falls_back_to_the_fixed_name` | newest candidate decides; no downgrade |
| `test_catalog_011_reads_the_versioned_record_and_rejects_older_bindings` | real index 0.11.0: chevron v2 is usable from `module_poetics_v2.0.11.0.json`; older bindings are not usable and have a reason |

`test_gmap_modules.py::test_loader_reads_the_accepted_record_and_never_falls_back_to_the_draft`
replaces the old test that asserted the v1-draft fallback.

## 2. Critical safety check — result

Committed maps were never overwritten. Regeneration went to
`/tmp/opencode/issue-304-regen/`.

| Map | Regeneration | Committed map valid under new lookup |
|---|---|---|
| `gmap-2027-gmap-0.14.0` | **FAILED before any file was written**: `ValueError: missing consolidated module metadata: video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1` | **FAIL** (3 errors) |
| `gmap-2060-gmap-0.14.0` | **FAILED before any file was written**: same `ValueError` | **FAIL** (8 errors) |
| `gmap-1-gmap-0.13.0` | generated; `.json`, `.fill.json`, `.svg` all byte-identical | PASS |
| `gmap-33-gmap-0.9.0` | generated; `.json`, `.fill.json`, `.svg` all byte-identical | PASS |

### 2.1 Byte hashes for the unaffected maps

| Map | `.json` | `.fill.json` | `.svg` |
|---|---|---|---|
| `gmap-1-gmap-0.13.0` | `dacd388e…` | `144f1579…` | `0638e974…` |
| `gmap-33-gmap-0.9.0` | `a212562b…` | `fd7ad3e8…` | `42955427…` |

Every committed hash equals the scratch hash.

### 2.2 Why the two 0.14.0 maps change — exact

The 0.11.0 index has accepted records for exactly four modules, all named
`module_poetics_v2.0.11.0.json`:

- `video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1` (usable;
  tested `north` socket; `layout_eligible_derived: true`)
- `video_22909eb734e4d8e2_slot_canyon_courtyard_v1` (not usable; no tested
  socket)
- `video_d857abe7a94da9d1_nested_light_corridor_v2_north_south_socket_v1` (not
  usable; no tested socket)
- `video_d92fc1fa764aa3a2_snow_garden_courtyard_v2` (not usable; no tested
  socket)

The other 17 modules in the 0.11.0 index have accepted records bound to the
0.5.0 or 0.6.0 index. Under the operator rule they have **no accepted record
for catalog version 0.11.0**, are not usable, and the reason is recorded.

A read-only probe of `build_map()` with only the template step bypassed shows
the regeneration drift:

| Map | Committed placed modules | New placed modules | `metadata_records` |
|---|---|---|---|
| `gmap-2027-gmap-0.14.0` | `c12`: `godot_early_pocket_single_west_v1` | `c12`: `video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1` | 21 → 4 |
| `gmap-2060-gmap-0.14.0` | `c12`: `godot_later_bay_column_bounded_v1`; `c13`: `godot_gopro_industrial_hall_south_socket_v1` | `c12`: chevron v2 | 21 → 4 |

The committed maps were generated while the loader was reading the v1 draft
and old accepted files. That was the bug in #304. Reissuing them means new
files after metadata is refreshed for 0.11.0; the committed files must not be
edited.

### 2.3 Committed-map validation errors

`gmap-2027-gmap-0.14.0`:

- `module_not_layout_usable`: `c12: godot_early_pocket_single_west_v1`
- `module_role_mismatch`: `c12`
- `stale_metadata_record`: `c12` (the map pins
  `godot_early_pocket_single_west_v1-v1.accepted.json`; the loader now finds
  no accepted record for 0.11.0)

`gmap-2060-gmap-0.14.0` adds:

- `module_not_layout_usable`: `c13: godot_gopro_industrial_hall_south_socket_v1`
- `module_role_mismatch`: `c13`
- `stale_metadata_record`: `c13`
- `palette_mismatch`: `c05`, `c06` (the industrial anchor module is no longer
  placed)
- `floor_region_metadata_mismatch`
- `light_assignment_mismatch`: `c05`

These follow directly from the missing 0.11.0 accepted records; they are not
separate defects in the lookup.

## 3. Required checks

| Check | Command | Result |
|---|---|---|
| Source-library validate | `python3 godot_walk/scripts/register_video_sources.py validate` | `{"valid": true, "registered_count": 13}` |
| Full Python suite | `timeout 540 python3 -m pytest -q godot_walk/scripts` | **6 failed, 1654 passed, 5 skipped, 94 subtests passed** (332.64 s) |
| Issue 183, `gmap-2027-gmap-0.14.0` | `timeout 480 godot4 --headless --path godot_walk --script res://scripts/test_issue183_shape_rooms.gd -- --map=… --rooms=…` | **PASS**, exit 0: 14 rooms, 32/32 edges, flood 15/15, `ramp_thresholds=1/1` |
| Issue 183, `gmap-2060-gmap-0.14.0` | same with the 2060 map/index | **PASS**, exit 0: 14 rooms, 34/34 edges, flood 16/16, `ramp_thresholds=1/1` |

The shape-room checks read the committed maps; they still pass because the
maps were not touched.

### 3.1 Full-suite failures, exactly

| Test | Cause |
|---|---|
| `test_generative_map.py::test_gmap_014_large_cells_cover_every_socket_variant_footprint` | 0.14 generation now places chevron v2; `gmap_template.add_template_fields()` raises `missing consolidated module metadata: video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1` |
| `test_generative_map.py::test_gmap_014_generation_is_deterministic` | same |
| `test_generative_map.py::test_gmap_014_validator_reports_an_uncovered_footprint` | same |
| `test_template_schema.py::test_committed_maps_still_validate_unchanged` | `gmap-2027-gmap-0.14.0` is no longer valid (section 2.3) |
| `test_library_upgrade.py::test_map_generation_refuses_a_rebound_seed` | after the synthetic bump 9.9.9 → 10.0.0, every accepted record is still bound to 9.9.9; the new rule leaves no usable module, so generation raises `GenerationError` instead of reaching the write refusal |
| `test_library_upgrade.py::test_map_generation_with_a_new_seed_binds_the_current_index` | same: generation needs the documented refresh + accept step after a bump |

The last two are tests of the upgrade process that relied on the old fallback.
They were not edited in this task; they show that a bump now really does make
accepted metadata stale, as section 4 of
`docs/LIBRARY_INDEX_UPGRADE_PROCESS.md` says.

The three 0.14 generator failures and the committed-map failure are the
intentional consequence of the fix, not a regression that can be removed
without either changing the operator rule or reissuing the maps.

## 4. Scope and forbidden-file check

- No edit to `catalog.json`, catalog snapshots, library indexes, committed
  maps, committed `.fill.json`, committed `.svg`, module metadata files,
  shape rooms, or hash-pinned/frozen files.
- No `layout_eligible`, `registration_accepted` or `scale_calibrated` flip.
- No new map generated or committed.
- No `git stash`, no push, no issue close.
- Files changed: `godot_walk/scripts/module_metadata_lookup.py` (new),
  `godot_walk/scripts/gmap_library.py`,
  `godot_walk/scripts/test_module_metadata_lookup.py` (new),
  `godot_walk/scripts/test_gmap_modules.py` (loader test only).

## 5. Reuse note for #295

`#295` should call
`module_metadata_lookup.resolve_accepted_metadata(entry, catalog_version,
index_sha256, root)` and treat `found == False` as "not usable", with
`reason` copied into its report/table. The helper deliberately has no version
downgrade and no draft fallback, so the global version table can use it as the
single metadata resolver.

## 6. Decision requested — why this stopped

The fix cannot satisfy both statements in the task without an operator
decision:

- newest-only resolution means the 0.11.0 index has accepted records for only
  four modules;
- the committed 0.14.0 maps were generated while older records and v1 drafts
  were being read, so they pin metadata that is not accepted for 0.11.0.

Options:

1. **Reissue the two 0.14.0 maps (recommended, consistent with
   `docs/LIBRARY_INDEX_UPGRADE_PROCESS.md` section 7).** Refresh and accept
   module metadata for catalog 0.11.0 for the modules the new maps use, add
   consolidated module metadata for chevron v2 (it has no
   `module_metadata.json`, so the template layer refuses it), then generate
   new map ids with new seeds. Do not edit the committed maps.
2. **Change the rule** so an older accepted record can be read for a newer
   index. This contradicts "newest only, no downgrade" and is not done here.

Until that decision, the working tree contains the lookup fix and its tests;
the issue remains open.
