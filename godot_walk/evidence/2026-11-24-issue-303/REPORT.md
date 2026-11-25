# Issue 303 — edge-3 adapter for chevron-corridor v2: can #285 proceed without it?

Date: 2026-11-24
Issue: #303 (from #302; feeds #285)
Status: **STEP 1 REPORT ONLY — no adapter built, no map generated, no catalog
or metadata edited.** The direct answer is in section 1. The adapter
requirements and the file-level effort estimate are in sections 6 and 7.

## 1. Direct answer

**The `edge-3` adapter is not a hard prerequisite for #285. #285 still cannot
proceed today, for reasons independent of `edge-3`.**

| Question | Answer |
|---|---|
| Can a generated map place the room through its tested `north` socket, without `edge-3`? | **Yes, in principle.** `gmap_modules` attaches leaves through the first tested socket; no cell in `gmap-2060` qualifies, but a new 20 x 16 m cell with a north-edge port does. |
| Can #285 proceed today? | **No.** The generator cannot see the accepted metadata, only one new room has a tested socket, and the operator `layout_eligible` flip is missing. |
| Would building the adapter unlock #285? | **No.** The generator never reads proposals or port slots. |
| What would the adapter unlock? | The `c02` proposal becomes a **socket** fit instead of an adapter fit — only if the new west socket is also a tested pair. |

The edge-3 adapter is needed to honour the single `propose` record that
`propose-integrations` wrote for cell `c02` of `gmap-2060-gmap-0.14.0`. It is
**not** on the path that #285 uses. The generative map generator never reads an
integration proposal and never reads a port slot:

- `gmap_modules.usable_modules()` keeps only modules with `layout_usable`, a
  form role, a rarity tier and at least one **tested** socket
  (`godot_walk/scripts/gmap_modules.py:68-79`).
- `gmap_modules.tested_socket()` returns the module's first tested socket, and
  `attach_modules()` / `try_module()` attach the room as a leaf cell **through
  that one tested socket only** (`gmap_modules.py:63-65, 239-292`).
- `gmap_modules.add_module_cell()` records every such joint as
  `proposed_untested` (`gmap_modules.py:235`). The tested pair is not reproduced.
- No `gmap_*.py` or `generative_map.py` file imports `integration_fit`,
  `integration_records` or an `integration_proposals/` path. The runner stages,
  the artifact-citation check and the library-upgrade inventory read
  proposals; the generator does not.

So the generator can place the room only through its **tested north socket**
(`north`, pair `chevron_v2_north__large_room_hall_end_v1`), not through the
`edge-3` slot. The adapter would change what `integration_fit` sees for the
`c02` proposal; it would not change what the generator does for #285.

Today #285 is blocked for reasons that have nothing to do with `edge-3`:

1. **The generator cannot see the accepted metadata at all.** The accepted
   record is `module_poetics_v2.0.11.0.json`, but `gmap_library` resolves the
   fixed name `module_poetics_v2.json` and otherwise falls back to
   `module_poetics_v1.json` (`gmap_library.py:16, 71-86`). It therefore reads the
   old v1 draft, which has no tested sockets and
   `layout_eligible_derived: false`, and sets `layout_usable = False`
   (`gmap_library.py:89-121`). The same is true for the other accepted #265
   variant, #277.
2. **Only one of the new rooms has a tested socket.** The catalog-0.11.0 index
   has tested sockets on exactly two modules:
   `godot_source_textured_large_room_v1` (`hall_end`) and
   `video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1`
   (`north`). The #277, #278 and #279 variants have no tested socket (#278 and
   #279 also have no accepted metadata). #285 needs **at least two new rooms**,
   and the generator refuses every module without a tested socket.
3. **The operator's `layout_eligible` prerequisite is missing.** `catalog.json`
   still has `"layout_eligible": false` for the #275 variant. #285 says that if
   a prerequisite is missing, stop and report it; do not flip eligibility.
4. **The tested pair cannot supply the second room.** The only new-room pair
   pairs chevron v2 with `godot_source_textured_large_room_v1`, which is not one
   of #265's new rooms. The generator also cannot place two modules next to each
   other: `try_module()` accepts only empty parent cells (`c.module is None`,
   `gmap_modules.py:244-250`) and `module_options()` rejects a placement whose
   neighbouring cells are not `void` (`gmap_modules.py:181-188`). A generated
   map can therefore never contain the exact tested pair.

**Yes, in principle, once those prerequisites are fixed.** A new
`gmap-0.14.0 --large-cells` map with a 12 x 20 m cell for chevron v2 and a
10 x 24 m cell for #277 can host both rooms as leaves through their tested
sockets, once each room has one; the joints are recorded `proposed_untested`.
The adapter is not needed for that path. A read-only replay of
`gmap_modules.module_options()` on a 20 x 20 m parent cell with one port
produced 14–17 leaf options at every rotation for the chevron footprint, so the
geometry is not the obstacle.

The rest of this report proves those statements from the code and records what
the adapter version would actually require.

## 2. Scope followed

- Read #285, the Chainlink project rules (`.chainlink/rules/global.md`,
  `rigor.md`, `project.md`, `AGENTS.md`), the runner rules
  (`source_ingestion_policy.py`, `module_integration_stages.py`,
  `integration_preconditions.py`) and the generator rules
  (`gmap_modules.py`, `gmap_fill.py`, `gmap_rules.py`,
  `gmap_module_rules.py`, `gmap_library.py`).
- Read `docs/LIBRARY_INDEX_UPGRADE_PROCESS.md`, sections 5–11 and Appendix A–C,
  for the catalog-bump requirements.
- Replayed the fit and fill rules read-only against the committed map and
  metadata. No file was written outside this report.
- Did **not** build the adapter, generate a map, edit the catalog, maps, shape
  rooms or module metadata.
- Did **not** run `decide-integration`, `accept-module-metadata` or
  `refresh-module-metadata`.
- Did **not** flip `layout_eligible`, `registration_accepted` or
  `scale_calibrated`. No model call. No push. The Chainlink issue stays open.

## 3. What #302 recorded, replayed

The accepted proposal is
`…/rooms/chevron-corridor-v2-north-south-socket/integration_proposals/gmap-2060-gmap-0.14.0/f24999b2e463f03c.json`
(SHA-256 `7aaa3ab0…`), cited by ledger event sequence 21 and accepted by
`integration_proposal_decided` sequence 22 (commit `4d37899`).

| Field | Value |
|---|---|
| Map | `gmap-2060-gmap-0.14.0.json`, SHA-256 `b5e1cd84…`, index 0.11.0 (`e03edc67…`), snapshot 0.11.0 (`e4b0d731…`) |
| Cell | `c02`, `ground`, envelope `[[18,-16],[38,-16],[38,0],[18,0]]` (20 x 16 m = 320 m²) |
| Required port | `c02:p0` at `(21, 0)`, normal `(0, 1)`, `level_doorway_2m_v1` |
| Placement | yaw 90, translation `(28, -6)` |
| Fit | `footprint_fits: true`, `ports_covered: false`, score 0.475, slack 80 m² |
| Cover | `c02:p0` by **adapter** slot `edge-3`; 0 sockets used |
| Local port | `(-6, -7)` in the room's own frame |

Read-only replay of `integration_fit.best_fit_for_cell()` over all 16 non-void
cells confirms `c02` is the only record-producing cell:

| Cell | Role | Ports | Footprint fits | Fit |
|---|---|---:|---|---|
| `c02` | ground | 1 | yes | **yes** — yaw 90, `(28,-6)`, adapter `edge-3` |
| `c03` | ground | 4 | yes | no |
| `c04` | ground | 3 | yes | no |
| `c09` | ground | 2 | yes | no |
| `c11` | ground | 1 | yes | no |
| all others | ground/threshold/figure | 1–5 | no | no |

The local coordinate matters for the adapter: at yaw 90 the placement
translation is uniquely `(28, -6)` because the 12 x 20 footprint exactly fills
`c02` in x (`18..38`) and the `edge-3` line must sit on `z = 0`. The port
`(21, 0)` back-rotates to local `(-6, -7)` — 3 m from the `z = -10` end of the
20 m `edge-3` wall, not at its midpoint. A mid-edge opening would not satisfy
this placement.

## 4. The four rule sets that decide the question

### 4.1 `propose-integrations` fit (`integration_fit.py`)

`cover_ports()` (`integration_fit.py:111-131`) tries, for each required port, a
**tested socket first** and then a **port slot**:

- A socket covers a port only when the compatibility type matches, the rotated
  outward normal is the same direction (`NORMAL_DOT_MIN = 0.99`,
  `integration_fit.py:27, 102-103`), and the placed socket is within
  `SOCKET_MATCH_M = 0.5` m (`:25, 134-147`).
- Otherwise a slot covers the port when the port is within
  `SLOT_CONTAIN_M = 0.05` m of the placed slot segment
  (`:26, 150-157`). The cover is labelled `"adapter"` (`:128`).
- A cell produces a fit only when **no** port is uncovered (`:179-181`).
- `propose_record()` sets `fit_result.ports_covered = not adapters`
  (`integration_records.py:147-153, 184`), so any adapter cover is reported as
  `false`.

The module geometry for the #275 room has one tested socket (`north`, position
`(0,-10)`, normal `(0,-1)`, `level_doorway_2m_v1`) and two slots: `edge-1`
(`x = +6`, normal `+x`) and `edge-3` (`x = -6`, normal `-x`)
(`integration_records.module_geometry`, `integration_records.py:47-66`;
metadata `module_poetics_v2.0.11.0.json`).

Why the tested `north` socket cannot replace the adapter in `gmap-2060`:

- `c02`'s only port faces `+z`. The north socket faces `+z` only at yaw 180.
  At yaw 180 the 20 m depth runs along z; to land the socket on `(21,0)` the
  room would span `z = -20..0`, outside `c02`'s `z = -16..0`.
- `c03`, `c04` and `c09` need 2–4 ports each; one tested socket can cover at
  most one. `c11`'s single port is on a 12 m short edge, where the north socket
  cannot land with the 12 x 20 footprint inside the cell.

So, **in this map**, the only fit is the adapter fit. That is a property of
`gmap-2060`, not of the room.

### 4.2 Generator / fill rules (`gmap_fill.py`, `gmap_modules.py`)

The fill stage uses only tested sockets:

- `gmap_fill.alignable()` returns `False` immediately when
  `len(tested) < len(ports)` (`gmap_fill.py:56-58`) and then checks every port
  against every tested socket through `socket_lands()` (`:39-47, 67-77`). A
  port slot is not consulted.
- `gmap_fill.cell_candidates()` lists a module for a cell only when its
  footprint fits **and** `alignable()` is true (`:80-104`).
- The growth stage places leaf cells only through `tested_socket()`
  (`gmap_modules.py:63-65, 82-108, 202-263`). `add_module_cell()` writes
  `module.socket_id` and marks the edge `proposed_untested` (`:216-235`).

Read-only replay with the **current** loader returned no fill candidates for the
room in `gmap-2060`: `usable_modules()` excludes it and `cell_candidates()`
returns nothing. A second replay with a hypothetical tested `north` socket still
returned `ports_alignable: false` for every fitting cell (`c02`, `c03`, `c04`,
`c09`, `c11`). That is the same conclusion as the fit replay: `gmap-2060` has no
tested-socket host for this room.

A **new** map is different. A 20 x 20 m parent cell with one port yielded
14–17 `module_options()` placements at each of the four rotations for the
chevron footprint, all through `north`. The generator can therefore place the
room without any `edge-3` geometry, once the module is visible and eligible.

`gmap_fill.cell_footprint_classes()` (`gmap_library.py:158-173`) already adds
the room's 12 x 20 footprint to the required footprints of a `gmap-0.14.0`
map, precisely so #285 has a cell large enough for it. It does not place the
room; it only reserves a cell that can hold it. The committed `gmap-2027` (from
#293) is such a map: it has 24 x 10, 20 x 16, 20 x 12 and 16 x 20 cells and no
new room placed (`godot_walk/evidence/2026-11-23-issue-293/REPORT.md`).

### 4.3 `layout_eligible` (`gmap_library.py`, `module_poetics.py`)

Two different flags exist and they are not the same gate:

- `catalog_layout_eligible` is the operator's catalog field
  (`library_index.py:101`, from `module.get("layout_eligible")`). It is
  `false` for the #275 variant in `catalog.json` and in the 0.11.0 snapshot.
- `layout_eligible_derived` is written into the metadata record. A fresh draft
  has it `false` (`module_poetics.derive_record`, `module_poetics.py:183-186`);
  `accept-module-metadata` sets it to `bool(draft["ports"]["tested_sockets"])`
  (`module_metadata_accept.py:104-125`).
- The generator reads **only** the accepted record's
  `layout_eligible_derived`: `eligible = bool(draft["eligibility"]
  ["layout_eligible_derived"])`, then `layout_usable = accepted and eligible`
  (`gmap_library.load_module`, `:89-121`). It does **not** read
  `catalog_layout_eligible`.

Consequences:

- The operator's catalog flip is a real #285 prerequisite, but it is not the
  branch that currently excludes the room.
- The branch that excludes it is the **fixed-name metadata lookup**. The
  accepted record is `module_poetics_v2.0.11.0.json`. `gmap_library` looks for
  `module_poetics_v2.json` (`:16, 71-86`) and falls back to
  `module_poetics_v1.json` (`module_poetics.draft_path`, `:58-62`). That v1
  draft has `tested_sockets: []` and `layout_eligible_derived: false`, so
  `layout_usable` is `false`, `form_role` is `None`, and `usable_modules()`
  drops the room. This is confirmed by a direct `load_library()` replay and by
  `gmap-2060`'s `library_index.metadata_records[]`, which pins
  `module_poetics_v1.json` (`47dd4183…`) for this module.
- #277 is in exactly the same position: the loader reads its
  `module_poetics_v1.json`, not its accepted `module_poetics_v2.0.11.0.json`.

Runner side, for completeness: `plan_propose()` requires the current library
index (`current_index()`), a non-stale derived draft (`verified_draft()`), an
admission event (`require_admission()`), and a map that validates against
`generative_map_v2.schema.json` and cites the same index and snapshot
(`module_integration_stages.py:43, 144-163, 185-226`;
`integration_preconditions.py:34-57, 121-161`). `gmap-2060` passes; older maps
do not. This is why #285 cannot reuse an older map after a catalog bump, but it
does not change the generator conclusion above.

A **new** module (new id, new room folder) would get the fixed-name
`module_poetics_v2.json` on its first acceptance (`accepted_target()` returns
`accepted_path()` when the draft is at `draft_path()`,
`module_metadata_refresh.py:171-177`), so it would be visible to `gmap_library`
without a loader change. The existing #275 room is not visible because its
acceptance was a refresh of a previously-derived draft and therefore wrote the
versioned name.

### 4.4 `tested_connector_pairs` (`library_index.py`, `catalog.json`)

The catalog-0.11.0 index has exactly two pairs:

| Pair | From | To | Placement scope |
|---|---|---|---|
| `column_east__pocket_west_v1` | `godot_later_bay_column_bounded_v1:east` | `godot_early_pocket_single_west_v1:west` | `pair` |
| `chevron_v2_north__large_room_hall_end_v1` | `...chevron_corridor_v2_north_south_socket_v1:north` | `godot_source_textured_large_room_v1:hall_end` | `pair` |

Only the second involves a #265 new room, and its partner is an existing room.
The pair's own `scope` text says “This exact socket pair and placement only. It
does not approve arbitrary placements…”, and its `limitations` say traversal is
proven for one straight path only. `library_index.placement_scope()` classifies
it as `pair`, not `exact_pair_only`, because the regex looks for the contiguous
phrase “exact pair” or “exact placement” (`library_index.py:31, 135-139`); the
scope text says “exact socket pair”. `integration_fit` ignores placement scope
entirely. This is a latent overclaim risk for any proposal that uses the
north socket outside the tested placement.

The generator does not claim the pair: `add_module_cell()` records the joint
`proposed_untested` (`gmap_modules.py:235`), and `gmap_module_rules` requires
that status on every module edge (`gmap_module_rules.py:122-173, 227-242`).
The tested pair therefore cannot satisfy #285's “two new rooms” by placing
chevron v2 next to the large room.

## 5. Consequences for #285

### 5.1 The “at least two new rooms” requirement fails today

`gmap_modules.attach_modules()` wants 1–2 distinct usable modules
(`MODULE_BUDGET = {"min": 1, "max": 2}`, `gmap_modules.py:40, 266-292`), and
only usable modules with a tested socket can be chosen. The current usable set
is:

```
godot_early_pocket_single_west_v1            ground, tested west
godot_gopro_industrial_hall_south_socket_v1  figure, tested south
godot_later_bay_column_bounded_v1            ground, tested east
video_ccf9722164a0bdc8_debris_window_rock_north_socket_v1  figure, tested north
```

None of them is a #265 new room. The only new room with a tested socket is the
#275 chevron variant, and it is invisible to the loader. So a generator run
today cannot place even one new room, let alone two.

### 5.2 What #285 would need instead of the adapter

1. **Make the accepted metadata visible to `gmap_library`.** Either teach the
   loader to prefer the newest versioned accepted record (a code change in
   `gmap_library.py` plus `test_gmap_modules.py`), or give the existing room a
   fixed-name accepted record through the operator path. The first is the
   general fix; the second is a one-room workaround.
2. **Get a second new room with a tested socket.** #277 has no tested socket;
   #278/#279 have no accepted metadata. The operator must approve a tested pair
   for one of them (a #282-style pair admission), or the second room must be a
   new variant built with a tested socket (the adapter version is one
   candidate, but it would need its own pair — see 6.7).
3. **Record the operator `layout_eligible` decision** for every room used. The
   code does not read the catalog flag, but #285's stated gate does; do not
   flip it as a worker.
4. **Generate with `gmap-0.14.0 --large-cells` and a new seed** (the map rule
   in `docs/LIBRARY_INDEX_UPGRADE_PROCESS.md` §7.5–7.6 requires a new `map_id`).
   A seed search is likely needed: `attach_modules()` draws `wanted` 1 or 2 and
   then selects weighted by tier, so not every seed places two modules, and not
   every seed that places two chooses two new rooms.

The adapter changes none of 1–4. It only changes the `c02` proposal from an
adapter cover to a socket cover, and only if its west socket is also a tested
pair.

## 6. What the adapter version would need

### 6.1 Module identity — a new module id, not `version: 2`

The catalog has 18 modules, all `version: 1`; there is no version-2 module.
Reusing the existing id with `version: 2` does not work:

- `library_index.build_modules()` groups by `(id, version)`, so both would
  index (`library_index.py:114-121`).
- `library_index.validate_pair_endpoints()` requires every pair endpoint id to
  resolve to **exactly one** indexed module (`:162-189`). The existing pair
  `chevron_v2_north__large_room_hall_end_v1` names
  `video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1`. A
  read-only replay with a duplicated `version: 2` entry raised
  `LibraryIndexError: Pair … resolves to 2 indexed modules`.
- Editing the existing pair endpoint to a version-qualified id is a schema
  change and would edit an existing catalog entry, which #303 forbids.

Therefore the adapter is a **new module id with a new room folder**, version 1,
e.g. `video_102caf53423018b7_chevron_corridor_v3_west_socket_v1`. The accepted
#275 room and every existing catalog entry stay untouched.

### 6.2 Room geometry

The new room must open the `edge-3` (west, `x = -6`) wall at the port's local
coordinate:

| Property | Value |
|---|---|
| Opening centre | local `(-6, -7)` |
| Width along z | 2.0 m, `z ∈ [-8, -6]` |
| Clear height | 2.1 m, floor 0.0 |
| Outward normal | `(-1, 0, 0)` |
| Approach clearance | 1.2 m, `x ∈ [-6, -4.8]`, `z ∈ [-8, -6]` |
| Compatibility | `level_doorway_2m_v1` |
| Circulation role | `through` |

The base room (102caf `chevron-corridor-v1/room.gd`) has `ROOM_HALF_WIDTH = 6.0`,
`ROOM_HALF_DEPTH = 10.0`, `ROOM_HEIGHT = 3.8`, and three pillars at
`(-3.4, 2)`, `(-3.4, -4)`, `(3.4, -4)`, each 1.2 x 1.2 m. The west approach
sector contains none of them: the nearest pillar (`(-3.4,-4)`, x `[-4.0,-2.8]`,
z `[-4.6,-3.4]`) is 2.0 m east of the wall's inner face (0.8 m beyond the
approach sector's inner edge at x = -4.8) and 1.4 m beyond the opening's z edge
at z = -6. The north and south openings of the #275 variant remain unchanged.

The change is the same pattern the #275 variant already uses for its north and
south walls: split the full wall into two returns plus a header, with matching
visual and collision boxes, and split the west baseboard around the opening.
The `FarLightPanel` is on the north wall and is unaffected.

### 6.3 Collision

- New `StaticBody3D` + `BoxShape3D` colliders for the two west returns and the
  header, matching the visual boxes. The #275 variant's `_build_opening()`
  (`room.gd:35-41`) is the template; it must be generalised to a wall whose
  normal is `±x`.
- No collider inside the 2.0 x 2.1 m clear volume or the 1.2 m approach sector.
- The existing floor, ceiling, safety net and pillar colliders are inherited
  unchanged.
- The collision footprint stays `[-6,6] x [-10,10]`; the wall overhang remains
  within the map's 0.5 m `OVERHANG_MARGIN_M` (`gmap_modules.py:44`).
- The room test must include negative controls: a ray through the opening
  misses, a ray at the header hits, a ray at each return hits, and disabling
  the header/return collider makes the corresponding ray miss.

### 6.4 Traversal tests

`test_room.gd` currently checks the north/south openings and the closed
west/east walls (`test_room.gd:35-63`). The adapter test must add:

1. The west opening is clear below the header at `z = -7`, `x ∈ [-8,-4]`,
   `y = 1.0`.
2. The west header collider hits at `y = 3.0` above the opening.
3. Both west return colliders hit outside `z ∈ [-8,-6]`.
4. **Bidirectional traversal across the adapter**: park the player at
   `(-4.0, 0.6, -7.0)`, face `-x` (yaw `+90°`), press `move_forward`, and assert
   `x < -6.2`; then face `+x` (yaw `-90°`), press `move_forward`, and assert
   `x > -4.0`. The existing harness uses `move_forward` / `move_back` along z;
   the new pass needs the yaw set explicitly.
5. The east wall remains closed; the negative control uses the east wall, not
   the now-open west wall.
6. The authored socket metadata lists three sockets and the new socket's
   `test_status` matches its actual pair status.
7. The R reset still returns to the spawn.

A room-level pass proves the opening, not a map joint. A map-level traversal
would need #285's generated map and a placed module cell; that is a separate
check.

### 6.5 Catalog bump through `docs/LIBRARY_INDEX_UPGRADE_PROCESS.md`

The new room requires a new catalog version (0.12.0) and the full controlled
process, not a three-file edit:

1. **Preflight, before the bump.** Build a candidate `catalog.json` with the
   new module entry and version 0.12.0; run
   `library_upgrade.py preflight --candidate <path> --issue 303`. Keep the
   report; exit 0 is required (`docs/LIBRARY_INDEX_UPGRADE_PROCESS.md` §8).
   A hazard (same version, existing snapshot/index with different bytes, seal
   break, removal of a frozen citation) stops the bump.
2. **Operator-only bump.** The operator edits `catalog.json`
   (`catalog_version` and the new module entry). A worker may prepare the
   candidate but must not perform the bump (§6).
3. **New immutable snapshot** `catalog_snapshots/godot_psx_room_kit-0.12.0.json`
   (byte copy of the live catalog).
4. **New library index** `library_index/godot_psx_room_kit-0.12.0.json` via
   `library_index.py build --snapshot …`.
5. **Register the room** through `register_source_room.py --adaptation …
   --decision …`, which writes a new `source_manifest-v6.json` and updates
   `source_library/index.json`.
6. **Ledger events only through runner stages**: `reconcile-historical` (if
   needed), the admission event, `derive-module-metadata`; after the operator
   decision, `accept-module-metadata`. No hand-written events.
7. **Postcheck, after the bump.** `library_upgrade.py postcheck`. Every
   artifact must be `current`, `pinned`, `frozen` or `for_older_index`; every
   seal must hold (§9). The bump makes the current 0.11.0 artifacts stale:
   the current postcheck group has 17 entries — 2 maps, 2 map fills, 3
   proposals, 4 accepted records and 6 drafts. Maps and fills move to
   `for_older_index` (not a failure); the 3 proposals, 4 accepted records and
   6 drafts become stale and need a refresh or a pin. This is on top of the
   existing baseline of 42 stale artifacts (§8).
8. **Refresh rule.** Never overwrite a logged file; write a new versioned path
   and append a `module_metadata_derived` / `module_metadata_accepted` event
   that cites both files (§5). A catalog bump alone does not refresh anything.
9. **Map rule.** Do not edit or rebind an existing map. A new map needs a new
   `map_id`; the old maps stay (docs §7). `gmap-2060` stays bound to 0.11.0 and
   must not be used with the 0.12.0 index.

### 6.6 Derived and accepted module metadata

- `derive-module-metadata` writes `module_poetics_v1.json` (a new draft) for
  the new room. The draft's `layout_eligible_derived` is `false`
  (`module_poetics.py:183-186`).
- The operator runs `accept-module-metadata`. Because this is a first
  acceptance, the target is the fixed name `module_poetics_v2.json`
  (`module_metadata_refresh.py:171-177`), which `gmap_library` can read.
  The accepted record's `layout_eligible_derived` is
  `bool(draft["ports"]["tested_sockets"])` (`module_metadata_accept.py:124`).
- **A new id has no tested sockets by default.** `tested_socket_map()` matches
  pair endpoints by module id (`module_poetics.py:91-101`); the existing pair
  names the old id, so it does not make the new module's north or west socket
  tested. The accepted record would therefore still have
  `layout_eligible_derived: false` and `layout_usable: false`.
- To make the adapter version usable, a **new tested connector pair for the new
  module id** is required, with a named partner module and a recorded placement
  (a #282-style pair admission, operator-approved, catalog pair entry, pair
  evidence files). The bidirectional traversal evidence from §6.4 can support
  that admission, but the partner is not specified by #303.
- If only the west socket is paired, `tested_socket()` will pick `west` (the
  only tested socket) and the generator can attach through it. If north and
  west are both paired, `tested_socket()` sorts by socket id and picks `north`;
  the generator will not use west. A west-only pair is therefore the
  configuration that makes the generator attach at `edge-3`.

### 6.7 What the adapter does and does not unlock

Read-only projection with the new module's geometry (west socket at
`(-6,-7)`, normal `(-1,0,0)`) against `gmap-2060` `c02`: the accepted `c02`
proposal names the old module id, so this would be a **new**
`propose-integrations` record for the new id; the accepted file is immutable.

| Geometry | Fit | Cover |
|---|---|---|
| Current (north tested, edge-3 slot) | yaw 90, `(28,-6)`, score 0.475 | `c02:p0` adapter `edge-3`, `ports_covered: false` |
| West socket tested, same placement | yaw 90, `(28,-6)`, score 0.975 | `c02:p0` socket `west`, `ports_covered: true` |

So a tested west socket at local `(-6,-7)` turns the `c02` proposal into a
socket fit at the same placement. The opening alone does not: an untested west
socket is still a slot, and `propose_record()` still reports
`ports_covered: false`.

The adapter does **not**:

- make the generator read proposals or use `edge-3` (it still attaches through
  the first tested socket);
- reproduce the tested pair (module cells cannot be parents, and the joint is
  `proposed_untested`);
- make the existing #275 module visible to `gmap_library` (only the new module
  gets the fixed-name accepted record);
- satisfy #285's “two new rooms” by itself.

## 7. Effort estimate in files

Counts are file-level and assume the **new-id** construction. Binary captures
are counted separately. “Operator” marks a file the worker must not write.

### 7.1 Adapter room folder (new, from the 20-file #275 template)

| Files | Count | Notes |
|---|---:|---|
| `room.gd`, `room.gd.uid`, `room.tscn` | 3 | New scene extending the #275 room; west opening + three sockets |
| `test_room.gd`, `test_room.gd.uid` | 2 | West rays, header/returns, two-way traversal, negative controls |
| `capture_room.gd`, `capture_room.gd.uid`, `run_capture_guarded.py` | 3 | Guarded capture runner |
| `adaptation_catalog_v1.json` | 1 | New adaptation record (v3 contract) |
| `catalog_admission_decision.json` | 1 | `scope: sockets_declared`, pair list, `layout_eligible: false` |
| `captures/capture_manifest.json` + 4–5 PNGs | 5–6 | Spawn, west doorway, both traversal directions, wallpaper |
| `capture_resource_run.json` | 1 | Capture receipt |
| **Subtotal** | **16–17** | 11–12 text + 5–6 binary |

### 7.2 Derived and operator metadata

| File | Count | Owner |
|---|---:|---|
| `module_poetics_v1.json` | 1 | Runner (`derive-module-metadata`) |
| `module_poetics_v2.json` | 1 | Operator (`accept-module-metadata`) |
| **Subtotal** | **2** | |

### 7.3 Catalog, index, registration, ledger

| File | Count | Owner |
|---|---:|---|
| `room_catalog/catalog.json` | 1 edit | Operator (version + module entry) |
| `catalog_snapshots/godot_psx_room_kit-0.12.0.json` | 1 new | Operator/tooling |
| `library_index/godot_psx_room_kit-0.12.0.json` | 1 new | `library_index.py build` |
| `source_library/index.json` | 1 edit | `register_source_room.py` |
| `source_manifest-v6.json` | 1 new | `register_source_room.py` |
| `events.jsonl` | 1 edit | Runner stages (3–5 appended events) |
| **Subtotal** | **6** | |

### 7.4 Evidence and verification

| File | Count | Notes |
|---|---:|---|
| `evidence/2026-11-24-issue-303/REPORT.md` | 1 | This file |
| `PREFLIGHT.json` | 1 | `library_upgrade.py preflight` |
| `POSTCHECK.json` | 1 | `library_upgrade.py postcheck` |
| **Subtotal** | **3** | Room captures are already counted in 7.1 |

### 7.5 New tested connector pair (required for a usable adapter)

If the adapter version is to become `layout_usable`, add:

| Files | Count | Notes |
|---|---:|---|
| `connector_pair_scene.gd` (+uid), `connector_pair_scene.tscn` | 3 | Two-room scene with the new west joint |
| `test_connector_pair.gd` (+uid), `test_only_*.gd`/`.tscn` | 2–4 | Mechanics + single-adapter control |
| `connector_pair_contract.json` | 1 | Pair id, endpoints, placement, hashes |
| `capture_connector_pair.gd` (+uid), `run_capture_guarded.py` | 3 | Guarded pair captures |
| `mechanics/traversal.json` + capture manifest + 3–5 PNGs | 5–7 | Evidence |
| `catalog_pair_admission_decision.json` | 1 | Operator approval record |
| `catalog.json` pair entry | (same edit) | Operator |
| **Subtotal** | **15–19** | |

### 7.6 Summary

| Scope | Files (approx.) | Operator-only files |
|---|---:|---:|
| Adapter room only (7.1–7.4) | **27–28** | 2 (accept metadata, catalog entry) |
| Adapter + new tested pair (7.1–7.5) | **42–47** | 3 (adds pair admission; the pair catalog entry is the same `catalog.json` edit) |
| Loader fix for the existing #275 room (code + test) | **2–3** | 0 |
| #285 map itself (3 map files + ~16–19 shape-room JSONs + evidence/captures) | **24–29** | 0 worker files, operator walk |

A catalog bump also forces a refresh/pin pass over the 13 currently-current
artifacts that would become stale (3 proposals, 4 accepted records, 6 drafts)
plus the existing 42-item baseline. That pass is not counted above; it is the
main hidden cost of the bump. The two current maps and two fills move to
`for_older_index` and do not need editing.

## 8. Verification run in this attempt

All commands from `/mnt/sharedOs/backrooms-workspace`. The only repository
change is this report, committed locally as
`chainlink #303: report whether #285 can proceed without the edge-3 adapter`
and not pushed.

| Command | Result |
|---|---|
| `timeout 300 python3 godot_walk/scripts/register_video_sources.py validate` | exit 0, `{"valid": true, "registered_count": 13}` |
| `timeout 300 python3 godot_walk/scripts/generative_map.py validate godot_walk/room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json` | exit 0, `"valid": true`, `"errors": []` |
| `timeout 300 python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 1; **42** failures, all `stale for the current library index and not pinned`; seals 1741 checked / 0 problems; groups `current 17, for_older_index 136, frozen 71, pinned 0, superseded 8, unbound 72`; decision-event coverage `true` |
| `timeout 900 python3 -m pytest -q godot_walk/scripts` | exit 0, **1653 passed, 5 skipped, 94 subtests passed in 297.07s** |
| Read-only replays | `best_fit_for_cell` reproduced the #302 table; `cell_candidates` and `usable_modules` excluded the room; a hypothetical tested `north` socket still produced no alignable cell in `gmap-2060`; a tested west socket at `(-6,-7)` produced a socket fit at c02; a same-id `version: 2` catalog raised the pair-endpoint error |

The postcheck exit 1 is the known baseline of 42 stale artifacts for the
current library index. This attempt added none.

## 9. State left for review

The working tree is clean after the local
`chainlink #303: report whether #285 can proceed without the edge-3 adapter`
commit. The commit contains only this report. It was not pushed. The Chainlink
issue is open.

## 10. Code map

| Rule | File:line |
|---|---|
| Fit covers a port by tested socket, else adapter slot | `godot_walk/scripts/integration_fit.py:111-157` |
| Fit requires every port covered | `integration_fit.py:167-187` |
| `ports_covered = not adapters` | `godot_walk/scripts/integration_records.py:146-186` |
| Fill uses tested sockets only; `len(tested) < len(ports) → False` | `godot_walk/scripts/gmap_fill.py:39-77` |
| Fill candidate list per cell | `gmap_fill.py:80-104` |
| Generator usable-module filter | `godot_walk/scripts/gmap_modules.py:63-79` |
| Generator leaf attach through one tested socket | `gmap_modules.py:202-292` |
| Leaf joint recorded `proposed_untested` | `gmap_modules.py:235` |
| Module cell cannot be a parent / have non-void neighbours | `gmap_modules.py:181-188, 244-250` |
| Map validation requires layout-usable, tested, leaf module | `godot_walk/scripts/gmap_module_rules.py:122-242` |
| Library loader resolves fixed accepted/draft names | `godot_walk/scripts/gmap_library.py:16, 71-121` |
| Draft/accepted/versioned path helpers | `godot_walk/scripts/module_poetics.py:58-88` |
| `layout_eligible_derived` derivation | `module_poetics.py:91-101, 154-186`; `godot_walk/scripts/module_metadata_accept.py:104-125` |
| First acceptance target / versioned refresh target | `godot_walk/scripts/module_metadata_refresh.py:171-177` |
| Pair grouping and endpoint uniqueness | `godot_walk/scripts/library_index.py:64-73, 153-189` |
| Pair placement-scope regex | `library_index.py:31, 135-139` |
| Cell footprint reservation for #285 | `gmap_library.py:158-173` |
| Large-cell generator version | `godot_walk/scripts/gmap_build.py:240-256` |
| Runner propose preconditions and `figure_only` | `godot_walk/scripts/module_integration_stages.py:185-226` |
| Runner draft staleness / admission gates | `godot_walk/scripts/integration_preconditions.py:34-57, 121-161` |
| Catalog bump process | `docs/LIBRARY_INDEX_UPGRADE_PROCESS.md` §5–§11, Appendix A–C |
