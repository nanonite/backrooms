# Issue #313 — commands

All commands run from `/mnt/sharedOs/backrooms-workspace`.

## 1. Reproduce the worker checks

```bash
# Proposed socket variant, standalone
godot4 --headless --path godot_walk \
  --script res://evidence/2026-11-27-issue-313-wooden-verdure-integration/socket_variant/test_room.gd

# Proposed pair: wooden north <-> chevron v2 north (the script refuses to
# overwrite its committed report; use --report= to re-run)
godot4 --headless --path godot_walk \
  --script res://evidence/2026-11-27-issue-313-wooden-verdure-integration/pair/test_pair.gd

# Proposed catalog module, derived-metadata preview and layout rotations
python3 godot_walk/evidence/2026-11-27-issue-313-wooden-verdure-integration/proposed/check_proposed_integration.py

# Repository checks
python3 godot_walk/scripts/register_video_sources.py validate
python3 godot_walk/scripts/template_validate.py
python3 godot_walk/scripts/library_upgrade.py postcheck
python3 -m pytest -q godot_walk/scripts
```

## 2. Render review evidence (blocked in this run)

The shared GPU guard refused the render because an unrelated
`llama-server` process is holding the GPU:

```
GPU preflight blocked by active GPU process(es): pid=567267 type=C command=llama-server
```

Receipt: `capture_resource_run.json` (`return_code: 125`, no images written, no
output directory created). Re-run once the GPU is free:

```bash
DISPLAY=:1 python3 godot_walk/evidence/2026-11-27-issue-313-wooden-verdure-integration/run_capture_guarded.py \
  --output-dir godot_walk/evidence/2026-11-27-issue-313-wooden-verdure-integration/captures \
  --report godot_walk/evidence/2026-11-27-issue-313-wooden-verdure-integration/capture_resource_run.json \
  -- godot4 --path godot_walk --rendering-driver vulkan --resolution 1152x648 \
  --script res://evidence/2026-11-27-issue-313-wooden-verdure-integration/capture_issue313.gd \
  -- --out=res://evidence/2026-11-27-issue-313-wooden-verdure-integration/captures
```

Delete the blocked `capture_resource_run.json` first; the runner refuses to
overwrite an existing receipt.

## 3. Operator walk commands

The admitted room now lives at its permanent path. Walk it there (geometry is
the reviewed scene; only the location and metadata strings changed):

```bash
# Admitted socket variant alone
DISPLAY=:1 godot4 --path godot_walk --rendering-driver vulkan \
  res://source_library/sources/video-c9115d943f6c3fe4/rooms/wooden-verdure-hall-v2-north-south-socket/room.tscn

# Reviewed pair scene: spawn in the chevron, walk forward through the doorway
# into the wooden hall; R resets
DISPLAY=:1 godot4 --path godot_walk --rendering-driver vulkan \
  res://evidence/2026-11-27-issue-313-wooden-verdure-integration/pair/pair_scene.tscn
```

Neither scene plays audio and neither implements jumping. Audio and jump
behaviour are **not** part of any approval here.

## 4. Sanctioned versioned workflow after the operator decisions

Each numbered step runs only after the operator comment that authorises it.
Steps 1-8 and 12's precondition check ran on 2026-11-27 under comment 733;
steps 9-11 (operator metadata acceptance, optional proposals) did not run.
Step 12 (seeded map) is blocked until step 9.

**Admission (needs D1 + D2).**

1. Promote the proposed variant into the source room folder:
   `source_library/sources/video-c9115d943f6c3fe4/rooms/wooden-verdure-hall-v2-north-south-socket/`
   (`room.gd`, `room.tscn`, `test_room.gd`; re-run the standalone test there and
   write its `standalone_test_receipt.json`).
2. New catalog version after 0.12.0: append the module entry from
   `proposed/proposed_catalog_module.json` (fill `candidate_identity` after
   step 4), `layout_eligible: false`, sockets `untested`; write the immutable
   snapshot as an exact byte copy, then
   `python3 godot_walk/scripts/library_index.py build --snapshot godot_walk/room_catalog/catalog_snapshots/godot_psx_room_kit-<VERSION>.json`.
3. Write `adaptation_catalog_v1.json` in the new room folder, following
   `source_library/sources/video-102caf53423018b7/rooms/chevron-corridor-v2-north-south-socket/adaptation_catalog_v1.json`:
   `status: accepted_reference`, `resolved_adaptation.catalog_admission: admitted`,
   the promoted scene path, the two sockets, the new snapshot, updated socket
   policy text, and `registration_accepted` / `scale_calibrated` false. Compute
   `candidate_identity` with
   `video_adaptation_contracts.candidate_identity_v2(record)`.
4. Write `catalog_admission_decision.json` in the room folder (schema of the
   chevron v2 one): `decision: accepted`, the operator directive text from D1/D2,
   module id/version, snapshot path/hash, candidate identity, and both flags
   false. Add `operator_decision` to the adaptation binding this decision by
   path and SHA-256.
5. Register:
   `python3 godot_walk/scripts/register_source_room.py video-c9115d943f6c3fe4 --adaptation <adaptation> --decision <decision>`
   (writes the next `source_manifest-vN.json` and updates the source index).
6. Reconcile the decision into the ledger:
   `python3 godot_walk/scripts/source_ingestion_runner.py reconcile-historical video-c9115d943f6c3fe4`.

**Tested pair (needs D3).**

7. New catalog version after the admission version: append the
   `wooden_verdure_north__chevron_v2_north_v1` pair, set the wooden `north`
   socket `test_status: tested` and `tested_connectors`; keep `south` untested;
   new snapshot and `library_index.py build`. Write the pair decision record in
   this evidence folder, following #282's `catalog_pair_admission_decision.json`,
   citing `pair/mechanics/traversal.json` and the recorded limitations
   (appearance, lighting, scale, audio and the ceiling-height step are not shown;
   one straight path only).

**Metadata (needs the admission event; D5 is operator-only).**

8. `python3 godot_walk/scripts/source_ingestion_runner.py derive-module-metadata video-c9115d943f6c3fe4 --room-id wooden-verdure-hall-v2-north-south-socket`
   on the **post-pair** index, so the draft already carries the tested socket.
9. Operator only:
   `python3 godot_walk/scripts/source_ingestion_runner.py accept-module-metadata video-c9115d943f6c3fe4 --room-id wooden-verdure-hall-v2-north-south-socket <poetics flags>`.
   This writes `module_poetics_v2.<catalog>.json` and sets
   `layout_eligible_derived` to true because a tested socket exists.

**Optional integration proposals (D6; decide is operator-only).**

10. `python3 godot_walk/scripts/source_ingestion_runner.py propose-integrations video-c9115d943f6c3fe4 --room-id wooden-verdure-hall-v2-north-south-socket --map <committed map>`
11. `python3 godot_walk/scripts/source_ingestion_runner.py decide-integration video-c9115d943f6c3fe4 --proposal <proposal> --choice accept|reject|keep_standalone --reason <text>`

**Seeded map (after 8–9).**

12. Generate, shape-room and validate exactly as in section 6 of
    `SOCKET_AND_PAIR_PROPOSAL.md`. The map may hold at most two library modules
    (`MODULE_BUDGET`), so it can contain this room plus one partner.

## 5. Metadata sign-off (2026-11-27 second pass)

`METADATA_SIGN_OFF.md` is the operator-facing D5 page. It asserts no value.
Regenerate it (read-only) after any change to the draft, catalog or index:

```bash
python3 godot_walk/evidence/2026-11-27-issue-313-wooden-verdure-integration/proposed/build_sign_off.py
```

Accept only after every field is decided. The script prints the command unless
`APPLY=1` is set:

```bash
FORM_ROLE=... RARITY_TIER=... APOLLONIAN=... DIONYSIAN=... \
STYLE_TAGS='tag_one,tag_two' SURFACE_SALIENCE='...' \
UNIQUE_DETAILS='<frame path>::<detail>' REASON='...' \
  bash godot_walk/evidence/2026-11-27-issue-313-wooden-verdure-integration/proposed/accept_module_metadata.sh
```

A seeded map still needs the #291 decision on the 118 candidate pins (or the
accept-metadata cycle for `0.14.0`): on the current index 0 of 22 modules are
layout-usable, so `gmap_modules.usable_modules` returns nothing.
