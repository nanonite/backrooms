# Atmosphere-match verdict: step 2 Godot PSX atmosphere demo (#419) final capture

- Engine: `Godot 4.6.3 Forward+ / xvfb`
- Verdict: **partially_matched**
- Reason: mean axis score 0.901; metric pass/marginal/fail 10/7/3; non-pass axes: light=partial, fog=partial; unknown qualitative checks: 0
- Judge: atmosphere-match-judge 1.0.0
- Capture: xvfb display=:90 (guard ok, virtual display only)

## Axis scores

| Axis | Score | Status | Metric mean | Qualitative mean |
|---|---:|---|---:|---:|
| light | 0.799 | partial | 0.849 | 0.750 |
| colour | 1.000 | pass | 1.000 | 1.000 |
| fog | 0.509 | partial | 0.351 | 0.667 |
| sound_bed | 1.000 | pass | - | 1.000 |
| pacing | 1.000 | pass | - | 1.000 |
| funnel_direction | 1.000 | pass | - | 1.000 |
| scale | 1.000 | pass | - | 1.000 |

## Metric table (20 targets)

| Metric | Axis | Ours | Target | Tolerance | Deviation | Status |
|---|---|---:|---:|---:|---:|---|
| mean_luma | light | 0.20772 | 0.215 | 0.0172 | 0.4233 | pass |
| mean_linear_luminance | light | 0.07745 | 0.10479 | 0.01572 | 1.7394 | marginal |
| luminance_p05 | light | 0.08074 | 0.05894 | 0.01179 | 1.8493 | marginal |
| luminance_p25 | light | 0.10929 | 0.09 | 0.018 | 1.0717 | marginal |
| luminance_p50 | light | 0.1494 | 0.14319 | 0.01718 | 0.3614 | pass |
| luminance_p75 | light | 0.23168 | 0.29278 | 0.04392 | 1.3913 | marginal |
| luminance_p95 | light | 0.59316 | 0.62285 | 0.04983 | 0.5958 | pass |
| black_fraction | light | 0.02813 | 0.165 | 0.05775 | 2.37 | fail |
| bright_fraction | light | 0.04007 | 0.0689 | 0.02067 | 1.3948 | marginal |
| saturation_mean | colour | 0.29227 | 0.294 | 0.02352 | 0.0736 | pass |
| oklab_chroma_mean | colour | 0.01556 | 0.01433 | 0.00215 | 0.5722 | pass |
| contrast_std | light | 0.16451 | 0.19 | 0.0228 | 1.118 | marginal |
| contrast_p95_p5 | light | 0.51242 | 0.564 | 0.06768 | 0.7621 | pass |
| cct_kelvin_median | colour | 5492.2 | 5023.3 | 502.33 | 0.9335 | pass |
| warm_cool_index | colour | 0.11772 | 0.11 | 0.022 | 0.3509 | pass |
| haze_rgb | fog | (0.6509, 0.6422, 0.6183) | (0.4417, 0.4267, 0.4113) | 0.06399 | 3.3684 | fail |
| vignette_index | fog | 0.28884 | 0.252 | 0.03024 | 1.2183 | marginal |
| outer_to_center_ratio | fog | 0.79701 | 1.331 | 0.19965 | 2.6746 | fail |
| grain_sigma | light | 0.01507 | 0.01494 | 0.00149 | 0.087 | pass |
| bloom_halo | light | 0.27766 | 0.25 | 0.03 | 0.922 | pass |

Metric counts: pass 10, marginal 7, fail 3.

## Qualitative checklist

### light

- `l_lamps_readable`: **pass** — Report §2-3: same 17-region plan, guide lamp from spawn, lane B landmark bar, dark rest alcoves; per-view captures match tour.
- `l_flicker_sparse`: **pass** — Same 7/53 fixtures (13.21%) with byte-identical keyed 32-step/0.125 s patterns; final capture 7 lamps, 470 swaps over 156 events, all lamps swap both ways.
- `l_flashlight`: **pass** — Camera SpotLight3D on by default (energy 6.0, range 18 m, 30 deg, shadows on, F toggles); final 23 placements recorded.
- `l_highlights_hold`: **fail** — Report §5: clipped white lamp panels dominate the bright-calm haze selector (haze RGB 0.651 vs 0.442 target, 51% relative gap); highlights do not hold texture.

### colour

- `c_neutral_warm`: **pass** — Final saturation 0.2923 vs 0.294 and OKLab chroma 0.01556 vs 0.01433; near-neutral concrete palette with white-warm lamps.
- `c_warm_highlights`: **pass** — Median CCT 5492.2 K is 9.3% above target 5023.3 K (inside 10% tolerance); warm/cool 0.118 vs 0.110.
- `c_materials_consistent`: **pass** — Same deterministic 16x16 tile set stored as textures.json and same nearest-room material assignment; no seams or colour banding reported.

### fog

- `f_depth_haze`: **partial** — Fog colour #716d69 and depth read cleanly in bright corridors, but bright-calm haze RGB (0.651, 0.642, 0.618) is 51% above the target due to clipped white panels/bloom.
- `f_radial_balance`: **partial** — Vignette 0.2888 is 14.6% stronger than 0.252 and outer/centre ratio 0.797 vs 1.331; frames are centre-bright with dark edges.
- `f_dark_pockets_survive`: **pass** — Rest alcove capture mean luma 0.0388 vs lit rooms 0.23-0.33; sealed alcove remains far darker than lit space, though continuous lights lift darkest corners generally.

### sound_bed

- `s_low_continuous`: **pass** — Same original 48 s stereo OGG bytes (sha256 aad903b1...), -30.0 LUFS, 97.5% <120 Hz, no clipping, looped on Ambient bus.
- `s_modal_punctuation`: **pass** — Same original procedural loop with two low modal blooms at 17 s and 39 s; not melodic.
- `s_directional_cue`: **pass** — Same original mono 6 s hum OGG (sha256 50cc2fb8...) on Cue bus at merge west socket (11,1,0), -8 dB, 48 m, every 14 s; final 2 plays events ok/playing.
- `s_room_tone`: **pass** — AudioEffectReverb on Cue bus with profile S1 targets wet 0.32, room_size 0.48, damping 0.6, predelay 18 ms; absorption remains unknown (#213).
- `s_original_audio`: **pass** — Same original procedural synthesis bytes as #418; no reference-game or third-party audio; hashes identical.

### pacing

- `p_immediate_start`: **pass** — Same spawn at entry west end facing guide lamp; movement immediate; no passive intro.
- `p_threshold_arc`: **pass** — Same 17 regions/lanes/landmark/rest alcoves/merge threshold plan; generated scene plan hash 685f6c2d...
- `p_no_hard_gates`: **pass** — Same validated graph: 12 bidirectional edges, 0 one-way, 0 locked gates/keys/switches, no HUD objective markers.
- `p_dwell_rhythm`: **pass** — Same alternating dim lanes, landmark bar and rest alcoves; actual dwell/listening needs operator walk.

### funnel_direction

- `d_graph_converges`: **pass** — 17 regions, 736 m2, 3 entry exits, 12 bidirectional edges, 0 locked gates, every node reaches merge_m1 and rest alcoves return; validated.
- `d_cues_not_ui`: **pass** — Guide lamp, landmark bar, merge threshold and positional hum cue carry direction; no UI arrows or objective markers.
- `d_visible_exits_real`: **pass** — All three entry exits are open real routes through lanes A/B/C to merge_m1; no decorative locked doors.
- `d_landmark_recall`: **pass** — Lane B landmark bar and merge_m1 threshold row present in same 11 view poses; live recall still requires operator walk.

### scale

- `k_s1_room_scale`: **pass** — 3.0 m clear height (floor y=0, ceiling y=3), rooms 9-13 m, 3 m branch openings; generated plan matches #418.
- `k_path_and_sightline`: **pass** — 736 m2 interior rebuilt as floor/ceiling/wall cell quads; same 32 m spawn-to-merge path; fog #716d69 density 0.00227 + haze.
- `k_human_fixtures`: **pass** — 1 m cells, same nearest 16x16 tiles, ceiling fixtures at 3 m, Godot eye height 1.12 m mapped to Luanti eye 1.6 above floor; same view poses.
- `k_engine_scale_match`: **pass** — Report §2: 1 m per Luanti node; Luanti y=1..4 maps Godot floor 0/ceiling 3, eye conversion and 11 view poses tested equal to #418.

## Top 3 fixes

1. **fog / haze_rgb** (fail, severity 3.3684): Reduce clipped white lamp panels, bloom spread and flat fog wash so haze reads warm neutral grey near RGB (0.44, 0.43, 0.41).  
   Evidence: haze_rgb: ours (0.6509, 0.6422, 0.6183) vs target (0.4417, 0.4267, 0.4113) (3.3684x tolerance, fail)
2. **fog / outer_to_center_ratio** (fail, severity 2.6746): Recompose landmark/guide views or rebalance centre vignette versus side-wall light so outer/centre luminance approaches 1.33; treat as composition-dependent.  
   Evidence: outer_to_center_ratio: ours 0.79701 vs target 1.331 (2.6746x tolerance, fail)
3. **light / black_fraction** (fail, severity 2.37): Open deeper sealed dark gaps/rest pockets and lower the fill floor so near-black pixels appear; do not fake title-card black into a lit section.  
   Evidence: black_fraction: ours 0.02813 vs target 0.165 (2.37x tolerance, fail)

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
