# #409 — Luanti pilot P1: isolated engine, `backroomtest` a25, catalogue bridge, measured-mesh probe

Date: 2026-12-14. Attempt 1/20. **Non-commercial research only.**

Status: **pilot run and measured; nothing admitted, nothing migrated, no catalog
entry, no frozen file touched.** `registration_accepted=false`,
`scale_calibrated=false` everywhere. No catalog edit, no library room edit, no
`scripts/player.gd`, `project.godot`, `room_catalog/MATERIAL_LANGUAGE.md` or
catalog/frozen-file change. Binaries, the extracted game, the world database and
the full-size media stay in the runtime directory
(`/mnt/sharedOs/backrooms-track-a-runtime/luanti/`); only the small metrics,
manifests, hashes and three 1280×720 captures are in this directory.

## Verdict

- **The engine builds and passes its own tests in isolation.** Luanti **5.18.1**,
  tag commit `d4692a50d06084b2ad422a8c6b050693563225af`, built from source under a
  Nix flake inside the runtime directory, `Release`, `RUN_IN_PLACE`, client +
  server + unittests: **352 / 352 unit tests passed, 0 / 50 modules failed**
  (9.8 s). The repository-root `flake.nix` was not edited.
- **The game archive matches the pin exactly.** `backroomtest` **a25**,
  **2 909 213 bytes**, sha256
  `14cc260faf453a1287d5b150c31f7aef52ce72cde07438a274c1307a305b3787` — the value
  the operator gave, no mismatch, no substitution. Extracted tree hash
  `b9523d86…` (`737` files).
- **The dedicated server loads a25 with no Lua error.** From launch to
  `listening` **~1.5–2 s**; one 3×3×3-mapblock emerge (27 blocks, 48 m cube) took
  **171.2 ms**, i.e. **6.34 ms/block**; the node census of the same volume
  (**35 937 nodes**, 17 239 non-air) took **9.6 ms**; peak server RSS
  **195 – 209 MB**; the whole measured run (catalogue read, emerge, 9-cell
  layout, mesh probe, 4 s physics window) took **9.04 s** wall.
- **The catalogue bridge works and is read-only.** All **19** modules are
  projected and classified: **9 fit, 7 missing socket, 3 overflow** on a 20 m
  cell (16 m cell: **4 / 2 / 13**). The eight accepted standalone rooms are all
  classified: **7 have no socket at all**, **1 (nested-light corridor, 24 m)
  overflows the cell**. Both `layout_eligible` modules fit with **0.0 m**
  clearance on their 20 m axis. The Lua mod read the same plan file and logged
  **9/9 cells**, and the layout placed **9 207 nodes with 54 doorway openings in
  287.6 ms**.
- **The measured mesh renders, but the engine costs are real.** The #398
  Cathedral slot loft (**2 832 triangles, 5.02 × 4.41 × 12.81 m**) loads as an
  entity in **0.055 ms** and as a node mesh in **0.007 ms**; probe media total
  **3.26 MB**. Two engine limits appeared on the first attempt: a `.glb` **with
  embedded images is rejected** ("embedded images are not supported"), and an
  entity mesh needs **one texture per surface** (3 for the merged mesh). With
  those fixed the mesh renders at 1:1 metres (`visual_size = 10`, 10 units = 1
  node) next to a 4-node metre column in the capture.
- **The collider is the hard limit, as predicted.** An entity has exactly one
  AABB. Measured against the mesh, that box stands **1.71 m (y = 0.3 m) to
  1.94 m (y = 2.0 m)** outside the measured wall at its narrowest section, so a
  walker using it can stand ~1.7–1.9 m inside rock. The measured floor of this
  room is flat at `y = 0`, so the vertical residual of the AABB floor is
  **0.000 m** here — the error is lateral, not vertical.
- **Client capture is CPU/llvmpipe and that is recorded.** Xvfb + Mesa
  **llvmpipe (LLVM 20.1.2)** at **1280×720**, **52 FPS**, **18 ms** draw time,
  view range 80, client peak RSS **430 MB**, **VRAM unchanged at 2 197 MiB**
  before and after. No GPU device was used; the NVIDIA card and the operator's
  processes were not touched.

## 1. Guard and method

The #346 GPU guard was evaluated first and passed, then the renderer was still
CPU. Both facts are in `provenance/guard_precheck.json`:

| Check | Floor | Measured | Result |
|---|---|---|---|
| Free VRAM (RTX 4070 Ti, 12 282 MiB) | ≥ 8 GiB | **9.85 GiB** | pass |
| Host RAM available incl. reclaimable ZFS ARC | ≥ 32 GiB | **42.97 – 43.34 GiB** (14.3 GiB `MemAvailable` + 28.7 GiB reclaimable ARC) | pass |
| GPU processes of ours | ≤ 1 | **0** (two operator `solidcraft` processes present, untouched) | pass |

No guard was overridden. The pilot never starts a GPU process: the only headless
GL path on this host is Mesa llvmpipe, because the Nix X server has no GLX module
and the Nix GL stack has no matching GLX visual on the system X server. The
client therefore renders through **EGL + llvmpipe** (`SDL_VIDEO_X11_FORCE_EGL=1`
with the Nix Mesa EGL vendor file). This is the approved capture-step CPU
fallback; it is recorded here, in `client_metrics.json` and in the capture
script. Swap was already 16.3 GiB used at precheck (operator baseline) and did
not grow because of this run.

## 2. Engine build in isolation (Q1)

Everything is under `/mnt/sharedOs/backrooms-track-a-runtime/luanti/`:

```
flake.nix / flake.lock      # devShell: cmake, ninja, gcc, SDL2, libGL, luajit,
                            # curl, jsoncpp, gmp, libpng/jpeg, zlib, zstd, bzip2,
                            # libzip, sqlite, openal, ogg/vorbis, freetype,
                            # X11 libs, xvfb-run, xdotool, mesa, imagemagick
build-engine.sh             # cmake -S src -B build -G Ninja (Release, LTO off)
src/                        # luanti 5.18.1 source + build (RUN_IN_PLACE)
bin/                        # empty; binaries land in src/bin (RUN_IN_PLACE)
games/backroomtest/         # a25, LICENSE kept
worlds/pilot/               # disposable world + worldmods/luanti_pilot
config/, artifacts/, logs/, screenshots/
```

Two build facts worth recording:

- The flake needed `libzip` (the game loads maps/blocks through it) beyond the
  dependency list #408 guessed from the repository flake; the final list is the
  one in `flake.nix`.
- `RUN_IN_PLACE` puts the game search path at `src/games/`, so
  `src/games/backroomtest` is a symlink to `games/backroomtest`. The engine
  reports `Luanti 5.18.1 (Linux)`, LuaJIT `2.1.1741730670`, GCC 14.3.

Unit tests: `luanti --run-unittests` → **50 / 50 modules, 352 / 352 tests, 0
failed**, 9 826 ms.

## 3. Smoke test and engine measurements (P1)

World: fixed seed **409**, `mg_name = v7`, game `backroomtest`, sqlite3
backends, disposable. One server run does every phase and writes one metrics
file (`provenance/pilot_metrics_server.json`, 19 516 bytes, sha256
`83506456…`).

| Measure | Value |
|---|---|
| Launch → `listening` | ~1.5 s |
| 3×3×3 mapblock emerge (27 blocks) | **171.2 ms**, 6.34 ms/block (1 generated, 6 from memory, 20 cancelled at merge, 0 errored) |
| Node census of the same volume (35 937 nodes) | **9.6 ms**, 3.76 M nodes/s |
| Census top nodes | air 18 698, `br_core:carpet_0` 8 712, `br_core:concrete_grey` 5 826, `br_core:ceiling_conduit_grey` 1 089, `br_core:ceiling_tiles_yellow` 1 089, `br_core:wallpaper_0` 340 |
| Catalogue plan read (`core.parse_json`) | 25 250 bytes in **1.09 ms** |
| 3×3 lattice layout | 9 207 nodes in **287.6 ms** (32 009 nodes/s), 54 doorway openings |
| Server peak RSS | **209 052 KiB** (final run; 188–197 MB on earlier runs) |
| Full measured run wall time | **9.04 s** |
| Server log errors | **0** errors; 9 207 engine `Map::getNodeMetadata(): Block not found` warnings, which is the cost of writing probe nodes into mapblocks that a player-less server has not loaded yet |

The engine's own log confirms `version: 5.18.1 | game: BackroomTest` on the
client chat line, and the 52 FPS / 18 ms numbers are visible in the debug-overlay
capture rather than asserted.

One practical trap is worth recording: a player-less dedicated server does not
have the probe mapblocks loaded, so `core.set_node` into them is a no-op
(`Map::getNodeMetadata(): Block not found`). The pilot's first attempts placed
the node mesh and the test objects into unloaded blocks and silently lost them.
The working order is: force-load the blocks (`core.forceload_block`), wait at
least one server step (**1.5 s** here), then write. After that the node mesh
reads back as `luanti_pilot:loft_node`.

## 4. Catalogue bridge, no rendering (P2)

`scripts/project_catalog.py` reads `godot_walk/room_catalog/catalog.json`
(read-only) and projects each module footprint onto the pilot cell. Rules:

- **fit** — footprint span ≤ cell size on both axes, at least one socket, every
  socket lies on the footprint boundary (≤ 0.06 m, the catalogue's jamb
  tolerance), and every socket's clear width fits the cell;
- **missing socket** — fits, but the module declares no socket at all;
- **overflow** — span exceeds the cell, or a declared socket is not on the
  footprint edge, or its clear width exceeds the cell.

Results, same seed (409) and same plan in Python and Lua:

| Cell | fit | missing socket | overflow |
|---|---|---|---|
| 20 m (Level 0) | **9** | **7** | **3** |
| 16 m (Levels 84/96/167) | **4** | **2** | **13** |

Eligibility split (catalog `variant_status`): **2 layout_eligible**, **8
accepted standalone**, **9 not layout eligible**.

- The eight accepted standalone rooms are the honest result: **seven declare no
  socket**, so nothing can be joined to them by the catalogue's own rules, and
  `video_d857abe7a94da9d1_nested_light_corridor_v1` (10 × 24 m) overflows the
  20 m cell by 4 m.
- The two `operator_pair_tested_layout_eligible` corridors are 16 × 20 m and fit
  the 20 m cell with **0.0 m** clearance on the long axis; at 16 m both
  overflow, so the 16 m levels can only host the smaller rooms (`gopro
  industrial hall` 16 × 13 m fits with 0.0 m, `bill viola single room` 8 × 8 m
  fits with 8.0 m).
- The Lua side is read-only: `worldmods/luanti_pilot/plan.lua` parses the same
  JSON (`core.parse_json`) and logs **every cell and module**
  (`[pilot:plan] cell=… module=…`), hashing the bytes it read
  (`39ae13e2…`), which equals the file hash in Python. Selection is deterministic
  (`sha256(seed:cell)` over sorted ids), so the same seed gives the same plan.
- `worldmods/luanti_pilot/lattice.lua` then builds a 3×3 lattice of 20 m cells:
  carpet floor, ceiling tiles, wallpaper walls, a 2 m doorway on a side only
  where the assigned module declares a socket (54 openings), one light per cell.
  The capture `captures/lattice_layout_1280x720.jpg` is that layout in the game.

## 5. Measured mesh probe (P3)

Mesh: the **#398 aligned Cathedral slot loft** (`geometry_spec_aligned.json`,
builder `…/cathedral-loft/loft_mesh.gd`, spec `46edabd3…`, builder `fbf3ab5d…`),
built headless in Godot 4.6.3 (`scripts/export_cathedral_loft.gd`) and exported
as OBJ + GLB. No VGGT, model or GPU run; the mesh is the repository's measured
geometry.

| Artifact | Size | Note |
|---|---|---|
| `cathedral_loft_aligned.obj` | **827 779 B** | 3 surfaces, 2 832 triangles, normals + UVs, **292 B/triangle** |
| `cathedral_loft_aligned_merged.glb` | **565 920 B** | one surface, no material (the loader-friendly form) |
| `cathedral_loft_aligned.glb` | **3 369 300 B** | 3 surfaces with **embedded** PNG images — rejected by Luanti |
| wall atlas | 4 608 × 512, 1 864 541 B | 9.4 MiB RGBA uncompressed, 4 608 px < the 16 384 px texture cap |
| floor atlas | 2 048 × 448, 914 106 B | 3.7 MiB RGBA |
| probe media as loaded | **3 258 326 B** | OBJ + merged GLB + wall atlas + ball texture |

In-engine results (same run, `pilot_metrics_server.json`):

- **Entity mesh**: spawn `core.add_entity` **0.055 ms**, `visual_size = 10`
  (10 units = 1 node) renders the 12.81 m slot at 1:1 with the 4-node metre
  column in `captures/measured_mesh_probe_1280x720.jpg`.
- **Node mesh** (`drawtype = "mesh"`, OBJ, 1 unit = 1 node):
  `core.set_node` **0.007 ms**, node present after placement
  (`luanti_pilot:loft_node`). A node mesh sits on **integer nodes** and cannot be
  rotated except in 90° steps, so a 0.05 m-placed room would have to be baked
  into model vertices and nodeboxes.
- **Media limits met**: both atlases are far under the ~16 MB media-file limit
  and under the 16 384 px texture cap; OBJ ASCII cost is ~292 B/triangle, so the
  #404 141 729-triangle surface would be **~41 MB as this OBJ** (≈14 MB at the
  100 B/triangle rule of thumb) and is **not** loadable as one media file.
- **Two loader limits found**: a GLB with embedded images is rejected
  (`Irrlicht: …glb: embedded images are not supported`), and an entity mesh with
  several surfaces needs **one texture per surface** (`missing 2 more
  texture(s)`), i.e. the 3-surface export needs three textures or a merged
  single-surface export.

## 6. Collider limits (measured, P3)

`scripts/measure_mesh_collider.py` measures the exported mesh (read-only):
2 832 triangles, 8 496 vertices, AABB **5.0211 × 4.4102 × 12.8133 m**, floor
area **31.37 m²**, floor at `y = 0.000` everywhere (501 sampled columns, σ = 0).

| Section height | Measured clear width (min / p50 / max) | AABB lateral overhang |
|---|---|---|
| y = 0.3 m | 1.589 / 2.664 / 3.309 m | **1.716 m** |
| y = 1.1 m | 1.598 / 2.666 / 3.262 m | **1.712 m** |
| y = 2.0 m | 1.136 / 2.353 / 2.945 m | **1.943 m** |

So: the vertical AABB error is **0.000 m for this room** (its measured floor is
flat), and the error a walker feels is **lateral, 1.7–1.9 m at the narrowest
sections**. A node-box collider approximating the slot would have to be many
boxes; one AABB cannot represent it. This is a collider limit, not a
registration result.

One test **failed and is reported as not verified**: the ball-drop collider test
(drop objects inside and outside the AABB and compare rest heights) returned
identical results inside and outside, which means entity physics did not tick in
a player-less dedicated server even with force-loaded blocks. The numbers are in
the metrics file; the conclusion "AABB is solid and encloses the room" is the
engine's documented behaviour and the geometry above, **not** a measured
walk test. A walk test needs a connected client and was not automated in this
pilot.

## 7. What this pilot does and does not prove

**Does:** Luanti 5.18.1 runs `backroomtest` a25 headless and with a client; the
catalogue can be read and projected from Lua with no frozen-file change; a 20 m
lattice-room layout can be generated from catalogue metadata and rendered; one
measured room renders as an entity and as a node mesh at 1:1 metres for a few MB
of media; and the collider is an AABB with a measured 1.7–1.9 m lateral error.

**Does not:** prove registration, scale calibration or appearance parity; prove
that a 141 729-triangle room is loadable (it is not, as one OBJ media file);
prove walking on measured triangles (there is no trimesh collision); prove GPU
behaviour (the capture is llvmpipe); or prove the a25 mapgen is deterministic
across engines beyond the fixed seed here. No catalogue entry, `layout_eligible`
flip or measured-room reuse is proposed.

## 8. Reproduction

All commands run in `/mnt/sharedOs/backrooms-track-a-runtime/luanti/`:

```sh
nix develop -c ./build-engine.sh                    # engine 5.18.1
./src/bin/luanti --version
nix develop -c ./src/bin/luanti --run-unittests
sha256sum artifacts/backroomtest-a25.zip            # must match the pin
nix develop -c ./capture.sh                         # Xvfb + llvmpipe capture
./src/bin/luantiserver --config config/pilot.conf --world worlds/pilot \
  --gameid backroomtest --logfile logs/server_final.log   # measured run
```

Repository-side scripts (read-only towards the catalogue):

```sh
python3 godot_walk/evidence/2026-12-14-luanti-pilot/scripts/project_catalog.py \
  --out /mnt/sharedOs/backrooms-track-a-runtime/luanti/worlds/pilot/pilot_map.json
python3 godot_walk/evidence/2026-12-14-luanti-pilot/scripts/guard_precheck.py \
  --out godot_walk/evidence/2026-12-14-luanti-pilot/provenance/guard_precheck.json
python3 godot_walk/evidence/2026-12-14-luanti-pilot/scripts/measure_mesh_collider.py \
  --obj /mnt/sharedOs/backrooms-track-a-runtime/luanti/assets/cathedral_loft_aligned.obj \
  --out godot_walk/evidence/2026-12-14-luanti-pilot/provenance/mesh_collider_metrics.json
python3 -m pytest godot_walk/evidence/2026-12-14-luanti-pilot/scripts -q
```

## 9. Checks run

| Check | Command | Result |
|---|---|---|
| Engine version | `./src/bin/luanti --version` | `Luanti 5.18.1 (Linux)`, LuaJIT 2.1.1741730670 |
| Server version | `./src/bin/luantiserver --version` | `Luanti 5.18.1` |
| Engine unit tests | `luanti --run-unittests` | 50/50 modules, 352/352 tests, 0 failed |
| Pilot projection tests | `python3 -m pytest godot_walk/evidence/2026-12-14-luanti-pilot/scripts -q` | **13 passed** |
| Repository script suites | `python3 -m pytest godot_walk/scripts -q` | **2 078 passed, 5 skipped, 96 subtests** (8 min 27 s) |
| Version checks (the three) | `godot_walk/scripts/check_versions.sh` | version table ok, module chain ok, retired literals ok |
| Lint | `ruff check` + `ruff format --check` on the pilot scripts | clean |

## 10. Files

```
godot_walk/evidence/2026-12-14-luanti-pilot/
  REPORT.md
  captures/lattice_layout_1280x720.jpg
  captures/measured_mesh_probe_1280x720.jpg
  captures/measured_mesh_probe_debug_fps_1280x720.jpg
  fixture/pilot_map.json                     # the plan the Lua mod read
  fixture/probe_mod/                         # the read-only Lua probe mod (source only)
  fixture/runtime/                           # flake.nix, flake.lock, build/capture scripts, configs
  provenance/client_metrics.json
  provenance/guard_precheck.json
  provenance/manifest.json                   # hashes of engine, game, mod, mesh, captures
  provenance/mesh_collider_metrics.json
  provenance/mesh_export_report.json
  provenance/pilot_map_16m.json              # 16 m-cell projection (Levels 84/96/167)
  provenance/pilot_metrics_server.json       # the server-run metrics file
  scripts/build_manifest.py
  scripts/export_cathedral_loft.gd
  scripts/guard_precheck.py
  scripts/measure_mesh_collider.py
  scripts/project_catalog.py
  scripts/test_luanti_pilot.py
```

Runtime-only (not committed): `src/` (engine source and build), `src/bin/luanti`,
`src/bin/luantiserver`, `games/backroomtest/`, `worlds/pilot/` (map.sqlite,
`worldmods/luanti_pilot`), `artifacts/backroomtest-a25.zip`, full-size
screenshots, logs.
