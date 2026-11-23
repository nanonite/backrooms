# Issue 296 — generate a catalog-0.11.0 map with figure cells

Date: 2026-11-23
Issue: #296 (follow-up to #284, feeds #285)
Status: **DONE for the worker scope.** A new map, `gmap-2060-gmap-0.14.0`, was
generated from library index 0.11.0 with three `figure` cells. `propose-integrations`
for #277 against that map now records `propose` instead of `keep_standalone`.
The issue stays open for the operator walk review.

The root cause of the empty figure set in `gmap-2027-gmap-0.14.0` is the seeded
2d6 tier roll, not a missing accepted figure module and not a generator bug (see
below). The generator was not changed.

## Scope followed

- Generated one new map with the current generator (`gmap-0.14.0`) and a new,
  previously unused seed (`2060`), bound to
  `godot_walk/room_catalog/library_index/godot_psx_room_kit-0.11.0.json`.
- Ran `propose-integrations` only for #277
  (`video-d857abe7a94da9d1` / `nested-light-corridor-v2-north-south-socket`)
  against the new map.
- No `decide-integration`, no `accept-module-metadata`, no
  `refresh-module-metadata`.
- No `layout_eligible` flip, no catalog edit, no snapshot edit, no index edit.
- No existing map, `.fill.json`, `.svg`, `catalog.json` or frozen record was
  edited. `registration_accepted` and `scale_calibrated` stay `false`.
- No `git stash`, no push, no issue close.

## 1. Why `gmap-2027-gmap-0.14.0` has no figure cells

### Answer

`assign_tiers` (`godot_walk/scripts/gmap_assign.py`) promotes a cell to the
`figure` role only when its seeded 2d6 tier roll is **2 or 3**. For seed 2027,
**none of the 12 grown cells rolled tier 2 or higher**, so the figure-envelope
step was never reached.

This is a seed artifact of the dice, not a missing accepted figure module and
not a generator bug.

### The selection path

1. `roll_tier` draws 2d6: total `<= 7` -> tier 0, `8-9` -> tier 1,
   `10-11` -> tier 2, `12` -> tier 3 (`gmap_assign.py`).
2. `assign_tiers` skips cells below tier 2, capped diagonal-zone cells, and
   landmarks. For tier 2/3 it asks `figure_options` for a port-preserving
   rectangle drawn from `figure_classes(library)`.
3. `figure_classes` (`gmap_library.py`) is built from **every module with a
   `source_id`**, with no accepted/eligible filter. For index 0.11.0 it returns
   8 classes:
   `(8, 8), (10, 24), (12, 10), (12, 20), (15, 18), (16, 13), (16, 20), (20, 16)`.
4. So figure selection does **not** depend on the library having an *accepted*
   figure module. The accepted #277, canyon v1 and snow-garden v2 records are
   `layout_usable: false` and have `form_role: null` in the library view, but
   their bboxes already contributed to `figure_classes` through `source_id`
   before and after acceptance.
5. `gmap-2027-gmap-0.14.0` was made against the same 0.11.0 index (embedded
   index SHA `e03edc67…`), so `figure_classes` was non-empty when it was made.
   The pass simply never reached step 2.

### Instrumented tier trace for seed 2027

Reproducing the committed map exactly first (same arguments as the generator
CLI, `degenerate_max = 1`):

```text
build_map(2027, lib_0.11.0, cells=12, stage_max=3,
          version="gmap-0.14.0", degenerate_max=1, large_cells=True)
sha256 = 24f9300787e941f5565c0a5360e1af2838472c4755a3123ea9caacc53a426f37
committed gmap-2027-gmap-0.14.0.json = 24f9300787e941f5565c0a5360e1af2838472c4755a3123ea9caacc53a426f37 (byte-identical)
```

Wrapping `assign_tiers` with the same logic plus a reason log gives:

| Cell | Tier roll | Outcome |
|---|---:|---|
| c00 | 0 | tier < 2 |
| c01 | 1 | tier < 2 |
| c02 | 1 | tier < 2 |
| c03 | 1 | tier < 2 |
| c04 | 1 | diagonal-reserved (capped at 1) |
| c05 | 1 | tier < 2 |
| c06 | 0 | diagonal-reserved (capped at 1) |
| c07 | 0 | tier < 2 |
| c08 | 0 | tier < 2 |
| c09 | 0 | diagonal-reserved (capped at 1) |
| c10 | 0 | diagonal-reserved (capped at 1) |
| c11 | 1 | tier < 2 |

No cell reached tier 2, so `figure_options` was never called for seed 2027.
Four cells (c04, c06, c09, c10) are reserved diagonal-zone cells and would have
been capped at tier 1 even on a high roll. With 12 independent 2d6 rolls the
chance that all are below tier 2 is `(30/36)^12 ≈ 11.2%` before the reservation
and option/adjacency demotions, so this is an ordinary seed outcome.

## 2. The new map

### Command

```bash
timeout 120 python3 godot_walk/scripts/generative_map.py generate \
    --seed 2060 \
    --index godot_walk/room_catalog/library_index/godot_psx_room_kit-0.11.0.json \
    --generator-version gmap-0.14.0 \
    --large-cells --svg --cells 12
```

`gmap-0.14.0` requires `--large-cells` (enforced in `gmap_build.py`), matching how
`gmap-2027-gmap-0.14.0` was made. The seed `2060` was previously unused (no
`gmap-2060-*` map, fill, or shape-room directory existed). `2028` was tried
first but produced only one figure cell, which does not hold the 10 x 24 m
#277 footprint; the delivered seed is the first unused seed on which #277
mechanically fits.

### Parameters recorded in the map

| Field | Value |
|---|---|
| `map_id` | `gmap-2060-gmap-0.14.0` |
| `seed` | `2060` |
| `attempt` | `0` |
| `generator_version` | `gmap-0.14.0` |
| `schema_version` | `2` (current; accepted by the #294 loader) |
| `growth_cell_target` | `12` |
| `shape_stage_max` | `3` |
| `layout_variant` | `2` |
| `library_index` | `godot_walk/room_catalog/library_index/godot_psx_room_kit-0.11.0.json`, SHA-256 `e03edc67a97ae01b9383cb6ebb3f5043caa75387d0e342c43d8f504dc26c9da6` |
| `catalog_snapshot` | `godot_walk/room_catalog/catalog_snapshots/godot_psx_room_kit-0.11.0.json`, SHA-256 `e4b0d7319d56c0eefc80ce01a5c7289de413480f9b24cbe91f19acdf01ca9f4a` |
| `registration_accepted` / `scale_calibrated` | `false` / `false` |

### Files

| File | SHA-256 |
|---|---|
| `godot_walk/room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json` | `b5e1cd84fb633f5efb8088f6a910d9cd8fecdc90cbbf65be3187c4dda5fcc2ec` |
| `godot_walk/room_catalog/generative_maps/gmap-2060-gmap-0.14.0.fill.json` | `a92c28b4c8d244cfb0959bae0f84f7f7f4047e08ac367bb828a0506457c40e9f` |
| `godot_walk/room_catalog/generative_maps/gmap-2060-gmap-0.14.0.svg` | `d7d548a2d46b89044e44a9307b216c25a105eea246b30753b353398646cf931b` |

## 3. Cell counts and placed modules

| Role | Count |
|---|---:|
| `figure` | **3** |
| `ground` | 9 |
| `threshold` | 4 (2 orthogonal cells + 2 diagonal `dp00`/`dp01`) |
| `void` | 3 |
| **Total** | **19** |

Walkable non-void cells: 16.

### Figure cells

| Cell | Envelope (m, x/z) | Existing module |
|---|---|---|
| `c00` | 24 x 10 | none |
| `c10` | 8 x 8 | none |
| `c13` | 16 x 13 | `godot_gopro_industrial_hall_south_socket_v1` |

### Library module cells placed by the generator

| Cell | Role | Module |
|---|---|---|
| `c12` | ground | `godot_later_bay_column_bounded_v1` |
| `c13` | figure | `godot_gopro_industrial_hall_south_socket_v1` |

Two module rooms are placed, but they are generator-usable library modules,
**not** two of the six #265 video rooms. The six new video rooms are all
`layout_usable: false`, so the generator cannot auto-place them without the
operator-only `layout_eligible` decision. That part of #285 is unchanged by this
map; #296 only supplies a 0.11.0 map whose figure envelopes can host the
accepted figure-role variants.

## 4. Fit of #277 and the other accepted modules

Fit was computed with the same pure geometry the propose stage uses
(`integration_fit.top_fits`) against the **figure cells only**, because all three
0.11.0-accepted modules carry `poetics.form_role: "figure"` and
`plan_propose` sets `figure_only = True` for them.

| Issue | Module | Footprint (bbox) | Figure-cell footprint fit | Fitting cell(s) | Outcome if staged |
|---|---|---|---|---:|---|
| #277 | `video_d857abe7a94da9d1_nested_light_corridor_v2_north_south_socket_v1` | 10 x 24 m (240.0 m²) | **yes** | `c00` | **`propose`** |
| #172 | `video_22909eb734e4d8e2_slot_canyon_courtyard_v1` | 15 x 18 m (186.0 m², L-shape) | no | — | `keep_standalone`, `footprint_fits: false` |
| #174 | `video_d92fc1fa764aa3a2_snow_garden_courtyard_v2` | 20 x 16 m (320.0 m²) | no | — | `keep_standalone`, `footprint_fits: false` |

The other socket variants (#275, #278, #279) are not accepted in 0.11.0 (only
v1 drafts), so they are not candidates for the stage, as recorded in #284.

### #277 fit detail

| Field | Value |
|---|---|
| Cell | `c00` (role `figure`) |
| Envelope | 24 x 10 m (240.0 m²) |
| Placement | yaw `90`, translation `(14.0, 5.0)` |
| Envelope slack | `0.0 m²` (exact envelope) |
| Required ports | `c00:p0` (normal `+z`), `c00:p1` (normal `-z`) |
| Port coverage | 2 of 2 by adapter port slots `edge-3`, `edge-1`; 0 tested sockets |
| Mechanical score | `0.5` |
| `footprint_fits` / `ports_covered` | `true` / `false` (adapter required) |

#277 has `tested_sockets: []` with `north`/`south` still `untested_sockets`, so
no fit can use a tested socket. The proposal is therefore an adapter proposal,
not a socket-connected integration.

## 5. `propose-integrations` for #277 against the new map

### Command and exact output

```bash
timeout 180 python3 godot_walk/scripts/source_ingestion_runner.py propose-integrations \
    video-d857abe7a94da9d1 \
    --room-id nested-light-corridor-v2-north-south-socket \
    --map godot_walk/room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json
{"appended_sequences": [22]}
```

### Recorded outcome — `propose`

| Field | Value |
|---|---|
| `proposal_id` | `c7c066806d062590` |
| Proposal path | `godot_walk/source_library/sources/video-d857abe7a94da9d1/rooms/nested-light-corridor-v2-north-south-socket/integration_proposals/gmap-2060-gmap-0.14.0/c7c066806d062590.json` |
| Proposal SHA-256 | `966dfc1bf5a07df2b57469262a908b7c4c2b88b26c4735701f9631bac920a6f9` |
| Event | `video-d857abe7a94da9d1/events.jsonl`, sequence `22`, `integration_proposal_recorded` |
| Map SHA-256 in event | `b5e1cd84fb633f5efb8088f6a910d9cd8fecdc90cbbf65be3187c4dda5fcc2ec` |
| `outcome` | **`propose`** |
| `cell_id` / `placement` | `c00` / `{"position_xz": [14.0, 5.0], "yaw_deg": 90}` |
| `sockets_used` / `targets` | `[]` / `[]` |
| `adapter_required` | `edge-1, edge-3` for ports `c00:p0, c00:p1` |
| `confidence` | `0.5` |
| `fit_result` | `{"footprint_fits": true, "ports_covered": false, "notes": "mechanical fit score, not a visual judgement"}` |
| `rationale` | "At yaw 90 and translation (14.0, 5.0) the placed footprint lies inside the envelope of cell c00; 0 of 2 required ports match tested sockets and 2 need adapter work. Mechanical score 0.500 (envelope slack 0.0 m2 of 240.0 m2)." |

The recorded outcome is the stage's own mechanical result. It is not a visual
judgement and not an acceptance: adapter geometry, collision, bidirectional
traversal and operator review are still listed in `work_required`.

### Idempotence

Repeating the identical command appends nothing:

```text
{"appended_sequences": []}
```

The ledger stays at sequence 22.

## 6. Verification

All long-running commands used explicit `timeout` values.

| Command | Result |
|---|---|
| `python3 godot_walk/scripts/generative_map.py validate godot_walk/room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json` (timeout 120 s) | `{"valid": true, "errors": [], ...}` (exit 0) |
| `python3 godot_walk/scripts/register_video_sources.py validate` (timeout 120 s) | `{"valid": true, "registered_count": 13}` (exit 0) |
| `python3 -m pytest -q godot_walk/scripts` (timeout 900 s) | `1651 passed, 5 skipped, 94 subtests passed in 288.14s` (exit 0) |
| `python3 godot_walk/scripts/library_upgrade.py postcheck` (timeout 240 s) | exit 1; 42 failures, **all** the pre-existing `stale for the current library index and not pinned`; seals 1735 checked / 0 problems; pins 0; groups `current` now 15 (includes the new map and proposal). Same failure count and reason as the #284 baseline; this attempt added no failure. |

## 7. Files changed

Added:

- `godot_walk/room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json`
- `godot_walk/room_catalog/generative_maps/gmap-2060-gmap-0.14.0.fill.json`
- `godot_walk/room_catalog/generative_maps/gmap-2060-gmap-0.14.0.svg`
- `godot_walk/source_library/sources/video-d857abe7a94da9d1/rooms/nested-light-corridor-v2-north-south-socket/integration_proposals/gmap-2060-gmap-0.14.0/c7c066806d062590.json`
- `godot_walk/evidence/2026-11-23-issue-296/REPORT.md`

Modified (append-only):

- `godot_walk/source_library/sources/video-d857abe7a94da9d1/events.jsonl`
  (sequence 22 only).

No other file changed. `catalog.json`, the 0.11.0 snapshot, the library index,
every pre-existing map, and every frozen record are untouched.

## 8. What remains for the operator

- Walk and approve `gmap-2060-gmap-0.14.0` in Godot. A clean log is not
  approval.
- Decide the #277 proposal (`decide-integration` is operator-only). It is a
  `propose` with adapter work at `c00`, not a socket-connected fit.
- #285's "at least two new rooms placed" acceptance still needs the
  operator-only `layout_eligible` decisions for the new video rooms; this map
  places two generator-usable library modules but none of the six #265 rooms.
- `registration_accepted` and `scale_calibrated` remain `false`.

## Reproduction notes

The seed-2027 cause trace can be reproduced read-only by wrapping
`gmap_assign.assign_tiers` with the same logic and logging each cell's
`roll_tier` result before the tier-2 check, then calling:

```python
build_map(2027, load_library(Path(index_0_11_0), ROOT),
          cells=12, stage_max=3, version="gmap-0.14.0",
          degenerate_max=1, large_cells=True)
```

The resulting document hashes to the committed
`gmap-2027-gmap-0.14.0.json`, which confirms the trace is reading the same RNG
stream as the committed map.
