# #392 — Capture-to-texture plan: one end-to-end route from a 360 station capture to a PSX-composited loft

Checked 2026-12-10 UTC. Non-commercial research only. Merges #390
(360/multi-panorama stitching and spherical SfM) and #391 (texture resolution)
into one pipeline plan. Related #386, #388, #389; builds on #378–#385.

Status: **research only.** No capture, reconstruction, model inference, asset
or software download, install, room build or catalog admission was performed for
this issue. No catalog entry, frozen file (`catalog.json`, `scripts/player.gd`,
`project.godot`, `scenes/player.tscn`, `MATERIAL_LANGUAGE.md`) or library room
was edited. `registration_accepted=false`, `scale_calibrated=false`,
`operator_approved=false`.

Operator scope for this note: **no LiDAR and no cave-survey routes** (#388 §2
and §6 are out of scope here). Routes are the 360/perspective capture the repo
already documents plus the existing measured-loft generator.

Inputs read for this merge:

* #390 — [`issue-390-360-stitching.md`](issue-390-360-stitching.md)
* #391 — [`issue-391-texture-resolution.md`](issue-391-texture-resolution.md)
* #386 — [`2026-12-10-resolution-ladder/REPORT.md`](../../godot_walk/evidence/2026-12-10-resolution-ladder/REPORT.md)
* #389 — [`issue-389-psx-pixel-art-techniques.md`](issue-389-psx-pixel-art-techniques.md)
* #388 — [`issue-388-cave-mapping.md`](issue-388-cave-mapping.md) §1, §3, §4, §8
* Loft series — [#378](../../godot_walk/evidence/2026-12-09-canyon-loft/REPORT.md),
  [#379](../../godot_walk/evidence/2026-12-09-canyon-uv/REPORT.md),
  [#380](../../godot_walk/evidence/2026-12-09-canyon-displace/REPORT.md),
  [#381](../../godot_walk/evidence/2026-12-09-canyon-vertex-ao/REPORT.md),
  [#383](../../godot_walk/evidence/2026-12-09-measured-loft-generalize/REPORT.md),
  [#385](../../godot_walk/evidence/2026-12-09-canyon-fix-v2/REPORT.md)

## Decision

**One route, six stages, one capture.** Capture 12–16 stationary 2:1 panoramas
along 5–7 m of a lit corridor; solve poses with spherical or rig SfM; write the
existing loft spec from the solved stations; project the posed panoramas onto
the loft's own triangles; convert the resulting unique sheets to a per-surface
PSX palette; composite at `pixel_size 3` / `color_levels 24`. Each stage has a
measured go/no-go gate and a stop rule. The first three gates can kill the
route before a line of blending code is written, which is the point.

The plan is **only** worth running on one new capture. Every capture in
`data/videos/` is 720p (rejected at Stage A by the `AGENTS.md` 1080p rule); the
1080p Peertube clips in the runtime directory are perspective-only; and #390
found **no committed translated 360 SfM run** that would show what the approach
does here. Re-running this route on the existing clips would test the code, not
the pipeline.

Smallest end-to-end experiment (§10): one operator-owned 12–16 station 1080p+
360 corridor take (zero network transfer), **one** software authorization
(PyCOLMAP 4.2.1 wheel, 38,191,187 B, BSD-3-Clause). A zero-authorization
fallback exists using the already-local 1080p `slot-canyon-cathedral-gorge.mp4`
with a perspective-only arm; it tests stages C–F and deliberately leaves A–B
spherical unproven.

## 1. The plan in one page

| # | Stage | Produces | Gate (go/no-go) | Evidence status |
|---|---|---|---|---|
| A1 | Capture protocol | panorama set, station log, tape anchors | **G0** mechanical file/geometry checks | proposed; no 360 take exists |
| A2 | Ingest and retained-pixel audit | station table with per-surface support | **G1** both walls + floor observed (ceiling only for a closed room), no seam doubling | proposed; seam risk unmeasured |
| B1 | Poses (3 arms) | per-panorama pose, component ids | **G2** ≥90 % stations in one component; held-out baseline ≤10 %; revisit ≤0.20 m | unrun for 360; perspective arms failed 2/20 in #351/#355 |
| B2 | Metric scale + frame transform | `scale_m_per_unit`, Godot Y-up scene | **G3** ±0.20 m or 10 % at 3 taped checks | #376 reached ±13 % with a declared 1.6 m eye height |
| C | Station list → loft spec | `geometry_spec.json`, mesh + collider | **G4** ≤3,000 triangles, no self-fold, capsule-clear, dihedral bounds | measured in #378/#380/#383/#385 |
| D1 | Multi-frame projection | per-face view assignment, unique wall/floor sheets | **G5** `unique_source_px_per_output_texel ≥ 1.0` both axes | current 0.39/0.63 canyon, 0.25/0.14 hall (#386) |
| D2 | Fusion quality (controlled) | fused 512² patch | **G6** `hf_explained_fraction ≥ 0.639`, energy ratio 0.8–1.3 | #386 480-rung value; fusion code does not exist yet |
| D3 | Fusion quality (field) | leave-one-view-out score | **G7** ≥2× the single-frame arm | single-frame refs 0.160/0.170/0.085/0.047 |
| E | PSX palette + atlas | indexed per-surface sheets, palette receipt | **G8** palette arm still passes G6; display shift within the measured presnap cost | #389 proposal; never applied to a projected sheet |
| F | Compositor + frame check | nine-pose captures, operator walk | **G9** frame HF corr ≥0.915 vs `gt8k`; operator approval | #386 measured 0.915 at the 720 rung; saturates |

No stage may borrow the next stage's evidence. A passing pose count, a
good-looking splat or a walkable camera-path band is not evidence that a wall,
a ceiling or a floor was measured (#390 §"From poses and geometry").

## 2. Stage A — capture protocol and intake

### 2.1 What the capture must be

Requirements, not preferences:

* **Format.** Native 2:1 equirectangular frames at **≥ 1920 × 960** (1080p
  capture class). The `AGENTS.md` pipeline requires 1080p minimum and all
  `data/videos/` captures are 720p, so no existing capture can enter this
  route. Keep the native files, timestamps, stitch/stabilisation settings and
  the export parameters. Do **not** feed an edited or stabilised crop into SfM.
* **Stations.** 12–16 stationary panoramas, **0.4–0.6 m** apart along 5–7 m of
  an empty, lit corridor with one bend or doorway. Add 2–3 laterally displaced
  return stations and one explicit revisit of the start mark. Station spacing is
  a property of the capture, not of the loft builder (#388 §1), but the pilot
  needs translated centres, not a turn-in-place: six cube faces from one
  panorama share one centre and add zero stereo baseline (#390 §Decision).
* **Height.** Camera optical centre 1.4–1.6 m, recorded; keep a level reference.
  The 1.6 m eye height is a *declared* scale anchor, not a measurement (#376).
* **Light and texture.** Consistent diffuse light, locked exposure and white
  balance where the camera allows. Move slowly if using video, extract sharp
  frames by travelled distance, avoid scene cuts, zoom and changing
  stabilisation crops. Mask people, the rig and bad seam regions consistently,
  but keep support near floor and ceiling (#390 §"Capture protocol").
* **Anchors.** Tape **one** baseline between two identified station centres,
  and reserve **a second independent distance plus width and ceiling checks at
  three sections**, held out of any scale fit (#390 §"Metric anchors").
* **Station log.** `index, timestamp, file, position_note, optical_centre_height_m,
  heading_note, anchor_flags, mask_flags`. The log survives solver drops.

**G0 (mechanical, before any solver):** every frame is 2:1 within 1 px; native
width ≥ 1920; no scene cut, zoom or stabiliser re-crop inside the accepted
window; the station log covers every frame; the tape values are transcribed
with units. Any failure ⇒ re-export from the native files or reshoot. This gate
costs minutes and stops the most expensive class of failure.

### 2.2 What the intake audit must prove

**G1 (retained pixels):** at every accepted station, identifiable stationary
features on **both walls**, the floor and the ceiling persist to two neighbours
with a visible viewpoint change. Whole-sphere overlap as an angular percentage
can conceal occluded, dark or featureless surfaces (#390, citing the ORBIT
challenges). Report per-surface support counts, not a single overlap number.

If G1 fails on the ceiling but passes on the walls, the loft may still be built
as an **open-top** slot (`slot-canyon-loft-v2` builder) with the overhead
recorded as unknown. If both walls fail, stop: textureless or repeated motifs
produce verified but physically wrong matches, and no downstream stage repairs
that.

**Status: unproven.** No repo run has stitched translated panoramas; the
stitching failure modes (pole seams at floor/ceiling, doubled wall edges) are
recorded as risks in #390 and #388 §4, not measured here.

## 3. Stage B — poses and metric scale

### 3.1 Three arms on the same stations

Use **one pinned COLMAP/PyCOLMAP version** and the same station list:

1. **Rig (overlapping perspective crops).** The tagged default renders a
   perspective rig (12 pinhole crops: 4 yaws × 3 pitches) and keeps rig/frame
   associations. It constrains virtual viewing directions and yields ordinary
   pinhole images for a dense or learned follow-up. Count coverage per station.
2. **Native spherical.** One equirectangular camera per panorama with fixed
   spherical intrinsics. Upstream describes it as generally faster and less
   accurate than perspective rendering; that is upstream guidance, not a
   cave/corridor result.
3. **Forward-only perspective control.** One fixed forward crop per station,
   i.e. the current repo behaviour. It measures how much the wider views
   actually add.

Compare station coverage inside the largest connected model, contiguous gaps,
revisit error, track lengths, triangulation angles, landmark coverage by
surface, and CPU time/RSS. Compare residuals within a projection model, or
angular residuals across models (#390 §"Smallest experiment" step 2).

Implementation note, measured locally for this note: the installed solver is
**COLMAP 3.10-dev (CUDA)** with **PyCOLMAP 0.6.1** in the `nerfstudio` env;
`pycolmap` 0.6.1 exposes **no** panorama module and the 3.10 CLI has **no**
`mesh_texturer` (only `delaunay_mesher`/`poisson_mesher`). The 4.2.1 tagged
source has `pycolmap/panorama.py` and a `mesh_texturer` CLI, but the 4.2.1
release publishes **no Linux binary** (assets: macOS arm64, Windows CUDA, Windows
no-CUDA). So stage B on this host either needs the 4.2.1 wheel (Python API,
panorama reconstruction) or a source build (CLI texturer). Both are
authorizations, §10.

### 3.2 Scale and frame transform

Scale is fit from the taped camera-centre baseline (or two reconstructed
targets): `scale = measured_distance / reconstructed_distance`. Orientation and
elevation come from a plumb reference and a floor origin, separately. Fit one
similarity, inspect residuals, keep the second distance and the width/ceiling
checks held out. Unanchored runs stay in arbitrary units with
`scale_calibrated=false`. Transform cloud and poses together to Godot Y-up
metric coordinates and verify on an asymmetric fixture before staging (#390
step 1; the #357 transposed-basis bug is the local precedent).

**G2 (pose gate):** ≥90 % of stations in one component; no missing required
turn, anchor or revisit; no consecutive missing traversal stations; held-out
baseline error ≤10 %; same-mark revisit error ≤0.20 m. These are proposed pilot
decisions from #390.

**G3 (measurement gate):** at the three taped checks, absolute width and
ceiling errors ≤0.20 m or 10 % of the measured dimension, whichever is smaller;
observed floor and both walls from multiple translated views; overhead support
required only for a closed room. Report unknown coverage explicitly.

**Failure history this gate must beat:** #351 registered 2/20 corner and 2/20
(with exhaustive) or 13/20 (sequential) on the straight; #355 registered 2/20 on
both synthetic chevron clips. Only the cross arms cleared the 80 % training
guard (#390 table). A 360 rig is expected to help because a station sees both
walls at once; that expectation is the unproven part.

No-go at G2 ends the geometry attempt. If the feature audit shows a usable view
graph with spherical-specific trouble, compare OpenSfM on the same input. If all
arms lack stable tracks across a section, fix capture/light/spacing — do not
change the matcher.

## 4. Stage C — station list for the #378–#385 loft generator

### 4.1 Two spec dialects, one geometry

The repo has two station vocabularies. The bridge must emit the right one; this
is where a silent unit error is most likely.

| Meaning | Generic closed loft (`general_loft_mesh.gd`) | Canyon open slot (`loft_mesh.gd`) |
|---|---|---|
| Station centre XZ | `position` or `path_position_m` (m) | `position` `[x, z]` (m) |
| Heading | derived from path; `heading_radians` recorded | `heading_radians` |
| Half-width at waist | `waist_half_width_m` | `waist_width_m / 2` (field is **full** width) |
| Upper band | profile ratios only | `upper_width_m` (full width) |
| Overhead | `ceiling_height_m` (closed ring, ceiling point always appended) | `authored_wall_height_m`, `visible_wall_height_m`, open rim |
| Extra bands | — | `floor_width_m` (recorded, not swept) |
| Arc | `arc_length_m` (producer) | `arc_length_m` (producer) |

The canyon spec's `waist_width_m`/`upper_width_m` are full widths, while the
generic spec's `waist_half_width_m` is a half width. A bridge that copies one
into the other doubles or halves the corridor. The generic spec also records
`upper_half_width_m` for evidence, but `general_loft_mesh.gd` consumes only the
waist half-width and the ceiling height; the upper band comes from the profile
ratios. Verify with a fixture round-trip before writing a room.

### 4.2 From solved stations to spec stations

1. Sort along the intended route; keep return views as evidence for the same
   surface, not as duplicate traversal stations.
2. Resample by arc length, preserving turns and the measured heading. Do not
   smooth a tight bend into a straight to hit a station count.
3. Project the path onto the observed floor; compute the lateral axis from the
   local path tangent. Slice a thin band perpendicular to the route and require
   support on both sides from distinct stations.
4. Measure left/right wall offsets at waist height; set
   `waist_half_width_m = (left + right)/2` for the generic builder, or the full
   widths for the canyon builder, while **preserving left/right independently in
   the measurement evidence**. The current ring is symmetric: either centre it
   between the measured walls and confirm the camera route stays clear, or
   reject strongly asymmetric sections pending an explicit profile extension.
5. Ceiling height comes from overhead geometry only where observed; otherwise
   the room is open-top or the ceiling is authored and labelled. A visible rim
   lower bound, confirmed open sky and an unobserved ceiling are three different
   states.
6. Write the spec with a measurement receipt: per-station support counts,
   triangulation angle, depth disagreement, left/right residual, and the anchor
   that set scale.

**G4 (generator gate, largely measured already):** ≤3,000 triangles;
20–25 ring vertices; 3–4 samples per station interval (6 and 8 fold the floor
strip at the inside of the 3.5 m U-turn, #378); maximum cross-section crease and
longitudinal crease inside the #380/#383 receipts; the 0.3 × 1.2 m capsule
unblocked at every ring; same faces used as the collider; deterministic rebuild
hash. If the station list cannot satisfy G4 without smoothing the measured
bend, split the room or accept a declared authored path — do not densify the
sweep.

**Status: measured for the existing specs** (2,214 / 2,882 / 2,400 triangles;
walkability and dihedral receipts in #378–#385), but **not yet fed by an SfM
station list**. The #376 measurement produced stations for #377 by a VGGT route,
not by panorama SfM. That bridge is the missing code, not missing maths: the
`generate_general_loft_spec.py` template already computes arc length, headings,
scale, summaries and hand-adjustment records (#388 §8).

## 5. Stage D — multi-frame projection onto the loft

### 5.1 Method

The reference method is Waechter, Moehrle & Goesele, *Let There Be Color!*
(ECCV 2014): per face, compute the images that see it; choose one image per
face by minimising an MRF whose data term is the projected gradient magnitude
(large for close, orthogonal, in-focus projections) and whose smoothness term
penalises visible seams; pack the chosen patches and level seams with a
per-vertex colour correction. The implementation is `mvs-texturing`
(BSD-3-Clause); COLMAP ships the same algorithm as `MeshTextureMapping`
(BSD-3-Clause) with defaults `min_cos_normal_angle = 0.1`,
`min_visible_vertices = 3`, `view_selection_smoothing_iterations = 3`,
`atlas_patch_padding = 2`, `inpaint_radius = 5` (#391 §2.1).

What this pipeline must add, because the loft is not a photogrammetric mesh:

* **Use the displaced mesh, not the base ring.** #380 moves wall vertices by up
  to 14.4 cm and #383 by ≤9.3 cm. Projecting onto the undisplaced profile smears
  strata across the ledges by roughly the offset magnitude at grazing angles.
* **Respect the existing UV convention.** The loft already has continuous
  arc-length/section UVs (`u` = arc, `v` = height on walls, lateral on floor)
  and one 4.8 m wall section split into lower/upper surfaces at the 1.5 m waist.
  Keep **one wall atlas** covering the full cross-section (`v = height / 4.8`)
  so the lower→upper transition stays a texture blend, and let both materials
  sample sub-rectangles of that atlas. This avoids a material seam exactly where
  #379 removed one.
* **Visibility.** A loft wall is a ruled surface and mostly convex, so occlusion
  is mild compared with a building, but the rim, the floor/wall crease and the
  far side of a bend must be z-buffered out. The canyon U-turn is the local
  worst case.
* **Seam and exposure levelling.** Handheld clips change exposure and white
  balance between frames; without levelling the sheet gets visible patches at
  frame boundaries. Measure it as seam gradient energy vs interior gradient
  energy on the finished sheet. That metric is proposed here; no source in #391
  quantifies handheld exposure drift across a 4 s window.

### 5.2 Target density and sampling

The operative target is **1.0 unique source pixel per output texel at the
shipped 108.8 px/m**, keeping the 2304 × 512 sheet and the 21.18 m UV period
(#391 §2.2). Projection does not create texels; it stops discarding them. A
1080p frame whose wall fills the frame height already gives 225 px/m against the
108.8 needed, and any view putting ≤17.6 m of wall across 1920 px is dense
enough (#391 §1). A 3.4 m slot viewed across its width at 1080p is ~565 px/m.

Because the capture is a sphere, the density calculation must be done **per
face in the winning view**, not per station: a panorama's angular resolution
degrades with distance, and a wall 5 m away gets far fewer pixels per metre than
the same wall at 1.5 m. Record projected px/m on both axes for the selected view
of every face; the sheet passes G5 only if the *minimum over faces* is ≥1.0.

### 5.3 The three texture gates

* **G5 — texel sufficiency.** From `audit_pipeline_density.py`:
  `unique_source_px_per_output_texel ≥ 1.0` on both axes. Today 0.39/0.63
  (canyon wall) and 0.25/0.14 (hall wall). No model needed; this can be computed
  from poses and the spec before any blending code exists.
* **G6 — explained detail, controlled arm.** Fuse 12 synthetic views of a known
  4.8 m CC0 patch (sub-pixel shifts, ±10 % exposure ladder, JPEG q85, visibility
  masks), rebuild the 512² sheet, score with #386's `image_metrics`: require
  `hf_explained_fraction ≥ 0.639` and `0.8 ≤ hf_energy_ratio ≤ 1.3`. 0.639 is
  the measured #386 480-rung (100 px/m) sandstone result — "as good as a source
  that actually meets the sheet". The energy-ratio band stops an arm from
  winning by adding contrast.
* **G7 — fusion gain, field arm.** Leave-one-view-out: rebuild from all frames
  but one, project into the held-out frame, score `hf_explained_fraction`
  against that frame's own high-pass; require ≥2× the single-frame arm on the
  same frame, energy ratio in [0.8, 1.3]. The single-frame references are
  0.160/0.170 (slot canyon 720/480) and 0.085/0.047 (beelitz).

**Implementation status: none.** No projection or fusion code exists in the
repo (#391 §12). COLMAP 3.10-dev has no texture CLI; the 4.2.1 CLI does, but
requires a source build on Linux; Python users get the panorama API, not
necessarily a mesh-texturing binding. A ~300-line CPU implementation over the
loft's own UVs is the likely cheapest path and needs no new dependency, which
is why the smallest experiment in §10 specifies it.

**No-go rules.**
* G5 fails because no registered frame puts the wall at density ⇒ capture fix
  (closer/wider/1080p+), not more blending code.
* G6 fails while G5 passes ⇒ the fusion implementation is wrong (view
  selection, sampling, or seam levelling).
* G7 gain < 1.5× while G6 passes ⇒ the footage's resolvable detail is already
  reached at the current crop, and the shortfall is capture (distance, blur,
  compression), not the sampling scheme. That is #391's stated falsifier.

## 6. Stage E — PSX palette and atlas

### 6.1 What the palette stage is allowed to do

A palette **does not change texel density**. It is orthogonal to resolution and
must be reported as a separate arm, never mixed into the fusion comparison
(#391 §4.4). Design, from #389:

* Per-surface **16-entry indexed candidate**, entries constrained to **RGB555**
  for a hardware-style test; treat an 8-bit/256-entry palette as a higher-budget
  control if 16 entries flatten visible bands.
* Compare **palette-only** and **palette + connected strata clusters** arms on
  the same sheet, with the palette and index counts in the receipt.
* Keep texture indexing (the palette) and framebuffer colour reduction (the
  compositor's 24 levels) as independent controls. #387's full-sheet 24-level
  presnap cost **3.50–3.62/255** mean RGB before its block-average proxy; that
  is the measured reference for what a display-space snap costs, not a palette
  budget.

### 6.2 Atlas

* Keep the loft's parametric UVs. The sweep atlas has no interior seams; the
  only seam is the UV wrap at 21.18 m, which the contract already aligns
  vertically. `xatlas` (MIT) is not needed unless arbitrary meshes (props,
  #264) enter the pipeline.
* Unique sheets on walls. Tiling collapses unique information per metre of run
  from 108.8 to 24.2 (512² × 4.5) or 12.1 (256² × 9) unique px/m; repeating the
  same 2.35 m of rock down a 21 m corridor is the most visible PSX-look failure.
  Tiling only where the source itself repeats (the floor's sand; #385 tiles the
  lateral axis 3× because the cross-section must span the walked width).
* Gutters: COLMAP's 2 px atlas padding is enough for nearest sampling with no
  mipmaps. The 5 px inpaint radius matters only at UV-island borders, which the
  parametric atlas does not have.
* **VRAM is not the constraint.** A 2304 × 512 wall sheet is 2.25 MiB at 16 bpp,
  already 2.25× the PS1's entire 1 MiB; the project is not PS1-hardware-bound and
  should not pretend to be (#391 §4.1). The constraint is texel density on
  screen.

**G8 (palette gate):** the palette arm must still pass G6
(`hf_explained_fraction ≥ 0.639`, energy ratio 0.8–1.3) and record its mean RGB
shift against the pre-palette sheet. If constraining to 16 RGB555 entries drops
explained detail below the 480-rung bar, the palette is too coarse for this
surface — raise the entry count or exclude that surface, but do not move the
bar.

**Status: proposal.** #389 designed the palette arms and measured the display
presnap cost; no per-surface palette has been applied to a projected sheet.

## 7. Stage F — compositor and frame-level acceptance

The project compositor is fixed for this comparison: `pixel_size 3`,
`color_levels 24`. Its native shader samples the upper-left pixel of each block,
applies a Bayer pattern in output-pixel coordinates and rounds display RGB to 24
levels per channel (#389 §"Mapping to Backrooms"). Do not change it to "fix" a
texture problem; each layer is judged separately.

**G9 (frame gate):** the nine-pose high-frequency correlation against the `gt8k`
arm must not fall below the measured 720-rung **0.915** (#386 §6), and the
operator must approve a walk. This gate is a sanity check, not the acceptance
criterion: it saturates — the 204 rung still scored 0.976 of the frame's
Laplacian energy while holding 10.5 % explained detail. The compositor hides
much of the loss: at the 204 rung 52.7 % of pixels change and the mean RGB
difference is 3.19/255, yet the frame detail ratio is 0.976. A room can
therefore look fine while the wall is effectively 200p, so G9 must never be the
only gate that passed.

## 8. Acceptance metrics, reusing the #386 ladder

All metrics are the #386 implementation (`ladder_common.high_frequency_metrics`)
unless stated; nothing new is invented except the seam-energy proxy, labelled.

| ID | Metric | Where computed | Fail ⇒ | Current / reference value |
|---|---|---|---|---|
| M1 | `unique_source_px_per_output_texel` ≥ 1.0 both axes | `audit_pipeline_density.py` over the projection receipt | capture fix | 0.39/0.63 canyon; 0.25/0.14 hall |
| M2 | `hf_explained_fraction ≥ 0.639`, `0.8 ≤ hf_energy_ratio ≤ 1.3` | controlled 8K→512² ladder | implementation fix | 0.639 at the #386 480 rung; 0.877 at 720 |
| M3 | leave-one-out HF explained ≥ 2× single-frame, energy in band | field arm, no truth | sampling/capture diagnosis | single-frame 0.160/0.170/0.085/0.047 |
| M4 | nine-pose HF correlation ≥ 0.915 vs `gt8k` | Godot compositor captures | visual check | 0.915 at the 720 rung; 0.792 at 204 |
| — | pose gates (G2) | SfM receipt | stop | #351 2/20; #355 2/20 |
| — | scale gates (G3) | anchor fit | stop | #376 ±13 % with a declared anchor |
| — | seam energy vs interior energy (proposed) | fused sheet | view selection/levelling | no measured baseline |
| — | mean RGB shift of the palette arm | palette receipt | palette budget | display presnap 3.50–3.62/255 (#387) |

The explained/invented split is conservative: it scores a *shifted* real
texture as invented. That is deliberate — it under-counts genuine detail rather
than over-counting invented detail.

## 9. GPU fit (12 GB card, may be shared) and licence fit

### 9.1 GPU

Measured locally: 12.28 GB card, 11.41 GB free at the #386 preflight, 8 GiB VRAM
floor. Only one stage in this plan wants the GPU:

| Stage | GPU need | Measured/estimated footprint |
|---|---|---|
| SfM (all three arms) | none — CPU sparse | CPU time/RSS recorded per arm |
| Dense MVS (optional; the loft provides the mesh) | CUDA, serial, bounded image size and source views | #355 VGGT export reached 10,568 MiB; #376's 20-frame bf16 dense export reached 11,441 MiB — leaves <1 GB on the shared card |
| Projection/fusion | none — CPU, float32 tiles | <1 GB RAM estimate |
| Palette/quantisation | none — CPU | trivial |
| Compositor renders | GPU render only | seven rooms ran on `DISPLAY=:1` with 11.41 GB free |

**Rule:** dense MVS is a separate, serial job with a fresh free-VRAM check and
peak logging; it is not required for the end-to-end texture chain and should be
deferred unless G5 fails for lack of geometry rather than lack of pixels.
BasicVSR++-class video SR is ruled out at 1080p on this card (≈7.2 GiB for one
15-frame 64-channel tensor, computed in #391 §7) and is not part of this plan.

### 9.2 Licences

| Item | Role here | Licence | Size | Needed? |
|---|---|---|---|---|
| PyCOLMAP 4.2.1 wheel (cp312, manylinux) | panorama reconstruction API | BSD-3-Clause | **38,191,187 B** (38.2 MB) | yes, for the spherical arm |
| COLMAP 4.2.1 source | `mesh_texturer` CLI | BSD-3-Clause | source build (no Linux binary asset) | optional; the CPU projection is cheaper |
| mvs-texturing | reference algorithm; optional implementation | BSD-3-Clause | source only | optional |
| xatlas | charting/packing | MIT | header + small C++ | not needed for the loft |
| OpenMVS | full video→textured-mesh chain | **AGPL-3.0** | source/binaries | not needed; licence is the reason |
| FFmpeg `v360` | reproject sphere to cube/perspective | LGPL/GPL depending on the build | already local, 6.1.1 | yes, cube rendering |
| Godot 4 | compositor, room build | MIT | already local | yes |
| SR / inpainting models | not in this plan | BSD-3 / Apache-2.0 / unlicensed | 64–118 MB weights | no; deferred |

Licences are stated as licence facts, not legal advice. OpenMVS's AGPL-3.0 is
the one term that would affect distribution of a modified build; the plan avoids
it. The images a program produces are not program code, but the project should
take its own view before distributing anything built from an AGPL binary.

## 10. Recommended smallest end-to-end experiment on one capture

### 10.1 The capture

**One new take:** 12–16 stationary 2:1 panoramas along 5–7 m of an empty, lit
corridor with a bend or doorway, 0.4–0.6 m apart, two or three displaced return
views and one revisit; 1080p+ minimum; native files kept; one taped baseline,
plus a second distance and width/ceiling checks at three sections. Zero network
transfer: the operator supplies the recording.

Rationale: this is the only input that tests A–B at all. The repo's existing
clips cannot: the canyon and beelitz clips are perspective and the library
canyon file is 720p.

### 10.2 Order of work, with stop points

1. **G0 (minutes).** Mechanical file/station-log checks. Stop ⇒ re-export or
   reshoot.
2. **G1 (minutes).** Retained-pixel audit per surface. Stop if both walls fail;
   proceed open-top if only the ceiling fails.
3. **G2 (CPU hours, estimate).** Three SfM arms; report coverage, revisit,
   tracks, angles, CPU time/RSS. Stop ⇒ capture fix, not matcher change.
4. **G3 (minutes).** Anchor fit and held-out checks. Stop ⇒ pose-only result,
   `scale_calibrated=false`.
5. **G4 (minutes).** Write the spec, build the mesh, run the mechanical receipt
   and capsule walkability. Stop ⇒ station-list fix or split room.
6. **G5 (minutes once poses exist).** Per-face projected px/m. Stop ⇒ capture
   fix; this is the cheapest possible negative result.
7. **G6 (≤2 CPU hours, estimate).** Controlled 12-view fusion against a CC0 8K
   patch, then the field sheets. Stop ⇒ implementation fix.
8. **G7 (CPU minutes per held-out frame).** Leave-one-out. Stop ⇒ sampling is
   not the bottleneck; the capture is.
9. **G8/G9 (GPU renders, minutes).** Palette arm on the winning sheet, nine
   matched poses, frame correlation, operator walk.

The whole chain is CPU except the final renders and an optional dense stage;
expected cost is **low single-digit CPU hours and under 2 GB RAM** per
attempt (estimate, from #391 §10's ~2 h for a 512² patch plus SfM time).

### 10.3 Zero-authorization fallback

If the operator does not want to shoot or authorize anything, run stages C–F on
the already-local **1080p `slot-canyon-cathedral-gorge.mp4`** (CC BY-SA 4.0,
used only for metrics and not committed) with a **perspective-only** arm:
register a 4 s window with the installed COLMAP 3.10, project onto the existing
`slot-canyon-loft-v2` mesh, score G5–G7, palette the winning sheet, render.
This tests the bridge, the projection and the metrics. It **cannot** test the
stitch, the spherical solver or the translated-panorama capture protocol, and
the report must say so.

### 10.4 Authorizations required (none performed)

| # | Request | Licence | Size | Why / why not |
|---|---|---|---|---|
| 1 | **PyCOLMAP 4.2.1 wheel**, cp312 manylinux x86-64 | BSD-3-Clause | **38,191,187 B** | the spherical arm; the installed 0.6.1 has no panorama module |
| 1a | PyCOLMAP extras (OpenCV headless, Pillow, tqdm, NumPy) | per package | total unverified | confirm missing wheels and total before approval |
| 2 | COLMAP 4.2.1 source build | BSD-3-Clause | source; no Linux binary asset in the 4.2.1 release | optional `mesh_texturer`; the plan prefers a CPU projection |
| 3 | Operator-owned 360 capture | operator's rights | 0 network bytes | the actual experiment |
| 4 | Batu Cave JPEG (single view, projection smoke test) | CC BY-SA 4.0 | **5.69 MB** | optional; one view, no sequence |
| 5 | OmniPhotos translated spheres | CC BY 4.0 | **3 GB** processed / **18 GB** unprocessed | optional real-sequence smoke test; large |
| 6 | mvs-texturing or OpenMVS build | BSD-3 / AGPL-3.0 | source only | optional; not needed for the minimum |
| 7 | PanoVGGT weights | MIT | **3.94 GB** | deferred; no calibrated take yet |

No super-resolution, inpainting or panorama-upscaling weights are requested.
#391 already established that those add invented detail on this metric, and the
hall's 512 × 256 generated panorama is a style reference, not a measurement
source (#391 §5).

### 10.5 Success and falsifiers

**Success:** G0–G4 pass; M1 ≥1.0 px/texel on both axes; G6 ≥0.639 with energy in
band; G7 ≥2× the single-frame arm; G8 still passes G6; G9 ≥0.915 and operator
approval.

**Falsifiers, in order of how early they appear:**
* G0/G1 fail ⇒ capture problem; no code would have helped.
* G2 fails ⇒ 360 SfM is not solving this corridor; the route needs a different
  capture geometry or an IMU/RTK anchor, not a new matcher.
* G5 fails ⇒ frames see the wall too far away or too obliquely; capture fix.
* G6 fails ⇒ fusion implementation.
* G7 fails despite G6 ⇒ the source clip's detail is already exhausted; the
  shortfall is capture, not sampling.

## 11. What is unproven

1. **No translated 360 SfM run exists in the repo.** #390 found no committed
   attempt; the documented stitching and spherical-solver behaviour is upstream
   documentation, not local evidence.
2. **No projection or fusion code exists.** Every density figure in #391 and
   this note is arithmetic over measured crops and frame dimensions, not a
   measurement of a fused sheet. G6/G7 have never been run here.
3. **The route depends on a capture that does not exist.** Every committed
   capture is 720p, and the library canyon file is 720p despite a "4K"
   filename; `AGENTS.md` rejects 720p at Stage A.
4. **The 360 rig's benefit is an expectation.** Wide per-station coverage should
   help a texture-poor corridor, but no local or cited result gives a
   success rate for a stitched sphere in a narrow, repetitive corridor.
5. **Scale is declared, not measured.** #376's ±13 % came from a 1.6 m eye
   height; a 360 take needs its own taped anchor, and a good scale at one end
   still permits local distortion and drift.
6. **Stitch seams at the poles are unquantified.** Floor and ceiling are exactly
   where the loft needs support and where an equirectangular stitch is weakest.
7. **Exposure/seam drift across a handheld window is unquantified.** The
   seam-energy proxy in M-table is proposed, not validated.
8. **The hall cannot be fixed by this plan.** Its only source is a generated
   512 × 256 panorama (0.25/0.14 source px per texel); projection cannot add
   texels to a surface that was never filmed. A hall texture needs a real
   capture, which is outside this experiment.
9. **Palette behaviour on a projected sheet is untested.** #389 measured a
   palette proposal on existing sheets; a fused sheet has different statistics.
10. **Pixel density is not visual quality.** #386 showed a 204 rung that keeps
    97.6 % of the frame's Laplacian energy while holding 10.5 % explained
    detail; colour, banding and seam visibility are outside the metric.
11. **Agents cannot judge appearance.** Contact sheets and numbers are not
    operator approval.

## 12. Source-check log

External sources re-checked for this note on **2026-12-10 UTC** (direct fetch of
the file or API listed); claims inherited from #390/#391 are marked with their
note, which recorded the same check date.

| URL | Supports | Licence at check |
|---|---|---|
| https://pypi.org/pypi/pycolmap/4.2.1/json | cp312 manylinux wheel size 38,191,187 B; BSD classifier | BSD-3-Clause |
| https://github.com/colmap/colmap/releases/tag/4.2.1 | release exists; assets macOS arm64, Windows CUDA, Windows no-CUDA; **no Linux binary** | — |
| https://raw.githubusercontent.com/colmap/colmap/4.2.1/doc/cli.rst | `mesh_texturer` exists in 4.2.1 and produces a texture atlas | BSD-3-Clause (repo) |
| https://raw.githubusercontent.com/colmap/colmap/4.2.1/python/pycolmap/panorama.py | `PanoRenderType.SPHERICAL`/`PERSPECTIVE_OVERLAPPING`, default overlapping; 2:1 requirement | BSD-3-Clause |
| https://raw.githubusercontent.com/colmap/colmap/main/LICENSE | new BSD | BSD-3-Clause |
| https://raw.githubusercontent.com/nmoehrle/mvs-texturing/master/LICENSE.txt | BSD 3-Clause | BSD-3-Clause |
| https://raw.githubusercontent.com/cdcseacave/openMVS/master/LICENSE | GNU AGPL v3 | AGPL-3.0 |
| https://colmap.github.io/rigs.html | rig/frame model (checked in #390, 2026-12-10) | — |
| https://colmap.github.io/changelog.html | spherical mode is faster/less accurate than perspective (checked in #390) | — |
| https://download.hrz.tu-darmstadt.de/pub/FB20/GCC/paper/Waechter-2014-LTB.pdf | view-selection MRF, gradient data term, seam levelling (checked in #391) | authors' version |
| https://github.com/jpcy/xatlas | MIT charting/packing (checked in #391) | MIT |
| https://psx-spx.consoledev.net/graphicsprocessingunitgpu/ | 1 MiB VRAM, 1024×512 words, 256×256 page sizes, no bilinear filter (checked in #389/#391) | community reference |
| https://ffmpeg.org/ffmpeg-filters.html#v360 | `v360` reprojection filter (checked in #390); local FFmpeg 6.1.1 lists `v360` | LGPL/GPL build |

Internal measurements re-read for this note: `slot-canyon-loft-v2` and
`industrial-hall-loft-v1` `geometry_spec.json` station keys (the two dialects in
§4.1), `loft_mesh.gd` station fields, `general_loft_mesh.gd` contract, the #386
`ladder_common.py` metric functions and density audit, and the local tool
versions (COLMAP 3.10-dev CUDA, PyCOLMAP 0.6.1, FFmpeg 6.1.1 with `v360`).

## 13. Files

| File | Purpose |
|---|---|
| `docs/research/issue-392-capture-to-texture-plan.md` | this note |
| `godot_walk/evidence/2026-12-10-capture-to-texture-plan/REPORT.md` | stub pointing here |

No other file was created or modified. No capture, download, install, room,
catalog entry or frozen file was touched.
