# Issue #290 — Operator accept/reject labels for the EmbeddingGemma 2 finetune plan

Worker deliverable, 2026-11-22. Chainlink task 290, attempt 1/20.

Status: **first slice only — label schema, recording command, backfill, and
labeled-count status report**. No training, no fine-tune, no embedding run, no
catalog admission, no gating, no push, no issue close. The operator still walks
and approves every map. These labels are a record of what the operator said;
they are not a second approval path.

## 1. What this slice was built on

Read before designing the schema:

- [`godot_walk/evidence/2026-11-22-issue-289-embeddinggemma2/REPORT.md`](../2026-11-22-issue-289-embeddinggemma2/REPORT.md):
  zero-shot style retrieval is 77.5% top-1 / 100% top-3, but accepted-vs-pending
  is AUC 0.209 image / 0.319 module (inverse) because there are no explicit
  rejected rooms. It sets the gates used here: ≥200 room-level labels and ≥20
  operator-rejected rooms before any supervised probe.
- Issue #226, operator decision 2026-11-11: **one versioned JSON per module**,
  accepted. Labels therefore live one file per module, not one aggregate file.
- Existing receipts: `operator_review.json` files in room directories,
  `*accepted*.json` accepted-reference records, `operator_decision*.json`
  decision records, the #216–#219 layer approval receipts, and the
  `module_poetics/*.accepted.json` records with
  `metadata_status: operator_accepted`.
- Issue #288 operator review, comment 696 (2026-11-22): canyon v3 is **tabled,
  not rejected**. The schema and the report keep that distinction.

## 2. Label schema

Schema: [`godot_walk/room_catalog/operator_label.schema.json`](../../room_catalog/operator_label.schema.json).
Pairwise schema:
[`godot_walk/room_catalog/operator_preference.schema.json`](../../room_catalog/operator_preference.schema.json).

One record per module at
`godot_walk/room_catalog/operator_labels/<module_id>.v1.json`:

| Field | Meaning |
|---|---|
| `label_version` | `operator-label-1.0.0` |
| `module_id` | `video-<source-hash>__<room>` for source rooms, kit id for authored modules |
| `module_version` | `vN` read from the room or module record |
| `room_family` | room name with the version and socket suffix removed |
| `verdict` | `accepted`, `rejected`, `needs-work`, `tabled` |
| `reason_tags` | optional controlled tags such as `depth_cues`, `style_mismatch` |
| `note` | optional free-text operator note |
| `date` | verdict date, `YYYY-MM-DD` |
| `recorded_at_utc` | when the record was written; backfills use the evidence timestamp |
| `source` | `operator`, `receipt_backfill`, `module_poetics_backfill`, `issue_history_backfill` |
| `evidence` | receipt file + sha256, layer receipt + issue id, or issue comment id + verified quote |

The four verdicts are deliberately not two:

- **`tabled`** stops an experiment without saying the result was bad enough to
  reject. Canyon v3 is tabled because the method cannot be tuned from the current
  seed frame; it is not counted as a rejected room.
- **`needs-work`** is a request for changes, not a rejection.
- **No record** means **unlabeled**. Unlabeled is never counted as rejected.

Pairwise preferences are one JSON per comparison at
`operator_labels/pairwise/<winner>__better_than__<loser>__at__<pose>.v1.json`.
They name two modules because a preference is cheaper to give than a second
absolute label and carries more signal. None exist yet.

## 3. Recording command

The low-friction walk-review line is one command:

```bash
python3 godot_walk/scripts/operator_labels.py accept \
  godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v2 \
  --tag depth_cues --note "eye-level depth reads well"
```

`accept`, `reject`, `needs-work`, and `table` are aliases for the verdict;
`record <module> <verdict>` is the long form. The argument is a room directory,
a full module id, or a unique room name (for example
`slot-canyon-courtyard-v2`); an ambiguous room name is refused with a message to
pass the module id. Date defaults to today; `--date` records an earlier walk.
Changing an earlier verdict needs `--force`, so a stray second keypress cannot
silently flip a label.

Pairwise:

```bash
python3 godot_walk/scripts/operator_labels.py prefer \
  video-22909eb734e4d8e2__slot-canyon-courtyard-v3 \
  video-22909eb734e4d8e2__slot-canyon-courtyard-v2 \
  --at spawn_up_corridor --criterion overall
```

Maintenance:

```bash
python3 godot_walk/scripts/operator_labels.py backfill
python3 godot_walk/scripts/operator_labels.py validate
python3 godot_walk/scripts/operator_labels.py status
```

## 4. Backfill

`backfill` only transcribes evidence that already exists:

| Evidence | Module scope | Verdict | Date source |
|---|---|---|---|
| `operator_review.json` / `operator_decision*.json` | its room | mapped `decision` | `reviewed_at_utc` |
| `*accepted*.json` accepted reference | its room | `operator_decision.status` | referenced decision record |
| `module_poetics/*.accepted.json` + layer receipts | kit module | `accepted` from `metadata_status` | approval receipt date |
| `issue_history_links.json` | named module | transcribed verdict | verified issue comment date |

Guards:

- No receipt means no label. `slot-canyon-courtyard-v2` has no receipt and is
  recorded as **unlabeled**, exactly as the operator direction requires.
- An unrecognised decision is reported as a warning and left unlabeled; the
  backfill does not guess.
- Issue-history links are verified against `.chainlink/issues.db`: the comment
  must exist, belong to the cited issue, and contain the cited quote verbatim.
  Without the database no issue-history label is written.
- A backfilled record never overwrites an operator record.
- The output is deterministic, so a second run reports `unchanged`, not a diff.

Result on this working tree: **18 labels** — 11 receipt backfills, 6 accepted
poetics records, 1 issue-history tabled verdict. **10 modules stay unlabeled**:

- `video-102caf53423018b7__chevron-corridor-v2-north-south-socket`
- `video-22909eb734e4d8e2__slot-canyon-courtyard-v2`
- `video-2671b32f256a4ee7__chevron-corridor-v2-north-south-socket`
- `video-61b91dbeb9026dc7__chevron-cross-corridor-v2-north-south-socket`
- `video-ccf9722164a0bdc8__debris-window-rock-room-v2-north-socket`
- `video-ccf9722164a0bdc8__industrial-hall-panorama-v1`
- `video-ccf9722164a0bdc8__industrial-hall-panorama-v2`
- `video-ccf9722164a0bdc8__industrial-hall-panorama-v4-south-socket`
- `video-d857abe7a94da9d1__nested-light-corridor-v2-north-south-socket`
- `video-d92fc1fa764aa3a2__snow-garden-courtyard-v1`

## 5. Labeled-count status

Committed report: [`LABEL_STATUS.md`](LABEL_STATUS.md) and
[`label_status.json`](label_status.json), regenerated by
`operator_labels.py status`.

| Target | Current | Target | Remaining |
|---|---:|---:|---:|
| Room-level labels | 18 | 200 | 182 |
| Operator-rejected rooms | **0** | 20 | 20 |

| Verdict | Count |
|---|---:|
| accepted | 17 |
| rejected | 0 |
| needs-work | 0 |
| tabled | 1 |

Room families with more than one module: `chevron-corridor` 2/4 labeled,
`chevron-cross-corridor` 1/2, `debris-window-rock-room` 1/2,
`industrial-hall-panorama` 1/4, `nested-light-corridor` 1/2,
`slot-canyon-courtyard` 2/3 (v1 accepted, v2 unlabeled, v3 tabled),
`snow-garden-courtyard` 1/2. The full table is in `LABEL_STATUS.md`.

Progress against the #289 gates: **9%** of the 200 room-level labels and **0%**
of the 20 rejected rooms. Stage 2 (dataset) stays blocked; no supervised probe,
linear fit or finetune may start from this label set. Pairwise preferences are
also still zero, so that cheap-signal channel is unused.

## 6. What this proves and what it does not

Proves:

- Verdicts can be recorded in one file per module without inventing any.
- `tabled`, `needs-work`, `rejected`, and unlabeled are distinct in the data and
  in the report.
- The existing repository really contains 17 accepted room/module records and
  one tabled experiment, and no rejected room. The #289 quality-AUC failure was
  therefore structural, not a bug in that spike.

Does not prove:

- Anything about whether the label schema predicts aesthetics. 18 labels over 16
  families cannot train or validate a probe.
- That the library-module labels are walk-review labels. Those 6 are backfilled
  from committed `operator_accepted` poetics and layer receipts; their note says
  so, and their capture count is zero. They are honest accepted records but not
  fresh visual reviews.

## 7. Checks and reproduction

```bash
python3 -m pytest -q godot_walk/scripts/test_operator_label_records.py \
  godot_walk/scripts/test_operator_label_backfill.py
python3 godot_walk/scripts/operator_labels.py backfill
python3 godot_walk/scripts/operator_labels.py validate
python3 godot_walk/scripts/operator_labels.py status
python3 -m pytest -q godot_walk/scripts
```

Observed:

- Focused label tests: **24 passed**.
- Full `godot_walk/scripts` suite: **1606 passed, 5 skipped, 94 subtests passed**.
- `backfill` → `labels=18 modules=18 created=0 updated=0 unchanged=18
  conflicted=0` on a re-run (the first run from an empty label directory created
  all 18).
- `validate` → `labels=18 errors=0`.
- `status` → `modules=28 labeled=18 unlabeled=10 accepted=17 rejected=0
  needs-work=0 tabled=1 pairwise=0`.

No frozen or hash-pinned file was edited: `scripts/player.gd`,
`project.godot`, library room scenes, `room_catalog/catalog.json`,
`MATERIAL_LANGUAGE.md`, and `PALETTES.md` are unchanged. New files only: the two
schemas, the label directory, four Python modules, two test modules, and this
evidence folder. No GPU work, no model download, no catalog entry, no push, no
issue close.

## 8. Related

#289 (evidence and gates), #226 (one versioned JSON per module), #276/#280
(audio measurement path stays primary), #288 (tabled canyon v3, not rejected).
