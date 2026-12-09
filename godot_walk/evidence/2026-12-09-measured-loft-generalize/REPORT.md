# #383 — Generalising the measured loft: a second source (GoPro abandoned factory)

Date: 2026-12-09. Attempt 1/20. Non-commercial research only.
Inputs read: #376 (`2026-12-09-vggt-measure-openworld/REPORT.md`), #377
(`2026-12-09-measured-canyon-room/REPORT.md`), #378
(`2026-12-09-canyon-loft/REPORT.md`), #379
(`2026-12-09-canyon-uv/REPORT.md`), #380
(`2026-12-09-canyon-displace/REPORT.md`), #381
(`2026-12-09-canyon-vertex-ao/REPORT.md`) and #382
(`2026-12-09-panorama-depth-research/REPORT.md`).

Status: **experimental second-source candidate, pending operator review.**
Nothing was registered, calibrated, admitted to the catalog, pushed or closed.
`registration_accepted=false`, `scale_calibrated=false` and
`operator_approved=false` everywhere. No existing library room, catalog entry,
`layout_eligible` flag or frozen file was edited.

## Verdict

**The sweep mechanics generalise; the measurement-to-spec decisions do not
transfer automatically.** The same generator skeleton (a ring swept along a
smoothed path, arc-length UVs, a bounded horizontal-layer displacement and the
same mesh as the collider) built a 2 400-triangle hall from a second, unrelated
source with **no change to the sweep, UV or displacement code paths**. But the
second source needed **six explicit hand adjustments** before the spec was
honest: trim the segment before VGGT's path diverges, reject the measured floor
and upper width bands, declare a ceiling height, repeat the waist width
vertically, keep the canyon's eye-height scale anchor although the camera is a
drone, and use the image content to override the step-0 residual ranking.

So the answer to "does the method generalise?" is **conditionally yes for the
geometry pipeline, no for a cookbook measurement recipe**. The canyon result was
not a one-off, but a new source still needs a person to decide which measured
bands are physical and where the camera path stops being trustworthy.

The candidate is a 25 m closed hall, 9.34 m median waist width, 4.5 m declared
flat ceiling, 20-vertex closed ring, 60 rings, 2 400 triangles (80 % of the
3 000 PSX budget), one continuous mesh with arc-length UVs and a ±9.3 cm strata
displacement. The source is `video-ccf9722164a0bdc8` (GoPro FPV drone through
an abandoned factory), segment **101.5–107.3 s**. It is 720p, and the drone is
not at eye height, so the metric scale carries a wider uncertainty than the
canyon's ±13 %.

## 1. Step 0 — choosing a second source

The #376 Step 0 had already ruled out `video-22909eb734e4d8e2` (selected for
the canyon), `video-d92fc1fa764aa3a2` (Angel, art film), `video-102caf53423018b7`
and `video-2671b32f256a4ee7` (4 s synthetic corridors). This run probed the
eight remaining library videos with the same ORB + RANSAC discriminator on
1 s-apart pairs, spread across the whole video rather than only its opening, and
inspected 1 fps contact sheets. The full record is
[`step0_candidates.json`](step0_candidates.json); the per-pair profile of the
chosen source is [`step0_segments.json`](step0_segments.json); the decision is
[`step0_selection.json`](step0_selection.json).

| Source | Content | Resolution / length | Pairs | Median H residual (px) | H inlier frac | Scene cuts | Decision |
|---|---|---|---:|---:|---:|---:|---|
| `video-51abd379f94b8f84` | `corridor_corner` | 1920×1080, 4.0 s | 2 | 0.52 | 0.84 | 0 | Reject: synthetic 4 s indoor corner; already a library room source; not open-world. |
| `video-61b91dbeb9026dc7` | `corridor_x` | 1920×1080, 4.0 s | 1 | 2.13 | 0.48 | 0 | Reject: synthetic 4 s indoor T corridor; already a library room source. |
| `video-b9161c467ed2d30a` | Bill Viola, *The Sleep of Reason* | 1280×720, 182.0 s | 11 | 0.84 | 0.90 | 16 | Reject: static shots and slow zooms; no continuous travel. |
| `video-c9115d943f6c3fe4` | Backrooms found footage #55 | 1280×720, 581.4 s | 7 | 1.14 | 0.74 | 16 | Reject: surreal edit of grass hills, staircases and holes; no walk-through. |
| **`video-ccf9722164a0bdc8`** | **GoPro FPV abandoned factory** | **1280×720, 243.1 s** | **9** | **1.63** | **0.64** | **4** | **Select: the only remaining source with continuous camera travel through a real open-world interior.** |
| `video-d857abe7a94da9d1` | Max Cooper, *Repetition* | 1280×720, 356.6 s | 9 | 1.85 | 0.55 | 39 | Reject: edit collage; too few stable matches. |
| `video-ef0ec21cd4ae7b26` | `room_large` | 1920×1080, 4.0 s | 1 | 2.52 | 0.59 | 0 | Reject: synthetic 4 s room; already a library room source. |
| `video-f657e9bc27813df8` | `dead_end` | 1920×1080, 4.0 s | 1 | 1.88 | 0.62 | 0 | Reject: synthetic 4 s dead end; already a library room source. |

The four picture sets (`picture-set-3f7997fe558284d3`,
`-56ec8976ecfc3a22`, `-a4effead88352b11`, `-d160eaa3cc847d5c`) are independent
photographs with **no recorded camera pose** (0 of 13, 0 of 19, 0 of 9, 0 of
the single-image set). They cannot supply travel or parallax and were rejected
without a pose run.

### The chosen segment, and a departure from the #376 rule

The GoPro film is a 243 s FPV tour: a logo, a dark opening, several halls, a
vegetated side corridor, a long hall, and a cut about 221 s before an ending
section. Scene cuts above the 0.25 score gate are at 71.07, 221.33, 229.07 and
232.47 s. The 2 fps sliding-window probe's **highest-residual** windows
(229–235 s, 226.5–232.5 s, 65.5–71.5 s; median residual 28–30 px) are whip-pans
or fast fly-bys next to those cuts, not traversable halls — the contact sheets
show a wall filling the frame. The #376 rule ("pick the highest residual") would
therefore pick a whip-pan here.

The selected segment is instead a **straight forward drone dolly up a factory
hall, 101.5–107.3 s (frames 3045–3219)**, chosen from the contact sheets and the
cut-free 2 fps profile:

| Quantity | Value |
|---|---:|
| 0.5 s-pair median H residual | 1.16 px |
| 0.5 s-pair median H residual p75 | 2.21 px |
| Median H inlier fraction | 0.733 |
| Median matches | 441 |
| Cuts above the 0.25 gate inside the segment | none |

Frames 101–108 show both walls, the floor and the truss roof, with the camera
moving forward and only slowly banking. Frames after about 108.8 s turn right
towards a graffiti wall; that turn is where VGGT's path diverges (section 2).

## 2. Step 1 — VGGT measurement

Two disjoint 20-frame samplings were extracted with the #355 20-of-96 recipe
(15 train, 2 near, 3 far, chronological order), using the frame plans in
[`sampling/A_extraction_manifest.json`](sampling/A_extraction_manifest.json)
and [`sampling/B_extraction_manifest.json`](sampling/B_extraction_manifest.json):

| Sample | Source frames | Frame-set SHA-256 |
|---|---|---|
| A | 3045, 3054, 3063, 3072, 3082, 3091, 3100, 3109, 3118, 3127, 3137, 3146, 3155, 3164, 3173, 3182, 3192, 3201, 3210, 3219 | `309ce8532e71e7e1…` |
| B | 3051, 3060, 3068, 3077, 3085, 3094, 3102, 3111, 3119, 3128, 3136, 3145, 3153, 3162, 3170, 3179, 3187, 3196, 3204, 3213 | `6abb33a7ca89242c…` |

The two plans share no source frame; their agreement tests sampling phase,
not a second video.

The #346 guard was read immediately before the exports
([`sampling/precheck_at_run.json`](sampling/precheck_at_run.json)): 34.03 GiB
`mem_available`, 42.41 GiB total available including reclaimable ARC, and
10.3 GiB free VRAM, against 32 GiB / 8 GiB. The two exports then ran one at a
time with `--depth-chunk 4` (b fell back to `--depth-chunk 2` after one
transient OOM caused by an unrelated process holding 1.8 GiB), bf16, 300 000
points and `--save-dense`. Receipts:
[`sampling/A_vram.json`](sampling/A_vram.json),
[`sampling/B_vram.json`](sampling/B_vram.json).

| Sample | Frames posed | Reprojection median / p95 (px) | Peak export VRAM (MiB) |
|---|---:|---:|---:|
| A | 20/20 | 0.351 / 2.323 | 11 262 |
| B | 20/20 | 0.317 / 1.697 | 10 387 |

Measurement is the #376 CPU analysis (`measure_open_world_vggt.py`), unchanged.

### 2.1 Agreement and scale

| Quantity | Sample A | Sample B | Agreement |
|---|---:|---:|---:|
| Median floor-ray drop (VGGT units) | 0.0535 | 0.0553 | 3.4 % |
| Scale (m per unit, declared) | 29.93 | 28.92 | 3.4 % |
| Waist width median (m) | 9.34 | 9.45 | 0.27 % median ratio, correlation 0.894 |
| Waist width range (m) | 6.13–10.91 | 5.11–10.80 | — |
| Upper width median (m) | 10.26 | 10.15 | — |
| Floor band median (m) | 4.41 | 4.75 | — |
| Path horizontal length (m) | 25.13 | 22.85 | 10 % |
| Sinuosity | 1.010 | 1.008 | — |
| Net turn (deg) | −0.9 | +10.4 | — |

The width and scale agree well between samplings. The **scale anchor is not
appropriate for this camera**: `scale = 1.6 m / median bottom-centre floor
drop` assumes an eye height, but this is a drone whose altitude is unknown. The
per-frame drop spans 0.036–0.057 units (p10–p90, about ±20 % around the median)
and the true drone altitude could plausibly be 1.0–2.5 m. The honest metric band
is therefore **at least ±35 %**, much wider than the canyon's ±13 %. Every
metric number in this report inherits that band; the source is 720p with motion
blur and unknown rolling-shutter correction.

The ceiling probe finds **no horizontal plane** (inlier fraction 0.026) on a
roof of trusses and skylights, and the wall-height probe reports 16.8 m because
it reaches roof and exterior structure through the open bays. Neither is usable
as geometry.

### 2.2 The discarded run, recorded

The first attempt used frames 3045–3405 (12 s) and looked better on paper, but
VGGT's camera path diverged where the drone turns right: consecutive centre
steps grew from about 2 m to 7–15 m and the footprint area collapsed. The
measurements from that run are not used; the path steps and scale are recorded
in [`measurement/discarded_exit_run.json`](measurement/discarded_exit_run.json).
This is the same failure mode #376 recorded at an edit cut, here caused by a
turn and a dark exit rather than a cut.

## 3. Step 2 — the generic, spec-driven generator

### 3.1 What is generic

`general_loft_mesh.gd` (candidate) reads only the spec:

* a **profile template**: an ordered list of wall-height ratios, floor
  interior width fractions, a ceiling interior fraction, a closed/open ring
  flag and per-segment surface labels;
* **per-station** parameters: XZ position, heading, waist half-width and
  ceiling height;
* **sweep parameters**: samples per station interval, end overlap, caps, UV
  tile sizes, displacement constants.

The builder interpolates stations with Catmull-Rom, builds the ring from the
template at every sample, stitches the closed ring into quads (choosing the
better diagonal), writes continuous arc-length/section-distance UVs, applies
the bounded displacement to wall points only, adds end fans, and emits the same
faces as the collision mesh. The canyon candidate's `loft_mesh.gd` had the slot
profile, open rim and fixed 15/25-vertex rings hard-coded; nothing in this
builder names a canyon.

### 3.2 The second-source spec

`generate_general_loft_spec.py` derives the spec from the measurement. For a
closed interior it applies the `closed_hall` rule: vertical walls at the
measured **waist** half-width, a declared flat ceiling, and floor/ceiling
interior points. The station positions are the **measured camera centres** (not
an authored centreline), because this measured path is walkable (sinuosity
1.010, net turn −0.9°) unlike the canyon's 3.1 m / 1.282 segment.

| Parameter | Value |
|---|---:|
| Stations | 20 measured camera centres |
| Path length / sinuosity | 25.09 m / 1.010 |
| Waist width median (min–max) | 9.338 m (6.130–10.912 m) |
| Declared ceiling | 4.5 m, flat, closed |
| Ring | 20 vertices, closed (8 wall anchors per side, 4 floor segments, 2 ceiling segments) |
| Rings | 60 (3 samples per station interval + 2 end rings) |
| Corridor / cap triangles | 2 360 / 40 |
| **Total triangles** | **2 400 (80.0 % of the 3 000 PSX budget)** |
| Mesh bounds | 22.85 × 4.50 × 25.20 m |
| UV | u = arc/total arc; wall v = height/4.5; floor/ceiling v = lateral/12 |
| Displacement | seed 383, 0.90 m layers, raw bound 0.102 m, applied ≤9.3 cm, 672 points moved |
| Collision | the same 2 400 faces, one double-sided `ConcavePolygonShape3D` |

Measured mesh receipt: 2 400 triangles, 5 surfaces (floor, lower, upper,
ceiling, cap), maximum cross-section crease 92.66° (the intentional floor→wall
right angle plus the displaced wall segment), maximum longitudinal crease 5.35°,
wall→ceiling 90.00°, 672 displaced wall points, max outward/inward offset
0.0931 m, RMS 0.0513 m, lowest displaced height 0.675 m. The strata field's
vertical gradient is 5.34× its horizontal gradient, so the relief is
measurably horizontal, not diagonal smearing.

### 3.3 Swatches

The three swatch sheets are derived from the source's own produced Hunyuan
panorama (`hunyuan/attempt-005/panorama/panorama.png`, 512×256), not from the
canyon or from a new model run: a floor crop, a wall-bay crop and a roof-truss
crop, each lifted with a fixed sRGB black-point curve, then repeated as
deterministic mirror/vertical-shift variants with a smoothstep cross-fade. The
manifest is `textures/swatch_atlas_manifest.json`. No Hunyuan run was needed;
the existing attempt-005 asset was reused. The panorama is an equirectangular
photo of a similar hall, so its roof crop repeats visibly when tiled at this
scale; that is a swatch limitation, not a geometry claim.

## 4. Step 3 — captures and comparison

Nine poses (five named views plus four walk steps) at the pinned 1.10 m eye,
`fov=75`, the project PSX compositor and the same harness for three scenes.
Each scene uses its own spec pose list because the footprints differ; the
harness, eye height, camera and pose-list format are identical.

| Scene | Output | Manifest |
|---|---|---|
| `industrial-hall-loft-v1` | `rooms/industrial-hall-loft-v1/captures/` (tracked) | `captures/capture_manifest.json` |
| `industrial-hall-panorama-v1` (existing) | `evidence/.../captures/existing/` (local) | `captures/existing/capture_manifest.json` |
| `slot-canyon-displace-v1` (method reference) | `evidence/.../captures/canyon/` (local) | `captures/canyon/capture_manifest.json` |

Render receipt: [`provenance/render_captures.json`](provenance/render_captures.json).
The shared capture guard **refused** the render because an unrelated
`qemu-system-x86_64` PSOC VM is named in its active-job probe
([`sampling/precheck_later_reprobe.json`](sampling/precheck_later_reprobe.json)
is a later re-probe taken during the test suite). `nvidia-smi` showed no compute
process before each run; the task direction explicitly permits direct render
captures on the GPU at `DISPLAY=:1`, so the three short renders were run
directly and the refusal is recorded rather than hidden. All three returned 0;
the loft run took 3.1 s.

### 4.1 Structural comparison

Because the three scenes do not share a coordinate frame, **no cross-scene
pixel difference is claimed**. The comparison record
([`provenance/comparison.json`](provenance/comparison.json)) compares measured
constraints and method metrics.

| Aspect | Existing room | Hall loft |
|---|---|---|
| Geometry origin | one still (`frame_1097`) + authored 16×13 m footprint | 20-frame VGGT measurement + measured camera path |
| Width / depth | 16.0 × 13.0 m | 9.34 m median waist, 25.1 m long |
| Height | 5.0 m | 4.5 m declared |
| Ceiling | authored flat roof grid | closed flat ceiling |
| Posts | six authored support posts | none |
| Triangles | box/beam assembly | 2 400 one mesh |
| Collision | separate boxes | same mesh |

| Method metric | Canyon loft (#380) | Hall loft (#383) |
|---|---:|---:|
| Profile | open-top slot | closed hall |
| Stations | #376 measured, carried by #377 | measured camera centres |
| Path | authored U-turn, sinuosity 1.282 | measured, sinuosity 1.010 |
| Path length | 20.18 m | 25.09 m |
| Waist median | 3.50 m | 9.34 m |
| Ring vertices / rings | 25 / 60 | 20 / 60 |
| Triangles | 2 882 | 2 400 |
| Max dihedral | 90.00° | 92.66° |
| Max longitudinal | 17.54° | 5.35° |
| Displacement bound | 0.147 m | 0.102 m |
| UV mode | arc-length + section | arc-length + section |

The transferable parts are exactly the sweep, the arc-length UV run, the
displacement field and same-mesh collision. The parts that changed are the
profile template (closed vs open) and the path rule (measured vs authored).

## 5. The candid generalisation verdict

**What transferred with no code change:** the ring sweep, Catmull-Rom station
interpolation, quad diagonal choice, arc-length UV layout, nearest-filtered
swatch sheets, the horizontal-layer displacement field (constants re-seeded),
the bounded-offset width protection, the same-mesh collider, the end fans, the
3 000-triangle budget and the capture harness.

**What had to be hand-adjusted for this source** (the exact list is also in
`geometry_spec.json → generation.hand_adjustments`):

1. **Segment end moved from 113.5 s to 107.3 s.** VGGT's path diverged at the
   drone's right turn after ~108.8 s; the discarded run is recorded.
2. **Walls are vertical at the waist width.** The measured upper band is
   6.7–14.2 m wide against a 9.3–9.5 m waist. A real hall wall does not widen
   with height, so the upper band is a reference, not geometry.
3. **The floor uses the waist width.** The measured 0–0.5 m floor band is
   4.4–4.8 m wide (as low as 0.05 m on an early frame) because debris, water and
   blur occlude the floor; using it would make the floor narrower than the
   walls.
4. **The ceiling height is declared at 4.5 m.** The VGGT horizontal-plane probe
   finds no ceiling on a roof of trusses and skylights.
5. **The scale keeps the canyon's 1.6 m eye-height anchor**, although the
   camera is a drone. The spec records the anchor; the report widens the honest
   uncertainty to at least ±35 % instead of pretending to a metric survey.
6. **The step-0 selection overrode the residual ranking.** The highest-residual
   windows were whip-pans at cuts; the chosen window was selected from the
   cut-free contact sheets, then confirmed by the stable VGGT path.

That is the real generalisation result: the **geometry method** is reusable,
the **measurement recipe** is not yet automatic. A generic generator would need
a per-source "which bands are physical" decision and a "where does the path
stop" decision — both currently made by a person reading frames and path
metrics.

## 6. Reproduce and walk

```bash
cd /mnt/sharedOs/backrooms-workspace

# Operator walk (GPU / DISPLAY=:1 if needed)
godot4 --path godot_walk res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1/room.tscn
godot4 --path godot_walk res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-panorama-v1/room.tscn
godot4 --path godot_walk res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-displace-v1/room.tscn

# Step 0 (writes runtime frames + contact sheets)
/home/goya/anaconda3/envs/marker/bin/python -I \
  godot_walk/evidence/2026-12-09-measured-loft-generalize/scripts/probe_sources.py \
  --out-root /mnt/sharedOs/backrooms-track-a-runtime/measured-loft-generalize/step0/frames2 \
  --out godot_walk/evidence/2026-12-09-measured-loft-generalize/step0_candidates.json
/home/goya/anaconda3/envs/marker/bin/python -I \
  godot_walk/evidence/2026-12-09-measured-loft-generalize/scripts/probe_segments.py \
  --video "$(pwd)/data/videos/GoPro Awards_ Haunting FPV Drone Flight Through Abandoned Building.mp4" \
  --out-root /mnt/sharedOs/backrooms-track-a-runtime/measured-loft-generalize/segments \
  --out godot_walk/evidence/2026-12-09-measured-loft-generalize/step0_segments.json

# Step 1 sampling and VGGT (one process at a time, guard first)
/home/goya/anaconda3/envs/marker/bin/python -I \
  godot_walk/evidence/2026-12-09-measured-loft-generalize/scripts/prepare_generalize_samples.py \
  --out-root /mnt/sharedOs/backrooms-track-a-runtime/measured-loft-generalize/samples
/home/goya/anaconda3/envs/marker/bin/python -I godot_walk/scripts/run_vggt_gsplat_pilot.py precheck
for L in A B; do
  D=/mnt/sharedOs/backrooms-track-a-runtime/measured-loft-generalize/samples/$L
  /home/goya/anaconda3/envs/marker/bin/python -I \
    godot_walk/scripts/run_vggt_gsplat_pilot.py measure \
    --label generalize-$L --output $D/vram.json -- \
    /home/goya/anaconda3/envs/marker/bin/python -I \
    godot_walk/scripts/run_vggt_gsplat_pilot.py export \
    --vggt-root build/vggt --model-path $HOME/.cache/torch/hub/checkpoints/model.pt \
    --images-dir $D/chrono --output-dir $D/export \
    --device cuda --dtype bf16 --depth-chunk 4 \
    --max-points 300000 --save-dense
  # B was re-run once with --depth-chunk 2 after a transient OOM caused by an
  # unrelated GPU process; the receipt in sampling/B_vram.json is that run.
done

# Measurement and agreement
for L in A B; do
  /home/goya/anaconda3/envs/marker/bin/python -I godot_walk/scripts/measure_open_world_vggt.py analyse \
    --export-dir /mnt/sharedOs/backrooms-track-a-runtime/measured-loft-generalize/samples/$L/export \
    --out godot_walk/evidence/2026-12-09-measured-loft-generalize/measurement/$L.json \
    --label $L --stride 2
done
/home/goya/anaconda3/envs/marker/bin/python -I godot_walk/scripts/measure_open_world_vggt.py agreement \
  --a godot_walk/evidence/2026-12-09-measured-loft-generalize/measurement/A.json \
  --b godot_walk/evidence/2026-12-09-measured-loft-generalize/measurement/B.json \
  --out godot_walk/evidence/2026-12-09-measured-loft-generalize/measurement/agreement.json

# Step 2 swatches and spec
/home/goya/anaconda3/envs/marker/bin/python -I \
  godot_walk/evidence/2026-12-09-measured-loft-generalize/scripts/build_swatch_sheets.py
/home/goya/anaconda3/envs/marker/bin/python -I \
  godot_walk/evidence/2026-12-09-measured-loft-generalize/scripts/generate_general_loft_spec.py
/home/goya/anaconda3/envs/marker/bin/python -I \
  godot_walk/evidence/2026-12-09-measured-loft-generalize/scripts/generate_general_loft_spec.py --check

# Room test and mesh receipt
godot4 --headless --path godot_walk --script \
  res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1/test_room.gd
godot4 --headless --path godot_walk --script \
  res://evidence/2026-12-09-measured-loft-generalize/fixture/dump_mesh.gd -- \
  --out=res://evidence/2026-12-09-measured-loft-generalize/provenance/mesh_metrics.json

# Step 3 matched captures (the shared guard blocks on the qemu VM; the
# operator direction permits direct renders at DISPLAY=:1)
DISPLAY=:1 /home/goya/anaconda3/envs/marker/bin/python -I \
  godot_walk/evidence/2026-12-09-measured-loft-generalize/scripts/render_scenes.py \
  --hall-out res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1/captures \
  --existing-out res://evidence/2026-12-09-measured-loft-generalize/captures/existing \
  --canyon-out res://evidence/2026-12-09-measured-loft-generalize/captures/canyon \
  --report godot_walk/evidence/2026-12-09-measured-loft-generalize/provenance/render_captures.json \
  --allow-unguarded
/home/goya/anaconda3/envs/marker/bin/python -I \
  godot_walk/evidence/2026-12-09-measured-loft-generalize/scripts/capture_comparison.py

# Hashes, verifier and tests
/home/goya/anaconda3/envs/marker/bin/python -I \
  godot_walk/evidence/2026-12-09-measured-loft-generalize/scripts/generate_pinned_hashes.py
/home/goya/anaconda3/envs/marker/bin/python -I \
  godot_walk/evidence/2026-12-09-measured-loft-generalize/scripts/verify_candidate.py --require-captures
python3 -m pytest -q godot_walk/evidence/2026-12-09-measured-loft-generalize/scripts
```

Runtime artifacts (frames, dense exports, probe frames, discarded-run export,
render PNG copies) stay under
`/mnt/sharedOs/backrooms-track-a-runtime/measured-loft-generalize/`. Only the
small measurement records, sampling manifests, guard receipts, export metadata,
receipts and the tracked room captures are in git.

## 7. Pinned identities

The full ledger is [`provenance/pinned_hashes.json`](provenance/pinned_hashes.json)
(20 candidate, 37 evidence and 5 frozen files). Key SHA-256 prefixes:

| Artifact | SHA-256 |
|---|---|
| candidate `geometry_spec.json` | `c668e60f2bac1f4b…` |
| candidate `general_loft_mesh.gd` | `8121600adbb5a130…` |
| candidate `room.gd` | `f7d46a1a1f64d216…` |
| candidate `test_room.gd` | `5b9eedd1844cf87e…` |
| candidate `captures/capture_manifest.json` | `ebf6c6e3019ac887…` |
| `provenance/mesh_metrics.json` | `4a29d79ed9060e9f…` |
| `measurement/A.json` | `3f98cb6a7cd532a2…` |
| `step0_candidates.json` | `e635b3154a55b20c…` |
| source video | `ccf9722164a0bdc8…` |
| frozen `catalog.json` | `fffa4e49157e0364…` |
| frozen `scripts/player.gd` | `67746b987e8db645…` |
| frozen `project.godot` | `a84e5567df657859…` |
| frozen `scenes/player.tscn` | `2fc7064e58713029…` |
| frozen `MATERIAL_LANGUAGE.md` | `0e479479da8069ec…` |

## 8. What the captures show (observations only)

- The spawn view is a long, straight, brightly lit hall: continuous white wall
  bays with a dark base, a flat truss ceiling and a concrete floor. It is
  immediately unlike the canyon's narrowing slot and unlike the existing room's
  16×13 box with posts.
- The measured width ramp is visible: the opening bay is visibly narrower than
  the middle of the hall, matching the 6.1→10.9 m measured waist profile.
- The ceiling swatch repeats at the tiling scale, and the perspective of the
  equirectangular roof crop produces a visible bullseye pattern near the
  camera. That is a swatch/source limitation, not a geometry seam.
- The far cap in the spawn view reads as a debris-coloured wall. It closes the
  tube; there is no sky and no open end.
- The existing room's captures show a wider, lower, post-filled space; the
  canyon captures show the narrow slot with its overhang and sky strip.

## 9. What was not run

- No new Hunyuan run: the existing attempt-005 panorama was reused.
- No bulk ingestion and no work on #342–#344.
- No splat training, no COLMAP, no mesh from the VGGT point cloud.
- No VGGT run on the other rejected sources or on the whole GoPro film.
- No edit to the existing room, the canyon rooms, the catalog,
  `scripts/player.gd`, `godot_walk/project.godot` or `MATERIAL_LANGUAGE.md`.
- No acceptance, registration, catalog admission, `layout_eligible` change,
  push or close.

## 10. Limits

- One 5.8 s segment of one 243 s film; it is not the whole source and not the
  whole building.
- 720p source, motion blur, unknown lens and unknown rolling-shutter
  correction; FPV drones also bank and yaw, which is why the measured view
  direction was not used as the ring heading.
- Declared 1.6 m eye-height scale on a drone; honest metric uncertainty at
  least ±35 %, and the path length and width inherit it.
- The visible roof is trusses and skylights, so the flat 4.5 m ceiling is an
  authored stand-in, not a measured plane.
- The measured upper and floor width bands are not physical for a hall and are
  kept only as references.
- The swatch source is a 512×256 panorama; the roof crop tiles visibly.
- The shared capture guard refused the renders; the direct-run receipt is
  recorded, not a clean guard receipt.
- Agents cannot judge appearance. These are observations, not approval.

## 11. Checks

Run on 2026-12-09.

| Check | Command | Result |
|---|---|---|
| Room test | `godot4 --headless --path godot_walk --script res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1/test_room.gd` | `INDUSTRIAL_HALL_LOFT_TESTS_PASSED`, exit 0 |
| Mesh receipt | `godot4 --headless --path godot_walk --script res://evidence/2026-12-09-measured-loft-generalize/fixture/dump_mesh.gd -- --out=res://evidence/2026-12-09-measured-loft-generalize/provenance/mesh_metrics.json` | 2 400 triangles, 5 surfaces, 60 rings, exit 0 |
| Spec determinism | `python3 …/scripts/generate_general_loft_spec.py --check` | `MATCH c668e60f…`, exit 0 |
| Swatch determinism | `python3 …/scripts/build_swatch_sheets.py --check` | `MATCH b08f72ef…`, exit 0 |
| Hash ledger | `python3 …/scripts/generate_pinned_hashes.py --check` | `MATCH`, exit 0 |
| Candidate verifier | `python3 …/scripts/verify_candidate.py --require-captures` | `PASS issue-383 …`, exit 0 |
| Evidence unit tests | `python3 -m pytest -q godot_walk/evidence/2026-12-09-measured-loft-generalize/scripts` | 20 passed |
| Godot scripts suite | `python3 -m pytest -q godot_walk/scripts` | **2 071 passed, 5 skipped, 96 subtests** (475.6 s) |
| Splat pipeline suite | `/home/goya/anaconda3/envs/nerfstudio/bin/python -m pytest -q scripts/splat_pipeline/tests` | **937 passed** (150 s) |
| Version table | `python3 godot_walk/scripts/version_table.py check` | 44 entries checked, no failures |
| Module chain versions | `python3 godot_walk/scripts/module_chain_versions.py check` | `valid: true`, no errors |
| Library upgrade postcheck | `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0, no failures |
| Ruff | `ruff check` / `ruff format --check` on the new scripts | clean |

The room test asserts: 20 measured stations; closed-hall profile with a 4.5 m
ceiling; 20-vertex ring and 60 rings; exactly 2 400 triangles; one `ArrayMesh`
with five swatched, UV-mapped surfaces; two deterministic builds hash
identically; the strata probes match the Python field to 1e-6; the displacement
is bounded and horizontal; floor and ceiling points do not move; collision is
the same double-sided concave mesh; a capsule is clear at every interior ring
and every station; waist rays hit at the measured width inside the band; ceiling
and floor rays hit at every sampled station; the negative control empties and
recovers the collider; the player settles, teleports to all stations, walks
forward and resets with `R`.


No frozen file was modified: `catalog.json`, the existing source room,
`scripts/player.gd`, `godot_walk/project.godot`, `scenes/player.tscn` and
`MATERIAL_LANGUAGE.md` are byte-unchanged. No catalog entry and no
`layout_eligible` change was made. The candidate directory contains no
`adaptation_candidate.json`, `operator_review.json`,
`catalog_admission_decision.json` or accepted adaptation.
