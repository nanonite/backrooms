# #376 — VGGT as a measurement tool on open-world video

Date: 2026-12-09. Attempt 1/20. Inputs read: #355
(`2026-12-07-vggt-full/REPORT.md`), #373
(`2026-12-08-splat-parity-walk/REPORT.md`), and
`docs/research/issue-256-open-world-ingestion.md`. Non-commercial research
only.

## Verdict

**VGGT is useful here as a measurement aid, not as a room reconstruction.**
On the one open-world candidate that actually travels through space, VGGT
posed all 20 sampled frames and recovered a locally consistent slot-canyon
point cloud. Two independent 20-frame samplings agree closely on the
scale-free geometry: the waist-width profile has a 0.999 correlation and a
1.7 % worst paired difference, the wall-height medians differ by 1.3 %, and
the coarse footprint area differs by 3.1 %. The measurements show a slot
canyon about 3.5 m wide at waist height (1.1–3.1 m wide at 1.5–3 m above the
floor), with visible walls at least 3.6 m high and no ceiling. The current
accepted courtyard is 7–8 m wide with 7.0 m vertical walls and an orthogonal
L footprint.

The measurements do **not** support claiming the current room is a
reconstruction, and they do not give ground-truth metric scale. The scale is
declared from an assumed 1.6 m eye height; the local floor-ray spread and the
unmeasured eye height put the metric values at roughly ±13 %. VGGT's global
camera path also drifts over the 10 s clip, so path length and the footprint
are comparative, not survey-grade. The visible wall height is a lower bound:
the camera never sees the canyon rim.

**Recommendation: conditional go** for feeding the measured width range,
slot profile, visible-height lower bound, open-sky result and path sinuosity
into an authored slot-canyon candidate. **No-go** for feeding the VGGT point
cloud into collision or the frozen room contract, and no-go for treating the
current L-shaped courtyard as a reconstruction of this source. The operator
decides.

## 1. Step 0 — which footage actually travels?

Four candidates were inspected. The full record is in
[`step0_candidates.json`](step0_candidates.json); the motion probe is in
[`step0_motion_probe.json`](step0_motion_probe.json).

| Candidate | Resolution / length | What the frames show | Decision |
|---|---|---|---|
| `video-22909eb734e4d8e2` Antelope Canyon | 1280×720, 51.5 s | Edited tour with cuts at 7.77, 23.59, 31.23, 41.21 and 45.75 s. Segment **31.4–41.0 s** is a continuous forward dolly through a dark slot into a bright narrowing section; walls slide outward and the background changes. | **Selected segment.** Highest depth-dependent homography residual of all candidates (median 6.3 px, p75 29.1 px) and lowest homography inlier fraction (0.329 vs 0.645 for the fundamental model). |
| `video-d92fc1fa764aa3a2` Angel (Cornell, 1957) | 636×480, 226.3 s | Art film: title cards, black frames, hard cuts, static shots, pans and reflection shots. No continuous walk-through. | Rejected: no usable continuous camera travel. |
| `video-102caf53423018b7` corridor_straight | 1920×1080, 4.0 s | Synthetic indoor corridor with a real forward dolly. | Rejected as an open-world candidate: not outdoor, only 4 s, and already the accepted chevron-corridor source. |
| `video-2671b32f256a4ee7` corridor_t | 1920×1080, 4.0 s | Synthetic indoor T corridor with a real forward dolly. | Rejected for the same reasons. |

The Antelope segments were ranked with a pan/zoom discriminator. For each 1 s
pair, ORB matches were fitted with a RANSAC homography and a RANSAC
fundamental matrix. A pure pan or zoom fits a homography with a low residual;
a translating camera leaves depth-dependent residual. Segment **d** had the
highest residual and the lowest homography inlier fraction:

| Segment | Homography residual median / p75 (px) | H inlier frac | F inlier frac | Read |
|---|---:|---:|---:|---|
| a (0.0–7.7 s) | 2.21 / 7.61 | 0.432 | 0.768 | slow zoom/pan on a fixed opening |
| b (7.8–23.5 s) | 3.87 / 104.51 | 0.359 | 0.715 | cut/pan-heavy, outlier tail |
| c (23.6–31.2 s) | 1.82 / 3.85 | 0.478 | 0.760 | slow wall pan/zoom, no parallax |
| **d (31.4–41.0 s)** | **6.32 / 29.13** | **0.329** | **0.645** | **continuous forward travel through the slot** |
| e (45.8–51.4 s) | 2.63 / 6.83 | 0.375 | 0.797 | short, dark, downward tail |

The Antelope source is 720p, below the #355 1080p render gate. VGGT runs at
518×518, so the source is still larger than the model input, but the source
resolution and the unknown lens are limitations. No upscale was performed, and
no VGGT run was made on the rejected segments or sources.

## 2. Step 1 — sampling, VGGT, resource guard

Two independent 20-frame samplings of the selected segment were extracted
directly from the source video with the #355 20-of-96 recipe (15 train, 2 near,
3 far slots, chronological order preserved):

| Sample | Source frame indices | Time range | Frame-set SHA-256 |
|---|---|---|---|
| A | 941, 956, 971, … 1229 | 31.398–41.008 s | `73229ad8414e95a4…` |
| B | 947, 962, 976, … 1223 | 31.598–40.808 s | `d37b238e569c21c7…` |

The two plans are disjoint (no shared source frame). They use the same source
segment but different phases and slightly different inset ranges, so their
agreement tests sampling stability rather than a second video.

An initial 20-frame run over the wider 31.4–45.6 s range included the 41.21 s
cut. VGGT's camera centres jumped 1.23 units between the frames straddling the
cut and the per-frame point clouds stopped overlapping; that run was discarded
and is not used for any measurement. The final sampling stops at frame 1229
(41.01 s), before the cut. This is also why the Step 0 cut list includes
41.21 s even though the selected segment ends at 41.0 s.

The #346 guard passed before the GPU work: 44.16 GiB total available RAM
including reclaimable ARC, 17.92 GiB `mem_available`, and 10.17 GiB free VRAM,
against 32 GiB RAM / 8 GiB VRAM requirements. The two final runs were then made
one at a time with no other GPU user. The runner was the saved
`run_vggt_gsplat_pilot.py` at bf16 with `--depth-chunk 4` and
`--max-points 300000`; `--save-dense` was added to retain the depth maps for
measurement. Each run was measured with the existing `measure` wrapper.

| Sample | Frames | Points | Reprojection median / p95 / max (px) | Export peak VRAM (MiB) | Process peak (MiB) |
|---|---:|---:|---:|---:|---:|
| A | 20/20 posed | 300 000 | 0.296 / 0.817 / 1.634 | 8 780 | 11 441 |
| B | 20/20 posed | 300 000 | 0.227 / 0.774 / 1.335 | 8 780 | 11 441 |

VGGT does not "register" frames the way COLMAP does; all 20 frames are posed,
so the coverage is 20/20 by construction. The per-frame camera centre and
forward/up axes are recorded under `cameras` in
[`measurement/A.json`](measurement/A.json) and
[`measurement/B.json`](measurement/B.json). Reprojection error is internal
consistency, not accuracy. Per-frame depth-confidence medians are compressed
near 1.0 (A 1.02–2.64, B 1.03–2.43), which is the same behaviour #355 recorded;
it is reported per frame in [`export_meta/A.json`](export_meta/A.json) and
[`export_meta/B.json`](export_meta/B.json) but is not a useful per-frame
quality discriminator on this footage.

## 3. Step 2 — measurements and agreement

All values below are metres after the declared scale. The scale anchor is the
median vertical distance from the camera to the floor along the bottom-centre
image ray, with an assumed eye height of 1.6 m. The raw camera-space drop and
the full per-frame profile are in [`measurement/A.json`](measurement/A.json)
and [`measurement/B.json`](measurement/B.json).

### 3.1 Scale

| Quantity | Sample A | Sample B | Agreement |
|---|---:|---:|---:|
| Median floor-ray drop (VGGT units) | 0.3420 | 0.3473 | 1.5 % |
| Scale (m per VGGT unit) | 4.678 | 4.607 | 1.5 % |
| Floor-ray drop p10–p90 (units) | 0.305–0.382 | 0.307–0.390 | — |

The scale is **declared**, not recovered: `scale = 1.6 m / median_drop`. The
eye height is not known from the video, and the per-frame drop varies by about
±11 % around the median. Assuming a 1.5–1.7 m eye height adds another ±6 %.
The honest metric uncertainty is therefore **about ±13 %**, before any
global-pose drift; every metric number below carries it. The scale-free ratios
(width in eye-heights, height in eye-heights, sinuosity) do not.

### 3.2 Width profile

Three height bands were measured relative to the local floor: floor (0–0.5 m),
waist (0.5–1.5 m) and upper (1.5–3.0 m). The waist band is the primary number.

| Band | Sample | Median width (m) | Min / max (m) |
|---|---|---:|---:|
| Floor 0–0.5 m | A | 3.74 | 3.39 / 4.88 |
| Floor 0–0.5 m | B | 3.76 | 3.38 / 4.91 |
| **Waist 0.5–1.5 m** | **A** | **3.50** | **3.39 / 4.82** |
| **Waist 0.5–1.5 m** | **B** | **3.50** | **3.39 / 4.81** |
| Upper 1.5–3.0 m | A | 1.40 | 1.16 / 3.12 |
| Upper 1.5–3.0 m | B | 1.33 | 1.14 / 3.15 |

Paired across the 20 stations, the waist-width ratio B/A has mean 0.999,
median 0.998, maximum paired difference 1.7 %, and correlation **0.999**.
The per-frame waist profile rises from about 3.4 m to 4.8 m along the segment,
while the upper band stays near 1.1–1.3 m for the first half and widens to
about 3.1 m at the end. This is a slot profile: narrower with height, then
opening into a wider chamber. The current room has vertical walls and a
constant 7–8 m width.

### 3.3 Floor, walls and ceiling

| Quantity | Sample A | Sample B |
|---|---:|---:|
| Visible wall height above camera, median (m) | 2.04 | 2.08 |
| Visible total wall height above floor, median (m) | 3.64 | 3.68 |
| Visible total wall height above floor, max (m) | 3.85 | 3.90 |
| Height above first camera, p99 (m) | 2.86 | 2.84 |
| Horizontal ceiling plane detected | **no** | **no** |
| Horizontal-plane inlier fraction | 0.085 | 0.090 |

The wall height is a **lower bound**. The camera sees only the lower walls; the
frames never include the canyon rim, so VGGT cannot measure the true wall
height. The p99 point height is about 2.85 m above the first camera, i.e.
about 4.5 m above the floor under the 1.6 m eye-height assumption. The
horizontal-plane probe finds no ceiling on either sampling, which matches the
open-sky frames and the current room's no-ceiling choice.

### 3.4 Path and footprint

| Quantity | Sample A | Sample B | Agreement |
|---|---:|---:|---:|
| 3D path length (m) | 3.62 | 3.35 | 7.6 % |
| Horizontal path length (m) | 3.11 | 2.86 | 7.8 % |
| Straight-line span (m) | 2.42 | 2.30 | 5.0 % |
| Sinuosity (length / span) | 1.282 | 1.243 | 3.1 % |
| Total absolute turn (deg) | 184.6 | 168.0 | 9.4 % |
| Net turn (deg) | −141.0 | −132.8 | 6.0 % |
| Coarse footprint area (m²) | 26.6 | 25.8 | 3.1 % |
| Footprint bounds (m) | 6.5 × 7.5 | 6.5 × 7.25 | — |

The footprint is a coarse occupied-cell raster at 0.25 m from points 0–3 m
above the local floor and within 5 m of the camera path. The committed rasters
are [`topdown/A_grid.txt`](topdown/A_grid.txt) and
[`topdown/B_grid.txt`](topdown/B_grid.txt), with `#` for an occupied cell.
The same rasters are written as PNGs under the runtime root
(`.../vggt-measure-openworld/measure/{A,B}_topdown.png`); image files are
runtime artifacts under the repository's evidence ignore rule. The path
overlay was removed from the map because the global camera path and the
aggregate point cloud drift relative to each other over the clip; the occupied
blob is the measurement, and the path metrics are reported separately.

The path drift is real: per-frame point clouds overlap well for nearby frames
(median nearest-neighbour distance 0.006–0.011 units for frames 0/1, 0/5 and
0/10) but degrade to 0.059 units for frames 10/19. The global camera path
therefore moves relative to the observed geometry over the 10 s clip. A single
global floor plane is not stable either; three RANSAC seeds gave median
camera heights of 0.065–0.142 units. That is why the scale anchor uses the
local bottom-centre floor ray rather than a global plane, and why path length
and footprint are comparative rather than survey-grade.

## 4. Step 3 — comparison with the current room

The current accepted adaptation is
`slot-canyon-courtyard-v1`: an authored L-shaped polygon with vertices
(−4,−10), (4,−10), (4,2), (11,2), (11,8), (−4,8), an 8 m main-leg width, a
7 m bend width, 7.0 m walls, no ceiling, and `scale_calibrated: false`. Its
footprint area is 186 m² and its bounding box is 15 × 18 m. The comparison
record is [`measurement/room_comparison.json`](measurement/room_comparison.json).

| Aspect | Current room | VGGT measurement (10 s segment) | Reading |
|---|---|---|---|
| Waist width | 8.0 m main leg / 7.0 m bend | 3.50 m median, 3.39–4.82 m | The room is about twice the measured waist width and has no width variation. |
| Vertical profile | vertical walls, constant width | 3.5 m waist → 1.4 m at 1.5–3 m height | The source is a slot that narrows with height; the room is a box. |
| Wall height | 7.0 m | visible 3.6 m median, 3.9 m max, 4.5 m p99; rim not seen | Room height is not contradicted, but is not measured. VGGT only gives a lower bound. |
| Ceiling | none, open to sky | no horizontal ceiling detected | Agree. |
| Path | orthogonal L, one 90° turn, 25 m of legs | 3.1 m visible horizontal segment, sinuosity 1.28, net turn −141° | The room is an authored stand-in; the visible segment is much shorter and more curved. |
| Footprint | 186 m² | 26.6 m² for the 10 s segment | Not directly comparable: the room covers the whole source as a stand-in, while VGGT covers only the selected segment. |
| Scale | uncalibrated design units | 4.68 m per VGGT unit, ±13 % | VGGT supplies a declared metric anchor; it is not ground truth. |

The current room's only source-derived geometry is the single frame 1363
crops; the accepted adaptation explicitly says real dimensions, camera pose,
metric scale and canyon length are unknown, and the Hunyuan panorama is a
512×256 visual sky with no parallax. VGGT is the first depth/layout evidence
for this source: it supplies a local width profile, a visible height bound, an
open-sky confirmation and a short path with curvature. It does not supply the
full canyon length or the rim height.

What VGGT supplies that the current room gets wrong or lacks:

- **Width variation and a slot profile.** The room's 7–8 m constant width is
  about twice the measured 3.5 m waist width, and the source narrows to about
  1.4 m at 1.5–3 m above the floor. This is the largest, most stable
  difference; it agrees between samplings to 1.7 %.
- **A measured-length, curved path.** The visible segment is about 3.1 m long
  horizontally with sinuosity 1.28 and a net turn of about −141°, not an
  orthogonal L with a single 90° corner. The path length and turn carry the
  global-drift caveat.
- **An open-sky confirmation.** Both samplings find no horizontal ceiling
  plane. This supports the room's existing no-ceiling choice.
- **A declared metric anchor.** The room is explicitly uncalibrated; VGGT
  gives 4.68 m per VGGT unit under a 1.6 m eye-height assumption, with roughly
  ±13 % uncertainty.

What VGGT does **not** supply:

- A ceiling or rim height. The visible wall height is a lower bound.
- A reliable full-source footprint. Only the selected 10 s segment is
  measured, and the global camera path drifts.
- A collision mesh, a surface reconstruction, or ground-truth dimensions.
- Any evidence that the source is rectilinear or contains a room. It is a
  natural slot canyon.

## 5. Go / no-go

**Go (conditional)** for using these measurements as design constraints on a
new authored slot-canyon candidate:

- width about 3.5 m at waist height, not 7–8 m;
- a narrowing upper profile of about 1.4 m at 1.5–3 m above the floor;
- visible wall height of at least 3.6 m, with the rim explicitly unknown;
- open sky and no ceiling;
- a curved rather than orthogonal path (sinuosity about 1.3).

**No-go** for:

- feeding the VGGT point cloud into collision, the frozen room contract, or
  `catalog.json`;
- claiming the current L-shaped courtyard is a reconstruction of this source;
- treating the VGGT path length, footprint area or metric scale as ground
  truth. They are comparative, carry a declared eye-height assumption and
  about ±13 % metric uncertainty, and the global pose drifts over the clip;
- using VGGT to verify the 7.0 m wall height. The camera never sees the rim;
- claiming the 10 s segment represents the whole 51 s source.

## 6. What was run, and what was not

Run:

- Frame extraction for two disjoint 20-frame samplings of source frames
  941–1229 and 947–1223.
- Two VGGT exports (`bf16`, `--depth-chunk 4`, 300 000 points, dense maps
  saved) under the #346 guard, one process at a time.
- CPU measurement (`measure_open_world_vggt.py`) on both exports, the
  agreement comparison, and the comparison with
  `slot-canyon-courtyard-v1`.

Not run:

- No Hunyuan run, no splat training, no Godot render, no collider or mesh
  export.
- No edit to library rooms, `catalog.json`, `layout_eligible`, the frozen
  contract, `scripts/player.gd`, `godot_walk/project.godot` or
  `MATERIAL_LANGUAGE.md`.
- No VGGT run on the rejected segments, the Angel film, or the synthetic
  corridor sources.
- No claim of catalog admission or operator approval.

## 7. Reproduce

```bash
cd /mnt/sharedOs/backrooms-workspace
# 1. extract the two samplings (runtime root, outside git)
python3 godot_walk/scripts/prepare_open_world_samples.py \
  --out-root /mnt/sharedOs/backrooms-track-a-runtime/vggt-measure-openworld/samples

# 2. guard and VGGT export for each sampling, one at a time
for lab in A B; do
  D=/mnt/sharedOs/backrooms-track-a-runtime/vggt-measure-openworld/samples/$lab
  /home/goya/anaconda3/envs/marker/bin/python -I \
    godot_walk/scripts/run_vggt_gsplat_pilot.py measure \
    --label vggt-measure-$lab --output $D/vram.json -- \
    /home/goya/anaconda3/envs/marker/bin/python -I \
    godot_walk/scripts/run_vggt_gsplat_pilot.py export \
    --vggt-root build/vggt \
    --model-path $HOME/.cache/torch/hub/checkpoints/model.pt \
    --images-dir $D/chrono --output-dir $D/export \
    --device cuda --dtype bf16 --depth-chunk 4 \
    --max-points 300000 --save-dense
done

# 3. measure, compare samplings, compare with the accepted room
/home/goya/anaconda3/envs/marker/bin/python -I \
  godot_walk/scripts/measure_open_world_vggt.py analyse \
  --export-dir /mnt/sharedOs/backrooms-track-a-runtime/vggt-measure-openworld/samples/A/export \
  --out /mnt/sharedOs/backrooms-track-a-runtime/vggt-measure-openworld/measure/A.json \
  --label A --stride 2
/home/goya/anaconda3/envs/marker/bin/python -I \
  godot_walk/scripts/measure_open_world_vggt.py agreement \
  --a .../measure/A.json --b .../measure/B.json --out .../measure/agreement.json
/home/goya/anaconda3/envs/marker/bin/python -I \
  godot_walk/scripts/measure_open_world_vggt.py compare-room \
  --measurement .../measure/A.json \
  --adaptation godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v1/adaptation_standalone_accepted_v1.json \
  --room-gd godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v1/room.gd \
  --out .../measure/room_comparison.json
```

Runtime artifacts stay under
`/mnt/sharedOs/backrooms-track-a-runtime/vggt-measure-openworld/` (frames,
dense exports, logs, top-down maps). Only the small measurement records,
sampling manifests, guard records, export metadata and compressed contact
sheets are in git.

## 8. Limits

- The source is 720p and has an unknown lens and unknown stabilization; both
  can bias the geometry. The selected segment is one 10 s take from an edited
  51 s tour.
- The scale is a declared 1.6 m eye height, not a measurement. The per-frame
  floor-ray drop varies by about ±11 %, so metric values carry roughly ±13 %.
- VGGT's global camera path drifts over the 10 s clip. The local width and
  height profiles are much more stable than the path length, the turn angle
  and the footprint placement.
- The visible wall height is a lower bound; the rim is never in frame.
- The two samplings share the same footage and model. Their agreement shows
  sampling-phase stability, not correctness against ground truth.
- The current room is an explicitly bounded, uncalibrated stand-in. A
  mismatch with the source is expected and is not by itself a defect; the
  question is whether the measured constraints justify a new candidate.

## 9. Checks

- `python3 -m pytest -q godot_walk/scripts`: **2071 passed, 5 skipped, 96
  subtests passed** (405 s).
- `/home/goya/anaconda3/envs/nerfstudio/bin/python -m pytest -q
  scripts/splat_pipeline/tests`: **937 passed** (127 s).
- `python3 -m pytest -q godot_walk/scripts/test_vggt_scene_geometry.py`:
  13 passed (CPU-only geometry tests).
- `python3 -m pytest -q godot_walk/scripts/test_prepare_open_world_samples.py`:
  6 passed (sampling-plan tests).
- `ruff check` and `ruff format --check` on the new and modified Python files:
  clean.
- `python3 godot_walk/scripts/version_table.py check`: exit 0, 44 entries
  checked, no failures.
- `python3 godot_walk/scripts/module_chain_versions.py check`: exit 0,
  `valid: true`, no errors.
- `python3 godot_walk/scripts/library_upgrade.py postcheck`: exit 0, 2748
  seals checked, no problems.

No frozen file was modified: `catalog.json`, library rooms, `scripts/player.gd`,
`godot_walk/project.godot` and `MATERIAL_LANGUAGE.md` are untouched. No
catalog entry and no `layout_eligible` change was made.
