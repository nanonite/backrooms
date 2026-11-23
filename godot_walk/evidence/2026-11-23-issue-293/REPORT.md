# Issue 293 — cells for the 12 x 20, 10 x 24 and 16 x 20 m socket variants

Date: 2026-11-23
Issue: #293 (child of #265; related #284, #285)
Status: **DONE for the issue scope.** One new catalog-0.11.0 structural map is
committed. No new room is placed in it; that is #285.

## Scope followed

- Added an opt-in generator version, `gmap-0.14.0`, with larger cell classes and
  a cell-footprint coverage rule. Older versions and every default are
  byte-identical; no existing map, catalog, snapshot, index, pin or accepted
  record was edited.
- Generated and committed exactly one new structural map, its fill file and
  drawing, plus the derived shape-room specs its checks need.
- Operator choices recorded on #291/#292 (2026-11-22) were followed exactly:
  - the new map uses a **new seed**, `2027`; `map_id_for()` was not changed; the
    id is `gmap-2027-gmap-0.14.0`;
  - old maps stay; none was edited, deleted or rebound;
  - larger cells are opt-in (`--generator-version gmap-0.14.0 --large-cells`);
  - `cell_footprint_classes()` reads the real footprints from the catalog, it
    does not trust the numbers in the finding.
- Did not run `decide-integration` or `accept-module-metadata`.
- Did not flip `layout_eligible`; did not place any of the new variants.
- Did not push.

## Footprints read from catalog 0.11.0

The catalog index `godot_walk/room_catalog/library_index/godot_psx_room_kit-0.11.0.json`
(SHA-256 `e03edc67…c9da6`) lists four unauthorised north/south socket variants.
Their measured footprint bounding boxes are:

| Module | Footprint (m) |
|---|---|
| `video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1` | 12.0 x 20.0 |
| `video_d857abe7a94da9d1_nested_light_corridor_v2_north_south_socket_v1` | 10.0 x 24.0 |
| `video_2671b32f256a4ee7_chevron_corridor_v2_north_south_socket_v1` | 16.0 x 20.0 |
| `video_61b91dbeb9026dc7_chevron_cross_corridor_v2_north_south_socket_v1` | 16.0 x 20.0 |

`cell_footprint_classes()` derives the canonical sizes `(12, 20)`,
`(16, 20)` and `(10, 24)`, and also the sizes of the other catalog modules
that have sockets but are not layout-usable: `(6, 14)`, `(10, 19)` and
`(10, 20)`. A gmap-0.14.0 map must hold every one of them, with yaw 0 or 90
degrees.

## Generator change

`gmap-0.14.0` is a new version, not a change to an existing one:

- `gmap_grow.LARGE_GROUND_CLASSES` adds larger ground classes, including
  `10 x 24`, `12 x 20`, `16 x 20` and `20 x 16`.
- `CellPolicy` carries the ground classes and the required footprints. The
  default policy is the old `GROUND_CLASSES`, so old calls are unchanged.
- `attempt_once()` rejects an attempt with `RetryAttempt` when any required
  footprint has no walkable, non-module cell that can hold it. The retry loop
  then draws the next attempt stream.
- `build_map()` requires `large_cells=True` for `gmap-0.14.0` and rejects
  `large_cells=True` for every older version. `generative_map.py` exposes this
  as the `--large-cells` flag.
- The new rule id `cell_footprint_coverage` is recorded in the map `rules`.
  `gmap_validate` independently rejects a `gmap-0.14.0` map whose walkable,
  non-module cells cannot hold every required footprint.
- The layer pipeline is unchanged: `gmap-0.14.0` reuses the `gmap-0.13.0`
  keyed streams, palette registry and template layer. `gmap_palette`,
  `gmap_elevation`, `gmap_light`, `gmap_surface`, `gmap_diagonal_rules`,
  `gmap_validate` and `shape_room_rng` accept the new version.
- The runtime checks that gate on version
  (`issue183_map_checks.gd`, `issue193_diagonal_link_checks.gd` and the
  LIT/ELEVATED lists in `generative_map_assembly.gd`) now accept
  `gmap-0.14.0`.

### Proof that defaults are unchanged

`test_default_0130_generation_still_matches_the_committed_bytes` regenerates
`gmap-1-gmap-0.13.0` under defaults from index 0.5.0 and compares the map, fill
and drawing bytes. `test_committed_seed_outputs_are_current` continues to check
seeds 1–3 for `gmap-0.1.0`. Both pass. A manual regeneration of
`gmap-1-gmap-0.13.0` also returned byte-identical map, fill and SVG.
Re-generating the new map with the same arguments is byte-identical too.

## The committed map

| Field | Value |
|---|---|
| Map id | `gmap-2027-gmap-0.14.0` |
| Generator | `gmap-0.14.0` |
| Seed | `2027` (new; no earlier map uses it) |
| Attempt | 0 |
| Library index | `godot_walk/room_catalog/library_index/godot_psx_room_kit-0.11.0.json` |
| Index SHA-256 | `e03edc67a97ae01b9383cb6ebb3f5043caa75387d0e342c43d8f504dc26c9da6` |
| Catalog snapshot | `godot_walk/room_catalog/catalog_snapshots/godot_psx_room_kit-0.11.0.json` |
| Snapshot SHA-256 | `e4b0d7319d56c0eefc80ce01a5c7289de413480f9b24cbe91f19acdf01ca9f4a` |
| Shape stage max | 3 |
| Cells | 16 (15 walkable, 1 void, 2 diagonal passages) |
| Edges | 17 (13 direct/closed, 4 diagonal) |

The committed map, fill and drawing cite the 0.11.0 index and snapshot above.
The fill file names the map SHA-256, and `generative_map.py validate` returns
`"valid": true` with no errors.

### Cells that hold the variants

All dimensions are the cell envelope (m). Rotation is allowed.

| Cell | Envelope | Holds |
|---|---|---|
| `c00` | 24 x 10 | 10 x 24 (yaw 90) |
| `c01` | 20 x 16 | 12 x 20, 16 x 20 |
| `c02` | 20 x 12 | 12 x 20 |
| `c03` | 16 x 20 | 12 x 20, 16 x 20 |
| `c04` | 20 x 16 | 12 x 20, 16 x 20 |
| `c05` | 16 x 20 | 12 x 20, 16 x 20 |
| `c06` | 16 x 20 | 12 x 20, 16 x 20 |
| `c08` | 10 x 24 | 10 x 24 |
| `c11` | 16 x 20 | 12 x 20, 16 x 20 |

The map also covers the other non-usable socket modules: `(6, 14)` fits
`c00`–`c06`, `c08`, `c10` and `c11`; `(10, 19)`/`(10, 20)` fit `c00`–`c06`,
`c08` and `c11`. The only placed module cell is `c12`
(`godot_early_pocket_single_west_v1`, an existing tested-socket leaf); none of
the four new socket variants is placed.

## Postcheck before and after

Command (identifier on #292):

```
python3 godot_walk/scripts/library_upgrade.py postcheck
```

| | Before | After |
|---|---|---|
| Exit code | 1 | 1 |
| Failures | 44 | 44 |
| Seal problems | 0 of 1634 seals | 0 of 1677 seals |
| Pins | 0 | 0 |
| `current` | 6 | 8 |
| `for_older_index` | 136 | 136 |
| `frozen` | 71 | 71 |
| `superseded` | 6 | 6 |
| `unbound` | 70 | 71 |
| `pinned` | 0 | 0 |

The new map and its fill are the two added `current` artifacts; the SVG is the
added `unbound` artifact. The failure set is **exactly identical** before and
after (same 44 paths): every one is an older integration proposal, draft or
accepted metadata record that says
`stale for the current library index and not pinned`. That is the pre-existing
#284 blocker, not a regression from this change. The postcheck already exited 1
before this task for the same reason.

## Verification run

| Check | Result |
|---|---|
| `python3 godot_walk/scripts/generative_map.py validate godot_walk/room_catalog/generative_maps/gmap-2027-gmap-0.14.0.json` | `valid: true`, no errors |
| `python3 godot_walk/scripts/shape_room.py validate --map … --mode all_walkable` | `valid: true`, no errors |
| `godot4 --headless … test_issue183_shape_rooms.gd` for the new map | PASS: 14 rooms, 32/32 edge sweeps, flood 15/15, 0/174530 floor samples missing, 0/3502 joint samples uncovered, 11/11 negative controls |
| `python3 -m pytest -q godot_walk/scripts` | `1649 passed, 5 skipped, 94 subtests passed in 294.48s` |
| Guarded capture (`run_capture_guarded.py`, `DISPLAY=:1`, Vulkan) | exit 0, 9 large-cell PNGs, resource receipt written |
| `python3 -m ruff check` on the changed Python files | clean except three pre-existing `RUF100` noqa notes in `gmap_library.py` that were already on `HEAD` |
| `python3 -m ruff format --check` on the new wrapper/capture files | clean; touched legacy scripts were not reformatted because they were already not ruff-format clean on `HEAD` |

Long commands ran under explicit timeouts (590 s for pytest, 300 s for Godot
and captures). The captures were viewed: `c00` (24 x 10), `c05`/`c11`
(16 x 20) and `c08` (10 x 24) show complete large interiors.

## Evidence

`godot_walk/evidence/2026-11-23-issue-293/`:

- `REPORT.md` (this file)
- `run_capture_guarded.py`, `capture_large_cells.gd`
- `capture_resource_run.json` (guard preflight and peak resources)
- `captures/large_c00.png` … `large_c11.png` (9 views)
- `runtime/gmap-2027-gmap-0.14.0.json` (headless run report)

## Files added

- `godot_walk/room_catalog/generative_maps/gmap-2027-gmap-0.14.0.json`
- `godot_walk/room_catalog/generative_maps/gmap-2027-gmap-0.14.0.fill.json`
- `godot_walk/room_catalog/generative_maps/gmap-2027-gmap-0.14.0.svg`
- `godot_walk/room_catalog/shape_rooms/gmap-2027-gmap-0.14.0/**`
- `godot_walk/evidence/2026-11-23-issue-293/**`

## Files changed

- `godot_walk/scripts/generative_map.py` (`--large-cells`)
- `godot_walk/scripts/gmap_build.py` (`gmap-0.14.0`, opt-in guard, rule)
- `godot_walk/scripts/gmap_grow.py` (`CellPolicy`, large classes, fit helpers)
- `godot_walk/scripts/gmap_draft_generation.py` (policy + coverage retry)
- `godot_walk/scripts/gmap_library.py` (`cell_footprint_classes`)
- `godot_walk/scripts/gmap_palette.py`, `gmap_elevation.py`, `gmap_light.py`,
  `gmap_surface.py`, `gmap_diagonal_rules.py` (0.14.0 layer compatibility)
- `godot_walk/scripts/gmap_validate.py` (0.14.0 validation)
- `godot_walk/scripts/shape_room_rng.py` (0.14.0 shape-room version)
- `godot_walk/scripts/test_generative_map.py` (opt-in, coverage, determinism
  and byte-identical default tests)
- `godot_walk/scripts/generative_map_assembly.gd`,
  `issue183_map_checks.gd`, `issue193_diagonal_link_checks.gd` (version gates)

No catalog, snapshot, library index, pin register, existing map, existing
shape-room spec or hash-pinned file was modified.
