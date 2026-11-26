# Issue #310: catalog 0.11.0 -> 0.12.0

Date: 2026-11-25
Worker: chainlink task 310, attempt 1
Issue: #310. Operator approval comment 720 ("bump the version now").
Standing rule: #295 (a versioned bump is the default way to edit a versioned
configuration file).
Plan of record: `docs/LIBRARY_INDEX_UPGRADE_PROCESS.md`, sections 5.4, 6, 8, 9,
16.

## 0. Result

The catalog is at `0.12.0`. The new snapshot and the new library index exist and
are immutable. Every one of the 15 source drafts and all 6 kit drafts is
refreshed for `0.12.0`. Three operator scripts are written and were **not run**.
The postcheck fails only on the accepted metadata that waits for the operator.
The tests are unchanged: 1698 passed, 5 skipped, 94 subtests, before and after.

No operator-only step was run: no `accept-module-metadata`, no `accept-kit`, no
`decide-integration`, no `layout_eligible` flip, no pin register edit, no map.
Committed maps, shape rooms, integration proposals and frozen files were not
edited.

## 1. Preflight (section 8)

The candidate is a byte copy of the live catalog with one field changed:

```
godot_walk/evidence/2026-11-25-issue-310/candidate_catalog_0.12.0.json
```

`diff` against `catalog.json` shows exactly one line:

```
-  "catalog_version": "0.11.0",
+  "catalog_version": "0.12.0",
```

Command:

```
python3 godot_walk/scripts/library_upgrade.py preflight \
  --candidate godot_walk/evidence/2026-11-25-issue-310/candidate_catalog_0.12.0.json \
  --issue 310 --date 2026-11-25 \
  --report godot_walk/evidence/2026-11-25-issue-310/PREFLIGHT.json
```

Result: exit `0`, `hazards: []`.

| Item | Value |
|---|---|
| Changed catalog fields | `["catalog_version"]` only |
| Module count | 18 -> 18 |
| Pair count | 2 -> 2 |
| Removed identifiers | none |
| Seals that would break | none |
| Predicted index | `godot_walk/room_catalog/library_index/godot_psx_room_kit-0.12.0.json` |
| Predicted index SHA-256 | `abadb6c7e6c70508ec5d0d235d1e89c27f27c2eae67d67b1a38127f36273e1ba` |
| Predicted snapshot SHA-256 | `468d9e170bae1575b751e09f587efebdfb133dcfa0b1e31e1eef8080ea158c67` |
| Artifacts that become stale | 47 (2 committed map, 2 map fill, 3 integration proposal, 6 kit accepted, 6 kit draft, 13 source accepted, 15 source draft) |

The 2 maps, 2 fills and 3 proposals are `for_older_index` after the bump
(section 7 and 9.4). They are not failures and they are not edited.

Report SHA-256: `3ba3f95d99d850931b6d69bda3c05c7bb749fbdb310b5cc2d775ec1a4d3a3877`.
The candidate catalog SHA-256 is `468d9e17…158c67`, equal to the new snapshot
below.

## 2. The bump (sections 5.4 step 2 and 6)

The operator approved the `catalog.json` edit in comment 720. The edit is one
line (`catalog_version`). `registration_accepted` and `scale_calibrated` stay
`false`. `layout_eligible` is untouched. No module, socket or pair changed.

New immutable files, written as #282 did (`d1360df`):

| File | How | Note |
|---|---|---|
| `godot_walk/room_catalog/catalog.json` | one-line version edit | the only catalog content change |
| `godot_walk/room_catalog/catalog_snapshots/godot_psx_room_kit-0.12.0.json` | exact byte copy of `catalog.json` | SHA-256 `468d9e170bae1575b751e09f587efebdfb133dcfa0b1e31e1eef8080ea158c67` |
| `godot_walk/room_catalog/library_index/godot_psx_room_kit-0.12.0.json` | `python3 godot_walk/scripts/library_index.py build --snapshot <0.12.0 snapshot>` | `module_count: 21`, `pair_count: 3`, `status: created`, SHA-256 `abadb6c7e6c70508ec5d0d235d1e89c27f27c2eae67d67b1a38127f36273e1ba` |

Both hashes equal the preflight prediction. `catalog_snapshots` and
`library_index` for `0.11.0` and older are untouched.

## 3. Refresh every draft (sections 5.4 step 3, 5.2)

Command shape:

```
python3 godot_walk/scripts/source_ingestion_runner.py refresh-module-metadata \
  <source_id> --room-id <room> --reason '<reason>'
python3 godot_walk/scripts/module_poetics.py refresh-kit \
  --index <0.12.0 index> --module-id <module_id> --reason '<reason>'
```

Reason used: `Refresh the stale derived draft against catalog 0.12.0 (#310); no
mechanical content change.`

All 15 source rooms and all 6 kit modules are refreshed. Each refresh appended
one `module_metadata_derived` event; no event was rewritten.

### Source drafts (15)

| Source / room | New draft | Ledger seq |
|---|---|---|
| `video-102caf53423018b7` / `chevron-corridor-v1` | `module_poetics_v1.0.12.0.json` | 26 |
| `video-102caf53423018b7` / `chevron-corridor-v2-north-south-socket` | `module_poetics_v1.0.12.0.json` | 25 |
| `video-22909eb734e4d8e2` / `slot-canyon-courtyard-v1` | `module_poetics_v1.0.12.0.json` | 17 |
| `video-2671b32f256a4ee7` / `chevron-corridor-v1` | `module_poetics_v1.0.12.0.json` | 22 |
| `video-2671b32f256a4ee7` / `chevron-corridor-v2-north-south-socket` | `module_poetics_v1.0.12.0.json` | 23 |
| `video-61b91dbeb9026dc7` / `chevron-cross-corridor-v1` | `module_poetics_v1.0.12.0.json` | 20 |
| `video-61b91dbeb9026dc7` / `chevron-cross-corridor-v2-north-south-socket` | `module_poetics_v1.0.12.0.json` | 21 |
| `video-b9161c467ed2d30a` / `bill-viola-single-room-v1` | `module_poetics_v1.0.12.0.json` | 22 |
| `video-ccf9722164a0bdc8` / `industrial-hall-panorama-v3` | `module_poetics_v1.0.12.0.json` | 63 |
| `video-ccf9722164a0bdc8` / `industrial-hall-panorama-v4-south-socket` | `module_poetics_v1.0.12.0.json` | 64 |
| `video-ccf9722164a0bdc8` / `debris-window-rock-room-v1` | `module_poetics_v1.0.12.0.json` | 66 |
| `video-ccf9722164a0bdc8` / `debris-window-rock-room-v2-north-socket` | `module_poetics_v1.0.12.0.json` | 65 |
| `video-d857abe7a94da9d1` / `nested-light-corridor-v1` | `module_poetics_v1.0.12.0.json` | 26 |
| `video-d857abe7a94da9d1` / `nested-light-corridor-v2-north-south-socket` | `module_poetics_v1.0.12.0.json` | 27 |
| `video-d92fc1fa764aa3a2` / `snow-garden-courtyard-v2` | `module_poetics_v1.0.12.0.json` | 22 |

### Kit drafts (6)

| Module | New draft | Ledger seq |
|---|---|---|
| `godot_early_pocket_pass_through_v1` | `…-v1.0.12.0.json` | 19 |
| `godot_early_pocket_single_west_v1` | `…-v1.0.12.0.json` | 20 |
| `godot_early_pocket_three_way_v1` | `…-v1.0.12.0.json` | 21 |
| `godot_later_bay_column_bounded_v1` | `…-v1.0.12.0.json` | 22 |
| `godot_source_textured_large_room_hall_end_v1` | `…-v1.0.12.0.json` | 23 |
| `godot_source_textured_large_room_v1` | `…-v1.0.12.0.json` | 24 |

Content check: for all 21 pairs, the refreshed draft equals its `0.11.0`
predecessor field for field, except `library_index`, `catalog_snapshot_sha256`
and `supersedes`. No mechanical or poetics value moved.

## 4. Operator accept scripts (written, NOT run)

| Script | Commands | Purpose |
|---|---|---|
| `accept_source_carry_over.sh` | 13 | Carry over every currently accepted source room |
| `accept_kit_carry_over.sh` | 6 | Carry over the six authored kit modules |
| `accept_chevron_v1_carpet_floor.sh` | 3 | Optional: normalise the three chevron v1 rooms |

The values are copied unchanged from each module's `0.11.0` accepted record. The
only new value is `--reason`. One value is deliberately different:

- `video-102caf53423018b7` / `chevron-corridor-v2-north-south-socket` takes
  `--style-tag carpet_floor` in place of `carpet`. That correction is the reason
  for this bump. Every other value of that record is unchanged.

The three chevron v1 rooms (`video-102caf53423018b7` / `chevron-corridor-v1`,
`video-2671b32f256a4ee7` / `chevron-corridor-v1`,
`video-61b91dbeb9026dc7` / `chevron-cross-corridor-v1`) keep `carpet` in the
carry-over script. To normalise them, run
`accept_chevron_v1_carpet_floor.sh` **instead of** the three commands marked
"chevron v1". Never run both for one room: `accept-module-metadata` refuses to
overwrite an accepted record.

Two indexed source rooms have no accepted record yet, so there is no value to
carry over. Their refreshed drafts stay unaccepted:

- `video_2671b32f256a4ee7_chevron_corridor_v2_north_south_socket_v1`
- `video_61b91dbeb9026dc7_chevron_cross_corridor_v2_north_south_socket_v1`

Verification (not a run of the accept stage): a checker parsed every generated
command and compared it field for field with the source record. Result:

```
accept_source_carry_over.sh: commands=13 expected=13 failures=[]
accept_kit_carry_over.sh: commands=6 expected=6 failures=[]
accept_chevron_v1_carpet_floor.sh: commands=3 expected=3 failures=[]
```

`bash -n` passes on all three. The scripts are executable and say `NOT RUN`.

## 5. Postcheck, validate, tests (section 9)

### 5.1 Postcheck

```
python3 godot_walk/scripts/library_upgrade.py postcheck \
  --report godot_walk/evidence/2026-11-25-issue-310/POSTCHECK.json
```

Result: exit `1`, with failures only for accepted metadata that waits for the
operator. This is the expected state before step 4 runs.

| State | Count |
|---|---|
| `current` | 21 (the refreshed drafts) |
| `superseded` | 42 (the older drafts) |
| `for_older_index` | 155 (maps, fills, proposals) |
| `frozen` | 75 |
| `unbound` | 71 |
| `stale` (failures) | 36 files across 19 modules (12 kit accepted + 24 source accepted) |

The 36 files are the `0.11.0` and first-accepted records of the 13 accepted
source rooms and the 6 kit modules. They become `superseded` when the operator
runs the carry-over scripts, and the new `0.12.0` records become `current`.
Nothing else is stale.

Seals: `checked: 1958`, `problems: []`. `decision_event_coverage: true`.
Report SHA-256: `3862c2d7235cbc9c5ba2179711adf9e96255092f5d46a9548144f4ca42646f27`.

### 5.2 Register validate

```
python3 godot_walk/scripts/register_video_sources.py validate
{"valid": true, "registered_count": 13}   # exit 0
```

### 5.3 Python tests

Command: `python3 -m pytest -q godot_walk/scripts`

| Run | Result |
|---|---|
| Before the bump (clean tree at `c97e786`) | 1698 passed, 5 skipped, 94 subtests, exit 0 |
| After the bump, refresh and scripts | 1698 passed, 5 skipped, 94 subtests, exit 0 |

Failing tests before: none. Failing tests after: none. **No test needed
updating for `0.12.0`.**

The tests that name `0.11.0` stay correct because they are bound to frozen
inputs or to a historical fixture, not to the live catalog version:

- `test_module_metadata_lookup.py`, `test_generative_map.py`,
  `test_gmap_*.py`, `test_generative_map_fill.py`, `test_gmap_modules.py`,
  `test_library_index.py`, `test_template_batch_ingest.py`,
  `test_picture_set_intake.py`, `test_module_profile_t6.py` use
  `godot_psx_room_kit-0.5.0.json` or `0.11.0` as a frozen index fixture.
- `gmap-0.11.0` in `gmap_build.py`, `gmap_reverb.py`, `gmap_palette.py`,
  `gmap_module_rules.py`, `gmap_diagonal_rules.py`, `shape_room_rng.py` is the
  generator version, not the catalog version. It must not change.
- `test_library_upgrade.py` builds its own catalogs and versions.
- `backfill_module_profiles.py` and `module_acoustics_v4.py` name `0.11.0` as
  the historical widening index for chevron v2 (#308). See section 6.

### 5.4 Subsystem checks

| Check | Result |
|---|---|
| `module_metadata.py --check` | exit 0 |
| `module_profile_t6.py check` | `{"valid": true}` |
| `module_surface_palette.py check` | 12 modules, exit 0 |
| `backfill_module_profiles.py check` | `{"valid": true}` |
| `template_validate.py` | 70 generative maps, `errors: []` |

### 5.5 A pre-existing gap, not caused by this bump

`module_poetics.py validate --index <0.12.0 index>` exits `1` with 42 errors.
They are the 21 first-accepted *drafts* (`module_poetics_v1.json` /
`<module>-v1.json`), which are bound to the frozen `0.5.0` index by design.
`validate_drafts()` reads `draft_path()`, the first draft name, and never the
versioned refreshed draft (section 5.2). The same errors exist at `0.11.0`
before this bump. This is not a regression and is not fixed here; it is a
separate issue for the refresh reader.

## 6. Follow-up: rebuild the strict chevron v2 records

Do not start this before the operator accept lands. `accept-module-metadata`
refuses to overwrite, so the strict chain can only follow the new `0.12.0`
accepted record.

The chain is:

```
poetics_v2.0.12.0.json  (operator accept)
  -> module_profile_v1            (poetics_ref, catalog_snapshot_sha256)
     -> module_profile_t6_v1      (profile sha)
     -> module_surface_palette_v1 (profile_ref sha)
     -> module_acoustics_v0.5.0   (profile sha, poetics path, index path)
  -> module_metadata.json         (poetics_ref via acoustics, profile/t6/palette shas)
```

Files that currently name the `0.11.0` accepted record, the `0.11.0` profile sha
`b65d6c18…`, or the `0.11.0` index, and therefore must regenerate:

| # | File | Generator | Required change |
|---|---|---|---|
| 1 | `…/chevron-corridor-v2-north-south-socket/module_profile_v1.json` | `backfill_module_profiles.py build` | `poetics_ref` -> `module_poetics_v2.0.12.0.json`; `catalog_snapshot_sha256` -> `468d9e17…` |
| 2 | `…/module_profile_t6_v1.json` | `module_profile_t6.py build` | profile sha and poetics reference |
| 3 | `godot_walk/room_catalog/module_acoustics_v0.5.0.json` + `.sha256` | `module_acoustics_v4.py` | new version; `poetics/path` -> `module_poetics_v2.0.12.0.json`; `source_index/path` -> `0.12.0` index |
| 4 | `…/module_surface_palette_v1.json` | `module_surface_palette.py build` | `profile_ref.sha256` |
| 5 | `godot_walk/room_catalog/module_surface_palette_coverage_v0.3.0.json` | `module_surface_palette.py build` | new version |
| 6 | `godot_walk/room_catalog/module_surface_palette_mapping_v0.3.0.md` | `module_surface_palette.py build` | new version |
| 7 | `…/module_metadata.json` + `.sha256` | `module_metadata.py` | `poetics_ref`, `inputs`, acoustic reference |

The scripts refuse to rewrite different bytes
(`deterministic_json.write_deterministic`, `plan_write`). The follow-up must
therefore:

1. `backfill_module_profiles.py`: change `EXTENSION_INDEX` from `0.11.0` to
   `0.12.0`, and give the chevron v2 profile a versioned name (or an explicit
   approved rebuild). `build()` writes only when the file is missing, so it
   cannot overwrite `module_profile_v1.json` as it stands.
2. `module_acoustics_v4.py`: `OUTPUT` -> `module_acoustics_v0.5.0.json`,
   `GENERATOR_VERSION` -> `module-acoustics-0.5.0`, `EXTENSION_INDEX` ->
   `0.12.0`.
3. `module_surface_palette.py`: add `module_acoustics_v0.5.0.json` to
   `ACOUSTICS_PATHS`, move `REPORT_PATH` from `coverage_v0.2.0.json` to
   `coverage_v0.3.0.json` and `TABLE_PATH` from `mapping_v0.2.0.md` to
   `mapping_v0.3.0.md`, and give the chevron v2 descriptor a versioned name.
4. `module_metadata.py`: move `ACOUSTICS_EXTENSION` / `ACOUSTICS_PATHS` to
   `v0.5.0`.
5. `module_profile_t6.py`: no constant to move, but its reader must accept the
   new profile name.
6. `test_operator_approval_receipts.py`: the #217 approval receipt scope pins
   `module_acoustics_v0.4.0.json`. Reissue the receipt for `v0.5.0` and the
   `v0.3.0` mapping; the `v0.1.0` receipt and the `v0.4.0` file stay frozen.
7. Every reader of the profile, t6, palette and acoustic names: `_module_inputs`
   in `module_metadata.py`, `SOURCE_PROFILE_GLOB` in
   `module_surface_palette.py`, `expected_profiles` and `profile_path` in
   `backfill_module_profiles.py`, and the palette/t6 checks in
   `template_validate.py`.

`module_acoustics_v0.2.0.json`, `module_acoustics_v0.4.0.json`,
`module_surface_palette_mapping_v0.1.0.md` and their pins stay byte-identical.
The two committed maps that cite the chevron v2 records
(`gmap-2027-gmap-0.14.0`, `gmap-2060-gmap-0.14.0`) are history. Do not edit them;
the next map generation on the `0.12.0` index picks up the new records.

The 11 other admitted modules do not change: their profiles, descriptors and
acoustics stay bound to the older index they were built with, and every check
above passes.

## 7. Files changed

Modified (append-only ledgers plus the one-line catalog edit):

```
godot_walk/room_catalog/catalog.json                     1 line
godot_walk/room_catalog/module_poetics/decisions.jsonl   +6 lines (kit refresh)
godot_walk/source_library/sources/video-102caf53423018b7/events.jsonl   +2
godot_walk/source_library/sources/video-22909eb734e4d8e2/events.jsonl   +1
godot_walk/source_library/sources/video-2671b32f256a4ee7/events.jsonl   +2
godot_walk/source_library/sources/video-61b91dbeb9026dc7/events.jsonl   +2
godot_walk/source_library/sources/video-b9161c467ed2d30a/events.jsonl   +1
godot_walk/source_library/sources/video-ccf9722164a0bdc8/events.jsonl   +4
godot_walk/source_library/sources/video-d857abe7a94da9d1/events.jsonl  +2
godot_walk/source_library/sources/video-d92fc1fa764aa3a2/events.jsonl  +1
```

Every ledger change is an addition; no line was removed or rewritten.

New:

```
godot_walk/room_catalog/catalog_snapshots/godot_psx_room_kit-0.12.0.json
godot_walk/room_catalog/library_index/godot_psx_room_kit-0.12.0.json
godot_walk/room_catalog/module_poetics/<6 kit modules>-v1.0.12.0.json
godot_walk/source_library/sources/<...>/module_poetics_v1.0.12.0.json  (15)
godot_walk/evidence/2026-11-25-issue-310/PREFLIGHT.json
godot_walk/evidence/2026-11-25-issue-310/POSTCHECK.json
godot_walk/evidence/2026-11-25-issue-310/candidate_catalog_0.12.0.json
godot_walk/evidence/2026-11-25-issue-310/accept_source_carry_over.sh
godot_walk/evidence/2026-11-25-issue-310/accept_kit_carry_over.sh
godot_walk/evidence/2026-11-25-issue-310/accept_chevron_v1_carpet_floor.sh
godot_walk/evidence/2026-11-25-issue-310/REPORT.md
```

## 8. Operator decisions still open

1. Run `accept_source_carry_over.sh` and `accept_kit_carry_over.sh` (or the
   chevron v1 variant for the three v1 rooms).
2. Decide the versioned name for the chevron v2 profile/descriptor rebuild in
   section 6.
3. Approve the follow-up issue for section 6. #285 stays blocked until the
   accept and the strict rebuild land.

No push. Issue #310 stays open.
