# Issue 306 — carry catalog-0.11.0 module metadata and add the chevron v2 template record

Date: 2026-11-25
Issue: #306 (option 1, steps 1–2 of the #304 report)
Status: **worker steps complete; operator acceptance not run.**
The nine source-room drafts are refreshed for catalog `0.11.0`; the operator
accept script is written but not run. The strict `module-metadata-1.0.0` record
for chevron v2 cannot be built from the repository inputs that exist today, so a
versioned map-template projection is committed at the canonical path; section 5
states exactly what is and is not in it.

## 1. Scope followed

Read first: `godot_walk/evidence/2026-11-25-issue-304/REPORT.md` sections 2 and
6, and `docs/LIBRARY_INDEX_UPGRADE_PROCESS.md` sections 4–9.

- No `accept-module-metadata`, no `decide-integration`.
- No catalog, snapshot, index, committed map, fill, SVG, shape room, accepted
  record or hash-pinned/frozen artifact was edited.
- No lookup-rule change: newest accepted record for the index in use, no
  downgrade, no v1 fallback.
- The only ledger writes are the documented `refresh-module-metadata` stage
  events (append-only `module_metadata_derived` records).
- No push and no issue close. Issue #306 stays open.

Index in use:
`godot_walk/room_catalog/library_index/godot_psx_room_kit-0.11.0.json`
(`e03edc67a97ae01b9383cb6ebb3f5043caa75387d0e342c43d8f504dc26c9da6`).
Catalog snapshot:
`godot_walk/room_catalog/catalog_snapshots/godot_psx_room_kit-0.11.0.json`
(`e4b0d7319d56c0eefc80ce01a5c7289de413480f9b24cbe91f19acdf01ca9f4a`).

## 2. Inventory — the 17 modules that are not accepted for 0.11.0

The index has 21 modules. Four already have an `operator_accepted` record bound
to `0.11.0`: chevron v2 (#275), slot canyon v1, nested-light corridor v2 and
snow-garden courtyard v2. The remaining 17 split into **6 authored kit modules,
9 source modules with an older accepted record, and 2 source modules with only
a `0.11.0` draft and no accepted record at all.** The last two mean the
"other 17 all have an accepted record" wording in #304 is not exact for #278 and
#279.

`sockets` lists the tested sockets in the 0.11.0 index. A module without a
tested socket cannot be a leaf cell in a generated map even after acceptance.

| # | module_id | kind | old accepted index | tested sockets | 0.11 draft | used by committed gmap-2027 | used by committed gmap-2060 |
|---:|---|---|---|---|---|---|---|
| 1 | `godot_early_pocket_pass_through_v1` | kit | 0.5.0 | — | no | — | — |
| 2 | `godot_early_pocket_single_west_v1` | kit | 0.5.0 | `west` | no | **yes** | — |
| 3 | `godot_early_pocket_three_way_v1` | kit | 0.5.0 | — | no | — | — |
| 4 | `godot_later_bay_column_bounded_v1` | kit | 0.5.0 | `east` | no | — | **yes** |
| 5 | `godot_source_textured_large_room_hall_end_v1` | kit | 0.5.0 | — | no | — | — |
| 6 | `godot_source_textured_large_room_v1` | kit | 0.5.0 | `hall_end` | no | — | — |
| 7 | `godot_gopro_industrial_hall_frame1097_v1` | source | 0.5.0 | — | no | — | — |
| 8 | `godot_gopro_industrial_hall_south_socket_v1` | source | 0.5.0 | `south` | no | — | **yes** |
| 9 | `video_102caf53423018b7_chevron_corridor_v1` | source | 0.6.0 | — | no | — | — |
| 10 | `video_2671b32f256a4ee7_chevron_corridor_v1` | source | 0.6.0 | — | no | — | — |
| 11 | `video_61b91dbeb9026dc7_chevron_cross_corridor_v1` | source | 0.6.0 | — | no | — | — |
| 12 | `video_b9161c467ed2d30a_bill_viola_single_room_v1` | source | 0.5.0 | — | no | — | — |
| 13 | `video_ccf9722164a0bdc8_debris_window_rock_north_socket_v1` | source | 0.5.0 | `north` | no | — | — |
| 14 | `video_ccf9722164a0bdc8_debris_window_rock_room_v1` | source | 0.5.0 | — | no | — | — |
| 15 | `video_d857abe7a94da9d1_nested_light_corridor_v1` | source | 0.6.0 | — | no | — | — |
| 16 | `video_2671b32f256a4ee7_chevron_corridor_v2_north_south_socket_v1` | source | **none** | — | yes (0.9.0 old draft superseded by #292) | — | — |
| 17 | `video_61b91dbeb9026dc7_chevron_cross_corridor_v2_north_south_socket_v1` | source | **none** | — | yes (0.10.0 old draft superseded by #292) | — | — |

### 2.1 Which modules the 0.14.0 generator and the two maps use

- **Committed maps.** `gmap-2027-gmap-0.14.0` places
  `godot_early_pocket_single_west_v1` (row 2). `gmap-2060-gmap-0.14.0` places
  `godot_later_bay_column_bounded_v1` (row 4) and
  `godot_gopro_industrial_hall_south_socket_v1` (row 8). These are the three
  rows of the 17 that the committed 0.14.0 maps use.
- **Newest-only regeneration.** Both committed 0.14.0 maps now regenerate with
  chevron v2 (#275) in place of those rows. Chevron v2 is one of the four
  already accepted modules, not one of the 17. That is why the template layer
  needs its record (section 5).
- **After the operator accepts the carry-over.** `gmap_modules.usable_modules()`
  needs accepted poetics, a form role, a rarity tier and at least one tested
  socket. Of the 17, only rows 2, 4, 6, 8 and 13 have a tested socket. The 0.14.0
  generator can therefore use those five once accepted; the other 12 stay
  unavailable as leaf cells because they have no tested socket.
- **0.14.0 test fixture.** `lib_011` reads the 0.11.0 index. Before acceptance it
  sees only chevron v2 as layout-usable and places it in seed 2027. The other
  socket variants still contribute their footprints to
  `cell_footprint_classes()` because they are not usable yet.

## 3. Refresh of the source-room drafts

`refresh-module-metadata` is a source-room stage. It was run for the **9 source
modules that have an older accepted record**; the 2 draft-only modules (rows 16
and 17) already have a `0.11.0` draft. The 6 authored kit modules have no
refresh stage at all: #292 gap 6 is still open, and no ledger event exists for a
kit draft to supersede.

Each command was:

```
python3 godot_walk/scripts/source_ingestion_runner.py refresh-module-metadata \
  <source-id> --room-id <room> --reason "Refresh the derived draft for catalog 0.11.0 ..."
```

| module_id | source / room | old draft index | new draft | new draft SHA-256 | event | `content_changed` |
|---|---|---|---|---|---|---|
| `godot_gopro_industrial_hall_frame1097_v1` | `video-ccf9722164a0bdc8` / `industrial-hall-panorama-v3` | 0.5.0 | `…/industrial-hall-panorama-v3/module_poetics_v1.0.11.0.json` | `bef7c2de2504…` | 55 | `[]` |
| `godot_gopro_industrial_hall_south_socket_v1` | `video-ccf9722164a0bdc8` / `industrial-hall-panorama-v4-south-socket` | 0.5.0 | `…/industrial-hall-panorama-v4-south-socket/module_poetics_v1.0.11.0.json` | `da115f4d56f3…` | 56 | `[]` |
| `video_102caf53423018b7_chevron_corridor_v1` | `video-102caf53423018b7` / `chevron-corridor-v1` | 0.6.0 | `…/chevron-corridor-v1/module_poetics_v1.0.11.0.json` | `004cf7eafbae…` | 23 | `[]` |
| `video_2671b32f256a4ee7_chevron_corridor_v1` | `video-2671b32f256a4ee7` / `chevron-corridor-v1` | 0.6.0 | `…/chevron-corridor-v1/module_poetics_v1.0.11.0.json` | `69ecfefc7534…` | 20 | `[]` |
| `video_61b91dbeb9026dc7_chevron_cross_corridor_v1` | `video-61b91dbeb9026dc7` / `chevron-cross-corridor-v1` | 0.6.0 | `…/chevron-cross-corridor-v1/module_poetics_v1.0.11.0.json` | `45eada716faf…` | 18 | `[]` |
| `video_b9161c467ed2d30a_bill_viola_single_room_v1` | `video-b9161c467ed2d30a` / `bill-viola-single-room-v1` | 0.5.0 | `…/bill-viola-single-room-v1/module_poetics_v1.0.11.0.json` | `708ba1ba9ede…` | 20 | `[]` |
| `video_ccf9722164a0bdc8_debris_window_rock_north_socket_v1` | `video-ccf9722164a0bdc8` / `debris-window-rock-room-v2-north-socket` | 0.5.0 | `…/debris-window-rock-room-v2-north-socket/module_poetics_v1.0.11.0.json` | `a2b02df1340a…` | 57 | `[]` |
| `video_ccf9722164a0bdc8_debris_window_rock_room_v1` | `video-ccf9722164a0bdc8` / `debris-window-rock-room-v1` | 0.5.0 | `…/debris-window-rock-room-v1/module_poetics_v1.0.11.0.json` | `326088a1870a…` | 58 | `[]` |
| `video_d857abe7a94da9d1_nested_light_corridor_v1` | `video-d857abe7a94da9d1` / `nested-light-corridor-v1` | 0.6.0 | `…/nested-light-corridor-v1/module_poetics_v1.0.11.0.json` | `724978ef853d…` | 24 | `[]` |

No draft changed content. Every change is a binding change (`library_index`,
`catalog_snapshot_sha256`), so the operator's carry-over poetics remain valid
without reinterpretation. The old fixed-name drafts are untouched; the new
versioned files supersede them.

## 4. Operator accept script (not run)

`godot_walk/evidence/2026-11-25-issue-306/accept_module_metadata.sh` contains
the commands and no command was executed. Every poetics value is copied
unchanged from the module's current accepted record by a generator; only
`--reason` is new.

- **9 runnable `accept-module-metadata` commands**, one per refreshed source
  room. Each was validated in memory against its refreshed draft with
  `accepted_record` + `check_schema`: all 9 produce a schema-valid
  `operator_accepted` record. Only `godot_gopro_industrial_hall_south_socket_v1`
  and `video_ccf9722164a0bdc8_debris_window_rock_north_socket_v1` set
  `layout_eligible_derived: true` (the other refreshed modules still have no
  tested socket).
- **6 authored kit modules are blocked.** The runner has no
  `accept-module-metadata` for a source-less module, and `accept-kit` requires a
  draft bound to the 0.11.0 index while only the 0.5.0 fixed-name draft exists.
  The script lists the would-be `accept-kit` commands commented out and marks
  them blocked; a kit draft-refresh path is still needed (#292 gap 6).
- **2 source modules have nothing to carry over.** Rows 16 and 17 have only
  `draft_mechanical` 0.11.0 drafts and no accepted record; the script notes that
  the operator must make a fresh poetics decision, never a copy.

## 5. Chevron v2 consolidated metadata

### 5.1 What the strict path requires and why it cannot run

`module_metadata.generate()` is the existing strict path used by the other
modules. It requires all of:

- `module_profile_v1.json`,
- `module_surface_palette_v1.json`,
- `module_profile_t6_v1.json`,
- an entry in `module_acoustics_v0.2.0.json` (the measured 11-module sidecar).

Chevron v2 has none of those. `_module_inputs()` returns exactly 11 modules and
does not include chevron v2; `record_paths()` returns 11 records. The #216 probe
results and the v0.2.0 sidecar have no chevron v2 entry. Adding a 12th profile,
descriptor, T6 overlay and acoustic entry would widen the eleven-module
contract (`test_module_profiles`, `test_module_profile_t6`,
`test_module_surface_palette`, `test_module_metadata`) and would need a new
measured acoustic probe. That is a separate template-contract issue, not a
metadata carry-over.

### 5.2 What was added instead

A map-template projection was written at the canonical source-room path through
the module that already owns `record_paths()`:

| Item | Value |
|---|---|
| File | `godot_walk/source_library/sources/video-102caf53423018b7/rooms/chevron-corridor-v2-north-south-socket/module_metadata.json` |
| SHA-256 | `36457e72c7da132f0e9c45e430ba2074a7842a96dfb4685c50881350face3461` |
| Pin | `…/module_metadata.json.sha256` |
| Version | `module-metadata-map-projection-0.1.0` |
| Builder | `module_metadata.build_map_projection()` |
| Inputs | accepted `module_poetics_v2.0.11.0.json` → `module_profile.build_profile()` |

`gmap_template.consolidated_records()` now reads strict records plus
projections. The strict eleven-record contract is unchanged:
`record_paths()` still returns 11, and `module_metadata.py --check` is clean.
The projection carries the `profile` (shape, mood, absorption placeholder) that
the template layer reads, and points at the accepted poetics record.

### 5.3 Limitation and follow-up

This is a **template projection, not a measured consolidated record**. It has no
probe-derived acoustics, surface descriptor or T6 overlay. The file says so in
its `limitations` list, and its `metadata_version` deliberately differs from
`module-metadata-1.0.0`. A follow-up should run the #216 probe and add the
missing layers so the strict record can replace the projection. Until then this
is the smallest change that stops `gmap_template` from refusing chevron v2
without inventing acoustics or widening the eleven-module contract.

## 6. Checks

All commands ran from the repository root unless stated. The full suite was run
with `timeout 580` inside a 600 s tool budget.

### 6.1 Preflight and postcheck

| Report | Exit | Groups / result |
|---|---|---|
| `PREFLIGHT-before.json` | 1 | hazard `candidate_version_already_used` (candidate is the live catalog, there is no bump here); `will_become_stale` 17, `already_stale` 186, frozen 71, unbound 72 |
| `PREFLIGHT-after.json` | 1 | same hazard; `will_become_stale` 26, `already_stale` 186, frozen 71, unbound 72 (the 9 new drafts are now bound to 0.11.0) |
| `POSTCHECK-before.json` | 1 | 42 failures; current 17, superseded 8, for_older_index 136, frozen 71, unbound 72; 1741 seals |
| `POSTCHECK-after-drafts.json` | 1 | 33 failures; current 26, superseded 17; 1777 seals |
| `POSTCHECK-after.json` | 1 | **33 failures**; current 26, superseded 17, for_older_index 136, frozen 71, unbound 72; 1777 seals |

The postcheck failure classes after the work are:

| Class | Count | Why it remains |
|---|---:|---|
| `source_accepted_metadata` | 9 | Only the operator `accept-module-metadata` may replace the old accepted record. These are exactly the nine refreshed rooms. |
| `kit_accepted_metadata` | 6 | No 0.11 kit refresh/accept path (section 4). |
| `kit_derived_draft` | 6 | Same kit gap. |
| `integration_proposal` | 12 | No new map was generated or proposed in this task. |

So the 0.11.0 stale count drops by **9** now (the refreshed drafts) and will
drop by another **9** only after the operator accepts the source records. The
kit 12 and proposal 12 are outside this task.

### 6.2 Other validators

| Command | Result |
|---|---|
| `python3 godot_walk/scripts/register_video_sources.py validate` | `{"valid": true, "registered_count": 13}` |
| `python3 godot_walk/scripts/module_metadata.py --check` | exit 0 (strict 11-record contract clean) |
| `python3 godot_walk/scripts/template_validate.py` | `{"valid": true, "source_manifests": 46, "module_profiles": 22, "generative_maps": 70, "errors": []}` |
| Versioned-draft schema/binding check | all 15 `module_poetics_v1.0.11.0.json` source drafts (the 9 new + the 6 from #292) pass `check_draft` against the 0.11.0 index and snapshot; 0 errors |
| `ruff check godot_walk/scripts` | 130 findings, the same count as commit `477e4a0`; the changed files keep their 7 pre-existing findings (0 new) |

### 6.3 Full Python suite, with explicit timeout

Before (main at `477e4a0`): `timeout 580 python3 -m pytest -q godot_walk/scripts`
→ **6 failed, 1654 passed, 5 skipped, 94 subtests passed** (331.45 s).

After: `timeout 580 python3 -m pytest -q godot_walk/scripts`
→ **4 failed, 1656 passed, 5 skipped, 94 subtests passed** (337.52 s).

| #307 test | After this task |
|---|---|
| `test_generative_map.py::test_gmap_014_generation_is_deterministic` | **fixed** |
| `test_generative_map.py::test_gmap_014_validator_reports_an_uncovered_footprint` | **fixed** |
| `test_generative_map.py::test_gmap_014_large_cells_cover_every_socket_variant_footprint` | still fails, but no longer on metadata: the assertion expects `(12, 20)` in `cell_footprint_classes()`. Chevron v2 is now layout-usable, so it is correctly excluded. This is a stale test expectation for #307, not a missing record. |
| `test_template_schema.py::test_committed_maps_still_validate_unchanged` | still fails: the committed 0.14.0 maps pin old metadata. #307 owns the committed-map decision. |
| `test_library_upgrade.py::test_map_generation_refuses_a_rebound_seed` | still fails: the synthetic bump has no accepted 0.11.x records. #307 owns the fixture flow. |
| `test_library_upgrade.py::test_map_generation_with_a_new_seed_binds_the_current_index` | still fails for the same reason. #307 owns the fixture flow. |

Net: **2 of the 6 are fixed by this task; 1 is now a one-line test-expectation
update for #307; 3 remain #307's own work.**

## 7. Files changed

New drafts (9):
`module_poetics_v1.0.11.0.json` in the nine source rooms listed in section 3.

New projection and pin (2):
`godot_walk/source_library/sources/video-102caf53423018b7/rooms/chevron-corridor-v2-north-south-socket/module_metadata.json`
and its `.sha256`.

Append-only ledger events (9 events in 6 source ledgers):
`video-ccf9722164a0bdc8/events.jsonl` (4), `video-102caf53423018b7/events.jsonl`
(1), `video-2671b32f256a4ee7/events.jsonl` (1),
`video-61b91dbeb9026dc7/events.jsonl` (1), `video-b9161c467ed2d30a/events.jsonl`
(1), `video-d857abe7a94da9d1/events.jsonl` (1).

Code (2):
`godot_walk/scripts/module_metadata.py` (projection builder and path split),
`godot_walk/scripts/gmap_template.py` (read strict records plus projections).

Evidence (this directory): `REPORT.md`, `accept_module_metadata.sh`,
`PREFLIGHT-before.json`, `PREFLIGHT-after.json`, `POSTCHECK-before.json`,
`POSTCHECK-after-drafts.json`, `POSTCHECK-after.json`.

No catalog, snapshot, index, map, fill, drawing, shape room, accepted record or
hash-pinned/frozen artifact was edited. No push.

## 8. Open items for the operator

1. Run `accept_module_metadata.sh` (source commands only) to replace the nine
   old accepted records. The kit 12 and the two draft-only source rooms still
   need a separate decision/path.
2. Decide whether the chevron v2 map projection is acceptable as an interim
   template record, or commission the #216 probe plus profile/descriptor/T6
   layers for the strict `module-metadata-1.0.0` record.
3. #307 should update the stale `(12, 20)` footprint expectation and decide the
   committed-map validation rule.
