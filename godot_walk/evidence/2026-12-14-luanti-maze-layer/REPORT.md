# #412 — Luanti Lua maze layer: portals, doors and level transitions from module metadata

Date: 2026-12-14. Attempt 1/20. **Non-commercial research only.**
Update 2026-12-15: capture script migrated to the #414 virtual-display wrapper
(`godot_walk/scripts/virtual_display.sh`, offscreen SDL + NVIDIA EGL
surfaceless, no window on the operator display) with in-process SDL key
injection; the stored GPU measurements and screenshots remain the verified
2026-12-14 run recorded before that rule. Repository suite status completed
(see §6).

Status: **a deterministic, runtime-only Lua maze mod builds and runs a walkable
multi-room maze on the GPU client, driven by the #409 catalogue bridge and the
#410 0.5 m voxel rooms.** 26 rooms (25 excluding the Level 1 gallery), 25 546
nodes on a 0.5 m sub-voxel lattice, 17 socket/doorway edges, 5 animated doors
and 19 portal pads (pair, level-transition and seeded-random) were built,
measured and exercised by a real client. Nothing is admitted to the catalog;
no catalog entry, frozen file, library room, `scripts/player.gd`,
`project.godot`, `room_catalog/MATERIAL_LANGUAGE.md` or repository flake was
changed. All binaries, the engine, the world, full logs and raw PNGs stay in
`/mnt/sharedOs/backrooms-track-a-runtime/luanti/`; only small metrics,
manifests, hashes, scripts, configs and 1280×720 JPEG captures/crops are under
this evidence directory.

## Verdict

- **Rooms placed: 26 total / 25 excluding the Level 1 gallery.**
  - **2 measured 0.5 m voxel rooms** from #410: Cathedral (`cathedral_05m`, one
    20 m bay cell) and Hall v2 (`hall_v2_05m`, a 2-cell 20 × 40 m bay). Both are
    translated into the maze and connected through carved 2 m wide × 3 m high
    north tunnels to the grid.
  - **16 catalogue fit cell shells** on the 4 × 4 grid, covering all **9** `fit`
    modules from the #409 bridge (5 single-socket leaves, 6 opposite-socket
    straights, 5 three-socket tees; 7 deterministic repeats). Each shell is
    20 × 20 × 4.5 m with 0.5 m floor/ceiling/wall voxels and 2 m wide × 3 m
    high doorways on the declared socket sides.
  - **7 missing-socket vaults** on **Level 1 (portal annex)**: the 7 catalogue
    modules that fit 20 m but declare no socket are placed as sealed
    metadata-shell vaults, each reachable only through a paired portal pad from
    the Level 1 gallery.
  - **1 Level 1 gallery** (10 × 64 m portal corridor with 8 pads: 1 level return
    + 7 paired exhibit portals).
- **Socket / overflow handling (from #409: 9 fit, 7 missing socket, 3 overflow).**
  - **9 fit** modules are all socket-connected in the 4 × 4 grid. The socket
    tiling uses 32 catalogue sockets: 30 form the 15 internal tree edges
    (connected 4 × 4 grid), and 2 south-boundary sockets connect the grid to the
    measured Hall v2 and Cathedral bays. 17 edges total, 5 of them animated
    doors, 12 open doorways.
  - **7 missing-socket** modules are not silently dropped: each is placed in a
    Level 1 portal-only vault (`godot_gopro_industrial_hall_frame1097_v1`,
    `video_b9161c467ed2d30a_bill_viola_single_room_v1`,
    `video_22909eb734e4d8e2_slot_canyon_courtyard_v1`,
    `video_d92fc1fa764aa3a2_snow_garden_courtyard_v2`,
    `video_102caf53423018b7_chevron_corridor_v1`,
    `video_2671b32f256a4ee7_chevron_corridor_v1`,
    `video_61b91dbeb9026dc7_chevron_cross_corridor_v1`), reached by portal pads.
  - **3 overflow** modules are **not placed in a 20 m cell and not rescaled**
    (`scale_calibrated=false`): `godot_source_textured_large_room_v1`
    (`socket_not_on_footprint_edge`, 19 × 10 m),
    `video_d857abe7a94da9d1_nested_light_corridor_v1`
    (`footprint_exceeds_cell`, 10 × 24 m) and
    `video_d857abe7a94da9d1_nested_light_corridor_v2_north_south_socket_v1`
    (`footprint_exceeds_cell`, 10 × 24 m). All 19 module statuses are in
    `provenance/maze_metrics.json` and `fixture/maze_plan.json`.
- **Deterministic by seed.** Seed **412**: plan SHA-256
  `1c80ee5f…` (`51 514` bytes); two independent Python processes with different
  `PYTHONHASHSEED` produce the same file; the Lua mod read the same bytes
  (hash logged in the server metrics). The random portal destination sequence
  is a 16-entry deterministic list from `sha256(seed:random_portal:i)`.
- **Generation is fast.** Python plan **23.7 ms**; in-edge Lua build **1.72 s**
  wall including a 1.0 s block settle wait: geometry 12.3 ms (104 054
  sub-voxels), node-cell grouping 9.8 ms (25 546 node cells), emerge 287.5 ms,
  placement 363.0 ms (72 973 nodes/s), read-back **0 / 25 546 mismatches**.
- **GPU client proved NVIDIA and fast; #346 guard passed for every GPU run.**
  - Renderer `4.6.0 NVIDIA 595.112.07`, `NVIDIA GeForce RTX 4070 Ti/PCIe/SSE2`,
    1280×720, host overlays from #411. The measurements and captures in this
    evidence set are from the verified 2026-12-14 run, recorded before the
    #414 virtual-display rule; the capture script now re-execs through
    `godot_walk/scripts/virtual_display.sh` (backend `offscreen-egl`: SDL
    offscreen + NVIDIA EGL surfaceless, no X display or window) and injects
    F1/F2/F5/F12/W through `fixture/sdl_keyinject.c`. The #414 smoke
    (`maze_walk.sh` on the same runtime, see
    `godot_walk/evidence/2026-12-15-virtual-display/REPORT.md`) verified that
    exact offscreen NVIDIA path (`Renderer: NVIDIA GeForce RTX 4070 Ti/PCIe/SSE2`)
    with no window on the operator display.
  - **FPS on GPU: 59 FPS** (capped by `fps_max = 60`, drawtime **0.1 ms**,
    jitter 1124.1%) and **999 FPS** uncapped (still capped at the 1000 FPS test
    limit, drawtime **0.0 ms**, jitter 10447.2%) from the client F5 debug
    overlay.
  - **VRAM delta +265 MiB** capped / **+242 MiB** uncapped (base ~2.6 GiB used
    on the shared GPU; released after exit); client peak RSS 654 MiB / 614 MiB.
  - **Guard:** free VRAM **9.476 / 9.455 / 9.476 GiB ≥ 8 GiB**; host RAM
    incl. reclaimable ARC **45.108 / 45.133 / 45.154 GiB ≥ 32 GiB**; GPU
    processes of ours **0 before each run, 1 Luanti client during**; 11–12
    operator `solidcraft` processes recorded and never touched. No guard was
    overridden or bypassed.
- **Walkable and transitioned in the real GPU client.** A real `xdotool`
  `W`-walk from inside the first catalogue cell moved **10.997 m** (capped) /
  **11.079 m** (uncapped) through the proximity-opened animated door with
  `max |Δy| = 0.020 m` (stayed on the floor); the client also stepped through a
  level-transition portal (0 → 1), a paired portal (gallery → missing-socket
  vault, 1 → 1) and a deterministic random portal (1 → 0), with **0 client and
  0 server errors**.
- **Attribution:** doors and portals are written for this task patterned on
  `backroomtest` a25 (MIT code, © 2025 Sumi/SumianVoice): closed/open node
  blocker swap + short-lived animated entity, and portal group/globalstep
  relocator with anti-ping-pong logic. **No backroomtest/CC-BY media was copied
  into the maze or measured rooms**; all maze textures are procedurally
  generated, and measured rooms use the #410 6×6×6 palette.

## 1. Guard and capture environment

The #346 guard was checked before every GPU run (`provenance/guard_precheck.json`,
`provenance/guard_gpu_capped.json`, `provenance/guard_gpu_uncapped.json`; the
capture script aborts non-zero on failure):

| Check | Floor | Precheck | Capped run | Uncapped run | Result |
|---|---|---:|---:|---:|---|
| Free VRAM (RTX 4070 Ti, 12 282 MiB) | ≥ 8 GiB | **9.476 GiB** | **9.455 GiB** | **9.476 GiB** | pass |
| Host RAM available incl. reclaimable ARC | ≥ 32 GiB | **45.108 GiB** | **45.133 GiB** | **45.154 GiB** | pass |
| GPU processes of ours | ≤ 1 | **0** | **0** precheck, 1 client during | **0** precheck, 1 client during | pass |
| Operator processes touched | none | 11 `solidcraft` recorded | 11 recorded, untouched | 11 recorded, untouched | pass |

The 2026-12-14 capture run used the #411 GPU path: host NVIDIA 595.112.07 +
glvnd 1.7.0 + host X11/XCB symlink overlays (`host-glvnd-libs/`,
`host-x11-libs/`, no host libc in `LD_LIBRARY_PATH`), software GL vars unset,
`__GLX_VENDOR_LIBRARY_NAME=nvidia`, on the operator X session. For this review
tree `capture_maze_gpu.sh` has been migrated to the #414 wrapper
`godot_walk/scripts/virtual_display.sh`: GPU modes run with backend
`offscreen-egl` (SDL offscreen + NVIDIA EGL surfaceless, **no X display and no
window on the operator display**; the caller's DISPLAY is discarded) and
`llvmpipe` runs on a private Xvfb `>= :90`; keys F1/F2/F5/F12/W go through the
same-process `SDL_PollEvent` shim (`fixture/sdl_keyinject.c`). The #414 report
separately records a smoke run of `maze_walk.sh` on the offscreen NVIDIA path
with `display: null` and no window on the operator screen. The CPU
`luantiserver` process is the world server; only one Luanti **GPU client**
process of ours runs at a time (confirmed by `nvidia-smi pmon` listing one
`luanti` G process and the client mapping `libGLX_nvidia.so.595.112.07`,
`libnvidia-*`). Client config has `show_debug_info=false`; F5 cycles the debug
overlay for the debug capture (OCR in `scripts/collect_maze_provenance.py`).
Capture timing uses server mod log markers (`[maze:view] id=… ready`), not
fixed sleeps.

## 2. Plan and geometry (deterministic, 0.5 m lattice)

`scripts/generate_maze_plan.py` reuses `project_catalog.classify` from #409 to
classify all 19 catalogue modules on a 20 m cell (same result: 9 fit / 7
missing socket / 3 overflow). It then:

1. Finds a deterministic 4 × 4 socket-mask tiling (`leaf ×5`, `straight ×6`,
   `tee ×5`: 32 sockets = 15 internal tree edges + 2 south bay sockets) with
   boundary sides sealed except the two measured-room attachments at grid cells
   `(1,3)` and `(3,3)`.
2. Assigns all 9 fit modules at least once (leaves: bay column, single pocket,
   large room hall end; straights: pass-through, two chevron corridors, cross
   corridor, wooden verdure; tee: three-way pocket), repeating 7 modules
   deterministically with seeded SHA-256 ordering.
3. Places the two #410 measured 0.5 m scenes in bays at plan origins
   `[60,0,80]` (Cathedral, node offset `[10,0,3]`) and `[20,0,80]` (Hall v2,
   offset `[8,0,8]`), with 0.5 m-aligned carve/add boxes for 2 m wide × 3 m
   high connecting tunnels and 3 m corridors.
4. Places all 7 missing-socket modules in sealed Level 1 vaults (sized from
   their footprint spans, clamped to ≤16 m) in a 3 × 3 vault grid at plan
   origin `[130,0,0]`, and a 10 × 64 m gallery at `[100,0,0]`.
5. Chooses 5 deterministic animated doors among the 17 edges, 16 pair pads
   (7 gallery↔vault, 1 Cathedral↔Hall), 2 next-level pads (level 0 → 1 and
   back) and 1 random pad with a 16-entry seeded destination list.

All geometry is authored on the 0.5 m lattice: the Lua mod registers 255
8-bit occupancy-mask nodeboxes (`maze:voxel_<mask>`, 2×2×2 half-metre
sub-voxels per 1 m node) plus `maze:light`, and groups all solid sub-voxels
into 1 m nodes; measured scene patterns are converted to the same masks and
keep their #410 `param2` palette colours. Catalogue shells use authored palette
indices (floor 85, wall 164, ceiling 172; gallery 86/140; vault accents vary
by seeded hash).

Plan invariants verified by `scripts/test_luanti_maze.py` and by the server
read-back: 16 shells + 2 measured rooms + 7 vaults + 1 gallery = 26 rooms;
18 grid/measured nodes connected by 17 edges (tree); every shell socket side
matches the catalogue bridge after rotation; all coordinates are multiples of
0.5 m; Lua read-back 25 546 / 25 546 nodes matched (name and `param2`).

### 2.1 Generation time

| Phase | Value |
|---|---:|
| Python plan generation (seed 412, 51 514 bytes) | **23.73 ms** |
| Lua plan read (`core.parse_json`) | **1.274 ms** |
| Measured scene load (Cathedral 11 679 B + Hall 30 kB #410 scene JSONs) | **3.673 ms** |
| Node registration (255 voxel masks + light + blocker) | **3.932 ms** |
| Geometry build in memory (104 054 sub-voxels, 850 carved, 152 add boxes) | **12.285 ms** |
| Group sub-voxels into 1 m node cells (25 546 nodes) | **9.791 ms** |
| Emerge bounding range (333 touched blocks, 9 generated, 197 memory, 28 cancelled) | **287.479 ms** |
| Force-load 660 block coordinates | **0.966 ms** |
| Settle wait before writes (avoids #409 unloaded-block trap) | **1 000 ms** |
| Placement (`set_node` 25 546 nodes, 72 973 nodes/s, 40 lights, 76 portal nodes, 10 door entities, 30 blockers) | **362.972 ms** |
| Read-back census (25 546 nodes) | **6.675 ms**, **0 mismatches** |
| **Total `start_build` wall** | **1 717.97 ms** |

## 3. Doors and portals (patterned on backroomtest, own media)

- **Animated doors:** 5 double-leaf doors (2 × 3 m, 1 m leaf cubes with
  generated `maze_door_a/b.png` textures). Closed state uses 6 invisible
  collision-blocker nodes per doorway (2 wide × 3 high) so the 2.21 m
  backroomtest player box cannot pass; opening removes blockers and swings the
  two 1 × 3 × 0.16 m entity leaves around their jambs in 0.4 s; closing
  restores blockers only when the leaves reach closed. Doors auto-open when a
  player is within 2.4 m, auto-close after 4 s beyond 3.6 m, and are
  right-clickable. In both GPU runs `door_0` opened by proximity, the W-walk
  passed through it, and it closed by timeout (`opened_count=1`,
  `closed_count=1`).
- **Portals (19 pads, 76 portal nodes, animated 8-frame generated texture):**
  - `pair` (cyan, 16 pads / 9 pairs): same-level relocation, including
    Cathedral ↔ Hall v2 and 7 gallery ↔ missing-socket vault pairs.
  - `next` (green, 2 pads): Level 0 leaf room ↔ Level 1 gallery entry; teleports
    update the logical level, chat label and log `[maze:level]`.
  - `random` (orange, 1 pad in a Level 0 leaf room): deterministic 16-entry
    seeded destination sequence; first activation went to `pad_cathedral_pair`
    (level 1 → 0).
  - Entering a pad teleports to the destination pad's adjacent exit point and
    disarms until the player steps off it (anti-ping-pong equivalent of
    backroomtest's rift timer). `post_effect_color` and `light_source=10` are
    set on pads.
- **Attribution / media:** source comments in `fixture/mod_luanti_maze/doors.lua`,
  `portals.lua` and `mod.conf` credit backroomtest (MIT code pattern); no
  backroomtest PNG/OGG/model files are copied into the runtime mod or evidence
  (verified by test). `voxel_white.png`/`voxel_palette.png` come from the #410
  own pipeline; `maze_blank.png`, `maze_portal.png`, `maze_door_a.png`,
  `maze_door_b.png` are generated by `scripts/build_maze_world.py`.

## 4. GPU measurements and real client tour

Both runs use the same `config/maze_serve.conf` tour (7 views + debug capture),
same world/seed/plan and 1280×720 window; capped uses `fps_max=60`, uncapped
uses `fps_max=1000`.

| Run (seed 412, 1280×720, 25 546 nodes) | Renderer | FPS | drawtime | jitter | VRAM delta | Client peak RSS |
|---|---|---:|---:|---:|---:|---:|
| GPU capped (`fps_max=60`) | 4.6.0 NVIDIA 595.112.07 / RTX 4070 Ti | **59** | 0.1 ms | 1124.1% | **+265 MiB** | 669 668 KiB |
| GPU uncapped (`fps_max=1000`) | 4.6.0 NVIDIA 595.112.07 / RTX 4070 Ti | **999** | 0.0 ms | 10447.2% | **+242 MiB** | 628 592 KiB |

FPS/drawtime/jitter are OCR-read from the client's own F5 debug overlay
(`captures/fps_overlay_capped_uncapped_crop.jpg`; full 1280×720 crops in
`captures/`). The capped run is pinned at the 60 Hz config cap; the uncapped
run is pinned at the 1000 FPS test cap, so the GPU rate is at least ~1000 FPS
for this scene. VRAM used is sampled before/during/after via `nvidia-smi`
(before 2 600 / 2 579 MiB, during 2 865 / 2 821 MiB, after 2 585 / 2 580 MiB;
~2.6 GiB background is the operator session). Client logs show 0 errors and
0 server errors in both runs; window title/class confirms
`Luanti 5.18.1 [Multiplayer] [4.6.0 NVIDIA 595.112.07]` at 1280×720.

Real client tour (`scripts/capture_maze_gpu.sh`, server markers + xdotool):

| View | What it shows |
|---|---|
| `cathedral_spawn` | #410 0.5 m Cathedral interior at the spawn pose, looking down the slot corridor |
| `door_closed` | Catalogue cell looking at the closed animated `door_0` 5 m ahead |
| `door_open` | Same view closer; `door_0` opened by proximity (leaves swung, blockers removed) |
| `hall_v2` | #410 0.5 m Hall v2 interior at the matched spawn pose |
| `maze_room` | Catalogue cell shell with 0.5 m walls/floor/ceiling and doorway |
| `maze_room_debug` | Same view with F5 debug overlay (FPS/drawtime) |
| `level1_gallery` | Portal annex gallery after the `next` level-transition pad (level 1) |
| `level1_vault` | Missing-socket vault after the paired portal from the gallery (level 1) |

Tour events in both runs (identical; logged to server metrics):
`door_0` open `cause=proximity` at ~14 s and close `cause=timeout` at ~26 s;
real `W`-walk through the doorway **10.997 m** capped / **11.079 m** uncapped
with `max |Δy| = 0.020 m`; `next` `pad_level0_next → pad_level1_entry`
level 0→1; `pair` `pad_gallery_0 → pad_vault_0` level 1→1; `random`
`pad_level0_random → pad_cathedral_pair` level 1→0; 3 portal transitions,
2 level changes, `[maze:tour] done`.

## 5. Operator walk launch command

From the runtime directory inside the Nix dev shell (the script uses the #414
virtual-display helper: runs the #346 guard precheck and aborts on failure,
starts the CPU server on `127.0.0.1:31011`, applies the NVIDIA host overlays
and starts one client at 1280×720 using SDL offscreen + NVIDIA EGL surfaceless
with no window on the operator display, spawns the player in the Cathedral,
and stops the server when the client exits; `MAZE_VD_BACKEND=xvfb` selects the
private Xvfb CPU fallback):

```sh
cd /mnt/sharedOs/backrooms-track-a-runtime/luanti
nix develop -c ./maze_walk.sh
```

In-game: `W/A/S/D` to walk, right-click or walk up to a door to open it, step
on portal pads (cyan = paired exit, green = level 0↔1 transition, orange =
deterministic random destination), and use chat commands `/maze_info` and
`/maze_spawn`. The same runtime has `config/maze_serve.conf` (tour),
`config/maze_measure.conf` (headless measurement) and
`config/maze_operator.conf` (untoured operator walk server) for reproduction.
Per the #414 rule agent scripts never open a window on the operator display.

## 6. Checks run

| Check | Command | Result |
|---|---|---|
| Engine client version | `./src/bin/luanti --version` | `Luanti 5.18.1 (Linux)`, LuaJIT 2.1.1741730670, GCC 14.3 |
| Engine server version | `./src/bin/luantiserver --version` | `Luanti 5.18.1 (Linux)` |
| Engine unit tests | `nix develop -c ./src/bin/luanti --run-unittests` | **352 / 352 tests, 0 / 50 modules failed** (10.1 s) |
| Version checks (the three) | `bash godot_walk/scripts/check_versions.sh` | version table ok, module chain ok, retired literals ok |
| Maze evidence tests | `python3 -m pytest godot_walk/evidence/2026-12-14-luanti-maze-layer/scripts -q` | **9 passed** |
| All Luanti evidence suites | `pytest` on #409/#410/#411/#412/#413 scripts | **42 passed** |
| Virtual-display regression | `pytest godot_walk/scripts/test_virtual_display_guard.py -q` | **3 passed** |
| Repository script suite | `python3 -m pytest godot_walk/scripts -q` | **2,081 passed, 5 skipped, 96 subtests passed** (470.13 s) |
| Lint / format (new scripts) | `ruff check` + `ruff format --check` | clean |
| Lua syntax | `luajit` loadfile of all 7 mod Lua files | ok |
| Plan determinism | two subprocess runs with `PYTHONHASHSEED=1` / `2` | same SHA-256 as fixture |
| Server read-back | measure + capped + uncapped runs | **0 / 25 546 mismatches** every run |
| Client/server log errors | both GPU runs | **0 / 0** |
| Guards | precheck + per-run guard JSONs | all pass, not overridden |

## 7. Reproduction

All runtime commands run in `/mnt/sharedOs/backrooms-track-a-runtime/luanti/`
with the repository scripts under `godot_walk/evidence/2026-12-14-luanti-maze-layer/scripts/`:

```sh
# 1. build deterministic plan, runtime mod/world/textures/configs/maze_walk.sh
python3 godot_walk/evidence/2026-12-14-luanti-maze-layer/scripts/build_maze_world.py

# 2. headless measure (CPU server; writes logs/maze_measure.json)
rm -f worlds/maze/maze_metrics.json
./src/bin/luantiserver --config config/maze_measure.conf --world worlds/maze \
  --gameid backroomtest --logfile logs/maze_measure.log < /dev/null
cp worlds/maze/maze_metrics.json logs/maze_measure.json

# 3. GPU captures through the #414 virtual-display wrapper (guard inside;
#    offscreen SDL + NVIDIA EGL surfaceless, no window on the operator display)
nix develop -c bash /mnt/sharedOs/backrooms-workspace/godot_walk/evidence/2026-12-14-luanti-maze-layer/scripts/capture_maze_gpu.sh gpu_capped gpu
nix develop -c bash /mnt/sharedOs/backrooms-workspace/godot_walk/evidence/2026-12-14-luanti-maze-layer/scripts/capture_maze_gpu.sh gpu_uncapped gpu_uncapped

# 4. merge provenance, captures, manifest, tests
python3 godot_walk/evidence/2026-12-14-luanti-maze-layer/scripts/collect_maze_provenance.py
python3 godot_walk/evidence/2026-12-14-luanti-maze-layer/scripts/build_maze_manifest.py \
  --runtime /mnt/sharedOs/backrooms-track-a-runtime/luanti \
  --evidence godot_walk/evidence/2026-12-14-luanti-maze-layer
python3 -m pytest godot_walk/evidence/2026-12-14-luanti-maze-layer/scripts -q
```

## 8. What this does and does not prove

**Does:** Luanti Lua can build a deterministic multi-room maze on a 0.5 m
sub-voxel lattice from our catalogue metadata JSON and #409 plan; measured
#410 Cathedral/Hall v2 voxels load alongside catalogue cell shells and
portal-only vaults; sockets drive doorways and doors; proximity/right-click
animated doors and 3 portal kinds including level transitions work in the real
GPU client; the scene renders at the 60 Hz capped rate and ≥1000 FPS uncapped
on the RTX 4070 Ti with ~0.25 GiB VRAM; generation takes ~1.7 s and read-back
is exact.

**Does not:** voxelise authored catalogue room meshes — catalogue fit rooms
here are metadata-driven 20 m cell shells built from their footprint/socket
records (only the two #410 measured scenes are voxelised geometry), and the
7 missing-socket vaults are sealed portal exhibits, not walkable-through rooms;
the 3 overflow modules are not placed. Portals/pads are scripted floor pads
with simple generated textures, not art-reviewed portal meshes; door leaves are
textured cubes rather than animated B3D models; no operator walk/approval,
catalog admission, registration/scale calibration or appearance-parity claim is
made. `registration_accepted=false`, `scale_calibrated=false` throughout.

## 9. Files

```
godot_walk/evidence/2026-12-14-luanti-maze-layer/
  REPORT.md
  captures/
    fps_overlay_capped_uncapped_crop.jpg
    maze_capped_{cathedral_spawn,door_closed,door_open,hall_v2,maze_room,maze_room_debug,level1_gallery,level1_vault}_1280x720.jpg
    maze_uncapped_{...same 8 views...}_1280x720.jpg
  fixture/
    maze_plan.json                              # deterministic seed-412 plan (51 514 B)
    mod_luanti_maze/{mod.conf,init.lua,util.lua,voxel.lua,rooms.lua,doors.lua,portals.lua,tour.lua}
    runtime/{maze_walk.sh,config/maze_*.conf}
  provenance/
    build_report.json, guard_precheck.json, guard_gpu_capped.json, guard_gpu_uncapped.json
    maze_metrics.json                           # merged plan/generation/GPU/tour metrics
    manifest.json                               # sha256 ledger (evidence + runtime)
  scripts/
    generate_maze_plan.py, build_maze_world.py, capture_maze_gpu.sh,
    collect_maze_provenance.py, build_maze_manifest.py, guard_precheck.py,
    test_luanti_maze.py
```

Runtime-only (not committed): engine `src/`, `games/backroomtest/`, `mods/maze/`,
`worlds/maze/` (map.sqlite, metrics, worldmods), `config/`, `logs/`, full-size
raw PNGs in `screenshots/maze_gpu*/`, `maze_walk.sh`, host lib overlays.

## Operator walk (added at review, 2026-12-15)

Agents run the maze offscreen through the #414 helper. To walk it yourself in a
real window, run on your own desktop (this uses your `DISPLAY` and the #346 guard;
agents must never do this):

```
cd /mnt/sharedOs/backrooms-track-a-runtime/luanti
OPERATOR_WINDOW=1 nix develop -c ./maze_walk.sh
```
