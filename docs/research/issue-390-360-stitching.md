# #390 — Multi-panorama stitching and spherical SfM for caves and rooms

Research only · Non-commercial use · **All external sources checked 2026-12-10 UTC.**
Repository links point to recorded runs. Capture settings and pilot gates below
are proposed choices. No reconstruction, model inference, capture, downloads of
assets or software, or installs were performed for this issue.

## Decision

Start with a measured, well-lit corridor. Compare COLMAP's overlapping
perspective rig, native spherical mode, and a forward-only perspective control
on the **same translated stations**. The rig is the first candidate for loft
geometry because it constrains virtual viewing directions and produces
perspective views for a dense stereo follow-up. OpenSfM is an independent
spherical solver to try if the first comparison leaves a solver-specific
question. Defer the dark-cave take until the corridor dimensions check out.
[COLMAP rigs](https://colmap.github.io/rigs.html) ·
[OpenSfM spherical geometry](https://opensfm.org/docs/geometry.html)

A camera stitcher combines lens images into one panorama per station.
Structure from motion (SfM) uses feature tracks **between camera centres**
to triangulate geometry. Six virtual cube faces from one panorama share a
centre. They add viewing directions and zero stereo baseline. A single
sphere or turn-in-place can test projection or appearance. A room
measurement needs translated centres and observed surfaces across them.
[COLMAP rigs and frames](https://github.com/colmap/colmap/blob/main/doc/concepts.rst)
· [ORBIT reconstruction](https://openaccess.thecvf.com/content/CVPR2026/papers/Sabour_ORBIT_Benchmarking_SfM_in_the_Wild_with_360deg_Video_CVPR_2026_paper.pdf#page=4)

## What failed in the repo

| Evidence | Observed result and consequence |
|---|---|
| [#340 focal-prior pilot](../../godot_walk/evidence/2026-12-04-depthpro-colmap/REPORT.md) | Both strict corridor arms typically registered two views. Relaxing initialization produced clip-dependent results. The focal prior helped corridor T and hurt the corner under relaxed thresholds. The local GLOMAP binary also crashed loading COLMAP 3.10 output in this pilot. Treat that as a separate environment failure. |
| [#351 matched routes](../../godot_walk/evidence/2026-12-06-dual-route/REPORT-349b.md) · [#353 summary](../../godot_walk/evidence/2026-12-06-dual-route/REPORT.md) | Sequential/exhaustive registered 2/20 vs 2/20 (corner), 13/20 vs 2/20 (straight), and 20/20 vs 20/20 (cross). Only the cross COLMAP arms cleared the 80% training guard. They produced 2,184 and 2,344 sparse points and both trained splats. Exhaustive pairing did not reliably improve the view graph. |
| [#352 Godot carry](../../godot_walk/evidence/2026-12-06-splat-godot/REPORT.md) · [#356 diagnosis](../../godot_walk/evidence/2026-12-07-collision-proposals/PROPOSALS.md) · [#357 replay](../../godot_walk/evidence/2026-12-07-collision-replay/REPORT.md) · [#368 shell generality](../../godot_walk/evidence/2026-12-07-shell-generality/REPORT.md) | The two cross routes aligned under a declared 2.40 m clearance and loaded visually. Both had 0/20 free, 0/20 occupied in-grid and **20/20 outside** at chest and floor heights. The octree returned solid outside bounds, producing 0% walkway and a misleading 100% floor score. #357 fixed a separate transposed collider basis on the FreeView route. #368 confirmed fixed #352 staging restored the spawn ray hit, but the authored shells still failed room fill and depended heavily on a camera-path band extending into unobserved space. More matching or carving the same grid would leave this coverage problem. |
| [#355 full-extent run](../../godot_walk/evidence/2026-12-07-vggt-full/REPORT.md) · [#357 replay](../../godot_walk/evidence/2026-12-07-collision-replay/REPORT.md) | On two synthetic 1080p chevron captures with 15 m travel and 20 sampled views, both COLMAP matchers registered 2/20 on each clip. The first clip had 139 verified pairs, and a separate correct pinhole-focal check did not help. The mapper found no good seed for remaining images. The run attributed this to ambiguous matches on repetitive wallpaper. VGGT posed all frames, but the straight-corridor floor/ceiling fit landed about 5 m above the path. The cross routes reached collision with 3/20 outside at both heights. The FreeView spawn offset was the staging bug. Registration, alignment and coverage each need a gate. |
| [#376 measurement](../../godot_walk/evidence/2026-12-09-vggt-measure-openworld/REPORT.md) | The continuous 720p Antelope Canyon segment at 31.4–41.0 s produced two disjoint 20-frame samples. Waist-profile correlation was 0.999 with 1.7% worst paired difference. A declared 1.6 m eye height gave about ±13% metric uncertainty before global drift. The rim was out of frame and the visible wall height was a lower bound. An earlier sample crossed the 41.21 s edit and broke overlap. Agreement shows repeatability within one take and model. |
| [#382 panorama depth](issue-382-panorama-depth-hunyuanworld.md) · [#384 MoGe test](../../godot_walk/evidence/2026-12-09-moge-panorama-depth/REPORT.md) · [#386 resolution ladder](../../godot_walk/evidence/2026-12-10-resolution-ladder/REPORT.md) | #384 misread the vertical profile using single-view depth from a generated panorama. Its result does not test triangulation from real translated observations. #386 traced texture loss to crop and UV stretch (42.5 horizontal source px/m in the canyon crop versus 108.8 output texels/m). Judge actual wall, floor and ceiling detail after reprojection and cropping. The ladder measured texture. Pose registration remains untested. |

The default [pose wrapper](../../scripts/splat_pipeline/pose_colmap.sh) runs
COLMAP feature processing and external GLOMAP. The #351 controls used a
separate PyCOLMAP caller. The [#357 fixtures](../../scripts/splat_pipeline/fixtures/collision_replay)
preserve the camera and voxel inputs. The search found the
[#388 research](issue-388-cave-mapping.md#3-route-b--multi-panorama-triangulation-and-360-sfm)
and generated panorama work, but no committed translated 360 SfM run that
would establish what happened in the attempt the operator recalls.

For #352, the backend generated the collision volume from the splat with
exterior fill and one spawn-derived carve seed. The whole camera path was
used afterward for scoring. That architecture could seal and carve one
pocket while omitting the filmed route. The saved octrees establish the
coverage loss, but do not identify which of cluster filtering, exterior
sealing or seed reachability caused the missing footprint. The panorama
experiment should report observed surface coverage before any authored
walkway or collision generation. [#356 backend diagnosis](../../godot_walk/evidence/2026-12-07-collision-proposals/PROPOSALS.md)
· [Collision generation code](../../scripts/splat_pipeline/generate_collision.py)

## Candidate pipelines and evidence

| Candidate | Support, licence and practical fit |
|---|---|
| **COLMAP native spherical** | Native equirectangular arrived in 4.1.0. The stable 4.2.1 tagged example verifies the current interface. The spherical mode uses one equirectangular camera per panorama with fixed spherical intrinsics. The upstream changelog describes it as generally faster and less accurate than perspective rendering. That is upstream guidance without a cave-specific result. Physical stitch artifacts remain in both modes. CPU sparse mode is available. BSD-3-Clause. [Release](https://github.com/colmap/colmap/releases/tag/4.2.1) · [Changelog](https://colmap.github.io/changelog.html) · [Tagged implementation](https://raw.githubusercontent.com/colmap/colmap/4.2.1/python/pycolmap/panorama.py) · [Licence](https://github.com/colmap/colmap/blob/4.2.1/COPYING.txt) |
| **COLMAP virtual perspective rig** | The tagged default renders 12 pinhole crops (4 yaws × 3 pitches), applies masks and verifies matches using rig constraints. Its non-overlapping preset has four horizon views and omits the zenith and nadir. Keep the overlapping preset for the pilot, and inspect what floor and ceiling pixels actually survive masking. Retain rig/frame associations and the perspective reconstruction for later stereo. The tagged CLI offers CPU feature processing and incremental/global mapping. Crops increase feature work. [Rig guide](https://colmap.github.io/rigs.html) · [Tagged implementation](https://raw.githubusercontent.com/colmap/colmap/4.2.1/python/pycolmap/panorama.py) · [Tagged CLI](https://raw.githubusercontent.com/colmap/colmap/4.2.1/python/examples/panorama_sfm.py) |
| **OpenSfM spherical** | BSD-style Mapillary code. Supply GPano projection metadata or override the projection in camera_models_overrides.json. The batch reconstruction JSON contains cameras, poses and sparse points. The project documents undistortion and depth maps as later stages. Try CPU sparse on the same stations as an independent check. No checked local peak RAM, dense coverage or cave comparison. [Usage](https://opensfm.org/docs/using.html) · [Outputs](https://github.com/mapillary/OpenSfM/blob/main/doc/source/dataset.rst) · [Licence](https://github.com/mapillary/OpenSfM/blob/main/LICENSE) |
| **stella_vslam (OpenVSLAM lineage)** | Equirectangular video, ORB vocabulary and saved map are documented. The project declares BSD-2-Clause with dependency exceptions and has an upstream lineage dispute on record. Use as a CPU-oriented sequential tracking and loop-closure comparison. Verify closures against identifiable features and independent checkpoints. A sparse tracking map still needs a dense geometry stage. Cave reliability and local compute are unmeasured. [Repository and licences](https://github.com/stella-cv/stella_vslam) · [Lineage discussion](https://github.com/stella-cv/stella_vslam/issues/249) · [Video tutorial](https://stella-cv.readthedocs.io/en/stable/simple_tutorial.html) |
| **ORB-SLAM3** | GPLv3 upstream supports pinhole and fisheye, including stereo and visual-inertial configurations. Consider it with calibrated synchronized raw lens streams, suitable overlap and a verified sensor setup. A stitched 2:1 MP4 falls outside the documented camera models. Use it for tracking with a separate dense stage. No equirectangular fork is selected and no local timing is known. [Supported sensors](https://github.com/UZ-SLAMLab/ORB_SLAM3) · [Licence](https://github.com/UZ-SLAMLab/ORB_SLAM3/blob/master/LICENSE) |
| **Meshroom / AliceVision and OpenMVG** | AliceVision's MPL-2.0 Split360Images node makes overlapping perspective crops or splits dual-fisheye input. Verify rig grouping in any downstream graph. OpenMVG (MPL-2.0) separately documents spherical SfM and cubic perspective export to OpenMVS. Both are candidates for CPU sparse experiments. Dense GPU fit and cave robustness are unknown. [Meshroom node](https://meshroom-manual.readthedocs.io/en/latest/node-reference/Split360Images.html) · [AliceVision](https://github.com/alicevision/AliceVision) · [OpenMVG](https://github.com/openMVG/openMVG) · [Spherical example](https://github.com/openMVG/Image_datasets/blob/main/360_dataset/README.md) |
| **Insta360-oriented capture and reprojection** | Use an already available vendor Studio's 360 export, and retain native files, timestamps and stitch/stabilization settings. Studio is proprietary. Process locally. FFmpeg v360 reprojects a stitched sphere into perspective/cubemap views. Camera-specific stitching and calibration are separate. Community tools 360extractor and the LichtFeld pre-SfM plugin are leads. Review the selected revision's licence and test device calibration before installing either. [Studio export](https://onlinemanual.insta360.com/studio/en-us/operation-guide/file-management/file-export-instructions) · [FFmpeg projection](https://ffmpeg.org/ffmpeg-filters.html#v360) · [360extractor](https://github.com/Ladypoly/360extractor) · [LichtFeld plugin](https://github.com/egmontmayer/lichtfeld-360-plugin-pre-sfm) |

ORBIT/ORBIT++ used panoramic tracking with a perspective rig to establish
reference trajectories and benchmarked SfM on **reprojected perspective
clips**. The authors identify dim, low-contrast and low-texture scenes as
challenges. The selected reference trajectories show that the panoramic
workflow can work. The benchmark estimates pose recovery on the derived clips. The reference workflow’s end-to-end success rate on candidate 360 captures remains unknown. OmniPhotos also
demonstrates short translated circular captures with a consumer camera and
sparse reconstruction for a rendering proxy. Neither supplies a
dark-cave/chevron success rate, metric cross-section validation for our
rooms, or local VRAM data. [ORBIT project](https://orbit-sfm.github.io/) ·
[ORBIT++](https://arxiv.org/abs/2608.22039) ·
[ORBIT challenges](https://openaccess.thecvf.com/content/CVPR2026/papers/Sabour_ORBIT_Benchmarking_SfM_in_the_Wild_with_360deg_Video_CVPR_2026_paper.pdf#page=6)
· [OmniPhotos paper and capture](https://richardt.name/publications/omniphotos/)

A Gruta de las Maravillas case study documents camera rotation, exposure
and illumination control, and assembling equirectangular stations into a
cave virtual tour. That is direct evidence of in-cave image stitching.
The report evaluates the viewing experience and leaves registration
accuracy, overlap for triangulation and original-image reuse terms open.
[Gruta de las Maravillas capture case study](https://www.cuevasturisticas.es/documentos-ap/cuevatur/ActasCUEVATUR2022Pulp_compressed_compressed.pdf#page=276)

## Learned geometry and splats

- **Stock VGGT.** The documented model predicts perspective intrinsics,
  poses, depth and point maps. Supplying equirectangular pixels to its
  ordinary image-list inference would associate them with the wrong rays.
  Render six square perspective faces (four horizontal, up and down) with
  known orientations and shared centre. For 90° faces, add overlap if
  comparing face-to-face depth. Run selected faces as perspective images
  and hold the SfM rig poses fixed for fusion, or explicitly fit one station
  pose with the known face rotations and centres. Vanilla VGGT's input list
  does not enforce these constraints. Check depth agreement in overlapping
  rays and fit any per-window similarity using multiple shared observations.
  Twenty stations would produce 120 cube faces, well beyond the local
  20-image run. The project distinguishes its original non-commercial
  checkpoint from a newer separately licensed checkpoint. [VGGT model,
  interface and terms](https://github.com/facebookresearch/vggt) ·
  [Virtual camera geometry](https://raw.githubusercontent.com/colmap/colmap/4.2.1/python/pycolmap/panorama.py)
- **PanoVGGT.** Native equirectangular input, poses, dense radial depth
  and points. Code and weights are MIT. Authors show an outdoor
  cathedral-square example from five panoramas and a longer route with
  overlapping windows. Their quantitative paper uses the first-stage
  checkpoint, while the recommended download is the second-stage model.
  Use radial depth as range along a unit ray. Cave accuracy, metric
  scale and local memory remain open. [Paper](https://arxiv.org/abs/2603.17571)
  · [Code and demos](https://github.com/YijingGuo-June/PanoVGGT) ·
  [Model card](https://huggingface.co/YijingGuo/PanoVGGT)
- **3DGS.** Rig SfM can feed perspective crops and points into a conventional
  trainer, as in the repo's existing Splatfacto workflow. The Inria
  implementation permits research/evaluation and lists 24 GB for
  reference-quality training. The smaller #355 Splatfacto jobs peaked at
  2.2–2.3 GiB on their particular inputs. PanoSplatt3R predicts novel views
  from unposed panorama pairs, PanSplat has MIT code, and Seam360GS
  models dual-fisheye stitching/calibration artifacts for rendering.
  Their results leave station dimensions and collision coverage unverified.
  Check weights and rasterizer terms separately before a later rendering
  experiment. [Inria implementation and terms](https://github.com/graphdeco-inria/gaussian-splatting)
  · [PanoSplatt3R](https://openaccess.thecvf.com/content/ICCV2025/papers/Ren_PanoSplatt3R_Leveraging_Perspective_Pretraining_for_Generalized_Unposed_Wide-Baseline_Panorama_Reconstruction_ICCV_2025_paper.pdf)
  · [PanSplat](https://github.com/eacsai/PanSplat) ·
  [PanSplat licence](https://github.com/eacsai/PanSplat/blob/main/LICENSE) ·
  [Seam360GS](https://arxiv.org/abs/2508.20080) · [#355 resource receipt](../../godot_walk/evidence/2026-12-07-vggt-full/REPORT.md#routes-on-the-same-frames)

**Shared 12 GB GPU.** Run sparse first on CPU and record time and peak RSS.
MVS is a separate, serial job with bounded perspective image size and
source-view count, subject to a fresh free-VRAM check and peak logging.
#355 VGGT export reached 10,568 MiB process memory and #376's 20-frame
bf16 dense export reached 11,441 MiB, leaving little room for sharing or
multiplying views. PanoVGGT's 3.94 GB checkpoint size is a transfer size.
Its local peak VRAM is unknown. [COLMAP MVS resource guidance](https://colmap.github.io/faq.html?highlight=sift)
· [PanoVGGT checkpoint metadata](https://huggingface.co/YijingGuo/PanoVGGT/blob/main/model.pt)
· [#376 resource receipt](../../godot_walk/evidence/2026-12-09-vggt-measure-openworld/REPORT.md#2-step-1--sampling-vggt-resource-guard)

## Capture protocol and failure checks

The following settings are starting points for the pilot. Judge overlap by
whether identifiable stationary features on **both walls**, floor and
ceiling persist across several stations with visible viewpoint change.
Whole-sphere overlap as an angular percentage can conceal off-screen,
occluded, dark or featureless surfaces. Where stereo evidence is thin,
retain that status downstream. [COLMAP acquisition guidance](https://colmap.github.io/tutorial.html)
· [ORBIT challenges](https://openaccess.thecvf.com/content/CVPR2026/papers/Sabour_ORBIT_Benchmarking_SfM_in_the_Wild_with_360deg_Video_CVPR_2026_paper.pdf#page=6)

- **Stations and overlap.** Start around 0.4–0.6 m apart in a short
  room-scale corridor, with a few diagonal offsets or a shallow turn.
  Keep the camera around 1.4–1.6 m high, measure its optical-centre
  height where used as a check, and keep a level reference. Add a few
  laterally displaced return stations around the turn and a revisit to
  the starting mark. Keep the station log even if the solver drops
  views. If there are gaps around corners, add intermediate stations.
  If adjacent stations yield very little triangulation angle, include
  farther-apart views of the same features. For a conventional camera,
  an already available Hugin setup can stitch overlapped photos from
  one tripod location using rotation about the lens entrance pupil.
  Repeat that process at translated positions. A camera sweep during a
  walking take is a poor input for a single-centre stitch.
  [Hugin capture geometry](https://hugin.sourceforge.io/docs/manual/Parallax.html)
  · [COLMAP acquisition guidance](https://colmap.github.io/tutorial.html)
- **Light and texture.** Prefer stationary photos with consistent light,
  a fixed lens mode and locked exposure and white balance where possible.
  With continuous video, move slowly, extract sharp frames by travelled
  distance when possible, and avoid edits, zoom and changing stabilization
  crops. In a future dark test, use steady diffuse illumination and avoid
  moving hot spots across the walls. Keep both lenses away from nearby
  obstructions where possible. Textureless surfaces can leave holes even
  with a good pose solution. Repeated motifs can produce verified but
  physically wrong matches. Use distinctive fixed structure, and document
  any temporary features introduced on a permitted test site. Mask moving
  people, rig/tripod, sky and bad seam regions consistently where supported,
  retaining support near floor and ceiling. If views still show doubled
  surface edges or inconsistent extrinsics, capture again with a different
  seam orientation or later test calibrated raw lenses. [COLMAP matching
  guidance](https://colmap.github.io/faq.html) · [ORBIT challenges](https://openaccess.thecvf.com/content/CVPR2026/papers/Sabour_ORBIT_Benchmarking_SfM_in_the_Wild_with_360deg_Video_CVPR_2026_paper.pdf#page=6)
  · [Dual-fisheye seam model](https://arxiv.org/abs/2508.20080)
- **Drift and false closure.** Report same-station revisit error and look
  for jumps, reflected routes, false cross-corridor links, connected
  components and rings with weak view support. Confirm closure with visible
  landmarks near the revisit and independently measured geometry. Compare
  closure-off/on where the solver exposes it, and audit end-to-start
  consistency even when adding loop edges improves the residual.
  [stella_vslam configuration](https://stella-cv.readthedocs.io/en/stable/parameters.html)
  · [COLMAP rig matching implementation](https://raw.githubusercontent.com/colmap/colmap/4.2.1/python/pycolmap/panorama.py)

### Metric anchors

For a central camera and monocular SfM, fit scale with a taped straight-line
distance between two identified camera-centre positions, or between two
reconstructed targets. Scale in m/unit equals the measured distance divided
by the reconstructed distance. Use the actual optical-centre baseline, with
height and floor offsets accounted for. A known vertical direction or plumb
reference and a floor origin set orientation and elevation separately. With
several reliable controls in a suitable configuration, fit a single similarity
transform and inspect each residual. Tape a second independent distance and
width/ceiling checks at several stations and hold those out of the fit. A
true calibrated stereo baseline is another possible metric reference with
usable raw views and correspondences. Virtual rig faces share one centre.
Height above a verified floor is a secondary scale check. Assumed eye
height, model-predicted depth, compass and gravity alone give no independent
metric validation. Keep unanchored runs in arbitrary units with
`scale_calibrated=false`. A good scale at one end still permits local
distortion and drift. [COLMAP similarity registration](https://colmap.github.io/faq.html#geo-registration)
· [Rig geometry](https://github.com/colmap/colmap/blob/main/doc/concepts.rst)
· [Stereo/visual-inertial interfaces](https://github.com/UZ-SLAMLab/ORB_SLAM3)
· [#376 declared-scale limits](../../godot_walk/evidence/2026-12-09-vggt-measure-openworld/REPORT.md#31-scale)

## From poses and geometry to the #378–#385 loft

1. **Import and align.** Read the COLMAP sparse model with rig/frame
   associations, or OpenSfM reconstruction JSON. Join one pose per
   panorama to the original station index and timestamp, preserving
   gaps and model component IDs. COLMAP image poses are world-to-camera,
   so the image centre is `-Rᵀt`. Use the rig reference pose and explicit
   sensor transforms for virtual crops. Transform the cloud and poses
   together to Godot Y-up metric coordinates, applying the same
   anchored similarity, axis conventions and floor origin. Check the
   transform on an asymmetric fixture before staging. [COLMAP output
   format](https://github.com/colmap/colmap/blob/main/doc/format.rst) ·
   [OpenSfM dataset format](https://github.com/mapillary/OpenSfM/blob/main/doc/source/dataset.rst)
   · [#357 transform diagnosis](../../godot_walk/evidence/2026-12-07-collision-replay/REPORT.md#mechanism)
2. **Measure surfaces and the path.** Use sparse landmarks for track
   inspection, anchors and approximate layout. Slice a dense fused
   point cloud or verified depth samples where sparse landmarks leave
   gaps. Sort along the intended route, keep return views as evidence for
   the same surface rather than duplicate traversable stations, and
   resample by arc length with turns preserved. Project the path onto the
   observed floor and compute the lateral axis from the local path tangent.
   Slice a thin band perpendicular to the route, require support on both
   sides from distinct stations, and measure left/right wall offsets at
   waist height. Derive local ceiling height above the local floor only
   where overhead geometry is observed. Masks and confidence are useful,
   but still record track support, coverage, depth disagreement, occlusion,
   and scale uncertainty. Label unknown floor or overhead as unknown.
   A visible rim lower bound, confirmed open sky, and an unobserved ceiling
   are different states. [Existing width and ceiling probes](../../godot_walk/scripts/vggt_scene_geometry.py)
   · [#388 loft bridge notes](issue-388-cave-mapping.md#8-what-plugs-into-the-generator-and-what-does-not)
3. **Write the existing contract.** For the generic loft, write XZ
   `position` or `path_position_m`, tangent heading where the producer
   records it, `waist_half_width_m = (left_distance + right_distance) / 2`,
   and finite floor-relative `ceiling_height_m` for a witnessed closed ring.
   Preserve left/right independently in measurement evidence. The current
   ring is symmetric, so either centre it between the measured walls and
   check the camera route remains clear, or reject strongly asymmetric
   sections pending an explicit profile extension. The generic hall
   producer's ceiling is authored (4.5 m), and the generic builder
   closes the top. Use the canyon profile for open slots, or a future
   parameterized open ring. A variable-floor conduit may need an elevation
   extension because the present generic profile sweeps a flat floor.
   Reuse the authored mesh/collider and validate unsupported areas,
   clearances, turns and as-built traversal independently of the source
   path. The local examples target 3,000 triangles and avoid over-sampling
   tight bends. [#388 station contract](issue-388-cave-mapping.md#1-what-the-378385-generator-actually-takes)
   · [#383 station producer](../../godot_walk/evidence/2026-12-09-measured-loft-generalize/scripts/generate_general_loft_spec.py)
   · [#385 canyon loft](../../godot_walk/evidence/2026-12-09-canyon-fix-v2/REPORT.md)

The missing bridge is a panorama-aware importer and geometry exporter:
pose/rig normalization, metric alignment, sparse/dense surface ingestion in
the same frame, path-aware slicing with supported/unknown status, and a
station writer with anchor and uncertainty receipts. The existing VGGT
measurement functions and loft spec producer are reuse candidates. Their
inputs and assumptions need adaptation and a fixture round-trip. A passing
pose count, attractive splat, or camera-path band alone carries no evidence
that a specific wall, ceiling or walkable floor was measured.

## Inputs we could obtain

| Input | Licence, usefulness and limitations |
|---|---|
| **Own local corridor take** | Best first input. Obtain operator permission for capture and local research use, use an empty space with no personal data, and record dimensions independently. Existing equipment and software can make this a zero-network test. No particular camera is assumed available. If an installed tool can render a read-only room fixture at known translated poses, a synthetic sphere sequence is a zero-network control for projection, scale and import. It omits physical stitching and low light. |
| **Existing Antelope 720p and library 1080p clips** | Keep Antelope 31.4–41.0 s as the flat translated geometry control. #386 records 1080p Cathedral Gorge (CC BY-SA 4.0) and Beelitz Hospital (CC BY 4.0) as texture inputs. Inspect motion and coverage before using either for SfM, and use the #355 synthetic chevron clips as historical failure controls. Current repo evidence does not identify those clips as full spheres. Treat any verified flat clip as calibrated perspective or a partial angular window with explicit missing directions. A 2:1 raster or blank padding does not make valid full-sphere input. A 360-origin reframe still only observes its exported window unless native footage exists. If camera direction changes during translation, keep the frames and solve their individual poses. [#376 inputs](../../godot_walk/evidence/2026-12-09-vggt-measure-openworld/REPORT.md#1-step-0--which-footage-actually-travels) · [#386 source receipts](../../godot_walk/evidence/2026-12-10-resolution-ladder/REPORT.md#1-assets-and-authorization) · [COLMAP panorama projection](https://raw.githubusercontent.com/colmap/colmap/4.2.1/python/pycolmap/panorama.py) |
| **Wikimedia Commons cave photos** | Batu Cave's Cave VR 1 is explicitly equirectangular, 5120×2560, 5.69 MB, CC BY-SA 4.0. One view is enough for a projection sanity check, without a translated sequence. The Carlsbad Big Room example is captioned as a panorama and carries CC BY-SA 3.0, but its 30,000×1,977 original (48.62 MB) is unsuitable for the 2:1 full-sphere input without verified projection metadata. No close-spaced connected cave route was verified on Commons. [Batu Cave item](https://commons.wikimedia.org/wiki/File:Cave_VR_1.jpg) · [Carlsbad item](https://commons.wikimedia.org/wiki/File:202_-_Grotte_de_Carlsbad_-_F%C3%A9vrier_2010.jpg) |
| **PeerTube and Flickr CC** | PeerTube provides federated search and per-video licence/download controls. A cave-tour result needs a native full-sphere file and an uninterrupted translating segment. Flickr publishes per-photo licences. Seek adjacent translated spheres from one capture in an album, with consistent lighting and overlapping features. Prefer CC0, CC BY or CC BY-SA with attribution and applicable share-alike terms. CC BY-NC or CC BY-NC-SA can fit this non-commercial research scope when the exact terms and provenance are verified. Exclude unclear or NoDerivatives items from a remix/reconstruction candidate intake. No verified suitably licensed translated spherical cave, slot or corridor sequence was found on either platform in this check. [PeerTube search](https://docs.joinpeertube.org/use/search) · [PeerTube licence controls](https://docs.joinpeertube.org/use/create-upload-video) · [Flickr licensing](https://www.flickrhelp.com/hc/en-us/articles/40048459562388-Copyright-Licenses-on-Flickr) |
| **Mapillary** | The service declares imagery CC BY-SA, links sequential images and accepts equirectangular or GPano imagery. An ordered nearby panorama sequence could exercise the path solver if original-enough pixels and short baselines within a continuous area are available through the documented access method. No specific suitable cave or inside-corridor sequence, file sizes or independent section dimensions were verified. Google Street View is excluded. [Imagery licence](https://help.mapillary.com/hc/en-us/articles/115001770409-CC-BY-SA-license-for-open-data) · [Sequences](https://help.mapillary.com/hc/en-us/articles/115001724849-Understanding-Mapillary-sequences-their-symbology) · [Panorama metadata](https://help.mapillary.com/hc/en-us/articles/115001754885-The-Mapillary-Dictionary) · [API access](https://help.mapillary.com/hc/en-us/articles/360010234680-Accessing-imagery-and-data-through-the-Mapillary-API) |
| **OmniPhotos / tool samples** | The University of Bath publishes CC BY 4.0 raw and processed translated Insta360 One X captures, including an Alley example in the paper. Use as a real-circle pose smoke test, with no verified corridor dimensions or dark-cave coverage. The 3 GB processed and 18 GB unprocessed archives are large for the first comparison. The author page notes incomplete original files for Cathedral and Ballintoy-5.7K and identifies a 340 MB supplement. OpenSfM links a spherical demo and stella_vslam shows AIST indoor video. Verify exact sample rights and size independently from the code licences before acquiring either. [Bath archive](https://researchdata.bath.ac.uk/948/) · [Author release notes and paper](https://richardt.name/publications/omniphotos/) · [OpenSfM sample pointer](https://opensfm.org/docs/using.html) · [stella sample pointer](https://stella-cv.readthedocs.io/en/stable/simple_tutorial.html) |

## Smallest experiment after operator authorization

1. Capture **12–16 stationary 2:1 panoramas** along about **5–7 m** of an
   empty, lit corridor with a bend or doorway, including two or three
   displaced return views and one explicit revisit. Prefer native capture
   resolution and keep the export parameters. Tape one baseline and
   reserve an independent second distance plus width and ceiling checks
   at three sections. Review retained pixels for the walls, floor and
   ceiling before solving. The tagged COLMAP renderer makes a 90° crop
   about one quarter of the panorama width, so a 1920×960 full sphere
   yields a roughly 480×480 crop in that preset. Keep the full export
   as the master and log any downsampling used in the CPU pass.
   [Tagged render geometry](https://raw.githubusercontent.com/colmap/colmap/4.2.1/python/pycolmap/panorama.py)
2. Use one pinned COLMAP/PyCOLMAP version. Compare CPU SIFT plus incremental
   mapping on the same station list in three arms: overlapping rig, native
   spherical, and one fixed forward crop per station. Use the same station
   neighbourhood across arms where the APIs permit, and include explicit
   revisit comparisons or report pairs actually tested. Keep unmasked pixel
   coverage comparable where the views overlap. Record station coverage
   within the largest connected model, contiguous gaps, revisit error,
   track lengths and triangulation angles, landmark coverage by surface,
   and CPU time/RSS. Save pose and mask provenance. Compare residuals
   within projection models, or compare angular residuals across them.
   Rig coverage is counted per station. [Tagged COLMAP CLI](https://raw.githubusercontent.com/colmap/colmap/4.2.1/python/examples/panorama_sfm.py)
   · [Tagged panorama implementation](https://raw.githubusercontent.com/colmap/colmap/4.2.1/python/pycolmap/panorama.py)
3. **Pose gate.** Require at least 90% of stations in one component, no
   missing required turn, anchor or revisit, and a plausible path with
   no consecutive missing traversal stations. After scaling, target a
   held-out baseline error of at most 10% and a same-mark revisit error
   of at most 0.20 m. These are proposed pilot decisions. A failed
   pose gate ends the geometry attempt. If the feature audit shows a
   usable view graph with spherical-specific trouble, compare OpenSfM
   on the same input. If all arms lack stable tracks across a section,
   fix capture/lighting/spacing before changing the matcher.
4. **Measurement gate.** Inspect sparse test sections first. If insufficient,
   report pose-only and reserve dense stereo around those sections for a
   separately approved follow-up. Require observed floor and both walls
   and, for the closed room, overhead support from multiple translated
   views. At the three taped checks, target absolute width and ceiling
   errors no larger than 0.20 m or 10% of the measured dimension,
   whichever is smaller. Report missing coverage explicitly and keep a
   candidate station table outside the library. A rig win with this one
   take warrants a second harder take with repetitive walls or low light.
   If the flat control also passes, record how much extra measured surface
   coverage the wider views contributed. Neither case demonstrates cave
   generality yet.

### Operator authorization and transfer sizes

| Request | Source, size and licence |
|---|---|
| **First request** | PyCOLMAP 4.2.1 CPU wheel with panorama extras in an isolated runtime. The wheel matching host CPython 3.12/Linux x86-64 is **38.2 MB**, BSD-3-Clause. The tagged extras are OpenCV headless, Pillow and tqdm, plus NumPy in the base wheel metadata. The environment check found PyCOLMAP 0.6.1 in nerfstudio and host FFmpeg with v360. Extra wheel transfer depends on the isolated environment. Confirm the missing wheels, their licences and total before approval, and use the matching tag's short example. Request local capture use separately, with zero network transfer from an operator-supplied local recording. [PyPI release files](https://pypi.org/project/pycolmap/4.2.1/#files) · [Tagged dependency metadata](https://raw.githubusercontent.com/colmap/colmap/4.2.1/pyproject.toml) · [Licence](https://github.com/colmap/colmap/blob/4.2.1/COPYING.txt) |
| **Optional projection smoke test** | Batu Cave JPEG **5.69 MB**, CC BY-SA 4.0. A single view. [Wikimedia file receipt](https://commons.wikimedia.org/wiki/File:Cave_VR_1.jpg) |
| **Optional real spherical sequence** | OmniPhotos CC BY 4.0, **3 GB processed** or **18 GB unprocessed**. Prefer a rights-confirmed single-scene extract with an exact size before approval. No verified smaller Alley package was found. [Bath data catalogue](https://researchdata.bath.ac.uk/948/) |
| **Independent solver or tracking follow-up** | OpenSfM BSD-style code and stella_vslam BSD-2-Clause as declared, with dependencies separately licensed. Bundles/build dependencies and platform sizes are unverified. Stella's documented vocabulary file is **42.9 MB**, and its separate redistribution terms need confirmation before fetching. Leave both installation requests deferred until an exact package plan is available. [OpenSfM licence](https://github.com/mapillary/OpenSfM/blob/main/LICENSE) · [stella terms](https://github.com/stella-cv/stella_vslam) · [Vocabulary metadata](https://github.com/stella-cv/FBoW_orb_vocab/blob/main/orb_vocab.fbow) |
| **Optional learned depth follow-up** | PanoVGGT recommended checkpoint **3.94 GB**, MIT code and weights. Extra CUDA/Python packages would need their own exact size and licence check. Defer until there is a calibrated real take and a specific dense-coverage question. [Weight metadata](https://huggingface.co/YijingGuo/PanoVGGT/blob/main/model.pt) · [Project terms and environment](https://github.com/YijingGuo-June/PanoVGGT) |

The main unknowns are how many usable tracks survive the stitch in a
narrow space, whether the rig constrains a correct path through repetitive
geometry, and whether a stable reconstruction actually observes the
surfaces required by the loft. A measured corridor pilot answers those
questions for one take. It leaves dark-cave robustness open.
