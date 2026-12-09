# Issue 382 — Panorama depth and the HunyuanWorld revisit

Research only. No model was downloaded, no inference was run, no room, catalog,
scene or frozen file was touched. Issue #382 and its comments were read on
2026-12-09 (`chainlink show 382`): status `open`, label `research`,
`blocked_by=[]`, `blocking=[383]`, comments empty. Related issues #230, #256,
#376 and #377 were read where they bear on the question.

The local hardware was measured on 2026-12-09:

| Item | Value |
|---|---|
| GPU | NVIDIA GeForce RTX 4070 Ti, 12,282 MiB total, 1,302 MiB used at check |
| Driver | 595.99.02 |
| RAM | 67,058,511,872 bytes total (62.45 GiB), 16,257,155,072 bytes available |
| CPU | 24 threads |
| Godot | `4.6.3.stable.official.7d41c59c3` |

Every external claim below has a URL, an HTTP status and a check date in the
[source-check log](#source-check-log). Numbers marked **estimate** are
arithmetic or interpolation, not measurements. Numbers marked **unverified**
were not independently confirmed.

## Verdict

**The Hunyuan *panorama* stage fits this machine; the Hunyuan *geometry* stage
does not.** The only HunyuanWorld 1.0 stage measured locally is Panogen at
512×256: **1.56 GiB peak VRAM and 262.7 s** (`2026-11-16-issue-172-hunyuan`).
The official Lite announcement puts **world layering at 16.17 GB** (full model
25.51 GB) and **panorama generation at 13.80 GB** (full 23.14 GB); the Lite
target is a 24 GB RTX 4090, not a 12 GB RTX 4070 Ti. Successors are larger, not
smaller: Voyager needs 60 GB, WorldPlay 28–72 GB, HY-World 2.0 is a 174.73 GB
download sized for H20-class GPUs, and WorldMirror 1 and 2 carry about 5.05 GB of weights, but v1's maintainers
report ~14 GB for 8 images and v2's figure is not stated.

**The useful finding is that HunyuanWorld 1.0's geometry half is a separable
panorama-depth model.** Its scene generator builds `MoGe` (`Ruicheng/moge-vitl`)
and runs it on the panorama in `hy3dworld/utils/pano_depth_utils.py`; the 16 GB
cost is the FLUX layer decomposition and the 3840×1920 world composer around it,
not the depth model. MoGe is MIT-licensed, 1.26 GB of weights, and has an
official `moge infer_panorama` command. That model alone fits this GPU with
room to spare.

**Recommended smallest experiment:** run `moge infer_panorama` once on the
existing 512×256 canyon panorama (`cbcecb1e…`), at batch size 1, and inspect the
ERP depth and PLY. Estimate: 1.26 GB download, ≤5 GB VRAM, under 2 minutes.
Authorization is requested in section 6; nothing was run.

**But this is not a route to replacing the #376 measurements.** A generated
panorama is synthetic pixels, its MoGe depth is inferred, its scale is not
metric in v1, and one panorama gives one viewpoint's shell, not the 20-station
path. The loft (`slot-canyon-vertex-ao-v1`, 2,882 triangles) already replaces
the box authoring; panorama depth can validate a spawn cross-section or seed a
different room, not replace the measured sweep without a new multi-view
capture.

## 1. Local baseline this research starts from

- #378 replaced 243 `BoxMesh` slabs with one 2,214-triangle lofted mesh: 20
  stations, 15-vertex rings, 4 samples per station, same-mesh collision.
- #379 gave the loft one continuous arc-length UV run and derived swatch sheets.
- #380 added 25-vertex rings, three samples per station, value-noise strata
  displacement (bound 14.4 cm), 2,882 triangles, same-mesh collider.
- #381 baked vertex-colour AO into `slot-canyon-vertex-ao-v1`; geometry
  unchanged at 2,882 triangles, 60 rings, 25 vertices per ring.

The station record is the thing a depth model would have to beat:

| Field in `geometry_spec.json` | Station 0 value |
|---|---:|
| `position` (m) | `[0.0, -7.0]` |
| `heading_radians` | `0.056365` |
| `waist_width_m` (0.5–1.5 m) | 3.5227 |
| `upper_width_m` (1.5–3.0 m) | 1.4381 |
| `floor_width_m` (0–0.5 m) | 3.432 |
| `visible_wall_height_m` | 3.5875 |
| `authored_wall_height_m` | 4.1375 |

The measurement is #376's VGGT result: `metres_per_vggt_unit = 4.6781`, declared
uncertainty **±13 %**, path length 3.1073 m measured and a 20.1795 m authored
extension. `registration_accepted=false` and `scale_calibrated=false` remain
true of the loft.

Input panorama used throughout:

| Item | Value |
|---|---|
| Path | `godot_walk/source_library/sources/video-22909eb734e4d8e2/hunyuan/attempt-001/panorama/panorama.png` |
| Size | 512×256 RGB, 200,955 bytes |
| SHA-256 | `cbcecb1e3c1d20b9d59e11b44a7fbc5082796798653e8d14ab06a4ba5b27e23d` |
| Provenance | #172 Hunyuan Panogen, attempt-001, seed 42, 512×256, 262.7 s |

All ten Hunyuan panoramas in the source library are 512×256, so this is not a
one-off size. No render or scene launch was performed for this note; the walk
commands are in section 7.

## 2. Current HunyuanWorld family: what it outputs, what it costs

Dates are the official release/news dates. "Weights" is the total file size of
the official Hugging Face repository, read from the Hugging Face API with
`?blobs=true`; it includes duplicate formats where the repo ships both
`pytorch_model.bin` and `model.safetensors`.

| Model / stage | Date | Output | Params / weights | Peak memory | Licence | Fits 12 GB? |
|---|---|---|---:|---|---|---|
| **HunyuanWorld-1.0** Panogen (PanoDiT + FLUX.1-Fill-dev) | 2025-07-26 | 360° equirectangular panorama PNG | PanoDiT LoRAs 478 MB each; repo 1.56 GB total; FLUX base 32 GB local cache | **13.80 GB** Lite, 23.14 GB full (official); **1.56 GiB measured in #172 at 512×256** | Tencent HunyuanWorld-1.0 Community | **Yes at 512×256**; the 13.80 GB official Lite setting does not fit |
| **HunyuanWorld-1.0** scenegen (`LayerDecomposition` + `WorldComposer`) | 2025-07-26 | 3 layered PLY meshes (`mesh_layer0..2.ply`), masks and inpainted layers | Same stack + MoGe v1 | **16.17 GB** Lite, 25.51 GB full (official) | Tencent HunyuanWorld-1.0 Community | **No** |
| **HunyuanWorld-1.0-lite** | 2025-08-15 | Same, with dynamic FP8 + SageAttention + DeepCache flags | Same weights; no separate model download | 13.80 / 16.17 GB; advertised for RTX 4090 (24 GB) | Same | **No** (16.17 > 12.28 GB) |
| **Voyager** | 2025-09-02 | RGB-D video and point-cloud sequence | 86.11 GB repo | **60 GB minimum at 540p** | Tencent Voyager Community | No |
| **HunyuanWorld-1.1 / WorldMirror** | 2025-10-22 | Depth, normals, cameras, point cloud, 3D Gaussians (no mesh head) | ~1.2 B; 5.06 GB | **~14 GB for 8 input images** (maintainer) | Tencent Mirror Community | Borderline; 8-view run does not fit |
| **HunyuanWorld-1.5 / WorldPlay** | 2025-12-18 | Streaming RGB video, 16-frame chunks; reconstruction possible downstream | 189.27 GB repo | 28 GB (sp=8) to 72 GB (sp=1); 60 GB training | Tencent WorldPlay Community | No; also not a mesh model |
| **HY-World-2.0** WorldMirror-2 | 2026-04-16 | Depth, normals, cameras, points, 3DGS | ~1.2 B; 5.05 GB subset | Not stated for 2.0; v1 is ~14 GB at 8 images | Tencent HY-World-2.0 Community | Unverified, likely borderline |
| **HY-World-2.0** HY-Pano-2 | 2026-05-11 | 360° panorama | **~80 B; 169.43 GB** | Not stated; 80 B weights alone exceed the card | Tencent HY-World-2.0 Community | No |
| **HY-World-2.0** WorldStereo-2 | 2026-05-18 | Panorama → 3DGS world expansion | ~17 B | Not stated | Tencent HY-World-2.0 Community | No |
| **HY-World-2.0** full world generation | 2026-04-16 | Meshes / 3DGS | 174.73 GB total | H20-class GPU, ~10 min per scene (paper as quoted) | Tencent HY-World-2.0 Community | No |

Key readings:

1. **The mesh export exists and is a PLY, not a calibrated asset.** `demo_scenegen.py`
   hard-codes `target_size = 3840` and `WorldComposer(resolution=(3840, 1920))`,
   then writes `mesh_layer{idx}.ply` per semantic layer. There is no metric
   scale step in the demo; MoGe v1 is up-to-scale. A PLY from this pipeline is
   visual-only until an operator supplies a scale convention.
2. **"Lite" is a flag set, not a smaller model.** The official repo's
   `--fp8_gemm --fp8_attention --cache` path on the same weights is what the
   announcement calls Lite. Its target is a 24 GB 4090; the table's 16.17 GB
   layering figure is still 3.89 GB above this card's 12.28 GB.
3. **The licence is not "non-commercial".** Every Tencent model here is a
   *Community* licence: use is limited to the Territory (worldwide excluding
   the EU, UK and South Korea), commercial use above 1 million monthly active
   users needs a separate grant, and output may not be used to improve another
   AI model. Outputs themselves are not claimed as Model Derivatives. The
   task description's "non-commercial" shorthand is inaccurate; whether the
   operator is inside the Territory is a legal question this note cannot answer.
4. **The successors move away from single-panorama mesh generation.** 1.1/2.0
   WorldMirror reconstructs from multi-view or video and outputs points/3DGS;
   1.5 is real-time video; 2.0's world generation is a four-stage 174 GB stack.
   None is a drop-in "panorama → walkable mesh" replacement on 12 GB.

### What actually blocks the geometry step

`demo_scenegen.py` constructs `LayerDecomposition` (FLUX inpaint + ZIM masks +
GroundingDINO) and a `WorldComposer` at 3840×1920. The composer loads MoGe v1
itself:

```
hy3dworld/models/world_composer.py:  self.depth_model = build_depth_model(device)
hy3dworld/utils/pano_depth_utils.py: model = MoGeModel.from_pretrained("Ruicheng/moge-vitl")
```

So the geometry prediction is MoGe, applied to 12 perspective views at 512²
and merged back to the ERP. The expensive parts are the 3840×1920 FLUX
decomposition and the mesh composition. A reduced `resolution`/`target_size`
was not tested and is not claimed to work; it is a possible future experiment,
not a recommendation.

## 3. Panorama depth models that could carry the geometry

All of these accept equirectangular input, either natively or via an official
panorama wrapper. Quality numbers come from the named official paper/table; the
metrics are **not** directly comparable across rows (scale-invariant vs metric,
AbsRel vs F1, different test resolutions).

| Model | Official source | Output / scale | Weights / params | Licence | Reported quality evidence | VRAM on 12 GB |
|---|---|---|---:|---|---|---|
| **MoGe v1** (`Ruicheng/moge-vitl`) | microsoft/moge; `moge infer_panorama` | ERP depth + point map + PLY/GLB; **up-to-scale** | 314 M; 1.26 GB | **MIT** | Scale-invariant AbsRel 0.1581 (Stanford2D3D), 0.1004 (Matterport3D), δ1 0.7902 / 0.9080 in DAP's comparison table | **Fits**; 12×512² views; ≤5 GB estimate |
| **MoGe-2** (`moge-2-vitl`, `-vits-normal`) | same repo, MoGe-2 paper | ERP depth + metric point map; **metric scale** | 326 M / 1.31 GB; 35 M / 140.6 MB (ViT-S) | **MIT** | MoGe-2 paper claims sharper geometry and metric scale; no independent panorama number checked | **Fits**; ViT-S is the smallest credible run |
| **UniK3D** (`unik3d-vits/vitb/vitl`) | lpiccinelli-eth/UniK3D, CVPR 2025 | Metric depth, rays, point cloud PLY; `Spherical` camera | 141.8 MB / 469.0 MB / 1.44 GB (single safetensors) | **CC BY-NC 4.0** | Panoramic 3D-point F1: 72.5 (S), 73.7 (B), **80.2 (L)**; perspective baselines 1.9–3.7 | **Fits**; ≤2 GB (S) to ~6 GB (L) estimate |
| **PanDA** (`panda_small/base/large`) | caozidong/PanDA, CVPR 2025 | Relative ERP depth (0–1) + optional point cloud | 24.8 M / 99.5 MB; 97.5 M / 390.6 MB; 335.3 M / 1.343 GB | **Apache-2.0** (code and HF weights) | Zero-shot AbsRel 0.1648 (S2D3D), 0.0888 (MP3D), δ1 0.7326 / 0.9209 (DAP's table) | **Fits at 256 height estimate**; official 1008×2016 needs **>40 GB** |
| **DAP** (Depth Any Panoramas) | Insta360-Research-Team/DAP, CVPR 2026, arXiv 2512.16913 | **Metric** ERP depth | DINOv3-L; 1.46 GB `model.pth` | **CC BY-NC 4.0** | S2D3D AbsRel 0.0921 / RMSE 0.382 / δ1 0.9135; MP3D 0.1186 / 0.751 / 0.8518; Deep360 0.0659 / 5.224 / 0.9525 | Unverified; trained at 512×1024; 6–10 GB estimate |
| **DepthMaster** | PolyU-VCLab/DepthMaster, NeurIPS 2026, arXiv 2606.12368 | Metric and relative depth; ERP via 6×518² cubemap | 1.54 GB `depthmaster.pt` | **MIT** | Claims MP3D AbsRel 5.79 vs UniK3D 8.14; metric 7.25 vs DAP 11.79 (percent); 531 ms at 1024×2048 on A100 | Unverified; 6 faces jointly, 8–12 GB estimate; needs a measurement |

### What the evidence does and does not establish

- **MoGe is the best first move** because it is the exact model HunyuanWorld
  already uses, it is MIT, it has an official `infer_panorama` command, and its
  package is pinned in `tools/hunyuan_runtime` (`moge` 2.0.0 at commit
  `0286b495…`) and the weights name matches that release. It is not the most accurate panorama model in 2026.
- **UniK3D is the strongest small panoramic metric option** (F1 80.2 for ViT-L,
  1.44 GB), but its CC BY-NC 4.0 licence matches research use only and it is a
  new dependency.
- **PanDA-S is the smallest credible model** (99.5 MB) and Apache-2.0, but it
  outputs relative depth and the official repo ships only a `panda_large.yaml`
  inference config; using the S/B checkpoints requires adapting
  `midas_model_type`. That is extra code, not a one-command experiment.
- **DepthMaster is the only permissive high-quality metric option** (MIT) and
  the newest, but its panorama path runs six 518² faces jointly and its VRAM is
  not stated. It is a candidate for a second experiment, not the first.
- **No official source reports quality at 512×256.** Published evaluation is at
  504×1008, 512×1024 or 1024×2048. Our panorama has 4× fewer pixels than 504×1008 and 16× fewer than 1024×2048;
  expect low-frequency depth and weak thin structures. This is
  unverified and is the main quality risk of the experiment.

## 4. How either route would feed the loft (or replace the boxes)

### 4.1 Depth as a cross-section measurement

A single ERP depth map is a shell around one viewpoint. At the spawn station it
can give left/right wall distance as a function of azimuth, and therefore a
waist/upper width for that station. It cannot give the 20 stations along the
20 m path: the panorama is one 360° observation, not a moving camera.

Concretely, a depth comparison would fill or check only these fields at station
0: `waist_width_m`, `upper_width_m`, `floor_width_m`, `visible_wall_height_m`.
Doing that honestly needs three things the current spec does not contain:

1. **Azimuth alignment.** The panorama's equirectangular centre is the seed
   view, but the loft's `heading_radians = 0.056365` is an authored path
   heading. Nothing in `geometry_spec.json` records the rotation between them.
   A width comparison without that rotation is meaningless.
2. **Scale.** MoGe v1 is up-to-scale. The #376 scale (`4.6781 m/unit`, ±13 %)
   is the only calibrated band. MoGe-2/DAP claim metric scale, but not on a
   synthetic Hunyuan panorama.
3. **Provenance.** The panorama is diffusion-generated, not captured. Its depth
   is inferred from synthetic pixels. It cannot establish source fidelity and
   must be labelled inferred, not measured.

For the canyon, this is a **regression in evidence quality** relative to #376:
VGGT measured real video frames; panorama depth would infer from generated
pixels. Keep #376 for the canyon.

### 4.2 Depth as a visual shell or a new room

Back-projecting the ERP depth gives a dense PLY/GLB around the panorama centre.
It can be a visual-only diorama (background behind authored collision), or a
starting point for a single-viewpoint room. It cannot supply collision, sockets,
a walkable polygon, or hidden surfaces. A generated panorama has no parallax;
the back side of every occluder is invented by the generator, not observed.

### 4.3 HunyuanWorld layered mesh

If a future machine or a reduced-resolution variant made scenegen fit, it would
produce three visual layers (`mesh_layer0..2.ply`) plus textures. Those are
still visual-only: no metric scale, no collision, no measured path. They could
replace authored wall detail or a panorama sky, but not the #378–#381 loft or
its same-mesh collider. On this machine the point is moot: 16.17 GB > 12.28 GB.

### 4.4 The box authoring is already gone

#377's 243 box slabs were replaced by #378's single loft. The remaining
authored quantities are the path extension, the rim height and the ring
profile. Panorama depth could inform the **profile** at one station, not the
**path**. Replacing the box authoring is no longer an open problem; replacing
the authored profile with measured profile is, and that is what #376 already
did along the path. A depth run does not simplify that.

### 4.5 If the operator wants a path-wide depth sweep

The only honest route is multi-view: sample panorama centres along the path,
generate a panorama at each (Panogen fits: 1.56 GiB, 262.7 s per 512×256
image), depth each, and fuse. For 20 stations that is roughly **88 minutes of
Panogen plus depth**, and the generated panoramas are not guaranteed to be
view-consistent. This is a much larger experiment than the one requested below
and is not recommended before the single-view result is reviewed.

## 5. Does the Hunyuan output "get geometry" on this hardware? Direct answer

| Question | Answer | Evidence |
|---|---|---|
| Can this machine generate a 512×256 Hunyuan panorama? | **Yes** | Measured 1.56 GiB peak, 262.7 s (#172) |
| Can it run HunyuanWorld 1.0 scene generation to PLY meshes? | **No** | Official Lite world layering 16.17 GB vs 12.28 GB card |
| Can it run the full (non-Lite) scene generation? | **No** | 25.51 GB layering; 26 GB+ even with pipeline offload |
| Can it run HunyuanWorld-1.0-lite on a 4090? | Yes, officially | 16.17 GB fits 24 GB 4090 |
| Can it run Voyager? | **No** | 60 GB minimum at 540p |
| Can it run WorldPlay? | **No** | 28 GB minimum (sp=8), 189 GB repo |
| Can it run HY-World 2.0 world generation? | **No** | 174.73 GB total, H20-class GPU |
| Can it run WorldMirror 1/2 reconstruction? | **Borderline/no** | ~5.05 GB weights; v1 ~14 GB peak at 8 images (v2 not stated) |
| Can it run a panorama depth model? | **Yes** | MoGe 1.26 GB, UniK3D 1.44 GB, PanDA-S 99.5 MB |

**So the answer to the issue's title is: the Hunyuan *pipeline* does not get
geometry on this hardware, but its *geometry component* (MoGe) does.** That
distinction was not visible when #346/#171–#178 judged the whole stack too big.

## 6. Recommended smallest experiment (authorization requested)

### Objective

Answer one question: **does MoGe panorama depth on the existing 512×256 canyon
panorama produce a wall profile that is stable enough to be worth a second
run?** Do not build a room, do not edit the loft, do not admit anything.

### Exact proposal

| Item | Value |
|---|---|
| Model | `Ruicheng/moge-vitl` (MoGe v1, 314 M) |
| Licence | MIT |
| Download | 1.26 GB (one `model.pt`) |
| Runtime | `/mnt/sharedOs/backrooms-track-a-runtime/hunyuan-env/bin/moge` (already installed, `moge` 2.0.0) |
| Input | the 512×256 canyon panorama, SHA-256 `cbcecb1e…b27e23d` |
| Command | see below |
| Peak VRAM | **≤5 GB estimate** (12 views at 512², batch size 1, ViT-L); not measured |
| Wall time | **<2 min estimate** (MoGe reports 60 ms/image on A100/3090 (FP16, ViT-L); 4070 Ti slower) |
| Disk | 1.26 GB weights + ~10 MB outputs |
| Network | one Hugging Face weight download |
| GPU renders | none; this is not a Godot capture |
| Side effects | writes only to a runtime directory; no repo, catalog, room or frozen file |

Exact command (not run):

```bash
export HF_HOME=/mnt/sharedOs/backrooms-track-a-runtime/hf-cache
cd /mnt/sharedOs/backrooms-workspace
/mnt/sharedOs/backrooms-track-a-runtime/hunyuan-env/bin/moge infer_panorama \
  -i godot_walk/source_library/sources/video-22909eb734e4d8e2/hunyuan/attempt-001/panorama/panorama.png \
  -o /mnt/sharedOs/backrooms-track-a-runtime/panorama-depth-382/moge-vitl \
  --pretrained Ruicheng/moge-vitl \
  --device cuda:0 \
  --batch_size 1 \
  --maps --ply
```

The CLI is the installed `moge infer_panorama --help` shown on 2026-12-09; it
accepts `--maps` (depth/mask/points/fov) and `--ply` (vertex-coloured mesh).
It hard-codes `from moge.model.v1 import MoGeModel`, which is why the first run
uses v1 and not the newer MoGe-2 weights.

An even smaller variant exists: MoGe-2 ViT-S (`moge-2-vits-normal`, 35 M,
140.6 MB, MIT). It is not a one-command run because the official panorama
script imports the v1 model class; using it needs a short script that keeps
`get_panorama_cameras` / `split_panorama_image` / `merge_panorama_depth` and
swaps in `moge.model.v2`. It also breaks exact parity with HunyuanWorld's
geometry stage, so it is the fallback if the 1.26 GB download is the obstacle,
not the first choice.

### Mechanical acceptance (design defaults, not aesthetic judgement)

- Depth contains no NaN/Inf on the non-sky region; report the finite fraction.
- Point-cloud extent is finite and ≤30 m; report min/max per axis.
- The spawn-facing left+right wall span is reported next to #376's 3.5227 m
  waist. A ±25 % band is the review trigger, not a pass/fail claim; the azimuth
  alignment is not established (section 4.1), so a mismatch is expected and
  must be explained, not hidden.
- Peak VRAM and wall time are sampled and recorded.
- Outputs are hashed and kept under the runtime directory; the evidence report
  records hashes, not the PLY itself.

### Authorization request

> Approve one guarded, unattended run of `moge infer_panorama` (MoGe v1 ViT-L,
> MIT, 1.26 GB download) on the existing 512×256 canyon panorama, batch size 1,
> on the RTX 4070 Ti, writing only to
> `/mnt/sharedOs/backrooms-track-a-runtime/panorama-depth-382/`. Estimated
> ≤5 GB VRAM, <2 min, no Godot render, no repo or catalog change. If the result
> is useful, approve a second run with UniK3D ViT-S (141.8 MB, CC BY-NC) for a
> cross-check; if not, stop and record the negative result.

Explicitly **not** requested: Hunyuan scenegen, FLUX, Voyager, WorldPlay,
WorldMirror, HY-World 2.0, any training, any catalog admission, any edit to
`slot-canyon-*`, `catalog.json`, `scripts/player.gd`, `project.godot` or
`MATERIAL_LANGUAGE.md`.

### Why not the alternatives first

- **HunyuanWorld scenegen:** 16.17 GB official Lite, no reduced-resolution
  evidence; would spend the authorization on a known OOM risk.
- **WorldMirror:** 5.05 GB weights but ~14 GB at 8 images; 8 images are the
  documented configuration, and a 1-image run is unverified. Also outputs
  points/3DGS, not a mesh.
- **DAP/DepthMaster:** better reported quality and metric scale, but 1.46–1.54 GB
  and unverified VRAM at 6–10 GB; keep as follow-ups after MoGe establishes
  whether this panorama carries usable depth at all.
- **UniK3D:** strongest small panoramic metric model, but CC BY-NC; use it as
  the cross-check once the operator has decided the research direction.

## 7. Reproduce / launch commands

No scene was launched for this note. These are the exact commands an operator
can use to walk the current candidates (GPU / `DISPLAY=:1` if needed):

```bash
cd /mnt/sharedOs/backrooms-workspace

godot4 --path godot_walk \
  res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-vertex-ao-v1/room.tscn
godot4 --path godot_walk \
  res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-displace-v1/room.tscn
godot4 --path godot_walk \
  res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v1/room.tscn
godot4 --path godot_walk \
  res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/room.tscn
```

The proposed depth command is in section 6. It is not a Godot command and
renders nothing.

Version checks run on 2026-12-09 (no code changed, so the large suites were not
re-run):

| Check | Result |
|---|---|
| `python3 godot_walk/scripts/version_table.py check` | exit 0, 44 entries, 0 failures |
| `python3 godot_walk/scripts/module_chain_versions.py check` | exit 0, `valid: true` |
| `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0, 2,748 seals checked, 0 problems |

## 8. Limitations and unknowns

- **No model was run.** Every quality and VRAM number is either official
  documentation or an estimate. The recommended experiment exists to replace
  estimates with measurements.
- **The panorama is synthetic.** MoGe depth on it is inferred, not measured;
  no claim about source fidelity is possible.
- **No 512×256 quality evidence.** All benchmarks are at 4–16× more pixels.
- **Azimuth alignment** between the panorama and the loft heading is unrecorded;
  a width comparison is not yet well-posed.
- **MoGe v1 scale** is not metric. MoGe-2/DAP metric claims are untested on
  this data. Do not set `scale_calibrated=true`.
- **WorldMirror 2.0 VRAM** is not stated; the ~14 GB figure is from v1's
  maintainer for 8 images and may not transfer.
- **HY-World 2.0 timing** ("~10 min on H20") is a paper claim quoted by a
  commenter in issue #2, not an independent benchmark.
- **Licence territory**: the Tencent Community licences exclude the EU, UK and
  South Korea. This note records the restriction; it does not resolve whether
  the operator's use is inside the Territory.
- **The task's "non-commercial" premise** is not what the Tencent text says;
  see section 2. MoGe/UniK3D/PanDA/DAP/DepthMaster licences are per-model and
  are recorded per row.

## Source-check log

All URLs fetched on **2026-12-09** (UTC) with `curl` or the Hugging Face API.
`sha256` is the hash of the exact response body used for the claim; `—` means
the claim came from a JSON API response whose hash is recorded in
`godot_walk/evidence/2026-12-09-panorama-depth-research/sources.json`.

| # | Source | URL | Status | sha256 (first 16) | Claim used |
|---:|---|---|---:|---|---|
| 1 | HunyuanWorld-1.0 README | https://raw.githubusercontent.com/Tencent-Hunyuan/HunyuanWorld-1.0/main/README.md | 200 | `44653ef2ea8d7787` | 1.0/lite news, model zoo, 4090 claim, FP8/cache flags, mesh export |
| 2 | HunyuanWorld-1 HF card | https://huggingface.co/tencent/HunyuanWorld-1/raw/main/README.md | 200 | `5563d706033fe467` | Licence id `tencent-hunyuanworld-1.0-community`; `image-to-3d` pipeline tag |
| 3 | HunyuanWorld-1.0 Licence | https://raw.githubusercontent.com/Tencent-Hunyuan/HunyuanWorld-1.0/main/LICENSE | 200 | `64d895381aeff6be` | Territory, 1 M MAU, no-improve-other-model clauses |
| 4 | HY-World-2.0 README | https://raw.githubusercontent.com/Tencent-Hunyuan/HY-World-2.0/main/README.md | 200 | `e1bf03337177e389` | 2.0 release dates, model zoo params, four-stage pipeline |
| 5 | HY-World-2.0 Licence | https://raw.githubusercontent.com/Tencent-Hunyuan/HY-World-2.0/main/License.txt | 200 | `26a9f951e4097f7f` | Community licence terms |
| 6 | HunyuanWorld-Mirror README | https://raw.githubusercontent.com/Tencent-Hunyuan/HunyuanWorld-Mirror/main/README.md | 200 | `fc8b5b96e0b64066` | 1.2 B, outputs, 8-view inference |
| 7 | Mirror Licence | https://raw.githubusercontent.com/Tencent-Hunyuan/HunyuanWorld-Mirror/main/License.txt | 200 | `5570ef846e6e560d` | Community licence terms |
| 8 | WorldPlay README | https://raw.githubusercontent.com/Tencent-Hunyuan/HY-WorldPlay/main/README.md | 200 | `868e2111930f5081` | 28–72 GB VRAM, 189 GB repo, video output |
| 9 | Voyager README | https://raw.githubusercontent.com/Tencent-Hunyuan/HunyuanWorld-Voyager/main/README.md | 200 | `090528fec8eceb0a` | 60 GB minimum, RGB-D/point-cloud output |
| 10 | Lite memory table | https://mp.weixin.qq.com/s/BzHIro5xbmPq6mGP1Sd1qA | 200 | JS page | Official Tencent Lite announcement: 26 GB→<17 GB; 23.14→13.80 GB panogen; 25.51→16.17 GB layering. `26 GB→<17 GB` is confirmed by the IT之家 reprint (2025-08-15); the per-stage table is confirmed by the pconline reprint (2025-08-20). The WeChat body is JS-rendered. |
| 11 | Lite reprint | https://www.ithome.com/0/875/715.htm | 200 | — | 26 GB → under 17 GB and the 4090 target |
| 11b | Lite table reprint | https://www.pconline.com.cn/focus/1964/19643854.html | 000 (blocked) | — | Per-stage table 23.14→13.80 GB and 25.51→16.17 GB, read via the search index; direct fetch was blocked |
| 12 | MoGe README | https://raw.githubusercontent.com/microsoft/moge/main/README.md | 200 | `b940dbb7c39bdc96` | MIT, panorama command, 2:1–1:2, 60 ms/image, model zoo |
| 13 | MoGe licence | https://raw.githubusercontent.com/microsoft/moge/main/LICENSE | 200 | `ad7d951c80c5fc2b` | MIT |
| 14 | MoGe v1 weights | https://huggingface.co/api/models/Ruicheng/moge-vitl?blobs=true | 200 | — | 1.26 GB `model.pt`, MIT |
| 15 | MoGe-2 ViT-S weights | https://huggingface.co/api/models/Ruicheng/moge-2-vits-normal?blobs=true | 200 | — | 140.6 MB total, MIT; 35 M per the model zoo |
| 16 | UniK3D README | https://raw.githubusercontent.com/lpiccinelli-eth/UniK3D/main/README.md | 200 | `eb16a548aeac0f77` | CVPR 2025, Spherical camera, F1 72.5/73.7/80.2, CC BY-NC |
| 17 | UniK3D weights | https://huggingface.co/api/models/lpiccinelli/unik3d-vitl?blobs=true | 200 | — | 1.435 GB single safetensors |
| 18 | PanDA README | https://raw.githubusercontent.com/caozidong/PanDA/main/README.md | 200 | `d5c9e6632173441b` | 24.8/97.5/335.3 M, 504 default, >40 GB at 1008×2016, relative depth |
| 19 | PanDA weights | https://huggingface.co/api/models/ZidongC/PanDA?blobs=true | 200 | — | 99.5 MB / 390.6 MB / 1.343 GB, Apache-2.0 |
| 20 | DAP README | https://raw.githubusercontent.com/Insta360-Research-Team/DAP/main/README.md | 200 | `32d17d0c000a0d52` | CVPR 2026, weights link |
| 21 | DAP licence | https://raw.githubusercontent.com/Insta360-Research-Team/DAP/main/LICENSE | 200 | `9cd15dd726b69664` | CC BY-NC 4.0 |
| 22 | DAP paper | https://arxiv.org/html/2512.16913 | 200 | `d709dfb91f48556c` | 512×1024 training; S2D3D/MP3D/Deep360 table; MoGe/PanDA/UniK3D comparison |
| 23 | DAP weights | https://huggingface.co/api/models/Insta360-Research/DAP-weights?blobs=true | 200 | — | 1.4607 GB `model.pth` |
| 24 | DepthMaster README | https://raw.githubusercontent.com/PolyU-VCLab/DepthMaster/main/README.md | 200 | `e8fefc173da753b0` | MIT, ERP 6×518, Quick Start |
| 25 | DepthMaster paper | https://arxiv.org/html/2606.12368 | 200 | `2c8b1cec01b55fc7` | Metric/relative claims; 5.79 vs 8.14; 7.25 vs 11.79; 531 ms |
| 26 | DepthMaster weights | https://huggingface.co/api/models/VCLab-PolyU/DepthMaster?blobs=true | 200 | — | 1.541 GB, MIT |
| 27 | Mirror VRAM | https://github.com/Tencent-Hunyuan/HunyuanWorld-Mirror/issues/4 | 200 | — | Maintainer: ~14 GB peak for 8 input images |
| 28 | HY-World 2.0 VRAM | https://github.com/Tencent-Hunyuan/HY-World-2.0/issues/2 | 200 | — | Paper's ~10 min on H20 quoted by a commenter |
| 29 | Regeneration flags | https://github.com/Tencent-Hunyuan/HunyuanWorld-1.0/blob/main/demo_scenegen.py | local | `bedbd1b4a0b2ed7e` | `target_size=3840`, `resolution=(3840,1920)`, `mesh_layer*.ply` |
| 30 | Local MoGe use | `/mnt/sharedOs/backrooms-track-a-runtime/HunyuanWorld-1.0/hy3dworld/utils/pano_depth_utils.py` | local | `de88a368c42f982f` | `MoGeModel.from_pretrained("Ruicheng/moge-vitl")`; 12 views at 512² |
| 31 | Local composer | `/mnt/sharedOs/backrooms-track-a-runtime/HunyuanWorld-1.0/hy3dworld/models/world_composer.py` | local | `1cd9d02d296a5c15` | `build_depth_model`; resolution 3840×1920 |
| 32 | Local runtime | `/mnt/sharedOs/backrooms-track-a-runtime/HunyuanWorld-1.0` | local | commit `57fa9f3a79eae1079c279968cdb9d82c75fa7c86` | Pinned checkout; `moge 2.0.0`; `moge infer_panorama --help` |

Pearls and caveats:

- Source #10 is the official Tencent announcement but its body is JavaScript;
  the numbers were read from the search-indexed text and cross-checked against
  two independent reprints (#11 and #11b). They are not a measurement on
  this machine.
- The 13.80 GB / 16.17 GB figures are the Lite configuration's advertised
  memory on a 4090. The **local** Panogen measurement at 512×256 (1.56 GiB) is
  lower because the local runner uses `sequential_cpu` offload and a small
  output. Do not compare the two as if they were the same configuration.
- Source #6/#27: the ~14 GB figure is for 8 images; fewer images may use less,
  but no official per-image table exists.

## Files

| File | Purpose |
|---|---|
| `docs/research/issue-382-panorama-depth-hunyuanworld.md` | This note |
| `godot_walk/evidence/2026-12-09-panorama-depth-research/REPORT.md` | Evidence report: verdict, hashes, checks, launch commands |
| `godot_walk/evidence/2026-12-09-panorama-depth-research/sources.json` | Machine-readable source log and API sizes |
| `godot_walk/evidence/2026-12-09-panorama-depth-research/input_manifest.json` | Input, hardware and local-checkout hashes |

No frozen file, library room, catalog entry, `scripts/player.gd`,
`project.godot` or `MATERIAL_LANGUAGE.md` was modified. No model was downloaded
or run. No capture was rendered. No catalog or layout eligibility changed.

## 9. Result of the authorized experiment (#384, 2026-12-09)

The experiment recommended in section 6 was authorized by the operator and run
once (#384, commit 8d86db7, evidence
`godot_walk/evidence/2026-12-09-moge-panorama-depth/REPORT.md`).

- **Ran on CPU.** The #346 guard blocked the GPU (free VRAM 4.7-5.95 GiB against
  the 8 GiB floor, because a foreign process held the card), so inference used
  the CPU fallback. No foreign process was touched.
- **Waist width agrees in magnitude only.** MoGe's shell gives 4.09 m at the
  panorama centre against the #376 station-0 waist of 3.52 m (+16.1 %), inside
  the pre-registered +/-25 % band. Not independent: both use the same assumed
  1.6 m eye height and the panorama is generated.
- **Vertical profile is inverted.** At 1.5-3.0 m above the floor MoGe gives
  5.43 m (ratio 1.33 to waist); #376 measured a narrowing slot, 3.50 m to
  1.40 m (ratio 0.40). The generated panorama is a flared canyon, not the
  measured slot.
- **Verdict: no-go** for validating or replacing the #376 stations, for
  collision, and for seeding a room. At most a low-value synthetic sanity check.
  The measured loft (#378-#381) remains the better geometry source. This closes
  the panorama-depth route opened by this note.
