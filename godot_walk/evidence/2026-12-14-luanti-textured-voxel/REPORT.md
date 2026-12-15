# #413 — Textured 0.5 m voxel Cathedral and Hall v2 on the GPU client

Date: 2026-12-15. Attempt 1/20. **Non-commercial research only.**

Status: **delivered experimentally and run on the GPU client through the #414
virtual-display wrapper (SDL offscreen + NVIDIA EGL surfaceless, no window on
the operator display).** The #410 0.5 m voxel geometry is unchanged; every 1 m
node now carries two 16×16 RGB texture tiles sampled from the repository's own
fused atlas sheets (the same sheets that texture the Godot loft), packed into
one PNG per scene and addressed with Luanti's `[sheet:WxH:X,Y` texture modifier.
Nothing is admitted to the catalog; no frozen file, catalog entry, library
room, `scripts/player.gd`, `project.godot`, `room_catalog/MATERIAL_LANGUAGE.md`
or `CLAUDE.md` was changed. All binaries, worlds, full logs and raw PNGs stay
in `/mnt/sharedOs/backrooms-track-a-runtime/luanti/`; only small metrics,
manifests, hashes, scripts, configs and 1280×720 JPEG captures/comparison crops
are under this evidence directory. No git add/commit was performed; the working
tree is ready for review.

## Verdict

- **Texture sample method.** `scripts/textured_voxelizer.py` builds the same
  deterministic oriented surface cloud as the #410 voxeliser (150 points/m²,
  seed 410; 20,024 points for Cathedral, 122,870 for Hall v2) and carries each
  sample's mesh UV and surface id. For every 1 m node cell it queries two
  16×16 grids:
  - a **horizontal tile** over the node's x/z footprint (used on +Y / −Y
    faces, i.e. floors and ceilings);
  - a **vertical tile** on a plane aligned with the node's dominant horizontal
    normal (used on +X / −X / +Z / −Z wall faces; rows run top-down in y).
  Each grid texel's nearest oriented surface sample gives the exact fused-sheet
  UV, and the sheet pixel is copied at that UV (nearest lookup, no upsampling
  beyond the sheet). Tiles are deduplicated and packed row-major into
  `textures/fused_atlas.png`. The Lua mod registers one node definition per
  unique `(occupancy pattern, horizontal tile, vertical tile)` tuple and
  assigns its six faces with `tiles = {h, h, v, v, v, v}` where each entry is
  `fused_atlas.png^[sheet:<cols>x<rows>:<x>,<y>`. No `param2` palette is used;
  colour comes directly from the sampled RGB texels. Geometry parity with #410
  is verified: same 260 / 1,388 node cells and same 55 / 64 nodebox patterns
  (`geometry_matches_410 = true`); server read-back is **0 / 260** and
  **0 / 1,388** node mismatches.
- **Node definitions and media size (small).**

  | Scene | Nodes | Node defs | Patterns | Unique tiles | Atlas size (px) | Atlas PNG | scene.json | Total media (atlas+json+white) | Mod on disk |
  |---|---:|---:|---:|---:|---|---:|---:|---:|---:|
  | Cathedral 0.5 m | 260 | 260 | 55 | 520 | 368×368 (23×23 tiles) | 81,535 B | 19,970 B | **101,794 B** | 122,069 B |
  | Hall v2 0.5 m | 1,388 | 1,388 | 64 | 2,344 | 784×768 (49×48 tiles) | 280,077 B | 74,607 B | **354,973 B** | 375,246 B |

  Atlas SHA-256: Cathedral `3ab5a2e6a8a2b87f23312e6be28827229e4bb7c2a393a765b34ce92351dbbae1`,
  Hall `2c0ab8614f98bb42d0a5af3bd098d36f3b6ff6623fefb8362393db4095405db1`.
  `scene.json` SHA-256: Cathedral `ee8a9503cbde8baee33ad070368366ed08c732d7298b28505ddbacb7651bd1d7`,
  Hall `21d19398dd5261f68c0b4d70cb1c9cf36e511cda01c3e4b1027d57ef644ab535`.
  All source sheets are our own fused source-frame atlases already used by the
  #398/#410 measured scenes (no third-party/CC-BY media): Cathedral floor
  `d96c883d…`, wall `342d4eb0…`; Hall floor `fd2bef74…`, wall `4596fb7c…`,
  ceiling `587fd716…`. No image media is committed in `fixture/`.
- **Bake and server build are fast.** Python voxelise + tile bake: Cathedral
  **2.09 s** (voxelise 1.31 s + bake 0.78 s), Hall **1.87 s** (1.41 s + 0.46 s).
  Luanti server: register **4.0 ms** (260 defs) / **15.4 ms** (1,388 defs);
  emerge 4 blocks 73 ms / 12 blocks 117 ms; build 260 nodes in 1.5 ms / 1,388
  nodes in 11.8 ms; read-back 0 mismatches; total wall 1.44 s / 1.53 s
  including the deliberate 1.0 s settle wait.
- **GPU client: NVIDIA on the #414 virtual display, 60 FPS cap, ~0.17 GiB
  VRAM.** Renderer `4.6.0 NVIDIA 595.112.07`,
  `NVIDIA GeForce RTX 4070 Ti/PCIe/SSE2`, 1280×720, backend
  `offscreen-egl` (no X display, no window on `:1`), client maps
  `libEGL_nvidia.so.595.112.07` / `libGLX_nvidia.so.595.112.07`.
  - **FPS: 59 FPS** in the client F5 debug overlay (`drawtime 0.0 ms`, jitter
    1413.5% Cathedral / 1240.5% Hall; OCR of
    `captures/fps_overlay_gpu_*_crop.jpg`), and profiler median **60 FPS**
    (Cathedral: last-10 median 60, frame-time median 0.433 ms, mean 56.21,
    min 22, 29 samples; Hall: last-10 median 58.5, frame-time median 0.705 ms,
    mean 55.2, min 1, 30 samples) at the `fps_max = 60` config cap. This
    matches the #411 capped baseline (59 FPS); no uncapped run was made
    (guard below).
  - **VRAM:** Cathedral clean delta **+162 MiB** (before 3,939 → during 4,101
    MiB), Hall v2 clean delta **+172 MiB** (before 4,766 → during 4,938 →
    after 4,766 MiB), ~30 MiB below #411's +202/+189 MiB. (The Cathedral
    "after" sample of 4,767 MiB includes an external/ambient process that
    arrived after the during sample; the client had already exited.) Client
    peak RSS: 351,596 KiB Cathedral / 377,984 KiB Hall.
  - **Guard:** the #414 helper's #346 precheck passed at run start
    (`provenance/guard_textured_gpu.json`: free VRAM **9.308 GiB ≥ 8 GiB**,
    host RAM incl. reclaimable ARC **36.871 GiB ≥ 32 GiB**, our GPU processes
    **0** before, one `luanti` graphics process during; operator `solidcraft`
    pids recorded and untouched). Later ambient external python work on the
    shared GPU brought free VRAM to 7.34 GiB; subsequent guard checks failed
    and **no further GPU run was started; the guard was never overridden**.
- **Walkable.** Offscreen F1/F2/F5/F12/W key injection (the same-process
  `SDL_PollEvent` shim `fixture/sdl_keyinject.c`) drove a real W walk in both
  scenes: Cathedral moved **8.132 m** (start (127.861, 96.520, 130.644) → end
  (129.386, 96.500, 138.632), max |Δy| 0.02 m), Hall v2 moved **8.116 m**
  (start (129.723, 96.520, 130.072) → end (132.725, 96.500, 137.612), max
  |Δy| 0.02 m); both stayed on the floor; **0 client / 0 server errors**.
- **Comparison — does colour on coarse nodes read better than the fused loft?**
  No for fidelity/appearance; yes versus the untextured baseline.
  - Compared with the #410 **CPU-lit uncoloured baseline** (`6×6×6` palette,
    flat colours, `captures/compare_*_baseline_textured_godot.jpg` left panel),
    the textured 0.5 m nodes are a clear improvement: wall strata, dark seams
    and floor variation reappear and the Cathedral corridor / Hall walls read
    as textured rock/concrete rather than flat coloured blocks, at only
    +0.1–0.35 MB of media and the same ~60 FPS cap.
  - Compared with the **Godot fused loft** (right panel; matched poses,
    1152×648 #397/#398 captures), the fused loft still reads closer to the
    measured place: continuous wall/floor geometry, fine 130+ px/m detail, no
    staircase silhouette, and no stretched texels. The 16×16-per-1 m-node
    projection produces visible anisotropic streaks on some floor/wall faces
    (e.g. Hall floor planking, Cathedral wall bands) and repeated 0.5 m
    nodebox texture steps. It is a cheap, much better-than-flat voxel look,
    not appearance parity with the fused loft (`registration_accepted=false`,
    `scale_calibrated=false`, `operator_approved=false`).

## 1. Guard, display and capture environment

The run was executed through the committed wrapper
`godot_walk/scripts/virtual_display.sh` with backend `offscreen-egl`:

```sh
cd /mnt/sharedOs/backrooms-track-a-runtime/luanti
nix develop -c bash <evidence>/scripts/capture_textured_gpu.sh gpu gpu
```

The helper ran the #346 guard before starting, discarded the caller's DISPLAY,
set `SDL_VIDEODRIVER=offscreen`, `EGL_PLATFORM=surfaceless` and the NVIDIA EGL
vendor file, and recorded exit 0 with `display: null` in
`provenance/virtual_display_textured_gpu.json`. It never connected to the
operator display and no `Xvfb` was needed for the GPU path. Because SDL
offscreen has no X window, keys were injected in-process by
`fixture/sdl_keyinject.c` (LD_PRELOAD of `SDL_PollEvent`; watches a runtime
control file for `tap F12`, `tap F5`, `down W`, `up W`, etc.).

| Check | Floor | Run start | Result |
|---|---|---:|---|
| Free VRAM (RTX 4070 Ti, 12,282 MiB) | ≥ 8 GiB | **9.308 GiB** | pass |
| Host RAM available incl. reclaimable ARC | ≥ 32 GiB | **36.871 GiB** | pass |
| GPU processes of ours | ≤ 1 | **0** precheck, 1 `luanti` G process during | pass |
| Operator processes touched | none | 2 `solidcraft` (+ ambient external python) recorded | pass, untouched |

After the run, ambient external python work on the shared GPU reduced free
VRAM to **7.34 GiB**, so subsequent guard checks failed; the capture was not
re-run and the guard was not bypassed. Only the capped (`fps_max = 60`) GPU
mode is therefore reported; `capture_textured_gpu.sh` supports
`gpu_uncapped` and `llvmpipe` for a later window when the guard passes.

## 2. Geometry, node definitions and server build

The #410 0.5 m geometry is reused exactly: `textured_voxelizer.bake_textured_scene`
first calls `mesh_voxelizer.voxelise` with the same seed and inputs, then adds
the tile indices. The measured scene JSONs are the same 260 / 1,388 cells and
55 / 64 patterns; `geometry_matches_410` is true in
`provenance/textured_python_metrics.json`.

| Metric | Cathedral 0.5 m | Hall v2 0.5 m |
|---|---:|---:|
| Voxelise + texture bake (ms) | 2,092.7 | 1,872.6 |
| Server register (ms) | 3.96 | 15.39 |
| Emerge (blocks / ms) | 4 / 73.1 | 12 / 117.4 |
| Build nodes (nodes / ms) | 260 / 1.46 | 1,388 / 11.81 |
| Read-back mismatches | **0** | **0** |
| Total wall incl. 1 s settle (ms) | 1,442.7 | 1,532.3 |

The tile mean RGB range is `[52,28,21]–[169,76,52]` (Cathedral) and
`[42,43,40]–[179,179,179]` (Hall); 514 / 520 and 1,962 / 2,344 tiles have
per-tile RGB standard deviation > 4 (spatial detail is present). Mean absolute
difference from the #410 flat palette means is 14.7 / 12.1 RGB units.

## 3. GPU measurements and real client walk

Both scenes ran in one offscreen session sequentially (`gpu` tag, 1280×720,
`fps_max=60`, `profiler_print_interval=1`, view range 80, FOV 75,
`display_gamma=1.6`).

| Scene | Renderer | FPS overlay / profiler median | drawtime / frame ms | VRAM delta during | Peak RSS |
|---|---|---|---:|---:|---:|
| Cathedral 0.5 m | 4.6.0 NVIDIA 595.112.07 / RTX 4070 Ti | **59** / **60** (29 samples, last-10 median 60; min 22) | 0.0 ms / 0.433 ms | **+162 MiB** (3,939→4,101; after 4,767 incl. ambient) | 351,596 KiB |
| Hall v2 0.5 m | 4.6.0 NVIDIA 595.112.07 / RTX 4070 Ti | **59** / **60** (30 samples, last-10 median 58.5; min 1 startup) | 0.0 ms / 0.705 ms | **+172 MiB** (4,766→4,938→4,766) | 377,984 KiB |

Tour views captured per scene (each 1280×720, JPEG copies under `captures/`):

- Cathedral: `spawn_up_corridor`, `spawn_up_corridor_debug_fps`,
  `west_wall_strata`, `bend_mid`, `bend_exit`, `walk_end`.
- Hall v2: `spawn_up_hall`, `spawn_up_hall_debug_fps`,
  `walk_01_forward`, `east_wall_detail`, `hall_exit`, `walk_end`.

The client/server logs contain **0 errors** in both scenes.

## 4. Comparison with baseline and Godot fused loft

`captures/compare_<scene>_<pose>_gpu_baseline_textured_godot.jpg` are 3-panel
strips (426×240 per panel) at matched poses:
`baseline_410_untextured | textured_413_gpu | godot_fused_loft`.
Baseline inputs are the #410 1280×720 CPU-llvmpipe captures; Godot fused loft
inputs are the existing #397/#398 matched-pose runtime captures (Cathedral
`fusion-followup/.../cathedral_matched`, Hall `planar-fusion/.../hall_matched`,
1152×648). All source paths and SHA-256s are in
`provenance/textured_metrics.json` and `provenance/manifest.json`.

## 5. Operator walk launch command

```sh
cd /mnt/sharedOs/backrooms-track-a-runtime/luanti
nix develop -c ./textured_walk.sh cathedral_05m   # or hall_v2_05m
```

This launcher uses the #414 virtual-display helper (offscreen NVIDIA EGL by
default; `MAZE_VD_BACKEND=xvfb` selects the private Xvfb CPU fallback), starts
the CPU world server on 127.0.0.1:31013 with `textured.tour = false`, spawns
the player at the scene's first matched view, and stops the server when the
client exits. Per the operator display rule it opens no window on the operator
screen. The same runtime has `config/textured_measure.conf` (headless
measurement) and `config/textured_serve.conf` (tour) for reproduction.

## 6. Checks run

| Check | Command | Result |
|---|---|---|
| Engine client/server version | `./src/bin/luanti --version`, `./src/bin/luantiserver --version` | `Luanti 5.18.1 (Linux)`, LuaJIT 2.1.1741730670, GCC 14.3 |
| Engine unit tests | `nix develop -c ./src/bin/luanti --run-unittests` | **352 / 352 tests, 0 / 50 modules failed** (9.5 s) |
| Version checks (the three) | `bash godot_walk/scripts/check_versions.sh` | version table ok, module chain ok, retired literals ok |
| Textured evidence tests | `python3 -m pytest godot_walk/evidence/2026-12-14-luanti-textured-voxel/scripts -q` | **6 passed** |
| All Luanti evidence suites | `pytest` on #409/#410/#411/#412/#413 scripts | **42 passed** |
| Virtual display regression | `pytest godot_walk/scripts/test_virtual_display_guard.py -q` | **3 passed** |
| Repository script suite | `python3 -m pytest godot_walk/scripts -q` | **2,081 passed, 5 skipped, 96 subtests passed** (470.13 s) |
| Lint / format | `ruff check` + `ruff format --check` on #413 scripts | clean |
| Lua syntax | `luajit` loadfile of the 2 textured mod `init.lua` files | ok |
| Server read-back | measure + GPU serve runs | **0 mismatches** (260 / 1,388) |
| GPU guard / virtual display | `provenance/guard_textured_gpu.json`, `virtual_display_textured_gpu.json` | guard ok at start, backend `offscreen-egl`, display null, exit 0 |
| Client/server errors | GPU run logs | **0 / 0** |
| Frozen files / catalog | git diff + process table | none changed; operator processes untouched |

## 7. Reproduction

All runtime commands run in `/mnt/sharedOs/backrooms-track-a-runtime/luanti/`
with the repository scripts under
`godot_walk/evidence/2026-12-14-luanti-textured-voxel/scripts/`:

```sh
# 1. build textured scenes, runtime mods/worlds/configs and launcher
python3 godot_walk/evidence/2026-12-14-luanti-textured-voxel/scripts/run_textured_pipeline.py

# 2. headless server measurement (CPU; writes logs/measure_textured_<scene>.json)
nix develop -c bash godot_walk/evidence/2026-12-14-luanti-textured-voxel/scripts/measure_textured_scenes.sh

# 3. GPU capture through the #414 virtual-display wrapper (guard inside)
nix develop -c bash godot_walk/evidence/2026-12-14-luanti-textured-voxel/scripts/capture_textured_gpu.sh gpu gpu

# 4. merge metrics, comparisons, hashes, manifest
python3 godot_walk/evidence/2026-12-14-luanti-textured-voxel/scripts/collect_provenance.py
python3 -m pytest godot_walk/evidence/2026-12-14-luanti-textured-voxel/scripts -q
```

`gpu_uncapped` and `llvmpipe` modes are supported by the capture script but
were not run because the #346 guard failed after the capped run.

## 8. What this does and does not prove

**Does:** the 0.5 m #410 voxel Cathedral and Hall v2 can carry per-node
fused-atlas RGB texture tiles (two 16×16 tiles per 1 m cell) with modest media
(102 KB / 355 KB total) and 260 / 1,388 node definitions; the textured worlds
load and render on the NVIDIA GPU client through the #414 offscreen virtual
display at the 60 FPS cap with ~0.17 GiB VRAM and are walkable with the real
0.6×2.21×0.6 m player box; texture colour restores much of the rock/strata
read compared with the flat-palette #410 baseline.

**Does not:** claim appearance parity with or superiority over the Godot fused
loft (the loft remains higher fidelity); use per-texel unique UV sampling
(the projected tiles show anisotropic streaks on some faces); implement
animated/texture-modifier shaders, per-surface material shaders, registration
or scale calibration, or operator approval. Only the capped `gpu` run was
captured; the uncapped mode awaits a #346 guard pass.

## 9. Files

```
godot_walk/evidence/2026-12-14-luanti-textured-voxel/
  REPORT.md
  captures/
    textured_gpu_<scene>_<view>_1280x720.jpg       (12 small JPEGs)
    fps_overlay_gpu_<scene>_crop.jpg               (2 small overlay crops)
    compare_<scene>_<pose>_gpu_baseline_textured_godot.jpg (4 strips)
  fixture/
    mod_luanti_textured/{init.lua,mod.conf}
    runtime/textured_walk.sh
    sdl_keyinject.c
  provenance/
    textured_python_metrics.json
    textured_metrics.json
    guard_textured_gpu.json
    virtual_display_textured_gpu.json
    manifest.json
  scripts/
    textured_voxelizer.py, run_textured_pipeline.py,
    measure_textured_scenes.sh, capture_textured_gpu.sh,
    collect_provenance.py, test_luanti_textured.py
```

Runtime-only (not committed): engine `src/`, `games/backroomtest/`,
`mods/textured_*`, `worlds/voxel_textured_*`, `config/textured_*.conf`,
`textured_walk.sh`, `logs/`, raw PNGs in `screenshots/textured_gpu/`, host lib
overlays.

## Operator walk (added at review, 2026-12-15)

Agents run offscreen through the #414 helper. To walk the textured rooms in a real
window, run on your own desktop (agents must never do this; it uses your `DISPLAY`):

```
cd /mnt/sharedOs/backrooms-track-a-runtime/luanti
OPERATOR_WINDOW=1 nix develop -c ./textured_walk.sh   # see the script header for the scene argument
```
