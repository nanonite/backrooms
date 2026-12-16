# #420 — Atmosphere retrospective and atmosphere-match-judge dry-run evidence

Date: 2026-12-16. Companion to
`docs/research/retrospective-atmosphere-demo.md` and the project skill at
`.claude/skills/atmosphere-match-judge/`.

## What is here

- `dry-run/luanti/` — skill verdict and metrics for the step 1 Luanti #418
  final capture (12 tour views, lossless PNG frames from
  `/mnt/sharedOs/backrooms-track-a-runtime/luanti/logs/atmosphere_measure_final/frames`).
  - `checklist.json` — qualitative checks populated from #418 `REPORT.md`,
    `measurements/final/`, layout tests and audio provenance, no operator walk.
  - `metrics/` — fresh unchanged #417 `aesthetic_capture.py` output
    (`metrics.json`, `frames.csv`, SVG plots) on those 12 PNG frames.
  - `verdict.json` / `verdict.md` — **partially_matched**, mean axis score
    0.928, metrics 13 pass / 6 marginal / 1 fail, top 3 fixes and the
    cannot-judge-without-operator-walk list.
- `dry-run/godot/` — same for the step 2 Godot #419 final capture frames from
  `/mnt/sharedOs/backrooms-track-a-runtime/atmosphere-demo-godot/measurements/final/frames`.
  - **partially_matched**, mean axis score 0.901, metrics 10 pass / 7 marginal
    / 3 fail.
- `provenance.json` — hashes of the skill files, retrospective doc, dry-run
  outputs and the step guard/display records used to validate capture
  provenance.

## Provenance and rules

- Dry-run reuses the final lossless PNG frames already captured by #418/#419
  on their private virtual displays; no new GPU capture or operator-display
  connection was made. The judge verified each step's final display record
  (`virtual_display_final.json`: backend `offscreen-egl`/`xvfb`, guard status
  `ok`, display `null`/`:90`) and guard record (`guard_final.json`: ok true).
- Lossless PNG frames were used because the committed 1280x720 JPEG review
  captures alter high-frequency `grain_sigma` enough to flip a rubric status.
- Live capture path for future runs stays
  `.claude/skills/atmosphere-match-judge/scripts/capture_scene.sh` →
  `godot_walk/scripts/virtual_display.sh` (numeric #346 guard, private display
  only). No agent capture targeted the operator display, and the operator
  walk is still required before approval.

## Reproduce the dry-runs

```sh
python3 .claude/skills/atmosphere-match-judge/scripts/judge_atmosphere.py judge \
  --label "step 1 Luanti atmosphere demo (#418) final capture" \
  --engine "Luanti 5.18.1 / offscreen-egl" \
  --frames-dir /mnt/sharedOs/backrooms-track-a-runtime/luanti/logs/atmosphere_measure_final/frames \
  --checklist godot_walk/evidence/2026-12-16-atmosphere-retrospective/dry-run/luanti/checklist.json \
  --display-record godot_walk/evidence/2026-12-16-atmosphere-demo-luanti/provenance/virtual_display_final.json \
  --guard-record godot_walk/evidence/2026-12-16-atmosphere-demo-luanti/provenance/guard_final.json \
  --out-dir godot_walk/evidence/2026-12-16-atmosphere-retrospective/dry-run/luanti

python3 .claude/skills/atmosphere-match-judge/scripts/judge_atmosphere.py judge \
  --label "step 2 Godot PSX atmosphere demo (#419) final capture" \
  --engine "Godot 4.6.3 Forward+ / xvfb" \
  --frames-dir /mnt/sharedOs/backrooms-track-a-runtime/atmosphere-demo-godot/measurements/final/frames \
  --checklist godot_walk/evidence/2026-12-16-atmosphere-retrospective/dry-run/godot/checklist.json \
  --display-record godot_walk/evidence/2026-12-16-atmosphere-demo-godot/provenance/virtual_display_final.json \
  --guard-record godot_walk/evidence/2026-12-16-atmosphere-demo-godot/provenance/guard_final.json \
  --out-dir godot_walk/evidence/2026-12-16-atmosphere-retrospective/dry-run/godot
```

## Constraints

No catalog entries, no frozen file edits, no `CLAUDE.md` edit (proposed line
is in the retrospective), no reference-game asset or audio in the repo or
skill, no git add/commit. The skill directory contains only text/JSON/Python/
shell files.
