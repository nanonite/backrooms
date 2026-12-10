# Issue 388 — Accurate cave and slot-canyon mapping beyond single-video VGGT

Date: 2026-12-10. **Research only, non-commercial.** No dataset archive, point
cloud or model weight was downloaded; no model was run; no scene was rendered;
no room, catalog entry, `layout_eligible` flag or frozen file was touched.
Every external claim below carries a `[S#]` reference resolved in the
source-check log, which records URL, HTTP status, body hash and the check date
(2026-12-10 UTC). Where the evidence is thin or the check was blocked, the note
says so instead of filling the gap.

## Verdict

1. **Best fit for the existing generator is the cave-survey route (e), not a
   new sensor.** The #378–#385 loft consumes one cross-section per station:
   `waist_half_width_m`, `ceiling_height_m`, `position`/`path_position_m` and a
   heading. A cave survey with LRUD or splay dimensions supplies exactly those
   numbers (width/2 and height per node), so it needs almost no geometry
   conversion. It is also the thinnest data route: in the open ERC-Karst
   catalogue only 66 of 402 network subsets carry cross-section dimensions on
   more than half their stations, and the median subset carries none at all
   `[S13] [S15]`.
2. **LiDAR (a) is the strongest evidence of real geometry, but every usable
   scan needs a point-cloud → station bridge that does not exist in this
   repository.** The scans themselves are affordable: a CC0 lava-tube crop is
   7.6 MB, a CC BY tunnel dataset is 645 MB, and a five-centimetre karst conduit
   is 12–314 MB per passage `[S8] [S11] [S12]`.
3. **360 SfM (b/c) is now a real pipeline, not a research idea.** COLMAP's
   panorama module reconstructs 360 images either on the native
   `EQUIRECTANGULAR` camera model or through a virtual perspective rig `[S1]
   [S2] [S3]`, and OpenSfM has a spherical/equirectangular model `[S4] [S6]`.
   But it is a *capture replacement*: the reconstruction is still only defined
   up to similarity, so metric scale still needs an anchor, and VGGT has no
   equirectangular camera model to ingest the panoramas directly `[S48]`.
4. **Metric monocular depth (d) is cheap to test and unproven in caves.** The
   small variants are 99 MB (Depth Anything V2 metric small, Small-family
   Apache-2.0), 137 MB (UniDepth ViT-S, CC BY-NC) and 76–151 MB (Metric3D
   ViT-S, BSD-2-Clause repo);
   Depth Pro is 1.90 GB under the Apple Sample Code License and its successor's
   weights are research-only `[S31] [S32] [S33] [S34] [S36] [S38] [S39] [S42]
   [S44]–[S47]`. None has a cave benchmark, and the one local attempt (#384,
   MoGe) inverted the measured vertical profile.
5. **Recommended smallest experiment:** the CC0-1.0 Valentine Cave 10 cm tube
   cloud (7,564,452 B), sliced into 20 stations on a CPU, written into the
   existing spec format and compared with the #376 width/height bands. No GPU,
   no model weights, no room edit. Authorization is requested in section 9.
6. **No-go** for: claiming any of these analogue datasets is the Antelope
   source; treating a single panorama's monocular depth as a measurement;
   assuming OpenTopography or heritage archives hold cave interiors; and
   feeding any of this into collision or the frozen room contract without a
   reviewed bridge and a new operator decision.

| Route | Input | What it yields | Licence reality | GPU | Feeds the loft? |
|---|---|---|---|---|---|
| (a) LiDAR | scans, blasted point clouds | metric cloud / mesh | CC0 (Valentine), CC BY (KarstConduit, Zenodo), OGL (BGS), research-only (NASA pits) | none | needs a new point-cloud → station bridge |
| (b) multi-panorama SfM | 360 images along a path | poses + sparse/dense cloud, similarity scale | per capture; COLMAP/OpenSfM BSD | GPU for matching | needs the same bridge plus a scale anchor |
| (c) 360 video | stitched 2:1 frames | same as (b) | per capture | GPU | same as (b) |
| (d) metric depth | perspective frames | per-frame metric depth | model-specific, NC or research-only | small | scale/profile prior only |
| (e) cave survey | centreline + LRUD/csdim | per-station width and height | CC-BY-NC-SA per dataset | none | **direct**: it is the spec's native input |

## 1. What the #378–#385 generator actually takes

This is the contract every route has to satisfy. It is local, verified against
the committed specs and scripts, not inferred from the task text.

`general_loft_mesh.gd` reads stations from `geometry_spec.json` and uses exactly
these per-station keys (`godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1/general_loft_mesh.gd:136-140`):

| Spec field | Meaning | Units |
|---|---|---|
| `stations[].position` or `path_position_m` | station centre in XZ | m |
| `stations[].waist_half_width_m` | floor/wall half-width | m |
| `stations[].ceiling_height_m` | ring height | m |
| `profile` | template: wall-height ratios, floor/ceiling interior fractions, surface labels | — |
| `loft.samples_per_station_interval` | Catmull-Rom samples between stations | int |
| `loft.ring_vertex_count` | vertices per ring | int |

The ring template is built by `_ring_profile()`: left wall at
`x = -width` for each height ratio, floor interior points at `y = 0`, right
wall at `x = +width`, then a **ceiling point**. The function always appends a
ceiling vertex and there is no branch on `profile.closed_top`
(`general_loft_mesh.gd:185-210`). The open-top slot therefore has its own
hard-coded builder, `slot-canyon-loft-v2/loft_mesh.gd`, with a 25-vertex
subdivided ring, a rim vertex at each end and no ceiling
(`slot-canyon-loft-v2/geometry_spec.json`, `loft.ring_index`; the #378 report
records the 15-point base ring).

The canyon station records (the most detailed measured example) carry
`floor_width_m`, `waist_width_m`, `upper_width_m`, `visible_wall_height_m` and
`authored_wall_height_m` — that is, two width bands and a height. That is
exactly the shape of LRUD + a second cross-section pass, which is why route (e)
maps so directly.

Practical limits that any new input must respect:

- **About 20 stations per room, 20–25 ring vertices, 2,400–2,900 triangles** at
  the 3,000-triangle PSX budget (#383; #385 uses 2,882).
- **3–4 samples per station interval.** #378 tried 6 and 8 and rejected them
  because the floor strip folds at the inside of the 3.5 m U-turn. A survey
  with tight bends cannot use denser sampling without a new sweep rule.
- **The generic builder closes the ring.** A cave with no ceiling (a slot open
  to the sky) must use the canyon builder or a new open-ring mode; a tunnel or
  closed conduit can use the generic builder.
- **Station spacing is not fixed by the builder**, so a room does not need
  0.3–0.5 m spacing; that spacing in the shipped specs is a property of those
  measurements. A 20-station room spanning tens of metres is geometrically
  possible, at the cost of smoothing tight bends.

## 2. Route (a) — LiDAR and depth-sensor scans

| Source | What it is | Format | Size | Licence | Fit |
|---|---|---|---|---:|---|
| NASA TubeX **Valentine Cave** `[S11]` | lava-tube interior, tripod Riegl VZ-400, 10 cm and 1 cm products | COPC LAZ | 7.56 MB (10 cm); 631 MB (1 cm); 3.41 GB (native tube) | **CC0-1.0** (declared in the item's `rights`) | best smallest experiment: real interior, tiny, no licence friction |
| **KarstConduitCatalogue** `[S7] [S8] [S9]` | 16 karst conduits, terrestrial + mobile laser scanning | LAS 1.4 point clouds (2 mm and 5 cm), binary PLY meshes, centrelines, floor/ceiling rasters | 5 cm: 12–314 MB per passage; 2 mm: 0.87–65 GB | article and supplement **CC BY 4.0**; dataset-level licence tab is client-rendered and was not readable (see limits) | best natural analogue; already provides the centreline the bridge needs |
| **NASA Planetary Pits and Caves** `[S10]` | FARO scans of pits, collapses and Indian Tunnel | `.f32` point clouds | Indian Tunnel model 2.07 GB; surfaces 1.1 GB; HDR wall 175 MB | research/academic only; commercial or redistribution needs written consent | good tunnel geometry, restrictive licence |
| **Zenodo mine tunnel** `[S12]` | LiDAR point cloud + polygon mesh of an underground mine tunnel segment | PLY + STL in one zip | 645,482,816 B | **CC BY 4.0** | closed tunnel with a ready mesh |
| **Sketchfab** Galerie Lafarques `[S23] [S24]` | cave point cloud, FARO, 6.44 M vertices | point cloud | size not exposed by the API | **CC Attribution** | cave, no centreline |
| Sketchfab Pig Hole Cave `[S25] [S26]` | merged Kaarta laser scans, 3.11 M vertices | point cloud | size not exposed | **CC Attribution** | cave, no centreline |
| BGS Nottingham caves `[S22]` | terrestrial laser scans of caves, `.E57` | E57 | not stated in metadata | **Open Government Licence** | UK cave archive; access request likely |
| CyArk Open Access `[S28]` | heritage LiDAR/photogrammetry | various | per dataset | Creative Commons types, described for non-commercial reuse | caves not verified; see limits |

What this route gives and does not give:

- It gives **real metric geometry**: the point spacing is stated (10 cm, 5 cm,
  2 mm), and the Valentine item declares the scanner was set up 1–2.5 m high
  inside the tube `[S11]`. That is a better metric prior than VGGT's declared
  1.6 m eye height with ±13 % `#376`.
- It does **not** give stations. A bridge must pick a path, slice the cloud at
  each station and reduce the slice to a width/height pair. `KarstConduit`
  ships centrelines, which removes the hardest part `[S7]`; Valentine and the
  Sketchfab scans do not.
- Repeated scenery is not the point here: these are **analogues**, not the
  Antelope source. A cave room built from them would be a method demonstration,
  not a reconstruction of the operator's video.

Negative checks worth recording:

- **OpenTopography is a topography archive** ("High-Resolution Topography Data
  and Tools") `[S29]`; no cave-interior point cloud was found there. Its
  lava-tube entries are surface surveys, not interior scans.
- **Smithsonian 3D** surfaced a Liang Bua cave scan in search results, but the
  object page and the 3D API returned HTTP 403 / "site temporarily
  unavailable" on 2026-12-10 `[S49]`, so download availability and licence
  could not be verified. Smithsonian 3D is not uniform: some objects are CC0
  and others are non-commercial/educational only, so a per-object check is
  mandatory.
- **CyArk's Open Heritage 3D** host did not resolve (`000`) at check time
  `[S50]`; the CyArk open-access description is usable as a pointer, not as a
  licence confirmation.
- **Not every Sketchfab cave scan is downloadable.** A 3.8 M-vertex cave scan
  found in the same search has `isDownloadable = false` `[S27]`. Download
  flags must be checked per model, not per search result.

## 3. Route (b) — multi-panorama triangulation and 360 SfM

COLMAP now ships a 360 pipeline in `pycolmap.panorama` `[S2]`, present on
`main` at commit `c2e4c0ad` (2026-12-08) `[S3]`:

- `reconstruct(input_image_path, output_path, options)` takes a directory of
  360 images.
- `PanoRenderOptions.render_type` selects `SPHERICAL` (native
  `EQUIRECTANGULAR` model, "without rendering perspective images") or
  `PERSPECTIVE_OVERLAPPING` (a rig of virtual perspective cameras).
- The spherical helpers require a 2:1 panorama (`spherical_img_from_cam`
  raises otherwise).
- `EQUIRECTANGULAR` is a first-class omnidirectional camera model in
  `camera.h` (`IsSpherical()`), not a perspective model `[S1]`.
- The module is BSD-3-Clause.

OpenSfM is the second implementation: its camera model list includes
"spherical / equirectangular" `[S4]`, the geometry page gives the lon/lat
projection for that model `[S6]`, and the project is BSD-style `[S5]`.

What this changes for cave mapping:

- A 360 camera walking a slot produces overlapping panoramas with **very wide
  coverage**: at chest height a single frame contains both walls and much of
  the upward extent. Whether it reaches the rim depends on the camera's
  vertical field and the rim height, so "the rim is in frame" is a capture
  requirement, not a property of the format.
- Wide overlaps mean the feature matcher does not depend on a narrow
  forward-facing frustum, which is the usual failure mode in a texture-poor
  corridor.
- It does **not** remove the scale ambiguity. SfM returns a reconstruction
  defined up to a similarity; a metric anchor is still needed. The #376 route
  used a declared 1.6 m eye height; for 360 capture the honest anchors are a
  measured station baseline (two stations taped apart), a surveyed control
  point, or an IMU/RTK rig. Without one, the result is comparative, exactly as
  #376's path and footprint were.
- A 3 m-wide slot gives short baselines relative to corridor length, so
  triangulation is weakest exactly where the geometry is most interesting
  (long straight walls, distant bends). This is a geometry argument, not a
  measured result; it is the main reason not to expect survey-grade output
  from a hand-carried 360 walk.
- #384's MoGe no-go does **not** condemn this route. #384 tested single-view
  monocular depth on a generated panorama; multi-panorama triangulation uses
  parallax between panoramas. The failure mode it shares is the scale anchor,
  not the depth model.

## 4. Route (c) — 360 video and spherical photogrammetry as a capture path

The pipeline would be: 360 camera → stitched 2:1 equirectangular frames →
either native spherical SfM (COLMAP `SPHERICAL`, OpenSfM spherical) or render
to perspective views (COLMAP's own virtual rig, or a cubemap) → sparse/dense
geometry → stations → loft.

- Native spherical SfM is the cheaper route: no resampling, no seam handling,
  and COLMAP keeps the panorama as the camera `[S2]`.
- The perspective-rig route is the compatibility route: it produces ordinary
  pinhole images, which is what VGGT and most GS trainers expect. VGGT's README
  documents image-list input with no equirectangular camera model `[S48]`, and
  #376 fed it perspective frames.
- Panorama-native radiance-field methods exist, but they output a renderable
  scene rather than a measured cross-section. They are relevant as a rendering
  fallback, not as a geometry source for the loft.
- Capture risks are real and unmeasured here: rolling shutter, motion blur in
  low light, exposure changes between frames, and stitching seams near the
  poles (floor/ceiling). None of these was tested on cave footage in this
  repository, and #376's 720p source already showed how much a lens and an
  unknown stabiliser can bias geometry.

## 5. Route (d) — metric monocular depth versus VGGT scale

| Model | Metric claim | Weight size | Licence | 12 GB fit | Cave risk |
|---|---|---|---:|---|---|---|
| Depth Pro (v1) `[S31] [S32] [S42]` | zero-shot metric depth, focal length from the image | 1.90 GB | Apple Sample Code License (not OSI; no patent grant; not research-restricted) | expected to fit at 1536²; **no official VRAM table** | out of distribution: dark, texture-poor, no sky |
| Depth Pro 2 S/B/L/H+ `[S33] [S34]` | metric, temporally consistent video | 97 MB / 386 MB / 1.3 GB / 3.5 GB (+94 MB FOV model) | **research-only** (non-commercial) | S/B comfortably; memory table is in the paper | research-only weights; same OOD risk |
| Metric3D v2 ViT-S `[S35] [S36] [S43] [S44]` | zero-shot metric depth + normals, canonical camera | 151 MB fp32, 75.8 MB fp16 (ONNX); ViT-L 1.65 GB, giant2 5.51 GB | BSD-2-Clause code; no separate model-licence field on the HF repo | trivial | needs intrinsics/canonical-camera handling |
| UniDepth v2 ViT-S `[S37] [S38] [S45]` | self-calibrating universal metric depth | 137 MB | CC BY-NC 4.0 | trivial | OOD; no cave evaluation |
| Depth Anything V2 metric small `[S39] [S40] [S46]` | metric fine-tune of a strong relative model | 99.2 MB | Apache-2.0 for the Small family per the repo README; the metric checkpoint has no separate licence field | trivial | weakest metric accuracy of the set |
| Depth Anything V2 metric large `[S47]` | metric fine-tune, larger backbone | 1.34 GB | CC BY-NC 4.0 | fits | OOD |
| VGGT (local baseline) `[S41] [S48]` | multi-view geometry; scale anchored externally in #376 | — | original checkpoint non-commercial; commercial checkpoint gated | ran in #376 at bf16 | measured ±13 % metric uncertainty in #376 |

How to read this table:

- **"Metric" is a training claim, not a cave guarantee.** Their published
  evaluations are indoor/outdoor benchmarks (arXiv abstracts `[S41]`); none
  reports cave, tunnel or slot-canyon accuracy, and caves violate the usual
  priors (no sky, low texture, strong near-field walls).
- **The local evidence already shows a failure.** #384 ran MoGe on the
  generated canyon panorama and got 4.09 m at the waist (+16.1 % against
  #376's 3.52 m, inside the pre-registered ±25 % band) but **5.43 m in the
  1.5–3.0 m band, ratio 1.33**, where #376 measured a narrowing slot, ratio
  0.40. The generated panorama is a flared canyon, not the measured slot. That
  is a no-go for validating the stations, and it is the right prior for any
  new single-image depth test: magnitude may agree, profile may not.
- **Depth Pro's absolute scale still depends on focal length.** The README
  says depth in metres requires the focal length, from EXIF or from the model's
  field-of-view estimator `[S31]`. A 360 panorama is not a perspective camera;
  run on equirectangular pixels, the pinhole model is wrong. If this route is
  used, run it on perspective faces, not on the panorama.
- **VGGT remains the better multi-view tool for this job** because it fuses
  frames instead of guessing per image. The open question in #376 was scale,
  not local shape; a metric depth model could supply an independent scale
  prior, but only after it is shown to agree with a measured cross-section.

## 6. Route (e) — cave survey data (centreline + LRUD) into the ring sweep

### 6.1 The data landscape

- Cave surveys are stored as Survex or Therion projects (and other
  tool-specific formats). Therion's export can produce a model with passage
  walls and point dimensions (`.lox`, `.3d`, `.plt`), not just a centreline
  `[S20] [S21] [S30]`.
- **ERC-Karst `KNdata-public`** converts contributed surveys to Therion, then
  to an SQL database, then to a clean graph `[S13]`. Per node it stores
  `pos` (easting, northing, elevation) and, when available, `csdim`
  (`[width, height]`), plus `splays` (shot vectors to walls/ceiling) and flags.
  The cross-section documentation states that these dimensions come from LRUD
  or splay shots `[S14]`.
- The repository is **CC-BY-NC-SA** at dataset level; each dataset's metadata
  repeats the licence and citation `[S13] [S16]`. The repository has no
  top-level licence file, and its git metadata reports no SPDX licence `[S18]`,
  so the per-dataset metadata is the authoritative record.
- Other open survey sources exist: Migovec (CC-BY-NC-SA-4.0) `[S19]`, the Cave
  Registry Data Archive (Survex, "mainly Creative Commons", licence inside
  each dataset) `[S20]`, and the UBSS archive (Survex 3D files freely
  available, underlying copyright varies) `[S21]`.

### 6.2 How much cross-section data is actually there

From the committed subset summary `[S15]` (402 network subsets):

| Metric | Value |
|---|---:|
| Subsets listed | 402 |
| Median `percentage_csdim` | **0 %** |
| Mean `percentage_csdim` | 16.5 % |
| Subsets with 0 % csdim | 284 |
| Subsets with >10 % csdim | 98 |
| Subsets with >50 % csdim | 66 |

So the route is viable only for a minority of surveys. A usable experiment has
to pick a subset with high coverage, not a famous cave.

Two concrete examples:

| Dataset | Length | Nodes | csdim coverage | Node files | Licence |
|---|---:|---:|---:|---|---|
| Seefeldhoele `047/000` `[S16] [S17]` | 2,240 m | 748 | 100 % | `pos` 23.6 KB, `csdim` 10.1 KB, `edges` 6.9 KB | CC BY-NC-SA 4.0 |
| Tsanfleuron `007/001` `[S51]` | 944 m | 206 | 100 % | `pos` 6.6 KB, `csdim` 2.6 KB, `edges` 1.8 KB | CC BY-NC-SA 4.0 |

Seefeldhoele's 748 cross-sections have median **0.51 m width × 0.705 m height**
(min 0.0/0.1, p75 0.70/1.04, max 3.5/3.91) `[S17]`. That is a crawl, not a
walkable room: the pinned player capsule is 0.6 m in diameter and 1.2 m tall
(`godot_walk/scenes/player.tscn:5-7`). Most of that cave cannot satisfy the
room contract without widening it, which would be authored, not measured.

### 6.3 The mapping to the spec

| Generator field | Survey source | Conversion |
|---|---|---|
| `stations[].position` / `path_position_m` | `node_pos.csv` `x,y` | drop elevation to XZ; keep the survey's own scale |
| `stations[].heading_radians` | tangent to the next/previous node | `atan2(dx, dz)`; matches the builder's own heading rule |
| `stations[].waist_half_width_m` | `csdim.cswidth` | `width / 2` |
| `stations[].ceiling_height_m` | `csdim.csheight` | as-is |
| `stations[].upper_width_m` (canyon builder) | **not available** from one `[width, height]` pair | needs splays or a second cross-section pass |
| `profile.mode` | closed conduit vs open slot | `closed_hall` for a tunnel; a new open-ring mode for a sky-open slot |
| `loft.samples_per_station_interval` | path curvature | 3–4; tighter only after re-checking self-folding |

Things the survey route cannot supply:

- **Asymmetry and azimuth.** `csdim` is one width/height pair per node; the
  original LRUD may have different left and right distances and a rotated
  section. The catalogue has flattened that away. Recovering it means going
  back to the Therion/splay source, which is not in the CSV.
- **Overhangs.** A single width and height cannot describe the measured slot's
  narrowing at 1.5–3 m (`upper_width_m`). That is precisely the feature #376
  found most diagnostic, so survey-only geometry would lose it.
- **Accuracy.** The catalogue does not state a survey accuracy per node. Cave
  surveys are human-observed; the local number is unknown and must not be
  assumed.
- **Walkability.** Widths below ~0.6 m and heights below ~1.2 m fail the pinned
  capsule. Filter or select; do not silently scale.

## 7. GPU fit on the 12 GB card (may be shared)

The card in the local evidence is an RTX 4070 Ti with 12,282 MiB `#376/#382`.
The repository's #346 guard requires 8 GiB free VRAM before a GPU run, which is
the operative budget when the card is shared.

| Work | GPU need | Evidence |
|---|---|---|
| LiDAR → stations (LAS/PLY slicing, cross-sections) | **none**; CPU only | standard point-cloud processing; no model |
| Survey → stations | **none**; JSON/CSV only | this note |
| COLMAP 360 SfM | GPU for SIFT/feature extraction and matching; peak grows with panorama count and resolution | no official memory table; the pipeline exposes `gpu_index` and `use_gpu` `[S2]`. Tens of 2:1 4K panoramas are the plausible range for 12 GB, but this is an estimate, not a measurement |
| OpenSfM spherical | GPU optional; CPU-capable | BSD pipeline `[S4]`; no memory table |
| Depth Pro v1 (1536²) | ~1.9 GB weights; activations dominate | no official VRAM figure; no local measurement, so treat the fit as expected-but-unverified |
| Depth Pro 2 S/B (720p–1080p) | 97–386 MB weights + 94 MB FOV | README defers memory to the paper `[S34]`; a 12 GB card is comfortably above the S/B weight footprint |
| Metric3D ViT-S | 76–151 MB weights | trivial `[S44]` |
| UniDepth ViT-S | 137 MB | trivial `[S45]` |
| DAV2 metric small | 99 MB | trivial `[S46]` |
| MoGe v1 (already run) | 1.26 GB weights; ran on CPU in #384 because the guard blocked the GPU | #382/#384 |

The honest summary: **the cheapest routes need no GPU at all.** LiDAR and
survey data are CPU work. The GPU only becomes relevant for 360 SfM or a depth
model, and both of those are optional validation steps, not prerequisites for
the first experiment.

## 8. What plugs into the generator, and what does not

```
LiDAR cloud ──► [missing bridge] ──► stations ──┐
                                                ├──► geometry_spec.json ──► loft_mesh.gd / general_loft_mesh.gd ──► ArrayMesh + collider
Survey CSV  ──► [small bridge]   ──► stations ──┘
360 video   ──► COLMAP panorama ──► [same bridge as LiDAR] ──► stations ──┘
```

- **Survey → spec is small.** The existing
  `godot_walk/evidence/2026-12-09-measured-loft-generalize/scripts/generate_general_loft_spec.py`
  is a working template: it already computes arc length, headings, scale,
  summary statistics and hand-adjustment records. A survey importer would be a
  variant of that script (~200 lines) reading `node_pos.csv`, `node_csdim.csv`
  and `edges.csv`.
- **LiDAR → spec is the missing piece.** There is no LAS/PLY importer, no path
  extractor and no station slicer. The measurement maths partly exists:
  `godot_walk/scripts/vggt_scene_geometry.py:252` (`width_profile`) already
  computes lateral wall distances per station from a dense point cloud plus a
  `CameraPath`, and `ceiling_probe` (line 493) tests for a horizontal ceiling.
  A LiDAR bridge could synthesise a `CameraPath` from a centreline and reuse
  those functions; that reuse has not been tested.
- **The generic builder needs an open-ring mode for open caves.** It always
  appends a ceiling vertex (`general_loft_mesh.gd:185-210`). For a sky-open
  slot, the canyon `loft_mesh.gd` already does the right thing, but its profile
  is hard-coded. A parameterised open-ring template is a small, separate code
  change — out of scope for this research task.
- **Collision is free once the mesh exists:** both builders emit the same faces
  as a `ConcavePolygonShape3D` with backface collision. No point cloud or depth
  map is a collider anywhere in the current design.
- **Triangle budget and UVs are already solved** for the measured style: 3,000
  triangles, arc-length UVs, 2.4 m wall tile, 3.0 m floor tile, strata
  displacement and vertex AO. A new cave input inherits all of it without
  changes.

## 9. Recommended smallest experiment (authorization requested)

**Hypothesis.** A CC0 LiDAR scan of a real cave/tunnel interior can be reduced
to 20 station cross-sections and expressed in the existing `geometry_spec.json`
format without inventing geometry, and those cross-sections can be compared
with the #376/#385 slot profile on the same terms.

**Input (authorization requested).**

| Item | URL | Size | Licence | Why |
|---|---|---:|---|---|
| Valentine Cave 10 cm tube LAZ | `https://www.sciencebase.gov/catalog/item/6a2c1f771ba49b14390b0bd3` (file `Valentine_TUBE_UTM_10cm.copc.laz`) | **7,564,452 B** | **CC0-1.0** `[S11]` | real lava-tube interior, small, no licence friction |
| Optional: Valentine 1 cm tube LAZ | same item | 631,409,731 B | CC0-1.0 | only if 10 cm is too sparse for cross-sections |
| Optional: Seefeldhoele survey files | KNdata `047_Seefeldhoele_000` `[S16] [S17]` | ~40 KB | CC BY-NC-SA 4.0 | tests the direct LRUD→spec mapping, no point cloud |
| Optional: Grotte de la Sourde 5 cm cloud | KarstConduitCatalogue `[S7] [S8]` | 25 MB (5 cm) | article CC BY 4.0; confirm dataset licence on SwissUBase | natural limestone conduit with a centreline and mesh |
| Optional: DAV2 metric small | HF `depth-anything/Depth-Anything-V2-Metric-Indoor-Small-hf` `[S46]` | 99.2 MB | Small-family Apache-2.0 | cheapest metric-depth baseline on 20 canyon frames |

**Steps.**

1. Read the COPC LAZ on CPU (`laspy`/`lazrs` or PDAL).
2. Derive a path: PCA/skeleton of the tube, or a hand-drawn 20-station
   centreline in the tube's known direction. Record the method and its error.
3. At each station, slice points within ±0.25 m of the plane perpendicular to
   the path; compute floor height, ceiling height, left/right extents at the
   waist and at 1.5–3.0 m (the #376 bands).
4. Write a `geometry_spec.json` using the existing station keys; use the
   generic closed-hall profile if the tube is closed, or a copy of the canyon
   slot profile if the tube is open-topped. Record every departure in
   `generation.hand_adjustments`.
5. Validate the spec with the builder's own assertions (station count, ring
   vertices, triangle budget, self-folding check) **without** creating a room.
6. Produce a comparison table against #376's 3.50 m waist / 1.40 m upper /
   3.64 m visible height and against #385's profile.

**Cost.** CPU minutes, <10 MB download, no GPU, no model weights, no room edit.

**Success criteria.** 20/20 stations have a floor and a ceiling (or a rim, if
open); the cross-section table is stable under a ±0.1 m slice-width change;
the spec passes the builder's assertions; the comparison is reported with the
raw numbers, not a verdict.

**Falsifiers.** The 10 cm cloud is too sparse for a stable cross-section; the
tube axis is ambiguous; the section is smaller than the 0.6 × 1.2 m capsule; or
the resulting profile is so different from the slot that it cannot inform the
room. Any of these is a legitimate negative result and should stop the LiDAR
route before a larger download.

**Explicitly not part of the experiment:** no room creation, no catalog
admission, no collision change, no claim that the lava tube is the Antelope
source, no push or close.

## 10. Candid limits

- **No dataset was downloaded or opened.** Sizes come from catalogues, table
  S1 and item metadata; point counts and densities are the publishers' claims.
  The Valentine files were listed but not fetched, so their internal structure
  (one tile or many, coordinate frame, classification) is unverified.
- **Dataset-level licences are not always machine-readable.** The
  KarstConduit article/supplement are clearly CC BY 4.0, but the SwissUBase
  catalogue page renders its usage-licence tab client-side; the dataset-level
  licence must be confirmed in a browser before download `[S9]`. The
  Smithsonian and Open Heritage 3D pages were blocked at check time
  `[S49] [S50]`.
- **Survey accuracy is unquantified.** `KNdata` does not publish per-node
  accuracy, and the CSVs flatten LRUD asymmetry into one width/height pair
  `[S13] [S14]`. Do not describe survey-derived geometry as measured to
  centimetres.
- **The survey walkability problem is real.** Seefeldhoele's median section is
  0.51 m wide, below the 0.6 m capsule, so a naive import would produce a room
  the player cannot traverse `[S17]`.
- **This note found no cave benchmark for any depth model.** "Metric" is a
  training claim; the local MoGe result is the only cave-like test in this
  repository, and it failed the vertical profile.
- **The 360 SfM route was not run.** COLMAP's panorama pipeline is present on
  `main`, but its VRAM use, its behaviour in a dark slot and its accuracy in a
  low-parallax corridor are unmeasured here.
- **The LiDAR → station bridge does not exist.** Its cost is an estimate from
  the existing measurement code, not a measured implementation.
- **No analogue is the operator's source.** All geometry in this note is
  method evidence; the Antelope measurements remain #376's, with its declared
  scale and ±13 % uncertainty.

## 11. Source-check log

All bodies fetched on **2026-12-10** (UTC) with `curl` (browser user agent for
HTML). `sha256` is the hash of the exact response body; full hashes are in
`godot_walk/evidence/2026-12-10-cave-mapping-research/sources.json`. No dataset
archive, point cloud or model weight was fetched.

| ID | Source | URL | HTTP | sha256 (16) | Claim used |
|---|---|---|---:|---|---|
| S1 | COLMAP `camera.h` | https://raw.githubusercontent.com/colmap/colmap/main/src/colmap/scene/camera.h | 200 | `d0172bfc0b649eaf` | `EQUIRECTANGULAR` is an omnidirectional/spherical model (`IsSpherical`) |
| S2 | COLMAP panorama pipeline | https://raw.githubusercontent.com/colmap/colmap/main/python/pycolmap/panorama.py | 200 | `7d9b404de34e5718` | native spherical or virtual-perspective 360 reconstruction; BSD-3 |
| S3 | COLMAP `main` commit | https://api.github.com/repos/colmap/colmap/commits/main | 200 | `ee426ddfff840d5d` | panorama module present at `c2e4c0ad`, 2026-12-08 |
| S4 | OpenSfM README | https://raw.githubusercontent.com/OpenSfM/OpenSfM/master/README.md | 200 | `fb30502b9aad1d24` | spherical/equirectangular model; BSD-style |
| S5 | OpenSfM LICENSE | https://raw.githubusercontent.com/OpenSfM/OpenSfM/master/LICENSE | 200 | `541dafb605fb0f23` | BSD-style licence |
| S6 | OpenSfM geometry | https://opensfm.org/docs/geometry.html | 200 | `4a260c2235e4aef0` | spherical camera lon/lat projection |
| S7 | KarstConduitCatalogue | https://essd.copernicus.org/articles/17/4671/2025/ | 200 | `df1da52cad5ba3b4` | 16 caves; LAS 1.4 2 mm/5 cm; meshes; centrelines; rasters; CC BY 4.0 |
| S8 | KarstConduit supplement | https://essd.copernicus.org/articles/17/4671/2025/essd-17-4671-2025-supplement.pdf | 200 | `2c1f7a475c0a7651` | Table S1 sizes/point counts per passage |
| S9 | KarstConduit DOI | https://doi.org/10.60544/sbjr-z851 | 200 | `14ea397bba35cc77` | dataset v1.1 landing; index 70.97 KB; licence tab client-rendered |
| S10 | NASA Planetary Pits and Caves | https://ti.arc.nasa.gov/dataset/caves/ | 200 | `39c2865a9d6524cd` | FARO scans; Indian Tunnel 2.07 GB; research/academic only |
| S11 | NASA TubeX Valentine Cave | https://www.sciencebase.gov/catalog/item/6a2c1f771ba49b14390b0bd3?format=json | 200 | `4f9b3c6bddca429d` | CC0-1.0; tube LAZ sizes 7.56 MB / 631 MB / 3.41 GB |
| S12 | Zenodo mine tunnel | https://zenodo.org/api/records/18835599 | 200 | `387980b03a3d573a` | CC BY 4.0; 645 MB; PLY + STL |
| S13 | KNdata README | https://raw.githubusercontent.com/ERC-Karst/KNdata-public/main/README.md | 200 | `de4b7feb509ff3b3` | Therion→SQL→CSV; CC-BY-NC-SA; csdim/splays |
| S14 | KNdata cross-section docs | https://raw.githubusercontent.com/ERC-Karst/KNdata-public/main/docs/source/conduit_geometry.md | 200 | `6f704c997ff7ab64` | dimensions from LRUD or splay shots |
| S15 | KNdata subset summary | https://raw.githubusercontent.com/ERC-Karst/KNdata-public/main/caves_individual/caves_properties_summary.csv | 200 | `339448104414c4b8` | 402 subsets; median 0 %; mean 16.5 %; 284 zero; 98 >10 %; 66 >50 % |
| S16 | Seefeldhoele metadata | https://raw.githubusercontent.com/ERC-Karst/KNdata-public/main/caves_individual/data/047_Seefeldhoele_000/047_Seefeldhoele_000_metadata.yaml | 200 | `0b64bc9406ae235c` | CC BY-NC-SA 4.0; 2,240 m; 748 nodes; 100 % csdim |
| S17 | Seefeldhoele csdim | https://raw.githubusercontent.com/ERC-Karst/KNdata-public/main/caves_individual/data/047_Seefeldhoele_000/clean_graph_csv/047_Seefeldhoele_000_node_csdim.csv | 200 | `d2eae455481e616f` | median 0.51 × 0.705 m; max 3.5 × 3.91; one zero width |
| S18 | KNdata repo metadata | https://api.github.com/repos/ERC-Karst/KNdata-public | 200 | `a44ba04b37d97d68` | 605.5 MiB; no repo-level SPDX licence |
| S19 | Migovec README | https://raw.githubusercontent.com/iccaving/migovec-survey-data/master/README.md | 200 | `899a7a7071fc1e0f` | CC-BY-NC-SA-4.0 survey data |
| S20 | Cave Registry Data Archive | https://cave-registry.org.uk | 200 | `2a3bf4bec39cd7ba` | Survex repositories; licence in each dataset |
| S21 | UBSS cave survey archive | https://ubss.org.uk/research/cave_surveys/ | 200 | `388406adb04948f9` | Survex 3D files freely available; copyright varies |
| S22 | BGS Nottingham cave scans | https://metadata.bgs.ac.uk/geonetwork/srv/api/records/51c9adf1-bc79-9f95-e063-3050940aef34/formatters/xml | 200 | `c5a825f1fac91d4b` | E57 scans; Open Government Licence |
| S23 | Sketchfab Galerie Lafarques | https://sketchfab.com/3d-models/galerie-lafarques-pepinster-belgium-c26c2b3903d34bb19366ee44cf4873da | 200 | `d4bc6ee3357c25b4` | CC Attribution cave point cloud |
| S24 | Sketchfab API Galerie | https://api.sketchfab.com/v3/models/c26c2b3903d34bb19366ee44cf4873da | 200 | `f2ff06c8c8c57019` | 6,436,891 vertices; downloadable |
| S25 | Sketchfab Pig Hole Cave | https://sketchfab.com/3d-models/pig-hole-cave-merged-point-cloud-585318f6226a4ebd857a22e4506bdf8f | 200 | `33a959e1722d679b` | CC Attribution merged scan |
| S26 | Sketchfab API Pig Hole | https://api.sketchfab.com/v3/models/585318f6226a4ebd857a22e4506bdf8f | 200 | `188ec3f543ceb18a` | 3,107,079 vertices; downloadable |
| S27 | Sketchfab API view-only cave | https://api.sketchfab.com/v3/models/ea6ea4b1ad544705a24f3ddc735b6ab6 | 200 | `b8a2755813cbd761` | 3,796,759 vertices; `isDownloadable=false` |
| S28 | CyArk Open Access | https://cyark.org/whatwedo/openaccess | 200 | `822bdfc6f609ce96` | CC licence types for non-commercial reuse |
| S29 | OpenTopography | https://opentopography.org/ | 200 | `93dcb63d5d903c37` | topography (surface) archive |
| S30 | Therion exports | https://therion.speleo.sk/wiki/exportselectionformat | 200 | `80ce969a4f0637a7` | model exports passage walls/dimensions |
| S31 | Depth Pro README | https://raw.githubusercontent.com/apple-aiml-research/ml-depth-pro/main/README.md | 200 | `5a10be5d4c040e38` | metric depth; 2.25 MP; 0.3 s; focal estimation |
| S32 | Depth Pro LICENSE | https://raw.githubusercontent.com/apple-aiml-research/ml-depth-pro/main/LICENSE | 200 | `21a6551d1f8f851d` | Apple Sample Code License |
| S33 | Depth Pro 2 model licence | https://raw.githubusercontent.com/apple-aiml-research/ml-depth-pro-2/main/LICENSE_MODEL | 200 | `343c50837f76e253` | weights research-only |
| S34 | Depth Pro 2 README | https://raw.githubusercontent.com/apple-aiml-research/ml-depth-pro-2/main/README.md | 200 | `77e9ce52bce90734` | 97 MB–3.5 GB + 94 MB FOV; memory in paper |
| S35 | Metric3D README | https://raw.githubusercontent.com/YvanYin/Metric3D/main/README.md | 200 | `e2ff64798e16a1c9` | v2 metric + normals; ViT-S/L/giant2 |
| S36 | Metric3D LICENSE | https://raw.githubusercontent.com/YvanYin/Metric3D/main/LICENSE | 200 | `cb2dba18d598b6ad` | BSD 2-Clause |
| S37 | UniDepth README | https://raw.githubusercontent.com/lpiccinelli-eth/UniDepth/main/README.md | 200 | `068100d194668f59` | universal metric depth; CC BY-NC |
| S38 | UniDepth LICENSE | https://raw.githubusercontent.com/lpiccinelli-eth/UniDepth/main/LICENSE | 200 | `db2e35513dbadcdc` | CC BY-NC 4.0 |
| S39 | Depth Anything V2 README | https://raw.githubusercontent.com/DepthAnything/Depth-Anything-V2/main/README.md | 200 | `987d1ab991c1b149` | Small Apache-2.0; Base/Large/Giant CC-BY-NC-4.0; metric models |
| S40 | Depth Anything V2 LICENSE | https://raw.githubusercontent.com/DepthAnything/Depth-Anything-V2/main/LICENSE | 200 | `c71d239df91726fc` | Apache-2.0 code |
| S41 | arXiv abstracts | http://export.arxiv.org/api/query?id_list=2410.02073,2404.15506,2502.20110,2406.09414,2503.11651&max_results=5 | 200 | `ea88ecfc2917ab0f` | metric/multi-view claims from abstracts |
| S42 | HF Depth Pro | https://huggingface.co/api/models/apple/DepthPro?blobs=true | 200 | `30198e57a68bfa69` | 1,904.4 MB; apple-amlr |
| S43 | HF Metric3D | https://huggingface.co/api/models/JUGGHM/Metric3D?blobs=true | 200 | `28ea45d4cd441c71` | ViT-L 1,648 MB; giant2 5,511 MB |
| S44 | HF Metric3D ViT-S ONNX | https://huggingface.co/api/models/onnx-community/metric3d-vit-small?blobs=true | 200 | `b69e5950841a2f15` | 150.7 MB fp32; 75.8 MB fp16 |
| S45 | HF UniDepth ViT-S | https://huggingface.co/api/models/lpiccinelli/unidepth-v2-vits14?blobs=true | 200 | `56232dffa9e57c3b` | 136.9 MB |
| S46 | HF DAV2 metric small | https://huggingface.co/api/models/depth-anything/Depth-Anything-V2-Metric-Indoor-Small-hf?blobs=true | 200 | `aefabcdfac589844` | 99.2 MB |
| S47 | HF DAV2 metric large | https://huggingface.co/api/models/depth-anything/Depth-Anything-V2-Metric-Indoor-Large-hf?blobs=true | 200 | `b68dbaeade8881b0` | 1,341.3 MB |
| S48 | VGGT README | https://raw.githubusercontent.com/facebookresearch/vggt/main/README.md | 200 | `56426b9aea25174c` | image-list input; no panorama model; checkpoint licences |
| S49 | Smithsonian Liang Bua object | https://3d.si.edu/object/3d/liang-bua%3Ae35f4bf0-3f9d-4e6b-8c67-12b47023bbe6 | **403** | — | cave scan exists in search index; page/API blocked, licence unverified |
| S50 | Open Heritage 3D | https://openheritage3d.org/ | **000** | — | host unreachable at check time |
| S51 | Tsanfleuron metadata | https://raw.githubusercontent.com/ERC-Karst/KNdata-public/main/caves_individual/data/007_Tsanfleuron_001/007_Tsanfleuron_001_metadata.yaml | 200 | `c55cf9ddcf29ea9d` | CC BY-NC-SA 4.0; 944 m; 206 nodes; 100 % csdim; 144.21 m depth |

Caveats on individual rows:

- **S9:** the DOI resolves to the SwissUBase single-page app. The 70.97 KB
  figure is the *index* dataset size, not a cave download.
- **S12:** the body was fetched successfully the first time on 2026-12-10; a
  later scripted re-fetch returned 403 (Zenodo throttling). The recorded hash
  is from the successful body.
- **S49/S50:** these are negative checks, not evidence. They are listed so the
  absence of a verified Smithsonian/CyArk licence is visible.
- **S43:** the HF repo exposes no model-licence field; the BSD-2-Clause claim
  comes from the upstream repository `[S36]`, not the weight host.

## 12. Files

| File | Purpose |
|---|---|
| `docs/research/issue-388-cave-mapping.md` | This note |
| `godot_walk/evidence/2026-12-10-cave-mapping-research/REPORT.md` | Evidence stub: verdict, checks, authorization requests |
| `godot_walk/evidence/2026-12-10-cave-mapping-research/sources.json` | Machine-readable source log with full hashes |

No frozen file, library room, `catalog.json`, `layout_eligible` flag,
`scripts/player.gd`, `project.godot` or `MATERIAL_LANGUAGE.md` was modified. No
dataset or model was downloaded; no model was run; no scene was rendered; no
room was created; nothing was pushed or closed.
