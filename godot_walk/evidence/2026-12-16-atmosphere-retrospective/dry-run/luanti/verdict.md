# Atmosphere-match verdict: step 1 Luanti atmosphere demo (#418) final capture

- Engine: `Luanti 5.18.1 / offscreen-egl`
- Verdict: **partially_matched**
- Reason: mean axis score 0.928; metric pass/marginal/fail 13/6/1; non-pass axes: light=partial, fog=partial; unknown qualitative checks: 0
- Judge: atmosphere-match-judge 1.0.0
- Capture: offscreen-egl display=None (guard ok, virtual display only)

## Axis scores

| Axis | Score | Status | Metric mean | Qualitative mean |
|---|---:|---|---:|---:|
| light | 0.944 | partial | 0.888 | 1.000 |
| colour | 0.911 | pass | 0.988 | 0.833 |
| fog | 0.740 | partial | 0.814 | 0.667 |
| sound_bed | 0.900 | pass | - | 0.900 |
| pacing | 1.000 | pass | - | 1.000 |
| funnel_direction | 1.000 | pass | - | 1.000 |
| scale | 1.000 | pass | - | 1.000 |

## Metric table (20 targets)

| Metric | Axis | Ours | Target | Tolerance | Deviation | Status |
|---|---|---:|---:|---:|---:|---|
| mean_luma | light | 0.22424 | 0.215 | 0.0172 | 0.5372 | pass |
| mean_linear_luminance | light | 0.08352 | 0.10479 | 0.01572 | 1.3532 | marginal |
| luminance_p05 | light | 0.07062 | 0.05894 | 0.01179 | 0.9908 | pass |
| luminance_p25 | light | 0.11223 | 0.09 | 0.018 | 1.235 | marginal |
| luminance_p50 | light | 0.15636 | 0.14319 | 0.01718 | 0.7665 | pass |
| luminance_p75 | light | 0.25444 | 0.29278 | 0.04392 | 0.873 | pass |
| luminance_p95 | light | 0.6186 | 0.62285 | 0.04983 | 0.0853 | pass |
| black_fraction | light | 0.00704 | 0.165 | 0.05775 | 2.7352 | fail |
| bright_fraction | light | 0.03634 | 0.0689 | 0.02067 | 1.5752 | marginal |
| saturation_mean | colour | 0.29056 | 0.294 | 0.02352 | 0.1463 | pass |
| oklab_chroma_mean | colour | 0.01462 | 0.01433 | 0.00215 | 0.1349 | pass |
| contrast_std | light | 0.18756 | 0.19 | 0.0228 | 0.107 | pass |
| contrast_p95_p5 | light | 0.54798 | 0.564 | 0.06768 | 0.2367 | pass |
| cct_kelvin_median | colour | 5573.9 | 5023.3 | 502.33 | 1.0961 | marginal |
| warm_cool_index | colour | 0.09409 | 0.11 | 0.022 | 0.7232 | pass |
| haze_rgb | fog | (0.5138, 0.5002, 0.4725) | (0.4417, 0.4267, 0.4113) | 0.06399 | 1.1486 | marginal |
| vignette_index | fog | 0.24691 | 0.252 | 0.03024 | 0.1683 | pass |
| outer_to_center_ratio | fog | 1.7239 | 1.331 | 0.19965 | 1.9679 | marginal |
| grain_sigma | light | 0.01482 | 0.01494 | 0.00149 | 0.0803 | pass |
| bloom_halo | light | 0.24361 | 0.25 | 0.03 | 0.213 | pass |

Metric counts: pass 13, marginal 6, fail 1.

## Qualitative checklist

### light

- `l_lamps_readable`: **pass** — Report §2-3: guide lamp visible from spawn, 7-tile landmark bar in lane B, dead fixtures and dark rest gaps; final view 00/05/07 captures.
- `l_flicker_sparse`: **pass** — 7/53 fixtures (13.21%) flicker on keyed 32-step/0.125 s (8 Hz) patterns; final server log 7 lamps, 1090 swaps over 361 steps, no full-screen strobe.
- `l_flashlight`: **pass** — Mod-managed air-like flashlight node (light_source 10) follows look vector, on by default, /atmo_flashlight toggles; final 23 placements.
- `l_highlights_hold`: **pass** — Lamp tiles read warm-white with modest bloom 0.19; white_clip_fraction 0.0093, no large clipped wash reported.

### colour

- `c_neutral_warm`: **pass** — Final saturation 0.2906 vs 0.294 and OKLab chroma 0.01462 vs 0.01433; 17 own near-neutral concrete/lamp tiles.
- `c_warm_highlights`: **partial** — Median CCT 5573.9 K is 11% above the 5023.3 K target; warm/cool 0.094 vs 0.110; reads slightly cooler/less warm than target.
- `c_materials_consistent`: **pass** — Deterministic 16x16 concrete/floor/ceiling/lamp tile set (17 PNGs) shared across all rooms; no seam or mismatch recorded.

### fog

- `f_depth_haze`: **partial** — Warm-grey #716d69 fog/sky present and depth reads, but haze RGB (0.514, 0.500, 0.472) is 17% above target (0.442, 0.427, 0.411).
- `f_radial_balance`: **partial** — Vignette 0.2469 matches 0.252, but outer/centre ratio 1.724 vs 1.331 means composition is edge-bright in several views.
- `f_dark_pockets_survive`: **pass** — Report §4: rest alcove mean luma 0.097 vs lit merge 0.329; dark gap and rest alcove remain visibly darker than lit rooms.

### sound_bed

- `s_low_continuous`: **pass** — Report §3/§4: 48 s stereo original loop, -30.0 LUFS, 97.46% energy <120 Hz, centroid 59.44 Hz, correlation 0.9982, zero clipping, loop boundary step 0.000251; bed handle valid.
- `s_modal_punctuation`: **pass** — Two low modal blooms at 17 s and 39 s in the 48 s procedural loop; no melodic or rhythmic hook.
- `s_directional_cue`: **pass** — Original 6 s mono hum cue at merge west socket: -20 LUFS source, -8 dB, 48 m max distance, every 14 s; final capture 4 valid cue plays.
- `s_room_tone`: **partial** — Luanti 5.18.1 Lua API has no reverb/low-pass bus; room tone baked into bed, occlusion none (engine limit documented).
- `s_original_audio`: **pass** — Procedural Python/NumPy synthesis in demo_audio.py; no reference-game or third-party audio; provenance hashes recorded.

### pacing

- `p_immediate_start`: **pass** — Spawn at entry west end facing guide lamp; movement available immediately; no passive intro in plan or capture tour.
- `p_threshold_arc`: **pass** — Layout: dim warm entry, lane A dim room + dark alcove, lane B 7-tile landmark bar, lane C loop/rest alcove, merge_m1 with 4-tile lit threshold row and threshold alcove.
- `p_no_hard_gates`: **pass** — Validated layout: 12 bidirectional graph edges, 0 one-way edges, 0 locked gates/keys/switches; no HUD objective markers.
- `p_dwell_rhythm`: **pass** — Plan alternates dim lanes, brighter landmark and quiet rest alcoves; actual dwell and listening behaviour remain operator-walk items.

### funnel_direction

- `d_graph_converges`: **pass** — Geometry validation: 17 regions, 736 m2 interior, 3 entry exits (north/east/south), 12 bidirectional edges, 0 locked gates, every node reaches merge_m1, rest alcoves return.
- `d_cues_not_ui`: **pass** — Direction carried by warm guide lamp, lane B landmark bar, merge threshold row and positional hum cue; no UI arrows or objective text.
- `d_visible_exits_real`: **pass** — All three entry doorways are open and route through lanes A/B/C to merge_m1; no decorative locked doors.
- `d_landmark_recall`: **pass** — Landmark bar in lane B and 4-tile threshold row at merge_m1 are distinct lit features in the 11 tour views; live recall needs operator walk.

### scale

- `k_s1_room_scale`: **pass** — 3.0 m clear height (ceiling y=4, floor y=0), rooms about 8x9 to 9x13 m, doorways/branch openings 3 m.
- `k_path_and_sightline`: **pass** — 736 m2 interior in 17 regions; spawn-to-merge path 32 m; fog_distance 46/start 0.10 shortens long views.
- `k_human_fixtures`: **pass** — 1 m cells, 16x16 node tiles, human-scale ceiling fixtures, eye pos.y+1.6; 11 view poses at 1.6 m eye height.
- `k_engine_scale_match`: **pass** — This is the reference #418 plan itself: 1 node per metre, 3052 node cells, 17 regions and 53 fixtures validated.

## Top 3 fixes

1. **light / black_fraction** (fail, severity 2.7352): Open deeper sealed dark gaps/rest pockets and lower the fill floor so near-black pixels appear; do not fake title-card black into a lit section.  
   Evidence: black_fraction: ours 0.00704 vs target 0.165 (2.7352x tolerance, fail)
2. **fog / outer_to_center_ratio** (marginal, severity 1.9679): Recompose landmark/guide views or rebalance centre vignette versus side-wall light so outer/centre luminance approaches 1.33; treat as composition-dependent.  
   Evidence: outer_to_center_ratio: ours 1.7239 vs target 1.331 (1.9679x tolerance, marginal)
3. **light / bright_fraction** (marginal, severity 1.5752): Add or lift one local bright landmark/lamp highlight without raising global exposure so highlights approach 6.9% of pixels.  
   Evidence: bright_fraction: ours 0.03634 vs target 0.0689 (1.5752x tolerance, marginal)

## What this verdict cannot judge without the operator walking

- Perceived direction confidence and whether choices feel free rather than forced at each hub.
- Real-time pacing, dwell time and total walk duration (S1 target 6-8 min; full arc 30-45 min) including backtracking and stuck events.
- Audio localisation, loudness in the room, reverb feel, masking, harshness or listening fatigue; captures use a dummy/offline audio path.
- Flicker comfort/photosensitivity and motion sickness or speed feel during movement.
- Collision smoothness, camera height/head-bob comfort and any geometry snag not visible in stills.
- Landmark and route recall from eye level while walking, and whether a doorway reads as free choice in live play.
- Perceived scale and mood/arc (calm, unease, curiosity, release) and final operator approval.

Operator walk required before approval: True.

No game asset is stored in this skill; targets are numeric and own-words only.
