# #382 — Panorama depth and the HunyuanWorld revisit: evidence report

Date: 2026-12-09. Attempt 1/20. **Research only.**

Status: **complete as research; the proposed experiment is not run and awaits
operator authorization.** No model was downloaded, no inference was run, no
scene was rendered, no room/catalog/frozen file was touched, nothing was pushed
or closed.

Deliverable: [`../../../docs/research/issue-382-panorama-depth-hunyuanworld.md`](../../../docs/research/issue-382-panorama-depth-hunyuanworld.md).

## Verdict in one paragraph

The Hunyuan *panorama* stage fits this RTX 4070 Ti at 512×256 (measured
1.56 GiB, 262.7 s in #172). The Hunyuan *geometry* stage does not: the official
HunyuanWorld-1.0-lite figures are 16.17 GB for world layering and 13.80 GB for
panorama generation on a 24 GB 4090, versus 12.28 GB here; the full model is
25.51 / 23.14 GB. Successors are larger (Voyager 60 GB, WorldPlay 28–72 GB,
HY-World 2.0 174.73 GB, WorldMirror ~14 GB at 8 images). However, HunyuanWorld
1.0's geometry prediction is separable: `WorldComposer` builds `MoGe`
(`Ruicheng/moge-vitl`), and MoGe alone is MIT, 1.26 GB, and has an official
`moge infer_panorama` command that fits this card. The recommended smallest
experiment is one MoGe run on the existing 512×256 canyon panorama; it is
requested, not performed.

## Inputs read (local, verified)

| Input | SHA-256 / value |
|---|---|
| `godot_walk/evidence/2026-12-09-canyon-loft/REPORT.md` | read; #378 2,214-triangle loft |
| `godot_walk/evidence/2026-12-09-canyon-uv/REPORT.md` | read; #379 UVs |
| `godot_walk/evidence/2026-12-09-canyon-displace/REPORT.md` | read; #380 2,882 triangles |
| `godot_walk/evidence/2026-12-09-canyon-vertex-ao/REPORT.md` | read; #381 AO, same geometry |
| `godot_walk/evidence/2026-12-09-vggt-measure-openworld/REPORT.md` | read; #376 scale ±13 % |
| `godot_walk/evidence/2026-12-09-measured-canyon-room/REPORT.md` | read; #377 station source |
| `docs/research/issue-256-open-world-ingestion.md` | read; open-world contract context |
| `godot_walk/source_library/sources/video-22909eb734e4d8e2/hunyuan/attempt-001/panorama/panorama.png` | 512×256, 200,955 bytes, `cbcecb1e3c1d20b9d59e11b44a7fbc5082796798653e8d14ab06a4ba5b27e23d` |
| `.../rooms/slot-canyon-vertex-ao-v1/geometry_spec.json` | `ef4476a8ebbf3fbca5ed1306fe6aebba3c9a32edb23d29a7bd546e0ac1f37811`; 20 stations, 2,882 triangles, 25 vertices/ring, 60 rings |
| `/mnt/sharedOs/backrooms-track-a-runtime/HunyuanWorld-1.0` | commit `57fa9f3a79eae1079c279968cdb9d82c75fa7c86` |
| `.../hy3dworld/utils/pano_depth_utils.py` | `de88a368c42f982fa367ca39b5d492b67eda634b266aea5b423ebf4c08aa62ae`; `MoGeModel.from_pretrained("Ruicheng/moge-vitl")`, 12 views at 512² |
| `.../hy3dworld/models/world_composer.py` | `1cd9d02d296a5c156ab1f8da91287449b504a1fce53f879430f694acfed0efdb`; 3840×1920 composer |
| `tools/hunyuan_runtime/pyproject.toml` | `moge` pinned to Microsoft MoGe commit `0286b495…`, installed `moge` 2.0.0 |

Hardware snapshot, 2026-12-09T06:36Z:

```
NVIDIA GeForce RTX 4070 Ti, 12282 MiB, 1302 MiB used, 0 % util, driver 595.99.02
Mem: total 67,058,511,872 B, available 16,257,155,072 B
nproc: 24
godot4 4.6.3.stable.official.7d41c59c3
```

## What was checked

Every external claim in the note has a URL, HTTP status and check date in the
source-check log there. The machine-readable version is
[`sources.json`](sources.json); the input/hardware hashes are in
[`input_manifest.json`](input_manifest.json).

Official sources read (all 2026-12-09):

- HunyuanWorld-1.0 README, model card and Licence.
- HY-World-2.0 README and Licence; WorldMirror README and Licence; WorldPlay
  README; Voyager README.
- Tencent's Lite announcement (memory table) plus two independent reprints.
- MoGe README/Licence and Hugging Face weight sizes.
- UniK3D README and weights.
- PanDA README and weights.
- DAP README, licence, paper and weights.
- DepthMaster README, paper and weights.
- GitHub issues for WorldMirror VRAM and HY-World 2.0 VRAM.

Weight totals were read from the Hugging Face API with `?blobs=true`; the note
records both the repo total and the single weight file where they differ. No
model file was downloaded.

## Mechanical checks

No code changed, so the full `godot_walk/scripts` and `scripts/splat_pipeline`
suites were not re-run. The required version checks were run:

| Check | Command | Result |
|---|---|---|
| Version table | `python3 godot_walk/scripts/version_table.py check` | exit 0, 44 entries, 0 failures |
| Module chain | `python3 godot_walk/scripts/module_chain_versions.py check` | exit 0, `valid: true` |
| Library postcheck | `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0, 2,748 seals, 0 problems |

Frozen files were not modified: `catalog.json`, library rooms,
`scripts/player.gd`, `project.godot`, `scenes/player.tscn` and
`MATERIAL_LANGUAGE.md` are byte-unchanged. No catalog entry, layout eligibility,
decision or adaptation record was created.

## Captures and renders

**None.** This is a research task; no Godot scene was launched and no GPU
render was made, so there is no matched capture set. The current-scene walk
commands (for the operator) are recorded in section 7 of the note:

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

The proposed depth command (not run) is in section 6 of the note:

```bash
export HF_HOME=/mnt/sharedOs/backrooms-track-a-runtime/hf-cache
/mnt/sharedOs/backrooms-track-a-runtime/hunyuan-env/bin/moge infer_panorama \
  -i godot_walk/source_library/sources/video-22909eb734e4d8e2/hunyuan/attempt-001/panorama/panorama.png \
  -o /mnt/sharedOs/backrooms-track-a-runtime/panorama-depth-382/moge-vitl \
  --pretrained Ruicheng/moge-vitl --device cuda:0 --batch_size 1 --maps --ply
```

## Findings that change the earlier judgement

1. **The whole-stack "too big" verdict was correct but coarse.** Panogen fits
   at 512×256 (1.56 GiB measured); the geometry stage is 16.17 GB because of
   FLUX layering plus a 3840×1920 composer, not because depth prediction is
   expensive.
2. **HunyuanWorld's geometry component is MoGe v1.** `pano_depth_utils.py` is
   the authoritative local evidence. A MoGe run reproduces that component
   without the 16 GB stack.
3. **The task's "non-commercial" premise is inaccurate.** The Tencent models
   use Community licences with a Territory exclusion (EU/UK/South Korea) and a
   1 M MAU commercial threshold, not a blanket non-commercial clause.
4. **No official panorama-depth benchmark is at 512×256.** Quality at our
   resolution is unverified; this is why the first experiment is diagnostic.
5. **One panorama cannot replace the 20-station loft.** It gives one
   viewpoint's shell and has no recorded azimuth alignment to the path
   heading. Depth can validate or seed, not replace, the #376 sweep.

## Pending the operator

- Authorize or decline the single MoGe run in section 6 of the note.
- Decide whether inferred depth from a synthetic panorama is admissible as
  evidence at all; this research treats it as inferred, never measured.
- Decide whether to spend a second run on UniK3D ViT-S (141.8 MB, CC BY-NC) for
  a cross-check, or stop after the first result.
- Any use of Hunyuan geometry, catalogue admission, scale claim or room edit
  remains a separate operator workflow.

## Files

| File | Purpose |
|---|---|
| `docs/research/issue-382-panorama-depth-hunyuanworld.md` | The research note and source-check log |
| `godot_walk/evidence/2026-12-09-panorama-depth-research/REPORT.md` | This report |
| `godot_walk/evidence/2026-12-09-panorama-depth-research/sources.json` | Source URLs, statuses, hashes, key facts |
| `godot_walk/evidence/2026-12-09-panorama-depth-research/input_manifest.json` | Hardware, input, local checkout and spec hashes |
