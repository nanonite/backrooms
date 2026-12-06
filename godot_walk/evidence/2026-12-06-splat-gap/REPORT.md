# #350 / 349a — Gap analysis: Hunyuan-to-Godot hand-off vs the splat-to-Godot route

Date: 2026-12-06. Issue #350 (child 349a of umbrella #349).
Scope: **CPU-only analysis. No GPU, no model run, no code or data change.**
This report is the only tracked artifact of this task.

Parents read: #345 (`2026-12-05-freeview-vggt`), #346 (`2026-12-05-freeview-pilot`),
#347 (`2026-12-05-vggt-gsplat`), #348 (`2026-12-05-vggt-gsplat-multiclip`), and the
umbrella #349 description. Existing splat-to-Godot artifacts were read in place; no
frozen or hash-pinned file was touched.

Operator direction for every #349 child: **usability is defined at the Godot end; the
splat path must replicate the Hunyuan-to-Godot workflow.** Constraints: no edits to
frozen/hash-pinned files (`catalog.json`, library rooms, `scripts/player.gd`,
`project.godot`, `MATERIAL_LANGUAGE.md`); no catalog entry and no `layout_eligible`
flip; no scene-editing godot-mcp tools on library rooms; runtime artifacts outside the
repo under `/mnt/sharedOs/backrooms-track-a-runtime/`; only small evidence in the repo.

## Verdict

The splat route is **not missing a renderer or a pipeline**. It already has the same
downstream artifacts a Hunyuan room needs: an alignment contract, a generated collision
mesh, a traversal plan, a staged Godot scene and provenance hashes. What it lacks is the
**admission layer** around those artifacts:

1. **Source-scoped ledger events.** No splat step appends to
   `godot_walk/source_library/sources/<id>/events.jsonl`. The Hunyuan route records every
   gate there; the splat route records only `pipeline_state.json` and logs inside a scene
   directory.
2. **A room-candidate record and an operator decision.** The Hunyuan route produces a
   candidate folder under `source_library/.../rooms/<room>/` containing an adaptation
   record, `operator_review.json` and catalogue-admission evidence. The splat route stops
   at `godot_walk/assets/<scene>/` with no candidate identity and no operator artifact.
3. **Per-scene Godot verification.** `verify_scene.gd`, `verify_alignment.gd` and
   `verify_traversal.gd` hardcode `corridor`/`corridor_splat`. There is no generic
   headless load/traversal verifier and no generic render-capture script.
4. **Scale and registration truth.** The existing contract records a *chosen* scale for
   synthetic footage and never sets `scale_calibrated=true`; the Hunyuan catalogue path
   also keeps `registration_accepted=false`/`scale_calibrated=false`, so this is parity,
   not a regression — but 349c must not claim either flag.

The #91 end-to-end gate (2026-10-05) failed on Stage B (GLOMAP missing, VGGT bug/OOM),
collision coverage (20.3 % vs 90 %) and the absence of a real capture. #347 and #348 fixed
the **pose** half on this host (VGGT dense export, COLMAP-first guard); they did not carry
a splat into Godot and did not fix collision coverage, scale or admission. 349c owns that
carry; 349b owns producing both routes under the same frame set.

**Bottom line for 349c:** collision generation and traversal planning can run on a new
splat **without any frozen-file edit**. The headless *load* and *traversal* batteries
cannot run through the existing verifier entry points unchanged, because those entry
points name the historical corridor asset. The fix is a new non-frozen verifier/capture
script (or a small non-frozen edit to `verify_traversal.gd`), not a frozen-file change.

---

## 1. The Hunyuan-to-Godot hand-off, as actually implemented

The best worked example is the only Hunyuan-lineage room that reached the catalogue:
`industrial-hall-panorama-v3` from source `video-ccf9722164a0bdc8` (GoPro abandoned
building), admitted as module `godot_gopro_industrial_hall_frame1097_v1` in catalogue
`0.3.0`.

Room folder:
`godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-panorama-v3/`

| # | Step | Artifact(s) | Ledger / record | Owner |
|---|------|-------------|-----------------|-------|
| 1 | Register the source | `source_manifest.json`, `source_manifest-v3.json`, `index.json` entry | `source_registered` in `events.jsonl` | worker |
| 2 | Source suitability review | source facts + decision | `source_suitability_decision` | operator |
| 3 | Extract the seed frame | `frames/<batch>/frame_XXXX.png` + `extraction_manifest.json` (per-frame SHA-256 + manifest SHA-256) | `direct_frame_batch_extracted` | worker |
| 4 | Select the seed | selected frame identity/hash | `seed_selected` | operator |
| 5 | Pre-flight the GPU | `gpu_guard.json`, `execution_guard.json` | `hunyuan_guard_passed` | worker |
| 6 | Run Hunyuan | `hunyuan/attempt-00N/{attempt_config,attempt_result,resource_samples.*,panorama/panorama.png}` | `hunyuan_attempt_started`, `hunyuan_attempt_result` | worker |
| 7 | Operator attempt feedback | `improvement`, `failure_mode`, reason | `hunyuan_operator_feedback` | operator |
| 8 | Author the Godot room | `hunyuan_layers.glb` (visual only), authored collision GLB, `room.gd`, `room.tscn`, `module_profile_v3.json`, `module_metadata_v4.json`, `module_poetics_v2.json`, `module_surface_palette_v5.json`, texture crops + `crop_manifest.json` | adaptation `source_observations` / `resolved_adaptation` | worker |
| 9 | Candidate review | `operator_review.json`, `index.html`, contact sheets, `captures-v3-final/` + `capture_manifest.json`, `standalone_test_receipt_v3_final.json`, `capture_resource_run_v3_final.json` | `room_candidate_reviewed` (decision `accepted`) | operator |
| 10 | Design-round feedback (multi-variant rooms) | `design_rounds/round-N.json`, `operator_feedback.json`, `hunyuan_track_record.jsonl` | round manifest `operator_reviewed` | operator |
| 11 | Catalogue admission | new `catalog.json` module entry, `catalog_snapshots/godot_psx_room_kit-0.3.0.json`, `adaptation_catalog_v1.json`, `catalog_admission_decision.json`; new `source_manifest-vN.json` with `room_adaptations[]` | `register_source_room.py` successor manifest (no new event) | operator |
| 12 | Library index + versions | `library_index/godot_psx_room_kit-<ver>.json`; `version_table.json` check/bump | `library_upgrade.py postcheck`, `version_table.py check`, `module_chain_versions.py check` | operator/worker |
| 13 | Module metadata / integration | derived/accepted metadata, integration proposal/decision | `derive-module-metadata`, `accept-module-metadata`, `propose-integrations`, `decide-integration` | worker/operator |
| 14 | Walk approval | none by default — the operator walks the map and reports in Chainlink | `WALKTEST.md` process; comment, not a file | operator |

Important nuance: the catalogue endpoint is not automatic even on the Hunyuan route.
`industrial-hall-panorama-v3` was first accepted as a standalone candidate
(`adaptation_candidate.json`, `catalog_admission: candidate_not_admitted`), then admitted
by a separate operator decision. Other Hunyuan-lineage rooms (#147, #150, #163) were
accepted as standalone baselines and never admitted. The splat route therefore does not
have to reach a catalogue entry to "behave like a Hunyuan room"; it has to reach an
operator-reviewable candidate with the same provenance and verification shape. Catalogue
admission is an operator-owned later step and is explicitly excluded from #349 children.

The catalogue module's `source_provenance[]` (18 entries for the industrial hall) is the
key hand-off object: it names the ledger, extraction manifest, every Hunyuan attempt
artifact, the panorama, the crop plan and each room artifact by path. A splat room needs
the same list pointing at splat artifacts.

---

## 2. What the splat route has today

### 2.1 Pipeline stages (all path-scoped, not source-scoped)

`scripts/splat_pipeline/run_pipeline.sh` sequences A→F and writes a per-scene working
directory; `convert_video.sh` wraps it from a raw video path.

| Stage | Entry point | Output in `<scene_dir>/` | Godot-relevant? |
|---|---|---|---|
| A | `validate_input.py`, `capture_gate.py`, `sample_frames.py` | `images/` + `images/frames.json` | no |
| B | `pose_colmap.sh` (default) → `pose_vggt.sh` (fallback) | `sparse/<n>/`, `sparse_model.json`, `database.db` | no |
| C | `train_splatfacto.sh` (or `train_brush.sh`) | `scene.ply`, `tool_versions.json`, nerfstudio run dir | visual asset |
| D | `measure_splat_frame.py` | `alignment_manifest.json` | **yes** |
| E | `generate_collision.py`, `traversal_plan.py` | `collision.collision.glb`, `collision_benchmark.json`, `traversal_manifest.json` | **yes** |
| F | `stage_godot.sh` | `godot_walk/assets/<scene>/{scene.ply,alignment_manifest.json,traversal_manifest.json,collision/<scene>.collision.glb,scene_manifest.json,<scene>.tscn}`, `current_scene.txt` | **yes** |

Each stage records input/output hashes in `pipeline_state.json`; `stage_godot.sh` also
writes a `scene_manifest.json` with source-video SHA-256, sparse-model selection, asset
hashes, tool versions and stage hashes. That is strong provenance for a reconstruction —
but it is not linked to the source ledger and does not create a candidate identity.

### 2.2 The named splat-to-Godot pieces

| Piece | Path | Role | Status |
|---|---|---|---|
| `colmap_dataset.py` | `scripts/splat_pipeline/` | stages a COLMAP capture at `<data>/colmap/sparse/0` and pre-renders `images_2` for an unattended nerfstudio run | works; used by `train_splatfacto.sh` |
| `clean_splat.py` | same | filters a 3DGS PLY by extent/opacity and records the node translation that keeps the world fixed after GDGS re-centres the cloud | works; optional presentation cleanup |
| `frame_axes.py` | same | pure frame→Godot proper-rotation builder | works; used by `measure_splat_frame.py` |
| `emit_scene_contract.py` | same | prints the manifest-derived Transform3D values; deliberately does **not** write scenes | works; review aid |
| `collision_mesh_world.py` | same | loads the generated collision GLB in world metres and answers vertical `surfaces_under`/`open_at` queries | works; library for `traversal_plan.py` and tests |
| `decimate_to_glb.py` | same | headless Blender decimation of a Stage-M OBJ (SuGaR/2DGS) to `collision.glb` | works; **not** in run_pipeline A→F (alternate mesh route via `extract_mesh.sh`) |
| `capture_gate.py` | same | bounded sampling + frame selection + coverage verdict | works; CPU-only |
| `measure_splat_frame.py` | same | writes `alignment_manifest.json` from PLY + COLMAP model + nerfstudio `dataparser_transforms.json` | works; needs a non-empty sparse model |
| `generate_collision.py` | same | pinned PlayCanvas `splat-transform` collision + 10 acceptance checks, writes report even on failure | works; needs npm modules + GPU adapter |
| `traversal_plan.py` | same | derives route/probes/spawn/tolerances from the collision GLB | works; CPU-only |
| `stage_godot.sh` | same | copies assets, generates `.tscn` from `scene_template.tscn`, writes `scene_manifest.json`, updates `current_scene.txt` | works; writes assets, not `project.godot` |

### 2.3 The shipped reference asset

`godot_walk/assets/corridor_splat/` is the historical synthetic corridor:

- `alignment_manifest.json` — schema v2, `ply_to_world.metres_per_unit = 5.128383849`,
  `scale_reference.kind = "chosen"` (floor-to-ceiling 2.4 m), 192 cameras, collider box,
  landmarks, spawn.
- `collision/corridor_splat.collision.glb` — 10 178 triangles from `generate_collision.py`.
- `traversal_manifest.json` — route/probes/spawn/tolerances from `traversal_plan.py`.
- `TRAVERSAL.md`, `CLEANUP.md`, `CANDIDATE.md`, `README.md` — narrative contracts.
- `collision_benchmark.json` in `scripts/splat_pipeline/` records the verdict:
  `passed: false`, nine checks pass, `walkway_covers_camera_path` fails at 20.3 %
  traversable (need 90 %).

Godot loader: `godot_walk/addons/gdgs/runtime/nodes/gaussian_splat_node.gd` plus
`godot_walk/addons/gdgs/importers/builders/gaussian_resource_builder.gd` and
`godot_walk/addons/gdgs/runtime/resources/gaussian_resource.gd`. The drift-aware reader
is `godot_walk/scripts/splat_alignment.gd`; the traversal reader is
`godot_walk/scripts/traversal_plan.gd`. Scenes: `godot_walk/scenes/corridor.tscn`
(walkable) and `corridor_splat.tscn` (inspection).

### 2.4 What the 2026-10-05 end-to-end gate actually failed

`godot_walk/evidence/2026-10-05-e2e-gate/` (verdict **BLOCKED**):

| Failure | Detail | Current status after #347/#348 |
|---|---|---|
| No real capture | all local video is AI-generated; no measured reference | unchanged — still a capture problem |
| Stage B default | `glomap` missing; documented install fails at cmake | unchanged |
| VGGT fallback bug | `sample_frames.py` writes `images/frames.json`; VGGT globs `*` and `PIL.UnidentifiedImageError` | fixed by staging a symlink dir holding only images (`pose_vggt.sh`) and by `run_vggt_gsplat_pilot.py` |
| VGGT OOM | 50 frames → 11 757 MiB; 31 → 11 805 MiB on 12 GiB | **partly fixed**: pose/feature-only VGGT at bf16 fits 23 frames (7–8 GiB); dense depth needs `--depth-chunk 4` and peaks ~10.5 GiB |
| Gate rejects its own input | 8 s column-orbit clip scores 0.17 frame widths → `camera_path_too_short` | unchanged; the shipped asset is not reproducible through the one-command pipeline |
| Collision coverage | 153/192 camera positions inside solid collision → 20.3 % traversable, need 90 % | unchanged; #348 explicitly says collision is a separate Godot step |
| Scale is chosen, not measured | 5.128384 m/unit is a choice for synthetic footage | unchanged; real footage needs `--measured-reference` |
| No seekable source for `sparse_model.json`? | n/a | unchanged |

#347 added the missing dense VGGT export path (`run_vggt_gsplat_pilot.py export` +
`vggt_colmap_export.py`, per-frame point quota, confidence-aware) and showed a usable
splat on the clip where COLMAP failed. #348 repeated it on three clips and changed the
verdict to **COLMAP-first with an 80 % registration guard, VGGT as fallback**. Neither
child ran the Godot carry, collision, traversal or render capture.

---

## 3. Step-by-step gap table

Symbols: **HAS** = equivalent exists and is exercised; **PARTIAL** = pieces exist but are
not wired/parameterised for a new splat; **LACKS** = no equivalent.

| # | Hunyuan step | Splat route today | Verdict | Concrete gap |
|---|--------------|-------------------|---------|--------------|
| 1 | Registered source + manifest + index | The four clips in #347/#348 are registered sources; splat scripts take a path and never read the manifest | PARTIAL | `run_pipeline.sh`/`convert_video.sh` accept `data/videos/<x>.mp4` with no source ID, no manifest-hash binding, no `source_registered` check |
| 2 | Source suitability decision | `capture_gate.py`/`validate_input.py` give a richer technical verdict | PARTIAL | gate verdict is not written to the source ledger; no `source_suitability_decision` binding; no operator scope |
| 3 | Hashed direct-frame batch | Stage A writes `images/` + `frames.json` (file, source index, timestamp) | PARTIAL | no per-frame SHA-256, no extraction-manifest hash, no `direct_frame_batch_extracted` event |
| 4 | Seed selection | none (splat uses the whole coverage set) | LACKS | no `seed_selected`; acceptable divergence for reconstruction, but the source ledger has no record of which frames were used |
| 5 | Guarded GPU attempt | #346 precheck (`run_freeview_vggt_pilot.py precheck`) + `preflight_hardware.py`; #347/#348 record peaks in reports | PARTIAL | guard results live in pilot reports/logs, not in per-source events or `gpu_guard.json`/`execution_guard.json` |
| 6 | Model run + output | Stages B/C produce `sparse/`, `scene.ply`, `tool_versions.json`; `pipeline_state.json` hashes inputs/outputs | PARTIAL | no `splat_route_started`/`splat_route_result` events; route provenance (VGGT vs COLMAP, registration count, reprojection error) is only in the report, not attached to the scene |
| 7 | Operator attempt feedback | none | LACKS | no per-attempt feedback record for splat quality |
| 8 | Room candidate authoring | Stage F produces assets + `scene_manifest.json`; no candidate record | LACKS | no `adaptation_*.json`, no candidate identity, no `module_profile/metadata/poetics/palette`, no operator decision |
| 9 | Candidate review bundle | `godot_walk/evidence/2026-12-05-*` pilot reports; no per-room review page/contact sheet/mechanics receipt | PARTIAL | evidence exists at pipeline level, not at candidate level |
| 10 | Design-round / variant feedback | #347/#348 compare route quality; no Godot-end variant review | PARTIAL | 349d will compare routes; no operator view-choice artifact yet |
| 11 | `room_candidate_reviewed` accepted event | none | LACKS | the ingest policy's acceptance gate is never reached by the splat route |
| 12 | Catalogue admission | none (forbidden by #349 constraints) | LACKS (intentional) | candidate can stop before admission; 349b/349c must not add a catalog entry or flip `layout_eligible` |
| 13 | Library index + version receipts | none for splat | LACKS (intentional at this stage) | index/version checks are global and must keep passing; no receiver exists for a splat room yet |
| 14 | Operator walk approval | manual `WALKTEST.md` process; no splat walk has been run | LACKS | no headless or human walk receipt for a splat candidate |

### 3.1 Additional splat-only strengths (do not lose them)

- `capture_gate.py` rejects weak captures *before* reconstruction; the Hunyuan route has
  no equivalent automated pre-gate.
- `collision_benchmark.json` scores the collision mesh with ten checks and records the
  failing metric; #91 used it to report the 20.3 % coverage honestly.
- `traversal_plan.json` derives probes/tolerances from the mesh, and `verify_traversal.gd`
  runs four deliberately broken scenes as negative controls.
- `pipeline_state.json` + `scene_manifest.json` are hash-chained across stages.

These should be folded into the Hunyuan-shaped records, not replaced.

---

## 4. Minimum new artifacts for a splat room to behave like a Hunyuan room

All paths are proposals; none is created by this task. Runtime-heavy outputs stay under
`/mnt/sharedOs/backrooms-track-a-runtime/`; only small receipts/evidence go in the repo.

### 4.1 Per-source reconstruction record (349b)

1. **`godot_walk/source_library/sources/<source-id>/splat/<run-id>/route.json`**
   - `source_id`, `source_sha256`, `source_manifest_sha256`, `extraction_manifest_sha256`
   - `routes[]`: `{route: "vggt", sparse_model, dataparser_transforms, ply, registration_count, reprojection_p95_px, export_peak_vram_bytes, train_step_budget, metrics:{psnr,ssim,lpips}}` and the same for `colmap_sequential` / `colmap_exhaustive`
   - `chosen_input_frames[]` (indices + per-frame SHA-256)
   - `guard`: RAM/VRAM at start, model, bf16, depth-chunk, one-process flag
2. **`godot_walk/evidence/<date>-dual-route-<source>/REPORT.md` + `metrics.json`**
   - the same shape as #347/#348, extended with the Godot-end columns (see 4.2)
3. **`godot_walk/source_library/sources/<source-id>/splat/<run-id>/vggt_export/`**
   - cost model, config and reprojection check receipts (small JSON; PLY stays in the
     runtime root)

### 4.2 Per-route Godot carry record (349c)

For each route's `scene.ply`, stage into a **candidate folder**, not directly into the
catalogue:

4. **`godot_walk/source_library/sources/<source-id>/rooms/<room-id>/`** containing:
   - `room.tscn` (or a staged copy of `assets/<scene>/<scene>.tscn`)
   - `alignment_manifest.json`, `traversal_manifest.json`, `collision_benchmark.json`
   - `scene_manifest.json`
   - `godot_verification.json` (new): headless load result, collision body/triangle count,
     spawn support, traversal route result, render capture paths + hashes
   - `capture_manifest.json` + a small set of PNGs (git-ignored by policy, referenced by
     hash)
   - `operator_review.json` (operator; same shape as the industrial hall's)
   - `adaptation_candidate.json` (`video_adaptation` schema: `source_observations`,
     `resolved_adaptation.catalog_admission = "candidate_not_admitted"`,
     `validation.stages[]`, `operator_decision`)
   - `REPORT.md` with the route comparison and the Godot-end verdict
5. **A candidate identity** (SHA-256 over the candidate folder manifest) so the operator
   decision can bind an exact candidate, as `candidate_identity` does for Hunyuan rooms.
6. **A `source_provenance[]` list** in the candidate record naming the ledger events,
   extraction manifest, route record, PLY/collision/manifest hashes and the Godot
   verification receipt.

### 4.3 Cross-cutting

7. **A small `splat_route.schema.json`** (new) for `route.json`/`godot_verification.json`,
   if a schema is preferred over free-form JSON. It is not frozen and does not touch the
   source-manifest schema.
8. **No catalog entry, no `layout_eligible` flip, no `catalog.json` edit** in 349b/349c.
   The candidate stops where `industrial-hall-panorama-v3` stopped before admission.

---

## 5. Minimum new ledger events

`godot_walk/source_library/event.schema.json` accepts any `event_type` matching
`^[a-z][a-z0-9_]{1,63}$` with a free-form `payload`, so these need **no schema change**.
They must be appended with `register_video_sources.append_event` under the source lock,
never by rewriting `events.jsonl`.

| Event | When | Payload (minimum) |
|---|---|---|
| `splat_route_authorized` | after the operator approves running both routes | route list, frame set hash, guard policy, issue |
| `splat_route_started` | once per route | `route`, `run_id`, `frames`, `guard_receipt` path+SHA |
| `splat_route_result` | once per route | `route`, `status`, registration count, points, reprojection p95, PSNR/SSIM, output hashes, elapsed |
| `splat_room_candidate_built` | after Stage F | candidate id, scene path, `alignment/collision/traversal/scene` manifest hashes, route |
| `splat_godot_verified` | after headless load + collision + traversal + capture | per-check pass/fail, log/capture hashes, engine version |
| `room_candidate_reviewed` | operator accepts/rejects the candidate | **reuse the existing type**; `decision`, `adaptation_id`, `candidate_fingerprint` |

Optional but useful for parity with the Hunyuan attempt loop:
`splat_route_feedback` (`improvement`, `failure_mode`, `plausible_next_step`).

The existing `source_ingestion_policy.evaluate_workflow` already stops on
`room_candidate_reviewed` with `decision=accepted`; reusing that type is what makes the
splat room "behave like" a Hunyuan room without teaching the policy a second lifecycle.

---

## 6. Minimum new scripts / changes

### 6.1 349b — dual-route reconstruction stage

1. **`godot_walk/scripts/run_splat_route_stage.py`** (or a `source_ingestion_runner.py`
   subcommand) that:
   - resolves a `source_id` through `video_source_library`, verifies the current source
     hash and manifest hash;
   - calls the existing `source_ingestion_runner.extract_frames` (direct decode,
     per-frame SHA-256, `direct_frame_batch_extracted`);
   - runs the **VGGT dense export** (reuse the `run_vggt_gsplat_pilot.py export` core /
     `vggt_colmap_export.py`) with bf16, `--depth-chunk 4`, per-frame point quota and the
     #346 precheck;
   - runs **COLMAP sequential then exhaustive** on the *same* frames with `pycolmap`;
   - writes `route.json` and appends `splat_route_started`/`splat_route_result`;
   - calls `model_coverage.py` and records the registration fraction for the 80 % guard;
   - trains the same short gsplat (same steps, same eval split) from each usable route
     using `train_splatfacto.sh` unchanged;
   - scores each route and writes the evidence report.
2. **A route selector helper** (or a flag) implementing #348's guard: COLMAP if
   registration ≥ 80 %, else VGGT. 349d owns the final cross-route selection rule; 349b
   only records both.
3. **Fix/expand `pose_vggt.sh`** (optional but recommended): its current `demo_colmap.py`
   path uses the 5.0 confidence threshold and a 12-frame cap, both of which #347/#348
   showed are wrong for this footage. Either wire the new exporter into it or keep
   `pose_vggt.sh` as the legacy path and let the new stage call the exporter directly.

### 6.2 349c — carry each route's splat into Godot

1. **`godot_walk/scripts/carry_splat_to_godot.py`** (or a shell orchestrator using the
   existing tools) that, per route:
   - optionally `clean_splat.py` (record the derivative report; use the same contract);
   - `measure_splat_frame.py` → `alignment_manifest.json` (VGGT route: use the
     VGGT-exported `sparse/0` + the Splatfacto run's `dataparser_transforms.json`;
     synthetic: chosen scale; real: `--footage-kind real --measured-reference`);
   - `generate_collision.py` → GLB + benchmark;
   - `traversal_plan.py` → traversal manifest;
   - `stage_godot.sh` → staged scene under a candidate folder;
   - append `splat_room_candidate_built`;
   - run the generic Godot verification (below) and append `splat_godot_verified`.
2. **`godot_walk/scripts/verify_staged_scene.gd`** (new, non-frozen) — a parameterised
   SceneTree script accepting `--scene=`, `--manifest=`, `--traversal=` and asserting:
   scene instantiates, GDGS node present, collision body/shape present, spawn ray hits
   the generated floor, alignment effective mapping matches the manifest, traversal
   battery passes, and exit code 0/1. This is the missing generic replacement for the
   corridor-named verifiers.
3. **A generic capture script** (new, or parameterise an existing capture `.gd`) accepting
   `--scene=` and `--out=`, writing a small set of fixed views + a `capture_manifest.json`.
4. **`godot_walk/scripts/build_splat_candidate.py`** (new) — assembles
   `adaptation_candidate.json`, `godot_verification.json`, candidate identity and
   `source_provenance[]` from the route record + staged assets. It must not write
   `catalog.json` or any library room.

### 6.3 Reuse, do not rewrite

`clean_splat.py`, `measure_splat_frame.py`, `generate_collision.py`, `traversal_plan.py`,
`stage_godot.sh`, `model_coverage.py`, `pipeline_state.py` and `scene_manifest.json` are
already the right primitives. 349c should orchestrate them, not clone them.

---

## 7. Can Godot load, collision and traversal run on a new splat without frozen edits?

| Check | Can it run? | Why / what is needed | Frozen edit? |
|---|---|---|---|
| Collision generation (`generate_collision.py`) | **Yes** | fully parameterised (`--manifest`, `--ply`, `--out`, `--report`), CPU + pinned npm tool; the contract supplies the frame and scale | No |
| Traversal planning (`traversal_plan.py`) | **Yes** | fully parameterised (`--manifest`, `--report`, `--glb`, `--out`), CPU-only | No |
| Collision acceptance (`collision_benchmark.json`) | **Yes** | written by `generate_collision.py`; the 90 % walkway check is the open quality issue, not a wiring issue | No |
| Godot import / headless load of a generated scene | **Yes at engine level** | `godot4 --headless --path godot_walk` can load any scene by path; `stage_godot.sh` generates `assets/<scene>/<scene>.tscn` from `scene_template.tscn` and instantiates `player.tscn` read-only | No |
| Existing `verify_scene.gd` on a new scene | **No** | hardcodes `res://scenes/corridor.tscn`, `import_test.tscn`, `player.tscn` | No, but it cannot be reused as-is |
| Existing `verify_alignment.gd` on a new scene | **No** | hardcodes `res://assets/corridor_splat/alignment_manifest.json` and the two corridor scenes | No, but it cannot be reused as-is |
| Existing `verify_traversal.gd` on a new scene | **Partly** | accepts `--scene=` but hardcodes `PLAN_PATH`/`LOG_PATH` to `res://assets/corridor_splat/traversal_manifest.json` / `traversal_run.log` | No; a small edit to this non-frozen script or a new wrapper is needed |
| Render capture on a new scene | **No** | existing capture scripts hardcode corridor scenes/poses | No; new generic capture script needed |
| Player controller / project settings | **Unchanged** | `scripts/player.gd`, `scenes/player.tscn`, `project.godot` are read-only | No |

**Answer:** the collision half runs on a new splat today with zero frozen-file edits. The
headless-load and traversal half can also run **without frozen-file edits**, but not
through the current hardcoded verifier entry points; 349c must add a parameterised
verifier (or edit `verify_traversal.gd`, which is not frozen). Nothing in this work needs
`catalog.json`, `project.godot`, `scripts/player.gd`, `MATERIAL_LANGUAGE.md` or a library
room to change.

Two wiring caveats:

- `stage_godot.sh` writes `godot_walk/current_scene.txt`, but no tracked Godot script
  reads it. `project.godot`'s main scene stays `res://scenes/corridor.tscn`. A new splat
  is only loaded if the verifier/capture is given the generated scene path explicitly.
  The "runtime picks up the new scene" comment in `stage_godot.sh` is stale.
- A new asset generates `.import` sidecars on first Godot import; those are not frozen and
  live beside the asset. Run one import pass first (for example
  `godot4 --headless --path godot_walk --import`) so the PLY and GLB have import metadata
  before a load test. Do not confuse those sidecars with the frozen `corridor_splat`
  asset.

---

## 8. Recommended order for 349b and 349c

### 349b first (producer)

Reason: 349c needs two concrete splats plus a route record that says which sparse model,
dataparser transform, frame set and metrics belong to each. Without that record, 349c
would have to guess which `sparse/<n>` and which `dataparser_transforms.json` pair with
which `scene.ply`.

349b acceptance criteria:

1. Same frame set through both routes, recorded with per-frame hashes.
2. Per-route `sparse_model`, `dataparser_transforms`, `scene.ply`, registration count,
   reprojection error, training budget and PSNR/SSIM.
3. `model_coverage.py` result recorded and the 80 % guard applied.
4. `route.json` + `splat_route_result` events appended; no existing event edited.
5. The same precheck gate as #346; no OOM, no earlyoom.
6. Full suite + `version_table.py check` + `module_chain_versions.py check` +
   `library_upgrade.py postcheck`.

### 349c second (consumer)

Order **inside** 349c:

1. **Alignment on each route** (`measure_splat_frame.py`) — this is the gate that decides
   whether the route is carryable at all. A route with an unusable up-axis or scale stops
   here, cheaply.
2. **Collision + traversal** (`generate_collision.py`, `traversal_plan.py`) — already
   parameterised; this is where the 20.3 % coverage failure will show up per route.
3. **Headless load + traversal** — add the generic verifier first; run it on both routes.
4. **Render capture** — add the generic capture; produce a small fixed-view set.
5. **Candidate record + operator decision** — assemble `adaptation_candidate.json`,
   candidate identity and `source_provenance[]`; append `room_candidate_reviewed`.
6. **Stop.** Do not add a catalog entry, do not flip `layout_eligible`, do not run
   scene-editing godot-mcp tools on library rooms.

349c acceptance criteria:

1. Every route that reaches Godot has `alignment_manifest.json`, `collision.collision.glb`,
   `collision_benchmark.json`, `traversal_manifest.json`, `scene_manifest.json` and a
   generated `.tscn`.
2. `godot4 --headless` loads the generated scene and the generic verifier exits 0 (or
   reports a route-specific failure).
3. Traversal battery exit 0 with the four negative controls still failing for their own
   reasons.
4. Small render captures exist and are referenced by hash.
5. `godot_verification.json` and `splat_godot_verified` are written; no frozen file is
   modified.

### 349d (later)

The selection rule should read `godot_verification.json` first (loads, walkable,
traversal), then the quality metrics from 349b; prefer the route that passes the Godot
gate, then the higher score; mark INCONCLUSIVE when both are poor (as #348 did for
`gopro_fpv` at ~12 dB).

---

## 9. Checks for this task

This task changes no code, no catalog and no ledger. The required checks are still run
and recorded in the final response:

```bash
python3 -m pytest -q godot_walk/scripts
python3 godot_walk/scripts/version_table.py check
python3 godot_walk/scripts/module_chain_versions.py check
python3 godot_walk/scripts/library_upgrade.py postcheck
```

No GPU was used; no model was run; no runtime artifact was written outside the repo.
The only tracked addition is this report.
