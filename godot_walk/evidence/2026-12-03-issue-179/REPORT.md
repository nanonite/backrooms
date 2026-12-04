# Issue 179: reconcile the historical `room_large.mp4` adaptation

## Scope

This is a reconciliation-only pass for source `video-ef0ec21cd4ae7b26`
(`data/videos/room_large.mp4`). It appends ledger events that link the
historical #163 room adaptation to the source. It does not run Hunyuan or
Panogen, does not start or retry an attempt, does not create or reopen an
operator approval, and does not imply source connectivity or calibrated scale.

## Source identity

| Item | Value |
|------|-------|
| Source ID | `video-ef0ec21cd4ae7b26` |
| Source path | `data/videos/room_large.mp4` |
| Source SHA-256 | `ef0ec21cd4ae7b2699d5d9ec08467eddb6d62582d659c4035dc995e78df4b418` |
| Current manifest | `godot_walk/source_library/sources/video-ef0ec21cd4ae7b26/source_manifest-v3.json` |
| Current manifest SHA-256 | `307be211f804d25d96e7d86aa818a7310e813c7714a525a7c0176d85d1f8afe2` |
| Probe | 1920x1080, 24 fps, 96 frames, 4.0 s |
| `registration_accepted` | `false` (unchanged) |
| `scale_calibrated` | `false` (unchanged) |

`source_ingestion_runner.py status` before the change reported
`attempts_used=4`, `attempt_limit=3`, `can_start_attempt=false`, and
`stopped_reason="historical invocations already exceed the configured cap"`.
No attempt authorization was added.

## Historical #163 adaptation linked

| Item | Value |
|------|-------|
| Adaptation record | `godot_walk/room_catalog/adaptations/room-large-v1.json` |
| Adaptation SHA-256 | `3e8310f3012ed63d588e496e1b7bfbe5f4377638a6129a2e8b38fa510c52d286` |
| Adaptation ID | `room-large-source-textured-v1` |
| Manifest issue | `163` |
| Recorded decision status | `accepted` |
| Decision timestamp source | `godot_walk/evidence/2026-10-24-issue-164/operator_review.json#recorded_at_utc` |

The adaptation record's own `operator_decision` cites the #164 layout
approval. Its `source_observations.video` points at the same source path and
SHA-256 above. The manifest lists the record under issue 163 in
`room_adaptations`, and the earlier `historical_decision_reconciled` event
(sequence 2) already cites the #163 operator review. This pass only adds the
missing adaptation citation; it does not alter either review.

## Ledger event appended

`godot_walk/source_library/sources/video-ef0ec21cd4ae7b26/events.jsonl`
sequence 4:

- `event_type`: `historical_decision_reconciled`
- `occurred_at_utc`: `2026-12-04T02:33:43.100043+00:00` (reconciliation time)
- `source_manifest_sha256`: `307be211f804d25d96e7d86aa818a7310e813c7714a525a7c0176d85d1f8afe2`
- `payload.reconciles.artifact_path`: `godot_walk/room_catalog/adaptations/room-large-v1.json`
- `payload.reconciles.artifact_sha256`: `3e8310f3012ed63d588e496e1b7bfbe5f4377638a6129a2e8b38fa510c52d286`
- `payload.reconciles.artifact_role`: `accepted_adaptation`
- `payload.reconciles.original_decision`: `accepted`
- `payload.reconciles.original_decision_timestamp`: `2026-10-25T02:28:49Z`
- `payload.reconciliation_note`: ledger backfill only; no approval created,
  changed, or reopened
- `payload.registration_accepted`: `false`
- `payload.scale_calibrated`: `false`

Re-running `reconcile-historical ... --include-adaptations` appended nothing
and the log stayed at four records.

## Code change

The existing stage only discovered decision files in `rooms/*/` and manifest
`decision_path` entries, so a catalog-level historical adaptation could never
be cited. The change is opt-in:

- `source_ingestion_runner.py reconcile-historical --include-adaptations`
  also includes each `adaptation_path` named by the current manifest's
  `room_adaptations` entries.
- `source_event_reconciliation.py` uses the manifest issue and the
  `accepted_adaptation` role for those records, and keeps the default
  `validate` coverage unchanged.
- Tests cover the opt-in event fields, the default no-link behavior, and
  idempotence.

No catalog, catalog snapshot, library index, manifest, decision record,
existing event, or frozen/hash-pinned file was edited.

## Checks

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
- `ruff check` and `ruff format --check` on the changed reconciliation,
  decision-artifact, and test modules pass.

## Non-actions

- No Hunyuan or Panogen invocation.
- No attempt started, retried, or authorized.
- No source suitability, seed, room candidate, or catalog admission decision.
- No connectivity, opening, or scale claim derived from the video.
