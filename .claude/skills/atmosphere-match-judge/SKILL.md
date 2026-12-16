---
name: atmosphere-match-judge
description: Judge a demo scene against the original backrooms atmosphere (light, colour, fog, sound bed, pacing, funnel/direction-without-gates, scale) using the #417 aesthetic metrics with explicit tolerances, a qualitative checklist and a structured matched/partially/not-matched verdict with top 3 fixes. Use when asked to score, review or verify whether a demo scene matches the target atmosphere, or to dry-run the atmosphere match judge on captured step outputs. Captures only on the private virtual display; never replaces the operator walk.
---

# Atmosphere Match Judge

Judge **only** whether a demo scene matches the original atmosphere defined by
the #416 navigator and the #417 aesthetic profile. Do not use this skill to
edit scenes, admit assets, add catalog entries, tune lighting for the user or
claim operator approval. Targets are numeric and own-words descriptions only;
never copy a reference game frame, asset or audio into the skill or evidence.

Read `references/rubric.md` and `references/targets.json` before judging.

## Workflow

1. **Prepare frames on the virtual display.** Never open a window on the
   operator display and never set DISPLAY to `:1`. Capture only through
   `scripts/capture_scene.sh`, which delegates to
   `godot_walk/scripts/virtual_display.sh`. Give it a capture command that
   writes PNG/JPG views into `--frames-out` (the same path is exported as
   `ATMOSPHERE_JUDGE_FRAMES_OUT`). For the atmosphere demos the existing
   capture scripts write 1280x720 tour views in fixed order:

   ```sh
   # Godot PSX demo on private Xvfb (Vulkan)
   .claude/skills/atmosphere-match-judge/scripts/capture_scene.sh \
     --backend xvfb --resolution 1280x720 \
     --guard-out <evidence>/provenance/guard.json \
     --record <evidence>/provenance/display.json \
     --log-dir <runtime>/logs --frames-out <runtime>/frames \
     -- bash godot_walk/evidence/2026-12-16-atmosphere-demo-godot/scripts/capture_atmosphere_demo.sh <tag> <runtime>/frames

   # Luanti demo on private offscreen EGL (stage its screenshots into frames-out)
   .claude/skills/atmosphere-match-judge/scripts/capture_scene.sh \
     --backend offscreen-egl --resolution 1280x720 \
     --guard-out <evidence>/provenance/guard.json \
     --record <evidence>/provenance/display.json \
     --log-dir <runtime>/logs --frames-out <runtime>/frames \
     -- bash <capture-script>
   ```

   Every run records a numeric #346 guard result (free VRAM >= 8 GiB, RAM
   including reclaimable ARC >= 32 GiB, at most one own GPU process) and a
   virtual-display record. The guard is never overridden or edited. If it
   refuses, keep each refusal record, wait and re-check a few times, then stop
   and report the blocker. Do not touch operator GPU processes. Keep lossless
   PNG frames for measurement; do not measure high-frequency grain from review
   JPEGs (compression changes `grain_sigma`).
2. **Fill the qualitative checklist.** Copy the template with
   `scripts/judge_atmosphere.py template --out checklist.json` and set each
   check to `pass`, `partial`, `fail` or `unknown` with a short evidence note
   citing the scene plan, runtime log, audio measurement or captured view.
   Leave items `unknown` when you have no evidence; do not guess.
3. **Run the judge** (it runs the unchanged #417 metric tool on the frames,
   compares all 20 metrics to the profile targets with explicit tolerances in
   `references/targets.json`, merges the seven axes and writes the verdict):

   ```sh
   .claude/skills/atmosphere-match-judge/scripts/judge_atmosphere.py judge \
     --label "<scene label>" --engine "<engine>" \
     --frames-dir <frames> --checklist checklist.json \
     --display-record <evidence>/provenance/display.json \
     --guard-record <evidence>/provenance/guard.json \
     --out-dir <out>
   ```

   Use `--metrics-json <existing metrics.json>` to re-judge an existing #417
   measurement without re-running the metric tool; the capture records are
   still required.
4. **Report the structured verdict.** `verdict.json` / `verdict.md` contain
   the verdict (`matched`, `partially_matched` or `not_matched`), per-axis
   scores and statuses, the 20-metric table, the checklist result, the top 3
   fixes and the cannot-judge-without-operator-walk list. Always state plainly
   what the static verdict cannot judge: perceived direction/free-vs-forced
   choice, real-time pacing/dwell/total duration, in-room audio localisation
   and comfort, flicker/motion comfort, collision/camera feel, live landmark
   recall, perceived scale/mood and operator approval.

## Rules

- One job only: judge a demo scene against the original atmosphere.
- Never use the operator display (`:1`); all capture goes through the private
  virtual-display wrapper and its guard records.
- No game assets in this skill or its evidence; only numeric targets, hashes
  and own-words descriptions.
- A `matched` verdict is static-evidence-only and never operator approval.
- Do not edit `CLAUDE.md`, frozen files, catalog entries or library rooms.
