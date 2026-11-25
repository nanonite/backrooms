# Issue 307 — fix main after #304 without reverting the newest-only lookup

Date: 2026-11-25
Issue: #307 (child of #304; blocked by #306 and #309)
Status: **implementation complete for the test/fixture fixes.** One committed-map
test and the 12 stale integration proposals remain by design; section 5 is the
operator decision request. Nothing in section 5 was implemented.

## 1. Scope and invariants

Kept exactly as decided by #304:

- `module_metadata_lookup.resolve_accepted_metadata` still reads only the
  newest record for the catalog version of the index in use, with no fallback
  to an older catalog version and no fallback to the v1 draft.
- The no-downgrade rule from #294 is unchanged: a newer unusable record never
  silently falls back to an older usable one.
- No committed map, shape room, `catalog.json`, snapshot, index, pin register,
  frozen file, accepted metadata record or integration proposal was edited.
- `accept-kit`, `accept-module-metadata` and `decide-integration` were not run.

Changed files are test fixtures/assertions only (`git diff --stat`):

```
godot_walk/scripts/test_generative_map.py         |  5 ++++-
godot_walk/scripts/test_library_upgrade.py        | 10 ++++++++++
godot_walk/scripts/test_module_metadata_lookup.py | 24 ++++++++++++++++-------
```

plus this report.

## 2. Failing tests before the change

Command: `cd godot_walk && python -m pytest scripts -q`

```
5 failed, 1672 passed, 5 skipped, 94 subtests passed in 333.65s

FAILED scripts/test_generative_map.py::test_gmap_014_large_cells_cover_every_socket_variant_footprint
FAILED scripts/test_library_upgrade.py::test_map_generation_refuses_a_rebound_seed
FAILED scripts/test_library_upgrade.py::test_map_generation_with_a_new_seed_binds_the_current_index
FAILED scripts/test_module_metadata_lookup.py::test_catalog_011_reads_the_versioned_record_and_rejects_older_bindings
FAILED scripts/test_template_schema.py::test_committed_maps_still_validate_unchanged
```

The task/operator note listed four failures. The fifth
(`test_catalog_011_reads_the_versioned_record_and_rejects_older_bindings`) is a
second #309 staleness that the note did not list; it is diagnosed and fixed in
section 4 because it is the same class of stale test assumption and nothing
else was hiding it.

## 3. Root cause of each failure

### 3.1 `test_gmap_014_large_cells_cover_every_socket_variant_footprint`

`test_generative_map.py:334` asserted that `(12, 20)`, `(10, 24)` and
`(16, 20)` are all required cell footprints. `(12, 20)` comes from
`video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1`.

At the time the #293 test and report were written (2026-11-23) that module had
only a v1 draft, so `layout_usable` was false and the module needed a cell.
Commit `5d080ba` (#285, 2026-11-24) later accepted its
`module_poetics_v2.0.11.0.json`; that record says
`layout_eligible_derived: true`. Under the newest-only lookup the module is now
a usable tested-socket leaf, so `cell_footprint_classes()` correctly stops
requesting a cell for it. The test assertion was stale, not the lookup and not
the generator.

This is **not** a missing chevron v2 profile/palette value and does not need
#308. The generated `gmap-0.14.0` document and `validate_document()` both
already passed; only the hard-coded expected set was out of date.

### 3.2 `test_map_generation_refuses_a_rebound_seed` and `test_map_generation_with_a_new_seed_binds_the_current_index`

Both tests did:

1. `generation_ready()` — accept source `r1` and kit `kit_room_v1` at index
   `9.9.9`;
2. generate seed 7;
3. `upgrade.bump()` to `10.0.0`;
4. generate again **without refreshing or accepting anything for the new
   index**.

Before #304 the old accepted record was still eligible through the fallback, so
step 4 reached the write collision. Under newest-only the records at `9.9.9`
are correctly rejected for `10.0.0`, so generation fails earlier with
`GenerationError: no valid map for seed 7 within 50 attempts`. The tests relied
on the removed fallback; they did not follow the documented
**bump -> refresh -> accept** flow.

### 3.3 `test_module_metadata_lookup::test_catalog_011_reads_the_versioned_record_and_rejects_older_bindings`

The test was written in #304 when only source rooms had 0.11.0 versioned records
(`module_poetics_v2.0.11.0.json`). #309 then accepted the six kit carry-over
records with the kit name (`<module>-v1.0.11.0.accepted.json`). The test's
blanket suffix check rejected the valid kit names. It also used
`godot_early_pocket_single_west_v1` as the example of an unusable module, but
#309 gives that module a valid 0.11.0 accepted record, so it is now usable.

The lookup itself is correct: every resolved record is a 0.11.0 record, and a
module with no 0.11.0 record is still unusable. Only the test's naming and
example assumptions were stale.

### 3.4 `test_template_schema::test_committed_maps_still_validate_unchanged`

`gmap-2027-gmap-0.14.0.json` pins
`godot_walk/room_catalog/module_poetics/godot_early_pocket_single_west_v1-v1.accepted.json`
for cell `c12`. #309 accepted
`godot_early_pocket_single_west_v1-v1.0.11.0.accepted.json` for catalog
`0.11.0`. `gmap_module_rules.check_cell()` compares the map's pinned record with
the record the **live newest-only lookup** reads, so the immutable map is now
compared against a moving library view and fails with
`stale_metadata_record: c12: record differs from the one the library reads`.

The map, the index it cites and the metadata file it pins have not changed; the
validator's comparison target moved. Fixing this needs a decision on validator
semantics, so no validator code was changed (section 5).

### 3.5 The 12 stale integration proposals (postcheck, not pytest)

`python godot_walk/scripts/library_upgrade.py postcheck` exits 1 with exactly
12 failures, all `integration_proposal` records of
`video-b9161c467ed2d30a / bill-viola-single-room-v1` for maps
`gmap-1..gmap-3-gmap-0.1.0`:

```
godot_walk/source_library/sources/video-b9161c467ed2d30a/rooms/bill-viola-single-room-v1/integration_proposals/
  gmap-1-gmap-0.1.0/{13967231a4c8a589,2db216774ab254fb,a4fd027067b7e74e,f3a91d357f872224}.json
  gmap-2-gmap-0.1.0/{40de257348ca3752,4ceaa5cfdf0bd5c9,8ae436301fce59f0}.json
  gmap-3-gmap-0.1.0/{a616be9c7da47636,b810b1d6f4bcad12,c6499c773c4ff675,c7ca5bd92a3e0d26,fbc4936867b10cdc}.json
```

Each cites `library_index_sha256 = 147b1cb9…f49f`
(`godot_psx_room_kit-0.5.0.json`), which is still present and still hashes to
that value. `postcheck` has no historical state for this class: any bound
artifact whose hash differs from the current index and is not pinned is a
failure. They are immutable proposals for maps that postcheck already reports
as `for_older_index`; they are not consumed by current generation. Options and
effects are in section 5.2. No code or proposal was changed.

## 4. Changes made

### 4.1 `test_generative_map.py`

Replaced the stale expected set with the footprints the current 0.11.0 library
actually requires, with a comment recording why `(12, 20)` left the set:

```python
# (12, 20) needed a cell until #285 accepted the 102caf chevron v2 record,
# which makes that module usable as a tested-socket leaf. The remaining
# socket variants still need a cell large enough for their footprint.
assert {(10, 20), (10, 24), (16, 20)} <= footprints
```

The rest of the test — including the loop that proves every current footprint
fits a generated walkable cell — is unchanged.

### 4.2 `test_library_upgrade.py`

Added one helper that performs the documented flow after a bump, then called it
in both failing tests:

```python
def bind_new_index(upgrade: Upgrade) -> None:
    """Follow bump -> refresh -> accept so source and kit records name the new index."""
    upgrade.refresh()
    upgrade.accept()
    upgrade.kit_refresh()
    upgrade.kit_accept()
```

No production lookup code and no test expectation about newest-only was
changed. The two tests now prove:

- regenerating seed 7 against the new index is refused because the map content
  (including the new index binding) differs from the committed file;
- regenerating seed 8 writes a document whose `library_index.sha256` is the new
  index hash.

### 4.3 `test_module_metadata_lookup.py`

- Added `is_versioned_011_record()` accepting both documented 0.11.0 record
  names: source `module_poetics_v2.0.11.0.json` and kit
  `<module>-v1.0.11.0.accepted.json`.
- Kept the strict check that every resolved 0.11.0 record is one of those
  names; older `module_poetics_v2.json` records are still rejected.
- Replaced the now-usable `godot_early_pocket_single_west_v1` example with
  `video_61b91dbeb9026dc7_chevron_cross_corridor_v2_north_south_socket_v1`,
  which has no 0.11.0 accepted record, and asserted it is unusable with the
  `no accepted metadata record for catalog version 0.11.0` reason.

This strengthens, rather than removes, the newest-only assertions.

## 5. Operator decision requested (not implemented)

### 5.1 Committed-map validation: validate against the history the map pins

**Recommendation.** A committed map is immutable history. Validate it against
the library index and metadata records **it pins**, and keep newest-only
accepted-record resolution for new generation. New maps will still be built
from the newest accepted records; once written, their pinned records become the
contract for later validation.

**Exact proposed code changes**

1. `godot_walk/scripts/gmap_library.py`
   - Refactor `load_module()` so its body can take a resolved record rather
     than always calling `resolve_accepted_metadata()`.
   - Add `load_pinned_library(document, root)`:
     - read `document["library_index"]["path"]` and verify its SHA-256 against
       `document["library_index"]["sha256"]` (already checked by
       `gmap_validate.check_hashes`);
     - build `{module_id: record}` from
       `document["library_index"]["metadata_records"]`;
     - construct each `LibraryModule` from the pinned record path/body, not
       from the live newest lookup;
     - leave `load_library()` untouched for generation.
2. `godot_walk/scripts/gmap_validate.py`
   - In `_load_library_for_validation()`, call `load_pinned_library(document,
     root)` instead of `load_library(path, root)`. `module_errors()` already
     accepts a `Library`, so `check_cell()` then compares the cell's
     `metadata_record` with the map's own pinned record.
   - Generation paths in `gmap_build.py` / `generative_map.generate()` do not
     change: they keep using `load_library()` and newest-only resolution.

**Tests**

- `test_template_schema.py::test_committed_maps_still_validate_unchanged` must
  pass with no map edits.
- Add to `test_gmap_modules.py`:
  - a document whose cell record equals the pinned record but differs from the
    live newest record validates clean;
  - changing the cell record to another existing, correctly hashed record that
    is not the pinned one still reports `stale_metadata_record`;
  - changing the pinned record hash still reports `stale_metadata_record`;
  - an unpinned module cell reports `stale_metadata_record`.
- Keep a regression test that a newly generated `gmap-0.14.0` document still
  uses the newest accepted records (the `metadata_records` it writes equal the
  live lookup result at generation time).

**Effect on the 12 stale proposals:** none. This is the map validator, not
`library_upgrade.postcheck`.

**Alternatives considered**

- *Relax `stale_metadata_record` only when the map's index is not the current
  index.* Smaller diff, and `gmap-2027` passes, but historical maps would lose
  the record-equality check; it would also validate roles/layout against live
  metadata. Not recommended.
- *Regenerate/replace the committed map.* Forbidden by the task and would
  rewrite immutable history. Not an option.

### 5.2 The 12 stale integration proposals

**Recommendation (Option A):** treat an `integration_proposal` as
`for_older_index` when the index it cites is still present and unchanged.

**Exact proposed code changes**

1. `godot_walk/scripts/library_upgrade_inventory.py`
   - Add `IMMUTABLE_HISTORY_CLASSES = (INTEGRATION_PROPOSAL,)`.
   - Add `_index_paths_by_sha(root)` returning `{sha256: relative index path}`
     for `godot_walk/room_catalog/library_index/*.json`.
   - In the `FLAT_BOUND_CLASSES` branch of `collect_artifacts()`, set
     `index_path` from that map when `library_index_sha256` is known.
2. `godot_walk/scripts/library_upgrade.py`
   - Import `IMMUTABLE_HISTORY_CLASSES`.
   - In `postcheck()`, before `_pinned_state()`, add:
     if the artifact's class is in `IMMUTABLE_HISTORY_CLASSES`, its `index_path`
     is known, that file exists, and its hash equals `index_sha256`, append it
     to `groups["for_older_index"]` and continue.
   - This mirrors the existing `_map_state()` older-index branch; no pin or
     artifact is written.
3. Tests in `test_library_upgrade.py`
   - `test_postcheck_reports_an_old_integration_proposal_as_for_older_index`:
     accept at the first version, make and propose a map, bump, refresh and
     accept, then assert exit 0 and the proposal in `for_older_index`.
   - `test_postcheck_fails_a_proposal_bound_to_an_unknown_index`: rewrite the
     fixture proposal's `library_index_sha256` to an unused hash and assert it
     stays in `failures`.
   - `test_postcheck_still_fails_a_current_index_proposal_with_a_bad_map`: keep
     a failure for a proposal that cites the current index but a missing or
     changed map.

**Effect on the 12 stale proposals:** all 12 cite the present, unchanged
`godot_psx_room_kit-0.5.0.json` (`147b1cb9…f49f`), so they move from
`failures` to `for_older_index`. Postcheck failures go from 12 to 0 and exit 1
to 0 (assuming no other artifact changes). Nothing is edited or pinned.

**Other options and their effect on the 12**

| Option | Change | Effect on the 12 |
|---|---|---|
| B. Operator pins them | Add 12 `library_index_pins.json` entries with `library_index_sha256 = 147b1cb9…` | 12 become `pinned`; failures 0; no code change. Claims they are current decisions and adds 12 permanent pins to history. |
| C. Re-propose the room against 0.11.0 | Run `propose_integrations` with a current map | Adds new proposals but leaves the 12 old files stale; 12 failures remain. Must be combined with A or B. |
| D. Delete the old proposals | Remove files | Forbidden: destroys immutable history, can break ledger seals. Not an option. |
| E. Ignore all stale integration proposals | Skip the class in postcheck | 12 vanish with no historical record; future broken proposals would also be hidden. Not recommended. |
| F. Treat a proposal as history when its `map_id` map is `for_older_index` | Key off the map instead of the cited index | 12 move to `for_older_index`, but a missing/changed old index would go unnoticed if its map is still present. Weaker than A. |

## 6. Verification

### Failing tests after the change

Command: `cd godot_walk && python -m pytest scripts -q`

```
1 failed, 1676 passed, 5 skipped, 94 subtests passed in 295.26s

FAILED scripts/test_template_schema.py::test_committed_maps_still_validate_unchanged
```

The gmap-014 test, the two library-upgrade tests and the module-lookup test now
pass. The remaining failure is the committed-map decision in section 5.1; it
was not changed because validator behavior needs operator approval.

### Postcheck

`python godot_walk/scripts/library_upgrade.py postcheck` before and after:

| | Before | After |
|---|---|---|
| Exit code | 1 | 1 |
| Failures | 12 | 12 |
| Failure classes | 12 `integration_proposal` | 12 `integration_proposal` |
| `current` | 47 | 47 |
| `for_older_index` | 136 | 136 |
| `frozen` | 72 | 72 |
| `pinned` | 0 | 0 |
| `superseded` | 38 | 38 |
| `unbound` | 71 | 71 |
| Seal problems | 0 | 0 |

The 12 paths and hashes are identical before and after; this change is
test-only, so postcheck is unchanged by design. Section 5.2 is the proposed
fix.

### Lint

`python -m ruff check` on the three changed test files: `All checks passed!`

### Targeted run

```
python -m pytest \
  scripts/test_generative_map.py::test_gmap_014_large_cells_cover_every_socket_variant_footprint \
  scripts/test_library_upgrade.py::test_map_generation_refuses_a_rebound_seed \
  scripts/test_library_upgrade.py::test_map_generation_with_a_new_seed_binds_the_current_index \
  scripts/test_module_metadata_lookup.py -q
10 passed in 3.66s
```

## 7. Files touched

- `godot_walk/scripts/test_generative_map.py`
- `godot_walk/scripts/test_library_upgrade.py`
- `godot_walk/scripts/test_module_metadata_lookup.py`
- `godot_walk/evidence/2026-11-25-issue-307/REPORT.md`

No production code, committed map, shape room, catalog, snapshot, index, pin
register, frozen file, metadata record or integration proposal was edited.
