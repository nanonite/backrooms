# Issue #311: rebuild the strict module chain for all twelve modules on catalog 0.12.0

Date: 2026-11-26
Issue: #311 (follow-up to #310 section 6 and #308)
Status: **worker steps complete; operator review pending.**
No operator-only stage was run: no `accept-kit`, no `accept-module-metadata`,
no `decide-integration`, and no `layout_eligible` flip.

## 0. Result

All twelve admitted modules now have a complete strict chain built from the
`0.12.0` index and its accepted poetics, under new versioned names. Every
chain-1 file is byte-identical to its committed bytes and remains as history.
Chevron v2 now carries `carpet_floor`, so its palette resolves instead of
recording four nulls.

| Item | Before | After |
|---|---|---|
| Modules on the newest chain | 0 of 12 (chain 1 bound to 0.5.0/0.11.0) | **12 of 12** (chain 2 on 0.12.0) |
| Newest profile version | `module-profile-0.1.0` | `module-profile-0.2.0` |
| Newest T6 overlay version | `module-profile-t6-0.1.0` | `module-profile-t6-0.2.0` |
| Newest descriptor version | `module-surface-palette-0.1.0` | `module-surface-palette-0.2.0` |
| Acoustic documents | `v0.2.0` (11) + `v0.4.0` (1) | **`v0.5.0` (12, one document)** |
| Strict metadata version | `module-metadata-1.0.0` | `module-metadata-1.1.0` |
| Coverage report | `v0.2.0`: 40 resolved / 7 null / 1 bespoke | **`v0.3.0`: 44 resolved / 3 null / 1 bespoke** |
| Mapping table | `v0.2.0` | `v0.3.0` |
| Chevron v2 palette | 4 null surfaces | **4 resolved, `backrooms_yellow`** |
| Operator approvals | #216/#217/#219 pin superseded files | **#311 receipt reissues them for chain 2; old receipts frozen** |

## 1. Scope followed

Read first: #310 `REPORT.md` section 6, #308 `REPORT.md`,
`docs/LIBRARY_INDEX_UPGRADE_PROCESS.md` sections 5, 6, 11, 15 and 16, the #311
issue and its approval comment (comment 723).

- No catalog, snapshot, index, committed map, map fill, map drawing, shape room,
  integration proposal, accepted poetics record, pin register or frozen
  chain-1 artifact was edited.
- No probe was re-run. Measured acoustic values are copied forward unchanged
  and each record says so.
- No fallback, alias or old-version reader path was added. `expected_profiles()`
  resolves the newest accepted poetics for `0.12.0` only.
- No push.

Index in use:
`godot_walk/room_catalog/library_index/godot_psx_room_kit-0.12.0.json`
(`abadb6c7e6c70508ec5d0d235d1e89c27f27c2eae67d67b1a38127f36273e1ba`).
Snapshot:
`godot_walk/room_catalog/catalog_snapshots/godot_psx_room_kit-0.12.0.json`
(`468d9e170bae1575b751e09f587efebdfb133dcfa0b1e31e1eef8080ea158c67`).

## 2. Why the measured values are copied

The probe inputs are the room scene, the accepted footprint-area centroid, the
floor height and the profile ceiling hint. The `0.12.0` accepted poetics keep
all four identical for all twelve modules:

- `shape` is byte-equal between the chain-1 poetics and the `0.12.0` poetics for
  all twelve modules.
- The only poetics content change is `ports.tested_sockets` on
  `godot_source_textured_large_room_v1` (the #282 tested pair) and the chevron
  v2 style tag `carpet` -> `carpet_floor`.
- The chevron v2 change is vocabulary only: it changes `derive_acoustic` and
  the palette proposal, not a distance, ceiling or openness measurement.

`module_acoustics_v5.py` therefore reads the frozen `v0.2.0` (eleven modules)
and `v0.4.0` (chevron v2) records, asserts every probe value is finite and
measured, copies it verbatim, and writes per module:

```json
"measurement_carry_forward": {
  "source": "godot_walk/room_catalog/module_acoustics_v0.2.0.json",
  "source_sha256": "...",
  "module_key": "...@1",
  "values_changed": false,
  "reason": "the 0.12.0 accepted poetics keep every probe input identical; ..."
}
```

Every one of the twelve copied metric sets compares equal to its frozen source
(`test_every_measured_value_is_copied_forward_unchanged`).

## 3. Inventory: per-file before/after

Each row shows the chain-1 file and its SHA-256 prefix, then the chain-2 file
and its SHA-256 prefix. All chain-1 files are unchanged.

### 3.1 Profiles and T6 overlays

| Module | Profile before | Profile after | T6 before | T6 after |
|---|---|---|---|---|
| `godot_early_pocket_pass_through_v1` | `module_profiles/<id>-v1.json` `3dafea55f1db` | `<id>-v2.json` `00574b954a06` | `<id>-t6-v1.json` `a6a5a4c123c7` | `<id>-t6-v2.json` `559fc219b15f` |
| `godot_early_pocket_single_west_v1` | `<id>-v1.json` `0bdea441f61f` | `<id>-v2.json` `88266c9866e7` | `<id>-t6-v1.json` `05c365ec57c7` | `<id>-t6-v2.json` `f3ade01043e5` |
| `godot_early_pocket_three_way_v1` | `<id>-v1.json` `c6bfbfbc7e39` | `<id>-v2.json` `2e90298552aa` | `<id>-t6-v1.json` `967ceca4bab5` | `<id>-t6-v2.json` `440288130451` |
| `godot_later_bay_column_bounded_v1` | `<id>-v1.json` `fbcef115e21c` | `<id>-v2.json` `2c355e875281` | `<id>-t6-v1.json` `36a5c62aeb81` | `<id>-t6-v2.json` `5e8409b7253a` |
| `godot_source_textured_large_room_hall_end_v1` | `<id>-v1.json` `0386602e0653` | `<id>-v2.json` `fc74e3e29356` | `<id>-t6-v1.json` `b6215abc9616` | `<id>-t6-v2.json` `a96d287ba21d` |
| `godot_source_textured_large_room_v1` | `<id>-v1.json` `f5acd291e194` | `<id>-v2.json` `0874dfd4e1e5` | `<id>-t6-v1.json` `3710c0368660` | `<id>-t6-v2.json` `3f9b467fcf18` |
| `video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1` | `modules/.../module_profile_v1.json` `b65d6c18fb87` | `module_profile_v2.json` `c7e74b1ec1a1` | `module_profile_t6_v1.json` `563314c073ec` | `module_profile_t6_v2.json` `f2a6280d8ecb` |
| `video_b9161c467ed2d30a_bill_viola_single_room_v1` | `module_profile_v1.json` `91b783da7047` | `module_profile_v2.json` `eb7dc8cd6289` | `module_profile_t6_v1.json` `b5a0f032e41a` | `module_profile_t6_v2.json` `2d67161d20b5` |
| `video_ccf9722164a0bdc8_debris_window_rock_room_v1` | `module_profile_v1.json` `baa076497d02` | `module_profile_v2.json` `a3f00fa244d3` | `module_profile_t6_v1.json` `15d2f7ef1db9` | `module_profile_t6_v2.json` `0ab35188333d` |
| `video_ccf9722164a0bdc8_debris_window_rock_north_socket_v1` | `module_profile_v1.json` `d55ab6113756` | `module_profile_v2.json` `e087dea3e627` | `module_profile_t6_v1.json` `73d6558ac82d` | `module_profile_t6_v2.json` `d413043affe3` |
| `godot_gopro_industrial_hall_frame1097_v1` | `industrial-hall-panorama-v3/module_profile_v1.json` `f5cf9e24d989` | `module_profile_v2.json` `7ab80541dcd1` | `module_profile_t6_v1.json` `0a8eb0eac43b` | `module_profile_t6_v2.json` `8cd4b8a761d5` |
| `godot_gopro_industrial_hall_south_socket_v1` | `industrial-hall-panorama-v4-south-socket/module_profile_v1.json` `850198d537d6` | `module_profile_v2.json` `6272b059bfb0` | `module_profile_t6_v1.json` `6a7af92c2bbb` | `module_profile_t6_v2.json` `c976055e56f4` |

Kit profiles live in `godot_walk/room_catalog/module_profiles/`; the source-room
ones live beside their poetics. `<id>` is the module id.

### 3.2 Surface descriptors and strict metadata

| Module | Descriptor before | Descriptor after | Metadata before | Metadata after |
|---|---|---|---|---|
| `godot_early_pocket_pass_through_v1` | `...-v1_surface_palette_v1.json` `f92faf87752a` | `...-v2_surface_palette_v2.json` `49019969111c` | `module_metadata/<id>-v1.json` `78a05d7a1dd1` | `<id>-v2.json` `2e50aa990123` |
| `godot_early_pocket_single_west_v1` | `ee1b9bdcede2` | `dd60a6af8dcb` | `95cf39b61ed5` | `3a67c2e36e13` |
| `godot_early_pocket_three_way_v1` | `90fb7acb64c3` | `337863e19a51` | `07d1e3398e3c` | `380227cd6608` |
| `godot_later_bay_column_bounded_v1` | `fb92fe39ae54` | `bc9fa572b9df` | `2b44099fa43e` | `03275ac9cf8b` |
| `godot_source_textured_large_room_hall_end_v1` | `ab0018ef6e98` | `03f69c6544b2` | `7690d42d8900` | `f3e21b47f8f3` |
| `godot_source_textured_large_room_v1` | `313587278e0a` | `1a2fe7ea092a` | `96ec0808a7e5` | `8fd7f7b0a535` |
| `video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1` | `module_surface_palette_v1.json` `6e14bc8717e3` | `module_surface_palette_v2.json` `fc5fd7ddfa33` | `module_metadata.json` `f392129af92e` | `module_metadata_v2.json` `5d6c86212bb0` |
| `video_b9161c467ed2d30a_bill_viola_single_room_v1` | `38753cec676b` | `d004c558026b` | `d1774f38648d` | `03518855ad38` |
| `video_ccf9722164a0bdc8_debris_window_rock_room_v1` | `bb69f5be445b` | `094da1a9202f` | `b3ec7b230a89` | `369fa0c58d2b` |
| `video_ccf9722164a0bdc8_debris_window_rock_north_socket_v1` | `69657ca31117` | `2ee70d5bd6a6` | `66a30c0d046e` | `9b9856a565f3` |
| `godot_gopro_industrial_hall_frame1097_v1` | `2a94415a076d` | `98ab622f1780` | `cdc2c123c823` | `e801e7c08d27` |
| `godot_gopro_industrial_hall_south_socket_v1` | `1d96c9a7101a` | `598888641890` | `fa619a64aeea` | `c7d8a60cdba8` |

Every chain-2 strict record has `metadata_version: "module-metadata-1.1.0"`,
all five `source_layers` point at the chain-2 files above, `inputs.mapping_table`
is `mapping_v0.3.0.md`, and each detached `.sha256` matches its record.

### 3.3 Shared artifacts

| Artifact | Before | After |
|---|---|---|
| Acoustics | `module_acoustics_v0.2.0.json` (11) + `module_acoustics_v0.4.0.json` (1) | `module_acoustics_v0.5.0.json` `4ad04a2d0b1e84e364634b1bd96e56607d0896d5e045c15fc81ed170d723c343`, 12 modules, pin created |
| Coverage report | `coverage_v0.2.0.json` | `coverage_v0.3.0.json` `49e71a701bca9e75d5b338b554273edcbfae5ae55582e7d55c59f14b67dbce75` |
| Mapping table | `mapping_v0.2.0.md` | `mapping_v0.3.0.md` `129cb95d20fec7ba5d4d96cc4ea9a3705410d9a126eaafe4b7f45ec8bdcb0a70` |
| Approval receipt | issues 216/217/219 pin superseded files | `operator_approval_receipts/issue-311.json` `aec752f70409434305786bb9877c0bd455f6210a25ab7d03e620fdc39a619022` |

Coverage counts: `{"resolved": 44, "null": 3, "bespoke": 1, "unresolved": 0}`
(48 surfaces across 12 modules). Before: 40 / 7 / 1 / 0.

## 4. Every changed value

The list below is the complete leaf-level diff between each chain-1 file and
its chain-2 successor. Path/hash references to the new poetics, T6, descriptor,
acoustics or strict record appear once per file; no value was silently dropped.

### 4.1 Profiles

All twelve:

- `profile_version`: `module-profile-0.1.0` -> `module-profile-0.2.0`.
- `catalog_snapshot_sha256`: `fc2a373e…` (0.5.0, or `e4b0d731…` for chevron v2)
  -> `468d9e17…` (0.12.0).
- `poetics_ref.path`: the unversioned accepted name /
  `module_poetics_v2.0.11.0.json` -> the `0.12.0` accepted name.
- `poetics_ref.sha256`: new accepted-record hash for every module.
- `exits[*].provenance` and `surfaces[*].provenance`: the poetics path inside
  the provenance string moves to the `0.12.0` name.

Only one module has a mechanical content change:

`godot_source_textured_large_room_v1` (the #282 tested pair landed in 0.12.0):

| Field | Before | After |
|---|---|---|
| `exits[0].kind` | `untested` | `tested` |
| `exits[0].tested_pair_ids[0]` | `null` | `chevron_v2_north__large_room_hall_end_v1` |
| `eligibility.layout_eligible_derived` | `false` | `true` |

No other shape, exit, eligibility, role, lighting, scale, mood, absorption or
translation-chain value changed.

### 4.2 T6 overlays

All twelve:

- `profile_version`: `module-profile-t6-0.1.0` -> `module-profile-t6-0.2.0`.
- `base_profile.path`/`sha256`: the chain-2 profile.
- `mood.evidence[0].path`/`sha256`: the `0.12.0` accepted poetics.
- `ceiling_volume.volume_nominal_m3.source`: the chain-2 profile path.
- `exits[*].provenance`: the `0.12.0` poetics path.

`godot_source_textured_large_room_v1` additionally carries the tested exit
(`kind`, `tested_pair_ids`) copied from its chain-2 profile. No ceiling, volume,
mood number or role draft changed.

### 4.3 Surface descriptors (chevron v2 only; the other eleven change only references)

The other eleven descriptors change `descriptor_version` to
`module-surface-palette-0.2.0`, `profile_ref`, and the profile/acoustics paths
inside each `basis` string. Their statuses and palette ids are unchanged.

Chevron v2 before/after:

| Surface | Status before | Status after | Palette before | Palette after | Acoustic before | Acoustic after | Material before | Material after |
|---|---|---|---|---|---|---|---|---|
| wall | `null` | `resolved` | `null` | `backrooms_yellow` | `unknown` | `plaster` | `<module_id>.unknown_wall` | `backrooms_yellow.wall` |
| floor | `null` | `resolved` | `null` | `backrooms_yellow` | `unknown` | `carpet` | `<module_id>.unknown_floor` | `backrooms_yellow.floor` |
| ceiling | `null` | `resolved` | `null` | `backrooms_yellow` | `unknown` | `tile` | `<module_id>.unknown_ceiling` | `backrooms_yellow.ceiling` |
| trim | `null` | `resolved` | `null` | `backrooms_yellow` | `unknown` | `metal` | `<module_id>.unknown_trim` | `backrooms_yellow.trim` |

Why: the profile-level acoustic tag changed `default` -> `carpet` (the accepted
`carpet_floor` tag), `palette_for()` returned `backrooms_yellow`, and the
descriptor now takes each surface's acoustic from the palette registry. The
`review.surfaces.*.status` moves `null` -> `resolved` and
`evidence_status` stays `proposed` (registry assignment, not direct provenance).

### 4.4 Acoustic record `v0.5.0`

- Module set: union of `v0.2.0` (11) and `v0.4.0` (1) = 12. Duplicate keys are
  still a hard error.
- Every `probe` block is copied verbatim from its frozen source document, and
  `probe.evidence` still names the #216 / #308 probe output.
- `poetics` and `profile` references point at chain 2.
- `absorption` is copied from the chain-2 profile (still the #213 unknown
  placeholder).
- `acoustic`/`evidence` are re-derived from the `0.12.0` accepted style tags:
  - chevron v2: `default`, `[]` -> `carpet`, `["carpet_floor"]`.
  - the other eleven: unchanged (`carpet`, `concrete`, `debris`, `carpet`).
- No metric value changed; see section 2.

### 4.5 Coverage report and mapping table

- `report_version`: `module-surface-palette-coverage-0.2.0` ->
  `...-0.3.0`.
- Counts: 40/7/1/0 -> 44/3/1/0.
- Chevron v2 row: four `null` -> four `resolved` (`backrooms_yellow`).
- Mapping table title `(0.2.0)` -> `(0.3.0)`; chevron v2 rows change state
  `null` -> `resolved (proposed)` and their material/palette ids as in 4.3.

### 4.6 Strict metadata records

All twelve chain-2 records:

- `metadata_version`: `module-metadata-1.0.0` -> `module-metadata-1.1.0`.
- `source_layers`, `inputs` and `poetics_ref` point at chain 2.
- `approval_refs` and `locks` point at `issue-311.json` for the reissued
  acoustic, descriptor-material and T6 mood/role approvals.
- `inputs.mapping_table` points at `mapping_v0.3.0.md`.
- Embedded `profile`, `surfaces`, `t6` and `acoustics.committed_block` are the
  chain-2 documents verbatim.
- `godot_source_textured_large_room_v1` inherits the tested exit and the
  derived-layout flag from its profile.
- `registration_accepted`, `scale_calibrated`, `layout_eligible_derived` policy
  and all acoustic field provenance rules are unchanged.

## 5. Receipts

`operator_approval_receipts/issue-311.json` is new and validates with the
existing tooling (`operator_approval_receipts.validate_receipts()`). It cites
#311 comment 723 and re-approves, for the new chain only:

- the twelve acoustic records' `acoustic` and probe fields (carry-forward of the
  #216 values, same fields);
- the chain-2 mapping table, with `derived_from` listing all twelve chain-2
  descriptors, so material id fields stay approved through the table;
- the twelve chain-2 T6 mood/role fields (carry-forward of the #219 values).

The receipt schema and validator accept issue 311. The frozen #216, #217, #218
and #219 receipts keep their bytes and still validate. #217 keeps pinning
`mapping_v0.1.0.md`; the validator only re-renders the current mapping table, so
a frozen table is checked by its own hash and descriptor hashes. `issue-218`
(lighting/scale overlays) was not superseded and was not reissued.

## 6. Code changes

### 6.1 Generators and version mechanism

| File | Change |
|---|---|
| `backfill_module_profiles.py` | One index (`0.12.0`); `ADMITTED_MODULE_IDS` (the eleven legacy ids + chevron v2); `expected_profiles()` resolves newest accepted poetics only; chain-2 names; `frozen_legacy_profiles()` keeps the chain-1 eleven for the pinned 0.2.0 measurement; build uses `plan_write` so it writes only when missing. |
| `module_profile.py` | `PROFILE_VERSION` -> `module-profile-0.2.0`. |
| `module_profile_t6.py` | Chain-2 names and version; build uses `write_deterministic` (refuses different bytes). |
| `module_surface_palette.py` | Chain-2 profile glob, descriptor names and version; reads `module_acoustics_v0.5.0.json` only; writes `coverage_v0.3.0` and `mapping_v0.3.0`; `write_deterministic`. |
| `module_acoustics_v5.py` (new) | Full-set carry-forward builder; version `module-acoustics-0.5.0`; writes `module_acoustics_v0.5.0.json` + pin, refusing replacement. |
| `module_acoustics.py` | Adds `generate-v5` / `check-v5`; the v0.1.0/v0.2.0/v0.4.0 historical commands stay unchanged. |
| `module_metadata.py` | Reads `v0.5.0` only; chain-2 strict names; `module-metadata-1.1.0`; refuses to overwrite an existing record instead of editing it; mapping-table input is v0.3.0. |
| `module_chain_versions.py` (new) | The loud guard: every module must have every chain-2 file, and no chain-2 file may name a superseded index, snapshot, poetics, profile, T6, descriptor or acoustic document. |

### 6.2 Readers and validators

- `template_validate.module_profile_paths()` / `module_profile_t6_paths()` read
  chain-2 names only.
- `template_module_contract._metadata_path()` points at the chain-2 strict name.
- `gmap_template.consolidated_records()` reads newest records for generation and
  accepts a `references` list for history.
- `gmap_validate.check_template_values()` re-derives a committed map with the
  map's own `module_metadata` pins, and `check_hashes()` validates each pin
  against the record it names. Committed maps stay valid and are never edited.
- `operator_approval_receipts`: current mapping table is v0.3.0; the frozen
  v0.1.0 table stays registered for the frozen #217 receipt; issue 311 is a
  known approval issue.
- Schemas bump: T6 `module-profile-t6-0.2.0`, descriptor
  `module-surface-palette-0.2.0`, metadata `module-metadata-1.1.0` (nested
  descriptor const included), receipt enum adds 311.

### 6.3 Tests

- Moved to chain-2 names and versions: `test_module_profiles.py`,
  `test_module_profile_t6.py`, `test_module_surface_palette.py`,
  `test_module_metadata.py`, `test_operator_approval_receipts.py`.
- `test_generative_map.py` and `test_gmap_template_v13.py`: committed maps are
  history; regeneration is asserted to validate and to pin the newest records,
  and redraw tests use the map's own pins.
- New: `test_module_acoustics_v5.py`, `test_module_chain_versions.py`.

## 7. Checks

### 7.1 Full test suite

Command: `python3 -m pytest -q godot_walk/scripts`

| | Before (HEAD `6bfa52d`) | After |
|---|---|---|
| Result | 1698 passed, 5 skipped, 94 subtests passed, 0 failed (#308 §6.1; #310 added no tests) | **1707 passed, 5 skipped, 94 subtests passed, 0 failed** (303.91 s) |
| Delta | — | +9 tests (5 acoustic-v5, 4 chain-version), no failures |

### 7.2 Library-upgrade postcheck

Command: `python3 godot_walk/scripts/library_upgrade.py postcheck`

| | Before (HEAD worktree) | After |
|---|---|---|
| Exit code | 0 | 0 |
| Failures | 0 | 0 |
| `current` | 40 | 40 |
| `for_older_index` | 155 | 155 |
| `frozen` | 75 | **77** |
| `pinned` | 0 | 0 |
| `superseded` | 78 | 78 |
| `unbound` | 71 | 71 |
| Seals checked | 2034 | **2049** |
| Seal problems | 0 | 0 |

Frozen rises by two: the new `module_acoustics_v0.5.0.json.sha256` pin and the
new `issue-311.json` receipt. No map, seal, ledger citation or existing pin
breaks.

### 7.3 Source registration

`python3 godot_walk/scripts/register_video_sources.py validate`:
`{"valid": true, "registered_count": 13}` before and after.

### 7.4 Builder and guard checks

| Command | Result |
|---|---|
| `backfill_module_profiles.py check` | `{"valid": true, "errors": []}` |
| `module_profile_t6.py check` | `{"valid": true, "errors": []}` |
| `module_surface_palette.py check` | `validated surface/palette descriptors for 12 modules` |
| `module_acoustics.py check` / `check-v2` / `check-v4` | all `{"valid": true, "errors": []}` (frozen history reproduced) |
| `module_acoustics.py check-v5` | `{"valid": true, "errors": []}` |
| `module_metadata.py --check` | exit 0 |
| `module_chain_versions.py check` | `{"valid": true, "errors": []}` |
| `operator_approval_receipts.validate_receipts()` | `[]` |

### 7.5 Linters

`python3 -m ruff check` on the new and changed files: the new files
(`module_acoustics_v5.py`, `module_chain_versions.py`, their tests) are clean.
The remaining findings in `module_metadata.py`, `module_profile_t6.py`,
`module_surface_palette.py`, `operator_approval_receipts.py`,
`template_validate.py` and `test_gmap_template_v13.py` are the same 16 that
exist at HEAD; this change adds none.

## 8. Files changed

Modified:

```
docs/LIBRARY_INDEX_UPGRADE_PROCESS.md
godot_walk/room_catalog/module_surface_palette_README.md
godot_walk/room_catalog/module_metadata.schema.json
godot_walk/room_catalog/module_profile_t6.schema.json
godot_walk/room_catalog/module_surface_palette.schema.json
godot_walk/room_catalog/operator_approval_receipt.schema.json
godot_walk/scripts/backfill_module_profiles.py
godot_walk/scripts/gmap_template.py
godot_walk/scripts/gmap_validate.py
godot_walk/scripts/module_acoustics.py
godot_walk/scripts/module_metadata.py
godot_walk/scripts/module_profile.py
godot_walk/scripts/module_profile_t6.py
godot_walk/scripts/module_surface_palette.py
godot_walk/scripts/operator_approval_receipts.py
godot_walk/scripts/template_module_contract.py
godot_walk/scripts/template_validate.py
godot_walk/scripts/test_generative_map.py
godot_walk/scripts/test_gmap_template_v13.py
godot_walk/scripts/test_module_metadata.py
godot_walk/scripts/test_module_profiles.py
godot_walk/scripts/test_module_surface_palette.py
godot_walk/scripts/test_operator_approval_receipts.py
```

New chain-2 records (all listed in section 3), plus:

```
godot_walk/room_catalog/module_acoustics_v0.5.0.json (+ .sha256)
godot_walk/room_catalog/module_surface_palette_coverage_v0.3.0.json
godot_walk/room_catalog/module_surface_palette_mapping_v0.3.0.md
godot_walk/room_catalog/operator_approval_receipts/issue-311.json
godot_walk/scripts/module_acoustics_v5.py
godot_walk/scripts/module_chain_versions.py
godot_walk/scripts/test_module_acoustics_v5.py
godot_walk/scripts/test_module_chain_versions.py
godot_walk/evidence/2026-11-26-issue-311/REPORT.md
```

No committed map, map fill, map drawing, shape room, integration proposal,
catalog, snapshot, index, accepted poetics record, pin register or chain-1 file
was edited.

## 9. Review items

1. Review the chevron v2 palette result in section 4.3. All four surfaces now
   resolve to `backrooms_yellow` through the palette registry; the evidence
   status remains `proposed`.
2. Review the `issue-311.json` receipt wording. It is a carry-forward approval,
   not a new listening session; `operator_listening` stays `pending` in
   `v0.5.0`.
3. `module-metadata-1.1.0` is the new strict schema version. Any consumer that
   asserts the old const must read the new one; this rebuild moved every
   repository reader, but an out-of-tree consumer would need the same bump.
4. No map was regenerated. The next map generation on `0.12.0` will pin chain 2.

No push. Issue #311 stays open.
