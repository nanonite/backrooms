# #406 — `industrial-hall-loft-v2` from convention-fixed VGGT stations

Date: 2026-12-13. Attempt 1/20. **Non-commercial research only.**

Status: **experimental new versioned room, pending the operator's walk and
supersession decision.** `registration_accepted=false`,
`scale_calibrated=false`, `operator_approved=false`; `supersession_status`
is `operator_decision_pending` everywhere. `industrial-hall-loft-v1` is
byte-unchanged and pinned. No catalog entry, no `layout_eligible` flip, no
edit to `catalog.json`, any committed library room, `scripts/player.gd`,
`project.godot` or `room_catalog/MATERIAL_LANGUAGE.md`. Nothing was pushed or
closed; no VGGT, model, GPU render, download or install was run.

## Verdict

- **v2 is built, walkable and passes G4 with the same numbers as v1.** It is a
  new room directory built by the unchanged #383 generator
  (`generate_general_loft_spec.py`) whose only geometry input change is the
  #405 `opencv_world_to_camera` measurement receipts: **2 400 triangles, 20
  ring vertices, 60 rings, 3 samples per station interval, waist minimum
  6.1296 m, capsule clearance 2.7648 m, cross-section dihedral 92.672°,
  longitudinal dihedral 5.349°**, one five-surface mesh that is also the
  collider, deterministic vertex hash `c08c65db…`.
- **The corridor is in a materially different place.** Station centres move
  **median 4.80 m, max 15.71 m** (station 0 keeps the v1 origin at
  `0.00 m`; the displacement grows monotonically to `15.71 m` at the last
  station), path length
  **25.0898 → 25.5954 m**, sinuosity **1.010 → 1.039**. The room is still
  walkable; it is the same kind of hall on a corrected path.
- **v1 is provably untouched.** Feeding the same driver the committed legacy
  receipts rebuilds the v1 spec **byte-for-byte**
  (`c668e60f2bac1f4b6fbc451bdac4c12e50abe8fcfcb991298e6af92094a05a3d`), and
  every file in the v1 room still matches the #383 pin ledger.
- **v2 is registered nowhere.** It appears in neither `catalog.json` nor the
  source manifest, and the catalog, frozen scripts and material language still
  match their #405 pins. Any library registration is proposed for the
  operator only.
- **Walk it with:**
  `godot4 --path godot_walk res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v2/room.tscn`

## 1. Input and convention

The #405 audit established that VGGT exports OpenCV **world-to-camera** poses
(`x_cam = R x_world + t`), so the camera centre is `-R.T @ t`, and that the
#376–#385 helper used the transposed `-R @ t`. It re-measured all three
sources under both conventions and proposed a convention-fixed hall
replacement, without applying it. This run applies only that proposal for the
hall, as a **new version**:

| Input | Path |
|---|---|
| Audit and correction | `godot_walk/evidence/2026-12-12-vggt-convention-audit/REPORT.md` |
| Corrected sample A receipt | `…/measurement/hall/A_opencv.json` |
| Corrected sample B receipt | `…/measurement/hall/B_opencv.json` |
| Corrected agreement receipt | `…/measurement/hall/agreement_opencv.json` |
| Unchanged generator | `godot_walk/evidence/2026-12-09-measured-loft-generalize/scripts/generate_general_loft_spec.py` |
| v1 room (read-only) | `godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1/` |

`scripts/build_v2.py --convention opencv_world_to_camera` points the generator
at the corrected receipts and writes the new room. `--convention legacy` is
deliberately not accepted: the legacy branch exists only as the byte-identical
v1 control, which is the proof that the driver changes nothing else:

```
committed v1 spec sha256  c668e60f2bac1f4b6fbc451bdac4c12e50abe8fcfcb991298e6af92094a05a3d
rebuilt v1 spec sha256    c668e60f2bac1f4b6fbc451bdac4c12e50abe8fcfcb991298e6af92094a05a3d
```

The v2 spec records the correction in `generation.extrinsic_convention`,
`generation.pipeline`, and a `version_provenance` block naming the previous
version, both receipt sets, the generator hash and the v1 spec hash. The
generator's measured-path reason is rewritten with the corrected sinuosity
(1.039), because its canned v1 text quoted the transposed `−0.9°` turn.

## 2. What changed in the room

The spec is otherwise the same construction: the 20 measured camera centres
projected to XZ, a closed-hall profile (vertical walls at the measured waist,
declared 4.5 m ceiling), Catmull-Rom smoothing, arc-length UVs and the same
bounded horizontal-layer strata field. The UV sheets, ring layout, triangle
budget and materials are shared with v1.

| Quantity | v1 | v2 |
|---|---:|---:|
| Station displacement | — | median **4.80 m**, max **15.71 m** |
| Path length | 25.0898 m | 25.5954 m |
| Path sinuosity | 1.0100 | 1.0394 |
| Net turn (spec frame) | +0.459° | −52.605° |
| Mesh footprint (x × z) | 22.85 × 25.20 m | 12.72 × 28.71 m |
| Waist median | 9.3384 m | 9.3371 m |
| Waist minimum | 6.1296 m | 6.1296 m |
| Ceiling | 4.5 m | 4.5 m |

Station-by-station displacement is monotonic from `0.00 m` at station 0 to
`15.71 m` at station 19 (`provenance/g4_receipt.json` lists all 20 values);
this matches #405's `4.80 m / 15.71 m` to the centimetre. The measured widths
move by millimetres because they are camera-frame quantities; the layout is
what moves. #405's `B` sampling agrees on width (median ratio 1.0018) and
scale (3.4 % relative difference), so the generator's walkability checks pass.

## 3. G4

Thresholds are the #392 G4 gate; receipt values come from the committed
builder's own metrics (`godot_walk/evidence/2026-12-12-hall-loft-v2/provenance/g4_receipt.json`).

| G4 check | Threshold | v1 control | v2 | Result |
|---|---|---:|---:|---|
| Triangles | ≤ 3 000 | 2 400 | 2 400 | pass |
| Ring vertices | 20–25 | 20 | 20 | pass |
| Samples per station interval | 3–4 | 3 | 3 | pass |
| Capsule clearance | > 0.30 m | 2.7648 m | 2.7648 m | pass |
| Max cross-section dihedral | ≤ 100° | 92.661° | 92.672° | pass |
| Max longitudinal dihedral | ≤ 26° | 5.348° | 5.349° | pass |
| Wall–ceiling dihedral | ≤ 100° | 90.000° | 90.000° | pass |
| One five-surface mesh, same faces as collider | required | pass | pass | pass |
| Deterministic rebuild vertex hash | required | `18e156ba…` | `c08c65db…` | pass |

The v2 room harness (`test_room.gd`) also proves, headless: the single loft
mesh is the collider with the same face count; a 0.3 × 1.2 m capsule clears
every interior ring and every station; wall rays recover the measured width
inside the declared 13 % band; the ceiling is at 4.5 m; the strata field is
deterministic and horizontal; the player settles, walks forward and resets to
the safe spawn. It ends with `INDUSTRIAL_HALL_LOFT_V2_TESTS_PASSED`, exit 0.
v1's unchanged harness ends with `INDUSTRIAL_HALL_LOFT_TESTS_PASSED`, exit 0.

G4 is a generator gate. It does not judge appearance, metric scale or
texture projection, and it does not decide whether v2 should replace v1.

## 4. Library state

| Item | State |
|---|---|
| `industrial-hall-loft-v1` room (20 files) | byte-identical to the #383 pin ledger |
| v1 `geometry_spec.json` | `c668e60f…`, unchanged |
| `industrial-hall-loft-v2` | new directory: 5 room files + 4 texture files, unregistered |
| `catalog.json` | unchanged, matches the #405 frozen pin |
| `layout_eligible` | unchanged with the catalog bytes; not flipped |
| `scripts/player.gd`, `project.godot`, `MATERIAL_LANGUAGE.md` | unchanged, pinned |
| Catalog admission / operator review / adaptation records | none in v2 |

A later registration is an operator action: it needs a catalog bump, a
decision that v2 supersedes v1, and a fresh unique-UV projection (the station
positions changed). No projection was re-issued here; #395/#397/#402 remain
tied to v1.

## 5. Guard and environment

The #346 RAM/VRAM gate was run before the build and recorded in
`provenance/guard_precheck.json`: **ok**, 10.1 GiB `mem_available` plus
29.3 GiB reclaimable ZFS ARC (39.4 GiB total available) against 32 GiB
required, and 9.46 GiB free VRAM against 8 GiB required. The gate passes.

No VGGT export, model load, CUDA kernel or GPU render ran: the build reuses
committed measurement receipts, and the mesh work is `godot4 --headless`
(CPU, dummy renderer). No download, install or package upgrade was needed. No
other operator process was touched.

## 6. Reproduce and walk

```bash
cd /mnt/sharedOs/backrooms-workspace
S=godot_walk/evidence/2026-12-12-hall-loft-v2/scripts

python3 $S/build_v2.py --check-legacy-control   # proves v1 reproduces byte-for-byte
python3 $S/build_v2.py                          # writes the v2 room + build receipt
python3 $S/verify_v2.py                         # G4 dumps, harnesses, pins, receipts
python3 -m pytest -q $S
~/.local/bin/ruff check $S && ~/.local/bin/ruff format --check $S

# Operator walk (GPU / DISPLAY=:1 if needed)
godot4 --path godot_walk res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v2/room.tscn
# Side-by-side comparison:
godot4 --path godot_walk res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1/room.tscn

# G4 mesh receipt alone
godot4 --headless --path godot_walk \
  --script res://evidence/2026-12-12-hall-loft-v2/fixture/dump_room_metrics.gd -- \
  --spec=res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v2/geometry_spec.json \
  --builder=res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v2/general_loft_mesh.gd \
  --textures=res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v2/textures/ \
  --room-id=industrial-hall-loft-v2 --out=/tmp/hall-v2-metrics.json
```

## 7. Checks

| Check | Result |
|---|---|
| Version table (`check_versions.sh`) | ok (table v4) |
| Module chain (`check_versions.sh`) | ok, 0 errors |
| Retired version literals (`check_versions.sh`) | ok |
| Library upgrade postcheck | exit 0, 2 748 seals checked, no failures |
| Godot scripts suite | **2 078 passed, 5 skipped, 96 subtests** |
| v2 evidence tests | **11 passed** |
| v2 room harness | `INDUSTRIAL_HALL_LOFT_V2_TESTS_PASSED`, exit 0 |
| v1 room harness control | `INDUSTRIAL_HALL_LOFT_TESTS_PASSED`, exit 0 |
| G4 dump v1 / v2 / rebuild | all exit 0, identical v2 vertex hash across two builds |
| Scene launch smoke (`--headless --quit-after 2`, the walk command) | exit 0, no script errors |
| Legacy control (driver rebuilds v1) | byte-identical, `c668e60f…` |
| v1 pin ledger | all 20 pinned v1 files unchanged |
| Frozen files and catalog | match #405 pins |
| Ruff check / format | clean |
| GPU processes / downloads / installs | none |

## 8. What this cannot test

- **An operator walk.** The room passes the mechanical harness; nobody has
  walked v2 yet, and the candidate is not approved.
- **Appearance and scale.** The 720p drone source, the declared 4.5 m ceiling
  and the ±13 % scale band still dominate any absolute claim. The corrected
  convention does not improve source resolution.
- **Texture projection.** #395/#397/#402 projections are built against the v1
  station positions and were not re-run. A v2 adoption needs that follow-up.
- **Supersession.** Whether v2 replaces v1 is the operator's decision. v2 is
  presented only as a walkable alternative.
- **A capture/compare pair.** No renders were made, by choice, to avoid GPU
  work and because appearance is the operator's call.

## 9. Files

| File | Purpose |
|---|---|
| `scripts/hall_loft_v2.py` | shared derivation: spec, room files, pins |
| `scripts/build_v2.py` | guard, legacy control, writes the v2 room |
| `scripts/verify_v2.py` | pins, G4 dumps, harness runs, receipts |
| `scripts/test_hall_loft_v2.py` | 11 fast reproducibility/registration tests |
| `fixture/dump_room_metrics.gd` | parameterised headless G4 mesh receipt |
| `provenance/guard_precheck.json` | #346 gate at run time |
| `provenance/build_receipt.json` | control, input hashes, room hashes |
| `provenance/g4_metrics/*.json` | v1 control, v2, v2 rebuild |
| `provenance/g4_receipt.json` | thresholds, checks, displacement, runtime |
| `provenance/runtime_checks.json` | v1/v2 harness and launch-smoke output |
| `provenance/pinned_hashes.json` | new room and evidence pins |

The v2 room is
`godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v2/`
(`geometry_spec.json`, `general_loft_mesh.gd`, `room.gd`, `room.tscn`,
`test_room.gd`, `textures/`).
