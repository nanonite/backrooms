# Issue 180: reconcile the historical `corridor_corner.mp4` adaptation

## Scope

This is a reconciliation-only pass for source `video-51abd379f94b8f84`
(`data/videos/corridor_corner.mp4`). It appends one ledger event that links
the accepted #165 manual adaptation to the source. It does not run Hunyuan or
Panogen, does not start or retry an attempt, does not create or reopen an
operator approval, does not run the #169 room workflow, and does not imply
source connectivity or calibrated scale.

## Source identity

| Item | Value |
|------|-------|
| Source ID | `video-51abd379f94b8f84` |
| Source path | `data/videos/corridor_corner.mp4` |
| Source SHA-256 | `51abd379f94b8f84799c79927113f37c03014b41b0d5f0d4c23095d3d67587e0` |
| Current manifest | `godot_walk/source_library/sources/video-51abd379f94b8f84/source_manifest-v3.json` |
| Current manifest SHA-256 | `6265f71ae8285d767b04f626277c2c3a1a58136d86e4188bf9ef49a86b583e6e` |
| Probe | 1920x1080, 24 fps, 96 frames, 4.0 s |
| `registration_accepted` | `false` (unchanged) |
| `scale_calibrated` | `false` (unchanged) |

`source_ingestion_runner.py status` before the change reported
`source_decision=null`, `selected_seed=null`, `attempts_used=0`,
`attempt_limit=3`, `can_start_attempt=false`, and `next_worker_actions`
`["review-source"]`. No attempt authorization was added.

## Historical #165 adaptation linked

| Item | Value |
|------|-------|
| Adaptation record | `godot_walk/room_catalog/adaptations/corridor-corner-v2.json` |
| Adaptation SHA-256 | `101aedfb45085daec421d05a684704f79d97eee4f4fcc4b2b38f70fc9cb3021d` |
| Adaptation ID | `corridor-corner-authored-l-corridor-v2` |
| Adaptation status | `accepted_reference` |
| Manifest issue | `165` |
| Frame references | 6 direct-source full-resolution frames |
| Recorded Hunyuan invocations | 0 (`historical_invocations=0`, `attempts=[]`) |
| Decision timestamp source | `godot_walk/evidence/2026-10-25-issue-165/operator_review.json#reviewed_at_local_date` |

The adaptation record's own `operator_decision` cites the #165 operator
review (`decision_sha256 2391743b...`). Its `source_observations.video` points
at the same source path and SHA-256 above. The manifest lists the record under
issue 165 in `room_adaptations`, and the earlier generic
`historical_decision_reconciled` event (sequence 2) cites the #165 operator
review. This pass only adds the missing adaptation citation; it does not alter
either review or the adaptation record.

## Ledger event appended

`godot_walk/source_library/sources/video-51abd379f94b8f84/events.jsonl`
sequence 4:

- `event_type`: `historical_decision_reconciled`
- `occurred_at_utc`: `2026-12-04T05:16:55.855960+00:00` (reconciliation time)
- `source_manifest_sha256`: `6265f71ae8285d767b04f626277c2c3a1a58136d86e4188bf9ef49a86b583e6e`
- `payload.reconciles.artifact_path`: `godot_walk/room_catalog/adaptations/corridor-corner-v2.json`
- `payload.reconciles.artifact_sha256`: `101aedfb45085daec421d05a684704f79d97eee4f4fcc4b2b38f70fc9cb3021d`
- `payload.reconciles.artifact_role`: `accepted_adaptation`
- `payload.reconciles.original_decision`: `accepted`
- `payload.reconciles.original_decision_timestamp`: `2026-10-25`
- `payload.reconciles.adaptation_id`: `corridor-corner-authored-l-corridor-v2`
- `payload.reconciles.corresponds_to_sequence`: `null`
- `payload.note`: ledger backfill only; no approval created, changed, or reopened
- `payload.registration_accepted`: `false`
- `payload.scale_calibrated`: `false`

Re-running `reconcile-historical ... --include-adaptations` appended nothing
and the log stayed at four records.

## Non-actions

- No Hunyuan or Panogen invocation.
- No attempt started, retried, or authorized.
- No source suitability, seed, room candidate, or catalog admission decision.
- No connectivity, opening, or scale claim derived from the video.
- No edit to existing events, receipts, `catalog.json`, adaptations, manifests,
  or any frozen/hash-pinned file.

## Checks

- `source_ingestion_runner.py reconcile-historical video-51abd379f94b8f84
  --include-adaptations`: appended `[4]`; rerun appended `[]`.
- `python3 godot_walk/scripts/register_video_sources.py validate`:
  `{"valid": true, "registered_count": 13}` (exit 0).
- `python3 -m pytest -q godot_walk/scripts`: 1904 passed, 5 skipped,
  94 subtests passed (exit 0).
- `python3 godot_walk/scripts/version_table.py check`: exit 0,
  44 entries checked, no failures, table version 4.
- `python3 godot_walk/scripts/module_chain_versions.py check`:
  `{"valid": true, "errors": []}` (exit 0).
- `python3 godot_walk/scripts/library_upgrade.py postcheck`: exit 0, no
  failures, `decision_event_coverage: true`.
