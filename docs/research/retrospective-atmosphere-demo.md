# Atmosphere demo retrospective: reference → Luanti → Godot, and the match judge

Date: 2026-12-16. Issue: #420 (step 3 of the atmosphere demo: retrospective and
skill). **Non-commercial research only.**

Covers the chain from design (#416) and aesthetic capture/profile (#417) through
the step 1 Luanti prototype (#418) and step 2 Godot PSX upgrade (#419) to the
new project skill `.claude/skills/atmosphere-match-judge/`. No catalog entry,
frozen file (`catalog.json`, library rooms, `player.gd`, `project.godot`,
`room_catalog/MATERIAL_LANGUAGE.md`) or `CLAUDE.md` was edited; no reference
game asset or audio is in the repository, scenes or skill. Evidence and
dry-run outputs are under
`godot_walk/evidence/2026-12-16-atmosphere-retrospective/`.

## Verdict

- **What worked:** the #416 design gave a shared, deterministic funnel section
  that both engines could build from the same plan (17 regions, 736 m², 53
  fixtures, 7 flicker seeds, 11 view poses, one merge `merge_m1`). The #417
  measurement tool worked unchanged on both engines, and the versioned profile
  (9³ LUT, fog, grain, vignette) gave a portable target set. Bounded recorded
  tuning passes brought both prototypes close to the reference on most colour
  and tone metrics. Original procedural audio was synthesized once and reused
  byte-identically; Godot added real buses, reverb and a 3D positional cue.
  Every capture ran through the private virtual display under the numeric #346
  guard; refusals were respected, not overridden.
- **What did not:** a single lit S1 section cannot reproduce the full-run
  reference content arc (16.5% near-black title/transition frames and 6.9%
  bright highlight pixels), so `black_fraction` and `bright_fraction` remain
  the largest honest gaps. Godot's clipped white lamp panels pushed haze RGB to
  ~0.65 vs 0.44 and continuous lights flattened the darkest corners more than
  Luanti's quantised node light. Luanti 5.18.1 has no reverb/low-pass bus API;
  Godot has real reverb and a shadow-casting flashlight. Per-metric visuals do
  not judge spatial rhythm, sound, scale or direction-without-gates; only an
  operator walk can confirm those.
- **Skill:** `.claude/skills/atmosphere-match-judge/` captures only through
  `scripts/capture_scene.sh` → `godot_walk/scripts/virtual_display.sh`, runs the
  #417 metric set, compares 20 targets with explicit tolerances, scores the
  seven-axis qualitative checklist, and writes a structured verdict with top 3
  fixes and the operator-walk caveat. Dry-runs on the final #418 and #419
  outputs both return **partially matched** (mean axis score 0.928 Luanti /
  0.901 Godot; 13/6/1 and 10/7/3 pass/marginal/fail metrics).

## 1. What worked

### Shared plan and invariants

- #416 defined the convergent funnel with machine-checkable invariants, and
  #418/#419 implemented the same section in two engines: 17 named regions,
  736 m² interior, 3,052 Luanti node cells, 53 ceiling fixtures with light
  levels 0/1/3/6/10/14, 7 flicker fixtures (13.21%), 12 bidirectional graph
  edges, 0 one-way edges, 0 locked gates, 3 entry exits (north/east/south),
  cross-links A↔B and B↔C, return-edge rest alcoves, one `merge_m1` and the lit
  threshold niche. Godot tests asserted equality against the #418 plan
  (including the same 11 view poses and sound cue placement).
- Determinism came from keyed seeds and canonical plans, not runtime state.
  Both scenes passed the same geometry/funnel checks, so engine comparison used
  the same content rather than two different levels.

### Portable measurements and profile

- The unchanged #417 tool `aesthetic_capture.py` (release 0.1.0) measured both
  prototypes over the same 12 tour views (1 s apart, `--fps 1.0 --palette-k
  10`). The resulting 20 metrics were directly comparable across reference,
  Luanti and Godot.
- The #417 profile (`aesthetic_profile_v0_1_0`, `review_status: proposed`)
  supplied the OKLab tone curve, near-neutral warm palette, fog colour
  (`#716d69`), grain sigma (0.01494), vignette strength (0.25228) and bloom
  estimate (0.25). Both demos applied the same profile values with explicitly
  recorded per-engine scales.
- Mean luma, median/95th percentile luma, saturation, OKLab chroma, contrast
  p95−p5, grain, bloom, vignette and warm/cool balance ended within a few
  percent of the target on at least one engine. Luanti landed within 3% on
  saturation, OKLab chroma, contrast std, contrast p95−p5, vignette, grain and
  bloom; Godot landed within 3–4% on mean luma, p50, saturation and grain and
  beat Luanti on warm CCT and warm/cool balance.

### Audio and engine capability

- The ambient bed and directional ping were original procedural Python/NumPy
  synthesis (no reference audio): 48 s stereo loop, −30.0 LUFS, 97.46% energy
  below 120 Hz, centroid 59.44 Hz, correlation 0.9982, zero clipping, loop
  boundary step 0.000251; and a 6 s mono hum cue at −20 LUFS.
- Godot reused the identical OGG bytes and added `Ambient` and `Cue` buses,
  stock `AudioEffectReverb` (wet 0.32, room size 0.48, damping 0.6, predelay
  18 ms) on the cue, and an `AudioStreamPlayer3D` at the merge socket. Luanti
  documented its missing bus/reverb API instead of faking absorption
  coefficients; its room tone stays baked into the bed.

### Process hygiene

- Every render/capture went through `godot_walk/scripts/virtual_display.sh`
  (`--backend xvfb` for Godot Vulkan, `--backend offscreen-egl` for Luanti),
  with guard and display records retained per pass. No `DISPLAY` was targeted
  at the operator's `:1`, and no agent set `OPERATOR_WINDOW=1`.
- Bounded iteration was recorded per pass (`passes/passN/{tuning.json,
  summary.json,changes.md}`): 8 passes + final validation for Luanti, 11 +
  final for Godot. Failed compile/smoke attempts were kept as records rather
  than deleted.
- No frozen file, catalog entry or game asset was touched; evidence captures
  are our own renders, reference imagery stays at ≤320 px thumbnails.

## 2. What did not work

| Failure / limit | Evidence | Cause and consequence |
|---|---|---|
| Full-run reference arc cannot fit one lit S1 section | `black_fraction` 0.007 (Luanti) / 0.028 (Godot) vs 0.165; `bright_fraction` 0.036 / 0.040 vs 0.069 | Reference content set includes title/transition dark frames and bright water/sky frames; a single dim-warm threshold section has neither. Forcing it would require out-of-arc lighting. |
| Godot clipped-white haze | `haze_rgb` (0.651, 0.642, 0.618) vs (0.442, 0.427, 0.411); 50.5% relative gap | Clipped white lamp panels and bloom dominate the bright-calm haze selector; Luanti's tiled lamps stayed at (0.514, 0.500, 0.472), 17.2% off. |
| Godot composition centre-bright | `outer_to_center_ratio` 0.797 vs 1.331; Luanti 1.724 | Generated wall/ceiling layout and centre vignette produce different edge/centre balance from the full reference composition; both engines miss in opposite directions. |
| Godot continuous lights lift darkest corners | `luminance_p05` 0.081 vs 0.059; p25 0.109 vs 0.090; contrast std 0.165 vs 0.190 | Continuous OmniLights smooth the light field; Luanti's quantised node-light propagation creates darker pockets and stronger separation (p05 0.071, p50 0.156, contrast std 0.188). |
| No reverb/occlusion parity in Luanti | Profile S1 `wet=0.32`, `room_size=0.48`, `damping=0.6`, `predelay=18 ms` not applicable; occlusion `none` | Luanti 5.18.1 Lua sound API has no reverb/low-pass bus; Godot applies the profile values. Parity stops at documented engine capability. |
| Profile applied with per-engine scales | Fog, vignette, grain, bloom scales differ between #418 and #419; profile `bloom_estimate.applied_in_prototype=false` | Each engine needed its own scale to reach the same target, which makes tuning harder to compare and means the profile is a target, not a drop-in recipe. |
| Audio wiring mismatch caught late | #418 final validation found plan bed name `ambient_bed` vs Lua `bed`, missing sound-group names and stereo cue, then fixed | A late check after most tuning passes found the sound would not have played correctly; sound wiring needs its own early check, not just metric fit. |
| Initial shading/wiring failures | #419 pass 1 dark/flat due reversed generated quad winding and light cull-mask/layer mismatch; #418 pass 1 dark/flat (mean luma 0.125) | Diagnosis and standalone shader/light tests preceded the recorded tuning passes; deterministic tests caught the issues, but only after initial captures. |
| Reference review thumbnails are lossy | Dry-run on committed 1280x720 JPEG review captures raised `grain_sigma` error enough to flip a pass to fail (Luanti 3.0x tolerance) | JPEG compression alters high-frequency grain; the dry-run was rerun on the runtime lossless PNG final frames to match the step measurements. Review JPEGs should not be used for high-frequency metrics. |
| Human acceptance missing | No operator walk logs or debriefs in #418/#419; all evidence is agent capture | The captures prove render/runtime wiring and static similarity, not how the scene feels to walk, hear, or navigate. |

## 3. Per-metric results: reference vs Luanti vs Godot

Reference targets are the #417 content-frame fit (475 of 1 560 frames with
`black_fraction <= 0.5`). Distances are absolute / relative to target; the
rubric status uses the explicit tolerances in
`.claude/skills/atmosphere-match-judge/references/targets.json`.

| Metric | Axis | Reference target | Luanti #418 | Dist / rel / rubric | Godot #419 | Dist / rel / rubric | Closer |
|---|---|---:|---:|---|---:|---|---|
| mean_luma | light | 0.21500 | 0.22424 | 0.00924 / 4.3% / pass | 0.20772 | 0.00728 / 3.4% / pass | Godot |
| mean_linear_luminance | light | 0.10479 | 0.08352 | 0.02127 / 20.3% / marginal | 0.07745 | 0.02734 / 26.1% / marginal | Luanti |
| luminance_p05 | light | 0.05894 | 0.07062 | 0.01168 / 19.8% / pass | 0.08074 | 0.02180 / 37.0% / marginal | Luanti |
| luminance_p25 | light | 0.09000 | 0.11223 | 0.02223 / 24.7% / marginal | 0.10929 | 0.01929 / 21.4% / marginal | Godot |
| luminance_p50 | light | 0.14319 | 0.15636 | 0.01317 / 9.2% / pass | 0.14940 | 0.00621 / 4.3% / pass | Godot |
| luminance_p75 | light | 0.29278 | 0.25444 | 0.03834 / 13.1% / pass | 0.23168 | 0.06110 / 20.9% / marginal | Luanti |
| luminance_p95 | light | 0.62285 | 0.61860 | 0.00425 / 0.7% / pass | 0.59316 | 0.02969 / 4.8% / pass | Luanti |
| black_fraction | light | 0.16500 | 0.00704 | 0.15796 / 95.7% / fail | 0.02813 | 0.13687 / 83.0% / fail | Godot |
| bright_fraction | light | 0.06890 | 0.03634 | 0.03256 / 47.3% / marginal | 0.04007 | 0.02883 / 41.8% / marginal | Godot |
| saturation_mean | colour | 0.29400 | 0.29056 | 0.00344 / 1.2% / pass | 0.29227 | 0.00173 / 0.6% / pass | Godot |
| oklab_chroma_mean | colour | 0.01433 | 0.01462 | 0.00029 / 2.0% / pass | 0.01556 | 0.00123 / 8.6% / pass | Luanti |
| contrast_std | light | 0.19000 | 0.18756 | 0.00244 / 1.3% / pass | 0.16451 | 0.02549 / 13.4% / marginal | Luanti |
| contrast_p95_p5 | light | 0.56400 | 0.54798 | 0.01602 / 2.8% / pass | 0.51242 | 0.05158 / 9.1% / pass | Luanti |
| cct_kelvin_median | colour | 5023.3 K | 5573.9 K | 550.6 K / 11.0% / marginal | 5492.2 K | 468.9 K / 9.3% / pass | Godot |
| warm_cool_index | colour | 0.11000 | 0.09409 | 0.01591 / 14.5% / pass | 0.11772 | 0.00772 / 7.0% / pass | Godot |
| haze_rgb | fog | (0.4417, 0.4267, 0.4113) | (0.5138, 0.5002, 0.4725) | 0.07349 / 17.2% / marginal | (0.6509, 0.6422, 0.6183) | 0.21553 / 50.5% / fail | Luanti |
| vignette_index | fog | 0.25200 | 0.24691 | 0.00509 / 2.0% / pass | 0.28884 | 0.03684 / 14.6% / marginal | Luanti |
| outer_to_center_ratio | fog | 1.33100 | 1.72389 | 0.39289 / 29.5% / marginal | 0.79701 | 0.53399 / 40.1% / fail | Luanti |
| grain_sigma | light | 0.01494 | 0.01482 | 0.00012 / 0.8% / pass | 0.01507 | 0.00013 / 0.9% / pass | Luanti |
| bloom_halo | light | 0.25000 | 0.24361 | 0.00639 / 2.6% / pass | 0.27766 | 0.02766 / 11.1% / pass | Luanti |

Totals: mean relative gap (20 metrics) **Luanti 0.1600 vs Godot 0.2040**;
Luanti is closer on 12/20 metrics, Godot on 8/20 (mean luma, p25, p50,
black fraction, saturation, CCT, warm/cool, bright fraction). Under the skill
rubric with explicit tolerances, Luanti has 13 pass / 6 marginal / 1 fail;
Godot has 10 pass / 7 marginal / 3 fail. Interestingly Godot is closer on
`black_fraction` only because its continuous light darkens more pixels than
Luanti's node-lit rooms, but both miss the full-run target.

### Recorded tuning trajectory

| Engine | Passes | Baseline → final mean luma | Baseline → final contrast std | Largest final gap | Key diagnostic / step |
|---|---:|---|---|---:|---|
| Luanti #418 | 8 + final validation | 0.125 → 0.224 | 0.032 → 0.188 | black_fraction (95.7%) | SDL key-injection compile fallback; custom light curve/gamma; final found and fixed bed/cue wiring names and mono cue. |
| Godot #419 | 11 + final | 0.125 → 0.208 | 0.103 → 0.165 | haze_rgb (50.5%) / outer-to-centre | Diagnosed reversed quad winding and light cull-mask/layer mismatch with standalone shader/light tests before recorded tuning; matched Luanti via propagation masks and role energy scales. |

Per-pass tables are in
`godot_walk/evidence/2026-12-16-atmosphere-demo-{luanti,godot}/passes/` and
their `REPORT.md` sections 4–5.

## 4. What the metrics miss (perceptual aspects)

- **Spatial rhythm.** The metric set averages frame statistics over fixed tour
  stills. It does not measure how rooms sequence (tight connector → dim room →
  dark rest pocket → landmark bar → merge), whether the rhythm of light and
  darkness creates anticipation, how long one dwells, or how quickly landmarks
  recur. Two scenes with identical 20 metrics can have very different pacing.
- **Sound.** `aesthetic_capture.py` ignores audio entirely. The demos have
  separate offline audio metrics (LUFS, spectral centroid, band shares, loop
  boundary, clipping, correlation), but the profile/rubric has no audio target
  table and the captures run with dummy/offline audio. Localisation, in-room
  loudness, reverb feel, masking, harshness, stereo width and listening fatigue
  cannot be inferred from numbers; Godot's bus reverb and Luanti's baked room
  tone are only structurally different in config, not perceptually compared.
- **Scale.** Room sizes, ceiling height and 1 m cells are known from the plan,
  not perceived from frames. `fog.density` was fitted with a nominal 10 m depth
  and `outer_to_center_ratio` fallback, so the numbers do not show whether the
  ceiling feels 3 m high, whether doorways feel 3 m wide, or whether walking
  speed matches the visual scale.
- **Direction-without-gates.** The graph validator proves 0 one-way edges,
  0 locked gates and convergence to one merge. It cannot show whether a player
  *feels* free choosing among three doors, whether a doorway reads as a
  permission check, whether the guide lamp is noticed before the landmark, or
  whether the hum cue is localisable without headphones. That is explicit
  operator-walk territory in #416 §6.
- **Temporal light and flicker.** The profile targets are static-frame
  statistics; flicker is verified from server logs/patterns (7 fixtures,
  13.21%, 8 Hz keyed) rather than perceived. Comfort, photosensitivity and
  subtle motion are not scored.
- **Material and geometry coherence.** Aggregated palette/chroma/CCT can match
  while tiles repeat visibly, UVs stretch, seams show between rooms, or a
  shader clips highlights into a white wash (as Godot haze shows indirectly).
- **Mood, arc and operator experience.** Calm/unease/curiosity/release,
  confidence, motion sickness, fatigue, free-recall maps and approval are not
  in any frame metric.
- **Full-arc mismatch.** The reference targets describe a full 13-minute
  capture content set (with title/transition blacks and bright water/sky
  frames), while the demos are one lit S1 threshold section. Metrics punish
  the content mismatch rather than a failure of the S1 atmosphere itself; a
  section-level target set or operator-walk rubric is needed for single-section
  review.

## 5. Process lessons

### Guards and virtual display

- The #346 guard is numeric and non-negotiable: free VRAM ≥ 8 GiB, RAM
  available including reclaimable ARC ≥ 32 GiB, at most one own GPU process.
  #417 recorded three refusals (31.779, 31.954 and 27.279 GiB RAM), kept the
  refusal records, and did not bypass or edit the guard. #418/#419 passed
  every run (free VRAM ~9.2–9.45 GiB, RAM ~41–45.5 GiB including ARC, own
  processes 0 at precheck). Operator `solidcraft` processes were recorded and
  never touched.
- All agent GUI/render/capture commands go through the committed wrapper
  `godot_walk/scripts/virtual_display.sh` (Godot: `xvfb` Vulkan; Luanti:
  `offscreen-egl`). The wrapper discards inherited display variables, picks a
  private display ≥ :90, runs the guard before starting anything, and writes
  guard/display records. `test_virtual_display_guard.py` scans live scripts
  for operator-display use. Operator walk launchers require explicit
  `OPERATOR_WINDOW=1` and use the caller's own display.
- The skill's `capture_scene.sh` follows the same path and refuses
  `OPERATOR_WINDOW=1` or an operator-display argument before calling the
  wrapper; `judge_atmosphere.py` refuses a display record whose guard did not
  pass or whose display is not a private ≥ :90 display/null EGL.

### Loop behaviour

- Bounded recorded passes beat one long unbounded tweak loop: both engines
  followed `tuning.json` → capture → `summary.json`/distance table →
  `changes.md`, with the final validation capture separate. The remaining
  gaps were diagnosed as content-arc or engine limits instead of forcing
  out-of-arc settings.
- Keep diagnostic captures separate from recorded passes. Godot's reversed
  winding/light-cull diagnosis and Luanti's compile fallback were diagnosed
  with standalone tests/smoke logs; failed attempts stayed recorded.
- Verify wiring at the start, not only at final validation: the Luanti final
  pass found the sound alias/name mismatch and stereo cue after eight passes.
  Static tests for plan/layout invariants were strong; runtime wiring checks
  (handles valid, buses created, plays counted) should be as early as geometry
  tests.
- Metric frame format matters: run the #417 tool on lossless PNG frames, not
  the JPEG review captures. In the dry-run, JPEG grain compression flipped
  `grain_sigma` from pass to fail; the evidence dry-run therefore uses the
  runtime final PNG frames (the same frames measured by #418/#419).

## 6. Skill dry-run on step 1 and step 2 outputs

Skill files:

- `.claude/skills/atmosphere-match-judge/SKILL.md` — capture → checklist →
  judge workflow and limitations.
- `references/targets.json` — 20 numeric targets with explicit
  relative/absolute tolerances, axis mapping, 27 qualitative checks and the
  cannot-judge list; numeric targets and own-words descriptions only.
- `references/rubric.md` — tolerance table, checklist scoring, verdict rule,
  output contract.
- `scripts/capture_scene.sh` — delegates to
  `godot_walk/scripts/virtual_display.sh` and records guard/display; no
  operator display.
- `scripts/judge_atmosphere.py` — runs the unchanged #417 metric tool,
  evaluates metrics/checklist/axes, writes `verdict.json` and `verdict.md`
  with top 3 fixes and the operator-walk caveat.

Dry-run commands used the final runtime lossless PNG frames from #418/#419
(same 12 views and same order), each step's final guard/display records, and
checklists populated from the step reports/measurements/plans with no operator
walk. Outputs: `godot_walk/evidence/2026-12-16-atmosphere-retrospective/
dry-run/{luanti,godot}/` (`checklist.json`, `metrics/`, `verdict.json`,
`verdict.md`).

| Axis | Luanti #418 score / status | Godot #419 score / status |
|---|---|---|
| light | 0.944 / partial | 0.799 / partial |
| colour | 0.911 / pass | 1.000 / pass |
| fog | 0.740 / partial | 0.509 / partial |
| sound_bed | 0.900 / pass | 1.000 / pass |
| pacing | 1.000 / pass | 1.000 / pass |
| funnel_direction | 1.000 / pass | 1.000 / pass |
| scale | 1.000 / pass | 1.000 / pass |
| **Verdict** | **partially_matched** (mean 0.928; 13 pass / 6 marginal / 1 fail metrics) | **partially_matched** (mean 0.901; 10 pass / 7 marginal / 3 fail metrics) |

Dry-run top 3 fixes generated by the skill:

- **Luanti #418:** (1) deepen sealed dark pockets / lower fill floor for
  `black_fraction` (0.007 vs 0.165; 2.74x tolerance); (2) rebalance
  outer/centre composition for `outer_to_center_ratio` (1.724 vs 1.331; 1.97x);
  (3) lift a local bright landmark/lamp highlight for `bright_fraction`
  (0.036 vs 0.069; 1.58x). Qualitative partials: CCT slightly high (5574 K vs
  5023 K) and Luanti cannot apply bus reverb.
- **Godot #419:** (1) stop clipped white lamp panels/bloom washing the haze
  toward white for `haze_rgb` (0.651 vs 0.442; 3.37x tolerance); (2) rebalance
  centre-bright composition/vignette for `outer_to_center_ratio` (0.797 vs
  1.331; 2.67x); (3) deepen sealed dark pockets for `black_fraction` (0.028 vs
  0.165; 2.37x). Qualitative fail: clipped highlight panels; partials on fog
  depth and radial balance.

Both verdicts state that they judge static frames/static evidence only and
cannot judge direction confidence, free-vs-forced choice, real-time pacing or
dwell, in-room audio/localisation, flicker/motion comfort, collision/camera
feel, live landmark recall, perceived scale/mood or give operator approval.

## 7. Next steps

1. **Operator walk first.** With `OPERATOR_WINDOW=1` on their own desktop, the
   operator walks the Luanti (`atmosphere_walk.sh`) and Godot
   (`scene/operator_walk.sh`) step scenes, records a blind-walk log/debrief
   per #416 §6, and compares which cues survive each engine. Until then neither
   demo is acceptance-approved.
2. **Recalibrate the rubric after the walk.** The explicit tolerances are
   starting bands; compare operator judgments against the 20-metric table and
   adjust tolerances (especially composition-dependent `black_fraction`,
   `bright_fraction`, `outer_to_center_ratio` and `haze_rgb`) rather than
   fitting a single scene blindly.
3. **Add time and audio evidence to the judge.** Extend the checklist/verdict
   input with #416 §6 walk logs (dwell, branch choices, stuck events, landmark
   recall), temporal flicker metrics, and audio measurements (LUFS, spectral
   centroid, band shares, loop boundary, clipping, cue schedule, bus/reverb
   presence) while keeping sound localisation/comfort in the operator-only
   list until a walk tests it. Consider section-level reference targets for
   single-section demos and keep full-arc targets for the 4-section build.
4. **Address the top static fixes:** Godot clamped white lamp panels/bloom and
   stronger separation in the darkest pockets; both engines rebalance the
   outer/centre composition or document it as content-set difference; Luanti
   records the reverb/occlusion engine limit or adds a client-side approximation
   if an engine path appears. Add an early runtime audio wiring check to the
   capture scripts.
5. **Propose a CLAUDE.md line (not edited by this issue):**

   ```markdown
   - **Atmosphere match judge:** `.claude/skills/atmosphere-match-judge/` judges a demo scene against the #417 profile (capture via its `capture_scene.sh` → `virtual_display.sh`; numeric targets and own-words only, no game assets). A static verdict never replaces the operator walk.
   ```
6. **Extend beyond one section:** build the remaining sections/arc (or a
   multi-section demo) so profile `section_overrides` and the #416 pacing arc
   (30–45 min) can be judged as a whole, using the same skill plus walk logs.
