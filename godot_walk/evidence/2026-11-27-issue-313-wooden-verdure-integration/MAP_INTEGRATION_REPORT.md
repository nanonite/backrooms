# Seeded map with wooden-verdure-hall v2

Date: 2026-11-27 (chainlink task 313, attempt 1)
Authorization: #313 comment 742 (proceed with metadata acceptance and maze
integration for the approved tested pair).
Catalog: `0.14.0` (refreshed by #316), index
`godot_walk/room_catalog/library_index/godot_psx_room_kit-0.14.0.json`
(`1a7b73b0…e4257`), snapshot `9e0724d1…f9d04`.

## 1. Result

| Item | Value |
|---|---|
| Map id | `gmap-3328-gmap-0.12.0` (new) |
| Seed | `3328`, attempt `0` |
| Generator | `gmap-0.12.0` (see section 2) |
| Map schema | `1` |
| Cells | 15 (ground 9, figure 2, threshold 3, void 1) |
| Modules | `video_ccf9722164a0bdc8_debris_window_rock_north_socket_v1` (c12) and `video_c9115d943f6c3fe4_wooden_verdure_hall_v2_north_south_socket_v1` (c13) |
| Wooden socket used | `north`, rotation 0°, translation `[13.0, 16.02]`, joint `c02:p1 ↔ c13:p0` |
| `registration_accepted` / `scale_calibrated` | `false` / `false` |

Files:

- `godot_walk/room_catalog/generative_maps/gmap-3328-gmap-0.12.0.json`
- `godot_walk/room_catalog/generative_maps/gmap-3328-gmap-0.12.0.fill.json`
- `godot_walk/room_catalog/generative_maps/gmap-3328-gmap-0.12.0.svg`
- `godot_walk/room_catalog/shape_rooms/gmap-3328-gmap-0.12.0/` (12 specs + `index.json`)

The wooden cell uses only its operator-tested north socket. The south socket is
unused and stays untested. The joint to the generated parent is recorded
`proposed_untested` by the generator, as every module joint is; the tested pair
`wooden_verdure_north__chevron_v2_north_v1` certifies the socket, not this new
map joint, and no source-video connectivity is implied.

## 2. Why `gmap-0.12.0` rather than `gmap-0.14.0`

`gmap-0.14.0` is the current generator, but it writes generation-template
fields and requires a consolidated module-metadata record for every placed
module. The wooden module has an accepted poetics record and derived layout
eligibility, but it is not yet in the strict 12-module chain (#311, built on
catalog 0.12.0): it has no `module_profile_v2`, surface palette, T6 overlay,
acoustic record or `module_metadata_v2`.

Attempting seed 3210 (a 0.14.0 seed that selects the wooden module) fails
before writing any file:

```
generative_map: missing consolidated module metadata: video_c9115d943f6c3fe4_wooden_verdure_hall_v2_north_south_socket_v1
exit=1, no files created
```

Receipt: `checks/generator_0.14.0_attempt.json`. Extending the strict chain is
separate #311/#229 work and needs measured probe values; no acoustic or audio
value was inferred, and audio remains unreviewed. `gmap-0.12.0` does not carry
the template layer, reads the same 0.14.0 accepted poetics and places the room,
so it is the highest generator that can express this map without inventing
metadata. The map is validated by the same map/shape-room tools used in #285.

## 3. Generation and validation

```bash
python3 godot_walk/scripts/generative_map.py generate \
    --seed 3328 \
    --index godot_walk/room_catalog/library_index/godot_psx_room_kit-0.14.0.json \
    --generator-version gmap-0.12.0 --svg

python3 godot_walk/scripts/generative_map.py validate \
    godot_walk/room_catalog/generative_maps/gmap-3328-gmap-0.12.0.json

python3 godot_walk/scripts/shape_room.py generate \
    --map godot_walk/room_catalog/generative_maps/gmap-3328-gmap-0.12.0.json --mode all_walkable

python3 godot_walk/scripts/shape_room.py validate \
    --map godot_walk/room_catalog/generative_maps/gmap-3328-gmap-0.12.0.json --mode all_walkable

timeout 480 godot4 --headless --path godot_walk \
    --script res://scripts/test_issue183_shape_rooms.gd -- \
    --map=res://room_catalog/generative_maps/gmap-3328-gmap-0.12.0.json \
    --rooms=res://room_catalog/shape_rooms/gmap-3328-gmap-0.12.0/index.json
```

| Check | Result | Receipt |
|---|---|---|
| `generative_map.py validate` | `{"valid": true, "errors": []}` | `checks/map_validate.json` |
| `shape_room.py validate` | `{"valid": true, "errors": []}` | `checks/shape_room_validate.json` |
| Headless shape-room/walkability test | **PASS**, exit 0 | `checks/shape_room_headless.txt` |

Headless summary: 12 rooms, `edges_both_ways=28/28`, `closed_blocked=1/1`,
`flood_cells=14/14`, `modules=2 landed=2 open=2 aperture_clear=2`,
`wall_coplanar=0`, `reveal_faces=0`, `floor_missing=0/6288`,
`joint_uncovered=0/534`, `ramp_thresholds=2/2`, `palette_mismatch=0`,
`surface_failures=0`, and every negative control failed as expected.

The `module_socket_closed` control only closes a module scene that declares the
`connector_open` export. Debris and industrial-hall scenes do; the wooden and
chevron socket variants do not. The kept map therefore places the debris module
first so the shared control is exercised. A map whose first module cell is the
wooden or chevron variant would report that one control as inapplicable/not
failed while every positive check still passes. This is a test-harness
limitation, not a walkability defect, and the variant scene was not modified.

## 4. Limits

- Audio and jumping were absent from the reviewed scenes, are still absent from
  this map run, and are not reviewed or approved.
- Metric scale, lighting continuity and registration are not claimed.
- The wooden module's south socket stays untested; no pair is asserted for it.
- The map contains the wooden room as a leaf joined to a generated parent, not
  as a wooden-to-chevron connection. The approved pair certifies socket
  geometry, not map-graph adjacency.
- `catalog_layout_eligible` in the catalog entry remains `false`; layout
  eligibility is derived from the accepted poetics record, as #285 documented.
