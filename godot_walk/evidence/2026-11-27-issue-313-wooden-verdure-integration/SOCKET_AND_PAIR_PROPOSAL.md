# Issue #313 — wooden-verdure-hall socket and connector-pair proposal

Date: 2026-11-27
Issue: #313 (parent #265)
Status: **the operator approved both scenes on 2026-11-27 (issue 313 comment
733). The variant is admitted in catalog 0.13.0 and the pair is recorded tested
in catalog 0.14.0; see `ADMISSION_AND_PAIR_RECORD.md` and `REPORT.md` §13-§15.
This document stays as the proposal that was reviewed, with its original
geometry; D5 metadata acceptance and any seeded map remain open.** The
accepted #171 room, its `operator_review.json`, its accepted adaptation and the
catalog as it stood on 2026-11-26 are untouched.

Source: `video-c9115d943f6c3fe4`, manifest
`ae6eee3881e287d56b2a2ba65881daff635a0e906b5c1d7eb1a701a87f4a433e`,
seed `frame_3357`. The accepted room is `wooden-verdure-hall-v1`, candidate
identity `3262fc81646c8433f8743fd324dbdc16c3be7db03c136db5d3e52d5c4e794e4a`,
accepted on 2026-11-19 for **authored appearance and traversal only** (#287).
It is **not** admitted to the catalog, has **no** sockets, and is **not** in
automatic layout. Audio and jumping were not implemented in the reviewed run
and are outside every approval discussed here.

## 1. What the geometry supports

Accepted room, design units (uncalibrated, not metres):

| Item | Value |
|---|---|
| Walkable footprint | 14.0 (X) x 18.0 (Z), floor Y = 0.0 |
| Clear height | 4.42 under the slat-ceiling ribs (wall height 4.6) |
| Long walls | X = -7 (west) and X = +7 (east) |
| Short walls | Z = -9 (north, far) and Z = +9 (south, spawn side) |
| Windows | three per long wall at Z = -5.5, 0.0, +5.5; each 2.4 wide at X = +/-6.98, well inside the wall |
| Chairs | two colliders near the north-east corner, centres (4.8, 0, -6.0) and (6.0, 0, -6.0) |
| Observed far feature | bright rectangle on the north wall, X = -0.7..0.7, Y = 1.65..3.55, a **source observation only**, backed by a closed wall and collider |
| Spawn | (0, 0.6, 6.6) |

The accepted record states `socket_policy`: "No authored sockets. The bright
far rectangle is a source observation only; all playable edges are capped and
the candidate is standalone." Nothing in the source video shows a traversable
opening, so **every** socket below is authored, not observed.

## 2. Recommended authored sockets (proposal)

A **two-socket through** variant on the short walls, offset 3.5 design units
west of centre:

| Socket | Local floor centre (x, y, z) | Outward normal | Clear | Floor | Approach | Compatibility |
|---|---|---|---|---|---|---|
| `north` | `(-3.5, 0.0, -9.0)` | `(0, 0, -1)` | 2.0 x 2.1 | 0.0 | 1.2 | `level_doorway_2m_v1` |
| `south` | `(-3.5, 0.0, 9.0)` | `(0, 0, +1)` | 2.0 x 2.1 | 0.0 | 1.2 | `level_doorway_2m_v1` |

`circulation_role: through`. Both openings are 2.0 wide: X = -4.5..-2.5. The
opening top is Y = 2.1, with a 2.5-high header above it. The four accepted
walls are rebuilt as two segments plus a header per short wall; all other
accepted geometry is inherited unchanged (windows, chairs, ceiling, far light
panel, materials, PSX profile).

Why this placement:

- **Preserves the observed far panel.** The panel occupies X = -0.7..0.7 at
  Y = 1.65..3.55. A centre doorway (X = -1..1, top Y = 2.1) would cut through
  the accepted panel between Y = 1.65 and 2.1 and force an edit to accepted
  appearance. The doorway is moved 1.8 m clear of the panel's west edge.
- **Keeps the hall's long axis.** An 18 m north-south route matches the
  room's hall proportions; the doorway centres are 18 m apart.
- **Clears fixed geometry.** 2.5 m of closed wall remains between the west
  wall's inner face (X = -7.0) and the opening (X = -4.5). The chairs sit at
  X = 4.8/6.0, Z = -6.0 and do not intersect either opening or the 1.2 m
  approach strips. The spawn at (0, 0.6, 6.6) is 3.5 m east and 2.4 m north
  of the south opening centre, so it is not in the doorway.
- **Generator-compatible.** Both sockets sit exactly on the footprint bounding
  box (X = -3.5, Z = +/-9), the generator's `layout_for()` accepts all four
  quarter turns, and the doorway centre is 3.5 m from the envelope end, above
  the 1.5 m port margin for a 2.0 m doorway. See
  `proposed/integration_check.json`.

### Rejected or deferred alternatives

| Alternative | Verdict | Reason |
|---|---|---|
| North/south at X = 0 | **rejected** | 2.1 m doorway top intersects the accepted far light panel (Y 1.65..3.55) and would require editing the accepted panel. |
| East/west at Z = -2.75 (between the windows) | possible, not recommended | Geometrically valid (3.1 m gap between window panels, 2.0 m opening leaves 0.55 m each side) but it cuts both window walls, shortens the through axis to 14 m, and needs a second variant if this one is approved. |
| Any opening read from the bright far rectangle | **rejected** | It is a source observation, not an observed opening; inferring connectivity is explicitly out of scope. |
| Sockets on the long walls where the windows are | **rejected** | Would put the doorway through a sash window and remove accepted appearance. |

## 3. Connector compatibility (geometric contract, not source connectivity)

Contract-compatible partners for a floor-0.0, 2.0 x 2.1 `level_doorway_2m_v1`
through doorway:

| Partner | Socket | Floor | Test status in catalog 0.12.0 | Generator-placeable | Note |
|---|---|---:|---|---|---|
| `video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1` | `north` | 0.0 | **tested** (#282) | yes | **pair tested headlessly in this issue** |
| same | `south` | 0.0 | untested | module yes; this socket untested | symmetric alternative, not tested |
| `video_d857abe7a94da9d1_nested_light_corridor_v2_north_south_socket_v1` | north / south | 0.0 | untested | not yet | accepted 0.12.0 metadata, but no tested socket, so `layout_usable` is false |
| `video_2671b32f256a4ee7_chevron_corridor_v2_north_south_socket_v1` | north / south | 0.0 | untested | no | no accepted metadata record for 0.12.0 |
| `video_61b91dbeb9026dc7_chevron_cross_corridor_v2_north_south_socket_v1` | north / south | 0.0 | untested | no | no accepted metadata record for 0.12.0 |
| `godot_source_textured_large_room_v1` | `hall_end` | 0.0 | **tested** (#282) | **no** | #285: 6 cm socket/footprint mismatch makes `layout_for()` refuse it |
| `godot_source_textured_large_room_hall_end_v1` | `hall_end` | -1.27 | untested | no | floor mismatch with 0.0 |
| kit rooms (`godot_early_pocket_*`, `godot_later_bay_column_bounded_v1`) | west/east/north | -1.27 | mixed | yes, on their own floor | floor mismatch with 0.0; needs a step/ramp decision, not proposed here |
| `godot_gopro_industrial_hall_south_socket_v1` | `south` | 0.0 | pair-only (#168) | not in this generator contract | doorway is `authored_direct_doorway_2.4x2.2_v1` (2.4 x 2.2), not `level_doorway_2m_v1` |
| `video_ccf9722164a0bdc8_debris_window_rock_north_socket_v1` | `north` | 0.0 | pair-only (#168) | not in this generator contract | same 2.4 x 2.2 direct doorway type |

"Compatible" above means the declared doorway contract matches (level, floor
0.0, 2.0 x 2.1). It does **not** assert source-video connectivity, a reviewed
appearance pair, or a tested status.

## 4. Pair evidence in this issue

Pair: **`wooden_verdure_north__chevron_v2_north_v1`**

- A = proposed wooden variant `north`, world floor centre (-3.5, 0, -9.0),
  normal (0, 0, -1), yaw 0, origin (0, 0, 0).
- B = accepted chevron v2 `north` socket, local floor centre (0, 0, -10),
  normal (0, 0, -1). Rotated 180 degrees, it lands at (-3.5, 0, -9.0) with
  normal (0, 0, +1); B origin (-3.5, 0, -19).
- Arithmetic: rotated B centre `(0,0,-10) -> (0,0,+10)`; origin
  `= (-3.5, -9) - (0, +10) = (-3.5, -19)`. Normals dot `-1.0`.

Headless result (`pair/mechanics/traversal.json`, exact lines in the report):
centre error 0.000001, floor delta 0.000000, normal dot -1.000000, clear sizes
`[2.0, 2.1]` both, 31/31 capsule samples clear, floor continuity worst error
0.000000, aperture open at centre and both sides, jambs and header block,
footprint overlap 0.000000 along Z (rooms abut), 7/7 exterior probes closed,
the chevron's far declared socket remains open, and the player walked both
ways on the floor. Both negative controls were rejected: mismatched yaw by the
normal assertion, 0.3 m floor offset by the floor assertion.

### What the pair evidence does not show

Appearance, lighting continuity, ceiling-height step (wooden authored clear 4.42
vs chevron authored 3.8; the chevron catalog ceiling is 3.6), scale
calibration, audio, jumping, or a reviewed doorway finish. The same authored jamb-thickness question recorded for #281 applies:
the two wall thicknesses meet at the shared plane, and no shared jamb is
authored. A capture could not be rendered in this run because the shared GPU
guard refused the render; see the report.

## 5. Operator decisions requested (none is implied by the acceptance of #287)

1. **D1 — Catalog admission of a NEW socket variant.** Admit
   `wooden-verdure-hall-v2-north-south-socket` as a separate catalog module
   `video_c9115d943f6c3fe4_wooden_verdure_hall_v2_north_south_socket_v1`
   (version 1), in a new catalog version after 0.12.0, with both sockets
   declared and **untested**, `layout_eligible: false`,
   `registration_accepted: false`, `scale_calibrated: false`. This does not
   alter or supersede the accepted v1 room.
2. **D2 — Socket design.** Approve (or amend) the two authored sockets in
   section 2: north and south at X = -3.5, floor 0.0, clear 2.0 x 2.1,
   approach 1.2, `level_doorway_2m_v1`, through.
3. **D3 — Tested pair.** Decide whether the headless
   `wooden_verdure_north__chevron_v2_north_v1` evidence counts as a tested
   pair, and therefore whether the wooden `north` socket becomes `tested` in
   a new catalog version. The `south` socket stays untested unless separately
   tested.
4. **D4 — Layout eligibility.** Decide whether this module may enter automatic
   layout. The generator reads the **accepted metadata record's**
   `eligibility.layout_eligible_derived`, not the catalog `layout_eligible`
   flag (2026-11-25 operator note). That derived flag is computed as
   `bool(tested_sockets) and metadata_status == operator_accepted`, so it
   becomes `true` automatically once D3 is recorded and D5 is accepted. In
   other words, **D3 + D5 already imply automatic placement**; declining
   automatic layout means deferring D5 (or authorising a new gate), not
   setting the catalog flag false. The catalog `layout_eligible` flag is a
   separate recorded field and can stay false even when the derived flag is
   true, as it does for the twelve 0.12.0 modules.
5. **D5 — Module metadata acceptance.** `accept-module-metadata` needs
   operator-supplied poetics: `form_role`, `rarity_tier`, `apollonian`,
   `dionysian`, style tags, surface salience and unique details. The worker can
   prepare the mechanical draft but cannot fill or accept these. No suggested
   poetics values are asserted here; they are operator content.
6. **D6 — Integration proposal (optional).** If existing committed maps are to
   be considered, `propose-integrations` is a worker step and `decide-integration`
   is operator-only. It is not on the critical path for a new seeded map.
7. **D7 — Walk review.** Walk the proposed variant and pair scenes (commands in
   `COMMANDS.md`) and the final seeded map. A capture or clean log is not
   approval.
8. **D8 — Audio and jumping stay separate.** No audio (footsteps, acoustics)
   or jump behaviour was implemented or reviewed in the accepted run, the
   variant or the pair. Nothing in this proposal approves either.

## 6. After D1–D5: map plan (worker step, not run now)

Catalog and map generator versions are different sequences: catalog is 0.12.0,
generator is gmap-0.14.0. On the index for the catalog version that contains
the admitted, accepted and tested module:

```bash
python3 godot_walk/scripts/generative_map.py generate \
  --seed <SEED> \
  --index godot_walk/room_catalog/library_index/godot_psx_room_kit-<VERSION>.json \
  --generator-version gmap-0.14.0 --large-cells --svg
python3 godot_walk/scripts/shape_room.py generate \
  --map godot_walk/room_catalog/generative_maps/<MAP>.json --mode all_walkable
python3 godot_walk/scripts/shape_room.py validate \
  --map godot_walk/room_catalog/generative_maps/<MAP>.json --mode all_walkable
godot4 --headless --path godot_walk \
  --script res://scripts/test_issue183_shape_rooms.gd -- \
  --map=res://room_catalog/generative_maps/<MAP>.json \
  --rooms=res://room_catalog/shape_rooms/<MAP>/index.json
```

`gmap_modules.MODULE_BUDGET` is `{min: 1, max: 2}`, so one map can hold this
room plus at most one other module. On the 0.12.0 index the only
**contract-compatible and generator-placeable** partner is chevron v2
(`video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1`): the other
floor-0.0 placeable modules use the 2.4 x 2.2 direct doorway type, and the
remaining 2.0 x 2.1 socket modules have no tested socket or no accepted 0.12.0
metadata. That is the same partner this issue tested headlessly. Candidate
seeds will be tried and rejected seeds reported, exactly as in #285; no seed is
promised in advance.

The generator joins a module leaf to a **generated parent cell**; it does not
reproduce the tested chevron pair. The pair record's role is to make the wooden
`north` socket `tested`, which is what `gmap_modules.usable_modules()` and
`layout_for()` require; the joint into the maze is recorded
`proposed_untested` per placement, as in #285.

`registration_accepted`, `scale_calibrated` and the catalog `layout_eligible`
flag stay false unless the operator explicitly flips them. No map, catalog
version, snapshot, index or ledger event was created in this proposal.
