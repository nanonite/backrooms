# Issue #171 — ingestion status verification and remaining operator decisions

Source: `video-c9115d943f6c3fe4` ("Backrooms - Found Footage #55 (Hills of Synthetic Verdure).mp4").
Source SHA-256 `c9115d943f6c3fe46fbe79b826c8c76e6378c8339736ae885e7a5a3d21ee9fae`.
Manifest `godot_walk/source_library/sources/video-c9115d943f6c3fe4/source_manifest-v3.json`,
SHA-256 `ae6eee3881e287d56b2a2ba65881daff635a0e906b5c1d7eb1a701a87f4a433e`.
Ledger `events.jsonl`, 21 events, SHA-256 `de1f01258373a41bf88654c0062d15f83a7d56a2a3a0e3416fd1f6ac3be1cb26`.

## 1. What this run did and what it did not do

This run is read-only verification plus this report. It did **not** run `review-source`,
`extract-frames`, `select-seed`, Hunyuan/Panogen, `feedback`, `manual-fallback`,
`derive-module-metadata`, `accept-module-metadata`, `propose-integrations` or
`decide-integration`; it did **not** append any event, edit the source manifest, the room,
any frozen record, the catalog, a snapshot or a library index; it made no model, GPU or
paid/API call. `events.jsonl` is unchanged at 21 lines. `registration_accepted=false` and
`scale_calibrated=false` are unchanged in the manifest and in the accepted room record.

## 2. Stage-by-stage state, from the ledger

| Step | Ledger evidence | State |
|---|---|---|
| Register source | seq 1 `source_registered`, seq 2 `source_manifest_v3_recorded` | done |
| Operator suitability | seq 3 `source_suitability_decision` = `proceed` (operator 2026-11-14) | done |
| Extract frames | seq 4–6 `direct_frame_batch_extracted` (36 native 1280×720 frames, 16 s spacing) | done |
| Operator seed | seq 7 `seed_selected` = `frame_3357` (139.973167 s) | done |
| Hunyuan | seq 8–19: two blocked preflights (seq 8, 10) with their retry approvals (seq 9, 11), `attempt-001-retry-002` started and failed after 74 s (missing sageattn), `attempt-002` produced a 512×256 panorama, operator feedback `improved` | done for attempt 2; **2 / 3 attempts used, one unused by operator choice** |
| Room candidate | files under `rooms/wooden-verdure-hall-v1/` (candidate `abbde98d…`, accepted record `a15eb8f1…`, `operator_review.json` `f58e58b4…`, standalone receipt `f80a04da…`) plus seq 20–21 `historical_decision_reconciled` | done, operator accepted the exact candidate identity `3262fc81…94e4a` for appearance and traversal only (2026-11-19), formalized under #287 |
| Catalog admission + module metadata + proposal space | none | **not run: operator decision (see §3)** |

Mechanical and operator evidence already on disk and re-verified here:

- `room.gd` `3d6c2b45739aff9b77893a51d76354f0a671c685a2ed85d1cefadf9379fdd566` and
  `room.tscn` `ccff1b369d587d677d2bbdb6762beae4ed2503d1df2d1194cdda35c70f6d48a6` are
  unchanged since the candidate was built (#287 recomputed the same values).
- All 48 dependency hashes in `adaptation_candidate.json` recomputed this run: 0 missing,
  0 mismatches. Candidate identity `3262fc81646c8433f8743fd324dbdc16c3be7db03c136db5d3e52d5c4e794e4a`
  matches the accepted record.
- `resolved_adaptation.sockets` is `[]`: nothing is authored, so the room is standalone
  and cannot enter automatic layout.
- Outputs live under the source folder and are committed: 89 tracked files, of which 39 are
  extraction frames, 19 Hunyuan attempt files (including `attempt-002/panorama/panorama.png`,
  SHA-256 `52a7d84330caac26a89fd1cba81ae4c7687a33a579a07e4e56b1e8cfc578bcad`) and 25 room
  files; nothing relevant is untracked or ignored.
- Hunyuan ledger state: `attempts_used` 2 of 3, `awaiting_feedback` false,
  `consecutive_no_improvement` 0, `stopped_reason` null, `can_start_attempt` true,
  `next_worker_actions` `["run_source_hunyuan.py"]`.

## 3. Remaining operator decisions (not taken here)

1. **Catalog admission of `wooden-verdure-hall-v1`.** The room is not in `catalog.json`
   0.12.0 (18 modules; no `video_c9115d943f6c3fe4_*` entry). The acceptance was
   appearance/traversal only and explicitly excludes admission. Admission is the operator's
   step; no `catalog_admission_decision.json` was written and no catalog, snapshot, library
   index or manifest registration was touched. A future admission would follow the path used
   by #265/commit `4a21bee`: an operator directive, one `catalog_admission_decision.json`
   (scope `standalone_only`, `layout_eligible` false, empty tested connector pairs),
   `register_source_room.py` for this source, then `derive-module-metadata` and the
   operator's `accept-module-metadata`. The accepted room omits `accepted_record_path`,
   which `register_source_room.py::_verify_visual_decision` now tolerates (it defaults the
   value to the adaptation path); the #265 blocker comment 647 no longer applies.
2. **The unused third Hunyuan attempt.** The operator declined it on 2026-11-16
   ("no third attempt wanted") and the room was built from `attempt-002` instead. One of
   three attempts remains unused. The runner has no stage that records "declined": with
   `attempts_used` 2 < 3 and no stop reason, `can_start_attempt` is still `true` and
   `next_worker_actions` still advertises `run_source_hunyuan.py`. That is a capability, not
   an instruction. `test_source_ingestion_policy.RecordedHistoryReplayTests` pins the current
   state (`can_start_attempt` true, `stopped_reason` null), so no ledger event was invented
   and no policy was changed. A third attempt requires a new explicit operator authorization.
3. **Further rooms from this source.** The 581 s capture likely contains several spaces, and
   the task allows one room per seed under the shared source cap, but the operator chose one
   room ("lets move on and go with option 1"). No second seed was selected and no second room
   was authorized. The material for a decision is already on disk: the mechanical shortlist
   (`godot_walk/evidence/2026-11-14-issue-171/mechanical-ranking.json`) and the labelled
   contact sheets in `candidate_sheets/` (top 12 and all 36 frames in time order). A second
   room would start from a new operator `select-seed` on a direct-source frame, then its own
   Hunyuan attempt under the shared 3-attempt cap (2 already used by room 1).
4. **Metadata record for the maze proposal space** (ingestion step 7,
   `docs/GENERATIVE_MAP_METADATA_PROPOSAL.md` §4.2/§6): `module_poetics_v<N>.json` is written
   only for an admitted module, so it stays blocked on decision 1 and then the operator's
   `accept-module-metadata`.

Not admission evidence: `godot_walk/room_catalog/operator_labels/video-c9115d943f6c3fe4__wooden-verdure-hall-v1.v1.json`
(verdict `accepted`, source `receipt_backfill`) is the #290 labeling record built from
`operator_review.json`; it is not a catalog entry.

Out of scope and unreviewed: audio (footsteps/acoustics, #266) and jump behaviour were not
implemented in the reviewed walk, so operator approval covers neither (issue comments 678/689).

## 4. Checks (exact result lines)

`python3 godot_walk/scripts/source_ingestion_runner.py status video-c9115d943f6c3fe4`
```
  "source_decision": "proceed",
  "attempts_used": 2,
  "attempt_limit": 3,
  "awaiting_feedback": false,
  "can_start_attempt": true,
  "next_worker_actions": ["run_source_hunyuan.py"]
```

`python3 godot_walk/scripts/register_video_sources.py validate`
```
  "valid": true,
  "registered_count": 13
```

`python3 godot_walk/scripts/video_adaptation_runner.py validate --bundle …/adaptation_standalone_accepted_v1.json`
```
  "status": "valid",
  "candidate_identity": "3262fc81646c8433f8743fd324dbdc16c3be7db03c136db5d3e52d5c4e794e4a",
  "static_consistency": "passed",
  "validation_is_read_only": true
```

Decision coverage (`source_event_reconciliation`): 0 unreferenced decision files, 0 stale
reconciliations, 0 planned events — the ledger is complete for what is on disk.

`python3 -m pytest -q godot_walk/scripts`
```
1707 passed, 5 skipped, 94 subtests passed in 304.11s (0:05:04)
```

No Python file changed in this run; the repository-wide `ruff check`/`black --check` output is
unchanged from before this run (both already report pre-existing findings across
`godot_walk/scripts`, so only new Python would need lint evidence and none was added).

## 5. Scope compliance

No hash-pinned file, accepted room record, source manifest, event, catalog, snapshot, library
index or metadata record was edited. No connectivity, opening, socket, connector or room
boundary is inferred from the video. No push and no issue close.
