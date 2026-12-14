# #407 — A dense surface for Cathedral registration and walking

2026-12-13 · Non-commercial research design · No new reconstruction or scores

**Go for a CPU test of the cached depth maps. No-go for a room replacement.**
First ask whether a wall supported by several separated cameras beats the
nearest of many overlapping sheets. Then measure how much of that gain survives
a 3,000-triangle export. Use the dense surface directly for visibility, colour
projection and the render mesh. Fit a simpler walkable envelope to it separately.
If the supported wall itself misses 5 cm, increasing the runtime polygon budget
cannot establish registration.

## Evidence and the decision boundary

The [#400 controls](../../godot_walk/evidence/2026-12-11-scorer-controls/REPORT.md)
detect a 0.05 m displacement on textured planes. That is a sensitivity check,
not a measured uncertainty bound on this scene. [#404](../../godot_walk/evidence/2026-12-12-mapanything-cathedral/REPORT.md)
used 20 joint predictions, triangulated at stride six, with 141,729 triangles.
These are historical results in provisional room units.

| Arm | Signed median / absolute median / absolute p95 (m) | Hits | ≤1 / ≤3 source px, all trials |
|---|---:|---:|---:|
| #400 raw loft, named wall | −0.1166 / 0.4464 / 1.1133 | 6,223 | 0.293% / 0.956% |
| #404 raw maps, radial wall, source triangles omitted for transfer | −0.1505 / 0.1690 / 0.4624 | 14,922 | 5.83% / 18.48% |

The loft's **radial** median is 0.5309 m. Use that like-for-like baseline.
The dense wall still misses by 3.4×. Its signed station medians run +0.16,
−0.01 and −0.21 m at 3–5.5, 5.5–8 and 10.5–13.4 m. Right/left absolute
medians are 0.181/0.096 m. Fusion can remove duplicate sheets but can preserve
this entire bias. The ring fit wanted 1.1907×. The widest passing ladder step
was 1.15× at 78.9°, with per-station fits reaching 125.6°. Repeating that
fit yielded 0.4582 m on named walls and only 0.45× G7 gain.

### Lock the test before tuning

- Pin the #400 hash split, camera IDs, projection, path, masks and trial list.
  Use only the complementary point IDs to select filters, spacing and priors.
  Exclude fit blocks 4–5 and 10–11 as well. Reserve the 2,375 wall labels
  (416 left, 1,959 right) for the frozen comparison. Retain historical labels
  even if an improved frame would change membership. Transform all geometry,
  cameras and labels together for any change of coordinates.
- Measure same-side nearest wall distance along the face normal pointing
  towards the path. Use the common radial cut (0.6–3 m, normal dot ≥0.6).
  Publish signed median, absolute median/p95 and unsupported counts. Keep
  unsupported labels as failures in the 5 cm fraction. Show named loft faces
  separately. Report side, station, elevation and triangulation bins including
  the empty 45–90° bin. The single floor label cannot validate a floor.
- For each consecutive observation pair along the path, both directions,
  cast from the undistorted source through **all** faces. Project the nearest
  positive hit into the target and compare with its observed pixel at source
  image resolution. Count ≤1 and ≤3 px over **all 15,374 trials**. Also give
  hits, median/p95 pixel error on finite projections, misses, out of view,
  wrong side, surface mismatch and |Zhit − Zlabel| > 0.5 m in the **target**
  camera per [#404 scorer](../../godot_walk/evidence/2026-12-12-mapanything-cathedral/scripts/score_surface.py).
  Flags overlap. Even with 97% hits, 9,560 hits fail depth order.
- Add a strict success column over the same denominator. Require ≤3 px,
  correct side and class, depth order, measured support, and agreement with
  the target z-buffer at the projected hit within the training depth tolerance.
  Check target observation rays against independent tracks or depth where
  available. Flag foreground obstruction, hit behind the observed wall and
  unknown visibility separately. Self-visibility alone cannot verify shape.
  Never discard a hard target or count an inferred patch as evidence.
- Replay #404 by omitting the source contribution **before** filtering and
  fusing each fold, including any support votes or profile fitting. Keep the
  full-map normal score separate. Joint inference and the fixed COLMAP solve
  already saw the images. This is a diagnostic, even with source omission.
  For independent confirmation hold out a contiguous station plus adjacent
  buffer frames before inference, calibration, fitting and baking. Localize
  test cameras against the training solve with disjoint localization tracks.
  Test both directions on the frozen subset whose endpoints are withheld.
  Rerun the raw comparator on that subset. If localization or transverse
  overlap fails, report insufficient evidence and recapture.

### Proposed gates for the experiments below

These are design choices beyond existing project gates. Compare paired trials
on the same population, with a fixed common-support score alongside all trials.
On a segment use its own baseline, never pooled percentages. Repeat on disjoint
training views and resample whole tracks by station, keeping directions together.

**Advance** only if absolute median falls and strict transfer rises beyond the
spread of repeat runs on both sides. Require no loss in absolute p95, either
pixel rate, ray coverage or populated high-angle transfer and fewer depth
failures per trial than the matched raw maps. Empty sides or unstable signs
mean inconclusive. This screen permits investigation of a partial gain.

**Geometry go** requires Advance on the frozen full replay and independent
test, absolute median ≤0.05 m on each wall, ≥50% of all labels per side
supported within 5 cm, p95 ≤0.15 m and depth failures ≤5% of all trials.
The tail and depth limits are proposed safeguards against a second wall
hidden by the median. Investigate any station with absolute signed median
above 5 cm before expanding. No assumed conversion between centimetres and
pixels. A short baseline can hide a severe depth error.

## Stage 0 — Check the adapter and the frame

1. Replay identity, textured plane at 0/2/5/10/20 cm offsets and block shuffle
   through the new ray and depth adapter. Require the #400 0.5 m baseline
   separated-view drop at 5 cm (0.929 → 0.334, ±0.01 per endpoint), high
   same-view recovery (≥0.85) and shuffle p95 <0.001. Reproduce the historical
   table to printed precision with the original controls before changing axes.
2. Undistort SIMPLE_RADIAL once (k1 0.01179). Record masks, pixel centres,
   crop and K from 1920×1080 through 518×294 and back. Require ≤0.1 px p95
   difference from the reference projection including edge bins, distinct
   from the 1.47 px p95 residual against observations. For OpenCV world to
   camera use C = −Rᵀt, up = Rᵀ(0,−1,0), X = C + Rᵀ Z K⁻¹[u,v,1]ᵀ.
   Convert range to Z using the unit ray's z component. Give MapAnything
   camera-to-world matrices, K and nonmetric scale. Explicitly select
   [#405 OpenCV](../../godot_walk/evidence/2026-12-12-vggt-convention-audit/REPORT.md)
   for VGGT. Its helper defaults to legacy.
3. Compare returned and supplied poses. #404 saw 3.88× and 7.12° re-anchoring.
   The direct predicted-to-bridge similarity was 3.981× with 0.041 m centre
   RMS. Never multiply these two scales. Transform points and centres once,
   rotate normals and scale Z once. Check transformed points against returned
   depth unprojection. Compare centre-only alignment against one robust Sim(3)
   constrained by training landmarks across sides and heights and mean camera
   up checked against walls/overhangs. A straight path cannot fix roll.
   [#401](../../godot_walk/evidence/2026-12-11-gravity-reference/REPORT.md)
   separated the transpose bug from residual roll. Its 0.0761 m uses a
   different held-out set and cannot replace the #400 score.
4. Split anchors in half. Stop if either transform moves typical wall points
   by >0.025 m relative to the other, or rotations drift systematically by
   frame. Require Advance for a claimed alignment gain. Keep scale provisional,
   report error/width too, and require a measured length plus a separate check
   distance before physical acceptance. Add lateral viewpoints if unstable.

## Stage 1 — Isolate sampling, support and fusion

Start with the existing #404 point_maps.npz, masked Z, confidence, poses and K.
Use one overlap segment, four sharp training views with transverse separation,
and paired controls. Freeze the following initial settings on training data.

1. Compare stride six to native depth-grid triangles on the crop via a BVH.
   Reject invalid corners, edges >0.30 m and depth jumps beyond the local
   smooth-plane prediction. Use identical cameras and rays. If only finer
   sampling passes Advance, keep it as the reference for subsequent tests.
2. Rank confidence within view and depth band, initially dropping the bottom
   fifth. Reject invalid, grazing and discontinuity pixels. Reproject each
   surviving sample to neighbours and require a second distinct viewpoint
   (initially ≥3° parallax), round trip ≤2 native pixels and axial agreement
   within twice the training median absolute deviation, clamped to 2–5 cm.
   Test masks alone before fusion. A closer neighbour surface may occlude
   the point. A point in observed free space is a contradiction. Record both,
   cap votes from adjacent near-duplicate views and inspect discarded area.
3. Integrate supported samples in a sparse projective TSDF. Begin at 2 cm
   voxels and 6 cm truncation. Accumulate clipped (observed Z − voxel Z)
   divided by truncation, weighted by confidence rank and incidence cosine.
   Skip voxels behind the band, leave unknown cells empty and track distinct
   cameras and free-space conflicts. Extract zero crossings only in supported
   cells. Keep per-face source IDs, spread, normals and support masks.
   Compare 1 cm / 3 cm truncation on the crop only if detail was lost.
   [Weighted distance fusion](https://graphics.stanford.edu/papers/volrange/)
4. Score each change separately. If filtering trades misses for precision
   and fails Advance, retain the unfiltered baseline. If all arms keep the
   station bias, go to a training-only shape correction or model comparison
   before atlas work. Do not tune truncation on the reserved tracks.

| Contingency on the identical crop | Reason to test and rejection criterion |
|---|---|
| Depth-grid mesh | Cheapest control, preserves edges. Reject double sheets or unstable first hits under view removal. |
| Poisson / screened Poisson | Orient normals toward observed free space. Compare zero and positive point interpolation weight. Trim low-density and unsupported faces. Reject closure across portals or invented backs even if smoother. |
| Alpha shape | Sweep radius around local sample spacing on a small patch. Reject fragmented sparse walls or bridges across gaps. Uneven density makes one global radius risky. |

Use the same Advance gate for alternatives. See [surface reconstruction and
density trimming](https://www.open3d.org/docs/release/tutorial/geometry/surface_reconstruction.html)
and [screening weight](https://github.com/mkazhdan/PoissonRecon).

## Stage 2 — Fit collision and retain visible relief

- Fit left and right distances independently on a gravity-aligned station
  lattice. Begin at 0.5 m longitudinal spacing with floor, ankle, waist,
  shoulder and upper knots plus extra knots at changes in slope. Use section
  arc through overhangs where height ceases to be single-valued. Minimize
  confidence-weighted Huber point-to-plane residuals plus second differences
  along and across stations and a prior toward the legal loft in weak cells.
  For systematic error, test a smooth signed displacement field learned from
  complementary sparse tracks against the dense surface, bounded by training
  uncertainty. Compare corrected and unchanged surfaces via Advance. Never
  interpolate the reported station medians as corrections.
- Start from the legal envelope. Backtrack each fit update until it passes
  [G4](../../godot_walk/evidence/2026-12-12-mapanything-cathedral/scripts/gates.py).
  Require ≤3,000 triangles including floor, minimum area >10⁻⁸ m², zero
  near-180° pairs, maximum **wall** dihedral ≤80° and minimum half-waist
  minus 0.30 m **positive**. The 0.30 m is capsule radius. Also sweep the full
  player capsule along and across the route, check headroom, steps, winding,
  intersections, portal continuity and snagging. Reject penetrations or
  invisible barriers. Independently verify floor and scale before a walk.
- Keep dense geometry offline. Compare constrained quadric edge collapse at
  12k, 6k and final budget with same-count spatial clustering. Protect portal,
  floor contact, ridge, UV and support boundaries. Reject flips and evaluate
  first-hit drift after every reduction. Use flat facets and deliberate creases
  for PSX styling. [Quadric and clustering methods](https://www.open3d.org/docs/release/tutorial/geometry/mesh.html)
- Conservatively budget 2,400 render and 600 collision triangles combined,
  including fills and floor. For example 20 spans × 15 section edges × 2
  triangles uses all 600. Reallocate under 3,000 if needed. Apply G4 to each
  applicable mesh and record combined count. Compare a shared mesh if the
  split cannot fit. No implicit runtime exception for the dense reference.
  Require Geometry go on the final render, ≤1 percentage point strict loss
  versus dense, and ≤5 cm maximum render/proxy separation in player reach.
  Score the proxy too. Reject any visually open but blocked passage.
- Treat the brief's ~30% unseen wall as an area estimate. Measure area by
  side and station after visibility tests, independently of ray hit rate.
  Stitch overlapping chunks using shared boundary vertices and halo samples.
  Bridge only tiny bounded holes (≤2 voxels) with consistent normals and no
  free-space contradiction. Mark every fill synthetic. For larger gaps use
  a labelled prior surface and neutral material for preview, preserve known
  openings and block unverified routes from admission. Recapture critical gaps.

## Stage 3 — Register colour to the exported mesh

Freeze geometry and cameras. Rasterize dense and final depth per training
camera. Back-project each output texel by barycentric position on the final
face, project to the source and require front-facing visibility and agreement
with both depth buffers. Reject silhouettes and unsupported areas. If a camera
refit is needed, test training-only pose refinement against frozen poses and
repeat Geometry go. Never warp images to match evaluation pixels.

Preserve [#395](../../godot_walk/evidence/2026-12-10-unique-uv-layout/REPORT.md)
with disjoint left/right U halves, longitudinal arc in U and accumulated
section arc from the floor in V. Transfer station coordinates to nearby
same-side faces. Split folds into non-overlapping islands inside that half.
Test UV orientation, overlap, per-axis stretch and island gutters through mip
levels. Start at #404's 3520×384 for comparison, shrink to measured support.
No mirrored source reuse. Require G5 ≥1 unique source pixel per output texel
on each axis and incidence cosine ≥0.25 per sampled face. Report area by
rejection reason. [#397](../../godot_walk/evidence/2026-12-11-fusion-followup/REPORT.md)
found 30.7% unseen wall but 61.4% masked after density and angle cuts.
Require no loss of sampled area against the matched control.

Choose sharp, near-normal, well-sampled views per patch with adjacency costs,
level exposure on overlaps and feather only consistent borders. Compare seam
energy with matched interior edges before and after levelling. Reject rising
seam energy or lost held-out detail. Dilate gutters within each island only.
See [Let There Be Color!](https://github.com/nmoehrle/mvs-texturing).
Run the [#392](issue-392-capture-to-texture-plan.md) appearance checks before
palette or compositor changes. First require [#398 oracle](../../godot_walk/evidence/2026-12-11-mesh-colmap-alignment/REPORT.md) explained fraction ≥0.20
as a sensitivity screen, then on the six held-out frames require G7 median
high-frequency explained gain ≥2× single-view and energy ratio 0.8–1.3.
Exclude the test image from geometry and colour selection for independent
confirmation. Same-view or sheet-space gains cannot pass. Review palette,
seams and a G9 operator walk separately.

## Fallback experiments and resource limits

Follow [#403](issue-403-open-replications.md) on the same four-view split,
undistortion, masks, scale protocol, fusion and scorer. Run one model at a
time only if already local and licensed. Require Advance over matched
[MapAnything](https://github.com/facebookresearch/map-anything) before expansion.

- [Pi3X](https://github.com/yyfz/Pi3) first with poses and K, then add valid
  training-only depth prompts to isolate anchoring. Check returned poses.
- [VGGT-Omega](https://github.com/facebookresearch/vggt-omega) as an RGB-only
  control. Unproject depth with predicted K and poses, align once and report
  camera drift separately from wall error.
- [MoGe-2](https://github.com/microsoft/MoGe) per image as a monocular check
  on relief. Compare predicted intrinsics to known K and test one train-set
  scale with fixed cameras. Reject framewise scale drift.
- Compare cross-model agreement masking against a weighted median of aligned
  Z on common rays. Normalize confidence ranks within model, abstain beyond
  the training tolerance and report lost area. Correlated predictions never
  count as independent views. Stop if no arm passes. Seek lateral, floor and
  reverse-side coverage with measured anchors.

**Keep #346 active.** #404 overrode the 32 GiB available RAM gate at 16.07 GiB
including reclaimable ARC. Its streamed loader peaked at 5.71 GiB host RSS
and 6,171 MiB GPU memory (6.03 GiB, budget at least the brief's 6.2 GiB), with 3.0 s
forward for 20 frames and 13.6 s end to end. These exclude later fusion costs.
Require ≥32 GiB including reclaimable ARC and ≥8 GiB free VRAM before inference,
one project GPU process, local cached dependencies only and no override.
Defer if busy. Stream tensors into empty storage, test four views first,
unload before meshing and recheck before scaling. Tile volumes with truncation
halos, process source folds serially and bound BVH size by crop. Log peak RSS,
device use, swap and timing by stage. Abort our run on sustained swap growth,
<4 GiB available host memory or <1 GiB free VRAM. Never evict other jobs.

**Decision.** Proceed through cheap controls and cached fusion only while
resources permit. A passing wall test authorizes export experiments. Require
independent wall, floor, physical scale, visibility, G4/G5/G7 and operator
checks together for a walkable candidate. Keep registration, scale and
operator approval false and all library assets unchanged.

All external links above were accessed 2026-12-13 UTC.
