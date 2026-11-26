# Issue 285 — seeded catalog-0.12.0 maps with the new rooms (step 5 of #265)

Date: 2026-11-26
Issue: #285 (parent #265, step 5)
Status: **DONE for the worker scope.** Two new seeded maps were generated on the
catalog-0.12.0 library index. Each places **two** of the three new rooms:
`video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1` (chevron v2)
and `video_ccf9722164a0bdc8_debris_window_rock_north_socket_v1` (debris window
rock). The third new room, `godot_source_textured_large_room_v1` (`hall_end`),
is **refused by the generator** and is reported, not forced. The issue stays
open for the operator walk review.

## 1. Prerequisites, as stated by the operator

| Item | State |
|---|---|
| Catalog | `0.12.0` (`godot_psx_room_kit`) |
| Module metadata | all 19 source+kit modules carry an accepted record for 0.12.0 (21 index entries; 19 resolve accepted metadata) |
| Strict chains | rebuilt for all twelve modules in #310 / #311 |
| `layout_eligible` | stays `false` in `catalog.json`; **not flipped here**. The generator does not read the catalog flag — `gmap_library._module_from_resolved` uses the accepted record's `eligibility.layout_eligible_derived` |
| `registration_accepted` / `scale_calibrated` | stay `false`; no flip |

No `accept-kit`, `accept-module-metadata`, `refresh-module-metadata` or
`decide-integration` was run. No existing map, `.fill.json`, `.svg`, shape
room, `catalog.json`, snapshot, index or frozen file was edited or rewritten.

## 2. What was asked and what was delivered

The direction asked for at least two new maps that each place at least two of
the three new rooms, preferring one map with all three and one with chevron v2.

| Map | Seed | New rooms placed | chevron v2? |
|---|---:|---:|---|
| `gmap-3001-gmap-0.14.0` | 3001 | 2 (chevron v2, debris rock) | yes |
| `gmap-3158-gmap-0.14.0` | 3158 | 2 (chevron v2, debris rock) | yes |

**No map can hold all three, for two independent reasons.**

1. `gmap_modules.MODULE_BUDGET` is `{"min": 1, "max": 2}`
   (`godot_walk/scripts/gmap_modules.py:40`). `attach_modules()` draws
   `randint(1, 2)` module leaves per map (`gmap_modules.py:266-291`), and the
   rule `gmap_module_rules.py` rejects any other budget. A generated map can
   hold at most two library modules, so "all three in one map" is outside the
   current generator contract, not a seed accident.
2. `godot_source_textured_large_room_v1` cannot be placed at all in this
   generator (section 4).

## 3. The two kept maps

Generation command (identical shape for both seeds):

```bash
python3 godot_walk/scripts/generative_map.py generate \
    --seed <SEED> \
    --index godot_walk/room_catalog/library_index/godot_psx_room_kit-0.12.0.json \
    --generator-version gmap-0.14.0 \
    --large-cells --svg
```

`gmap-0.14.0` requires `--large-cells`; the default `--cells 12` and
`--stage-max 3` (implied by 0.14.0) were used, matching `gmap-2060`.

| Field | `gmap-3001-gmap-0.14.0` | `gmap-3158-gmap-0.14.0` |
|---|---|---|
| `seed` / `attempt` | 3001 / 0 | 3158 / 0 |
| `generator_version` | `gmap-0.14.0` | `gmap-0.14.0` |
| `schema_version` | 2 | 2 |
| Catalog | 0.12.0 | 0.12.0 |
| `library_index` | `godot_walk/room_catalog/library_index/godot_psx_room_kit-0.12.0.json` | same |
| Index SHA-256 | `abadb6c7e6c70508ec5d0d235d1e89c27f27c2eae67d67b1a38127f36273e1ba` | same |
| Snapshot SHA-256 | `468d9e170bae1575b751e09f587efebdfb133dcfa0b1e31e1eef8080ea158c67` | same |
| `module_budget` | `{min:1, max:2, used:2}` | `{min:1, max:2, used:2}` |
| Cells (non-void / void) | 14 / 3 | 15 / 1 |
| Roles | ground 9, figure 4, threshold 1, void 3 | ground 9, figure 4, threshold 2, void 1 |
| Diagonal links used | 0 | 1 (`dl00`, c03 ↔ c08) |
| Landmark | c09 `octagon_regular` | c02 `dodecagon` |
| `registration_accepted` / `scale_calibrated` | `false` / `false` | `false` / `false` |

Both map ids are new: no `gmap-3001-*` or `gmap-3158-*` map, fill, drawing or
shape-room directory existed before, and every file was created (the CLI
refuses to overwrite different content). Regenerating either seed into an empty
directory reproduced the committed/new `.json`, `.fill.json` and `.svg` bytes
exactly.

### 3.1 `gmap-3001-gmap-0.14.0` — placed rooms

| Cell | Role / tier | Room | Socket used | Rotation | Translation (x,z) | Envelope (x,z) | Floor y | Joint to parent | Status |
|---|---|---|---|---|---:|---|---|---:|---|---|
| `c12` | figure / 2 | `video_ccf9722164a0bdc8_debris_window_rock_north_socket_v1` | `north` | 0° | (30.0, 70.02) | 24..36 × 65..75 | -1.5 | `c04:p3 → c12:p0` | `proposed_untested` |
| `c13` | ground / 1 | `video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1` | `north` | 180° | (25.0, -28.02) | 19..31 × -38..-18 | -1.5 | `c08:p1 → c13:p0` | `proposed_untested` |

Chevron v2's `south` socket is **not used** (it is untested in the accepted
record; only `north` is tested). Both module joints are new connections and are
recorded `proposed_untested`; the committed tested pair
`chevron_v2_north__large_room_hall_end_v1` is **not** reproduced, because the
large room is not placeable (section 4).

### 3.2 `gmap-3158-gmap-0.14.0` — placed rooms

| Cell | Role / tier | Room | Socket used | Rotation | Translation (x,z) | Envelope (x,z) | Floor y | Joint to parent | Status |
|---|---|---|---|---|---:|---|---|---:|---|---|
| `c12` | figure / 2 | `video_ccf9722164a0bdc8_debris_window_rock_north_socket_v1` | `north` | 0° | (7.0, -5.98) | 1..13 × -11..-1 | 0.0 | `c07:p2 → c12:p0` | `proposed_untested` |
| `c13` | ground / 1 | `video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1` | `north` | 0° | (33.0, 53.02) | 27..39 × 43..63 | 1.5 | `c10:p1 → c13:p0` | `proposed_untested` |

Both maps pin the accepted 0.12.0 records in `library_index.metadata_records`
and in each placed cell's `module.metadata_record`:

| Room | Accepted record | SHA-256 |
|---|---|---|
| chevron v2 | `godot_walk/source_library/sources/video-102caf53423018b7/rooms/chevron-corridor-v2-north-south-socket/module_poetics_v2.0.12.0.json` | `383ee6e840e6bcd8d017b7b22aba1182d6887386c6fe594b2a6241486a9cf3a9` |
| debris rock | `godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms/debris-window-rock-room-v2-north-socket/module_poetics_v2.0.12.0.json` | `94f3af2fd6f716f50a6fed610c0f595b3e1b028fdff06c3cce4bb696358eddaa` |

In both `.fill.json` files `c12` and `c13` are `cell_status: "module_placed"`
with zero remaining candidates. Validation of both maps and both fill files:
`{"valid": true, "errors": []}`.

## 4. Placement the generator refused

`godot_source_textured_large_room_v1` (`hall_end`) is **layout-usable** in the
library view (`layout_usable: true`, `form_role: ground`, tier 1, tested socket
`hall_end`), but the generator never places it:

- The index socket is at local `(13.06, 0.0)` with outward normal `+x`
  (`local_floor_center / outward_normal`).
- The accepted 0.12.0 footprint's maximum x is `13.0`.
- `gmap_modules.layout_for()` requires the tested socket to sit exactly on the
  rotated footprint bbox edge (`edge = x1 - sx`, reject when
  `abs(edge) > 1e-6`). Here `edge = 13.0 - 13.06 = -0.06`, so
  `layout_for()` returns `None` for all four rotations, and `try_module()`
  never offers it.
- The sibling entry `godot_source_textured_large_room_hall_end_v1` does have a
  footprint that reaches `13.06`, but its accepted 0.12.0 record has **no
  tested sockets** and `eligibility.layout_eligible_derived: false`, so
  `usable_modules()` excludes it.

Both facts are generator refusals, not eligibility decisions. Nothing was
patched to force the room in; a 6 cm socket/footprint mismatch would be a
metadata/geometry fix in a separate task.

**Rejected seeds (reported, not committed).** Two earlier candidate maps were
generated, shape-roomed and tested, then removed:

| Seed | Rooms placed | Issue-183 headless result | Why rejected |
|---:|---|---|---|
| 3106 | chevron v2 `c12`, debris rock `c13` | FAIL — `Negative control module_socket_closed did not fail` | control reports `edge_failures: 2` but no failure names `c12:`; map not kept |
| 3156 | chevron v2 `c12`, debris rock `c13` | FAIL — same control | same failure; map not kept |

No file from either seed remains in the tree. They are recorded here so the
failure is not silently retried forever; the passing seeds 3001 and 3158 are
the delivered maps.

## 5. Shape rooms and headless checks

Command for each kept map:

```bash
python3 godot_walk/scripts/shape_room.py generate \
    --map godot_walk/room_catalog/generative_maps/<MAP>.json --mode all_walkable
python3 godot_walk/scripts/shape_room.py validate \
    --map godot_walk/room_catalog/generative_maps/<MAP>.json --mode all_walkable
```

| Map | Shape-room files (specs + index) | `validate` |
|---|---:|---|
| `gmap-3001-gmap-0.14.0` | 12 specs + `index.json` | `{"valid": true, "errors": []}` |
| `gmap-3158-gmap-0.14.0` | 13 specs + `index.json` | `{"valid": true, "errors": []}` |

Module cells have no shape-room spec (the library module scene is assembled
directly), which is why the spec count is lower than the non-void cell count.

Headless test (exact command):

```bash
timeout 480 godot4 --headless --path godot_walk \
    --script res://scripts/test_issue183_shape_rooms.gd -- \
    --map=res://room_catalog/generative_maps/<MAP>.json \
    --rooms=res://room_catalog/shape_rooms/<MAP>/index.json
```

| Map | Result |
|---|---|
| `gmap-3001-gmap-0.14.0` | **PASS** (exit 0): 12 rooms, edges 27/28 both ways (14 forward + 13 reverse; the one un-counted reverse is the map's single `drop` edge, which `_check_drop` counts once by design), closed 3/3, flood 14/14, `modules=2 landed=2 open=2 aperture_clear=2`, `wall_coplanar=0`, `reveal_faces=0`, diagonal 16 edges / 48 blocked, `floor_missing=0/91776`, `joint_uncovered=0/4263`, `ramp_thresholds=4/4`, `palette_mismatch=0`, all negative controls applicable-and-failed |
| `gmap-3158-gmap-0.14.0` | **PASS** (exit 0): 13 rooms, edges 30/30, closed 1/1, flood 15/15, `modules=2 landed=2 open=2 aperture_clear=2`, `wall_coplanar=0`, `reveal_faces=0`, diagonal 20 edges / 56 blocked, `floor_missing=0/116351`, `joint_uncovered=0/4099`, `ramp_thresholds=2/2`, `palette_mismatch=0`, `diagonal_links=1`, all negative controls applicable-and-failed |

Headless walkthrough smoke check of the exact operator scene command (120
frames, `--headless`) exited 0 for both maps with `MAZE_RUN start ...` and no
script errors.

## 6. Captures before the walk

All renders use `DISPLAY=:1`, Vulkan, and the guarded scripts documented in
`CLAUDE.md`. Capture directories are under
`godot_walk/evidence/2026-11-26-issue-285/captures/` (this path is gitignored
by `godot_walk/evidence/**/captures/`, so the PNGs stay on the workstation for
the operator walk and are not committed).

| Map | Guarded capture | Views | Notes |
|---|---|---:|---|
| 3001 | `capture_diagonal_passage.gd` | 0 | map has `diagonal_links.used = 0`; no 45° doorway, so the script has nothing to render |
| 3001 | `capture_landmark_rooms.gd` | 3 | c09 octagon inside/neighbour/wide |
| 3001 | `capture_walk_envelope.gd` at chevron c13 `(25, -0.4, -28)` | 8 | 8 headings inside chevron v2 |
| 3001 | `capture_walk_envelope.gd` at debris c12 `(30, -0.4, 70)` | 8 | 8 headings inside debris rock |
| 3158 | `capture_diagonal_passage.gd` | 12 | c03, c08, dp00 diagonal doorways × 3 views |
| 3158 | `capture_landmark_rooms.gd` | 7 | c02 dodecagon |
| 3158 | `capture_walk_envelope.gd` at chevron c13 `(33, 2.6, 53)` | 8 | 8 headings inside chevron v2 |
| 3158 | `capture_walk_envelope.gd` at debris c12 `(7, 1.1, -6)` | 8 | 8 headings inside debris rock |

Example commands:

```bash
# diagonal view (issues 193/3158)
godot4 --path godot_walk --rendering-driver vulkan --resolution 960x540 \
  --script res://scripts/capture_diagonal_passage.gd -- \
  --map=res://room_catalog/generative_maps/gmap-3158-gmap-0.14.0.json \
  --rooms=res://room_catalog/shape_rooms/gmap-3158-gmap-0.14.0/index.json \
  --out=res://evidence/2026-11-26-issue-285/captures/gmap-3158-gmap-0.14.0

# inside a placed module cell (eye height = floor + 1.1 m)
godot4 --path godot_walk --rendering-driver vulkan --resolution 1280x720 \
  --script res://scripts/capture_walk_envelope.gd -- \
  --scene=res://scenes/generative_map_walkthrough.tscn \
  --map=res://room_catalog/generative_maps/gmap-3001-gmap-0.14.0.json \
  --rooms=res://room_catalog/shape_rooms/gmap-3001-gmap-0.14.0/index.json \
  --camera-position=25,-0.4,-28 \
  --out=res://evidence/2026-11-26-issue-285/captures/gmap-3001-gmap-0.14.0/chevron_v2
```

I viewed the north-facing PNGs of both chevron v2 corridors and both debris
rock rooms. The chevron captures show the chevron wallpaper, carpet and
drop-ceiling lights; the debris captures show the rock floor and textured
walls. Captures are not approval; the operator still walks each map.

## 7. Operator walk commands

Run from the repository root on the workstation (`DISPLAY=:1`):

```bash
# A — gmap-3001-gmap-0.14.0
godot4 --path godot_walk res://scenes/generative_map_walkthrough.tscn -- \
  --map=res://room_catalog/generative_maps/gmap-3001-gmap-0.14.0.json \
  --rooms=res://room_catalog/shape_rooms/gmap-3001-gmap-0.14.0/index.json

# B — gmap-3158-gmap-0.14.0
godot4 --path godot_walk res://scenes/generative_map_walkthrough.tscn -- \
  --map=res://room_catalog/generative_maps/gmap-3158-gmap-0.14.0.json \
  --rooms=res://room_catalog/shape_rooms/gmap-3158-gmap-0.14.0/index.json
```

Where the new rooms are:

| Map | Chevron v2 | Debris rock | Landmark | Diagonal |
|---|---|---|---|---|
| 3001 | `c13`, 12 × 20 m, envelope 19..31 × -38..-18, floor -1.5 | `c12`, 12 × 10 m, envelope 24..36 × 65..75, floor -1.5 | `c09` octagon | none |
| 3158 | `c13`, 12 × 20 m, envelope 27..39 × 43..63, floor 1.5 | `c12`, 12 × 10 m, envelope 1..13 × -11..-1, floor 0.0 | `c02` dodecagon | `dl00` c03 ↔ c08 |

The entrances into the module cells are the parent joints listed in sections
3.1 and 3.2 (`c04:p3 → c12:p0` / `c08:p1 → c13:p0` for 3001;
`c07:p2 → c12:p0` / `c10:p1 → c13:p0` for 3158).

### Listening note — chevron v2

The chevron v2 carpet palette **has not been heard**. Its accepted poetics
carry `style_tags: [backrooms_corridor, carpet_floor, chevron_wall]`, and
`module_acoustics_v0.5.0.json` lists the module as `acoustic: "carpet"`
(absorption `status: "unknown"`, `confidence: 0.0`) with
`operator_listening: "pending"`. No audio audit or listening pass was run for
this task. During each walk, listen specifically for the carpet footsteps and
room tone in chevron v2 (`c13` on both maps) and note whether the acoustics
match the visual carpet; that is still an operator input, not something a
capture or log can settle.

## 8. Checks, before and after

The working tree adds only new files; no test or script was changed. "Before"
is the HEAD state (`e05cdd8`, which is exactly the #311 commit); "after" is
this working tree with the two maps, their fills/drawings and shape rooms
present. The postcheck and source-validation "before" runs were made with the
new files moved aside and restored, so the two states are compared on the same
workstation data.

| Command | Before (HEAD `e05cdd8`) | After |
|---|---|---|
| `python3 -m pytest -q godot_walk/scripts` | 1707 passed, 5 skipped, 94 subtests passed (issue #311 §7.1, same HEAD) | **1707 passed, 5 skipped, 94 subtests passed, 0 failed** (300.45 s), 0 delta |
| `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0, 0 failures; current 40, for_older_index 155, frozen 77, pinned 0, superseded 78, unbound 71; seals 2049 / 0 problems | **exit 0, 0 failures**; current **44**, for_older_index 155, frozen 77, pinned 0, superseded 78, unbound **73**; seals **2129** / 0 problems |
| `python3 godot_walk/scripts/register_video_sources.py validate` | `{"valid": true, "registered_count": 13}` | `{"valid": true, "registered_count": 13}` |

`current` rises by four (2 maps + 2 fills); `unbound` rises by two (the two
`.svg` drawings, the same class as every older map drawing); `frozen` is
unchanged and no seal, pin or ledger citation breaks.

## 9. Files added

All new; nothing existing was modified.

| File | SHA-256 |
|---|---|
| `godot_walk/room_catalog/generative_maps/gmap-3001-gmap-0.14.0.json` | `9461c1a6f731611be355b4ec5e194c1d29b26f5404c61ddf615f8245e37ca6df` |
| `godot_walk/room_catalog/generative_maps/gmap-3001-gmap-0.14.0.fill.json` | `8400ec3f83adc8be58198138e7e8605fd65f06b61246f52fdd84de1790e4d085` |
| `godot_walk/room_catalog/generative_maps/gmap-3001-gmap-0.14.0.svg` | `c64fe2187b3dc191cab47664d3743cfdcc3d4c5a389297938bcc93adbac8993e` |
| `godot_walk/room_catalog/generative_maps/gmap-3158-gmap-0.14.0.json` | `4b32236c7dcaf255efc131424dcd9dcf1e7ded170e7c5842c945466cb575aab2` |
| `godot_walk/room_catalog/generative_maps/gmap-3158-gmap-0.14.0.fill.json` | `fb98f624465787311056b06bab8e80393be6ba92830a1eb1496fa11315c1e5c5` |
| `godot_walk/room_catalog/generative_maps/gmap-3158-gmap-0.14.0.svg` | `accd06275266d8b1077b74d65df38a25eef82c4469e51bdda7c24ae23113d9b0` |
| `godot_walk/room_catalog/shape_rooms/gmap-3001-gmap-0.14.0/` (12 specs + `index.json`) | `index.json` `83f8445ff781a3472103e009622c3b0588e7c471f91d102c59d2eb9d23fee966` |
| `godot_walk/room_catalog/shape_rooms/gmap-3158-gmap-0.14.0/` (13 specs + `index.json`) | `index.json` `2f2bb2c0f17335618b187f8f591220c355b859c9debb7aa56bca69e45c2d7c49` |
| `godot_walk/evidence/2026-11-26-issue-285/REPORT.md` | this report |

Renders under `godot_walk/evidence/2026-11-26-issue-285/captures/` are local
(gitignored) and not part of the commit.

## 10. What the operator still decides

- Walk `gmap-3001-gmap-0.14.0` and `gmap-3158-gmap-0.14.0`; a capture or a
  clean log is not approval.
- Listen to the chevron v2 carpet palette in `c13` on both maps and record
  whether it is acceptable (the acoustics listening pass is still `pending`).
- Whether the 6 cm `hall_end` socket/footprint mismatch on
  `godot_source_textured_large_room_v1` should be fixed in a separate task;
  this report does not touch it.
- Whether the `module_socket_closed` control failure on seeds 3106 and 3156
  indicates a control-side limitation worth a separate issue; the two
  delivered maps pass it.

No push. #285 stays open. `registration_accepted`, `scale_calibrated` and
`layout_eligible` were not changed.
