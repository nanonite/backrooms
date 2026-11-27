# Issue #313 — wooden-verdure-hall: preparation for generated maze layouts

Date: 2026-11-27
Issue: #313 (parent #265; related #171, #287)
Status: **worker preparation complete; operator decisions pending. No catalog
admission, metadata acceptance, tested-pair record, eligibility flip or seeded
map was made.** Render captures were refused by the shared GPU guard; the exact
blocker and re-run command are below.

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

## 1. Frozen state verified before and after (unchanged)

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

## 8. What was deliberately not done

Every remaining item is an operator decision; none was inferred from the
2026-11-19 appearance/traversal acceptance.

| Decision | Why the worker stopped |
|---|---|
| D1 catalog admission | #265 and #287 make admission operator-only. The proposed module entry exists only as a proposal. |
| D2 socket design | The sockets are authored, not observed; the operator has not approved this design. |
| D3 tested pair | #282's precedent requires an explicit operator instruction before a pair becomes `tested`. Headless evidence alone does not do it. |
| D4 layout eligibility | The generator reads the accepted record's derived flag, so D3 + D5 already imply automatic placement. The catalog flag cannot express "tested but not placeable". |
| D5 metadata acceptance | `accept-module-metadata` is operator-only and needs operator poetics. |
| D6 integration proposals | `propose-integrations`/`decide-integration` are out of scope until admission/metadata exist; `decide-integration` is operator-only. |
| seeded map | Cannot run before admission, a tested socket and accepted metadata. The plan and budget constraint (max two modules per map) are in the proposal. |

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

## 12. Files added (SHA-256)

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
