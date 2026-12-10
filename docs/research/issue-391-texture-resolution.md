# #391 — Texture resolution for the measured-loft pipeline

Checked 2026-12-10. Non-commercial research only. Related #386, #387, #389, #381,
#388; blocks #392.

Status: **research only.** No room, catalog entry, frozen file, library room or
material contract was edited. No asset, weight or package was downloaded or
installed. Every external claim below carries a URL and a check date; where a
number is my arithmetic rather than a measurement it is labelled **computed**,
and where it is an unmeasured expectation it is labelled **estimate**.

Read first: #386
([`2026-12-10-resolution-ladder/REPORT.md`](../../godot_walk/evidence/2026-12-10-resolution-ladder/REPORT.md)),
#387
([`2026-12-09-pixel-art-detail/REPORT.md`](../../godot_walk/evidence/2026-12-09-pixel-art-detail/REPORT.md)),
#389 ([`issue-389-psx-pixel-art-techniques.md`](issue-389-psx-pixel-art-techniques.md)),
and #388 ([`issue-388-cave-mapping.md`](issue-388-cave-mapping.md), §3, §4, §8).

## Verdict

**The measured-loft wall does not lack a high-resolution source; it throws away
the one it has.** The shipped canyon wall sheet samples **0.39 unique source
pixels per output texel** horizontally (§1). The crop it is built from
(`wall_strata_dark`, 100×160 px) is **1.7 % of one 1280×720 frame** (computed:
16 000 / 921 600). A 1080p frame whose wall fills the frame height already
carries 225 px/m against the sheet's 108.8 px/m; any view that puts at most
**17.6 m of wall across a 1920 px width** is dense enough (computed:
1920 / 108.8). A 3.4 m slot corridor casts ~565 px/m across that width. So the
canyon's **2.56x** shortfall is a **crop and coverage** choice, not a camera
limit — which is what #386 concluded and what this note turns into a method.
The hall's **4x/7x** is a different problem: its only source is a generated
panorama (§5), and no re-projection fixes that.

Ranked by what actually raises real texels per metre:

1. **Project many frames onto the existing loft** with per-face view selection,
   visibility and seam-levelled blending (the photogrammetry texturing method).
   It cannot create texels, but it stops discarding them, and it removes the
   single-crop bottleneck entirely. Target: **1.0 unique source px per output
   texel at the existing 108.8 px/m** — same 2304×512 sheet, 2.56x more real
   information.
2. **Wider/close-range capture** (#386 request 3). Same arithmetic, cheaper, and
   it is the only route that also fixes the hall's panorama-bound surfaces.
3. **Multi-frame super-resolution** is a **second-order** lever: published
   handheld MFSR tops out at about **2x** and only where aliasing survives
   (§3). It helps inside a frame that is already pointed at the wall; it cannot
   substitute for coverage.
4. **Single-image SR, panorama SR, procedural and inpainting** add invented
   detail. They must be judged by the same explained/invented split that
   condemned the #387 layer at the 204 rung (1.9 % explained), not by PSNR.
5. **The panorama stays a style and colour reference.** A 512×256 panorama is
   40.7 px/m at 2 m against 108.8 needed (2.67x short, §5); upscaling it adds
   generated detail to generated pixels.

The measurable bar (§8): `unique_source_px_per_output_texel ≥ 1.0` on both
axes, and `hf_explained_fraction ≥ 0.639` on the controlled ladder — the exact
#386 480-rung value for a source that genuinely meets the sheet density.

## 1. What the pipeline ships now

From #386's density audit (`provenance/pipeline_density.json`, re-read here) and
#387 §3:

| Surface | Sheet | Span (m) | Unique source crop | Output px/m | Source px/m | Source px/texel | Shortfall |
|---|---|---|---:|---:|---:|---:|---:|
| canyon wall | 2304×512 | 21.18×4.80 | 100×160 | 108.8 / 106.7 | 42.5 / 66.7 | **0.39 / 0.63** | 2.56 / 1.60 |
| canyon floor | 2048×448 | 20.18×5.00 | 270×180 | 101.5 / 89.6 | 107.1 / 36.0 | 1.06 / 0.40 | 0.95 / 2.49 |
| hall wall | 2048×448 | 25.09×4.50 | 64×64 | 81.6 / 99.6 | 20.4 / 14.2 | **0.25 / 0.14** | 4.00 / 7.00 |
| hall floor | 1536×192 | 25.09×12.00 | 168×74 | 61.2 / 16.0 | 40.2 / 6.2 | 0.66 / 0.39 | 1.52 / 2.60 |
| hall ceiling | 1536×160 | 25.09×12.00 | 176×72 | 61.2 / 13.3 | 42.1 / 6.0 | 0.69 / 0.45 | 1.46 / 2.22 |

Two facts drive everything below:

* The canyon wall is **one unique sheet over the whole 21.18 m UV run** — it is
  not tiled inside its cells (`swatch_atlas_manifest.json`,
  `isotropic_sampling.wall_x_repeat_inside_cell = 1.0`). Tiling it would be a
  large regression, not a saving (§4.2).
* The hall wall is **panorama-bound**: every swatch is a crop of a generated
  512×256 panorama, 0.25/0.14 source px per texel. No projection of video can
  fix a surface whose only source is a generated panorama; that needs a
  different source, not a different resampler.

The **canonical library video** for the canyon is a **1280×720** file
(`source_manifest.json`: `width 1280, height 720, frame_count 1541`), even
though the filename says "4K". So 150 px/m is the ceiling for that file at
full-height coverage — already above the sheet's 108.8, and 3.5x the crop's
42.5.

## 2. Route A — multi-frame projection/fusion from video

### 2.1 How photogrammetry textures a mesh

The reference method is Waechter, Moehrle & Goesele, *Let There Be Color!
Large-Scale Texturing of 3D Reconstructions*, ECCV 2014 `[S1]`. Its structure,
as described in the paper:

1. compute, per mesh face, the set of images that see it;
2. choose one image per face by minimising an MRF whose data term is the
   **projected gradient magnitude** — large for close, orthogonal, in-focus
   projections — and whose smoothness term penalises visible seams between
   differently-textured faces; solved with graph cuts / alpha expansion;
3. pack the chosen face patches into an atlas and level the seams with a
   per-vertex colour correction.

The authors' implementation is `mvs-texturing`, **BSD-3-Clause** `[S2]`.
COLMAP ships the same algorithm as `MeshTextureMapping`, **BSD-3-Clause** `[S3]`
— its options expose the practical defaults: `min_cos_normal_angle = 0.1`,
`min_visible_vertices = 3`, `view_selection_smoothing_iterations = 3`,
`atlas_patch_padding = 2`, `inpaint_radius = 5` `[S3]`. OpenMVS provides the
full video→textured-mesh chain (`ExtractKeyframes`, `DensifyPointCloud`,
`ReconstructMesh`, `TextureMesh`) and is **AGPL-3.0** `[S4]`.

**Measured locally:** the installed COLMAP is `3.10-dev` with CUDA
(`colmap -h`), and it exposes **no** texture-mapping command — the only mesh
commands are `delaunay_mesher` and `poisson_mesher`. The library API exists;
the CLI does not. That is a real integration cost, not a licence problem.

### 2.2 What projection changes for the loft

Projection does not add resolution; it changes *which* pixels are used. For a
face, the density in a view is

```
px_per_m = (pixels of wall along an axis in that view) / (metres of wall along that axis)
```

and the sheet only needs **108.8 px/m on both axes**. That is a low bar:

| Source | Wall fills frame height over 4.8 m | Wall width across the frame at 108.8 px/m | Verdict |
|---|---:|---:|---|
| 720p (1280×720) | 150 px/m | ≤ 11.8 m | enough |
| 1080p (1920×1080) | 225 px/m | ≤ 17.6 m | comfortable |
| 2160p (3840×2160) | 450 px/m | ≤ 35.3 m | excess |

(computed from the frame dimensions and the 108.8 px/m sheet density; the
full-height column matches #386's 150/225/450 px/m rungs.)

A 3.4 m-wide slot corridor viewed across its width at 1080p is ~565 px/m even
before any hand-held sub-pixel jitter. The current swatch is 42.5 px/m: 100
native pixels lie in a 256 px variant (a 2.56x enlargement), nine variants fill
the 2304 px sheet, and each variant is declared to cover 21.18/9 = 2.35 m. The
manifest does not record whether those 100 pixels natively covered 2.35 m of a
distant wall or a small window of a nearer one, and that matters: if the wall
was far, the fix is to capture nearer; if the crop is a window, the fix is to
use the rest of the frame. Either way the sheet keeps 0.39 source px per texel,
and the same clip contains frames where the wall is closer or larger. **The
shortfall is a sampling choice, not a sensor limit** — but which choice
(distance, window, repeat period) produced it is not documented, and §10's
step 0 exists to record it.

So the operative target is not a larger sheet. It is **1.0 unique source px per
output texel at 108.8 px/m**, which keeps the 2304×512 sheet, the 21.18 m UV
period and the material contract, and replaces "0.39 px stretched over 2.56
texels" with "1 px sampled from a frame that actually saw that spot".

### 2.3 The blockers, in order of risk

1. **Poses.** View selection needs registered cameras. COLMAP is installed
   (CPU sparse; CUDA dense). The repo already has `CameraPath` plumbing in
   `godot_walk/scripts/vggt_scene_geometry.py`, and #388 §3–§4 sets out the
   360/spherical alternative. Without poses there is no projection, only
   homography stitching, which is what fails on a curved slot wall.
2. **Parallax.** The repo has already measured this failure mode twice: pure
   rotation is a panorama with zero baseline, and far-field-dominant clips fail
   triangulation (`VIDEO_CAPTURE_SPEC.md`, which records 5.7° and 4.0° median
   triangulation angles as failures, and sets pass targets of ≥12° median
   angle, ≥20 % lateral/forward ratio, ≥40 % near-field coverage). A texture
   run inherits exactly that gate.
3. **Visibility.** A loft wall is a ruled surface, mostly convex; occlusion is
   mild compared with a building, but the rim, the floor/wall crease and the
   far side of a bend must be z-buffered out or the blend pulls in the wrong
   frame's colour.
4. **Seams and exposure.** Handheld clips change exposure and white balance
   between frames. Waechter's seam levelling exists for this; without it the
   sheet gets visible patches at frame boundaries. This is measurable: seam
   gradient energy vs interior gradient energy on the finished sheet.
5. **Motion blur.** The texturing data term prefers close, in-focus views; the
   projected-gradient term is the paper's own defence against picking a blurry
   close-up `[S1]`. A fixed blur gate (Laplacian variance per frame) is cheaper
   to implement than the full term.

### 2.4 Atlas packing

Once faces are assigned to views, the patch set has to be packed. `xatlas` is a
small C++11 charting and packing library, **MIT**, no external dependencies
`[S5]`. For our geometry it is optional: the loft is a regular sweep, so a
parametric (arc-length, height) atlas is already seam-free and can be packed by
hand. `xatlas` matters if the pipeline later takes arbitrary meshes (props,
#264) rather than the loft.

## 3. Route B — multi-frame super-resolution

### 3.1 What is genuinely recoverable

MFSR recovers detail that is **aliased** in the input and **differs sub-pixel
between frames**; the published description is explicit that the method
"leverag[es] the aliasing to reconstruct the high-frequencies of the signal up
to the Nyquist rate of the sensor" `[S7]`. Two independent statements bound the
gain:

* Wronski et al. (SIGGRAPH 2019) report "improvement up to 2× zoom and no
  additional resolution gains … thereafter", and a noise-limited power law
  between achievable resolution and SNR `[S6]`.
* The IPOL 2023 re-implementation of that algorithm states the same limit:
  digitally zoomed images "up to a factor of 2, which is the limit naturally
  set by the sensor pixel integration" `[S7]`.

So the honest ceiling is **~2x linear**, inside one sensor's sampling limit, and
only while aliasing survives. That is real but small next to the canyon's 2.56x
coverage gap, and it does nothing for a wall that is simply not in frame at
density.

### 3.2 What this footage can supply

Our sources are 8-bit H.264 High, `yuv420p` (checked with `ffprobe`), at 720p
(library) or 1080p (downloaded clips). Three things eat the aliasing MFSR
needs: the camera's in-camera denoise/demosaic (not recorded in the file), the
encoder's pre-filtering and quantisation, and motion blur during a walking
shot. `4:2:0` additionally halves chroma resolution, which limits colour detail
independently of the luma gain. #386's real-footage ladder is the warning: at
the 720 and 480 rungs only **5–17 %** of the recovered high-frequency energy was
explained by the 1080p truth (`video_ladder.json`: slot canyon 0.160/0.170,
beelitz 0.085/0.047), against 64–97 % on the synthetic ladder. The synthetic
ladder is an optimistic upper bound; the real footage is what a fusion arm will
actually meet.

Conclusion: MFSR is worth one arm in the experiment because it is cheap to add
once frames are registered, but it should be **expected to add ≲2x on already
dense faces**, not to rescue a 0.39 px/texel sheet.

### 3.3 Single-image SR is the invented arm

SISR predicts plausible detail from a learned prior; it does not recover the
scene. #386 already measured the shape of that failure with the #387 layer:
at the 204 rung the HF energy rose 5x while only **1.9 %** correlated with
truth. Any SR arm (Real-ESRGAN, SwinIR, BasicVSR++) must therefore be reported
with `hf_explained_fraction` and `hf_energy_ratio` side by side, never PSNR
alone — PSNR rewards smooth low-frequency colour and fell 8.6 dB between the 720
and 204 rungs (41.77 → 33.21) while explained detail fell from 87.7 % to 10.5 %
(#386 §2).

Licences for the SR arms are in §7; they are optional and need authorization
(§11).

## 4. Route C — swatch and atlas design for the PSX look

### 4.1 Page budget arithmetic

PS1 facts (re-checked at `[S8]`): 1 MB VRAM laid out as 1024×512 16-bit words;
a 256×256 texture page costs 32 KB at 4 bpp, 64 KB at 8 bpp, 128 KB at 16 bpp;
4-bit texels index a 16-entry CLUT, 8-bit texels a 256-entry CLUT; there is no
hardware bilinear filtering and no automatic mipmapping.

The shipped sheets against that budget (computed):

| Sheet | Pixels | 16 bpp | 4 bpp | vs 1 MB PS1 VRAM |
|---|---:|---:|---:|---:|
| canyon wall 2304×512 | 1.18 Mpx | 2.25 MiB | 0.56 MiB | 2.25x |
| canyon floor 2048×448 | 0.92 Mpx | 1.75 MiB | 0.44 MiB | 1.75x |

**The project is not PS1-hardware-bound and should not pretend to be.** A
single wall sheet is already 2.25x the console's entire VRAM. The "PSX look" is
a compositor effect (`pixel_size 3`, `color_levels 24`, per #387/#389), not a
hardware constraint. That frees the atlas design: the constraint is *texel
density on screen*, not VRAM.

Two density anchors are still useful, because they are the numbers the current
rooms happen to sit on (computed):

* 256 px over a 3.14 m cell = **81.5 px/m** — almost exactly the hall wall's
  shipped 81.63 px/m.
* 108.8 px/m over the same 3.14 m cell needs **342 px**, i.e. a 512² page per
  cell (four PS1 pages).

### 4.2 Tiling vs unique

The wall is one unique sheet over 21.18 m. Tiling alternatives (computed):

| Strategy | Unique px/m of run | Unique texels on the wall | Repeat period |
|---|---:|---:|---:|
| shipped: one 2304×512 sheet | 108.8 | 1.18 Mpx | none |
| 512² patch repeated 4.5x | 24.2 | 0.26 Mpx | 4.71 m |
| 256² patch repeated 9x | 12.1 | 0.07 Mpx | 2.35 m |

The on-screen *sampling* rate stays 108.8 px/m in all three rows — tiling does
not blur, it repeats. What collapses is the **unique information per metre of
run** (the quantity #386's audit uses, "repeat/tiling excluded because a repeat
adds no information"): 108.8 → 24.2 → 12.1 unique px/m. Repeating the same
2.35 m of rock nine times down a 21 m corridor is the most visible failure a
PSX-look room can have. So: **unique sheets on walls**, tiling only where the
source itself repeats (the floor's sand, where #385 already tiles the lateral
axis 3x because the cross-section must span the walked width). If a future wall
is genuinely too long for a unique sheet, the honest options are (a) more
pages, not fewer unique texels, or (b) a trim sheet of shared bands/jambs plus
unique panels — the structure #389 §"VRAM and pages" describes for PS1
practice.

### 4.3 Packing and gutters

If patches are packed:

* COLMAP's defaults are a **2 px** atlas padding and a **5 px** inpaint radius
  `[S3]`. With nearest sampling and no mipmaps, 2 px is enough to stop bleed;
  the 5 px inpaint only matters at UV islands' outer boundary.
* Pack on power-of-two page boundaries only if a future GPU path uses mipmaps.
  The current material samples nearest with no mips (#387 §3), so page-aligned
  packing is a convenience, not a requirement.
* Keep the loft's existing parametric UVs wherever possible: a sweep atlas has
  no interior seams, so the only seam is the UV wrap at 21.18 m, which the
  current contract already aligns vertically.

### 4.4 Palettes

#389 already established the per-surface palette design (16-entry indexed
candidate, RGB555-constrained entries, palette-only vs palette+cluster arms)
and measured that a full-sheet 24-level presnap costs 3.50–3.62/255 before the
block-average proxy. Nothing in this task changes that; the relevant addition
is that **a palette does not change texel density**, so it is orthogonal to the
resolution work and should not be mixed into the same comparison.

## 5. Route D — the panorama stage

The hall's only source is a generated 512×256 panorama
(`provenance/pipeline_density.json`: 0.7031°/px, 24.54 mm/px at 2 m,
61.36 mm/px at 5 m; file
`…/video-ccf9722164a0bdc8/hunyuan/attempt-005/panorama/panorama.png`).

Computed:

* 512 px / 360° = 1.422 px/° = **40.7 px/m at 2 m**, 16.3 px/m at 5 m.
* To reach the sheet's 108.8 px/m at 2 m the panorama must be **~1367×684** —
  2.67x wider, 0.94 Mpx (1.8 MiB at 16 bpp), i.e. 7.1x the pixels of the
  current 0.13 Mpx panorama.

Would an upscaler help? Mechanically yes, and the literature is real: CNN SR
adapted to equirectangular input reports +1.36 dB PSNR over bicubic, +1.56 dB
with ERP-specific fine-tuning `[S9]`; SphereSR reconstructs in the continuous
spherical domain to avoid ERP distortion `[S10]`; the NTIRE 2023 360° challenge
runs a ×4 track on ERP images `[S11]`. But all of those add **predicted**
pixels. The panorama is itself generated by HunyuanWorld (#382: 1.56 GiB /
262.7 s; #384: internally consistent depth but not a measurement of the filmed
slot). Upscaling generated pixels produces detail with no measurement anywhere
behind it, and the #386 metric would score it as invented by construction —
there is no truth to correlate against.

**Recommendation: the panorama stays a style, colour and composition
reference, exactly as #386 §7 concluded.** Hall walls should get their texture
from video frames projected onto the loft (§2), or from an authorized real
photograph set, not from an upscaled generated panorama. If a hall-specific
style reference at higher angular resolution is ever wanted, that is an
authorization request (§11), and it should be judged as *style*, not as texel
density.

On licences for the upscalers themselves: Real-ESRGAN (BSD-3-Clause `[S12]`) and
SwinIR (Apache-2.0 `[S13]`) are usable with attribution; SphereSR, the only
panorama-specific implementation checked, ships **no licence file** `[S10]`, so
it is readable but not reusable; the NTIRE challenge repository states terms per
page `[S11]`.

One implementation note from OpenMVS's own documentation: equirectangular input
is handled natively in SfM, but "the mesh modules do not support them" — for a
textured mesh the panorama must be exported as a cubemap of pinhole views
`[S4]`. That is the same conclusion #388 §4 reaches for VGGT.

## 6. Capture and crop strategy (the cheapest lever)

The repo has already paid for this lesson once, in `VIDEO_CAPTURE_SPEC.md`:
parallax comes from **translating past near surfaces**, not from turning, and
far-field-dominated clips fail registration at 4–5.7° median triangulation
angle. Applied to texture rather than geometry:

| Lever | Current | Recommended | Why |
|---|---|---|---|
| Resolution | 720p library file | 2160p capture where possible | 450 px/m at full height vs 150; closes the crop gap even at a wide crop |
| Crop fraction | 100×160 = 1.7 % of a frame | ≥ 25 % of the frame, ≥ 50 % preferred | px/m scales linearly with the fraction used at fixed distance |
| Working distance | sample declared over 2.35 m | 0.8–2.0 m, lens near-perpendicular | projected area and focus both favour close, frontal views `[S1]` |
| Frame cadence | 27 reference frames over 51 s | 24–30 fps, ≥70 % overlap | fusion and SR both need dense, small-baseline neighbours |
| Lateral motion | unknown for the library clip | hug one wall then cross (`VIDEO_CAPTURE_SPEC.md`) | gives triangulation angle *and* per-face density |
| Scale anchor | declared 1.6 m eye height (#376) | keep, and record it in the capture receipt | px/m is only meaningful against a declared metre |

The single most useful number for a capture brief: **at 1080p, a frame whose
wall fills its height gives 225 px/m; the sheet needs 108.8.** Any capture
where the wall fills the frame vertically is already 2x sufficient. The
problem has never been the sensor.

## 7. Licence and GPU fit (12 GB card, may be shared)

| Item | Role | Licence | Size / footprint | Notes |
|---|---|---|---|---|
| mvs-texturing `[S2]` | reference view-selection + atlas + seam levelling | BSD-3-Clause | source only | needs a C++ build; no weights |
| COLMAP `[S3]` | SfM poses; `MeshTextureMapping` API | BSD-3-Clause (new BSD) | already installed, `3.10-dev` + CUDA | **no texture CLI** in this build |
| xatlas `[S5]` | charting/packing | MIT | header + small C++ | optional for a sweep atlas |
| OpenMVS `[S4]` | video→textured mesh chain | **AGPL-3.0** | source/binaries | the licence covers the program and a modified build; the images it produces are not program code (a reading, not legal advice) |
| Real-ESRGAN `[S12]` | SISR comparison arm | BSD-3-Clause | `RealESRGAN_x4plus.pth` = **67 040 989 B** (verified in the v0.1.0 release metadata) | weight download needs authorization |
| SwinIR `[S13]` | SISR comparison arm | Apache-2.0 | ~118 MB per #386 §10 | weight download needs authorization |
| BasicVSR++ `[S14]` | recurrent video SR arm | Apache-2.0 | weights + features | see memory arithmetic below |
| SphereSR `[S10]` | panorama SR (reference) | **no licence file found** at check time | research code | readable, not reusable |
| Poly Haven stills `[S15]` | controlled truth | CC0 | already local, 7 × 8192² | |
| PeerTube clips `[S16]` | real footage | CC BY-SA / CC BY / CC BY-NC-SA / Public Domain Dedication | already local, 4 × 1080p | see §9 |

GPU arithmetic (computed, in the #346 guard's terms — 12.28 GB card, 8 GiB floor,
11.41 GB free at the #386 preflight):

* **SfM + fusion + atlas**: sparse SfM is CPU; dense MVS is the only CUDA step
  and is optional (the loft provides the mesh). Projection of 40–200 1080p
  frames into a 2304×512 atlas is CPU-bound and well under 1 GB if done in
  float32 tiles. **No model, no VRAM risk.**
* **Real-ESRGAN x4plus inference**: 63.9 MiB of weights; activations dominate.
  At 512² tiles and 64 channels a single feature map is 512·512·64·4 B ≈ 67 MB,
  so a handful of live maps per block is ~1–3 GB — **estimate, not measured**;
  it fits a free 11 GB card comfortably.
* **BasicVSR++ at 1080p**: one 64-channel feature tensor for a 15-frame window
  is 15·64·1080·1920·4 B ≈ **7.2 GiB** (computed), before parameters and
  workspace. Full-resolution 1080p is therefore **out** on a shared 12 GB card;
  720p is ~3.3 GiB per tensor and still tight. Tile it, downscale it, or run it
  on a 4.8 m patch rather than the whole frame.

The guard itself is unchanged: 8 GiB free VRAM floor, host-RAM floor per #346,
no foreign process signalled. No model was loaded in this run.

## 8. Acceptance metric, reusing the #386 ladder

The metric is #386's, unchanged (`ladder_common.high_frequency_metrics`): a
Gaussian high-pass, then the squared Pearson correlation between the candidate
and the truth's high-pass images. `hf_explained_fraction` is the share of the
candidate's high-frequency energy that is linearly explained by truth;
`hf_invented_fraction` is the rest, and it scores a *shifted* real texture as
invented (conservative).

**M1 — texel sufficiency (no model needed).** From
`scripts/audit_pipeline_density.py`: `unique_source_px_per_output_texel ≥ 1.0`
on **both** axes at the shipped density. Today: 0.39/0.63 canyon wall,
0.25/0.14 hall wall.

**M2 — explained detail, controlled arm.** Against an 8K CC0 truth patch
declared 4.8 m, built at the shipped 108.8 px/m (512²), require
`hf_explained_fraction ≥ 0.639` and `0.8 ≤ hf_energy_ratio ≤ 1.3`. The bar is
not arbitrary: 0.639 / 0.777 is exactly the #386 480-rung sandstone result
(100 px/m, 0.94x the sheet density), i.e. "as good as a source that actually
meets the sheet". The 720 rung (150 px/m) gives 0.877 as the comfortable tier.
The energy-ratio band stops an arm from winning by adding contrast — the
mistake that made `lanczos_sharp` look busy while explaining nothing.

**M3 — fusion gain, field arm (no truth).** Leave-one-view-out: rebuild the
sheet from all frames but one, project it into the held-out frame, and score
`hf_explained_fraction` against that frame's own high-pass. Requirement:
**≥ 2x the single-frame arm's score on the same held-out frame**, energy ratio
held in [0.8, 1.3]. #386's measured single-frame references on the same clips
are 0.160/0.170 (slot canyon 720/480) and 0.085/0.047 (beelitz); a fusion arm
that doubles those is a real gain, and one that does not is a null result.

**M4 — frame level (for #392, not here).** If a candidate room is ever built,
`capture_comparison.py`'s nine-pose HF correlation against the `gt8k` arm must
not fall below the measured 720-rung 0.915. This is the only metric that
reflects what the operator sees, and it saturates: the 204 rung still scored
0.976 of the frame's Laplacian energy while holding 10.5 % explained detail
(#386 §6). It is a sanity check, not the acceptance criterion.

## 9. What the already-downloaded ground truth can and cannot validate

`/mnt/sharedOs/backrooms-track-a-runtime/resolution-ladder/` (48 MB derived +
923 MB clips + 277 MB stills):

| Material | What it is | What it can validate |
|---|---|---|
| `polyhaven/*_diff_8k.jpg` (7 files, 8192×8192, CC0) | texture scans, declared 4.8 m patch | **M2 exactly**: the fusion/scaling algorithm against known truth, any number of synthetic views, JPEG at any quality |
| `polyhaven/*.files.json`, `*.info.json` | download metadata (sizes, md5, max resolution) | provenance and the fact that these are 8K-capable sources |
| `derived/rungs/*.jpg` (10) | #386's degraded rungs 2160/1080/720/480/204/98 | the exact reference inputs for re-running #386's arms; no re-derivation needed |
| `derived/sheets/*.png` (52) | #386's recovered sheets (5 arms × 5 rungs × 2 materials, plus 2 `gt8k`) | the exact baseline sheets a fusion arm must beat, per material and rung |
| `peertube/slot-canyon-cathedral-gorge.mp4` (1080p, CC BY-SA) | real sandstone footage, 76 s | **M3** on sandstone, and the real-footage ceiling |
| `peertube/beelitz-hospital-drone.mp4` (1080p, CC BY) | real concrete footage | **M3** on concrete |
| `peertube/paradise-cave-vietnam.mp4` (1080p, CC BY-NC-SA) | real cave interior, 627 s, **unused by #386** | a second, harder interior for M3 (non-commercial research only) |
| `peertube/les-dessous-de-la-defense.mp4` (1080p, **Public Domain Dedication**) | urban underground, 550 s, **unused by #386** | the licence-cleanest real clip; no attribution/ShareAlike obligations on derivatives |
| `derived/video/*` (30 MB) | the frames/crops #386 ladder B used | reproduces ladder B's numbers exactly |

What it **cannot** validate:

* **The canyon wall's true px/m.** There is no metric ground truth of the real
  Antelope wall in any resolution. M2 is a controlled truth; M3 is a
  cross-frame consistency test. Neither proves the filmed wall's absolute
  texel density.
* **The hall's panorama.** No truth exists for a generated image; the only
  honest comparison is style, not density.
* **The 4K capture.** The repository's canonical canyon file is 720p (§1). A
  "2160p would fix it" claim is arithmetic here, not a measurement.
* **Operator approval.** No number in this note is a judgement that a room
  looks right.

## 10. Recommended smallest experiment

**Zero downloads, zero installs, CPU only, no room edits.** One 4.8 m × 4.8 m
wall patch at the shipped 108.8 px/m (512²), two arms.

**Step 0 — pose arithmetic (minutes, no code path change).** Take the existing
`slot-canyon-loft-v2` stations and a COLMAP sparse model of a short window of
`slot-canyon-cathedral-gorge.mp4`; for every wall face compute the best
projected px/m over all registered frames. If no face reaches 108.8 px/m on
both axes, stop: the clip cannot densify this loft, and that is a legitimate
negative result before any blending code exists.

**Step 1 — algorithm validation against known truth (minutes, CPU).**
Synthesise 12 views of the `red_sandstone_wall` 4.8 m patch (CC0, 8192²) with
known homographies: sub-pixel shifts, a ±10 % exposure ladder, JPEG q85, and a
per-view visibility mask. Fuse by view selection + weighted blend, rebuild the
512² sheet, and score it with #386's `image_metrics`. Arms: one view + Lanczos
(the current method, ~0.11 explained), all views mean, all views
gradient-weighted, and optionally a 2x MFSR pass. **This is the arm that proves
the implementation, because the truth is exact.**

**Step 2 — field feasibility (1–2 h CPU, no GPU).** Extract 40 frames at 10 fps
from a 4 s window of the slot-canyon clip with the installed `ffmpeg`, register
with the installed COLMAP (sequential matcher), project the loft's wall faces
with a z-buffer, select per face, blend seams, write the 512² patch, then run
M3 leave-one-out. Repeat on `les-dessous-de-la-defense.mp4` for the concrete
case if step 0 passes there.

**Success:** Step 1 `hf_explained_fraction ≥ 0.639` with energy ratio in
[0.8, 1.3]; Step 2 leave-one-out ≥ 2x the single-frame arm at matched energy
ratio; M1 ≥ 1.0 px/texel on both axes.

**Falsifiers:** sparse SfM fails to register the slot (low parallax,
`preflight_parallax.py` gate) — then the route needs a new capture per §6, not
more code; or the leave-one-out gain is < 1.5x, which would mean the footage's
resolvable detail is already reached at 0.39 px/texel and the shortfall is in
the capture (distance, blur, compression) rather than in the sampling scheme.

**Cost:** ~2 CPU hours, < 2 GB RAM, no GPU process, no model weights, no new
room, no catalog or frozen edit. `ladder_common.py`, PIL/numpy/OpenCV, ffmpeg
and COLMAP 3.10-dev are all already present.

**What it deliberately does not do:** no full 21 m sheet, no new room, no
super-resolution model, no panorama upscaling, no catalog admission.

## 11. Authorization requests (not performed)

1. **Real-ESRGAN x4plus weights** — BSD-3-Clause, **67 040 989 B** verified in
   the `v0.1.0` release metadata `[S12]`. Optional comparison arm; expected to
   add invented detail at our rungs and must be reported with the explained
   split.
2. **SwinIR-large weights** — Apache-2.0, ~118 MB (per #386 §10). Same caveat.
3. **BasicVSR++ weights** — Apache-2.0 `[S14]`; the memory arithmetic in §7
   says it must be tiled or run at 720p on a shared card.
4. **A higher-resolution real interior capture** — the only route that also
   helps the hall. 2160p, 24–30 fps, near-field lateral motion per
   `VIDEO_CAPTURE_SPEC.md`; sizes depend on the operator's camera.
5. **A higher-resolution *style* panorama** (if the hall's look needs one) —
   would be a generation or a real 360 capture, judged as style, not density.
   Not an upscale of the existing 512×256 output.
6. **Building mvs-texturing or OpenMVS** — source builds only, no data; listed
   because it is an install. Neither is needed for step 1.

No LiDAR, photogrammetric survey, cave-survey or 360-capture route is proposed
here; those are out of scope for this task by operator direction (#388 covers
them separately).

## 12. Candid limits

* **No fusion code was written or run.** Every px/m and page figure above is
  arithmetic over #386's measurements and the frame dimensions, not a
  measurement of a fused sheet. The 0.639 bar is #386's measured value for a
  different (synthetic) source, used as a bar, not as a prediction.
* **The 2x MFSR ceiling is from phone burst photography**, not from 8-bit
  H.264 walking footage. It is an upper bound on a different sensor and codec
  path, and it may be unreachable here.
* **Pixel density is not visual quality.** #386 showed a 204 rung that keeps
  97.6 % of the frame's Laplacian energy while holding 10.5 % explained detail;
  a dense sheet can still look wrong for reasons this metric does not see
  (colour, banding, seam visibility).
* **The seam/exposure risk is unquantified.** No source in this note measures
  how much a handheld clip's auto-exposure drifts across a 4 s window. If it
  drifts, seam levelling is mandatory and the sheet's low-frequency colour
  field shifts — a failure mode the HF metric barely sees.
* **The panorama numbers assume a viewing distance.** 40.7 px/m is at 2 m;
  the same panorama is 16.3 px/m at 5 m. Any claim that "the panorama is 2.67x
  short" is a claim at 2 m.
* **AGPL-3.0 on OpenMVS** is stated as a licence fact, not legal advice; the
  project should take its own view before distributing a modified build.
* **No LPIPS, no FID, no perceptual study.** Those need weights or people, and
  neither is authorized here.
* **Agents cannot judge appearance.** The contact sheets and numbers are not
  operator approval.

## 13. Source-check log

Checked 2026-12-10 (UTC). Licence files, repository metadata and the release
asset list were fetched directly with `curl` and the GitHub REST API; the paper
and manual texts were read from the URLs listed below via web search and fetch.
"Licence" is what the page or file stated at check time.

| ID | URL | Supports | Licence |
|---|---|---|---|
| `S1` | https://download.hrz.tu-darmstadt.de/pub/FB20/GCC/paper/Waechter-2014-LTB.pdf | view selection MRF, gradient data term, seam levelling, close/orthogonal/in-focus preference | authors' version, "not for redistribution"; Springer version at https://link.springer.com/chapter/10.1007/978-3-319-10602-1_54 |
| `S2` | https://github.com/nmoehrle/mvs-texturing | reference implementation, BSD 3-Clause `LICENSE.txt` | BSD-3-Clause |
| `S3` | https://github.com/colmap/colmap/blob/main/src/colmap/mvs/texture_mapping.h | `MeshTextureMapping` options and defaults; based on `[S1]` | BSD-3-Clause (repo `LICENSE`) |
| `S4` | https://github.com/cdcseacave/openMVS/wiki/Usage | `TextureMesh`, `ExtractKeyframes`, video→textured-mesh chain, spherical-mesh caveat | AGPL-3.0 (repo `LICENSE`) |
| `S5` | https://github.com/jpcy/xatlas | charting/packing library, MIT | MIT |
| `S6` | https://arxiv.org/abs/1905.03277 (HTML: https://arxiv.org/html/1905.03277v2) | "up to 2× zoom and no additional resolution gains"; noise power law | arXiv CC BY-NC-SA 4.0; ACM version CC BY-NC-ND 4.0 |
| `S7` | http://www.ipol.im/pub/art/2023/460 | aliasing → Nyquist recovery; "up to a factor of 2 … limit set by the sensor pixel integration" | no licence stated on the landing page at check time |
| `S8` | https://psx-spx.consoledev.net/graphicsprocessingunitgpu/ | 1 MB VRAM, 1024×512 layout, 256×256 page = 32 KB at 4 bpp, CLUT sizes, no bilinear filter | community reference, no reuse licence established |
| `S9` | https://www.scitepress.org/Papers/2018/66189/66189.pdf | ERP CNN SR: +1.36 dB over bicubic, +1.56 dB with ERP adaptation (publisher's numbers) | paper on publisher site; reuse licence not verified |
| `S10` | https://openaccess.thecvf.com/content/CVPR2022/papers/Yoon_SphereSR_360deg_Image_Super-Resolution_With_Arbitrary_Projection_via_Continuous_Spherical_CVPR_2022_paper.pdf · https://github.com/yh-yoon/SphereSR | continuous spherical SR; repo has **no licence file** (API 404 at check time) | CVF open access; code unlicensed |
| `S11` | https://360sr.github.io/ · https://github.com/360SR/360SR-Challenge | NTIRE 2023 ×4 360° SR track; Flickr360 ERP licences | challenge/data terms per page |
| `S12` | https://github.com/xinntao/Real-ESRGAN · https://api.github.com/repos/xinntao/Real-ESRGAN/releases/tags/v0.1.0 | BSD-3-Clause; `RealESRGAN_x4plus.pth` size 67 040 989 B | BSD-3-Clause |
| `S13` | https://github.com/JingyunLiang/SwinIR | Apache-2.0 | Apache-2.0 |
| `S14` | https://github.com/ckkelvinchan/BasicVSR_PlusPlus | Apache-2.0 | Apache-2.0 |
| `S15` | https://polyhaven.com/license | all Poly Haven assets are CC0 | CC0 |
| `S16` | `/mnt/sharedOs/backrooms-track-a-runtime/resolution-ladder/peertube/PROVENANCE.json` (local) | four 1080p clips and their stated licences: CC BY-SA, CC BY-NC-SA, CC BY, Public Domain Dedication | per clip |

Internal sources re-read for this note: #386 report and
`provenance/pipeline_density.json`, `ladder_spec.json`,
`ladder_common.py`; #387 report §3–§5; #389 §"VRAM and pages";
`VIDEO_CAPTURE_SPEC.md`; `video-22909eb734e4d8e2/source_manifest.json`;
`slot-canyon-loft-v2/textures/swatch_atlas_manifest.json`.

## 14. Files

| File | Purpose |
|---|---|
| `docs/research/issue-391-texture-resolution.md` | this note |
| `godot_walk/evidence/2026-12-10-texture-resolution-research/REPORT.md` | stub pointing here |

No other file was created or modified by this task.
