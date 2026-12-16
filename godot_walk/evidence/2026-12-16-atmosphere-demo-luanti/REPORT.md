# #418 — Atmosphere demo, step 1: Fugue-in-Void atmosphere emulated in Luanti (prototype)

Date: 2026-12-16. Attempt 1/20. **Non-commercial research only.**

Status: **delivered a runtime-only Luanti world + mod implementing one convergent
funnel section (`s1_threshold`), original procedural ambient audio, node
lighting/flicker/flashlight, profile sky/fog/grade, and a timed capture tour;
captured on the private GPU virtual display, measured with the #417 metric tool,
and iterated through eight recorded tuning passes plus one final validation
capture.** Nothing is admitted to the catalog; no frozen file
(`godot_walk/room_catalog/catalog.json`, library rooms,
`room_catalog/MATERIAL_LANGUAGE.md`, `godot_walk/scripts/player.gd`,
`godot_walk/project.godot`), no catalog entry and no `CLAUDE.md` was edited. No
reference-game asset or reference audio is in the repo or in the scene; the
ambient bed and hum cue are original procedural Python/NumPy synthesis. No git
add/commit was performed; the working tree is ready for review.

## Verdict

- **Scene built in the runtime directory only.**
  `worlds/atmosphere_demo_luanti` and `mods/atmosphere_demo` (also copied as the
  world's `worldmods/atmosphere_demo`) under
  `/mnt/sharedOs/backrooms-track-a-runtime/luanti/`. The plan is deterministic:
  **17 named room/corridor regions**, **736 m² interior cells**, **3,052 node
  cells**, **17 material definitions**, **53 ceiling fixtures** (light levels
  0/1/3/6/10/14), **7 flicker fixtures (13.21%)**, a **3-exit entry**
  (north/east/south, 3 m wide each), **two cross-links** (A↔B and B↔C),
  **return-edge rest alcoves** (dark gap off A; south rest alcove off C), and one
  shared next place **`merge_m1`** with a lit threshold niche. Every graph edge
  is bidirectional; one-way edges = 0, locked gates = 0; pure traversal spawn →
  merge = 32 m, and all branches/loops converge on `merge_m1`. Server read-back:
  **0/3,052 node mismatches**, **0/6 air mismatches**.
- **Atmosphere expression.** 16×16 procedural node tiles (our own PNGs) carry
  concrete/floor/ceiling/lamp colour; node `light_source` levels follow #416
  §4.2 (`dark=3`, `dim=6`, `normal=10`, `bright=14`, plus `dead=0` and flicker
  `dim=1`). The #417 profile drives plain sky fog (`#716d69`, `fog_distance=46`,
  `fog_start=0.10`) and a client second-stage shader override implementing the
  profile's analytical OKLab grade, fog haze, fitted vignette and grain; client
  bloom is enabled and the flicker is a 32-step/8 Hz seeded pattern driven by
  accumulated server time; the mod-managed air-like flashlight node
  (`light_source=10`) follows the player's look vector. Original ambient bed:
  **48 s stereo loop, −30.0 LUFS, 97.5% energy <120 Hz, centroid 59.4 Hz,
  correlation 0.998, no clipping**; positional 6 s mono hum cue −20.0 LUFS
  played toward the merge socket every 14 s.
- **Display and guard (never overridden).** Every Luanti run and capture went
  through `godot_walk/scripts/virtual_display.sh --backend offscreen-egl
  --resolution 1280x720` with its #346 precheck record. Ten guard records
  (`guard_pass1_compile_failed`, `guard_pass1`…`guard_pass8`, `guard_final`) all
  passed: free VRAM **9.202–9.445 GiB ≥ 8 GiB**, host RAM including reclaimable
  ARC **41.382–45.533 GiB ≥ 32 GiB**, own GPU processes **0** at precheck (one
  `luanti` client during capture). Operator `solidcraft` processes were recorded
  and never touched. No display was opened on `:1`, no `DISPLAY=:1` was used.
  One capture attempt (`pass1_compile_failed`) stopped inside the capture script
  because the key-injection shim could not find SDL headers; the guard had
  passed, no client/window started, and that guard/display record is kept; the
  shim compile fallback found the Nix SDL2 include path and the pass reran.
- **Measurement and iteration.** Captures were measured with the unchanged #417
  tool `godot_walk/scripts/aesthetic_capture.py` (OKLab k-means palette,
  luminance percentiles/curve, chroma, saturation, CCT, warm/cool, haze,
  vignette, grain, bloom) against the #417 content-frame reference targets.
  **Eight tuning passes** were recorded (summaries, tunings, change notes under
  `passes/`) and the selected tuning was validated again in the `final` capture.
  Final mean luma **0.2242 vs 0.2150** (+4.3%), OKLCh chroma **0.01462 vs
  0.01433** (+2.0%), saturation **0.2906 vs 0.294** (−1.2%), contrast std
  **0.1876 vs 0.190** (−1.3%), p95 **0.6186 vs 0.6229** (−0.7%), grain
  **0.01482 vs 0.01494** (−0.8%), vignette **0.2469 vs 0.252** (−2.0%),
  bloom halo **0.2436 vs 0.250** (−2.6%), CCT **5,574 K vs 5,023 K** (+11%).
  Remaining large gaps are mostly reference-arc/composition differences: the
  reference content set includes ~16.5% near-black pixels while this lit S1
  section has 0.7%; it also has ~6.9% bright (>0.85) pixels vs our 3.6%, and
  bright edges (outer/center 1.331 vs ours 1.724). These are reported honestly
  rather than forced with out-of-arc lighting.
- **Sound wiring fix in final validation.** A capture-side check found the plan
  called the bed `ambient_bed` while the Lua expected `bed` and neither sound
  spec had a sound-group `name`; the final pass added `name="atmo_s1_bed"` /
  `name="atmo_s1_hum_cue"`, made the positional cue mono, and raised
  `max_hear_distance_m` to 48 m. The final server log and metrics show the bed
  handle 1 and all four cue handles valid (2–5).

## 1. Deliverables

Runtime-only (not committed; recorded by path + hash in `provenance/manifest.json`):

- `/mnt/sharedOs/backrooms-track-a-runtime/luanti/worlds/atmosphere_demo_luanti/`
  (`world.mt`, worldmods/atmosphere_demo, plan/generated sqlite, metrics)
- `/mnt/sharedOs/backrooms-track-a-runtime/luanti/mods/atmosphere_demo/`
  (`init.lua`, `runtime.lua`, `nodes.lua`, `world.lua`, `util.lua`, `mod.conf`,
  `scene.json`, `textures/atmo_*.png` ×17, `sounds/atmo_s1_bed.ogg`,
  `sounds/atmo_s1_hum_cue.ogg`)
- `/mnt/sharedOs/backrooms-track-a-runtime/luanti/config/atmosphere_shaders/second_stage/opengl_fragment.glsl`
- configs `config/atmosphere_{measure,serve,operator,client,client_operator}.conf`
- launcher `/mnt/sharedOs/backrooms-track-a-runtime/luanti/atmosphere_walk.sh`

Evidence (this directory, 1.2 MB):

- `REPORT.md`
- `captures/luanti_demo/` — 12 of our own renders as **1280×720 JPEGs**
  (`00_spawn_entry_1280x720.jpg` … `11_walk_end_1280x720.jpg`) plus
  `capture_manifest.json` (raw runtime PNG hashes + JPEG hashes); raw PNGs stay
  runtime-only.
- `captures/reference_fugue_in_void/` — 6 reference thumbnails, all **320×180
  px max**, copied from the #417 evidence set with hashes, timestamps and source
  video SHA-256 in `provenance.json`; no reference frame above 320 px exists in
  the repository.
- `measurements/{pass1..pass8,final}/` — #417 `aesthetic_capture.py` outputs
  (`metrics.json`, `frames.csv`, `plots/`) plus `summary.json` with the
  reference targets and per-metric distance table.
- `passes/pass1..pass8/final/{tuning.json,summary.json,changes.md}` and
  `passes/passes.json` — recorded bounded iteration.
- `provenance/build_metrics.json`, `audio_metrics.json`, `manifest.json`,
  `guard_*.json`, `virtual_display_*.json`.
- `fixture/mod_atmosphere_demo/*.lua`, `fixture/runtime/atmosphere_walk.sh`,
  `fixture/sdl_keyinject.c`; scripts `build_atmosphere_demo.py`,
  `demo_geometry.py`, `demo_visuals.py`, `demo_audio.py`,
  `capture_atmosphere_demo.sh`, `measure_atmosphere_demo.py`,
  `collect_provenance.py`, `test_atmosphere_demo_luanti.py`.

## 2. Layout and convergent funnel (one section, S1 Threshold)

Classroom-plan view in 1 m node cells, all floors at y=0, air y=1..3, ceiling
y=4 (3.0 m clear height):

- **Entry `entry`** (8×9 m): spawn at west end facing east; warm guide fixture
  (2×2 bright ceiling panel) at the east mouth; north, east and south doorways
  are all open.
- **Lane A (`lane_a`, north, dim)**: north passage → 12×9 m dim room → dark gap
  rest alcove (dead fixture, near-black tiles; open return to A) and A↔B
  cross-link (horizontal + vertical corridor).
- **Lane B (`lane_b`, landmark)**: east guide corridor → 9×9 m landmark hall
  with a 7-tile warm-white ceiling bar → corridor to merge.
- **Lane C (`lane_c`, south loop)**: south passage → 11×9 m room → south rest
  alcove (return to C) → east corridor with a B↔C cross-link and turn to merge.
- **`merge_m1`** (9×13 m): the shared next place; all three lanes arrive here;
  a 4-tile lit threshold row (light level 14) opens to `threshold_alcove`.

The graph invariants are machine-checked in `demo_geometry.validate_layout()` and
in tests: 3 entry exits, 736 interior cells all reachable from spawn, every
graph node reaches `merge_m1`, rest alcoves return to their lane, 0 one-way
edges, 0 locked gates/switches, 17 rooms/regions, 12 graph edges, flicker share
13.21% (7 of 53 fixtures). Path lengths in cells from spawn: dark alcove 23,
lane A centre 15, lane B landmark 17, lane C centre 15, rest alcove C 22,
merge 32, threshold niche 38.

## 3. Atmosphere implementation

| Element | Implementation | Notes / limits |
|---|---|---|
| Node light levels | Material `light_source`: `lamp_warm_lit=6`, `lamp_warm_dim=1`, `lamp_warm_dead=0`, `lamp_guide=10`, `lamp_landmark=10`, `lamp_threshold=14`, `lamp_rest=3`; dead fixtures for dark gaps. 53 fixtures (7 guide, 7 landmark, 4 threshold, 30 dim fill, 4 dead, 1 rest). | Luanti quantised propagation; no native per-node RGB light; colour is carried by tiles + grade/fog. |
| Colour via node tiles | 17 deterministic 16×16 RGB PNGs generated in `demo_visuals.py`: neutral-warm concrete walls/floors/ceilings plus near-white warm lamp tiles (`lamp_guide`, `lamp_landmark`, `lamp_threshold`, `lamp_warm_lit`, `lamp_warm_dim`, `lamp_warm_dead`, `lamp_rest`, `lamp_dark`). | No source/reference imagery; no third-party texture files. |
| Flicker | 32-step/0.125 s keyed patterns per `seed_id` (`lamps:s1:c01`…`c07`), 28% dim probability, node swap between `lamp_warm_lit` and `lamp_warm_dim`; runtime accumulates `dtime` (fixing integer `get_gametime()` granularity). | Final capture: 7 lamps swapped dim/lit (1,090 swaps over 361 step events; e.g. 55–104 dim swaps per lamp). |
| Flashlight | Mod-managed air-like non-pointable `atmosphere_demo:flashlight` node (`light_source=10`) moved ahead of the eye along `get_look_dir()` every 0.1 s; `/atmo_flashlight` toggles it; default on; never a gate. | Final capture: on, 23 placements, current node recorded. |
| Sky/fog | `player:set_sky({type="plain", base_color="#716d69", clouds=false, auto_dim_skybox=false, fog={fog_distance=46, fog_start=0.10, fog_color="#716d69"}})`; sun/moon/stars hidden; clouds density 0; day-night ratio 0. | Profile fog hex/density 0.01261; screen-space haze matches #417 prototype (alpha = 1−exp(−density×10) scaled 0.25 in tuning). |
| Colour grade / vignette / grain / bloom | Client second-stage shader override generated from the profile: analytical OKLab tone curve (profile anchors), `chroma_gain=0.08851`, `bias_a=0.00385`, `bias_b=0.01299`, fog colour/haze, profile vignette (strength 0.25228, radius 0.72, softness 0.45; tuned scale 4.5), profile grain σ 0.01494 (tuned scale 0.77, deterministic screen hash seed 17), plus Luanti client bloom `intensity=0.19`. Custom node light curve and `display_gamma=1.0`. | Documented in #416 as coarse client shader override, not per-node shader parity; bloom was measured in the profile and not applied in the #417 Godot prototype, here enabled for Luanti. Tuning scales are explicit deviations recorded per pass. |
| Ambient bed | **Original procedural synthesis** in `demo_audio.py`: integer-cycle low drones (41.25/55/54.625/82.5/110 Hz), shaped periodic rumble/room-tone noise, two low modal blooms (196/293.66/392/440/587.33 Hz at 17 s and 39 s), small decorrelated side; encoded OGG Vorbis (389,709 B). | Metrics: 48.0 s stereo, **−30.0 LUFS**, RMS −28.8 dBFS, peak −17.3 dBFS, centroid **59.44 Hz**, band shares <120 Hz **97.46%**, 120–500 Hz 2.52%, ≥2 kHz 0.00%, correlation **0.9982**, loop boundary step 0.000251, 0 clipping. |
| Directional cue | **Original procedural mono hum** (`atmo_s1_hum_cue.ogg`, 6.0 s, 147/196/220/294 Hz slow rise + air, edge fades), **−20.0 LUFS**, peak −11.2 dBFS; played positionally at relative (11, 2, 0) = merge west socket, gain −8 dB, max hear distance 48 m, every 14 s. | Final capture: bed handle 1; 4 cue plays all valid handles 2–5; mono for OpenAL positional playback. |
| Reverb / occlusion | Profile S1 target values recorded (`wet=0.32`, `room_size=0.48`, `damping=0.6`, `predelay=18 ms`, absorption `unknown` from #213) but **not applied**: Luanti 5.18.1 Lua API has no reverb/low-pass bus; room tone is baked into the original bed, occlusion mode `none`. | Documented engine limit from #416; no fabricated absorption coefficients. |
| Pacing arc | #416 §5.1 S1 Threshold/Arrival: dim warm 0.45–0.6 tier, sparse 8 Hz flicker, sealed dark gap, guide lamp visible from spawn, branch width 3, one loop/cross-link, one landmark, merge m1, 2–3 visible exits all reaching m1; steady low bed + rare modal punctuation + directional hum cue. | Single continuous section; no mid-run saves or hard gates; `records`/`tuning` under `passes/`. |

## 4. Final measurements vs #417 reference content-frame targets

Measurement tool: unchanged `godot_walk/scripts/aesthetic_capture.py` (0.1.0) on
the 12 final view PNGs staged in tour order with `--fps 1.0`, `palette-k 10`.
Reference targets are the #417 content-frame fit (475 frames with
`black_fraction <= 0.5`) recorded in the #417 REPORT §3.

| Metric | Ours (final) | Reference content target | Abs distance | Relative |
|---|---:|---:|---:|---:|
| Mean display luma | **0.22424** | 0.21500 | 0.00924 | 4.3% |
| Mean linear luminance | 0.08352 | 0.10479 | 0.02127 | 20.3% |
| Luma p05 / p25 / p50 / p75 / p95 | 0.0706 / 0.1122 / 0.1564 / 0.2544 / **0.6186** | 0.0589 / 0.0900 / 0.1432 / 0.2928 / 0.6229 | 0.0117 / 0.0222 / 0.0132 / 0.0383 / 0.0043 | 19.8% / 24.7% / 9.2% / 13.1% / 0.7% |
| Black fraction (<0.02) | 0.00704 | 0.16500 | 0.15796 | 95.7% |
| Bright fraction (>0.85) | 0.03634 | 0.06890 | 0.03256 | 47.3% |
| Saturation mean | **0.29056** | 0.29400 | 0.00344 | 1.2% |
| OKLCh chroma mean | **0.01462** | 0.01433 | 0.00029 | 2.0% |
| Chroma p90 | 0.01690 | 0.01063 (full-run ref) | — | — |
| Contrast std / p95−p5 | **0.18756 / 0.54798** | 0.19000 / 0.56400 | 0.00244 / 0.01602 | 1.3% / 2.8% |
| Median CCT | 5,573.9 K | 5,023.3 K | 550.6 K | 11.0% |
| Warm/cool index | 0.09409 | 0.11000 | 0.01591 | 14.5% |
| Haze RGB | (0.514, 0.500, 0.473) | (0.442, 0.427, 0.411) | 0.0735 max | 17.2% |
| Vignette index | **0.24691** | 0.25200 | 0.00509 | 2.0% |
| Outer/center ratio | 1.72389 | 1.33100 | 0.39289 | 29.5% |
| Grain σ | **0.01482** | 0.01494 | 0.00012 | 0.8% |
| Bloom halo | **0.24361** | 0.25000 | 0.00639 | 2.6% |
| Palette | OKLab k-means 10 swatches in `measurements/final/metrics.json` (mean OKLab ≈ neutral warm; per-frame swatches in frames) | near-neutral warm greys + white lamp highlight | — | — |

Largest remaining gaps (sorted by relative distance): `black_fraction` (95.7%),
`bright_fraction` (47.3%), `outer_to_center_ratio` (29.5%), luminance p25
(24.7%), mean linear luminance (20.3%), p05 (19.8%), haze RGB (17.2%), warm/cool
(14.5%), p75 (13.1%), CCT (11.0%). The first three are dominated by the
reference content set containing dark transitional frames and bright
windows/skies from the full 13-minute arc; this prototype is one 3-minute
threshold section with a profile-fog-lifted dark floor. The luminance curve is
close at p50/p95/contrast and saturation/chroma/grain/vignette/bloom are within
3%. `measurements/final/metrics.json` holds the full per-frame palette,
luminance curve, plots (`plots/*.svg`) and section metrics.

Per-view highlights (final, all 1280×720): `spawn_entry` mean 0.216, CCT 5604 K,
chroma 0.01483, vignette 0.474; `landmark_b` mean 0.266, CCT 5789 K; dark
`lane_a_dim` mean 0.157, black 2.3%; `rest_alcove_c` mean 0.097, black 4.5%;
`merge_m1` mean 0.329; `merge_look_back` mean 0.221. Full per-view table is in
`measurements/final/summary.json`.

## 5. Recorded passes (bounded iteration)

| Pass | Key changes | Mean luma | Contrast std | Chroma | Sat | Vignette | Grain | Halo | Bright frac | CCT K | Warm/cool |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | Initial neutral tiles, default gamma 1.6, no bloom | 0.125 | 0.032 | 0.0128 | 0.296 | 0.069 | 0.0171 | 0.014 | 0.000 | 4853 | 0.176 |
| 2 | Brighter warm lamps, brightness 1.22, gamma 1.9, bloom 0.12, haze 0.35 | 0.134 | 0.078 | 0.0135 | 0.325 | 0.162 | 0.0151 | 0.052 | 0.008 | 4988 | 0.150 |
| 3 | Bright custom light curve, gamma 1.0, bloom 0.28 (overshoot) | 0.384 | 0.297 | 0.0133 | 0.205 | 0.065 | 0.0179 | 0.378 | 0.160 | 5848 | 0.054 |
| 4 | Intermediate curve, bloom 0.18, dark gaps, grain 0.77, vignette 2.5 | 0.246 | 0.198 | 0.0135 | 0.259 | 0.121 | 0.0169 | 0.280 | 0.046 | 5577 | 0.082 |
| 5 | Lower mid curve, warmer tiles, vignette 3.8, bloom 0.15, paired lamps, flicker timer fix | 0.217 | 0.178 | 0.0138 | 0.280 | 0.207 | 0.0149 | 0.224 | 0.030 | 5576 | 0.091 |
| 6 | Warmer bases, slightly lower curve, vignette 4.5, bloom 0.17 | 0.207 | 0.170 | 0.0143 | 0.293 | 0.260 | 0.0147 | 0.222 | 0.026 | 5518 | 0.099 |
| 7 | Raise high curve levels, bloom 0.19, larger landmark/threshold/merge fixtures, 7th flicker | 0.235 | 0.194 | 0.0144 | 0.277 | 0.252 | 0.0150 | 0.245 | 0.042 | 5599 | 0.090 |
| 8 | **Selected tuning**: lower levels 1–3 (22/52/94), keep high levels bright, warmer bases | 0.224 | 0.186 | 0.0146 | 0.291 | 0.247 | 0.0148 | 0.232 | 0.036 | 5574 | 0.095 |
| final | Pass 8 tuning unchanged + sound name/mono-cue/max-distance wiring fix; final validation capture | **0.224** | **0.188** | **0.0146** | **0.291** | **0.247** | **0.0148** | **0.244** | **0.036** | **5574** | **0.094** |

Each pass has `tuning.json`, `summary.json` (full distance table + server
metrics) and `changes.md` under `passes/passN/`. The final capture's server
metrics: 11/11 tour views, walk displacement **10.467 m** (max Δy 0.02 m,
stayed on floor), 7 flicker lamps swapping (**1,090 swaps**, 361 step events),
flashlight on (23 placements), original bed handle 1, 4 valid cue plays,
0 server errors, 0 client errors; renderer `4.6.0 NVIDIA 595.112.07`, RTX 4070
Ti via `offscreen-egl`, VRAM 2,610 → 2,834 MiB during → 2,839 after (delta
+224 MiB including ambient).

## 6. Operator walk

Run on your own desktop (agents must never do this; the launcher's default path
goes through `virtual_display.sh` and the agent guard):

```sh
cd /mnt/sharedOs/backrooms-track-a-runtime/luanti
OPERATOR_WINDOW=1 nix develop -c ./atmosphere_walk.sh
```

It uses the caller's `DISPLAY` only in the `OPERATOR_WINDOW=1` branch (never
`:1` hard-coded), starts the server on `127.0.0.1:31015` with
`config/atmosphere_operator.conf` (`atmosphere.mode=serve`,
`atmosphere.tour=false`), and spawns the free-walk client with
`config/atmosphere_client_operator.conf` (sound enabled). Walk with WASD +
mouse; chat commands: `/atmo_spawn`, `/atmo_flashlight`, `/atmo_plan`,
`/atmo_state`. All three entry doorways (north/east/south) lead through lanes
A/B/C to the merge chamber; the room is fully open, with no locked doors,
keys or switches.

Agent reproduction:

```sh
python3 godot_walk/evidence/2026-12-16-atmosphere-demo-luanti/scripts/build_atmosphere_demo.py
cd /mnt/sharedOs/backrooms-workspace
nix develop -c bash godot_walk/scripts/virtual_display.sh --backend offscreen-egl \
  --resolution 1280x720 \
  --guard-out godot_walk/evidence/2026-12-16-atmosphere-demo-luanti/provenance/guard_final.json \
  --record godot_walk/evidence/2026-12-16-atmosphere-demo-luanti/provenance/virtual_display_final.json \
  --log-dir /mnt/sharedOs/backrooms-track-a-runtime/luanti/logs -- \
  bash godot_walk/evidence/2026-12-16-atmosphere-demo-luanti/scripts/capture_atmosphere_demo.sh final
python3 godot_walk/evidence/2026-12-16-atmosphere-demo-luanti/scripts/measure_atmosphere_demo.py --tag final --out-root godot_walk/evidence/2026-12-16-atmosphere-demo-luanti/measurements
python3 godot_walk/evidence/2026-12-16-atmosphere-demo-luanti/scripts/collect_provenance.py
```

## 7. Checks

| Check | Command | Result |
|---|---|---|
| Three version checks | `bash godot_walk/scripts/check_versions.sh` | **version table: ok; module chain: ok; retired literals: ok** (exit 0) |
| Evidence + guard/aesthetic tests | `python3 -m pytest -q godot_walk/evidence/2026-12-16-atmosphere-demo-luanti/scripts godot_walk/scripts/test_virtual_display_guard.py godot_walk/scripts/test_aesthetic_capture.py` | **26 passed** |
| Full script suite | `python3 -m pytest -q godot_walk/scripts` | **2,092 passed, 5 skipped, 96 subtests passed** (409.17 s, exit 0) |
| Lint | `ruff check godot_walk/evidence/2026-12-16-atmosphere-demo-luanti/scripts` | **All checks passed!** |
| Shell syntax | `bash -n` on `capture_atmosphere_demo.sh` and `fixture/runtime/atmosphere_walk.sh` | **ok** |
| Lua syntax | `luajit -bl` on all 5 runtime mod Lua files | **ok** |
| Luanti server build/readback | `atmosphere_measure.conf` final world | **3,052 nodes, 0 mismatches, 0/6 air mismatches**, register 0.145 ms, place 28.5 ms |
| GPU capture | final capture through `virtual_display.sh --backend offscreen-egl` | guard pass 9.445 GiB VRAM / 44.853 GiB RAM, exit 0, 12/12 views, renderer NVIDIA |
| Client/server errors | final logs | **0 / 0** |
| Frozen/catalog constraints | `git status` + manifest hashes | only new evidence dir; 0 tracked modified; no catalog entries; no CLAUDE.md edit; no reference assets/audio |
| Provenance manifest | `provenance/manifest.json` | hashes of 168 evidence files, runtime mod/world/config/shader/launcher, frozen files, guard/display summaries |

## 8. What this does and does not prove

**Does:** one coherent walkable funnel section with three visible exits, two
cross-links and return alcoves all converging on one merge place; node light
levels, warm node-tile fixtures, seeded 8 Hz flicker, mod-managed flashlight,
profile fog/sky/colour grade/vignette/grain/bloom, and original procedural
ambient bed + positional hum cue; GPU capture on the private virtual display
inside the #346 guard; deterministic measurement with the #417 tool; bounded
recorded iteration that brings mean luma, chroma, saturation, contrast, p95,
bloom, vignette and grain close to the reference content-frame fit.

**Does not:** claim exact reference parity or operator approval; reproduce the
reference's whole-game bright/dark arc in a single dim S1 section
(black/bright fractions and outer/center composition remain different); apply
reverb or wall occlusion (no Luanti bus API); claim per-node shader parity
(Luanti uses a client second-stage override); include the optional dust particle
system; replace library rooms, catalog entries or any frozen file; contain any
reference-game asset or audio. The profile remains `review_status: proposed`
and the tuning scales are explicit prototype choices recorded in `passes/`.
