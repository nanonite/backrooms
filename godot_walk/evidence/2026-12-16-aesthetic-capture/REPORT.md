# #417 — Aesthetic capture: palette/light measurements and an ingestion-time filter

Date: 2026-12-16. Attempt 1/20. **Non-commercial research only.**

Status: **captured and measured Fugue in Void on a private Xvfb display; fitted
a versioned aesthetic profile; prototyped the profile on one copied library
room in the Godot PSX renderer and on a Luanti node-tile palette; proposed the
post-ingest pass and #416 `atmosphere` override.** Also captured a first
5-minute reference pass of Brutalism: Prelude on Stone on the same private
display (see §4). Nothing is admitted to the catalog; no frozen file (`catalog.json`,
library rooms, `scripts/player.gd`, `project.godot`,
`room_catalog/MATERIAL_LANGUAGE.md`), no catalog entry, no game asset and no
game frame above 320 px was committed. No git add/commit was performed; the
working tree is ready for review.

## Verdict

- **Display and guard (never overridden).** Every GUI/capture command ran
  through `godot_walk/scripts/virtual_display.sh --backend xvfb`; the helper
  discards the caller's DISPLAY, starts a private Xvfb `:90`, and enforces the
  #346 guard. Three guard **refusals** occurred during the run when host RAM
  available incl. reclaimable ARC dipped below 32 GiB (31.779, 31.954 and
  27.279 GiB). On each refusal the helper stopped without starting Xvfb, no
  display process was launched, the guard was not bypassed or edited, and the
  failed records are kept under `provenance/guard_refusal_*.json`. Later runs
  were started only when a fresh guard check itself passed. Successful runs:
  Fugue run01 free VRAM 9.729 GiB / RAM 41.934 GiB; Godot prototype 9.572 /
  33.860 GiB; Luanti before 9.572 / 40.847 GiB; Luanti after 9.572 / 40.278 GiB;
  BPOS run01 (see §4). Operator `solidcraft` processes were recorded and never
  touched; own GPU processes precheck = 0 (the two 2017 Unity games use Mesa
  llvmpipe on private Xvfb, Godot uses Vulkan on private Xvfb, Luanti uses
  llvmpipe on private Xvfb).
- **Part A capture — both downloaded Moshe Linke builds start on the private
  virtual display.** Both are old Unity 2017.2.0f3 builds whose unpacked files
  are not marked executable; they were started through the dynamic loader
  (`/lib64/ld-linux-x86-64.so.2` for Fugue x86_64, `/lib/ld-linux.so.2` for
  Brutalism x86) without changing the game folders. A scripted xdotool input
  sequence (forward holds, mouse/arrow look, E/space/click) drove the capture.
  Fugue run01 recorded **780 s, 1280×720 @ 10 fps, 7 800 frames**; BPOS run01
  recorded **300 s, 1280×720 @ 10 fps**. Runtime MP4s stay in
  `/mnt/sharedOs/backrooms-track-a-runtime/aesthetic-capture/` and are not
  committed. Fixed-interval stills (every 10 s) and section-change stills were
  extracted to runtime-only folders; only **22 thumbnails at 320×180 px** for
  Fugue (and 320 px thumbnails for BPOS) are committed with SHA-256
  provenance.
- **Part B measurement.** Deterministic OKLab k-means (10 swatches with
  weights), luminance mean/percentiles and over-time curves, saturation and
  OKLCh chroma, contrast, McCamy CCT and warm/cool index, radial
  vignette/fog-falloff rings, bloom halo proxy, grain sigma, and temporal
  flicker estimate. Fugue full run: 1 560 analysed frames at 2 fps, **17
  detected sections**; tables and SVG plots are under
  `measurements/fugue_in_void_run01/`. Content frames (475/1 560 with black
  fraction ≤ 0.5) measure mean luma **0.2150**, p50 **0.143**, p95 **0.623**,
  OKLab mean chroma **0.0143**, median CCT **5 023 K** (warm midtone),
  vignette index **0.252**, grain σ **0.0149**, bloom halo **0.250**.
- **Part C profile and prototypes.** `profile/aesthetic_profile_v0.1.0.json`
  (schema 1, profile version 0.1.0, `review_status: proposed`) contains a 9³
  sRGB LUT (2 187 values), OKLab tone-curve anchors, 10 palette swatches,
  chroma/tint grade, fog `#716d69` density **0.01261**, grain σ **0.01494**,
  vignette **0.25228**, measured bloom estimate (not applied) and 17
  per-section overrides. On a **copy** of the admitted library room
  `godot_gopro_industrial_hall_frame1097_v1` (`industrial-hall-panorama-v3`),
  the Godot PSX before/after captures show mean luma dropping from 0.41–0.50
  to **0.16–0.22**, CCT from 6 300–6 600 K to **5 000–5 580 K**, warm/cool
  index from −0.008–+0.014 to **+0.088–+0.159**, chroma ≈ **0.013** (profile
  target 0.014), and grain ≈ **0.017–0.018**. On a copied Luanti
  `hall_v2_1m` world palette, the 16×16 node-tile palette maps 216 unique
  colours through the same LUT and the before/after captures darken and
  desaturate the node tiles while leaving the HUD unchanged. Ingestion
  proposal: `profile/INGESTION_PROPOSAL.md` (post-ingest material pass,
  per-section override via the optional #416 `atmosphere` block).
- **Checks.** Three version checks, targeted tests and the full pytest suite
  are recorded at the end of this report (§7).

## 1. Display, guard and capture provenance

All runs are recorded in `provenance/virtual_display_*.json` and
`provenance/guard_*.json`. The three refusal records are included rather than
hidden:

| Guard record | ok | free VRAM GiB | RAM avail incl. ARC GiB | Own GPU procs | Action |
|---|---|---:|---:|---:|---|
| `guard_initial_precheck.json` | true | 9.439 | 34.606 | 0 | preflight passed |
| `guard_refusal_probe2_ram31_779.json` | false | 9.152 | 31.779 | 0 | helper refused before Xvfb; stopped, no override |
| `guard_refusal_ram31_954.json` | false | 9.498 | 31.954 | 0 | read-only recheck still below floor; no run |
| `guard_fugue_run01.json` | true | 9.729 | 41.934 | 0 | run01 capture (780 s) |
| `guard_refusal_godot_ram27_279.json` | false | 9.565 | 27.279 | 0 | helper refused; no Xvfb / no run |
| `guard_godot_prototype.json` | true | 9.572 | 33.860 | 0 | Godot prototype capture |
| `guard_luanti_before.json` | true | 9.572 | 40.847 | 0 | Luanti before capture |
| `guard_luanti_after.json` | true | 9.572 | 40.278 | 0 | Luanti after capture |
| `guard_bpos_run01.json` | true | 9.562 | 34.049 | 0 | BPOS run01 capture (300 s) |

The game captures were driven by
`scripts/capture_reference_game.sh` inside the committed wrapper. Never an
operator display was connected; the script refuses to run unless
`VIRTUAL_DISPLAY_ACTIVE=1` and only uses the helper-provided private `$DISPLAY`.
Input is logged in the runtime `input_log.txt`; game logs, stdout, video probe
JSON and `capture_meta.txt` (including the clicked configuration dialog id and
game window id) are runtime-only. `provenance/fugue_run01_frames_manifest.json`
lists all extracted full-resolution fixed-interval (77) and section-change (16)
frames with SHA-256; those frames stay in the runtime folder.

## 2. Part A — scripted capture (Fugue in Void run01)

- **Game:** Fugue in Void (Moshe Linke), Linux x86_64 Unity 2017.2.0f3,
  runtime-only copy under `/mnt/sharedOs/backrooms-track-a-runtime/reference-games/`.
  The manifest's RARs were already extracted; nothing was downloaded, installed
  or extracted by this run, and the game folder was not modified.
- **Launch:** the GTK Unity configuration dialog is shown first; the script
  resized it to 600×680 so its OK button fit the 1280×720 private screen and
  clicked it, then waited for the `Fugue in Void` window. Renderer on Xvfb was
  Mesa llvmpipe (LLVM 20.1.2), OpenGL 4.5.
- **Capture:** 780 s at 10 fps, h264 runtime MP4
  (`session.mp4`, SHA-256
  `098cd3d7844a2b9e48df25dfe0042dfebcecbfd0f85e60604b6942abb72eb9dc`,
  7 800 frames, ~163 MB, not committed). The 13-minute opening arc contains
  title/line-art/monument/white-flash/dune/water/shore/building/stair/concrete
  scenes; our scripted inputs were sent throughout but the capture coverage
  reached the concrete architecture section (s14–s16, 725–780 s), not a full
  45-minute play-through. Fixed-interval stills every 10 s (77) and every
  detected section-change frame (16) were extracted to runtime-only PNGs.
- **Committed reference imagery:** 22 thumbnails at **320×180 px** under
  `captures/reference_fugue_in_void/` plus `provenance.json` (source video
  path, SHA-256, timestamp, type fixed/section-change, thumbnail SHA-256). No
  full game frame or game asset is committed.

## 3. Part B — measurements (Fugue in Void run01)

Tool: `godot_walk/scripts/aesthetic_capture.py` + `aesthetic_oklab.py`,
`aesthetic_metrics.py`, `aesthetic_sections.py`, `aesthetic_temporal.py`,
`aesthetic_plots.py`; tests in `test_aesthetic_capture.py` (11 tests). Analysis
sampled 2 frames/s (1 560 frames), per-frame palette k=10 (requested range
8–12), pixel strides: palette 8, colour/luma 4, spatial radial/grain 2.
Sections are detected from frame-to-frame luma difference plus OKLab mean
shift (threshold max(0.035, 2.5×median, median+5×MAD), min 4 s section); cut
boundaries are listed in `metrics.json`.

### Global summary (all analysed frames)

| Metric | Value |
|---|---:|
| Mean display luma / linear luminance | 0.0827 / 0.04181 |
| Luma percentiles p05 / p25 / p50 / p75 / p95 | 0.0180 / 0.0275 / 0.0445 / 0.1029 / 0.3177 |
| Black fraction (<0.02 luma) / white clip (>0.98) | 0.667 / 0.024 |
| Mean HSV saturation / OKLCh chroma / chroma p90 | 0.128 / 0.00595 / 0.01063 |
| Contrast (luma std) / p95−p5 | 0.1056 / 0.2997 |
| Median CCT / warm-cool index | 6 175 K / +0.066 |
| Haze RGB / hex | (0.153, 0.147, 0.141) / `#262523` |
| Radial luminance center / mid / outer / corner | 0.0883 / 0.0815 / 0.0825 / 0.0831 |
| Vignette index / outer÷center ratio / radial slope | 0.291 / 1.198 / −0.0056 |
| Grain σ (median) / bloom halo / bright fraction | 0.0133 / 0.155 / 0.029 |
| Temporal flicker index / peak / amplitude ratio (2 fps analysis) | 0.153 / 0.763 Hz / 0.0176 |
| Detected sections (min 4 s) | 17 |

The 2 fps analysis has a 1 Hz Nyquist limit; a 10 fps clip measurement of the
representative sand/water section is reported under §3.2 for higher-frequency
flicker/grain. **Content-frame fit** (frames with black fraction ≤ 0.5: 475
frames, used for the profile): mean luma **0.2150**, linear luminance
**0.10479**, p05/p25/p50/p75/p95 =
**0.05894 / 0.09 / 0.14319 / 0.29278 / 0.62285**, black fraction **0.165**,
saturation **0.294**, OKLCh chroma **0.01433**, contrast std **0.190**
(p95−p5 **0.564**), median CCT **5 023.3 K**, warm/cool **+0.110**,
vignette **0.252**, outer/center **1.331**, grain **0.01494**, bloom halo
**0.250** (bright fraction 0.0689), haze RGB (0.4417, 0.4267, 0.4113). The
mostly-black title/transition frames are measured in the full table but
excluded from the profile fit; this is recorded in the profile provenance.

### Global palette (OKLab k-means, all frames, k=10)

| # | Hex | Weight | OKLab (L, a, b) |
|---:|---|---:|---|
| 1 | `#000000` | 0.5941 | 0.000, 0.0000, -0.0000 |
| 2 | `#0e0d07` | 0.0867 | 0.157, -0.0008, 0.0124 |
| 3 | `#020200` | 0.0761 | 0.084, -0.0026, 0.0122 |
| 4 | `#1f1b15` | 0.0659 | 0.223, 0.0032, 0.0122 |
| 5 | `#332c26` | 0.0519 | 0.299, 0.0066, 0.0133 |
| 6 | `#463d35` | 0.0453 | 0.366, 0.0085, 0.0154 |
| 7 | `#62574d` | 0.0297 | 0.463, 0.0094, 0.0193 |
| 8 | `#fbf9f7` | 0.0295 | 0.984, 0.0010, 0.0038 |
| 9 | `#887a6e` | 0.0141 | 0.589, 0.0107, 0.0228 |
| 10 | `#beb0a2` | 0.0066 | 0.765, 0.0097, 0.0233 |

The palette is near-neutral greyscale with a consistent small positive OKLab
`b` (warm/yellow) axis; the brightest swatch `#fbf9f7` is near-white, the
darkest is pure black.

### Per-section measurements (17 sections)

| Section | Time (s) | Mean luma | p50 / p95 | Saturation | OKLCh chroma | Contrast std | CCT K | Warm/cool | Hue deg (shift) | Vignette | Grain | Bloom | Top swatches |
|---|---:|---:|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---|
| s0 | 0.0–46.0 | 0.0102 | 0.002 / 0.048 | 0.001 | 0.0001 | 0.033 | 6504 | +0.056 | 62.5 (—) | 0.499 | 0.0205 | 0.129 | `#000000`(0.89) `#030202`(0.04) `#0a0a0a`(0.03) |
| s1 | 46.0–194.0 | 0.0138 | 0.006 / 0.056 | 0.034 | 0.0011 | 0.035 | 6425 | +0.010 | 100.9 (+38.5) | 0.342 | 0.0197 | 0.075 | `#000000`(0.85) `#020201`(0.05) `#0b0b07`(0.04) |
| s2 | 194.0–202.0 | 0.1612 | 0.078 / 0.680 | 0.214 | 0.0074 | 0.210 | 6182 | +0.028 | 98.6 (-2.3) | 0.050 | 0.0028 | 0.417 | `#0b0b07`(0.31) `#171714`(0.26) `#2c2b28`(0.13) |
| s3 | 202.0–232.5 | 0.0166 | 0.003 / 0.077 | 0.071 | 0.0026 | 0.051 | 6117 | +0.042 | 101.8 (+3.2) | 0.216 | 0.0106 | 0.162 | `#000000`(0.72) `#020201`(0.15) `#090906`(0.06) |
| s4 | 232.5–241.5 | 0.7176 | 0.737 / 0.958 | 0.040 | 0.0043 | 0.170 | 6345 | +0.016 | 73.2 (-28.6) | 0.490 | 0.0061 | 0.193 | `#fdfdfc`(0.46) `#292826`(0.08) `#65625f`(0.07) |
| s5 | 241.5–337.5 | 0.0079 | 0.000 / 0.051 | 0.008 | 0.0004 | 0.043 | 6146 | +0.031 | 94.1 (+21.0) | 0.180 | 0.1064 | 0.034 | `#000000`(0.95) `#010101`(0.03) `#060603`(0.01) |
| s6 | 337.5–409.5 | 0.1997 | 0.087 / 0.625 | 0.232 | 0.0106 | 0.223 | 6201 | +0.059 | 73.6 (-20.5) | 0.074 | 0.0081 | 0.372 | `#000000`(0.30) `#1a1710`(0.17) `#070602`(0.16) |
| s7 | 409.5–449.5 | 0.0207 | 0.010 / 0.067 | 0.139 | 0.0087 | 0.046 | 5039 | +0.186 | 93.8 (+20.2) | 0.365 | 0.0088 | 0.078 | `#000000`(0.44) `#010100`(0.35) `#080702`(0.11) |
| s8 | 449.5–454.0 | 0.1916 | 0.128 / 0.637 | 0.438 | 0.0221 | 0.195 | 4990 | +0.157 | 72.5 (-21.3) | 0.289 | 0.0156 | 0.220 | `#251e16`(0.36) `#120e07`(0.28) `#3e3328`(0.18) |
| s9 | 454.0–458.0 | 0.2048 | 0.129 / 0.707 | 0.417 | 0.0223 | 0.205 | 5041 | +0.152 | 71.3 (-1.2) | 0.100 | 0.0162 | 0.203 | `#19130c`(0.41) `#2d241b`(0.29) `#45392d`(0.10) |
| s10 | 458.0–463.5 | 0.2299 | 0.133 / 0.839 | 0.425 | 0.0236 | 0.233 | 5021 | +0.150 | 72.6 (+1.3) | 0.205 | 0.0155 | 0.235 | `#151109`(0.36) `#292118`(0.26) `#463a2d`(0.15) |
| s11 | 463.5–568.5 | 0.0362 | 0.016 / 0.126 | 0.143 | 0.0054 | 0.065 | 5314 | +0.101 | 79.4 (+6.8) | 0.481 | 0.0199 | 0.163 | `#000000`(0.71) `#0d0b04`(0.08) `#030200`(0.06) |
| s12 | 568.5–583.5 | 0.0873 | 0.039 / 0.511 | 0.155 | 0.0060 | 0.140 | 6067 | +0.043 | 75.4 (-4.0) | 0.478 | 0.0097 | 0.153 | `#000000`(0.53) `#110f09`(0.15) `#030301`(0.10) |
| s13 | 583.5–725.5 | 0.1221 | 0.026 / 0.832 | 0.210 | 0.0085 | 0.232 | 6280 | +0.060 | 75.3 (-0.1) | 0.303 | 0.0142 | 0.269 | `#000000`(0.43) `#0f0d07`(0.16) `#201c16`(0.11) |
| s14 | 725.5–732.5 | 0.2245 | 0.203 / 0.459 | 0.298 | 0.0179 | 0.137 | 4848 | +0.174 | 66.9 (-8.4) | 0.050 | 0.0167 | 0.000 | `#453c34`(0.18) `#26211b`(0.17) `#352e28`(0.15) |
| s15 | 732.5–773.0 | 0.2278 | 0.221 / 0.324 | 0.256 | 0.0175 | 0.061 | 4828 | +0.174 | 61.6 (-5.3) | 0.016 | 0.0204 | 0.000 | `#423932`(0.20) `#3b322c`(0.19) `#483f38`(0.13) |
| s16 | 773.0–780.0 | 0.2292 | 0.207 / 0.372 | 0.257 | 0.0174 | 0.089 | 4855 | +0.173 | 63.7 (+2.1) | 0.013 | 0.0199 | 0.000 | `#2f2822`(0.29) `#63584e`(0.15) `#221d17`(0.13) |

Dominant hue shifts are large only at transitions (e.g., s1→s2 −2°, s3→s4
−28.6°, s5→s6 −20.5°, s7→s8 −21.3°) and settle around 61–73° warm neutral in
the architecture sections; s8–s10 are the warmest sand/water scenes (CCT
~5 020 K, warm/cool +0.15–0.16, saturation ~0.43); the coolest neutral scenes
are the cold/wet predecessor frames around 6 100–6 500 K. Per-section
palettes (10 swatches each) are in `metrics.json` and
`plots/section_palettes.svg`; per-frame values are in `frames.csv` and
`metrics.json` (each frame includes its own k-means palette). Plots:
`plots/luminance_over_time.svg`, `saturation_over_time.svg`,
`contrast_over_time.svg`, `black_fraction_over_time.svg`,
`global_palette.svg`, `section_palettes.svg`.

### 3.2 Flicker/grain clip analysis (10 fps)

A 20-second clip from the warm water section (source t=449.5–469.5 s, local
clip 0–20 s, 200 frames at 10 fps, Nyquist 5 Hz) was analysed separately so the
flicker estimate is not limited by the 2 fps full-run analysis; results are in
`measurements/fugue_water_clip_10fps/metrics.json`.

| Metric (clip) | Value |
|---|---:|
| Mean luma / linear luminance | 0.2211 / 0.09565 |
| Luma p05 / p50 / p95 | 0.0467 / 0.1374 / 0.7425 |
| Saturation / OKLCh chroma | 0.4269 / 0.02325 |
| Contrast std / p95−p5 | 0.2175 / 0.6959 |
| Median CCT / warm-cool | 5 019 K / +0.154 |
| Vignette / outer÷center | 0.302 / 0.931 |
| Grain σ / bloom halo / bright fraction | 0.0156 / 0.219 / 0.049 |
| Temporal flicker index / peak / amplitude ratio | 0.0158 / 2.15 Hz / 0.0045 |
| Dominant hue / palette top | 72.9° / `#1c160f`(0.24) `#0f0c05`(0.19) `#2c231a`(0.18) |

The 2.15 Hz residual is low-amplitude (0.45% luma amplitude) water sparkle,
not a calibrated 8 Hz lamp flicker; no strong periodic lamp flicker was
measured in the captured arc.

## 4. Other Moshe Linke game — Brutalism: Prelude on Stone run01

Captured on the same private Xvfb display after the Fugue run, using the same
script with `REFERENCE_GAME_KEY=brutalism-prelude-on-stone`. The 32-bit x86
Unity 2017.2.0f3 build launched through `/lib/ld-linux.so.2`; its configuration
dialog title is `Brutalism: Prelude on Stone Configuration`. Capture: 300 s at
10 fps, 1280×720, 3 000 frames (guard 9.562 GiB VRAM / 34.049 GiB RAM, own GPU
procs 0, exit 0). Runtime-only MP4/logs are under
`/mnt/sharedOs/backrooms-track-a-runtime/aesthetic-capture/brutalism-prelude-on-stone/run01`
(video SHA-256 recorded in `provenance/manifest.json`).

The game renders a **2.96:1 cinematic picture letterboxed inside 1280×720**
(active rows 144–575, black bars 144 px top and bottom). The measurement tool
was extended with `--crop` and the primary metrics below crop the active
1280×432 area (`--crop 1280:432:0:144`); the uncropped frame's black fraction
is 0.434 due solely to those bars. 29 fixed-interval (every 10 s) and 4
section-change stills were extracted runtime-only; 10 thumbnails at 320×180 px
(+ provenance) are committed under `captures/reference_brutalism/`.

| Metric (active crop) | Value |
|---|---:|
| Mean display luma / linear luminance | 0.6811 / 0.57433 |
| Luma p05 / p25 / p50 / p75 / p95 | 0.463 / 0.580 / 0.685 / 0.786 / 0.867 |
| Black fraction / white clip | 0.058 / 0.496 |
| Mean HSV saturation / OKLCh chroma / chroma p90 | 0.00003 / 0.00001 / 0.00005 |
| Contrast std / p95−p5 | 0.1598 / 0.4040 |
| Median CCT / warm-cool index | 6 503.5 K / +0.00005 |
| Haze RGB / radial center→corner / vignette | 0.6965 / 0.687→0.666 / 0.111 |
| Grain σ / bloom halo / bright fraction | 0.0097 / 0.0836 / 0.497 |
| Temporal flicker index / peak / amplitude ratio (2 fps) | 0.0311 / 0.897 Hz / 0.0056 |
| Detected sections | 5 |

BPOS is pure greyscale (chroma and saturation essentially zero) and
high-key: 49.7% of active pixels are white-clipped, with a pure-white `#fdfdfd`
swatch at 0.499 weight. Sections: `s0` 0–11 s black open (luma 0.047);
`s1` 11–241.5 s high-key white concrete exterior (luma 0.829, p50 0.846);
`s2` 241.5–246.5 s transition (0.399); `s3` 246.5–268.5 s dark corridor
(0.102); `s4` 268.5–300 s grey interior (0.269). Global palette top swatches:
`#fdfdfd`(0.499) `#a6a6a6`(0.099) `#7c7c7c`(0.077) `#959595`(0.073)
`#424242`(0.064) `#2d2d2d`(0.051) `#000000`(0.051) `#0e0e0e`(0.049)
`#5d5d5d`(0.036) `#d0cfcd`(0.002). No profile was fit from BPOS in this run;
it is reported as the second-game measurement for a future comparison/profile
proposal.

## 5. Part C — versioned aesthetic profile proposal

`profile/aesthetic_profile_v0.1.0.json` (schema 1, profile id
`aesthetic_profile_v0_1_0`, version `0.1.0`, `review_status: proposed`,
created 2026-12-16). Fit to the Fugue run01 measurements with the content-frame
filter `black_fraction <= 0.5` (475 of 1 560 frames selected; the filter is
recorded in provenance) so mostly-black title/transition cards do not collapse
the tone curve. The source video SHA-256 and tool version are recorded; no
game frame or asset is stored in the profile.

| Part | Fitted values | Method |
|---|---|---|
| Palette | 10 OKLab swatches (below) | OKLab k-means on content frames, weights by share |
| Tone curve | input OKLab L anchors `0.0, 0.1579, 0.3705, 0.5982, 0.8054, 0.9619, 1.0` → output L `0.0, 0.1686, 0.2044, 0.2625, 0.4116, 0.7020, 1.0` | monotone piecewise-linear mapping from input luma anchors 0/0.05/0.25/0.5/0.75/0.95/1 to measured content luma percentiles p05/p25/p50/p75/p95 |
| Palette mapping / LUT | 9×9×9 sRGB LUT, 2 187 values, r-major; `chroma_gain 0.08851`, `bias_a +0.00385`, `bias_b +0.01299` | canonical sRGB grid mean chroma 0.16191 → target content chroma 0.01433; bias from weighted palette mean a,b; baked LUT matches analytical grade (unit test <0.03 mean abs) |
| Fog | colour `#716d69` (RGB 0.44173, 0.42667, 0.41130), density **0.01261** | haze colour from bright-low-chroma pixels; optical depth = 0.5×vignette index when outer/center ≥1 (measured ratio 1.331; fallback documented), ÷ nominal 10 m depth |
| Grain | σ **0.01494** luma (0.2988 normalized to 0.05) | median per-frame high-frequency residual (MAD×1.4826) across content frames |
| Vignette | strength **0.25228**, radius 0.72, softness 0.45 | measured mean vignette index (1−corner/center) across content frames |
| Bloom | measured halo **0.250**, bright fraction 0.0689; not applied in prototype | bright-fraction + dilated-halo contrast proxy; recorded as estimate only |
| Section overrides | 17 entries (`section_overrides[]`) | per-section palette, hue/shift, luma, CCT, warm/cool, chroma, vignette, grain, bloom |

Profile palette swatches:

| # | Hex | Weight | OKLab (L, a, b) |
|---:|---|---:|---|
| 1 | `#080702` | 0.1960 | 0.126, −0.0021, 0.0140 |
| 2 | `#1b1711` | 0.1912 | 0.206, 0.0023, 0.0127 |
| 3 | `#312a24` | 0.1586 | 0.291, 0.0065, 0.0135 |
| 4 | `#453b34` | 0.1386 | 0.361, 0.0086, 0.0155 |
| 5 | `#000000` | 0.0941 | 0.001, 0.0001, 0.0000 |
| 6 | `#5e5349` | 0.0811 | 0.451, 0.0094, 0.0194 |
| 7 | `#fcfaf7` | 0.0678 | 0.986, 0.0010, 0.0040 |
| 8 | `#7d6f63` | 0.0421 | 0.551, 0.0106, 0.0227 |
| 9 | `#a29385` | 0.0177 | 0.673, 0.0108, 0.0248 |
| 10 | `#d2c3b5` | 0.0128 | 0.826, 0.0097, 0.0241 |

The profile and its `atmosphere_mapping_proposal` are proposals only. The
ingestion-time application (post-ingest material pass, copy-before-edit,
section override through the optional #416 `atmosphere` block, rollback and
operator gates) is written up in `profile/INGESTION_PROPOSAL.md`.

### 5.1 Godot PSX renderer prototype (one library room, copy only)

Room: catalog module `godot_gopro_industrial_hall_frame1097_v1`
(`res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-panorama-v3/room.tscn`).
A copy of `room.tscn` + `room.gd` lives under
`prototype/godot/industrial_hall_copy/` (only the script resource path was
remapped to the copied script); the copy reads the original room's textures
read-only. The copy still uses the project's PSX preset (`library_psx_preset.gd`,
URSC 1.5 subset) and `PsxPostEffect` (pixel 3 / 24 levels). The prototype
overlay `aesthetic_filter_overlay.gd` + `aesthetic_filter.gdshader` loads the
profile JSON at runtime, packs its 9³ LUT into a runtime `ImageTexture`, and
draws a full-screen pass after the PSX scene: LUT sampling, screen-space fog
haze from `fog_color`/`density`, vignette and deterministic grain. No frozen
room, shader, player, project setting or catalog file was edited.

Capture: `capture_aesthetic_prototype.gd` (four fixed poses from the room's own
`capture_room.gd`: spawn, support rows, roof grid, far boundary), 1280×720,
16 settle frames per state, through
`virtual_display.sh --backend xvfb` (Vulkan on private display; guard
9.572 GiB VRAM / 33.860 GiB RAM; exit 0). Raw PNGs are runtime-only; committed
captures `captures/godot/{before,after,compare}_*.jpg` and manifest.

| Pose | State | Mean luma | OKLCh chroma | Saturation | CCT K | Warm/cool | Vignette | Grain σ |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| spawn_toward_windows | before | 0.496 | 0.0108 | 0.055 | 6509 | -0.002 | 0.002 | 0.0030 |
| spawn_toward_windows | after | 0.215 | 0.0129 | 0.218 | 5476 | +0.099 | 0.211 | 0.0178 |
| support_rows | before | 0.468 | 0.0115 | 0.061 | 6581 | -0.008 | 0.000 | 0.0104 |
| support_rows | after | 0.214 | 0.0128 | 0.225 | 5579 | +0.088 | 0.000 | 0.0180 |
| roof_grid | before | 0.410 | 0.0161 | 0.087 | 6300 | +0.014 | 0.000 | 0.0060 |
| roof_grid | after | 0.182 | 0.0130 | 0.242 | 5522 | +0.094 | 0.091 | 0.0176 |
| far_boundary | before | 0.405 | 0.0029 | 0.017 | 6449 | +0.004 | 0.044 | 0.0264 |
| far_boundary | after | 0.156 | 0.0131 | 0.250 | 4996 | +0.159 | 0.121 | 0.0171 |

The after frames move from neutral/bright toward the profile target (content
mean luma 0.2150, chroma 0.0143, warm midtone ~5 023 K): mean luma 0.16–0.22,
chroma 0.013, CCT 5 000–5 580 K, warm/cool positive, grain 0.017–0.018.
Limitation (from #416): the URSC library shaders define `FOG_DISABLED` and
`UNSHADED`, so true `Environment` depth fog does not shade them; the prototype
applies fog as a screen-space haze uniform from the fitted density/colour, and
an opt-in lit/fog material variant remains an operator decision (#263).

### 5.2 Luanti node-tile palette prototype

A copy of the `hall_v2_1m` world's `worldmods/luanti_voxel/textures/voxel_palette.png`
(16×16 = 256 entries, 216 unique 6×6×6 palette colours) was mapped through the
same profile LUT by `godot_walk/scripts/aesthetic_luanti_palette.py` into a
runtime work folder; the committed mapping JSON is
`prototype/luanti/palette_mapping.json` (256 entries, 216→216 unique, mean
pixel value 107.6 → 42.6, warm bias; source SHA-256 recorded). The `before`
run used a copy of `worlds/voxel_hall_v2_1m` with the original palette; the
`after` run used a fresh copy whose worldmod palette is the mapped PNG. Both
ran through `virtual_display.sh --backend xvfb` with the existing Luanti
`voxel_serve.conf`/`voxel_client.conf` (1280×720, llvmpipe); captures are
`captures/luanti/{before,after,compare}_{spawn_up_hall,walk_01_forward}.jpg`.
The node tiles darken/desaturate (warm bias), HUD/chat stays unchanged; Luanti
fog/grain/vignette are runtime/engine presentation parameters and were not
claimed as parity.

| Pose | State | Mean luma | OKLCh chroma | Saturation | CCT K | Warm/cool | Grain σ |
|---|---|---:|---:|---:|---:|---:|---:|
| spawn_up_hall | before | 0.200 | 0.0083 | 0.124 | 6606 | -0.006 | 0.0032 |
| spawn_up_hall | after | 0.068 | 0.0056 | 0.164 | 6017 | +0.044 | 0.0017 |
| walk_01_forward | before | 0.178 | 0.0080 | 0.131 | 6782 | -0.019 | 0.0029 |
| walk_01_forward | after | 0.060 | 0.0055 | 0.162 | 6025 | +0.043 | 0.0017 |

## 6. What still needs operator decisions / limitations

- **Profile approval:** `aesthetic_profile_v0.1.0.json` is `proposed`; the
  content-frame filter (`black_fraction <= 0.5`) and the fog fallback formula
  are documented fit choices, not operator-approved art direction.
- **Capture coverage:** Fugue run01 covers 13 minutes of the opening arc
  (including the first concrete architecture section) at 10 fps; it is not a
  complete 45-minute play-through. The script can be re-run by the operator
  with a longer duration if a full section-by-section arc is wanted; no
  OPERATOR_WINDOW script was needed because both builds start on the private
  Xvfb display.
- **BPOS coverage:** first 300 s pass only, pure-greyscale/high-key, letterbox
  cropped to the active 1280×432 area for metrics; see §4. No BPOS profile fit
  or comparison prototype was made in this issue.
- **Library renderer limit:** URSC `FOG_DISABLED`/`UNSHADED` means the Godot
  prototype's fog/vignette/grain is a post-pass approximation; a lit/fog
  material variant is #263/#416 operator scope. The copy's textures/geometry
  were not modified.
- **No frozen changes / no catalog entries / no game assets:** all new files
  are evidence, scripts and tests; frozen hashes are in
  `provenance/manifest.json`. `registration_accepted=false`,
  `scale_calibrated=false` and `operator_approved=false` remain.

## 7. Checks

| Check | Command | Result |
|---|---|---|
| Three version checks | `bash godot_walk/scripts/check_versions.sh` | **version table: ok; module chain: ok; retired literals: ok** (exit 0) |
| New tool tests | `python3 -m pytest -q godot_walk/scripts/test_aesthetic_capture.py` | **11 passed** |
| Display guard regression + new tests | `python3 -m pytest -q godot_walk/scripts/test_aesthetic_capture.py godot_walk/scripts/test_virtual_display_guard.py` | **14 passed** |
| Full script suite | `python3 -m pytest -q godot_walk/scripts` | **2 092 passed, 5 skipped, 96 subtests passed** (742.07 s, exit 0) |
| Lint (new scripts) | `ruff check godot_walk/scripts/aesthetic_*.py godot_walk/scripts/test_aesthetic_capture.py` | **All checks passed!** |
| Shell syntax | `bash -n` on `capture_reference_game.sh` and `capture_luanti_palette.sh` | **ok** |
| Godot script parse | `godot4 --headless --check-only --script` on `capture_aesthetic_prototype.gd` and `aesthetic_filter_overlay.gd` | exit 0 |
| Godot prototype render | `virtual_display.sh --backend xvfb -- godot4 ... capture_aesthetic_prototype.gd` | exit 0, guard pass (9.572 GiB VRAM / 33.860 GiB RAM), 8 captures, `AESTHETIC_PROTOTYPE_CAPTURE_COMPLETE` |
| Luanti palette before/after | `virtual_display.sh --backend xvfb -- capture_luanti_palette.sh before/after` | both exit 0, guard pass (9.572 / 40.847 and 9.572 / 40.278 GiB), 2 poses each |
| Reference captures | `virtual_display.sh --backend xvfb -- capture_reference_game.sh ...` | Fugue 780 s exit 0 (9.729 / 41.934 GiB); BPOS 300 s exit 0 (9.562 / 34.049 GiB) |
| Frozen/tracked files | `git status --short` | 0 modified tracked files; only new untracked evidence and scripts; no commit |
| Provenance manifest | `provenance/manifest.json` | SHA-256 of every other evidence file (manifest itself excluded), frozen snapshot hashes, runtime artifact refs, guard summary |

Guard refusals (no run started, no override) are listed in §1 and under
`provenance/guard_refusal_*.json`; the #346 guard was never edited or
bypassed.
