# Issue #313 metadata sign-off: wooden-verdure hall socket variant

Prepared for the operator on 2026-11-27. This page is the D5 request in the
#185 style. **No poetics value is chosen here.** Mechanical fields, file paths
and the exact command template only.

- Catalog: `0.14.0`, snapshot `godot_walk/room_catalog/catalog_snapshots/godot_psx_room_kit-0.14.0.json`
  (`9e0724d144cd66e43023475f028a43b1f363437802d2a62f0cc9249dd45f9d04`), library index `godot_walk/room_catalog/library_index/godot_psx_room_kit-0.14.0.json` (`1a7b73b0cd28b4b68db49fe5c5eff2492f28411c621694f4fb20e04ea51e4257`).
- `registration_accepted` = `false`, `scale_calibrated` = `false`.
- Machine form: `godot_walk/evidence/2026-11-27-issue-313-wooden-verdure-integration/proposed/sign_off_sheet.json`.
- Earlier request (unchanged): `godot_walk/evidence/2026-11-27-issue-313-wooden-verdure-integration/proposed/metadata_acceptance_request.json`.
- Regenerate this page: `python3 godot_walk/evidence/2026-11-27-issue-313-wooden-verdure-integration/proposed/build_sign_off.py`.

## 1. What is being accepted

| Item | Value |
|---|---|
| module_id | `video_c9115d943f6c3fe4_wooden_verdure_hall_v2_north_south_socket_v1` |
| catalog module version | `1` |
| variant_status | `operator_approved_sockets_north_tested_south_untested_not_layout_eligible` |
| room dir | `godot_walk/source_library/sources/video-c9115d943f6c3fe4/rooms/wooden-verdure-hall-v2-north-south-socket` |
| source video | `video-c9115d943f6c3fe4` (Backrooms - Found Footage #55, Hills of Synthetic Verdure) |
| derived draft | `godot_walk/source_library/sources/video-c9115d943f6c3fe4/rooms/wooden-verdure-hall-v2-north-south-socket/module_poetics_v1.json` (`400655eca97660e5a98e633310b606668fffb602c24f71c1dad9b405a9c52623`, `draft_mechanical`) |
| accepted v1 room (unchanged) | `godot_walk/source_library/sources/video-c9115d943f6c3fe4/rooms/wooden-verdure-hall-v1` |

Acceptance writes `module_poetics_v2.0.14.0.json` plus one
`module_metadata_accepted` ledger event, and sets `layout_eligible_derived`
to `true` because the `north` socket is tested.

It does **not** accept: metric scale, registration, audio or acoustics
(#211/#266), jumping, source-video connectivity, or general socket
interchangeability.

## 2. Field guide (condensed from `docs/GENERATIVE_MAP_METADATA_PROPOSAL.md` §3-§4)

| Field | Meaning | Range / type |
|---|---|---|
| `form_role` | `figure`: a rare, individual landmark. `ground`: repeatable background that fills most cells. | `ground` or `figure` |
| `rarity_tier` | How rare the room should read; the map samples tiers from a biased curve. Rough guide: figure ~ 2-3, ground ~ 0-1. | 0-3 |
| `apollonian` | Order: lattice regularity, symmetry, repetition. | 0-1, scored independently |
| `dionysian` | Noise: debris, occlusion, off-grid obstacles, unresolved gaps. | 0-1, scored independently |
| apollonian vs dionysian | Not opposites; a room can be high in both. Never sum them. | |
| `style_tags` | Keeps the room on-brief. Reuse `room_catalog/MATERIAL_LANGUAGE.md` roles where possible. | unique, non-empty strings |
| `surface_salience` | What the player notices first. | non-empty text |
| `unique_details[]` | Details that survive from the direct source frame rather than the panorama, as `<frame path>::<text>`. A `figure` needs at least one. | list |
| `reason` | Why the operator chose these values. | non-empty text |

Other terms: only `symbol` features (sockets, collision) may be traversable
connectors; `index` features come from direct frames, `icon` features are
resemblance only, `voids` are observed openings that are not connectors.

## 3. Mechanical facts (from the derived draft)

| Item | Value |
|---|---|
| primitive | `box`, shape stage 0, rectilinear true |
| footprint | 14.0 m x 18.0 m, area 252.0 m2 |
| ceiling height | 4.42 m (authored; the chevron partner ceiling is lower) |
| symmetry / convexity | D2 / 1.00, 4 vertices |
| floor elevation | 0.00 m |
| tested sockets | north (pair below) |
| untested sockets | south |
| port slots | 2 ([7.0, 0.0], [-7.0, 0.0]), proposal only |
| void openings | 0 |
| features | 8 (collision 1, socket 2, surface 5) |
| signs | icon 5, symbol 3 |
| translation chain | the draft records direct frame -> godot room; the accepted v1 lineage used the Hunyuan attempt-002 panorama (512x256) as a broad layout reference only, and fine appearance uses direct crops |

Sockets:

| Socket | Floor centre (x,z) | Outward normal (x,z) | Clear (m) | Approach (m) | Compatibility | Test status |
|---|---|---|---|---|---|---|
| `north` | (-3.5, -9.0) | (0.0, -1.0) | 2.0 x 2.1 | 1.2 | level_doorway_2m_v1 | **tested** |
| `south` | (-3.5, 9.0) | (0.0, 1.0) | 2.0 x 2.1 | 1.2 | level_doorway_2m_v1 | **untested** |

Tested pairs:

- `wooden_verdure_north__chevron_v2_north_v1`: `operator_approved_tested_pair`; operator approval issue 313 comment 733 (2026-11-27). Scope: This exact socket pair and placement only. It does not approve arbitrary placements, general socket interchangeability, layout eligibility, registration or scale calibration.

## 4. Evidence to look at

- Selected seed frame (direct source): `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-a/frame_3357.png` (`b1846b7aff1252e93130d388f75e7fd3b017b8d141d70fb5936763137e96b2b8`)
- Hunyuan panorama: `godot_walk/source_library/sources/video-c9115d943f6c3fe4/hunyuan/attempt-002/panorama/panorama.png`
- Accepted v1 room captures: `godot_walk/source_library/sources/video-c9115d943f6c3fe4/rooms/wooden-verdure-hall-v1/captures/`
  (`spawn_toward_far_wall.png`, `window_wall.png`, `chairs_corner.png`,
  `slat_ceiling.png`)
- Admitted variant scene: `res://source_library/sources/video-c9115d943f6c3fe4/rooms/wooden-verdure-hall-v2-north-south-socket/room.tscn`
- Reviewed pair scene: `godot_walk/evidence/2026-11-27-issue-313-wooden-verdure-integration/pair/pair_scene.tscn`
- Render evidence for the variant is **absent**: the shared GPU guard refused
  the capture while `llama-server` (pid 567267) held the GPU. The operator
  walked both scenes in person instead.

## 5. Candidate unique-detail frames (36)

All are committed direct-source frames under `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/`. Paths are
repo-relative, which is what `--unique-detail` requires. A `figure` needs at
least one.

- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-a/frame_0289.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-a/frame_0672.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-a/frame_1056.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-a/frame_1439.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-a/frame_1823.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-a/frame_2206.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-a/frame_2590.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-a/frame_2974.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-a/frame_3357.png`  (the selected seed frame)
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-a/frame_3741.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-a/frame_4124.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-a/frame_4508.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-b/frame_4891.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-b/frame_5275.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-b/frame_5658.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-b/frame_6042.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-b/frame_6426.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-b/frame_6809.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-b/frame_7193.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-b/frame_7576.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-b/frame_7960.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-b/frame_8343.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-b/frame_8727.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-b/frame_9110.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-c/frame_10261.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-c/frame_10645.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-c/frame_11028.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-c/frame_11412.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-c/frame_11795.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-c/frame_12179.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-c/frame_12562.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-c/frame_12946.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-c/frame_13330.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-c/frame_13713.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-c/frame_9494.png`
- `godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-c/frame_9878.png`

## 6. Sign-off fields (operator only)

| Field | Value (operator) |
|---|---|
| `form_role` | |
| `rarity_tier` | |
| `apollonian` | |
| `dionysian` | |
| `style_tags` | |
| `surface_salience` | |
| `unique_details` | |
| `reason` | |

## 7. Exact command

The script refuses to run until every value is supplied and `APPLY=1` is set.
It prints the command and exits otherwise.

```bash
cd /mnt/sharedOs/backrooms-workspace
FORM_ROLE=... RARITY_TIER=... APOLLONIAN=... DIONYSIAN=... \
STYLE_TAGS='tag_one,tag_two' SURFACE_SALIENCE='...' \
UNIQUE_DETAILS='godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/issue171-16s-a/frame_3357.png::detail text' REASON='...' APPLY=1 \
  bash godot_walk/evidence/2026-11-27-issue-313-wooden-verdure-integration/proposed/accept_module_metadata.sh
```

Raw command template:

```bash
python3 godot_walk/scripts/source_ingestion_runner.py accept-module-metadata video-c9115d943f6c3fe4 \
  --room-id wooden-verdure-hall-v2-north-south-socket --form-role <ground|figure> --rarity-tier <0..3> \
  --apollonian <0..1> --dionysian <0..1> --style-tag <tag> [--style-tag <tag>] \
  --surface-salience '<text>' --unique-detail '<frame path>::<text>' \
  --reason '<operator reason>'
```

## 8. What still blocks a seeded map

Acceptance alone cannot produce a map. On the current `godot_walk/room_catalog/library_index/godot_psx_room_kit-0.14.0.json` index,
**0 of 22 modules are layout-usable** because no
accepted metadata record is bound to this catalog version. The generator
(`gmap_library.load_library` -> `gmap_modules.usable_modules`) therefore finds
no placeable module, including the chevron v2 partner.

Two independent operator decisions are needed after (or with) the poetics:

1. Poetics acceptance on this page (D5).
2. Library-index bump handling (#291): approve the 118 candidate pins in
   `godot_walk/evidence/2026-11-27-issue-313-wooden-verdure-integration/proposed/library_index_pin_candidates.json` (`approved_by: operator`), or run the accept-metadata cycle for
   the new index. A worker may not approve a pin, and per #291 decision (c) a
   refresh is one issue per bump, not per room.

When both are done, the map steps are in `godot_walk/evidence/2026-11-27-issue-313-wooden-verdure-integration/COMMANDS.md` §4 step 12
and `godot_walk/evidence/2026-11-27-issue-313-wooden-verdure-integration/SOCKET_AND_PAIR_PROPOSAL.md` §6, on the `0.14.0`
index.
