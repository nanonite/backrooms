# Issue #295 phase 6c: the bump pending list

Date: 2026-12-02
Issue: #332 (phase 6c of #295)
Catalog: `godot_walk/room_catalog/catalog.json` = `0.15.0` (unchanged)
Table: `godot_walk/room_catalog/version_table.json` at `table_version 1`
(unchanged)

No operator-only command ran. This run did not run `bump --apply`,
`bump --refresh`, `bump --complete`, `accept-module-metadata`, `accept-kit` or
`decide-integration` on the live repository. It did not edit `catalog.json`, a
snapshot, a library index, a table, a receipt or any live artifact. The only
live command was the read-only `--plan`, which writes no repository file.

## 1. The defect

The dry run of

```
python3 godot_walk/scripts/version_table.py bump \
  --entry live_catalog --version 0.16.0 --issue 295 \
  --reason "..." --operator-comment 755 \
  --candidate <catalog with only catalog_version changed> --plan
```

built its `pending[]` list from every artifact in the preflight
`will_become_stale` *and* `already_stale` groups. That list is not the bump's
work list:

1. It named 74 `committed_map` and 74 `map_fill` rows as work. Plan sections
   7.4 and 9.4, and issues #307/#310, say a bump never edits a map, a fill or a
   drawing. A committed map pins its own index and stays `for_older_index`.
2. It named 69 `source_accepted_metadata` and 77 `source_derived_draft` rows.
   Those are every historical version of the sixteen admitted source rooms
   (five drafts and up to five accepted records each), not the one current
   record per admitted module. The same inflation hit the kit classes
   (30 accepted, 30 drafts instead of 6 and 6).
3. It named 15 `integration_proposal` rows as refresh work without applying the
   `for_older_index` rule of issue #307.

## 2. The fix

`version_table_bump._pending_from_preflight` now derives the work list from the
current view of the admitted modules:

- **Admitted module list.** `current_index()` reads the library index that
  matches `catalog.json`. Its `modules[]` entries split into sixteen source
  rooms (`room_dir`) and six authored kit modules (`module_id`).
- **Current accepted-metadata inventory.** Only the preflight
  `will_become_stale` group is considered. Those are the artifacts bound to the
  live index hash; `already_stale` is history (an older index) and is not work.
- **One record per module per class.** Each artifact is keyed by
  `(class, source room | kit module)`. If a module ever had two records bound to
  the same index, the newest file version wins. A module outside the admitted
  list is dropped.
- **Maps, fills, drawings and proposals are never work.** They are counted in a
  new `informational` block:
  - `for_older_index.committed_maps`, `.map_fills`: counts of the rows the bump
    leaves alone.
  - `never_edited.map_drawings`: drawings record no hash and are not touched.
  - `for_older_index.proposals`: integration proposals that satisfy the
    `for_older_index` rule (the cited index is present and unchanged and the
    named map is bound to the same index and snapshot). They need no decision.
  - `needs_attention.proposals`: any proposal that fails that rule. Empty on
    the live repository.

`version_table_refresh._pending_work` now filters a receipt to the four
metadata classes, so even a receipt written by an older planner can never make
a refresh touch a map, fill or proposal. `_reconcile_pending` removes every
path the postcheck reports as current, pinned, frozen, superseded or
`for_older_index`; chain outputs are recorded under `refresh.written` instead of
being re-added as unfinished bump work.

`version_table_accept_script.generate_accept_script` still writes one accept
command per admitted module and no executable `decide-integration`. Because all
fifteen proposals are `for_older_index`, it now writes a header note for them
and no `DECISION NEEDED` marker. A proposal that failed the rule would get a
`DECISION NEEDED` comment.

## 3. Before and after on the live repository (read-only)

Command (identical both times; the candidate is a scratch copy of
`catalog.json` with only `catalog_version` changed to `0.16.0`):

```
python3 godot_walk/scripts/version_table.py bump \
  --entry live_catalog --version 0.16.0 --issue 295 \
  --reason "phase 6c plan check" --operator-comment 755 \
  --candidate "$SCRATCH/candidate.json" --plan
```

| Measure | Before | After |
|---|---:|---:|
| `pending[]` entries (including the table) | 370 | 45 |
| `pending_work[]` entries | 369 | 44 |
| `source_derived_draft` (worker) | 77 | 16 |
| `source_accepted_metadata` (operator) | 69 | 16 |
| `kit_derived_draft` (worker) | 30 | 6 |
| `kit_accepted_metadata` (operator) | 30 | 6 |
| `committed_map` | 74 | 0 |
| `map_fill` | 74 | 0 |
| `integration_proposal` | 15 | 0 |
| stage `refresh` | 163 | 0 |
| stage `worker` | 107 | 22 |
| stage `operator` | 99 | 22 |
| `informational.for_older_index.committed_maps` | absent | 74 |
| `informational.for_older_index.map_fills` | absent | 74 |
| `informational.for_older_index.proposals` | absent | 15 |
| `informational.never_edited.map_drawings` | absent | 74 |
| `informational.needs_attention.proposals` | absent | 0 |

`git status --short` was checked after each plan run and showed only the
intended script/test/evidence edits, never a catalog, snapshot, index, table or
receipt change.

### How each after count is derived

| Count | Derivation |
|---|---|
| 16 source rooms | `library_index/godot_psx_room_kit-0.15.0.json` `modules[]` with a `room_dir`. |
| 6 kit modules | the same index's `modules[]` without a `room_dir`. |
| 16 source drafts + 16 source accepts | one `will_become_stale` artifact per class per admitted source room, bound to the live index hash. |
| 6 kit drafts + 6 kit accepts | one `will_become_stale` artifact per class per admitted kit module. |
| 44 total work items | `2 × (16 + 6)`: a draft and an accepted record for every admitted module. |
| 74 + 74 maps/fills | every `committed_map` and `map_fill` in the preflight stale inventory; no bump action. |
| 15 `for_older_index` proposals | every proposal cites a present, unchanged older index and names a map bound to that index and snapshot. |
| 74 drawings | `map_drawing` rows in the preflight `unbound` group; a drawing records no hash and is never edited. |

## 4. Tests

Added or strengthened in `godot_walk/scripts/test_version_table_bump.py` and
`godot_walk/scripts/test_version_table_refresh.py`, all on throw-away copies:

| Test | Proves |
|---|---|
| `test_pending_never_lists_a_map_a_fill_or_a_drawing` | no map, fill or drawing class appears in `pending_work`; the informational counts equal the files on disk; all 15 proposals are history. |
| `test_pending_holds_only_current_admitted_modules` | exactly one draft and one accepted record per admitted module (16 + 6), 44 work items, every listed record bound to the live index hash. |
| `test_the_source_pending_set_is_the_rooms_with_current_accepted_metadata` | the source accepted count equals the rooms whose accepted record cites the live index. |
| `test_accept_script_lists_every_module_and_nothing_else` | 16 `accept-module-metadata` and 6 `accept-kit` commands for exactly those admitted modules, 0 decision comments for the 15 `for_older_index` proposals, the header note, no executable `decide-integration`. |
| `test_the_bump_pending_set_excludes_maps_and_fills` | the applied receipt keeps map/fill/drawing classes out of `pending_work` and records their informational counts. |

## 5. Checks run

- `python3 -m pytest -q godot_walk/scripts` - 1866 passed, 5 skipped, 94
  subtests passed.
- `python3 godot_walk/scripts/version_table.py check` - exit 0, no failures.
- `python3 godot_walk/scripts/module_chain_versions.py check` - `{"valid":
  true, "errors": []}`.
- `python3 godot_walk/scripts/library_upgrade.py postcheck` - exit 0, no
  failures, `version_table` block exit 0.
- `python3 -m ruff check` on the three changed scripts and two test files -
  only the three pre-existing findings in `version_table_bump.py`
  (`DTZ011` at the `_today` helper, `I001` in an untouched import inside
  `_schema_files`, `F841` in `apply_bump`); this change adds none.

## 6. Limits

- The plan is still a dry run. The first live bump remains an operator-approved
  `--apply`, followed by the two worker passes and the accept script.
- The chain rebuild is deferred until the new catalog has accepted metadata, as
  in phase 6b; this change does not alter that sequence.
- The pending set assumes every admitted module carries a current draft and
  accepted record. A newly admitted module without accepted metadata is not
  invented into the work list; its missing record shows in the postcheck.
