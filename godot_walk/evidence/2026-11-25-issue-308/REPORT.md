# Issue 308 — measure chevron v2 and widen the template contract to twelve modules

Date: 2026-11-25
Issue: #308 (steps 1–5 of the operator direction)
Status: **worker steps complete; operator review pending.**
No operator-only stage was run and none is required: chevron v2 already exists
in the `0.11.0` index, so no catalog bump, refresh or acceptance cycle applies.

The module is now measured with the same `room_acoustic_probe.gd` (#205) sample
method as the #216 eleven-module run, and the strict
`module-metadata-1.0.0` record exists at its canonical path. The #306
`module-metadata-map-projection-0.1.0` stopgap and its reader are retired.

## 1. Scope followed

Read first: `godot_walk/evidence/2026-11-25-issue-306/REPORT.md` section 5,
`docs/LIBRARY_INDEX_UPGRADE_PROCESS.md` sections 5, 6, 9, 11, 15 and the new
section 16, and the #216/#266/#276 probe and analysis scripts.

- No `accept-kit`, `accept-module-metadata`, `decide-integration` or
  `layout_eligible` flip was run.
- No catalog, catalog snapshot, library index, committed map, map fill, map
  drawing, shape room, accepted poetics record, pin register or frozen artifact
  was edited.
- No lookup-rule change: newest accepted record for the index in use, no
  downgrade and no v1 fallback.
- New acoustics, coverage and mapping artifacts use new versions. The pinned
  `module_acoustics_v0.2.0.json`, its probe output and the #217 mapping table
  `module_surface_palette_mapping_v0.1.0.md` keep their bytes and hashes.
- The only hash-pinned file that changed is the #306 stopgap projection at the
  canonical strict path. It is replaced by the strict record, as the issue
  directs; the strict record has a new detached pin.

Index in use:
`godot_walk/room_catalog/library_index/godot_psx_room_kit-0.11.0.json`
(`e03edc67a97ae01b9383cb6ebb3f5043caa75387d0e342c43d8f504dc26c9da6`).
Snapshot:
`godot_walk/room_catalog/catalog_snapshots/godot_psx_room_kit-0.11.0.json`
(`e4b0d7319d56c0eefc80ce01a5c7289de413480f9b24cbe91f19acdf01ca9f4a`).
Module: `video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1@1`.

## 2. Acoustic probe — method

The #216 runner hard-codes the `0.5.0` index and its output file is pinned by
the `0.2.0` sidecar, so neither was edited. A new versioned runner
`godot_walk/scripts/probe_module_acoustics_v2.gd`
(`runner_version` `module-acoustics-probe-0.2.0`) adds an `--index=` argument and
a single `--module=` filter. The probe itself is the same unmodified
`godot_walk/scripts/room_acoustic_probe.gd`
(`room-acoustic-probe-#205`, SHA-256
`b882c709e814a44781f3d5bea9af1d0fbe690cdef44016ae29cb1eafeb077b24`).

Method, identical to #216:

| Setting | Value |
|---|---|
| Index | `godot_walk/room_catalog/library_index/godot_psx_room_kit-0.11.0.json` |
| Scene | `res://source_library/sources/video-102caf53423018b7/rooms/chevron-corridor-v2-north-south-socket/room.tscn` |
| Sample method | accepted footprint area centroid |
| Sample point | `[0.0, 1.10000002384186, 0.0]` world metres |
| Floor Y source | scene meta `walk_floor_y` (`0.0`) |
| Ceiling hint | `module_profile_v1.shape.ceiling_height_m` (`3.6`) |
| Head offset | 1.1 m |
| Ray fan | 12 horizontal rays, 20 m |
| Collision mask | 1 |
| Physics settle | 3 frames |
| Engine | Godot 4.6.3 stable, headless |

Command (run from the workspace root):

```
XDG_DATA_HOME=/tmp/godot-xdg-data XDG_CONFIG_HOME=/tmp/godot-xdg-config \
  godot4 --headless --path godot_walk \
  --script res://scripts/probe_module_acoustics_v2.gd -- \
  --module=video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1 \
  --index=res://room_catalog/library_index/godot_psx_room_kit-0.11.0.json \
  --output=res://evidence/2026-11-25-issue-308/module_acoustics_probe_results_chevron_v2.json
```

Output: `godot_walk/evidence/2026-11-25-issue-308/module_acoustics_probe_results_chevron_v2.json`
(SHA-256 `eaf4d166be171a146fb4c1c433f1204e45b24eb64a71c2f7279da42812259db4`),
with a detached `.sha256` pin.

### 2.1 Measured numbers

| Field | Value | Provenance |
|---|---:|---|
| `mean_distance_m` | `9.19851551453272` | measured |
| `max_distance_m` | `20.0` | measured |
| `ceiling_height_m` | `3.6` | measured, capped by the profile ceiling hint |
| `openness` | `0.0833333333333333` | measured (1/12) |
| `room_size` | `0.861694736449342` | derived by the #205 mapping |
| `damping` | `0.737844534171255` | derived by the #205 mapping |
| `wet` | `0.653475384380734` | derived by the #205 mapping |
| `predelay_msec` | `26.8178294884336` | derived by the #205 mapping |

The values are copied verbatim from the probe output into
`module_acoustics_v0.4.0.json` and then into the strict record. The up-ray
ceiling result is capped by the profile hint; it is not an uncapped ceiling
measurement.

### 2.2 Reproducibility

A second headless run to a scratch output produced a byte-identical module
record (`identical: True` under Python object comparison of the `modules`
object). Distances, ceiling and openness match exactly; the mapped reverb
parameters are deterministic from them. This is stronger than the `0.001 m` /
`0.0` / `1e-6` tolerances recorded in the sidecar.

### 2.3 Comparison with the #266 shape proxy for chevron v1

#266 could not run the probe (no accepted profile then) and derived chevron v1
enclosure values from shape metadata. The measured chevron v2 is not the same
room, but it is the same source, envelope and ceiling class, so the difference
is useful context:

| Field | #266 chevron v1 proxy | #308 chevron v2 measured |
|---|---:|---:|
| `mean_distance_m` | 8.0 | 9.19851551453272 |
| `openness` | 0.0833333333333333 | 0.0833333333333333 |
| `room_size` | 0.768211 | 0.861694736449342 |
| `damping` | 0.680316 | 0.737844534171255 |

The measured values are higher, as expected for a 20 m two-socket through
corridor whose ray fan reaches the 20 m cap. This is the reason the measured
record, not the proxy, is used for chevron v2.

## 3. Module profile, surface palette and T6 overlay

All three were produced by the existing builders after widening their module
list from eleven to twelve.

| Artifact | Path | SHA-256 |
|---|---|---|
| Module profile | `…/chevron-corridor-v2-north-south-socket/module_profile_v1.json` | `b65d6c18fb876db0e97c9aa01de40c93eef74b994374cdabef2f8eafcc79be6f` |
| Surface palette | `…/chevron-corridor-v2-north-south-socket/module_surface_palette_v1.json` | `6e14bc8717e389cd36e9fa121c9c72e60793e82b5fca5cd6ae5ba40a1846675c` |
| T6 overlay | `…/chevron-corridor-v2-north-south-socket/module_profile_t6_v1.json` | `563314c073eca75d2a46fea21287c397f2c769f6b201fef2c3424831c04fead6` |
| Strict metadata | `…/chevron-corridor-v2-north-south-socket/module_metadata.json` | `f392129af92e3dbf645d91cca6f2e7f84b8d00d34d9dcef8e85f8a81ca3bf8b7` |

Builders used: `backfill_module_profiles.build`, `module_surface_palette.run`,
`module_profile_t6.build`, `module_metadata.generate`. No accepted record was
edited; the profile points at
`module_poetics_v2.0.11.0.json`
(`c7a7ebd085955b074711c38af98dd198f6df529721ba7bff9ca3f34b78bd54fe`).

### 3.1 Profile facts

- Shape: 12 x 20 m rectilinear box, 240 m² area, 3.6 m ceiling, 864 m³ nominal.
- Exits: `north` tested with pair `chevron_v2_north__large_room_hall_end_v1`;
  `south` untested. Both `level_doorway_2m_v1`, 2.0 m clear width, 0.0 m
  elevation.
- `form_role` / `map_role`: `ground`; `circulation_role`: `branch` placeholder
  (#219).
- The #215 mechanical fields are derived; the semantic fields stay explicit
  unreviewed placeholders.

### 3.2 Surface palette finding

The accepted poetics style tags are `backrooms_corridor`, `carpet` and
`chevron_wall`. The v0.1.0 acoustic precedence in
`module_acoustics.derive_acoustic` is keyed on tags such as `carpet_floor`,
`plaster_walls` and `concrete_grey`. None of the chevron v2 tags matches, so the
measured sidecar records `acoustic: "default"` with `evidence: []` and the
surface descriptor records four explicit `null` surfaces with a bespoke reason
for each. No palette id is proposed. This is a **vocabulary mismatch in the
accepted poetics, not a probe result**; the worker did not rewrite an accepted
record to hide it. If the operator wants the yellow-carpet palette proposed,
the accepted style tag must be normalised (for example `carpet_floor`) by an
operator-owned change. The widened coverage report records the four nulls:

- `module_surface_palette_coverage_v0.2.0.json`
  (`2f7a910a785b533ac0a4521b9d0ca6e65a696371f89d252bf640e5add4e7d139`):
  12 modules, 48 surfaces, 40 resolved, 7 null, 1 bespoke, 0 unresolved.
- `module_surface_palette_mapping_v0.2.0.md`
  (`7a7b823ecb5d168a646097d3ffd60c3019c301ec8c4d7f625f3b7b10731fb728`).

The v0.1.0 report and table are untouched. The issue-217 approval receipt still
pins the v0.1.0 table, so its seal holds.

### 3.3 T6 overlay facts

- `ceiling_height_m`: 3.6, `status: measured`, citing
  `module_acoustics_probe_results_chevron_v2.json#/modules/…@1/metrics/ceiling_height_m`
  with the capped-up-ray note.
- `ceiling_kind`: `unknown` (the style tags name wallpaper and carpet, not a
  ceiling system).
- `volume_measured_m3`: `null` / `unmeasured`; no per-module volume measurement
  exists.
- Roles/mood are an agent-proposed taste draft, status
  `agent_proposed_draft_pending_operator_review`:
  `through`; semantic `chevron_wall`, `carpeted`, `twin_socket`;
  sightline `long_view`; mood tension 0.35, dread 0.30, curiosity 0.45,
  safety 0.55, anomaly 0.20; tags `repetitive`, `liminal`.

## 4. Contract widened from eleven to twelve

Documented in `docs/LIBRARY_INDEX_UPGRADE_PROCESS.md` section 16. The change
uses new files and versions only:

| Item | Before (#306) | After (#308) |
|---|---|---|
| Module profiles | 11 | 12 |
| Surface descriptors | 11 | 12 |
| T6 overlays | 11 | 12 |
| Strict `module-metadata-1.0.0` records | 11 | 12 |
| Measured acoustic modules | 11 (`v0.2.0`) | 12 (11 in `v0.2.0` + 1 in `v0.4.0`) |
| Surface coverage report | `v0.1.0` | `v0.2.0` |
| Surface mapping table | `v0.1.0` | `v0.2.0` |
| Map-template layer | strict records + projection | strict records only |

Code changes:

- `backfill_module_profiles.py` keeps `legacy_profiles()` (the frozen 0.5.0
  eleven) and adds `extension_profile()` (chevron v2 from the 0.11.0 index).
  `expected_profiles()` returns twelve. `module_acoustics_v2.py` now calls
  `legacy_profiles()` so the pinned `v0.2.0` projection still describes exactly
  eleven modules.
- `module_acoustics_v4.py` (new) builds `module_acoustics_v0.4.0.json`, an
  additive measured overlay. `module_acoustics.py` gains `generate-v4` and
  `check-v4`.
- `module_surface_palette.py` resolves acoustic records across `v0.2.0` and
  `v0.4.0`; a duplicate module key is an error. It writes the `v0.2.0` coverage
  report and mapping table.
- `module_profile_t6.py` resolves each T6 measurement to the file that carries
  it, adds the twelfth draft, and keeps the eleven records byte-identical.
- `module_metadata.py` resolves acoustics per module, builds twelve strict
  records, and removes the map-projection version, builder and reader.
- `template_module_contract.py` checks acoustics through the shared resolver.
- `template_validate.py` accepts the #308 probe output as a measured T6 citation
  source, alongside the #216 output.
- `gmap_template.consolidated_records()` reads strict records only.

Tests widened: `test_module_profiles.py`, `test_module_profile_t6.py`,
`test_module_surface_palette.py`, `test_module_metadata.py`, plus the new
`test_module_acoustics_v4.py`. `test_operator_approval_receipts.py` copies the
new overlay into its scratch checkout so descriptor rebuilds can resolve it.

## 5. Strict module metadata

The canonical file now carries `metadata_version: "module-metadata-1.0.0"`,
`module_id` chevron v2, `origin: "source_room"`, `space_kind: "enclosed"`,
`registration_accepted: false` and `scale_calibrated: false`. Its
`source_layers` are:

| Layer | Path | SHA-256 |
|---|---|---|
| profile | `…/module_profile_v1.json` | `b65d6c18…be6f` |
| descriptor | `…/module_surface_palette_v1.json` | `6e14bc87…675c` |
| t6 | `…/module_profile_t6_v1.json` | `563314c0…ead6` |
| poetics | `…/module_poetics_v2.0.11.0.json` | `c7a7ebd0…54fe` |
| acoustics | `godot_walk/room_catalog/module_acoustics_v0.4.0.json` | `b9440d55…b464` |

`gmap_template.consolidated_records()` now returns twelve records, one per
module, from strict records only. The eleven legacy records are byte-identical
to their committed bytes; only the twelfth record was created.

### 5.1 Stopgap retirement

`module-metadata-map-projection-0.1.0` and its reader
`module_metadata.projection_paths()` / `build_map_projection()` are removed.
`gmap_template` no longer merges projections. The canonical path
`…/chevron-corridor-v2-north-south-socket/module_metadata.json`, previously the
projection, now holds the strict record; its detached `.sha256` pin was
regenerated. The #306 report remains as history. Keeping the projection would
have left two record versions for one module at one path, which the newest-only
rule forbids.

## 6. Checks

### 6.1 Full test suite

Command: `python3 -m pytest -q godot_walk/scripts`

| | Before | After |
|---|---|---|
| Result | 1686 passed, 5 skipped, 94 subtests passed, 0 failed (HEAD `25fca34`, #307 §8.4) | **1698 passed, 5 skipped, 94 subtests passed, 0 failed** (311.52 s) |
| Delta | — | +12 passing tests, no failures |

Targeted run of the five affected test files: **156 passed** (61.79 s).

### 6.2 Library-upgrade postcheck

Command: `python3 godot_walk/scripts/library_upgrade.py postcheck`

| | Before | After |
|---|---|---|
| Exit code | 0 | 0 |
| Failures | 0 | 0 |
| `current` | 47 | 47 |
| `for_older_index` | 148 | 148 |
| `frozen` | 72 | 73 |
| `pinned` | 0 | 0 |
| `superseded` | 38 | 38 |
| `unbound` | 71 | 71 |
| Seal problems | 0 | 0 |

The `frozen` count rises by one because the new measured overlay has a detached
SHA-256 pin. No seal breaks: every map, receipt, ledger citation and existing
`*.sha256` file still matches.

### 6.3 Source registration

`python3 godot_walk/scripts/register_video_sources.py validate`:
`{"valid": true, "registered_count": 13}` before and after.

### 6.4 Builder checks

| Command | Result |
|---|---|
| `python3 godot_walk/scripts/backfill_module_profiles.py check` | `{"valid": true, "errors": []}` |
| `python3 godot_walk/scripts/module_profile_t6.py check` | `{"valid": true, "errors": []}` |
| `python3 godot_walk/scripts/module_surface_palette.py check` | `validated surface/palette descriptors for 12 modules` |
| `python3 godot_walk/scripts/module_acoustics.py check` | `{"valid": true, "errors": []}` |
| `python3 godot_walk/scripts/module_acoustics.py check-v2` | `{"valid": true, "errors": []}` (still 11 modules) |
| `python3 godot_walk/scripts/module_acoustics.py check-v4` | `{"valid": true, "errors": []}` |
| `python3 godot_walk/scripts/module_metadata.py --check` | `{"valid": true, "errors": []}` |
| `python3 -m ruff check` on the new and changed files | `module_acoustics_v4.py`, `module_surface_palette.py` and `template_module_contract.py` add no new finding; the remaining findings are pre-existing in code this change did not rewrite |

### 6.5 Godot reproduction

The second headless probe produced an identical module record. No operator
listening was performed; `operator_listening` stays `pending`.

## 7. What remains for the operator

No operator-only command is required to make this change valid. The following
are review items, not gates:

1. Review the measured chevron v2 numbers in section 2.1.
2. Decide the surface palette question in section 3.2: either normalise the
   accepted style tag (an operator-owned accepted-record change) or accept the
   four explicit `null` surfaces as the current mapping state.
3. Review the agent-proposed T6 role and mood draft in section 3.3.
4. Operator listening in this module is still pending, as for the other
   measured modules.
5. Absorption remains the #213 placeholder; no absorption measurement exists.

Explicitly not run, per the direction: `accept-kit`,
`accept-module-metadata`, `decide-integration`, any `layout_eligible` change,
any catalog or index bump, any push and any issue close. Issue #308 stays open.
