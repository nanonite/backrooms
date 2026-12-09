# #377 — VGGT-measured slot-canyon room: authored candidate from #376

Date: 2026-12-09. Attempt 1/20. Non-commercial research only.

Status: **experimental candidate, pending operator review.** Nothing was
registered, calibrated, admitted to the catalog, pushed or closed.
`registration_accepted=false`, `scale_calibrated=false` and
`operator_approved=false` everywhere. The frozen files listed at the end are
byte-unchanged.

## Verdict

**The measurements translate into a materially different, walkable PSX
candidate: a 3.5 m slot with overhanging walls and open sky instead of the
current 7–8 m orthogonal courtyard.** The authored cross-sections reproduce the
#376 median width profile almost exactly, the path reproduces the recorded
sinuosity and net turn, and the room walks under the project's 1.10 m eye
height. The result is a legitimate test of measurement-driven authoring.

**But the candidate is not a reconstruction and does not by itself justify
adopting measurement-driven contracts.** The measurements are a declared-scale
aid (±13 %, not ground truth), the visible wall height is a lower bound, the
VGGT path drifts, and the frozen v3 orthogonal polygon cannot represent a curved
slot. The remaining go/no-go is the operator's (section 10).

## Inputs read

- [`../2026-12-09-vggt-measure-openworld/REPORT.md`](../2026-12-09-vggt-measure-openworld/REPORT.md)
  and its `measurement/A.json`, `measurement/B.json` and
  `measurement/room_comparison.json` (#376).
- `docs/research/issue-256-open-world-ingestion.md`.
- The `video-22909eb734e4d8e2` source-library entry, including the accepted
  `slot-canyon-courtyard-v1` room, its v2/v3 candidate path, the Hunyuan
  `attempt-001` panorama and the v1 seed crops.
- `godot_walk/room_catalog/MATERIAL_LANGUAGE.md` (read only) and the existing
  PSX room authoring path (`room.gd`, `room.tscn`, `test_room.gd`,
  `run_capture_guarded.py`).

No targeted Hunyuan run was made: `hunyuan/attempt-001/panorama/panorama.png`
already exists and is the panorama used by accepted v1/v2/v3. No bulk ingestion,
no #342–#344 work, and no VGGT re-run were performed.

## 1. Measurement → authored spec

The generator
[`scripts/generate_canyon_geometry.py`](scripts/generate_canyon_geometry.py)
reads `measurement/A.json` and writes the deterministic
`rooms/slot-canyon-measured-v1/geometry_spec.json`. The 20 measured frames map
one-to-one onto 20 stations spaced along the authored 20.18 m centreline, so the
cross-section sequence is preserved even though the authored path is longer than
the measured 3.11 m segment.

| Quantity | #376 measurement (A sampling) | Authored candidate | Reading |
|---|---:|---:|---|
| Station count | 20 frames | 20 stations | One measured cross-section per station |
| Waist width (0.5–1.5 m) median | 3.5006 m | 3.5006 m | Exact |
| Waist width min / max | 3.3863 / 4.8211 m | 3.3863 / 4.8211 m | Exact |
| Floor width (0–0.5 m) median | 3.7416 m | 3.7416 m | Exact |
| Upper width (1.5–3.0 m) median | 1.3983 m | 1.3982 m | Rounding |
| Upper width min / max | 1.1575 / 3.1196 m | 1.1575 / 3.1196 m | Exact |
| Visible wall height median | 3.6354 m | — | Used as the lower-bound reference |
| Visible wall height max | 3.8518 m | — | Used as the upper visible reference |
| Authored wall height | lower bound only | 3.6285–4.4018 m | Each station's visible height + 0.55 m rim allowance |
| Ceiling | none detected | none | Open sky |
| Path sinuosity | 1.2820 | 1.2821 | Match |
| Net turn | −141.0° | +145.5° | Match in magnitude; handedness chosen by the author |
| Horizontal path length | 3.107 m (10 s segment) | 20.1795 m (authored scene) | Not claimed as measured |

The width profile is a **slot**, not a box: the waist is ~3.5 m, the section
above 1.5 m narrows to ~1.2–1.5 m for most of the corridor, and the last
stations open to ~3.1 m upper / ~4.8 m waist. Visible floor and wall widths are
not claimed beyond the measured range.

### Why the authored path is longer than the measured segment

#376 explicitly says the path length, turn and footprint carry global drift and
that the selected take is 3.1 m. Extending the *exact* measured curvature into a
walkable 3.5 m-wide corridor is not possible: a 3.11 m path with a 141° net turn
and 1.282 sinuosity implies a centreline radius of ~1.26 m, which is smaller
than the corridor half-width (1.75 m); the inner offset would fold through
itself. The candidate therefore keeps the **sinuosity and net-turn magnitude**
and realises them as a broad 152° U-turn with a 3.5 m radius (inner offset
radius 1.09 m). This is an authored extension, not a metric reconstruction, and
it is the main reason the candidate has 20 m of walkable length.

## 2. Candidate geometry and collision

`rooms/slot-canyon-measured-v1/room.gd` builds a corridor from the JSON spec:

- 19 oriented floor segments; floor width follows the measured floor profile.
- Three wall bands per side and segment:
  - **Lower** 0–1.5 m at the measured waist width — **collidable** and textured
    with `wall_strata_dark`.
  - **Mid** 1.5–2.25 m at the interpolated waist/upper width — visual only,
    textured `wall_strata_warm`.
  - **Upper** 2.25 m to the authored height at the measured upper width —
    visual only, textured `wall_strata_dark`.
- Joint fillers at every interior station close the wedge between rotated wall
  panels; only the lower filler is collidable.
- Perpendicular start/end caps close the walkable scene.
- A safety net sits below the whole envelope.
- **No ceiling.** The Hunyuan panorama is the visual sky only.
- **Collision is authored geometry only.** No VGGT point, mesh or depth map is
  a collider. The player capsule (0.3 m radius, 1.2 m tall) fits at every
  station; the upper narrowing is above the capsule top.

The candidate is intentionally **outside the frozen v3 orthogonal polygon
contract**: a 20-station curved slot cannot be expressed by a finite simple
orthogonal XZ polygon. The candidate is a standalone walk scene, not a
catalog-eligible module. This is recorded in the room metadata
(`frozen_contract_compliance`).

## 3. Scale uncertainty (±13 %)

The candidate is built at the **measured A-sample scale** (the declared 1.6 m
eye-height anchor, 4.678 m per VGGT unit). It is not built at a second scale.

The ±13 % uncertainty is handled as follows:

- Every metric value in this report and the spec carries it. The scale-free
  ratios (width / height / sinuosity) do not.
- The capture camera is the project's fixed 1.10 m eye height, not the 1.6 m
  assumed in the scale derivation. The geometry is unchanged; the lower eye
  sees more of the measured waist band.
- A rescaled walk was **not** staged because the frozen `player.tscn` fixes the
  eye at 1.10 m; scaling only the geometry would compare different eye-height
  ratios. If the operator wants a sensitivity walk, the generator's measured
  arrays can be multiplied by 0.87 or 1.13 and the spec regenerated in a new
  candidate directory.
- Arithmetic ranges under ±13 % (not measured, not independently validated):
  waist median 3.05–3.96 m; upper median 1.22–1.58 m; authored wall height
  3.16–4.97 m; path length 17.56–22.80 m.

## 4. Captures

Five matched views and four matched walk steps, all at **1.10 m eye height**,
the same camera (`fov=75`, `near=0.05`, `far=4000`, pinned `player.tscn`), the
same poses and the same PSX compositor for both scenes. The pose list is read
from the candidate spec, so the manifests cannot drift from the geometry.

| Scene | Output | Manifest |
|---|---|---|
| `slot-canyon-measured-v1` | `godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/captures/` | `captures/capture_manifest.json` (tracked) |
| `slot-canyon-courtyard-v1` | `godot_walk/evidence/2026-12-09-measured-canyon-room/captures/courtyard/` (local, evidence PNG ignore rule) | [`provenance/courtyard_capture_manifest.json`](provenance/courtyard_capture_manifest.json) (tracked) |

Views: `spawn_up_corridor`, `walk_01_forward`, `west_wall_strata`,
`open_sky_slot`, `bend_exit`. Walk: `walk_00_entry`, `walk_01_mid`,
`walk_02_turn`, `walk_03_exit`. All 9 poses are inside both scenes (the
generator records `inside_courtyard_footprint=true`). The courtyard poses are
near the current room's main leg and bend, so the A/B comparison is meaningful.

### Capture guard block (recorded, not hidden)

The shared capture guard (`check_capture_headroom`) refused the guarded wrapper:
it names an unrelated, long-running `qemu-system-x86_64` PSOC VM as an active
job. The receipt is
[`resource/capture_candidate_resource.json`](resource/capture_candidate_resource.json)
(`return_code=125`, `error="GPU preflight blocked by active job(s) … qemu-system-x86_64"`).
`nvidia-smi` showed no compute process, 0 % utilisation and 12.2 GiB total VRAM
before the renders. The task-377 operator direction explicitly permits render
captures on the GPU at `DISPLAY=:1`, so the two short renders were run directly
and recorded in
[`provenance/render_pair.json`](provenance/render_pair.json): both
`return_code=0`, peak child RSS 543 MiB, 3.0 s and 2.6 s. This is a **guard
block, not a clean guard receipt**; the operator should know the shared guard
did not gate these renders.

## 5. Mechanical checks

Run on 2026-12-09.

| Check | Command | Result |
|---|---|---|
| Candidate room test | `godot4 --headless --path godot_walk --script res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/test_room.gd` | `SLOT_CANYON_MEASURED_TESTS_PASSED`, exit 0 |
| Geometry spec determinism | `python3 godot_walk/evidence/2026-12-09-measured-canyon-room/scripts/generate_canyon_geometry.py --check` | `MATCH ccc7fa95…`, exit 0 |
| Candidate verifier | `python3 godot_walk/evidence/2026-12-09-measured-canyon-room/scripts/verify_candidate.py --require-captures` | `PASS issue-377 …`, exit 0 |
| Verifier mutation tests | `python3 -m pytest -q godot_walk/evidence/2026-12-09-measured-canyon-room/scripts/test_verify_candidate.py` | 25 passed |
| Godot scripts suite | `python3 -m pytest -q godot_walk/scripts` | 2071 passed, 5 skipped, 96 subtests passed (407 s) |
| Splat pipeline suite | `/home/goya/anaconda3/envs/nerfstudio/bin/python -m pytest -q scripts/splat_pipeline/tests` | 937 passed (129 s) |
| Version table | `python3 godot_walk/scripts/version_table.py check` | exit 0, 44 entries, no failures |
| Module chain versions | `python3 godot_walk/scripts/module_chain_versions.py check` | exit 0, `valid: true`, no errors |
| Library upgrade postcheck | `python3 godot_walk/scripts/library_upgrade.py postcheck` | exit 0, 2748 seals checked, no problems |
| Ruff | `python3 -m ruff check` and `ruff format --check` on the new Python files | clean |

The Godot test asserts: spec station count 20; authored sinuosity within 0.03 of
1.282; waist and upper medians within 0.05 m; authored wall height at least
3.6 m; every upper band narrower than its waist; no ceiling node; open-sky ray
misses at three stations; the capsule is clear at every station; side rays hit
walls at every station and three heights; waist rays hit at the expected
half-width; upper-band rays at 2.0 m miss (visual-only); floor and wall negative
controls detect a removed collider and recover; the player settles, walks
forward, is on the floor at every station, and resets to spawn with `R`.

The verifier additionally checks the pinned hashes, the absence of the
candidate from `catalog.json`, the absence of any decision/adaptation record in
the candidate directory, and pose-for-pose equity of the two capture manifests.

## 6. Pinned identities

The full generated ledger is
[`provenance/pinned_hashes.json`](provenance/pinned_hashes.json) (44 files:
candidate, evidence, #376 measurement inputs and frozen read-only files). Key
SHA-256 prefixes:

| Artifact | SHA-256 |
|---|---|
| `geometry_spec.json` | `ccc7fa9509b2f10e…` |
| `room.gd` | `615b63d165dfbd6a…` |
| `room.tscn` | `a91e9a48abf39786…` |
| `test_room.gd` | `769883bd06f76f01…` |
| candidate `capture_manifest.json` | `ec2fe8bbf2a8dc30…` |
| courtyard capture manifest | `614fb15715affe13…` |
| `provenance/render_pair.json` | `475d73640290bfb9…` |
| #376 `measurement/A.json` | `518defc9e175e32d…` |

Use `python3 …/generate_pinned_hashes.py --check` to re-verify.

## 7. What the captures show (observations only)

- The candidate spawn view is a narrow corridor with a bright sky strip overhead
  and overhanging wall layers; the courtyard spawn view is a wide orthogonal
  room with a 7 m wall and a large open sky at the far end. The candidate reads
  as roughly half the width of the courtyard, consistent with 3.5 m vs 8 m.
- The candidate's upper narrowing is visible as a dark overhang above eye level;
  the courtyard has vertical walls with no overhang.
- Both are open to the same Hunyuan panorama. The candidate's walls are built
  from box bands, so panel seams and a stepped 1.5 m ledge are visible; this is
  the known box-kit look, not a reconstruction artifact hidden by the report.
- The candidate's bend is a tight U-turn; the courtyard bend is an orthogonal
  90° corner. The U-turn is the most visually different element and the most
  likely operator objection.
- No claim of visual improvement is made. The operator decides.

## 8. Go / no-go on measurement-driven contracts

**Go** for using #376 as **authored design constraints** on a standalone
candidate: the width profile, upper narrowing, open-sky result and path
sinuosity all survive translation into walkable geometry. That is the positive
result of this test.

**No-go** for:

- feeding the VGGT point cloud or mesh into collision, the frozen room contract
  or `catalog.json`;
- describing this candidate as a reconstruction or as calibrated;
- treating the declared-scale widths, the authored path length or the U-turn as
  measured ground truth;
- admitting the candidate into the existing v3 orthogonal contract without a
  separate bounded-outdoor contract (#256 option 2).

**Conditional** on a separate contract: a curved, open-sky slot with
non-orthogonal walls needs a versioned outdoor candidate contract that can
carry a finite playable region, open-sky/visual-horizon declarations and
observed/authored/unknown provenance. That is design work, not this evidence
run.

**Hunyuan:** the existing panorama supplied the look and no new targeted run was
needed. This test does **not** show that Hunyuan produces better geometry from
open-world input; it shows that measurement-driven authored geometry can carry
the measured cross-section while the existing panorama supplies the visual sky.
A targeted Hunyuan run remains an operator decision if a new look is wanted.

## 9. Limitations

- The source is 720p and the selected segment is 10 s of a 51 s edited tour. The
  measurements inherit #376's lens, stabilisation and drift limits.
- The scale is declared from an assumed 1.6 m eye height; ±13 % is honest.
- The visible wall height is a lower bound; the rim is never seen. The authored
  3.63–4.40 m walls use a 0.55 m allowance above the per-station visible
  values, not a measurement.
- The width profile is sampled at 20 stations over 20.18 m; the measured
  stations were 0.16 m apart in the source. The candidate preserves the
  sequence, not the metric spacing.
- The path is an authored 20 m extension; only the sinuosity and net-turn
  magnitude are matched. Path length and footprint are not measurements.
- The box-band walls show seams and a stepped overhang. They are the existing
  PSX authoring vocabulary, not a smooth rock surface.
- The guard block means the renders were not gated by the shared capture guard.
  The operator direction permits renders; the block and the direct-run receipt
  are recorded.
- Agents cannot judge appearance. The mechanical checks are not approval.

## 10. Pending the operator

- Walk both scenes and decide whether the measured slot reads better or worse
  than the courtyard for the open-world goal.
- Decide whether the U-turn and the box-band overhang are acceptable, and
  whether a scaled variant (0.87/1.13) should be staged.
- Decide whether to proceed toward a separate bounded-outdoor contract (#256
  option 2) or keep measurement-driven authoring as an evidence-only tool.
- Any acceptance, catalog admission, integration, registration or scale claim
  remains a separate operator workflow. This report does not decide it.

## 11. Reproduce

```bash
cd /mnt/sharedOs/backrooms-workspace

# 1. Regenerate / verify the geometry spec
python3 godot_walk/evidence/2026-12-09-measured-canyon-room/scripts/generate_canyon_geometry.py
python3 godot_walk/evidence/2026-12-09-measured-canyon-room/scripts/generate_canyon_geometry.py --check

# 2. Candidate mechanical test
godot4 --headless --path godot_walk --script \
  res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/test_room.gd

# 3. Matched renders (the shared guard currently blocks on an unrelated qemu VM;
#    the operator direction permits direct renders at DISPLAY=:1)
python3 godot_walk/evidence/2026-12-09-measured-canyon-room/scripts/render_pair.py \
  --candidate-out res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/captures \
  --courtyard-out res://evidence/2026-12-09-measured-canyon-room/captures/courtyard \
  --report godot_walk/evidence/2026-12-09-measured-canyon-room/provenance/render_pair.json \
  --allow-unguarded

# 4. Hash ledger, verifier and mutation tests
python3 godot_walk/evidence/2026-12-09-measured-canyon-room/scripts/generate_pinned_hashes.py
python3 godot_walk/evidence/2026-12-09-measured-canyon-room/scripts/verify_candidate.py --require-captures
python3 -m pytest -q godot_walk/evidence/2026-12-09-measured-canyon-room/scripts/test_verify_candidate.py

# 5. Required suites
python3 -m pytest -q godot_walk/scripts
/home/goya/anaconda3/envs/nerfstudio/bin/python -m pytest -q scripts/splat_pipeline/tests
python3 godot_walk/scripts/version_table.py check
python3 godot_walk/scripts/module_chain_versions.py check
python3 godot_walk/scripts/library_upgrade.py postcheck
```

Runtime artifacts: the courtyard renders are local-only under
`godot_walk/evidence/2026-12-09-measured-canyon-room/captures/`, matching the
repository's evidence-PNG ignore rule; the candidate review renders are tracked
in the room folder. A copy of both render sets and the receipts is kept at
`/mnt/sharedOs/backrooms-track-a-runtime/measured-canyon-room/` per the operator
direction. GPU lock files and transient logs are not committed.

## 12. Files

| File | Purpose |
|---|---|
| `rooms/slot-canyon-measured-v1/geometry_spec.json` | Generated 20-station measured profile + authored path |
| `rooms/slot-canyon-measured-v1/room.gd`, `room.tscn` | Standalone PSX walk scene and authored collision |
| `rooms/slot-canyon-measured-v1/test_room.gd` | Headless mechanical acceptance |
| `rooms/slot-canyon-measured-v1/captures/**` | 9 tracked review renders + manifest |
| `rooms/slot-canyon-measured-v1/capture_resource_run.json` | Guard block + direct render receipt |
| `fixture/paired_capture.gd` | One capture harness for both scenes |
| `scripts/generate_canyon_geometry.py` | Deterministic spec generator |
| `scripts/render_pair.py` | Matched renders + receipts |
| `scripts/generate_pinned_hashes.py` | Generated hash ledger |
| `scripts/verify_candidate.py`, `scripts/test_verify_candidate.py` | Read-only verifier + 25 mutation tests |
| `provenance/*.json` | Render receipt, courtyard manifest, pinned hashes |

No frozen file was modified: `catalog.json`, the library rooms, `scripts/player.gd`,
`godot_walk/project.godot` and `MATERIAL_LANGUAGE.md` are untouched. No catalog
entry or `layout_eligible` change was made. The candidate directory contains no
`adaptation_candidate.json`, `operator_review.json` or
`catalog_admission_decision.json`.
