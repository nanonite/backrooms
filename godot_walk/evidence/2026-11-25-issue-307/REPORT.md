# Issue 307 — fix main after #304 without reverting the newest-only lookup

Date: 2026-11-25
Issue: #307 (child of #304; blocked by #306 and #309)
Status: **implemented.** Sections 1-4 and 6 describe attempt 1, the
test/fixture fixes. The operator approved both proposals in section 5 (comment
717, 2026-11-25). Section 8 records the implementation of those decisions and
the final verification; it supersedes the "not implemented" wording in the
section 5 headings and the attempt-1 status that this paragraph replaces.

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

## 5. Operator decision requested (approved; implemented in section 8)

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

## 8. Implementation of the approved decisions

Operator approval: issue comment 717 (2026-11-25) approved both proposals —
section 5.1 (committed maps validate against the records they pin; generation
stays newest-only) and section 5.2 Option A (an integration proposal citing a
present, unchanged older index is `for_older_index`). This section is the
implementation and final verification. Sections 1-4 and 6 describe attempt 1
and are unchanged history.

### 8.1 Committed maps validate against the records they pin (5.1)

`godot_walk/scripts/gmap_library.py`

- `load_module()` now delegates to a new `_module_from_resolved(entry,
  resolved, root)` so a module can be built from a resolved record instead of
  always calling `resolve_accepted_metadata()`.
- New `_pinned_record(entry, pinned, catalog_version, root)` returns the record
  the map pinned for one module, or an `AcceptedMetadata` that is not found
  (with the reason) when the module is unpinned or the pinned file is missing.
- New `load_pinned_library(document, root)` verifies the index named by
  `document["library_index"]["path"]` with `load_verified_index()`, builds
  `{module_id: {path, sha256}}` from
  `document["library_index"]["metadata_records"]`, and builds every module from
  that pinned record. A module the map did not pin is not layout-usable.
- `load_library()` is untouched and remains the newest-only lookup of #304.

`godot_walk/scripts/gmap_validate.py`

- `_load_library_for_validation()` calls `load_pinned_library(document, root)`
  instead of `load_library(path, root)`. `rule_errors()` already passes that
  `Library` to `module_errors()`, so `check_cell()` compares each cell's
  `metadata_record` with the map's own pinned record.

No generation path changed. `generative_map.generate()`, `gmap_build`,
`gmap_palette`, `module_acoustics` and `module_acoustics_v2` still import and
call `load_library()`; `resolve_accepted_metadata()` still has no fallback to an
older catalog version and no fallback to the v1 draft. The no-downgrade rule of
#294 is unchanged.

Stale detection is strict, not relaxed:

- a cell record that differs from the pinned one → `stale_metadata_record`
  (`check_cell`);
- a pinned record whose recorded `sha256` no longer matches the file, or whose
  file is altered → `stale_metadata_record` (`check_records`);
- a cell whose module has no pin → `stale_metadata_record` and
  `module_not_layout_usable`;
- an altered library index → `stale_index_hash` (`check_hashes`).

### 8.2 Integration proposals citing a present unchanged older index (5.2 A)

`godot_walk/scripts/library_upgrade_inventory.py`

- `IMMUTABLE_HISTORY_CLASSES = (INTEGRATION_PROPOSAL,)`.
- `_index_paths_by_sha(root)` maps every index hash on disk to its relative
  path; `collect_artifacts()` sets `index_path` on flat-bound artifacts when
  their `library_index_sha256` matches an index that is present.

`godot_walk/scripts/library_upgrade.py`

- `_proposal_map_problem()` requires the named `map_id` map to exist and to be
  bound to the same library index and catalog snapshot the proposal cites.
- `_proposal_state()` returns `current` when the proposal cites the current
  index and its map is intact; `for_older_index` when the cited index is not
  current, is present, and still hashes to `library_index_sha256`; a failure
  reason otherwise.
- `postcheck()` routes `IMMUTABLE_HISTORY_CLASSES` through `_proposal_state()`
  before the pin register. `_pin_or_fail()` keeps the old pin-or-fail behaviour
  for every other class.

An unknown, missing or altered cited index still fails. A missing map, or a map
bound to another index or snapshot, still fails even when the proposal cites the
current index. Nothing is edited, pinned or deleted.

### 8.3 Tests added

`godot_walk/scripts/test_gmap_modules.py` (5.1):

- `test_committed_map_validates_against_the_record_it_pins` — gmap-2027 pins a
  record that differs from the live newest record and validates clean.
- `test_validator_rejects_a_cell_record_that_is_not_the_pinned_one` — the live
  newest record is correctly hashed but not the pinned one, and fails.
- `test_validator_rejects_a_pinned_record_whose_hash_was_altered` — a map
  pinning a record whose hash was altered still fails with
  `stale_metadata_record`.
- `test_validator_rejects_a_cell_whose_module_is_not_pinned`.
- `test_new_maps_are_still_built_from_the_newest_accepted_records` — a newly
  generated `gmap-0.14.0` document pins exactly the live newest lookup result.

`godot_walk/scripts/test_library_upgrade.py` (5.2 A):

- `test_postcheck_reports_an_old_integration_proposal_as_for_older_index` —
  exit 0 and the proposal in `for_older_index` after bump → refresh → accept.
- `test_postcheck_fails_a_proposal_bound_to_an_unknown_index`.
- `test_postcheck_fails_a_proposal_when_the_old_index_changed`.
- `test_postcheck_still_fails_a_current_index_proposal_with_a_bad_map`.

`test_template_schema.py::test_committed_maps_still_validate_unchanged` now
passes with no map edit.

### 8.4 Verification

Failing tests, full suite (`cd godot_walk && python -m pytest scripts -q`):

| | Before (HEAD `ec6db02` plus attempt-1 test fixes) | After |
|---|---|---|
| Result | 1 failed: `test_template_schema.py::test_committed_maps_still_validate_unchanged` | 1686 passed, 5 skipped, 94 subtests passed in 300.15s |
| Failing tests | 1 | 0 |

Targeted run:

```
python -m pytest \
  scripts/test_gmap_modules.py \
  scripts/test_library_upgrade.py \
  scripts/test_template_schema.py -q
396 passed in 18.07s
```

Postcheck (`python godot_walk/scripts/library_upgrade.py postcheck`):

| | Before | After |
|---|---|---|
| Exit code | 1 | 0 |
| Failures | 12 | 0 |
| Failure classes | 12 `integration_proposal` | none |
| `current` | 47 | 47 |
| `for_older_index` | 136 | 148 |
| `frozen` | 72 | 72 |
| `pinned` | 0 | 0 |
| `superseded` | 38 | 38 |
| `unbound` | 71 | 71 |
| Seal problems | 0 | 0 |

The "before" numbers were measured by running the same command against HEAD
`ec6db02` sources in a scratch copy of the workspace inputs; they match the
attempt-1 measurement in section 6. The 12 proposals move to
`for_older_index`; no other group changes.

Validate output (`python3 godot_walk/scripts/template_validate.py`):

```
{"valid": true, "source_manifests": 46, "module_profiles": 22,
 "generative_maps": 70, "errors": []}
```

Lint (`python -m ruff check` on the six changed Python files): 6 findings
before and 6 after, the same six (`RUF100` noqa notes in `gmap_library.py` and
`I001`/`RUF015` in `test_gmap_modules.py`), so 0 new findings.

Docs: `docs/LIBRARY_INDEX_UPGRADE_PROCESS.md` now documents both rules in
section 7.1 (committed-map validation against pinned records, generation
newest-only) and section 9.4 (immutable integration proposals, Option A), and
the section 9.1/9.2 wording now says "for an older index" rather than only
"map".

### 8.5 Live paths that still reference an old library version (#295, list only)

The live (non-test) code paths that still name the retired `0.5.0` index
instead of deriving the current one are `module_poetics.py:44`
(`DEFAULT_INDEX`, the default for its `validate`, `kit` and `refresh`
subcommands), `template_batch_ingest.py:50` (`LIBRARY_INDEX_PATH`, used to
validate and replay the issue-195 batch), `module_acoustics.py:28` (`INDEX`,
used by its own `main()`), `module_acoustics_v2.py:12,50` (which imports that
`INDEX` and loads the library from it) and `backfill_module_profiles.py:42`
(`INDEX`); separately, `gmap_module_rules.module_errors()` (line 333),
`gmap_palette.py:277` and the legacy map-validation path load the index a map
cites with the newest-only lookup, which for pre-0.8 maps is `0.5.0` by design
because a map is bound to its own index. None of these is fixed here, as
directed; they are listed for #295.

### 8.6 Files touched in this attempt

- `godot_walk/scripts/gmap_library.py`
- `godot_walk/scripts/gmap_validate.py`
- `godot_walk/scripts/library_upgrade.py`
- `godot_walk/scripts/library_upgrade_inventory.py`
- `godot_walk/scripts/test_gmap_modules.py`
- `godot_walk/scripts/test_library_upgrade.py`
- `docs/LIBRARY_INDEX_UPGRADE_PROCESS.md`
- `godot_walk/evidence/2026-11-25-issue-307/REPORT.md`

No committed map, shape room, `catalog.json`, catalog snapshot, library index,
`library_index_pins.json`, frozen file, metadata record or integration proposal
was edited. `accept-kit`, `accept-module-metadata` and `decide-integration` were
not run.
