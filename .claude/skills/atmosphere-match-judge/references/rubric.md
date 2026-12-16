# Atmosphere-match rubric (v1)

Judge a demo scene against the original atmosphere defined by the #416
atmosphere navigator and the #417 aesthetic profile (`aesthetic_profile_v0_1_0`,
`review_status: proposed`). This rubric carries numeric targets and own-words
descriptions only. It contains no reference game frame, texture, audio or other
game asset.

## What this skill judges

It answers one question: **does this demo scene match the target atmosphere as
far as captured frames and static evidence can show?**

It does **not** admit assets, edit a catalog, tune the scene for you, copy a
reference asset, grade an operator walk, or replace operator approval.

## 1. Capture and measurement contract

1. Capture through `scripts/capture_scene.sh`, which calls the committed
   `godot_walk/scripts/virtual_display.sh` wrapper. Every run gets a fresh
   numeric #346 guard record (free VRAM >= 8 GiB, RAM including reclaimable ARC
   >= 32 GiB, at most one own GPU process) and a virtual-display record. Never
   set the display to the operator's `:1`; never bypass or edit the guard. If
   the guard refuses, record the refusal, wait and re-check a few times, then
   stop and report.
2. Keep each scene's view set fixed and ordered (for the atmosphere demo: the
   12 tour views `spawn_entry` through `walk_end` at 1280x720). Measure
   lossless PNG frames; review JPEGs change high-frequency `grain_sigma`.
   Capture frames are our own renders; keep raw captures outside the repo or
   under ignored capture paths.
3. Run the unchanged #417 metric tool
   `godot_walk/scripts/aesthetic_capture.py` on the frames directory at
   `--fps 1.0 --palette-k 10 --fixed-interval 1.0 --min-section-seconds 1.0`.
   The wrapper `scripts/judge_atmosphere.py` does this automatically.
4. Compare the resulting 20-metric summary with `targets.json` (the #417
   content-frame fit: 475 of 1 560 reference frames with
   `black_fraction <= 0.5`).

## 2. Explicit metric tolerances

Effective tolerance = `max(absolute, relative * |target|)`. For `haze_rgb`, the
distance is the largest per-channel absolute difference and the tolerance is
`max(0.01, 0.15 * mean(target))`. Deviation = distance / tolerance.

| Metric | Axis | Target | Rel. tol | Abs. floor |
|---|---|---:|---:|---:|
| mean_luma | light | 0.215 | 8% | 0.005 |
| mean_linear_luminance | light | 0.10479 | 15% | 0.005 |
| luminance_p05 | light | 0.05894 | 20% | 0.005 |
| luminance_p25 | light | 0.09 | 20% | 0.005 |
| luminance_p50 | light | 0.14319 | 12% | 0.005 |
| luminance_p75 | light | 0.29278 | 15% | 0.005 |
| luminance_p95 | light | 0.62285 | 8% | 0.005 |
| black_fraction | light | 0.165 | 35% | 0.02 |
| bright_fraction | light | 0.0689 | 30% | 0.01 |
| saturation_mean | colour | 0.294 | 8% | 0.01 |
| oklab_chroma_mean | colour | 0.01433 | 15% | 0.001 |
| contrast_std | light | 0.19 | 12% | 0.005 |
| contrast_p95_p5 | light | 0.564 | 12% | 0.005 |
| cct_kelvin_median | colour | 5023.3 K | 10% | 100 K |
| warm_cool_index | colour | 0.11 | 20% | 0.015 |
| haze_rgb | fog | (0.4417, 0.4267, 0.4113) | 15% of mean | 0.01 |
| vignette_index | fog | 0.252 | 12% | 0.01 |
| outer_to_center_ratio | fog | 1.331 | 15% | 0.05 |
| grain_sigma | light | 0.01494 | 10% | 0.001 |
| bloom_halo | light | 0.25 | 12% | 0.005 |

Status per metric: **pass** if deviation <= 1.0, **marginal** if <= 2.0,
**fail** if > 2.0. Metric score is 1.0 inside tolerance and falls linearly to
0.0 at 3x tolerance. Tolerances are explicit starting bands, not claims of
perceptual equivalence; revisit them after operator walks.

Note: `black_fraction` and `bright_fraction` targets come from a full reference
run that contains dark transition/title frames and bright water/sky frames. A
single lit S1 section can legitimately miss them; report the gap and its cause
rather than crushing the scene to fit.

## 3. Qualitative checklist

The checklist covers seven axes. Each check is scored **pass** (1.0),
**partial** (0.5), **fail** (0.0) or **unknown** (not counted, blocks a
`matched` verdict). Evidence must cite the scene plan, runtime log, audio
measurement or captured view. Full questions and fix hints are in
`targets.json` under `qualitative_checks`.

### Light (`light`)

- `l_lamps_readable`: warm guide lamp from spawn, brighter landmark/threshold,
  darker rest gaps; hierarchy without UI markers.
- `l_flicker_sparse`: sparse (~12-15% fixtures) ~8 Hz keyed dim swaps, brief
  duty, no full-screen strobe.
- `l_flashlight`: player-held toggleable flashlight, on by default, weaker than
  main landmark lighting.
- `l_highlights_hold`: lamps/highlights keep texture; no large clipped white
  wash or flat veil.

### Colour (`colour`)

- `c_neutral_warm`: near-neutral warm grey concrete, restrained saturation.
- `c_warm_highlights`: highlights around 5000 K with small positive warm/cool
  balance; neither icy blue nor deep orange.
- `c_materials_consistent`: one coherent tile/material set across rooms, no
  seams, UV stretch or colour banding.

### Fog (`fog`)

- `f_depth_haze`: warm-grey haze softens distance while keeping doorways and
  landmarks legible.
- `f_radial_balance`: soft vignette/radial falloff; edges are not obviously
  brighter unless a fixture is there.
- `f_dark_pockets_survive`: sealed gaps and rest alcoves stay visibly darker
  than lit rooms.

### Sound bed (`sound_bed`)

- `s_low_continuous`: original seamless stereo loop near -30 LUFS, ~97% energy
  below 120 Hz, near-mono correlation ~0.998, no clipping or gap.
- `s_modal_punctuation`: rare soft low-mid modal swells, not music or a short
  attention-grabbing loop.
- `s_directional_cue`: quiet mono positional hum at the merge socket, about
  every 14 s, not a siren and never a gate.
- `s_room_tone`: dry-to-mid short reverb (~0.32 wet, 0.48 room size, 18 ms
  predelay) or equivalent baked room tone, with engine limits recorded.
- `s_original_audio`: every sound is original synthesis/recording; no
  reference-game or third-party audio.

### Pacing (`pacing`)

- `p_immediate_start`: player can move at once; first guide cue appears in the
  opening seconds; no passive intro over ~90 s.
- `p_threshold_arc`: S1 Threshold/Arrival shape — dim warm entry, one landmark,
  cross-links/loops, merge and lit threshold niche.
- `p_no_hard_gates`: no locked doors, keys, switches, objective markers or
  one-way traps.
- `p_dwell_rhythm`: dim lanes, landmark and quiet rest pockets alternate so
  there is somewhere to pause and listen.

### Funnel / direction-without-gates (`funnel_direction`)

- `d_graph_converges`: all edges bidirectional, zero locked gates, 2-3 entry
  exits, loops/cross-links, every node reaches one merge.
- `d_cues_not_ui`: direction comes from light contrast, landmark sightline and
  directional hum, not HUD arrows/labels.
- `d_visible_exits_real`: every visible doorway/exit is real and reachable; no
  decorative locked-looking door.
- `d_landmark_recall`: one clear landmark/merge feature a fresh observer can
  name from the captures.

### Scale (`scale`)

- `k_s1_room_scale`: 2.4-3.2 m clear height, roughly 9-13 m rooms, 3 m branch
  openings.
- `k_path_and_sightline`: compact spawn-to-merge path (~32 m in the demo), fog
  shortens long views, no huge open hall.
- `k_human_fixtures`: 1 m cells, 16 px tiles, lamps, doorways and eye height
  read human-sized.
- `k_engine_scale_match`: 1 cell maps to 1 m across engines with matching
  ceiling/eye height and view poses.

## 4. Axis scores and verdict

- Axis score: for axes with metrics (`light`, `colour`, `fog`), average the
  metric scores and the known checklist scores with equal total weight
  (0.5 metric mean + 0.5 checklist mean). For `sound_bed`, `pacing`,
  `funnel_direction` and `scale`, use the known checklist mean. If one
  component is absent, use the other and flag the gap.
- Axis status: **pass** >= 0.8 and no failed component; **partial** >= 0.5;
  **fail** < 0.5. With no evidence an axis is **unknown**.
- **matched**: all seven axes pass, zero metric failures (> 2x tolerance), zero
  qualitative check failures and zero unknowns. Still print the operator-walk
  caveat: the verdict is static evidence only.
- **not_matched**: mean known axis score < 0.5, or any structural axis
  (`light`, `sound_bed`, `funnel_direction`) scores < 0.5.
- **partially_matched**: everything else, including any unknown checklist
  item.

## 5. Output contract

`judge_atmosphere.py` writes into `--out-dir`:

- `metrics/` (when frames were measured): #417 `metrics.json`, `frames.csv` and
  SVG plots.
- `verdict.json`: capture provenance, per-metric table with tolerance and
  status, qualitative check statuses, seven axis scores/statuses, verdict,
  verdict reason, top-3 fixes, and the explicit cannot-judge list.
- `verdict.md`: the same result in a short readable report.

## 6. What cannot be judged without the operator walking

State these every time; never upgrade a static verdict to operator approval:

- Perceived direction confidence and free-vs-forced feeling at decision hubs.
- Real-time pacing/dwell/total walk time, backtracking and stuck events.
- Audio localisation, in-room loudness, reverb feel, masking, harshness and
  listening fatigue (captures use dummy/offline audio).
- Flicker comfort/photosensitivity, motion sickness and movement speed feel.
- Collision smoothness, camera/head-bob comfort and live geometry snags.
- Landmark/route recall from eye level while walking, live doorway reading.
- Perceived scale, mood/arc and final operator approval.
