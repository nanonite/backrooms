# #419 — Atmosphere demo, step 2: Godot PSX upgrade of the Luanti prototype

Date: 2026-12-16. Attempt 1/20. **Non-commercial research only.**

Status: **delivered a generated, walkable Godot 4.6.3 PSX scene under this
evidence directory rebuilding the SAME #418 funnel section (rooms, exits,
lamps, flicker seeds, views, original ambient bed and hum cue), captured on
the private Xvfb Vulkan display, measured with the unchanged #417 metric tool
against BOTH the #417 reference content-frame targets and the #418 Luanti
prototype, and iterated through 11 recorded tuning passes plus a final
validation capture.** Nothing was admitted to the catalog; no frozen file
(`godot_walk/room_catalog/catalog.json`, library rooms,
`room_catalog/MATERIAL_LANGUAGE.md`, `godot_walk/scripts/player.gd`,
`godot_walk/project.godot`), no catalog entry and no `CLAUDE.md` was edited.
No reference-game asset or reference audio is in the repo or in the scene; the
two ambient OGGs are the SAME original procedural synthesis bytes from #418
(sha256 `aad903b1...` bed, `50cc2fb8...` cue). No git add/commit was
performed; the working tree is ready for review.

## Verdict

- **Scene: a COPY under evidence, generated lit Godot rooms, not a library
  room.** `scene/atmosphere_demo_godot.tscn` + `scene/atmosphere_demo_room.gd`
  + `scene/scene_plan.json` + `scene/textures.json` + `scene/*.gdshader` +
  `scene/audio/*.ogg`. It rebuilds the #418 plan deterministically: **17 room /
  corridor regions, 736 interior cells, 53 ceiling lamp fixtures (light
  sources 0/1/3/6/10/14), 7 keyed flicker seeds with byte-identical 32-step
  patterns, 12 graph edges, 3 entry exits (north/east/south), two cross-links,
  return rest alcoves, one merge `merge_m1` and the lit threshold niche**, and
  the same 11 view poses + walk. `scene_plan.json` plan hash
  `685f6c2d5c104b86edbe4627fb7635aae5584bbe6a820ab1c117ec8042ec9b9b`.
- **Atmosphere expression in the Godot PSX renderer.** A new opt-in lit PSX
  spatial shader (`scene/psx_lit_spatial.gdshader`, under evidence only; never
  replaces the frozen library material language) does 320x240 vertex snapping,
  affine nearest texture mapping and real `OmniLight3D`/`SpotLight3D`
  lighting; `PsxPostEffect` (3 px grid, 24 colour levels, Bayer dither) runs as
  the 3D compositor pass; `scene/aesthetic_filter.gdshader` / overlay applies
  the #417 profile's 9^3 LUT, fog haze, vignette, grain and a small white
  screen-space bloom; `WorldEnvironment` carries profile fog `#716d69`, colour
  background, ambient and glow. **53 OmniLight3Ds** use per-fixture colour
  (blended 97% toward white for the near-neutral concrete palette), energy by
  light level with role scales, and **propagation cull masks** (own room plus
  rooms reachable through open interior cells within the Luanti light_source
  radius) so light spills across doorways without leaking through closed
  walls. **7 flicker lamps** swap lit/dim tile + light energy on the same
  32-step / 0.125 s keyed patterns; the **flashlight** is a `SpotLight3D` on
  the camera (energy 6.0, range 18.0 m,
  30 deg, shadows on, F toggles, on by default); **Godot audio
  buses** are created in code: `Ambient` (48 s stereo original bed loop,
  volume 0 dB) and `Cue` (mono `AudioStreamPlayer3D` hum at the merge west
  socket, -8 dB, 48 m max distance, first at 1.5 s then every 14 s) with a
  stock `AudioEffectReverb` on `Cue` using profile S1 targets (wet 0.32,
  room_size 0.48, damping 0.6, predelay 18 ms; absorption remains `unknown`
  #213). `Master` route is untouched.
- **Display and guard (never overridden).** Every Godot run/capture went
  through `godot_walk/scripts/virtual_display.sh --backend xvfb` (Vulkan
  Forward+ picks the NVIDIA RTX 4070 Ti on the private display; never the
  operator display). All guard records under `provenance/guard_*.json` passed
  numerically (free VRAM >= 8 GiB, RAM incl. reclaimable ARC >= 32 GiB, at most
  one GPU process of ours; operator `solidcraft` processes were recorded and
  never touched). One early `pass1_compile_failed` capture and one killed
  smoke test are kept as records; neither opened a window on the operator
  display. No `DISPLAY=:1` exists in any script.
- **Measured iteration.** The final capture (`measurements/final/`) measures
  **mean luma 0.2077 vs 0.2150 reference (3.4% off) and 0.2242 Luanti**;
  saturation **0.2923 vs 0.294**; CCT **5492 K vs 5023 K** (Luanti 5574 K);
  warm/cool **0.118 vs 0.110** (Luanti 0.094); p50 **0.149 vs 0.143**; p95
  **0.593 vs 0.623**; contrast std **0.165 vs 0.190**; contrast p95-p5
  **0.512 vs 0.564**; grain **0.01507 vs 0.01494**; vignette **0.289 vs
  0.252**; bloom **0.278 vs 0.250**; chroma **0.0156 vs 0.0143**. Mean
  relative distance across the 20 metrics is **0.2040 for Godot vs 0.1600 for
  the Luanti prototype**; **Godot is closer to reference on 8/20 metrics**
  (mean_luma, luminance_p25, luminance_p50, black_fraction, saturation_mean, cct_kelvin_median, warm_cool_index, bright_fraction) and Luanti on 12/20.
- **Where Godot beat or lost to Luanti (and why).** See §5. In short Godot
  won on exposure/chroma/warmth/CCT midtones because continuous OmniLights +
  near-white fixture colour + the profile LUT could be tuned neutrally; it
  lost on contrast extremes, haze, outer/center ratio, vignette, grain, bloom
  and chroma because (a) Luanti's quantised node-light propagation gives
  naturally darker corners and stronger black/white separation in this same
  geometry (Godot's continuous lights flatten the midtone distribution), (b)
  Luanti's global second-stage curve happened to hit the fitted grain,
  vignette and bloom numbers more closely, and (c) Godot's clipped white lamp
  panels dominate the bright-calm haze selector, pulling measured haze RGB to
  ~0.65 vs 0.44 target (Luanti 0.514). Godot clearly wins on audio capability
  (real reverb bus + positional 3D cue on separate buses vs Luanti's no-bus
  API) while using the same original OGG bytes, and on flashlight realism
  (shadow-casting spotlight on camera vs an air-like light node).

## 1. Deliverables

Evidence under `godot_walk/evidence/2026-12-16-atmosphere-demo-godot/`:

- `scene/` — the walkable generated scene:
  `atmosphere_demo_godot.tscn`, `atmosphere_demo_room.gd`,
  `aesthetic_filter_overlay.gd`, `aesthetic_filter.gdshader`,
  `psx_lit_spatial.gdshader`, `scene_plan.json` (same layout + tuning),
  `textures.json` (own deterministic 16x16 RGB tiles as JSON, no PNG under
  evidence), `audio/atmo_s1_bed.ogg` + `audio/atmo_s1_hum_cue.ogg` (same
  original procedural bytes as #418), `operator_walk.sh`.
- `captures/godot_demo/` — 12 of our own renders as **1280x720 JPEGs**
  (`00_spawn_entry_1280x720.jpg` … `11_walk_end_1280x720.jpg`) plus
  `capture_manifest.json`; runtime PNGs stay under
  `/mnt/sharedOs/backrooms-track-a-runtime/atmosphere-demo-godot/captures/`.
- `captures/reference_fugue_in_void/` — 6 reference thumbnails, all **<=320 px**
  copied from #417 with hashes/provenance.
- `measurements/{pass1..pass11,final}/` — unchanged #417
  `aesthetic_capture.py` outputs (`metrics.json`, `frames.csv`, `plots/`),
  `runtime_metrics.json`, and `summary.json` with reference AND Luanti
  per-metric distance tables plus per-view metrics.
- `passes/{pass1..pass11,final}/` (`tuning.json`, `summary.json`,
  `changes.md`) and `passes/passes.json` — recorded bounded iteration.
- `provenance/` — `build_metrics.json`, `audio_metrics.json`,
  `luanti_prototype_metrics.json`, `manifest.json` (evidence hashes, scene
  files, runtime capture hashes, frozen hashes, guards, displays), all
  `guard_*.json` and `virtual_display_*.json` records.
- `scripts/` — `build_atmosphere_demo_godot.py`, `demo_geometry.py` (exact
  deterministic geometry copy), `demo_audio.py` (original synthesis copy),
  `capture_atmosphere_demo_godot.gd`, `capture_atmosphere_demo.sh`,
  `smoke_scene.gd`, `measure_atmosphere_demo_godot.py`,
  `collect_provenance.py`, `test_atmosphere_demo_godot.py`.
- Runtime-only directory: `/mnt/sharedOs/backrooms-track-a-runtime/atmosphere-demo-godot/`.

## 2. Same layout, funnel, lights, sound cues and seeds

The plan is generated from the same `ROOM_RECTS`, `GRAPH_EDGES`,
`LAMP_SPECS`, `MATERIAL_LIGHT_LEVELS`, `VIEW_SPECS`, spawn and walk constants
as #418 (copied `demo_geometry.py`; tests assert equality against #418's
build metrics and, when present, its runtime `scene.json`). Coordinate mapping
is 1 m per Luanti node: Luanti floor node top y=1 -> Godot floor y=0, ceiling
y=4 -> Godot ceiling y=3, Luanti eye `pos.y + 1.6` -> Godot eye 1.12 m; the 11
view poses use the same ids/order and converted positions/targets, plus the
same 2.6 s forward walk from spawn with real `CharacterBody3D` collision.

Funnel invariants (validated in `demo_geometry.validate_layout()` and tests):
**17 regions, 736 interior m2, 12 bidirectional graph edges, 0 one-way edges,
0 locked gates, 3 entry exits north/east/south, every node reaches
`merge_m1`, rest alcoves return to their lanes, flicker share 13.21% (7 of 53
lamps)**. The 3,052 Luanti node cells are rebuilt as 736 floor + ceiling cell
quads and 324 boundary wall faces (with the same
nearest-room wall material assignment), merged into 17 room
layers for lighting.

## 3. Atmosphere implementation (Godot PSX)

| Element | Implementation | Limits / notes |
|---|---|---|
| Geometry / materials | Generated lit cell quads (floor/ceiling/wall) with our own deterministic 16x16 RGB concrete/lamp tiles (`textures.json`) and nearest/affine UVs; 1 m per cell, 3 m clear height; collision is a concave trimesh of the same faces. | COPY under evidence; no library room or frozen material touched. |
| PSX spatial shader | `psx_lit_spatial.gdshader`: 320x240 vertex snap, affine texture mapping, nearest filter, `diffuse_lambert`/`specular_disabled` real lighting, optional emissive lamp tiles. | Opt-in generated-room variant; no frozen URSC material language change. |
| PSX post pass | `PsxPostEffect` compositor effect on `WorldEnvironment`: pixel_size=3, color_levels=24, dither_strength=1.0. | Same compute post pass used by #417 prototype; captured at 1280x720. |
| Lights | 53 OmniLight3D ceiling lamps at each #418 lamp cell; colour from the plan's warm lamp hex blended 97% toward white; energy/range per light_source level (0/1/3/6/10/14) with role scales; shadows off; `light_cull_mask` is a propagation mask (own room + rooms reachable through open interior cells within source radius) to approximate node-light spill without wall leaks. | Continuous lights + real attenuation vs Luanti quantised node light; coarse parity only. |
| Flicker | 7 lamps, 32-step keyed patterns (same sha256 as #418), step 0.125 s, dim factor 0.08; lit/dim tile material and light energy swap; elapsed-time driven. | Final capture: 7 lamps, 156 step events, 470 swaps, every lamp dim+lit swaps > 0. |
| Flashlight | `SpotLight3D` child of the player camera, energy 6.0, range 18.0 m, angle 30 deg, attenuation 1.2, shadows on, on by default; F toggles; placement metric every 0.1 s relative to look vector. | Final capture: on, 23 placements, current cell recorded. |
| Environment fog / ambient / glow | `Environment`: BG_COLOR `#716d69`, ambient colour `#716d69` energy 0.055, linear tonemap, exponential fog `#716d69` density 0.00227 (profile 0.01261 x 0.18), glow enabled (intensity 0.55, bloom 0.08, HDR threshold 0.95, scale 2.0). | Profile fog colour used; density scale is an explicit tuning choice recorded in passes. |
| Profile grade / vignette / grain / bloom | `aesthetic_filter.gdshader` overlay after PSX post: #417 profile 9^3 LUT, screen-space fog haze alpha ~0.0474, profile vignette radius 0.72 softness 0.45 strength scaled 0.05, profile grain sigma 0.01494 x 0.72, screen-space white bloom strength 0.1 radius 10 px threshold 0.55. | Profile JSON unchanged (`aesthetic_profile_v0_1_0`, review_status proposed); scales explicit tuning. |
| Ambient bed | SAME original procedural OGG as #418 (sha256 `aad903b157c77d98c1f089714148dfe5880a8b9e5b0ddcce787d19eb3a4583fa`, 48 s stereo, -30.0 LUFS, centroid 59.4 Hz, 97.5% <120 Hz, no clipping) on newly created `Ambient` bus, looped `AudioStreamPlayer`, volume 0 dB. | No reference/third-party audio; same file bytes as Luanti mod. |
| Positional cue | SAME original mono OGG as #418 (sha256 `50cc2fb8988ac6be3f5070f709a4fe7d02095c72b09dc7de27391e249b0f105a`, 6 s, -20 LUFS) on `Cue` bus, `AudioStreamPlayer3D` at merge west socket (11,1,0) Godot coords, -8 dB, unit size 4, max distance 48 m, every 14 s after 1.5 s. | Final capture: 2 plays, all events ok/playing. |
| Reverb / buses | Buses created in code: `Ambient` -> `Master`, `Cue` -> `Master` with stock `AudioEffectReverb` (wet 0.32, room_size 0.48, damping 0.6, dry 1.0, predelay 18 ms) from profile S1 targets. | Absorption remains `unknown` (#213); no fabricated coefficients. `Master` untouched. |
| Pacing arc | #416 S1 Threshold/Arrival: dim warm 0.45-0.6 tier, sparse 8 Hz flicker, dark rest gaps, guide lamp visible from spawn, branch width 3, cross-links/loops, one landmark bar, merge m1, 2-3 visible exits all reaching m1; steady low bed, rare modal blooms, directional hum cue. | Same section and seeds as #418; no hard gates. |

## 4. Final measurements vs reference AND Luanti prototype

Tool: unchanged `godot_walk/scripts/aesthetic_capture.py` (0.1.0) on the 12
final view PNGs staged in tour order (`--fps 1.0 --palette-k 10
--fixed-interval 1.0 --min-section-seconds 1.0`). Reference targets are the
#417 content-frame fit; Luanti prototype targets are the #418 final capture
metrics (`provenance/luanti_prototype_metrics.json`). Distances are absolute /
relative to the target; the last column says which engine is closer to the
reference on that metric.

| Metric | Godot final | Reference | Godot abs / rel | Luanti #418 | Luanti abs / rel | Closer to ref |
|---|---:|---:|---:|---:|---:|---|
| Mean display luma | 0.20772 | 0.21500 | 0.00728 / 3.4% | 0.22424 | 0.00924 / 4.3% | godot |
| Mean linear luminance | 0.07745 | 0.10479 | 0.02734 / 26.1% | 0.08352 | 0.02127 / 20.3% | luanti |
| Luma p05 | 0.08074 | 0.05894 | 0.02180 / 37.0% | 0.07062 | 0.01168 / 19.8% | luanti |
| Luma p25 | 0.10929 | 0.09000 | 0.01929 / 21.4% | 0.11223 | 0.02223 / 24.7% | godot |
| Luma p50 | 0.14940 | 0.14319 | 0.00621 / 4.3% | 0.15636 | 0.01317 / 9.2% | godot |
| Luma p75 | 0.23168 | 0.29278 | 0.06110 / 20.9% | 0.25444 | 0.03834 / 13.1% | luanti |
| Luma p95 | 0.59316 | 0.62285 | 0.02969 / 4.8% | 0.61860 | 0.00425 / 0.7% | luanti |
| Black fraction (&lt;0.02) | 0.02813 | 0.16500 | 0.13687 / 83.0% | 0.00704 | 0.15796 / 95.7% | godot |
| Bright fraction (&gt;0.85) | 0.04007 | 0.06890 | 0.02883 / 41.8% | 0.03634 | 0.03256 / 47.3% | godot |
| Saturation mean | 0.29227 | 0.29400 | 0.00173 / 0.6% | 0.29056 | 0.00344 / 1.2% | godot |
| OKLCh chroma mean | 0.01556 | 0.01433 | 0.00123 / 8.6% | 0.01462 | 0.00029 / 2.0% | luanti |
| Contrast std | 0.16451 | 0.19000 | 0.02549 / 13.4% | 0.18756 | 0.00244 / 1.3% | luanti |
| Contrast p95-p5 | 0.51242 | 0.56400 | 0.05158 / 9.1% | 0.54798 | 0.01602 / 2.8% | luanti |
| Median CCT K | 5492.2 | 5023.3 | 468.90000 / 9.3% | 5573.9 | 550.60000 / 11.0% | godot |
| Warm/cool index | 0.11772 | 0.11000 | 0.00772 / 7.0% | 0.09409 | 0.01591 / 14.5% | godot |
| Haze RGB | (0.651, 0.642, 0.618) | (0.442, 0.427, 0.411) | 0.21553 / 50.5% | (0.514, 0.500, 0.472) | 0.07349 / 17.2% | luanti |
| Vignette index | 0.28884 | 0.25200 | 0.03684 / 14.6% | 0.24691 | 0.00509 / 2.0% | luanti |
| Outer/center ratio | 0.79701 | 1.33100 | 0.53399 / 40.1% | 1.72389 | 0.39289 / 29.5% | luanti |
| Grain sigma | 0.01507 | 0.01494 | 0.00013 / 0.9% | 0.01482 | 0.00012 / 0.8% | luanti |
| Bloom halo | 0.27766 | 0.25000 | 0.02766 / 11.1% | 0.24361 | 0.00639 / 2.6% | luanti |

**Relative gap summary:** mean over 20 metrics **Godot 0.2040 vs Luanti
0.1600**; Godot wins **8/20** (mean_luma, luminance_p25, luminance_p50, black_fraction, saturation_mean, cct_kelvin_median, warm_cool_index, bright_fraction);
Luanti wins **12/20** (mean_linear_luminance, luminance_p05, luminance_p75, luminance_p95, oklab_chroma_mean, contrast_std, contrast_p95_p5, vignette_index, outer_to_center_ratio, grain_sigma, bloom_halo, haze_rgb). The largest remaining Godot gaps
are black_fraction (0.165 target vs 0.028; the reference set includes dark
transitional frames outside this lit S1 section — Luanti was even further at
0.007), haze RGB (white clipped lamp panels dominate the bright-calm
selector), outer/center ratio (composition: reference bright edges vs our
centered ceiling light; both engines exceed 1.0 only in Luanti), and p05
(0.081 vs 0.059; continuous Godot lights lift the darkest corners more than
Luanti's quantised light falloff).

### Per-view (final vs #418 Luanti final)

| View | Godot luma | Luanti luma | Godot CCT K | Godot chroma | Godot sat | Godot vignette | Godot bloom | Godot haze |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| 00 spawn_entry | 0.2551 | 0.2156 | 5557 | 0.01728 | 0.2722 | 0.606 | 0.261 | #fbfaf4 |
| 01 entry_look_north | 0.1395 | 0.2074 | 4783 | 0.01578 | 0.3509 | 0.000 | 0.038 | #2e2922 |
| 02 entry_look_south | 0.1311 | 0.1889 | 4800 | 0.01545 | 0.3578 | 0.105 | 0.067 | #332e27 |
| 03 lane_a_dim | 0.1024 | 0.1572 | 4854 | 0.01426 | 0.3916 | 0.000 | 0.095 | #2f2a24 |
| 04 crosslink_ab | 0.2971 | 0.2980 | 5617 | 0.01759 | 0.2549 | 0.345 | 0.375 | #f8f7f0 |
| 05 landmark_b | 0.2966 | 0.2662 | 5638 | 0.01713 | 0.2642 | 0.480 | 0.351 | #fffef9 |
| 06 lane_c_loop | 0.1555 | 0.1855 | 5535 | 0.01515 | 0.3454 | 0.661 | 0.221 | #6e6a63 |
| 07 rest_alcove_c | 0.0388 | 0.0975 | 5080 | 0.00532 | 0.1881 | 0.000 | 0.570 | #090909 |
| 08 lane_c_east | 0.3269 | 0.3073 | 5580 | 0.01833 | 0.2396 | 0.000 | 0.353 | #eceae1 |
| 09 merge_m1 | 0.2829 | 0.3293 | 5754 | 0.01650 | 0.2731 | 0.624 | 0.384 | #fffef8 |
| 10 merge_look_back | 0.2467 | 0.2210 | 5411 | 0.01711 | 0.2825 | 0.000 | 0.295 | #f7f6ef |
| 11 walk_end | 0.2198 | 0.2170 | 5450 | 0.01679 | 0.2871 | 0.645 | 0.323 | #eeede7 |

## 5. Where Godot beat or lost to Luanti on atmosphere, and why

| Aspect | Godot #419 | Luanti #418 | Evidence / reason |
|---|---|---|---|
| Resolution / PSX look | 1280x720 Vulkan Forward+ buffer; 320x240 vertex snap, 3 px pixel grid, 24-level dither over continuous lit geometry | 1280x720 client at 16px nearest tiles, no mips/AA, coarse client second-stage shader | Same capture resolution; Godot gives cleaner lit gradients and tighter midtone exposure control, Luanti's tile/light curve gives stronger quantised pool contrast. |
| Lighting model | 53 continuous OmniLight3D + role energy scaling + propagation cull masks + shadow-casting SpotLight3D flashlight; fixture colour blended 97% white | Quantised node `light_source` 0..14 propagating in 1 m voxels, warm lamp tiles, air-like flashlight node (level 10) | Godot won mean luma, p25/p50 and saturation because continuous light + neutral fixture colour + LUT grade could be matched to the profile; Luanti's propagation produced darker corners (p05, contrast, black fraction) and its flat tile/light curve produced closer black fraction and p95 extremes. Godot's propagation mask is an approximation, not true occlusion. |
| Fog / haze | Environment exponential fog `#716d69` + overlay screen-space profile haze (scaled 0.4) | Plain sky + `fog_distance=46`, `fog_start=0.10` + screen haze in second-stage shader | Both use profile fog colour `#716d69`; Luanti haze RGB (0.514) is closer to target (0.442) than Godot (0.651) because Godot's clipped white lamp panels and bloom spread dominate the bright-calm haze pick; Godot's foreground fog still reads cleanly as depth in bright corridors. |
| Post / grade | Profile LUT overlay + scaled vignette/grain + screen-space white bloom + Environment glow; PsxPostEffect dither | Profile analytical OKLab grade + scaled vignette 4.5 / grain 0.77 + client bloom 0.19 | Luanti's post parameterisation happened to land closer on vignette, grain, bloom and chroma; Godot's LUT path landed closer on saturation, warm/cool, CCT and mean luma. Both apply the same profile file unchanged; all scales recorded. |
| Audio | New `Ambient` + `Cue` buses, stock `AudioEffectReverb` on `Cue` (profile S1 wet 0.32/room 0.48/damping 0.6/predelay 18 ms), positional `AudioStreamPlayer3D` | `core.sound_play` bed/cue; no reverb/low-pass bus API; room tone baked into bed | Same original OGG bytes (sha256 identical to #418); Godot gains real bus graph and positional 3D attenuation, Luanti documented bus limit remains. |
| Flashlight | Camera `SpotLight3D`, shadows on, warm-white, F toggles | Air-like light_source=10 node moved 1.8 m along look vector | Both enabled by default and recorded on; Godot provides real shaped cone + shadow, Luanti approximates with node light propagation. |

## 6. Recorded bounded passes

| Pass | Role | Mean luma | Contrast std | p95-p5 | p95 | Sat | Chroma | CCT K | Bloom | Grain | Mean rel gap | Godot wins/20 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| pass1 | iteration | 0.1247 | 0.1027 | 0.0457 | 0.1330 | 0.3207 | 0.01282 | 5499 | 0.029 | 0.01449 | 0.4395 | 4 |
| pass2 | iteration | 0.1244 | 0.0958 | 0.0457 | 0.1338 | 0.3214 | 0.01299 | 5469 | 0.025 | 0.01449 | 0.4516 | 4 |
| pass3 | iteration | 0.1698 | 0.1039 | 0.1998 | 0.3005 | 0.2980 | 0.01522 | 5282 | 0.051 | 0.01538 | 0.3740 | 3 |
| pass4 | iteration | 0.2060 | 0.1627 | 0.4674 | 0.5557 | 0.4040 | 0.03152 | 4022 | 0.328 | 0.01560 | 0.4249 | 3 |
| pass5 | iteration | 0.1926 | 0.1554 | 0.4567 | 0.5340 | 0.4028 | 0.02763 | 4120 | 0.306 | 0.01569 | 0.3837 | 3 |
| pass6 | iteration | 0.1936 | 0.1561 | 0.4585 | 0.5346 | 0.3616 | 0.02203 | 4770 | 0.325 | 0.01522 | 0.3124 | 4 |
| pass7 | iteration | 0.2062 | 0.1668 | 0.5173 | 0.5929 | 0.3307 | 0.01884 | 5188 | 0.299 | 0.01566 | 0.2286 | 6 |
| pass8 | iteration | 0.1983 | 0.1590 | 0.4897 | 0.5667 | 0.3313 | 0.01856 | 5160 | 0.297 | 0.01547 | 0.2523 | 4 |
| pass9 | iteration | 0.1993 | 0.1594 | 0.4987 | 0.5773 | 0.3084 | 0.01650 | 5427 | 0.277 | 0.01562 | 0.2256 | 5 |
| pass10 | iteration | 0.2130 | 0.1697 | 0.5306 | 0.6111 | 0.2964 | 0.01614 | 5496 | 0.291 | 0.01560 | 0.2055 | 8 |
| pass11 | iteration | 0.2077 | 0.1645 | 0.5121 | 0.5928 | 0.2923 | 0.01556 | 5492 | 0.278 | 0.01511 | 0.2043 | 8 |
| final | final | 0.2077 | 0.1645 | 0.5124 | 0.5932 | 0.2923 | 0.01556 | 5492 | 0.278 | 0.01507 | 0.2040 | 8 |

Diagnostics between pass2 and pass3 isolated a reversed quad-winding bug
(generated quads wound opposite Godot's front-face convention, so back-face
normal flipping left lights off horizontal surfaces) and a light cull-mask /
mesh layer mismatch; both were fixed and verified with a standalone
shader/light test before the formally recorded lit passes. All pass tuning and
changes notes are under `passes/`.

## 7. Operator walk

Run yourself on your own desktop; agents must never run this (our captures
only use `virtual_display.sh`). The launcher requires explicit
`OPERATOR_WINDOW=1` and never hard-codes a display:

```sh
cd /mnt/sharedOs/backrooms-workspace
OPERATOR_WINDOW=1 bash godot_walk/evidence/2026-12-16-atmosphere-demo-godot/scene/operator_walk.sh
```

Controls: WASD + mouse look, **F** toggles the camera flashlight (on by
default), **R** resets to spawn, **Esc** releases the mouse. Walk the entry
north/east/south exits through lanes A/B/C, cross-links, rest alcoves to
`merge_m1` and the lit threshold niche. Audio plays through the real device
when the operator runs it (captures use `--audio-driver Dummy` so buses and
streams still initialize without opening an audio device).

Agent reproduction:

```sh
python3 godot_walk/evidence/2026-12-16-atmosphere-demo-godot/scripts/build_atmosphere_demo_godot.py \
  --tuning godot_walk/evidence/2026-12-16-atmosphere-demo-godot/passes/final/tuning.json
bash godot_walk/scripts/virtual_display.sh --backend xvfb --resolution 1280x720 \
  --guard-out godot_walk/evidence/2026-12-16-atmosphere-demo-godot/provenance/guard_final.json \
  --record godot_walk/evidence/2026-12-16-atmosphere-demo-godot/provenance/virtual_display_final.json \
  --log-dir /mnt/sharedOs/backrooms-track-a-runtime/atmosphere-demo-godot/logs -- \
  bash godot_walk/evidence/2026-12-16-atmosphere-demo-godot/scripts/capture_atmosphere_demo.sh final \
  /mnt/sharedOs/backrooms-track-a-runtime/atmosphere-demo-godot/captures/final
python3 godot_walk/evidence/2026-12-16-atmosphere-demo-godot/scripts/measure_atmosphere_demo_godot.py --tag final
python3 godot_walk/evidence/2026-12-16-atmosphere-demo-godot/scripts/collect_provenance.py
```

## 8. Checks

| Check | Command | Result |
|---|---|---|
| Three version checks | `bash godot_walk/scripts/check_versions.sh` | **version table: ok; module chain: ok; retired literals: ok** (exit 0) |
| Evidence + guard + aesthetic tests | `python3 -m pytest -q godot_walk/evidence/2026-12-16-atmosphere-demo-godot/scripts godot_walk/scripts/test_virtual_display_guard.py godot_walk/scripts/test_aesthetic_capture.py` | **26 passed** |
| Full script suite | `python3 -m pytest -q godot_walk/scripts` | **2,092 passed, 5 skipped, 96 subtests passed** (445.48 s, exit 0) |
| Lint | `ruff check godot_walk/evidence/2026-12-16-atmosphere-demo-godot/scripts` | **All checks passed!** |
| Shell syntax | `bash -n` on `capture_atmosphere_demo.sh`, `scene/operator_walk.sh` | **ok** |
| Headless Godot smoke | `virtual_display.sh --backend xvfb -- godot4 --headless ... smoke_scene.gd` | scene loads: 17 rooms, 736 cells, 53 lamps, 7 flicker lamps, Ambient/Cue buses (Cue has AudioEffectReverb), bed playing, cue loaded, overlay loaded, flashlight on, 0 errors |
| GPU captures | 11 passes + final through `virtual_display.sh --backend xvfb` | all guard records passed; NVIDIA RTX 4070 Ti Vulkan Forward+; 1280x720; 12/12 views + walk |
| Final runtime checks | `measurements/final/summary.json` `runtime.room_metrics` | 7 flicker lamps with dim+lit swaps, {rm['flicker']['swaps']} swaps / {rm['flicker']['events']} events, flashlight on {rm['flashlight']['placements']} placements, {rm['audio']['cue_plays']} cue plays all ok/playing, walk 10.9 m stayed on floor, 0 errors |
| Frozen/catalog constraints | `git status` + manifest hashes | only new evidence dirs untracked; 0 tracked modified; no catalog entries; no CLAUDE.md edit; no reference assets/audio; no git add/commit |

## 9. What this does and does not prove

**Does:** a walkable generated Godot PSX copy of the same #418 funnel section
with the same rooms, lamps, flicker seeds/patterns, views, original ambient
bed and hum cue; real continuous lighting and flashlight, profile fog/grade/
vignette/grain/bloom, Godot audio buses with reverb and positional cue; GPU
capture through the wrapper under the numeric guard; deterministic #417
measurement with per-metric distances to BOTH reference and Luanti; bounded
recorded passes and an honest engine comparison.

**Does not:** claim exact reference parity (the reference's full-game dark/
bright arc cannot be reproduced by one lit S1 section — black/bright fractions
and outer/center composition remain different); claim true light occlusion
(cull masks approximate propagation; absorption remains unknown #213); claim
per-node shader parity with Luanti; replace library rooms, catalog entries or
any frozen file; include any reference-game asset or audio. The aesthetic
profile remains `review_status: proposed` and all tuning scales are explicit
prototype deviations recorded in `passes/`.
