# Issue #318: chain 3 on catalog 0.14.0 and the wooden-verdure hall

Date: 2026-11-27
Worker: chainlink task 318, attempt 1
Operator direction (2026-11-27): update every affected metadata chain version,
build the wooden-verdure hall chain, use the current generator, automate
evidence-based classification, preserve frozen history, represent unknown
acoustic values honestly, and commit without pushing.

## 0. Result

| Item | Before | After |
|---|---|---|
| Catalog / index | `0.14.0` | `0.14.0` (unchanged) |
| Current generator | `gmap-0.14.0` | `gmap-0.14.0` (unchanged) |
| Strict chain version | 2, bound to `0.12.0`, 12 modules | **3, bound to `0.14.0`, 13 modules** |
| Wooden-hall chain | none | profile, T6, descriptor, acoustic record and strict metadata |
| Wooden acoustic values | none | one headless probe, copied unchanged |
| Current-generator map with the wooden hall | none (seed 3210 failed in #313) | `gmap-3547-gmap-0.14.0` validated |

The wooden hall is now a first-class chain-3 module. `gmap-0.14.0` generates a
validated map containing it, and the headless walkability/shape-room test passes.
No frozen chain-1 or chain-2 file was edited. No approval was invented.

## 1. Inventory

`INVENTORY.json` records the concrete versions and every chain path.

| Layer | Current name | Version field |
|---|---|---|
| Library index | `library_index/godot_psx_room_kit-0.14.0.json` | catalog `0.14.0` |
| Snapshot | `catalog_snapshots/godot_psx_room_kit-0.14.0.json` | `9e0724d1…f9d04` |
| Source/kit profile | `module_profile_v3.json` / `<id>-v3.json` | `module-profile-0.3.0` |
| T6 overlay | `module_profile_t6_v3.json` / `<id>-t6-v3.json` | `module-profile-t6-0.3.0` |
| Surface descriptor | `module_surface_palette_v3.json` / `<id>-v3_surface_palette_v3.json` | `module-surface-palette-0.3.0` |
| Acoustic record | `module_acoustics_v0.6.0.json` | schema 6, 13 modules |
| Strict metadata | `module_metadata_v3.json` / `<id>-v3.json` | `module-metadata-1.2.0` |
| Coverage / mapping | `coverage_v0.4.0.json` / `mapping_v0.4.0.md` | `0.4.0` |

The thirteen chain-3 modules are the twelve from #311 plus
`video_c9115d943f6c3fe4_wooden_verdure_hall_v2_north_south_socket_v1`.

Nine catalog modules still have no chain-3 record. Seven have accepted `0.14.0`
poetics but were outside the #311 admitted set; two chevron socket variants have
no accepted poetics at all and are the subject of #317. They were not touched
here, and no value was inferred for them.

## 2. What was rebuilt

All writes used the sanctioned deterministic builders. Each target is a new
chain-3 name; `plan_write` refuses to overwrite different bytes.

```bash
python3 godot_walk/scripts/backfill_module_profiles.py build
python3 godot_walk/scripts/module_profile_t6.py build
python3 godot_walk/scripts/module_acoustics.py generate-v6
python3 godot_walk/scripts/module_surface_palette.py build
python3 godot_walk/scripts/module_metadata.py
```

- **Profiles** derive from the `0.14.0` accepted poetics only.
- **T6** copies the existing twelve curated drafts unchanged. Modules without a
  curated draft, including the wooden hall, use `derive_draft()`: roles and
  semantic tags come from accepted sockets and style tags, sightline from shape
  aspect, and the five mood scores from the accepted Apollonian/Dionysian axes.
  The result stays labelled `agent_proposed_draft_pending_operator_review`.
- **Acoustics 0.6.0** copies the twelve measured values from `v0.5.0` unchanged
  and adds the wooden hall's fresh probe result.
- **Descriptors** map evidence to the existing `palettes-0.3.0` registry. The
  wooden hall has no registered palette, so its four surfaces stay `null` with
  a written reason instead of borrowing an unrelated palette.
- **Strict metadata** bundles profile, T6, descriptor, acoustics and poetics for
  every module, with detached SHA-256 pins.

`module_acoustics_v5.py` now reproduces its frozen twelve-module document from
its own `0.12.0` index (`chain2_profiles()`); it no longer depends on the moving
chain-3 module list. `probe_module_acoustics_v2.gd` is byte-identical to its
committed version; the new profile-selection flag lives in
`probe_module_acoustics_v3.gd`.

## 3. Wooden-hall probe

The wooden hall had no earlier measurement. It was probed once, headless, with
the same `room_acoustic_probe.gd` (#205) method, head offset, ray count and
settle frames as #216/#308:

```bash
godot4 --headless --path godot_walk \
  --script res://scripts/probe_module_acoustics_v3.gd -- \
  --index=res://room_catalog/library_index/godot_psx_room_kit-0.14.0.json \
  --module=video_c9115d943f6c3fe4_wooden_verdure_hall_v2_north_south_socket_v1 \
  --profile-name=module_profile_v3.json \
  --output=res://evidence/2026-11-27-issue-318/module_acoustics_probe_results_wooden.json
```

Result: `ISSUE318_MODULE_ACOUSTICS modules=1`. The committed result is
`module_acoustics_probe_results_wooden.json`; the log is
`checks/probe_wooden.log`. The probe writes finite measured metrics
(`mean_distance_m`, `max_distance_m`, `ceiling_height_m`, `openness`), and the
probe-derived `room_size`, `damping`, `wet` and `predelay_msec` follow the same
committed formulas as every other module.

These are numeric probe values, not listening. `operator_listening` stays
`pending`, `absorption` stays `unknown`, and no audio was played or reviewed.
The ceiling estimate remains capped by the profile ceiling hint.

The wooden style tag `red_carpet` is not in the acoustic precedence table, so
its acoustic tag is `default` with empty evidence. This is an explicit gap, not
a guessed `carpet` mapping. Its T6 semantic tags still record `carpeted` because
that mapping is semantic, not acoustic.

## 4. Approvals and frozen history

No new operator approval receipt was written. The #318 direction requests the
version update but contains no approval comment, and the receipt schema requires
a real `chainlink_issue_comment`. The #311 receipt stays byte-identical and keeps
pinning the chain-2 files.

Consequence: chain-3 records carry only field approvals whose source path still
matches (for example the #218 lighting/scale locks). The #311 material, T6 and
acoustic approvals remain attached to their frozen chain-2 records and are not
silently transferred. This is narrower approval coverage than chain 2 and is the
honest choice under "no invented approvals". A later operator comment can
authorise a value-preserving chain-3 receipt.

All chain-1 and chain-2 profiles, T6 overlays, descriptors, acoustic sidecars,
strict records, receipts, snapshots, indexes, committed maps and ledgers remain
untouched. The only ledger changes are none: this task wrote no source events.

## 5. New current-generator map

Seed 3259 was tried first and produced a shape-room floor defect (`dp01` floor
outside its polygon). Seed 3547 is clean and mirrors #313's mix: debris first so
the shared `module_socket_closed` negative control is exercised, wooden second.

```bash
python3 godot_walk/scripts/generative_map.py generate \
  --seed 3547 \
  --index godot_walk/room_catalog/library_index/godot_psx_room_kit-0.14.0.json \
  --generator-version gmap-0.14.0 --large-cells --svg

python3 godot_walk/scripts/generative_map.py validate \
  godot_walk/room_catalog/generative_maps/gmap-3547-gmap-0.14.0.json

python3 godot_walk/scripts/shape_room.py generate \
  --map godot_walk/room_catalog/generative_maps/gmap-3547-gmap-0.14.0.json

python3 godot_walk/scripts/shape_room.py validate \
  --map godot_walk/room_catalog/generative_maps/gmap-3547-gmap-0.14.0.json \
  --mode all_walkable

timeout 480 godot4 --headless --path godot_walk \
  --script res://scripts/test_issue183_shape_rooms.gd -- \
  --map=res://room_catalog/generative_maps/gmap-3547-gmap-0.14.0.json \
  --rooms=res://room_catalog/shape_rooms/gmap-3547-gmap-0.14.0/index.json
```

| Check | Result | Receipt |
|---|---|---|
| Map validation | `{"valid": true, "errors": []}` | `checks/map_validate.json` |
| Shape-room validation | `{"valid": true, "errors": []}` | `checks/shape_room_validate.json` |
| Headless shape-room/walkability | **PASS**, exit 0 | `checks/shape_room_headless.txt` |

Map facts: seed `3547`, attempt `0`, 16 cells, schema 2, generator `gmap-0.14.0`,
modules `video_ccf9722164a0bdc8_debris_window_rock_north_socket_v1` (c12) and
`video_c9115d943f6c3fe4_wooden_verdure_hall_v2_north_south_socket_v1` (c13,
north socket). It pins the chain-3 metadata for both modules and the `0.14.0`
snapshot. Headless summary: 12 rooms, `edges_both_ways=26/26`,
`closed_blocked=2/2`, `flood_cells=14/14`, `modules=2 landed=2 open=2`,
`aperture_clear=2`, `wall_coplanar=0`, `floor_missing=0/111875`,
`joint_uncovered=0/3464`, `palette_mismatch=0`, `surface_failures=0`, and all
eleven negative controls failed as expected.

The wooden cell uses only its tested north socket. The south socket stays
untested. The joint to the generated parent is `proposed_untested`; the tested
pair certifies socket geometry, not map-graph adjacency or source-video
connectivity.

## 6. Render evidence

The shared GPU guard refused the guarded render exactly as in #313:

```
GPU preflight blocked by active GPU process(es): pid=567267 type=C command=llama-server
```

Receipt: `capture_resource_run.json` (`return_code: 125`, no images, no output
directory). The unrelated process was not stopped or signalled. The committed
SVG `gmap-3547-gmap-0.14.0.svg` is the available visual artifact. Re-run the
guard once the GPU is free.

## 7. Checks

| Check | Result | Receipt |
|---|---|---|
| `pytest -q godot_walk/scripts` | **1720 passed, 5 skipped, 94 subtests**, exit 0 | `checks/pytest_full.txt` |
| `module_chain_versions.py check` | `{"valid": true, "errors": []}` | `checks/module_chain_check.json` |
| `library_upgrade.py postcheck` | exit 0, 0 failures, 2377 seals, 0 seal problems | `checks/library_upgrade_postcheck.json` |
| `template_validate.py` | valid, 74 maps, 26 profile/T6 files | `checks/template_validate.json` |
| `register_video_sources.py validate` | valid, 13 sources | `checks/register_validate.json` |
| `module_metadata.py --check` | exit 0 | `checks/module_chain_tools.txt` |
| `module_acoustics.py check-v6` | `{"valid": true, "errors": []}` | `checks/module_chain_tools.txt` |
| `ruff check` on changed/new scripts | no new findings; remaining findings are the pre-existing baseline | `checks/ruff_scripts.txt` |

## 8. Limits

- `registration_accepted=false` and `scale_calibrated=false` everywhere.
- Audio and jumping were absent from every reviewed scene and remain unreviewed.
- No operator listening occurred; `operator_listening` stays `pending`.
- Metric scale, lighting continuity and absorption are not measured.
- The wooden hall's acoustic tag stays `default`; no palette maps to a wooden
  room in `palettes-0.3.0`.
- Nine catalog modules still have no chain-3 record; two of them are #317 work.
- The map contains the wooden room as a leaf joined to a generated parent, not
  as a wooden-to-chevron connection.
- No push. The issue stays open for review.
