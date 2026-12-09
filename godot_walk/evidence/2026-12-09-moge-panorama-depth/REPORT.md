# #384 — MoGe panorama depth on the canyon Hunyuan panorama

Date: 2026-12-09. Attempt 1/20. Non-commercial research only.
Inputs read: #382 (`docs/research/issue-382-panorama-depth-hunyuanworld.md`,
`2026-12-09-panorama-depth-research/REPORT.md`), #376
(`2026-12-09-vggt-measure-openworld/REPORT.md` and its `measurement/A.json` /
`measurement/B.json`), and #383 (`2026-12-09-measured-loft-generalize/REPORT.md`)
which finished before this run started.

Status: **authorized research test, complete.** One `moge infer_panorama` run
was made on the existing 512×256 canyon panorama. Nothing was registered,
calibrated, admitted to the catalog, pushed or closed. No library room,
`catalog.json`, layout flag or frozen file was edited.

## Verdict

**MoGe v1 runs on this panorama and its depth is internally consistent, but it
does not validate the #376 spawn cross-section and should not seed a room.**

The one positive number is the waist-width order of magnitude. At the
equirectangular centre — the only axis the panorama's provenance justifies —
MoGe's shell gives a **4.09 m waist span** against the #376 station-0 waist of
**3.52 m** (+16.1 %) and the 20-station cohort median of **3.50 m** (+16.8 %).
That sits inside the ±25 % review band #382 pre-registered, so it is a
consistent magnitude. It is **not independent confirmation**: both numbers use
the same assumed 1.6 m eye height, the panorama is generated pixels, and the
azimuth link between the panorama centre and the loft heading is still not
recorded.

The decisive negative is the vertical profile. At 1.5–3.0 m above the
panorama's own floor the shell is **5.43 m** wide at the centre axis, i.e.
**wider** than at waist height (ratio 1.33). #376 measured the opposite and
most stable shape: a slot that narrows from 3.50 m at waist to **1.40 m** at
1.5–3.0 m (ratio 0.40), reproducible to 1.7 % between samplings. The generated
panorama is a flared canyon, not the measured slot, and MoGe is faithfully
reporting that difference. A waist check that agrees to 16 % while the profile
inverts cannot validate a cross-section; it only says the generator drew a
plausibly narrow canyon.

Consequently: **no-go** for replacing or validating the #376 stations, for
collision, for the frozen room contract, or for seeding a new room from the
PLY. **Conditional, low-value go** only as a synthetic sanity-check input if a
future room is authored from a panorama anyway; the existing authored loft
remains the better source of geometry.

## 1. Resource guard and precision — what actually ran

The #346 guard ran first, exactly as required. It **refused GPU execution**
because a foreign operator process (the qwen benchmark server named in the
run direction) held the card:

| Guard step | Measurement |
|---|---|
| Free VRAM at preflight | 6,383,730,688 B = **5.95 GiB** |
| #346 GPU start floor | 8 GiB |
| Result | **blocked**, short by 2.05 GiB |
| Host RAM available (incl. reclaimable ARC) | 43.23 GiB (floor 32 GiB) |
| Free swap | 76.48 GiB (floor 16 GiB) |
| Foreign compute PID before / after | `1444480` before, `1448451` after |
| Action taken on the foreign process | **none** — only `nvidia-smi` queries and `ps` reads |

The foreign PID changed on its own during the run (the benchmark restarted;
free VRAM moved between 5.95 GiB and 4.69 GiB, still below the 8 GiB floor).
This worker never signalled, killed or paused it. The GPU was not used at all.
Every VRAM figure above is a device-wide `nvidia-smi` total (the foreign process
plus anything else on the card), never this run's own allocation.

**CPU fallback, recorded.** With VRAM at zero the command ran on CPU under the
same #346 RAM/swap policy (VRAM floors relaxed to 0, `policy_version`
`hunyuan-sequential-offload-3`; record in
[`records/guard_cpu.json`](records/guard_cpu.json)).

**Precision.** `moge infer_panorama` hard-codes the model's default
`use_fp16=True`. On CPU torch rejects float16 autocast and the path is ~90×
slower: a 512×512 view took **365.9 s** with `use_fp16=True` against
**4.1 s** with fp32 (same 12 threads, synthetic tensor; see
[`records/precision_probe.txt`](records/precision_probe.txt)). The runner
therefore invokes the unmodified CLI click command with the default patched to
`use_fp16=False` on CPU only; on CUDA the same shim would leave fp16 enabled.
Everything else — 12-view split, merge, EXR/PNG/PLY writers — is the CLI's own
code.

| Run quantity | Value |
|---|---|
| Device | **CPU**, 12 torch threads |
| Precision | float32 (CPU fp16 rejected by torch) |
| Batch size | 1 |
| Model load + 12 views + merge + writers | **69.3 s** |
| Guarded wall time (incl. sampling overhead) | **73.45 s** |
| Peak process-group RSS | 2,951,536,640 B = **2.75 GiB** |
| Guard stop reason | none; exit code 0 |

The #382 estimate was “≤5 GB VRAM, <2 min”. The CPU fallback met the time
estimate and used 2.75 GiB of host RAM with no VRAM.

## 2. Exact command and artifacts

```bash
export HF_HOME=/mnt/sharedOs/backrooms-track-a-runtime/hf-cache
cd /mnt/sharedOs/backrooms-workspace
E=godot_walk/evidence/2026-12-09-moge-panorama-depth
PY=/mnt/sharedOs/backrooms-track-a-runtime/hunyuan-env/bin/python
$PY -I $E/scripts/run_with_guard.py \
  --label moge-vitl-canyon \
  --gpu-record $E/records/guard_gpu.json \
  --cpu-record $E/records/guard_cpu.json -- \
  $PY -I $E/scripts/run_cli_cpu.py \
    --input godot_walk/source_library/sources/video-22909eb734e4d8e2/hunyuan/attempt-001/panorama/panorama.png \
    --output /mnt/sharedOs/backrooms-track-a-runtime/panorama-depth-384/cli \
    --pretrained Ruicheng/moge-vitl --device cpu --batch-size 1 --threads 12 \
    --label moge-vitl-canyon --record $E/records/cli_run.json
```

`run_cli_cpu.py` calls `moge.scripts.infer_panorama.main(args=[--maps, --ply, …])`
with the precision default described above. The 1.26 GB weights were fetched by
the CLI's own `from_pretrained` into the authorized runtime cache; no other
download was made. The download itself was not separately timed.

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| input `panorama.png` | 200,955 | `cbcecb1e3c1d20b9d59e11b44a7fbc5082796798653e8d14ab06a4ba5b27e23d` |
| `model.pt` (HF rev `ad326bfb…`) | 1,256,823,446 | `da96b09a0485a3c45a5aa455e67743c8b4efc4dd8437c1f2aa93c2b4303d957f` |
| `depth.exr` | 491,209 | `a86cfeb5ef0bde3d1db5bcd13bec3286e388bdbbc40bbf4fddb8dbae5bb206d0` |
| `depth_vis.png` | 94,320 | `db201cefba466dbe4e6feda14d944a9498358466864070816238691ce0ebf7fa` |
| `mask.png` | 1,039 | `0852e14f0055d29f0fa4ef6ba6d286204fa5bae317ddf177eaa474899d22c89d` |
| `points.exr` | 1,484,673 | `4e8959f8d1df8b7554c2b5372aa8073d15bfc6ea631238bfb4e6000e1659caca` |
| `mesh.ply` (vertex-coloured shell) | 3,895,315 | `7bf4b762a39fe048ccc32aafea7ed215a8fc1e323245fddfef48cb8d84665ed2` |
| `image.jpg` (re-encoded input) | 49,245 | `73f3215126053de7b5176ccb2f36db971c66a440b70f04eef5f9362697e09a59` |

The depth, point map and PLY stay under
`/mnt/sharedOs/backrooms-track-a-runtime/panorama-depth-384/cli/panorama/`
because they are runtime artifacts. The report keeps the hashes. Visual
inspection files are also runtime artifacts, because every image extension is
git-ignored under `godot_walk/evidence/`:

```
/mnt/sharedOs/backrooms-track-a-runtime/panorama-depth-384/visuals/
  depth_vis.jpg   mask.jpg   cross_section.jpg
```

Full machine record:
[`records/input_manifest.json`](records/input_manifest.json),
[`records/environment.json`](records/environment.json),
[`records/cli_run.json`](records/cli_run.json).

Environment: Python 3.10.20, torch 2.5.0+cu124, `moge` 2.0.0, numpy 1.24.1,
RTX 4070 Ti / driver 595.99.02, Ryzen 9 7900X.

## 3. Depth output

The merged ERP depth is 512×256, the same size as the input.

| Quantity | Value |
|---|---|
| Non-finite pixels (NaN/Inf) | **0** (finite fraction 1.000) |
| MoGe validity mask | **96.11 %** of pixels |
| Finite **and** masked (non-sky) | **96.11 %** |
| Upward directions (≥60° elevation) valid | **82.1 %** — only the visible sky patch is masked |
| Depth range (ray distance) | 0.489–6.739 units, median 0.891 |
| Point extent, horizontal | max 10.37 m, p99 7.41 m |
| Point extent, height above the anchored floor | −0.84 to 20.99 m |
| Point extent, x / y | −10.35…2.32 m / −3.01…3.40 m |

The ≤30 m extent criterion passes. There are **no NaN/Inf on the non-sky
region**, in fact none anywhere. Note that MoGe v1 still assigns finite depth
to much of the sky it masks; the 96.11 % figure is the validity mask, not a
geometric truncation. Upward rays are **82.1 % valid**: the model fills most of
the upper hemisphere with wall geometry and masks only the bright sky patch.
That is generated geometry, not a measured ceiling, and it does not corroborate
the #376 open-sky result — it is the reason the "wall tops" below reach 10 m.

## 4. Cross-section method and its assumptions

`scripts/panorama_geometry.py` (called by `scripts/measure_panorama_depth.py`)
back-projects the ERP depth onto the unit sphere using MoGe's own convention (v=0 is +Z, v=0.5 is the horizon), then:

1. **Floor anchor.** Median downward distance at ≥70° below the horizon is the
   camera height in MoGe units: **0.5504 units** (p10 0.5185, p90 0.6320, i.e.
   −5.8 %/+14.8 %). Declaring that 1.6 m — the same anchor #376 used — gives
   **2.907 m per MoGe unit**.
2. **Bands.** Height above that floor is binned into #376's three bands:
   floor 0–0.5 m, waist 0.5–1.5 m, upper 1.5–3.0 m.
3. **Per-azimuth wall radius.** In each 2° azimuth bin the median horizontal
   radius of in-band, valid pixels is the wall distance for that band.
4. **Path-axis sweep.** For every candidate path azimuth (0–178°, 2° step) the
   width is the sum of the left and right wall radii 90° away (median over a
   ±15° window each side). The narrowest axis is the canyon's cross-section;
   the axis is reported so the result does not depend on choosing a heading.

The method assumes a locally vertical wall shell and a horizontal floor. It
cannot separate a near floor surface from a wall base in the floor band, so the
floor row below is **not** used in the comparison.

## 5. Comparison with #376

Widths in metres after the declared 1.6 m eye-height scale. #376 A and B are
the two independent 20-frame VGGT samplings; “station 0” is the spawn frame.

| Band | MoGe at ERP centre | MoGe narrowest axis | #376 A median | #376 B median | #376 station 0 | Centre vs station 0 |
|---|---:|---:|---:|---:|---:|---:|
| Floor 0–0.5 m | 1.65 | 1.62 | 3.74 | 3.76 | 3.43 | −52 % (not comparable, see §4) |
| **Waist 0.5–1.5 m** | **4.09** | **4.07** (axis 174°) | **3.50** | **3.50** | **3.52** | **+16.1 %** |
| Upper 1.5–3.0 m | 5.43 | 5.28 (axis 156°) | 1.40 | 1.33 | 1.44 | **+278 %** |

| Shape quantity | MoGe | #376 |
|---|---:|---:|
| Waist width, min / median / max over axes | 4.07 / 4.49 / 7.43 | 3.39 / 3.50 / 4.82 (per station) |
| Upper ÷ waist | **1.26–1.33** | **0.40** |
| Declared scale | 2.907 m/unit from 0.5504 units @ 1.6 m | 4.678 m/unit from 0.3420 units @ 1.6 m |
| Eye-height sensitivity (−0.1 / +0.1 m) | 3.81 / 4.32 m waist | ±13 % band including drift |
| Azimuth alignment | argmin 6° from ERP centre | loft heading 0.056 rad, rotation to panorama unrecorded |

Readings:

- **Waist width is in the same class.** 4.09 m vs 3.52 m is a 16 % difference,
  the same order and inside #382's ±25 % band. But the sensitivity to the
  unrecorded generator eye height is large: at an implied 2.0 m the same shell
  would read 5.1 m (+45 %). This is a coincidence check, not a measurement.
- **The slot profile is inverted.** #376's most reproducible finding is that
  the canyon narrows with height (3.50 → 1.40 m, 1.7 % between samplings).
  MoGe's shell widens (4.09 → 5.43 m). This is not noise: it is what the
  generated panorama shows — the depth visualisation brightens (recedes)
  upward on both walls. Because the wall radius increases monotonically from
  the waist band to the upper band, the inversion does not depend on the
  eye-height scale. The panorama is a flared canyon.
- **Floor band is not comparable.** A 360° shell samples the near floor
  surface in the 0–0.5 m band rather than the wall base, which is why it reads
  1.65 m. It is shown for completeness and excluded from the verdict.
- **Wall height.** MoGe's shell reaches 10.2 m median / 17.7 m p90 above the
  anchored floor (max 21.0 m). The panorama sees its own invented rim, so this
  neither confirms nor raises #376's 3.6 m *visible lower bound*. It is
  generated geometry, not evidence about the real canyon.
- **Azimuth.** The narrowest axis (174°) is 6° from the ERP centre (180°). The
  panorama centre is the seed view (#382 §4.1), so this is a consistency hint
  that the shell's corridor runs where the generator's view ran. It is not a
  recorded calibration between the ERP and `heading_radians = 0.056365`.

## 6. Direct answers

**Can it validate a spawn cross-section?** No. It produces one number (waist
width) that agrees in magnitude, with the same 1.6 m assumption baked into
both sides, and it contradicts the measured vertical profile, which is the
more stable part of #376. Validation needs independent evidence; this is
inference on synthetic pixels, and it disagrees where it is checkable in
shape.

**Can it seed a room?** No, not better than what exists. The PLY is a
single-viewpoint shell of a generated scene: no parallax, no observed back
sides, 12-view merge seams, no collision truth, no metric scale, and a profile
that is against the measured source. The accepted loft already carries
measured stations; the panorama adds a visual backdrop at best.

**Was the experiment worth running?** Yes, as a cheap, decisive negative. It
establishes that the 512×256 Hunyuan panorama carries usable low-frequency
depth (no NaN/Inf, 96 % valid, extent < 21 m) but not a slot profile, and it
closes the “MoGe might replace VGGT here” question without touching the GPU or
the catalog. A second model (UniK3D is CC BY-NC, not MIT) is not justified by
this result.

## 7. Reproduce the measurement and the plot

```bash
cd /mnt/sharedOs/backrooms-workspace
E=godot_walk/evidence/2026-12-09-moge-panorama-depth
PY=/mnt/sharedOs/backrooms-track-a-runtime/hunyuan-env/bin/python
R=/mnt/sharedOs/backrooms-track-a-runtime/panorama-depth-384/cli/panorama
VIS=/mnt/sharedOs/backrooms-track-a-runtime/panorama-depth-384/visuals

$PY -I $E/scripts/measure_panorama_depth.py \
  --depth-exr $R/depth.exr --mask-png $R/mask.png \
  --vggt-measure godot_walk/evidence/2026-12-09-vggt-measure-openworld/measurement/A.json \
  --vggt-measure godot_walk/evidence/2026-12-09-vggt-measure-openworld/measurement/B.json \
  --out $E/records/measurement.json --csv-out $E/records/cross_section_axes.csv \
  --visuals-dir $R --copy-to $VIS

$PY -I $E/scripts/plot_cross_section.py \
  --measurement $E/records/measurement.json \
  --csv $E/records/cross_section_axes.csv \
  --vggt-measure godot_walk/evidence/2026-12-09-vggt-measure-openworld/measurement/A.json \
  --vggt-measure godot_walk/evidence/2026-12-09-vggt-measure-openworld/measurement/B.json \
  --out $VIS/cross_section.jpg
```

## 8. Checks

Run on 2026-12-09 after the run and the report draft. The command log is
[`records/checks.txt`](records/checks.txt).

| Check | Result |
|---|---|
| Evidence unit tests `python3 -m pytest -q $E/scripts` | 10 passed |
| `ruff check` / `ruff format --check` on the new scripts | clean |
| `python3 -m pytest -q godot_walk/scripts` | **2 071 passed, 5 skipped, 96 subtests** (465.95 s), exit 0 |
| nerfstudio `python -m pytest -q scripts/splat_pipeline/tests` | **937 passed** (157.80 s), exit 0 |
| `version_table.py check` | exit 0, 44 entries, 0 failures |
| `module_chain_versions.py check` | exit 0, `valid: true` |
| `library_upgrade.py postcheck` | exit 0, no problems |
| Working tree | only this evidence directory is new |

No frozen file changed — `godot_walk/room_catalog/catalog.json`,
`godot_walk/scripts/player.gd`, `godot_walk/project.godot` and
`godot_walk/room_catalog/MATERIAL_LANGUAGE.md` are byte-unchanged and their
current hashes are in `records/input_manifest.json`. No library room, catalog
entry or `layout_eligible` flag was modified. No bulk Hunyuan run, no
`#342`–`#344` work, no push, no close.

## 9. Limitations

- **Synthetic input.** Every depth value is inferred from generator pixels;
  the panorama has no parallax and its back sides are invented. Nothing here
  is a measurement of the real Antelope source.
- **One viewpoint.** A single ERP shell is one observation at the panorama
  centre, not the 20-station path. A path-wide comparison needs multi-view
  capture or 20 generated panoramas, which this task did not authorize.
- **CPU precision and scale.** The run is float32 on CPU because fp16 autocast
  is unsupported there. MoGe v1 is up-to-scale; the 2.907 m/unit value is
  declared from an assumed 1.6 m generator eye height, and that height is not
  known.
- **Azimuth alignment is still open.** The 6° agreement between the narrowest
  axis and the ERP centre is suggestive, not a recorded rotation between the
  panorama and the loft heading.
- **The ±25 % band is a review trigger, not a quality claim.** The waist
  agreement is offered with that caveat and should not be quoted as
  validation.
- **No GPU inference was tested.** The GPU guard was refused by a foreign
  process, so this report says nothing about GPU fp16 output, speed or memory.
