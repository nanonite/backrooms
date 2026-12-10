# #388 — Cave-mapping research evidence stub

Date: 2026-12-10. Attempt 1/20. **Research only, non-commercial.** No dataset
archive, point cloud or model weight was downloaded; no model was run; no scene
was rendered; no room, catalog entry, layout flag or frozen file was edited.
Nothing was pushed or closed.

Deliverable: [`../../../docs/research/issue-388-cave-mapping.md`](../../../docs/research/issue-388-cave-mapping.md).
Machine-readable sources: [`sources.json`](sources.json).

## Verdict in one paragraph

**The cave-survey route is the only one that feeds the #378–#385 loft without a
new geometry bridge, and LiDAR is the only route that supplies real metric
geometry — but neither is a drop-in.** The loft consumes per-station
`waist_half_width_m`, `ceiling_height_m`, position and heading; a survey's
`[width, height]` cross-section maps almost directly, yet in the open
ERC-Karst catalogue only 66 of 402 network subsets carry cross-sections on more
than half their stations, and the median subset carries none. A CC0 lava-tube
LiDAR crop is only 7.56 MB, but the point-cloud → station slicer does not
exist. 360 SfM is now real (COLMAP has a native `EQUIRECTANGULAR` panorama
pipeline; OpenSfM has a spherical model), but it replaces the capture, not the
scale anchor. Metric monocular depth is cheap (99 MB–1.9 GB) and unproven in
caves; #384's MoGe run inverted the vertical profile. The recommended smallest
experiment is the CC0 Valentine Cave 10 cm tube cloud, sliced on CPU into 20
stations and compared with #376 — no GPU and no weights.

## Inputs read (local)

| Input | SHA-256 (first 20) |
|---|---|
| `godot_walk/evidence/2026-12-09-vggt-measure-openworld/REPORT.md` (#376) | `ba612648b2b617953a09` |
| `docs/research/issue-382-panorama-depth-hunyuanworld.md` (#382, §9) | `34444ba9f7dd2ede9631` |
| `godot_walk/evidence/2026-12-10-resolution-ladder/REPORT.md` (#386) | `5df2f89525604ae75ff2` |
| `godot_walk/evidence/2026-12-09-canyon-loft/REPORT.md` (#378) | `adf97601d5a20bcdf2b7` |
| `godot_walk/evidence/2026-12-09-canyon-uv/REPORT.md` (#379) | read |
| `godot_walk/evidence/2026-12-09-canyon-displace/REPORT.md` (#380) | read |
| `godot_walk/evidence/2026-12-09-canyon-vertex-ao/REPORT.md` (#381) | read |
| `godot_walk/evidence/2026-12-09-measured-loft-generalize/REPORT.md` (#383) | `8a7cd25c374c3ecc5062` |
| `godot_walk/evidence/2026-12-09-moge-panorama-depth/REPORT.md` (#384) | read |
| `godot_walk/evidence/2026-12-09-canyon-fix-v2/REPORT.md` (#385) | read |
| `slot-canyon-loft-v2/geometry_spec.json` | `50041ebb27bc4eda5417` |
| `industrial-hall-loft-v1/geometry_spec.json` | `c668e60f2bac1f4b6fbc` |

The two builder scripts were read as the input contract:
`general_loft_mesh.gd` (station keys at lines 136–140; `_ring_profile()` always
appends a ceiling at lines 185–210) and the canyon `loft_mesh.gd` (25-vertex
subdivided open ring). `player.tscn:5-7` gives the 0.6 m × 1.2 m capsule used
for the walkability check.

## What was checked

Fifty-one text/metadata sources were read on 2026-12-10 (UTC): COLMAP camera and
panorama source, OpenSfM docs, the KarstConduitCatalogue ESSD paper and
supplement, the NASA Valentine Cave item, the Zenodo mine-tunnel record, the
ERC-Karst survey catalogue, BGS, Sketchfab, CyArk, OpenTopography, Therion, the
four metric-depth model repos and their weight listings, and the arXiv
abstracts. Every claim in the note carries an `S#` resolved in the note's
source-check log; `sources.json` holds URL, HTTP status, byte count and full
SHA-256.

Two checks were blocked and are recorded as negative results, not papered over:

- Smithsonian 3D (Liang Bua cave object and its API) returned **403 /
  "site temporarily unavailable"**.
- `openheritage3d.org` returned **000** (unreachable).

The KarstConduit article and supplement are clearly CC BY 4.0; the dataset's
SwissUBase usage-licence tab is client-rendered and could not be read without a
browser, so the dataset-level licence is an explicit pre-download check.

## Authorization requests

No download was made. The smallest experiment needs one file:

| Item | Size | Licence | Purpose |
|---|---:|---|---|
| NASA TubeX Valentine Cave `Valentine_TUBE_UTM_10cm.copc.laz` | 7,564,452 B | **CC0-1.0** | 20-station cross-section extraction on CPU |
| Optional: same item, 1 cm tube LAZ | 631,409,731 B | CC0-1.0 | only if 10 cm is too sparse |
| Optional: Seefeldhoele survey CSV trio | ~40 KB | CC BY-NC-SA 4.0 | direct LRUD → spec mapping test |
| Optional: KarstConduit Grotte de la Sourde 5 cm cloud | 25 MB | article CC BY 4.0; confirm dataset licence | natural limestone conduit with centreline |
| Optional: Depth Anything V2 metric small | 99.2 MB | Small-family Apache-2.0 | cheapest metric-depth baseline |

Deferred, not requested: NASA Indian Tunnel 2.07 GB (research-only), Zenodo
mine tunnel 645 MB (CC BY 4.0), Sketchfab cave clouds (CC BY, no centreline),
BGS Nottingham E57 (OGL, archive request). No model weight is needed for the
primary experiment.

## Mechanical checks

No code changed. Required checks:

| Check | Command | Result |
|---|---|---|
| Script suite | `python3 -m pytest -q godot_walk/scripts` | **2071 passed, 5 skipped, 96 subtests passed** in 432.22 s |
| Version table | `python3 godot_walk/scripts/version_table.py check` | exit 0, 44 entries, 0 failures |
| Module chain | `python3 godot_walk/scripts/module_chain_versions.py check` | exit 0, `valid: true`, 0 errors |
| Library postcheck | `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0, 2,748 seals, 0 problems |

Frozen files were not modified: `catalog.json`, library rooms,
`scripts/player.gd`, `project.godot`, `scenes/player.tscn` and
`MATERIAL_LANGUAGE.md` are byte-unchanged. No catalog entry, layout
eligibility, decision or adaptation record was created. No Hunyuan, VGGT or
MoGe run was made.

## Files

| File | Purpose |
|---|---|
| `docs/research/issue-388-cave-mapping.md` | Research note: routes, licences, GPU fit, generator mapping, smallest experiment |
| `godot_walk/evidence/2026-12-10-cave-mapping-research/REPORT.md` | This stub |
| `godot_walk/evidence/2026-12-10-cave-mapping-research/sources.json` | 51 sources with status, size and full SHA-256 |
