# Issue #317: version-aware metadata validation and the chevron socket variants

Date: 2026-11-27
Worker: chainlink task 317, attempt 1
Operator direction (2026-11-27): resolve metadata drafts by the requested index
and provenance; retain genuine-mismatch validation; test old and current
indices plus missing and ambiguous cases; classify both chevron variants with
documented rationale; preserve tested pairs and eligibility; never infer audio
or jump approval; honour frozen records; coordinate with the completed #318
chain; commit without pushing.

## 0. Result

| Item | Before | After |
|---|---|---|
| `module_poetics.py validate` on catalog `0.14.0` | exit 1, 42 stale-binding errors | **exit 0, 0 errors, 22 drafts** |
| `module_poetics.py validate` on catalog `0.12.0` | exit 1 (fixed names bound elsewhere) | **exit 0, 0 errors, 21 drafts** |
| `module_poetics.py validate` on catalog `0.11.0` | exit 1 (fixed names bound elsewhere) | **exit 0, 0 errors, 21 drafts** |
| `video_2671…_chevron_corridor_v2…` accepted poetics | none | accepted, bound to `0.14.0` |
| `video_61b9…_chevron_cross_corridor_v2…` accepted poetics | none | accepted, bound to `0.14.0` |
| Tested sockets on either variant | none | **none (unchanged)**; `north`/`south` stay untested |
| Layout eligibility on either variant | false | **false** (`derived` and `catalog`) |
| `library_upgrade.py postcheck` | exit 0, 0 failures (#318) | exit 0, 0 failures, 2381 seals |
| Full script suite | 1720 passed (#318) | **1731 passed, 5 skipped, 94 subtests** |

No frozen artifact, old draft, old accepted record, map or prior ledger line was
edited. The only ledger changes are two append-only `module_metadata_accepted`
events.

## 1. Why `validate` failed

`validate_drafts()` called `draft_path(entry)`, the fixed first-draft name
(`module_poetics_v1.json` / `<module_id>-v1.json`). After a catalog refresh the
applicable record is the versioned draft
(`module_poetics_v1.<catalog_version>.json` /
`<module_id>-v1.<catalog_version>.json`), so every refreshed module was checked
against its stale predecessor. On the `0.14.0` index that produced 42
`library_index … does not match` and `catalog_snapshot_sha256 … does not match`
errors even though every refresh and acceptance was correct.

## 2. The fix

`module_poetics.resolve_draft_path()` now applies the same newest-only rule as
the accept path:

1. The versioned name for the requested index's `catalog_version` decides when
   it exists.
2. The fixed first-draft name is read only when that versioned file is absent.
3. The existing binding checks still compare `library_index.path`,
   `library_index.sha256` and `catalog_snapshot_sha256` with the requested
   index, so a fixed draft bound to another index fails rather than passing.
4. A symlink at either name is refused.
5. Two indexed modules that resolve to one draft path are reported as an
   ambiguous draft.

The resolver is read-only and does not consult or rewrite a ledger. The record's
own `library_index` binding is the provenance, which is why the same code works
for source rooms and authored kit modules.

### 2.1 Index results after the fix

| Index | Drafts | Result | Why |
|---|---|---|---|
| `0.5.0` | 11 | valid | first fixed drafts are bound to it |
| `0.11.0` | 21 | valid | versioned `0.11.0` drafts are bound to it |
| `0.12.0` | 21 | valid | versioned `0.12.0` drafts are bound to it |
| `0.14.0` | 22 | valid | versioned `0.14.0` drafts plus the wooden-hall fixed draft, all bound to `0.14.0` |
| `0.6.0`–`0.10.0`, `0.13.0` | 17–22 | fail | these snapshots never had drafts bound to them; every candidate is a genuine mismatch |

The `0.13.0` index was an intermediate #313 bump that #316 intentionally skipped
when it refreshed from `0.12.0` directly to `0.14.0`. There is no `0.13.0`
draft to resolve, so `validate` honestly reports the binding mismatch. This is
recorded as a remaining gap, not hidden by a fallback.

### 2.2 Regression tests

Added to `godot_walk/scripts/test_module_poetics.py`:

| Test | Proves |
|---|---|
| `test_validate_resolves_old_and_current_version_bindings` | an old fixed draft and a current versioned draft each validate against their own index |
| `test_validate_prefers_the_versioned_draft_for_the_current_index` | a corrupted fixed draft does not affect the current index when the versioned draft exists, and still fails the old index |
| `test_validate_reports_a_current_index_with_only_a_stale_fixed_draft` | a missing versioned draft is a genuine mismatch, not a silent fallback |
| `test_validate_reports_two_modules_that_resolve_to_one_draft` | ambiguous draft paths are named |
| `test_validate_refuses_a_symlinked_draft` | a symlinked draft is refused |
| `test_validate_keeps_old_draft_bytes_frozen` | validating old and current indices changes no draft bytes |
| `test_validate_current_index_still_fails_a_stale_versioned_draft` | a versioned draft bound to another index still fails |
| `test_committed_drafts_validate_for_their_index[0.11.0/0.12.0/0.14.0]` | the real older and current indices resolve |

`test_module_metadata_lookup.py` also gains
`test_chevron_socket_variants_are_accepted_but_stay_untested_and_ineligible`,
which asserts the accepted records keep empty `tested_sockets`, the two
untested sockets and both eligibility flags false.

`docs/LIBRARY_INDEX_UPGRADE_PROCESS.md` section 5.2 now states the resolution
rule.

## 3. Classification of the two chevron variants

Operator direction 2026-11-27 authorises automated evidence-based classification
and metadata acceptance (#169). Both variants are the #278/#279 two-socket
THROUGH variants of an already accepted base room:

| Variant | Base accepted room | Built by |
|---|---|---|
| `video_2671b32f256a4ee7_chevron_corridor_v2_north_south_socket_v1` | `video_2671b32f256a4ee7_chevron_corridor_v1` (#176) | #278 |
| `video_61b91dbeb9026dc7_chevron_cross_corridor_v2_north_south_socket_v1` | `video_61b91dbeb9026dc7_chevron_cross_corridor_v1` (#177) | #279 |

Evidence for the classification:

- The variant `room.gd` extends the accepted base room's script and the variant
  reuses the base room's chevron-wall, carpet-floor and ceiling-grid textures by
  reference; the geometry is the same 16 x 20 m box with 4.2 m ceiling.
- The variant drafts list the base room's `room.gd`, `room.tscn` and three
  textures in `layers.surface.visual_assets`.
- The admission decision for each variant records scope `sockets_declared`,
  `layout_eligible: false` and `tested_connector_pairs: []`.
- The variant tests and captures in #278/#279 were not re-interpreted for
  audio, jumping or appearance; those remain unreviewed.

The classification therefore carries the operator-accepted poetics of the base
room unchanged. No value was invented and no untested connector was promoted.

| Field | `chevron_corridor_v2` (from #176) | `chevron_cross_corridor_v2` (from #177) |
|---|---|---|
| `form_role` | `ground` | `figure` |
| `rarity_tier` | 1 | 2 |
| `apollonian` | 0.85 | 0.8 |
| `dionysian` | 0.2 | 0.25 |
| `style_tags` | `backrooms_corridor`, `carpet`, `chevron_wall` | same |
| `surface_salience` | Same chevron language different corridor geometry | A four-way crossing in chevron wallpaper |
| `unique_details` | chevron wallpaper, square pillar, ceiling lights over yellow carpet (frame 0007) | same detail, own source frame |

### 3.1 Sanctioned acceptance

Both records were written by the existing operator stage, not by hand:

```
python3 godot_walk/scripts/source_ingestion_runner.py accept-module-metadata \
  video-2671b32f256a4ee7 --room-id chevron-corridor-v2-north-south-socket ... \
  --reason "Evidence-based carry-forward: the #278 two-socket through variant
  inherits the operator-accepted #176 geometry, textures, partitions and
  script; only two declared north/south sockets differ and both remain
  untested. Poetics values are copied unchanged ..."
```

The same command ran for `video-61b91dbeb9026dc7` / #279. The stage appended:

| Source | Sequence | Accepted record | SHA-256 | Supersedes |
|---|---|---|---|---|
| `video-2671b32f256a4ee7` | 28 | `…/chevron-corridor-v2-north-south-socket/module_poetics_v2.0.14.0.json` | `b83d4b89…f1ad12` | `module_poetics_v1.0.14.0.json` |
| `video-61b91dbeb9026dc7` | 26 | `…/chevron-cross-corridor-v2-north-south-socket/module_poetics_v2.0.14.0.json` | `c31c350e…bb1b0d` | `module_poetics_v1.0.14.0.json` |

Both records are `operator_accepted`, bound to the `0.14.0` index and snapshot,
and cite the versioned `0.14.0` draft with its SHA-256. Neither has
`supersedes_accepted` because neither variant had ever been accepted before.

## 4. Eligibility and tested constraints

| Variant | `tested_sockets` | `untested_sockets` | `layout_eligible_derived` | `catalog_layout_eligible` |
|---|---|---|---|---|
| `video_2671…_chevron_corridor_v2…` | `[]` | `["north", "south"]` | false | false |
| `video_61b9…_chevron_cross_corridor_v2…` | `[]` | `["north", "south"]` | false | false |

No pair names either variant in the `0.14.0` index, so no socket is recorded as
tested. The #278/#279 admission decisions said the same. Both modules stay
unusable for generated layouts until an operator-approved pair test exists.

Audio and jumping were not reviewed for either variant and are not implied by
this metadata acceptance.

## 5. Checks

| Check | Result | Receipt |
|---|---|---|
| `module_poetics.py validate` 0.14.0 / 0.12.0 / 0.11.0 | exit 0, valid | `checks/validate_0.*.json` |
| `verify_issue317.py` | valid, 0 problems | `checks/verify.json` |
| `library_upgrade.py postcheck` | exit 0, 0 failures, 2381 seals, 0 seal problems | `checks/library_upgrade_postcheck.json` |
| `module_metadata.py --check` | exit 0 | `checks/module_metadata_check.txt` |
| `module_chain_versions.py check` | `{"valid": true, "errors": []}` | `checks/module_chain_check.txt` |
| `module_profile_t6.py check` | `{"valid": true}` | `checks/module_profile_t6_check.txt` |
| `module_surface_palette.py check` | 13 modules, exit 0 | `checks/module_surface_palette_check.txt` |
| `backfill_module_profiles.py check` | `{"valid": true}` | `checks/backfill_profiles_check.txt` |
| `module_acoustics.py check-v6` | `{"valid": true}` | `checks/module_acoustics_check.txt` |
| `template_validate.py` | valid, 74 maps, 0 errors | `checks/template_validate.txt` |
| `register_video_sources.py validate` | valid, 13 sources | `checks/register_validate.txt` |
| `pytest -q test_module_poetics.py test_module_metadata_lookup.py test_library_upgrade.py test_module_integration_stages.py test_library_index.py test_module_metadata.py` | **177 passed** | `checks/pytest_targeted.txt` |
| `pytest -q godot_walk/scripts` | **1731 passed, 5 skipped, 94 subtests** | `checks/pytest_full.txt` |
| `ruff check` on the new verifier and the changed test file | clean | `checks/ruff_changed_clean.txt` |
| `ruff check` on `module_poetics.py` | only the pre-existing I001/RUF100 baseline (6 findings) | `checks/ruff_module_poetics_baseline.txt` |

Postcheck groups: `current 48`, `for_older_index 159`, `frozen 84`, `pinned 0`,
`superseded 118`, `unbound 75`. Compared with #318: `current` +2 (the two new
accepted records), `frozen` +1 (the #317 evidence layout), `superseded` and
`for_older_index` unchanged. No pin was needed.

## 6. Coordination with #318

`module_chain_versions.py check`, `module_metadata.py --check`, T6, surface,
acoustics and the wooden-hall map all still pass. The `0.14.0` chain-3 set is
unchanged at 13 admitted modules; the two newly accepted chevron variants are
not in that admitted set and no current map uses them. Their layout eligibility
is false, so including them would not add a usable cell.

## 7. Remaining gaps and limits

1. Indices `0.6.0`–`0.10.0` and `0.13.0` have no drafts bound to them. They were
   superseded before a versioned refresh; `validate` reports the genuine
   mismatch instead of inventing a record.
2. Both chevron variants remain untested for every connector and ineligible for
   layout. Their `north`/`south` sockets are declared but untested.
3. Neither variant has a chain-3 profile, T6 overlay, surface descriptor,
   acoustic record or strict metadata bundle. They are outside the #311/#318
   admitted chain set; only poetics were in scope here.
4. No audio listening, jump test, metric scale calibration or visual
   re-acceptance was performed. `registration_accepted=false` and
   `scale_calibrated=false` are unchanged.
5. The #316 evidence verifier asserts that every accepted record carries
   `0.12.0` provenance. That was true for the #316 carry-forward and is now
   intentionally false for these two new classifications; the #316 evidence is
   left untouched. `verify_issue317.py` is the #317 check.
6. No push. The issue stays open for review.

## 8. Files changed

Modified:

- `godot_walk/scripts/module_poetics.py` — version-aware resolver and
  ambiguity/symlink checks.
- `godot_walk/scripts/test_module_poetics.py` — 10 regression tests.
- `godot_walk/scripts/test_module_metadata_lookup.py` — one eligibility guard
  test for the two classified variants.
- `docs/LIBRARY_INDEX_UPGRADE_PROCESS.md` — section 5.2 resolution rule.
- `godot_walk/source_library/sources/video-2671b32f256a4ee7/events.jsonl` — one
  append-only `module_metadata_accepted` event (sequence 28).
- `godot_walk/source_library/sources/video-61b91dbeb9026dc7/events.jsonl` — one
  append-only `module_metadata_accepted` event (sequence 26).

New:

- `godot_walk/source_library/sources/video-2671b32f256a4ee7/rooms/chevron-corridor-v2-north-south-socket/module_poetics_v2.0.14.0.json`
- `godot_walk/source_library/sources/video-61b91dbeb9026dc7/rooms/chevron-cross-corridor-v2-north-south-socket/module_poetics_v2.0.14.0.json`
- `godot_walk/evidence/2026-11-27-issue-317/` (this report, verifier and
  check receipts).

No old draft, accepted record, map, snapshot, index, pin file or prior evidence
file was edited.
