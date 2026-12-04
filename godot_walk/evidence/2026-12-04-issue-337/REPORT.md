# Issue #337 — `video-51abd379f94b8f84` (`corridor_corner.mp4`) CPU-only intake and mechanical seed shortlist

Status: **steps 1–3 complete (2026-12-04). Operator `select-seed` is PENDING.**
This run ingested `data/videos/corridor_corner.mp4` as a new-room source using the
#169 workflow, stopping **before** `select-seed`. It extracted a full-resolution
direct-source coverage set and computed the #169 mechanical seed ranking. It did
not run `select-seed`, `authorize-room-attempt`, `authorize-preflight-retry`,
`authorize-budget-extension`, Hunyuan, Panogen, or any model/paid/API-token call.
`registration_accepted` and `scale_calibrated` remain `false`. The operator closes
the issue.

## Operator direction

Operator direction 2026-12-04: a new room from this source via the #169 workflow,
in addition to the accepted #165 manual adaptation (`corridor-corner-v2`, zero
Hunyuan invocations). The operator chose this CPU-only scope and reserved
`select-seed` and every Hunyuan authorization for themselves.

## Source and gate state

| Item | Value |
|---|---|
| Source ID | `video-51abd379f94b8f84` |
| Source path | `data/videos/corridor_corner.mp4` |
| Source SHA-256 | `51abd379f94b8f84799c79927113f37c03014b41b0d5f0d4c23095d3d67587e0` |
| Manifest | `godot_walk/source_library/sources/video-51abd379f94b8f84/source_manifest-v3.json` |
| Manifest SHA-256 | `6265f71ae8285d767b04f626277c2c3a1a58136d86e4188bf9ef49a86b583e6e` |
| Review-source decision | `proceed` (event sequence 5, 2026-12-04T14:21:39Z) |
| Native video | 1920x1080, 24 fps, 96 frames, 4.0 s |
| Frame batch event | sequence 6, bound to manifest hash `6265f71a…583e6e` |
| Attempts used | 0 / 3 |
| Selected seed | `null` — operator step PENDING |
| `registration_accepted` | `false` (unchanged) |
| `scale_calibrated` | `false` (unchanged) |

`source_ingestion_runner.py status` before this run reported
`source_decision=null`, `selected_seed=null`, `attempts_used=0`,
`attempt_limit=3`, `can_start_attempt=false`, and `next_worker_actions`
`["review-source"]`. After the review and extraction it reports
`source_decision=proceed`, `selected_seed=null`, `attempts_used=0`,
`can_start_attempt=false`, and `next_worker_actions`
`["extract-frames", "select-seed"]`.

## What this run did

1. Confirmed the registered source hashes and the next stage (`status`).
2. Recorded a `review-source --decision proceed` event whose rationale cites the
   2026-12-04 operator direction and the CPU-only scope.
3. Extracted a 17-frame direct-source coverage batch and computed the #169
   mechanical ranking and operator contact sheets.
4. Stopped. `select-seed` and every Hunyuan authorization remain operator-only.

## Frame extraction

A 17-frame coverage set at 0.25 s spacing (every sixth source frame) plus the last
decodable frame spans the whole clip from 0.00 s to 3.96 s. Every frame is a direct
decode of the registered video at native 1920x1080 with no resize or edit. The clip
is a short single camera move; even spacing covers the whole observed span and does
not infer room boundaries.

| Batch | Frames | Indices | Window |
|---|---:|---|---|
| `issue337-quarter-s-a` | 17 | 0–95 | 0.00–3.96 s |

Indices: `0,6,12,18,24,30,36,42,48,54,60,66,72,78,84,90,95`.

The batch appended a `direct_frame_batch_extracted` event (sequence 6) bound to
manifest hash `6265f71ae8285d767b04f626277c2c3a1a58136d86e4188bf9ef49a86b583e6e`.
The extraction manifest is
`godot_walk/source_library/sources/video-51abd379f94b8f84/frames/issue337-quarter-s-a/extraction_manifest.json`
(SHA-256 `0073cb44d0bf6d8174915f388bae7edf673301443026692a4030a0f2d74c3aa0`);
per-frame SHA-256 values live inside it.

## Mechanical ranking

The ranking reuses the #169 scoring core (`seed_review_candidates.py`,
`seed_review_metrics.py`) through `run_freeview_consensus.py inventory`, which
validates every frame's direct-source identity, native resolution, and SHA-256
before scoring. The score weights are focus 0.50, exposure 0.25, thumbnail
distinctness 0.15, and temporal coverage 0.10. All 17 frames are in the pool; the
top three are the frames a three-frame seed review would shortlist, and the
remaining 14 are shortlist-excluded for the review limit, not rejected.

Top 3 by mechanical score:

| Rank | Frame | Index | PTS (s) | Score |
|---:|---|---:|---:|---:|
| 1 | `frame_0019` | 18 | 0.750 | 0.765775 |
| 2 | `frame_0025` | 24 | 1.000 | 0.764895 |
| 3 | `frame_0013` | 12 | 0.500 | 0.754944 |

Full 17-frame ranking (`mechanical-ranking.json`):

| Rank | Frame | Index | PTS (s) | Score | Focus | Exposure | Dup sim |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | `frame_0019` | 18 | 0.750 | 0.765775 | 0.996233 | 0.863111 | 0.987462 |
| 2 | `frame_0025` | 24 | 1.000 | 0.764895 | 1.000000 | 0.850903 | 0.985539 |
| 3 | `frame_0013` | 12 | 0.500 | 0.754944 | 0.967058 | 0.878918 | 0.988768 |
| 4 | `frame_0037` | 36 | 1.500 | 0.725220 | 0.916466 | 0.860987 | 0.988396 |
| 5 | `frame_0031` | 30 | 1.250 | 0.721435 | 0.910834 | 0.855518 | 0.985742 |
| 6 | `frame_0001` | 0 | 0.000 | 0.696857 | 0.829828 | 0.918137 | 0.983946 |
| 7 | `frame_0007` | 6 | 0.250 | 0.676654 | 0.802599 | 0.894677 | 0.988768 |
| 8 | `frame_0043` | 42 | 1.750 | 0.629504 | 0.727117 | 0.856818 | 0.988396 |
| 9 | `frame_0049` | 48 | 2.000 | 0.613203 | 0.693515 | 0.858449 | 0.987776 |
| 10 | `frame_0055` | 54 | 2.250 | 0.527829 | 0.521124 | 0.860505 | 0.985727 |
| 11 | `frame_0061` | 60 | 2.500 | 0.505807 | 0.476813 | 0.860341 | 0.984566 |
| 12 | `frame_0067` | 66 | 2.750 | 0.494752 | 0.451284 | 0.865283 | 0.981407 |
| 13 | `frame_0073` | 72 | 3.000 | 0.487298 | 0.428220 | 0.878499 | 0.976248 |
| 14 | `frame_0096` | 95 | 3.958 | 0.477623 | 0.426998 | 0.881540 | 0.986183 |
| 15 | `frame_0079` | 78 | 3.250 | 0.476964 | 0.402994 | 0.890156 | 0.980476 |
| 16 | `frame_0085` | 84 | 3.500 | 0.475221 | 0.400353 | 0.888486 | 0.980511 |
| 17 | `frame_0091` | 90 | 3.750 | 0.453246 | 0.375810 | 0.886409 | 0.986183 |

The mechanical score compares frames only and is **not** a room-suitability
assessment. The operator chooses the seed; the score does not select it.

## Contact sheets

Both sheets are scaled previews for operator review only. Neither is a seed and
neither may be used as a Hunyuan input. They live under the source folder because
`godot_walk/evidence/**/*.jpg` is gitignored; this keeps the operator-facing
images tracked with the source.

- `godot_walk/source_library/sources/video-51abd379f94b8f84/candidate_sheets/top-candidates.jpg`
  — the 12 top-ranked frames, labelled with rank, frame ID, time, score, focus,
  exposure, and duplicate similarity
  (SHA-256 `06f35bb2d1880065c4a3c4886822c037640702f45de927e152ccd9be8b76f610`).
- `godot_walk/source_library/sources/video-51abd379f94b8f84/candidate_sheets/coverage.jpg`
  — all 17 frames in time order for coverage of the clip
  (SHA-256 `46b7d3cc0aca74586a4374f1f14ffde5ae12bb7a521d48c0f1566dfbba078096`).

Both were produced with the shared, source-agnostic builder
`godot_walk/scripts/build_issue171_candidate_sheet.py`, which verifies every frame
SHA-256 against the ranking report before drawing.

## Relation to the accepted #165 adaptation

The #165 manual adaptation already exists and is untouched by this run:

| Item | Value |
|---|---|
| Adaptation record | `godot_walk/room_catalog/adaptations/corridor-corner-v2.json` |
| Adaptation SHA-256 | `101aedfb45085daec421d05a684704f79d97eee4f4fcc4b2b38f70fc9cb3021d` |
| Adaptation ID | `corridor-corner-authored-l-corridor-v2` |
| Adaptation status | `accepted_reference` |
| Recorded Hunyuan invocations | 0 (`historical_invocations=0`, `attempts=[]`) |
| Ledger reconciliation | event sequence 4 (issue #180), artifact cited above |

The new room must not reopen or alter the #165 adaptation. Its accepted decision,
record, crops, and ledger event remain as they are. This intake is additive only:
it records a fresh source-review decision, a fresh frame batch, and a mechanical
ranking. The historical #165 frame references and this batch share the same
source SHA-256; `frame_0001` and `frame_0013` hashes match the recorded historical
frame references exactly, confirming both are direct unedited source decodes.

## Operator step

**`select-seed` is PENDING and operator-only.** The operator selects one
direct-source full-resolution frame from `frames/issue337-quarter-s-a/` (or asks
for other moments or a fresh batch) and records it with the runner. Until then
`can_start_attempt` stays `false` and no Hunyuan stage is authorized. The operator
also decides whether this source yields a room, a corridor corner or other
topology archetype reference, or a reject; this report makes no claim about room
identity, openings, or connectivity.

## Non-actions

- No `select-seed`, `authorize-room-attempt`, `authorize-preflight-retry`, or
  `authorize-budget-extension`.
- No Hunyuan or Panogen invocation.
- No model, paid, or API-token call; the mechanical score loads no weights.
- No source suitability, seed, room candidate, or catalog admission decision
  beyond the operator's recorded CPU-only intake direction.
- No connectivity, opening, or scale claim derived from the video.
- No edit to existing events, receipts, `catalog.json`, adaptations, manifests,
  or any frozen/hash-pinned file. Events are append-only.
- `registration_accepted` and `scale_calibrated` stay `false`.

## Reproduction

```bash
python3 godot_walk/scripts/source_ingestion_runner.py status video-51abd379f94b8f84
python3 godot_walk/scripts/source_ingestion_runner.py review-source \
  video-51abd379f94b8f84 --decision proceed --reason "<2026-12-04 operator direction>"
python3 godot_walk/scripts/source_ingestion_runner.py extract-frames \
  video-51abd379f94b8f84 --run-id issue337-quarter-s-a \
  --indices 0,6,12,18,24,30,36,42,48,54,60,66,72,78,84,90,95
python3 godot_walk/scripts/run_freeview_consensus.py inventory \
  --source-id video-51abd379f94b8f84 \
  --output godot_walk/evidence/2026-12-04-issue-337/mechanical-ranking.json
python3 godot_walk/scripts/build_issue171_candidate_sheet.py \
  --ranking godot_walk/evidence/2026-12-04-issue-337/mechanical-ranking.json \
  --output-dir godot_walk/source_library/sources/video-51abd379f94b8f84/candidate_sheets \
  --top 12
```

## Checks

- `python3 godot_walk/scripts/register_video_sources.py validate`:
  `{"valid": true, "registered_count": 13}` (exit 0).
- `python3 -m pytest -q godot_walk/scripts`: 1904 passed, 5 skipped,
  94 subtests passed in 473.33 s (exit 0).
- `python3 godot_walk/scripts/version_table.py check`: exit 0, 44 entries
  checked, no failures, table version 4.
- `python3 godot_walk/scripts/module_chain_versions.py check`:
  `{"valid": true, "errors": []}` (exit 0).
- `python3 godot_walk/scripts/library_upgrade.py postcheck`: exit 0, no
  failures, `decision_event_coverage: true`.
