# Issue #313 — wooden-verdure-hall: preparation for generated maze layouts

Date: 2026-11-27
Issue: #313 (parent #265; related #171, #287)
Status: **operator approved on 2026-11-27 (issue 313 comment 733); the socket
variant is admitted as catalog 0.13.0 and the wooden north / chevron v2 north
pair is recorded tested in catalog 0.14.0. Module-metadata acceptance (D5) is
still operator-only, so `layout_eligible_derived` stays false and no seeded map
was generated.** Render captures were refused by the shared GPU guard; the
operator walked both scenes in person instead. See sections 13 and 14 for the
post-approval record.

## 0. What was read first

- #313, #171, #265, #287 and the decisions recorded in each; the current source
  ledger (`events.jsonl`, 21 events); `catalog.json` 0.12.0; the 0.12.0 library
  index and snapshot; the accepted #171 records; the #275/#277/#278/#279 socket
  variants, #281/#283 pair evidence, #282 tested-pair admission and #285 seeded
  maps.
- `docs/GENERATIVE_MAP_METADATA_PROPOSAL.md`, the catalog/index workflow in
  `docs/LIBRARY_INDEX_UPGRADE_PROCESS.md`, and the existing runner stages
  (`reconcile-historical`, `derive-module-metadata`, `accept-module-metadata`,
  `refresh-module-metadata`, `propose-integrations`, `decide-integration`).

## 1. Frozen state verified before the approval (unchanged since)

| Item | Value |
|---|---|
| `operator_review.json` | `f58e58b4e760407f832853ed143cb81d5310a439f4e021821cfa5845e4d745c2` |
| `adaptation_standalone_accepted_v1.json` | `a15eb8f1e1cab906e6ed2ebb2ec2c9c40dab91e6fbd5be6ff2bcb8ddbdcb192d` |
| `adaptation_candidate.json` | `abbde98db72397e36585b030592717abb95920a19233ae378384042f43725e63` |
| accepted `room.gd` / `room.tscn` | `3d6c2b45739aff9b77893a51d76354f0a671c685a2ed85d1cefadf9379fdd566` / `ccff1b369d587d677d2bbdb6762beae4ed2503d1df2d1194cdda35c70f6d48a6` |
| accepted `test_room.gd` / receipt | `c3a6cc94db38919b8f7c2e62443dc00dcab909670c41a7d9a1de50e4eefe6ce4` / `f80a04da50a0a117f0f9de2f1d9d3e672c37f25c0d69932f3f4dbae2a5cfec50` |
| `events.jsonl` | `de1f01258373a41bf88654c0062d15f83a7d56a2a3a0e3416fd1f6ac3be1cb26`, **21 events** |
| catalog | 0.12.0, 18 top-level modules + the nested `source_video_adaptations` rooms; **no wooden-verdure entry**; `registration_accepted=false`, `scale_calibrated=false` |
| 0.12.0 index | 21 modules, snapshot/index hashes unchanged; **no wooden-verdure entry** |

`git status` shows only the new evidence folder; no tracked file changed. The
accepted room, its records, the catalog, snapshots, index, ledger and all
hash-pinned files were read only.

## 2. What was produced

| Artifact | Purpose |
|---|---|
| `SOCKET_AND_PAIR_PROPOSAL.md` | operator-facing socket design, rejected alternatives, compatibility table, headless pair evidence, decisions D1–D8 |
| `COMMANDS.md` | reproduce checks, walk commands, capture command, exact sanctioned workflow after each decision |
| `socket_variant/room.gd`, `room.tscn` | proposed two-socket through variant that extends the accepted room and overrides only the four perimeter boundaries |
| `socket_variant/test_room.gd`, `standalone_test_result.json` | headless standalone walkability, aperture and negative-control checks |
| `pair/pair_scene.gd`, `pair_scene.tscn` | isolated pair assembly (variant + chevron v2), nothing edited |
| `pair/test_pair.gd`, `pair/mechanics/traversal.json` | headless pair geometry, clearance, traversal and two negative controls |
| `proposed/proposed_catalog_module.json` | the catalog module entry that would be appended after D1/D2, with `candidate_identity` explicitly pending |
| `proposed/check_proposed_integration.py` | runs the sanctioned deriver's pure functions and the generator's `layout_for`/`landing` on the proposal |
| `proposed/derived_metadata_fields.preview.json`, `integration_check.json` | derived shape/ports/features/voids/layers preview, four layout rotations, pair arithmetic |
| `capture_issue313.gd`, `run_capture_guarded.py`, `capture_resource_run.json` | guarded render setup and the honest blocked receipt |

The variant is under `evidence/` on purpose: the accepted room stays untouched
and no unadmitted room folder appears in the source library. Promotion into
`rooms/wooden-verdure-hall-v2-north-south-socket/` is the first sanctioned step
after D1/D2 (`COMMANDS.md` §4).

## 3. Socket design in one paragraph

Two authored through sockets on the short walls at **X = -3.5**, `north`
`(-3.5, 0, -9)` normal `(0,0,-1)` and `south` `(-3.5, 0, +9)` normal
`(0,0,+1)`, floor 0.0, clear 2.0 x 2.1, approach 1.2, `level_doorway_2m_v1`.
The offset clears the accepted far light panel (X = -0.7..0.7, Y = 1.65..3.55)
by 1.8 m, keeps 2.5 m of closed wall from the west wall, misses the two chair
colliders, and puts both sockets exactly on the footprint bbox so the generator
accepts all four rotations. No source-video opening is claimed; the bright far
rectangle remains a closed wall with its accepted panel.

## 4. Standalone variant test — exact lines

Command:

```bash
godot4 --headless --path godot_walk \
  --script res://evidence/2026-11-27-issue-313-wooden-verdure-integration/socket_variant/test_room.gd
```

```
ACCEPTED_EVIDENCE_PRESERVED windows=6 chairs=2 far_panel=true sockets=2
SOCKET_APERTURE north_open=true south_open=true header_blocks=true jamb_blocks=true clear=2.0x2.1
OBSERVED_PANEL_WALL_CLOSED true
CLOSED_PERIMETER west=true east=true south=true chair_collision=true
WALK_NORTH_THROUGH x=-3.500 z=-11.667 crossed=true
WALK_SOUTH_THROUGH x=-3.500 z=11.667 crossed=true
WALK_INSIDE_AND_BACK x=-0.000 z=6.600 on_floor=true
NEGATIVE_FLOOR_AND_BOUNDARY_REJECTED true
SAFE_SPAWN_RESET true
ISSUE313_WOODEN_VERDURE_SOCKET_VARIANT_TESTS_PASSED
```

The `OBSERVED_PANEL_WALL_CLOSED` line is the control that distinguishes the
authored doorway from the observed bright rectangle: the north wall at X = 0
is blocked at both walking height and panel height.

## 5. Pair test — exact lines

Pair `wooden_verdure_north__chevron_v2_north_v1`: A = proposed variant `north`
at origin (0,0,0), yaw 0; B = accepted chevron v2 `north` at origin
(-3.5, 0, -19), yaw 180. Rotated B socket centre `(0,0,-10) -> (0,0,+10)`;
origin `(-3.5,-9) - (0,+10) = (-3.5,-19)`; normals dot `-1`.

Command:

```bash
godot4 --headless --path godot_walk \
  --script res://evidence/2026-11-27-issue-313-wooden-verdure-integration/pair/test_pair.gd
```

```
NOMINAL_PAIR_CENTER_XZ_ERROR 0.000001
NOMINAL_PAIR_FLOOR_DELTA 0.000000
NOMINAL_PAIR_NORMAL_DOT -1.000000
NOMINAL_PAIR_CLEAR_SIZE [2.0, 2.1] vs [2.0, 2.1]
DOORWAY_CAPSULE_SAMPLES_CLEAR 31/31
FLOOR_CONTINUITY_SUPPORTED true worst_abs_error=0.000000
APERTURE_CENTER_OPEN true BOTH_SIDES_OPEN true JAMB_BLOCKS true HEADER_BLOCKS true
FOOTPRINT_OVERLAP_X 9.500000 OVERLAP_Z 0.000000 NO_OVERLAP true
EXTERIOR_BOUNDARIES_CLOSED 7/7 DECLARED_CHEVRON_FAR_OPEN true
TRAVERSAL_CHEVRON_TO_WOODEN x=-3.500000 y=0.600000 z=-2.000011 on_floor=true
TRAVERSAL_WOODEN_TO_CHEVRON x=-3.500000 y=0.600000 z=-14.000000 on_floor=true
TRAVERSAL_RESET x=-3.500000 y=0.600000 z=-14.000000
NEGATIVE_MISMATCHED_YAW_REJECTED normal_dot=1.000000 errors=["socket normals do not oppose (dot=1.000000)"]
NEGATIVE_FLOOR_OFFSET_REJECTED floor_delta=0.300000 errors=["connector floor elevations differ (delta=0.300000)"]
ISSUE313_CONNECTOR_PAIR_TESTS_PASSED
```

A clean re-run with `--report=/tmp/opencode/i313_pair_rerun.json` reproduced
the committed `result_lines` and `failures` byte-for-byte. The pair evidence
shows mechanical fit only: not appearance, lighting, the 4.42-to-3.8 authored
ceiling step (chevron catalog ceiling 3.6), scale, audio or jumping. The
chevron's far socket is a declared, unconnected opening, not a leak.

## 6. Proposed catalog/metadata/layout check

`proposed/check_proposed_integration.py` output:

```
PROPOSED_LAYOUT_ROTATIONS {... all four quarter turns accepted; cell sizes 14x18 / 18x14; socket_rel (3.5,0), (18,3.5), (10.5,18), (0,10.5) ...}
PROPOSED_PAIR_ORIGIN [-3.5, -19.0] NORMAL_DOT -1.0
PROPOSED_METADATA_SCHEMA_VALID true
ISSUE313_PROPOSAL_CHECKS_PASSED
```

Two generator-level facts matter to the operator:

- The socket centre is 3.5 m from the rotated envelope end; the generator's
  port margin for a 2.0 m doorway is 1.5 m.
- On the current 0.12.0 index the only contract-compatible **and**
  generator-placeable partner is chevron v2. The other floor-0.0 placeable
  modules use `authored_direct_doorway_2.4x2.2_v1`, and the remaining 2.0 x 2.1
  socket modules have no tested socket or no accepted 0.12.0 metadata.

No catalog, index, snapshot, ledger event or map was written by this check.

## 7. Render evidence: blocked by the shared GPU guard

The guarded capture ran exactly once and was refused before Godot started:

```
GPU preflight blocked by active GPU process(es): pid=567267 type=C command=llama-server
```

`capture_resource_run.json`: `return_code: 125`, `timed_out: false`,
`elapsed_seconds: 0.105`, no output directory and no PNG. The process is an
unrelated long-running `llama-server` on the shared workstation; it was not
stopped or signalled. Re-run `COMMANDS.md` §2 once the GPU is free (delete the
blocked receipt first). Until then the visual review is the operator walk in
`COMMANDS.md` §3.

## 8. Decisions and their state after 2026-11-27

| Decision | State |
|---|---|
| D1 catalog admission | **done**: admitted as a separate module in catalog 0.13.0 (comment 733). The accepted v1 room is unchanged. |
| D2 socket design | **done**: the operator walked and approved the exact proposed variant (comment 733). |
| D3 tested pair | **done**: catalog 0.14.0 records `wooden_verdure_north__chevron_v2_north_v1` as tested; wooden `north` is tested, `south` stays untested. |
| D4 layout eligibility | **pending by construction**: the generator reads the accepted metadata record's `layout_eligible_derived`, which is false until D5. The catalog `layout_eligible` flag stays false. |
| D5 metadata acceptance | **pending: operator-only.** A concrete request is in `proposed/metadata_acceptance_request.json`; no poetics value was invented. |
| D6 integration proposal | not requested by comment 733; not run. |
| D7 walk review | **done**: the operator walked both scenes and approved them (comment 733). |
| D8 audio and jumping | **unchanged**: neither was implemented or reviewed; nothing here approves either. |

`registration_accepted=false` and `scale_calibrated=false` everywhere. No push,
no issue close.

## 9. Audio and jumping stay separate

No audio (footsteps, acoustics, #266) and no jump behaviour was implemented or
reviewed in the accepted v1 run, the proposed variant or the pair. The operator's
2026-11-19 note is explicit that neither was working in any of those runs. No
approval here covers either; the #266 audition still needs a scene that plays
audio.

## 10. Checks run

| Command | Result |
|---|---|
| variant headless test | exit 0, `ISSUE313_WOODEN_VERDURE_SOCKET_VARIANT_TESTS_PASSED` |
| pair headless test (clean rerun to `/tmp`) | exit 0, `ISSUE313_CONNECTOR_PAIR_TESTS_PASSED`, identical result lines |
| `python3 …/proposed/check_proposed_integration.py` | exit 0, `ISSUE313_PROPOSAL_CHECKS_PASSED` |
| `python3 godot_walk/scripts/register_video_sources.py validate` | `{"valid": true, "registered_count": 13}` |
| `python3 godot_walk/scripts/template_validate.py` | `{"valid": true, "source_manifests": 46, "module_profiles": 24, "generative_maps": 72, "errors": []}` |
| `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0, 0 failures, 2129 seals checked, 0 problems, `decision_event_coverage: true` |
| `python3 -m pytest -q godot_walk/scripts` | see §11 |
| guarded render | blocked by the GPU guard (§7); no images |

## 11. Full test suite

`python3 -m pytest -q godot_walk/scripts`:

```
1707 passed, 5 skipped, 94 subtests passed in 308.37s (0:05:08)
```

exit 0, no failure. This matches the #285 baseline (1707 passed, 5 skipped,
94 subtests passed); the new files are evidence only and no test was changed.

## 12. Files added in the preparation commit 53aa978 (SHA-256 at that commit)

The three documents below were edited on 2026-11-27 to record the approval, so
their current hashes differ; §13 lists the post-approval artifacts.

| File | SHA-256 |
|---|---|
| `SOCKET_AND_PAIR_PROPOSAL.md` | `1baca6c15bcce81c9c6f1d8a661654ce55147a73c2451d82a43fdf52b015c7c6` |
| `COMMANDS.md` | `354d1de32cdcbe79797f71edb2474baa5785e5ef22d724fc3c0f644ad9e45f81` |
| `socket_variant/room.gd` | `242265e82e4f029ab00d81f5e1719d36dee9c874b2954765e3acd1eccb6eda23` |
| `socket_variant/room.tscn` | `c937e611d96d469ab9bb0ea8c561f9c912be23a8b0ca346ab32d4332024a3bd6` |
| `socket_variant/test_room.gd` | `0415620c9e9f8a3cfdd297a610a1de6a46428fdf6ee66b05e15ff26ed9fd2c1a` |
| `socket_variant/standalone_test_result.json` | `af0684294a8b3aba4f4f4a570f7c386d08c10de748a347ccf502292a80104236` |
| `pair/pair_scene.gd` | `2ddfcc21375fde5534f3949dfc541befa909234c11334b99442fc67d7c08c156` |
| `pair/pair_scene.tscn` | `9406c62c910ed5f3bf0d0c1f4b8809b927647c7c537cd1516fd22fc39204e4b8` |
| `pair/test_pair.gd` | `4863c3f8865e0da8c8e90a37320b631ec642f691fa1dd98e1ebb702b40d713da` |
| `pair/mechanics/traversal.json` | `0af50d7dc54a39c403984c8452b916bce542f5ce21faa07fd617de02db6be6ae` |
| `proposed/proposed_catalog_module.json` | `78cb41033dfd2d6f44faa8673720e9c2fe35f47e07fef16bafde5ad14e548f83` |
| `proposed/check_proposed_integration.py` | `1eee571455c6be327cb697ab8d7ff62dd0fc342203be276ee56764ba950a96e6` |
| `proposed/derived_metadata_fields.preview.json` | `7c69eb6e134812cb92da21059e6beebdf87cfe32400cab95f65e75ed30ee3498` |
| `proposed/integration_check.json` | `37e3c703daab4c70457ebd01b8ac82e99b93b3d6ac2bb035c653a9fa70c83a27` |
| `capture_issue313.gd` | `55e681a3e3642fc9b6aa07a57241bc0a906ec8cca18abf21a4d2bbe69c0f0a54` |
| `run_capture_guarded.py` | `2416a931bdf3edf30076a2acad71344704cfefd4dddc866de9b6ff426afc94a8` |
| `capture_resource_run.json` | `cff2d430e1a5429fbf037d201f3ffd637c8daa6ea3968b5d0adbc249d9c4ce6a` |

## 13. Post-approval implementation (2026-11-27)

Operator authorisation: issue 313 comment 733, "both scenes look great, I
approve both", read as approval of the exact variant scene and the exact pair
scene, and of nothing else.

### 13.1 Promoted room (new files only)

`godot_walk/source_library/sources/video-c9115d943f6c3fe4/rooms/wooden-verdure-hall-v2-north-south-socket/`:

| File | Role |
|---|---|
| `room.gd` | the reviewed variant script; geometry and collision identical to `socket_variant/room.gd`. Comment and metadata strings name the approval; `operator_approved` stays `false` because the base script resets it and the decision record owns approval. |
| `room.tscn` | the reviewed scene, moved to this folder (script path updated only). |
| `test_room.gd` | the reviewed standalone harness with local paths; receipt name is `standalone_test_receipt.json`. |
| `standalone_test_receipt.json` | this run's receipt: `ISSUE313_WOODEN_VERDURE_SOCKET_VARIANT_TESTS_PASSED`. |
| `adaptation_catalog_v1.json` | v3 reference record derived from the accepted v1 record: new id, scene, sockets, boundary node names, authored doorway policies; bound to the 0.12.0 predecessor snapshot. `candidate_identity = d799ab5177ea188b4927229dfe2f4709f174da9fad8e1dc20e98c0e7aea8185e`. |
| `catalog_admission_decision.json` | accepted admission decision citing comment 733; module id/version, 0.13.0 snapshot path and hash, both flags false. |
| `module_poetics_v1.json` | mechanical draft from `derive-module-metadata` on the 0.14.0 index: north tested, south untested, `layout_eligible_derived: false`, empty operator poetics. |

The accepted `wooden-verdure-hall-v1` room, its `operator_review.json`, its
accepted adaptation, its tests and receipts were not edited. The evidence copy
of the reviewed proposal stays byte-identical.

### 13.2 Catalog versions (append-only)

- `0.13.0`: appends
  `video_c9115d943f6c3fe4_wooden_verdure_hall_v2_north_south_socket_v1`
  (two operator-approved authored sockets, both untested, `layout_eligible:
  false`, both flags false). New immutable snapshot
  `catalog_snapshots/godot_psx_room_kit-0.13.0.json` (byte copy) and new library
  index. 19 top-level modules, 22 indexed modules.
- `0.14.0`: appends the pair
  `wooden_verdure_north__chevron_v2_north_v1` (`from` wooden `north` origin
  `[0,0,0]` yaw 0, `to` chevron v2 `north` origin `[-3.5,0,-19]` yaw 180),
  flips only wooden `north` to `tested` and lists the pair in both north
  sockets' `tested_connectors`. New snapshot and index. 4 connector pairs in the
  index.
- Source library: `register_source_room.py` wrote
  `source_manifest-v4.json` (`manifest_sha256
  33bbffb00a2d7e5b8008de0c421dad0553c9aefd0049b015bf53d775bc512da3`);
  `reconcile-historical` appended ledger sequence 22 citing the admission
  decision; `derive-module-metadata` appended sequence 23. No event was written
  by hand.
- Pair decision record:
  `evidence/2026-11-27-issue-313-wooden-verdure-integration/catalog_pair_admission_decision.json`,
  bound to the 0.14.0 snapshot and index and to the pair evidence artifacts.
- Operator decision narrative: `ADMISSION_AND_PAIR_RECORD.md` in this folder.

### 13.3 Frozen records and flags

- Accepted v1 hashes unchanged: `operator_review.json`
  `f58e58b4e760407f832853ed143cb81d5310a439f4e021821cfa5845e4d745c2`,
  `adaptation_standalone_accepted_v1.json`
  `a15eb8f1e1cab906e6ed2ebb2ec2c9c40dab91e6fbd5be6ff2bcb8ddbdcb192d`.
- No existing snapshot, index, catalog entry, map or hash-pinned file was
  edited; only new versions and new files were added.
- `registration_accepted=false` and `scale_calibrated=false` at the catalog top
  level, in both decision records, in the adaptation and in the draft.

### 13.4 Post-approval artifact hashes

| File | SHA-256 |
|---|---|
| `godot_walk/source_library/sources/video-c9115d943f6c3fe4/rooms/wooden-verdure-hall-v2-north-south-socket/room.gd` | `7b050d62f00d9dd622bd54d93899f3a19fe96c77dc705c488186648796f49d84` |
| `godot_walk/source_library/sources/video-c9115d943f6c3fe4/rooms/wooden-verdure-hall-v2-north-south-socket/room.tscn` | `a56da88988511264fbaae3e30174ee3a04fefcf883f4dfd3b176143d199272be` |
| `godot_walk/source_library/sources/video-c9115d943f6c3fe4/rooms/wooden-verdure-hall-v2-north-south-socket/test_room.gd` | `7e78fbfdaed9b09e6e2d8179ab114824ff0acd7a1e4adfe5538f6fea369c1355` |
| `godot_walk/source_library/sources/video-c9115d943f6c3fe4/rooms/wooden-verdure-hall-v2-north-south-socket/standalone_test_receipt.json` | `37eea929ae731eb8ff2fa065757e9d1731bf6db718a81e76d4533a7358a1cb77` |
| `godot_walk/source_library/sources/video-c9115d943f6c3fe4/rooms/wooden-verdure-hall-v2-north-south-socket/adaptation_catalog_v1.json` | `efc63cadf2534df0b0df350e7830cf95d3cbdf14331ff0915630438bbbaabd3d` |
| `godot_walk/source_library/sources/video-c9115d943f6c3fe4/rooms/wooden-verdure-hall-v2-north-south-socket/catalog_admission_decision.json` | `7e7eae7a76454f3125b402c429fe0616ee65bafe40a320fa082dcf867b621533` |
| `godot_walk/source_library/sources/video-c9115d943f6c3fe4/rooms/wooden-verdure-hall-v2-north-south-socket/module_poetics_v1.json` | `400655eca97660e5a98e633310b606668fffb602c24f71c1dad9b405a9c52623` |
| `godot_walk/source_library/sources/video-c9115d943f6c3fe4/source_manifest-v4.json` | `33bbffb00a2d7e5b8008de0c421dad0553c9aefd0049b015bf53d775bc512da3` |
| `godot_walk/room_catalog/catalog_snapshots/godot_psx_room_kit-0.13.0.json` | `d7e08e63af5b546decae5d8058c61b4ad54721f1c1480e7f852a969a70414244` |
| `godot_walk/room_catalog/catalog_snapshots/godot_psx_room_kit-0.14.0.json` | `9e0724d144cd66e43023475f028a43b1f363437802d2a62f0cc9249dd45f9d04` |
| `godot_walk/room_catalog/library_index/godot_psx_room_kit-0.13.0.json` | `ed4dc9b309aa32cf525e42a0c5441631c180c56a87e8590b31f58c34e989ffb0` |
| `godot_walk/room_catalog/library_index/godot_psx_room_kit-0.14.0.json` | `1a7b73b0cd28b4b68db49fe5c5eff2492f28411c621694f4fb20e04ea51e4257` |
| `godot_walk/evidence/2026-11-27-issue-313-wooden-verdure-integration/ADMISSION_AND_PAIR_RECORD.md` | `6d8a738fa3b63b997fd3d2d335ab7966e1898bd1331fc3e99cca2f3a5ffc11e5` |
| `godot_walk/evidence/2026-11-27-issue-313-wooden-verdure-integration/catalog_pair_admission_decision.json` | `fe3cee909dff0f58f4e4a4442acaba325ce3e27e167cbedcdba9ce224885cfe3` |
| `godot_walk/evidence/2026-11-27-issue-313-wooden-verdure-integration/proposed/metadata_acceptance_request.json` | `5b442728130a62baea0da002279746da3fd7e68da3116f1fab22f32d0365879b` |
| `godot_walk/evidence/2026-11-27-issue-313-wooden-verdure-integration/proposed/library_index_pin_candidates.json` | `45bb0b8f5360e9089dccadf15f17b2cbf6460ea14effd2ec5fae7dc89415479e` |

## 14. Module metadata, map status and the postcheck decision

### 14.1 Why no seeded map was generated

`gmap_library.load_library()` resolves the newest **operator-accepted** metadata
record. For this module the lookup returns:

```
layout_usable False
reason: no accepted metadata record for catalog version 0.14.0
        (no fallback to an older version or the v1 draft)
```

`gmap_modules.layout_for()` still accepts the geometry and the tested `north`
socket in all four quarter turns (cell 14x18 / 18x14; socket 3.5 m from the
envelope end). `usable_modules()` excludes the room only because D5 has not run.
Therefore `generate`/`shape_room` could not produce a valid map containing the
room, and none was generated or committed. `proposed/metadata_acceptance_request.json`
lists the exact operator fields, the mechanical facts and the ready command;
it asserts no poetics value.

### 14.2 Library-index bump consequence (operator decision needed)

The two catalog versions make the current library index 0.14.0. Every derived
metadata artifact bound to the 0.12.0 index is now stale, exactly as the
#291 process predicts. `library_upgrade.py postcheck`:

```
118 stale artifacts, 0 seal problems (2132 seals checked), exit 1
  source_derived_draft        45
  source_accepted_metadata    37
  kit_accepted_metadata       18
  kit_derived_draft           18
```

`module_poetics.py validate --index ...-0.14.0.json` reports `draft_count 22`
and 42 errors, all on the older unversioned drafts (none on the new draft).
The process (`docs/LIBRARY_INDEX_UPGRADE_PROCESS.md` §4.2, §5) leaves two
operator choices: approve pins that keep old artifacts bound to their index, or
run the operator `accept-module-metadata` cycle for the new index. Pins are
operator-only (`approved_by: operator`), so no pin was added and no ledger of an
unrelated source was rewritten by this issue. All 118 candidates, with the
artifact hash and the older index hash each pin must cite, are prepared in
`proposed/library_index_pin_candidates.json`; it is explicitly a candidate list
and not the live register. `pytest` is green apart from this documented class;
see §15.

## 15. Checks after the implementation

| Command | Result |
|---|---|
| promoted standalone test | exit 0, `ISSUE313_WOODEN_VERDURE_SOCKET_VARIANT_TESTS_PASSED` |
| pair test re-run (`--report` to a temp file) | exit 0, `ISSUE313_CONNECTOR_PAIR_TESTS_PASSED`, same result lines |
| `register_video_sources.py validate` | `{"valid": true, "registered_count": 13}` |
| `template_validate.py` | `{"valid": true, "source_manifests": 47, "module_profiles": 24, "generative_maps": 72, "errors": []}` |
| `library_upgrade.py postcheck` | exit 1: 118 stale derived/accepted metadata artifacts after the bump; 0 seal problems (§14.2) |
| `module_poetics.py validate --index …0.14.0.json` | 22 drafts, 42 errors, all pre-existing drafts bound to older indices; the new draft is clean |
| `pytest -q godot_walk/scripts` | 1706 passed, 5 skipped, 94 subtests passed, 1 failed; the failure was a hard-coded `source_manifest-v3` assertion, updated to accept any v3+ successor, after which that file passed 12/12 and the full suite was re-run (§15.1). |

### 15.1 Full suite after the test fix

```
1707 passed, 5 skipped, 94 subtests passed in 310.41s (0:05:10), exit 0
```

`godot_walk/scripts/test_template_batch_ingest.py::test_v3_manifest_is_readable_by_the_runner_and_seed_review`
now accepts any `source_manifest-v<N>.json` with N >= 3, because the admitted
room advanced this source from v3 to v4. The test's assertions about the
runner, seed-review reader and extraction identity are unchanged.

## 17. Second pass 2026-11-27: metadata sign-off prepared (no values chosen)

The operator approved the two scenes (comment 733) and the admission and pair
records were committed in `849d859`. That commit left the D5 request as a bare
JSON. This pass adds the operator-facing sign-off page that #195 step 7 asks
for, in the #185 style, and verifies the admitted records again.

| Artifact | Purpose |
|---|---|
| `METADATA_SIGN_OFF.md` | operator review page: field guide, mechanical facts, socket and pair tables, evidence paths, 36 candidate unique-detail frames, sign-off table, exact command, and what still blocks a map |
| `proposed/sign_off_sheet.json` | the same request as machine-readable data with every operator field empty |
| `proposed/build_sign_off.py` | read-only generator; refuses to run when the draft is stale for the current index |
| `proposed/accept_module_metadata.sh` | guarded accept script: every value from the environment, refuses unless all are set and `APPLY=1` |

**No poetics value is asserted.** Every operator field is null or empty in both
artefacts. The generator only copies mechanical fields that the deriver already
wrote.

New finding recorded while preparing the page: on the current `0.14.0` index,
**0 of 22 modules are layout-usable** because no accepted metadata record is
bound to catalog `0.14.0` (`gmap_library.load_library` reports the binding
reason for every module, including the chevron v2 partner). Accepting poetics
for this room flips its own `layout_eligible_derived`, but a map still cannot be
generated until the operator approves the 118 candidate pins or runs the
accept-metadata cycle for the new index (#291). The page states this as a second
independent decision; it does not merge it with D5.

Re-verified in this pass: the promoted room's standalone test and the pair test
both pass; a fresh pair report is field-for-field identical to the committed
`pair/mechanics/traversal.json` (the temporary rerun file was deleted); the
accepted v1 `operator_review.json` is unchanged
(`f58e58b4e760407f832853ed143cb81d5310a439f4e021821cfa5845e4d745c2`); both
calibration flags remain false. Hashes are in
`checks/verify_2026-11-27_signoff.json`.

Guard test of the accept script: unset variables exit 1 with the variable name;
the print-only dry run exits 0 and writes nothing; `APPLY=1` with invalid
choices exits 2 in argparse before any record is written (the room folder still
holds only its six committed files).

## 18. Audio and jumping (unchanged)

No audio (footsteps, acoustics, #266) and no jump behaviour was implemented or
reviewed in the accepted v1 run, the promoted variant or the pair. Comment 733
approved the two scenes' presentation only. The #266 audition still needs a
scene that plays audio, and jumping remains a separate, unreviewed behaviour.
