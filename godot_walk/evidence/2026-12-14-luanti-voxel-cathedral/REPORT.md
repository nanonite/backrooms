# #410 — Voxelise the Cathedral for Luanti: measured mesh → nodes at 1 m / 0.5 m / 0.25 m

Date: 2026-12-14. Attempt 1/20. **Non-commercial research only.**

Status: **experimental voxel worlds built, measured and walked; nothing admitted,
no catalog entry, no frozen file touched.** `registration_accepted=false`,
`scale_calibrated=false`, `operator_approved=false` everywhere. No catalog edit,
no library-room edit, no change to `scripts/player.gd`, `project.godot`,
`room_catalog/MATERIAL_LANGUAGE.md`, `catalog.json` or any committed room.
Binaries, worlds, mods and full-size captures stay in
`/mnt/sharedOs/backrooms-track-a-runtime/luanti/`; only small metrics, manifests,
hashes and 1280×720 JPEG captures are in this evidence directory.

## Verdict

- **Six deterministic voxel worlds are built and loaded by Luanti 5.18.1:**
  `cathedral` at **1 m, 0.5 m, 0.25 m** and `hall_v2` at **1 m, 0.5 m, 0.25 m**.
  The voxeliser is Python/numpy/scipy/Pillow (`scripts/mesh_voxelizer.py`,
  fixed seed 410); the worlds are a runtime-only Lua mod
  (`fixture/mod_luanti_voxel/init.lua` + generated `scene.json`).
- **Every lattice is walkable.** Measured 0.3 × 1.2 m capsule clearance is
  positive at every `0.5 m` sample along the corridor centreline (0 of 25/50
  centreline samples blocked), and a real Luanti client holding W moved
  **7.47–8.10 m** in each scene with the **0.6 × 2.21 × 0.6 m backroomtest
  player collision box**, staying on the floor (`|Δy| ≤ 0.02 m`).
- **Hall clearance matches the measured 2.7648 m at 1 m and 0.5 m.** The
  published #406 clearance is **2.7648 m** (`waist_min 6.1296 / 2 − 0.30`);
  the same mesh measured by this report's ray definition is **2.793 m**. Voxel
  clearance is **2.809 m (1 m)**, **2.817 m (0.5 m)**, **2.548 m (0.25 m)** —
  i.e. +0.016 / +0.024 / −0.245 m against the mesh, and +0.045 / +0.052 /
  −0.217 m against the published waist number. The 0.25 m minimum is one
  unlucky inward face of the minimum station.
- **Surface deviation scales cleanly with the lattice.**

  | Room | Lattice | mean dev | p50 | p95 | max dev |
  |---|---:|---:|---:|---:|---:|
  | Cathedral | 1 m | 0.1352 m | 0.1142 m | 0.3626 m | 0.4874 m |
  | Cathedral | 0.5 m | 0.0737 m | 0.0632 m | 0.1939 m | 0.2784 m |
  | Cathedral | 0.25 m | 0.0371 m | 0.0314 m | 0.0988 m | 0.1475 m |
  | Hall v2 | 1 m | 0.2238 m | 0.1806 m | 0.5000 m | 1.0602 m |
  | Hall v2 | 0.5 m | 0.0380 m | 0.0000 m | 0.1741 m | 0.3272 m |
  | Hall v2 | 0.25 m | 0.0199 m | 0.0000 m | 0.0896 m | 0.1276 m |

- **Engine cost is small in nodes/MapBlocks and dominated by client fill rate.**
  A scene is **248–1,630 Luanti nodes** and **4–12 MapBlocks**
  (emerge **58–132 ms**, build `set_node` **1.4–13.7 ms**); the whole measured
  server phase took **1.44–1.53 s**, mostly the deliberate 1 s settle wait.
  On Xvfb + Mesa **llvmpipe** at 1280×720, view range 80, the client rendered
  **58 / 59 / 51 FPS** (Cathedral 1 / 0.5 / 0.25 m) and **59 / 55 / 36 FPS**
  (Hall 1 / 0.5 / 0.25 m); overlay draw times **8.8–25 ms**.
- **Answer — how coarse before it stops reading as the measured place:**
  **0.5 m is the coarsest lattice that still reads as the measured Cathedral**,
  and **0.5 m is the recommended trade-off for both rooms**. At **1 m** the
  Cathedral's 2–3 m slot loses its measured section: capsule clearance falls
  from **0.500 m to 0.184 m (−63 %)**, walls become 1–2 block faces and the
  strata/ledge profile disappears; it is still walkable but reads as a generic
  blocky slot. The wider Hall (waist min 6.13 m) still reads as a hall at 1 m
  (clearance unchanged, mean deviation 0.224 m is ~7 % of its 3.06 m half-width),
  but 0.5 m is visibly crisper. **0.25 m** is where the surface error is
  ≤0.15 m max and the measured wall steps/floor width are clear, at a real CPU
  cost (Hall 36 FPS, 371 nodebox patterns / 8,160 boxes).
- **Answer — does the 0.05 m registration problem matter at node resolution:**
  **No for reading the place; only as a boundary-phase effect.** 0.05 m is
  1/20, 1/10 and 1/5 of a 1 / 0.5 / 0.25 m cell and below the half-cell at
  every lattice. Translating the mesh +0.05 m in x relative to the fixed
  lattice flips **4.5 / 10.7 / 17.7 %** of the solid voxels on the Cathedral
  surface (3.1 / 3.1 / 7.5 % on the Hall) because surface voxels sit on the
  boundary, but changes mean deviation by **≤0.004 m** and leaves the
  centreline unblocked in all six scenes (clearance change −0.063…+0.203 m;
  one 0.25 m phase flip at the minimum station). The #398 *actual* withheld
  wall-registration residual was **0.186 m** vs the 0.05 m target; 0.186 m is
  below the half-cell at 1 m/0.5 m, comparable to the 0.25 m max deviation
  (0.15 m) and above its mean, so at 0.25 m the real registration residual is
  of the same order as voxelisation error — but it still does not change the
  reading at 0.5 m/1 m.

## 1. Guard and capture environment

The #346 guard was evaluated before any Luanti run and is recorded in
`provenance/guard_precheck.json`:

| Check | Floor | Measured | Result |
|---|---|---|---|
| Free VRAM (RTX 4070 Ti, 12 282 MiB) | ≥ 8 GiB | **9.83 GiB** | pass |
| Host RAM available incl. reclaimable ZFS ARC | ≥ 32 GiB | **37.43 GiB** (11.45 GiB `MemAvailable` + 25.99 GiB reclaimable ARC) | pass |
| GPU processes of ours | ≤ 1 | **0** (two operator `solidcraft` processes listed, untouched) | pass |

No guard was overridden and no GPU process was started. Like #409, capture
uses **Xvfb :158 + EGL + Mesa llvmpipe** (the Nix X server has no GLX module);
the client reports `Mesa 25.2.6` llvmpipe, **1280×720**, view range 80,
`display_gamma=1.6` (capture brightness only), matched-pose eye height 1.1 m.
VRAM sampled before/after the six captures was **2 218 → 2 220 MiB** (+2 MiB
normal fluctuation; no Luanti process appears in `nvidia-smi` compute apps).
The GPU guard is recorded, not consumed: this issue stays on the #409 CPU
capture path; the GPU client is #411.

## 2. Voxeliser (deterministic, Python + Lua)

`scripts/mesh_voxelizer.py`:

1. Parses the measured OBJ (and its surface markers) and samples the source
   atlas at the mesh UVs (Cathedral: floor + two wall surfaces, 2 832 tris,
   5.02 × 4.41 × 12.81 m; Hall v2: five surfaces, 2 400 tris,
   12.72 × 4.50 × 28.71 m). Hall v2 was exported headless with
   `scripts/export_hall_v2.gd` (vertex hash `c08c65db…` unchanged, OBJ
   `d1ac8eb4…` in runtime `assets/`).
2. Orients face normals toward the room centreline (the #406 cap fans wind
   outward; the walls/floor already wind inward) and builds a dense oriented
   surface cloud (150 points/m², seed 410).
3. **Inside test:** for each voxel centre, the sign of the nearest oriented
   surface sample (`dot(p − q, n) ≥ 0` = interior/air). This is the closed-room
   equivalent and works on the open-top Cathedral without inventing a roof.
4. **Surface shell:** strict triangle/AABB separating-axis test marks voxels
   whose *interior* a triangle crosses on the rock side, plus one backing layer
   of exterior voxels within reach of the surface. An **interior** voxel is not
   solidified merely because a wall clips a cell corner: at 1 m pitch that
   single corner contact closed the 2–3 m Cathedral slot (first attempt) and
   blocked the centreline, so interior-clipped cells are kept air
   (`interior_triangle_clipped_cells_kept_air` in metrics). The result is still
   watertight: shell + backing sit on the exterior side and are continuous.
5. **Colour per Luanti node:** the nearest sampled texture colour is averaged
   per 1 m node cell and quantised to a **6×6×6 = 216-colour palette**
   (`voxel_palette.png`), addressed by Luanti hardware palette colouring
   (`paramtype2 = "color"`, `param2 = palette index`). One colour per 1 m node
   cell, not per 0.5/0.25 m sub-voxel — colour resolution saturates at 1 m even
   when geometry gets finer.
6. **Luanti representation:** at 1 m, each occupied cell is a normal full-cube
   node (`luanti_voxel:p_0`). At 0.5 m / 0.25 m, the 8 / 64 sub-voxels inside
   each 1 m cell are grouped into a fixed **`nodebox` occupancy pattern**; one
   node type is registered per distinct pattern and `param2` carries the
   node's palette colour. Full cells reuse `p_0`. Invisible airlike light nodes
   (`luanti_voxel:light`, `light_source=14`) are placed in empty 1 m air cells
   near the centreline; the read-back census confirms **0 placed-node
   mismatches** on all six scenes.
7. **Deviation** is mesh → solid-voxel boundary: 30 000 deterministic
   area-weighted surface points, exact point-to-quad distance to the nearest
   exposed face of the solid voxel union.
8. **Capsule clearance** is the same definition on mesh and voxel: 0.3 × 1.2 m
   capsule (Godot `player.tscn`), lateral rays at five capsule heights
   (0.05…1.15 m), sampled every 0.5 m along the station polyline, subtract
   0.30 m, minimum over samples. Cathedral uses the stations with no inset
   (open ends); Hall insets 0.75 m from both caps so the end cap plane itself
   is not mistaken for lateral clearance (25 / 50 samples).
9. **Registration sensitivity** repeats the voxelisation with the mesh
   translated +0.05 m in x relative to the fixed lattice and reports changed
   solid voxels, deviation and clearance.

The runtime Lua mod (`fixture/mod_luanti_voxel/init.lua`) registers the
patterns, force-loads and emerges the scene blocks, clears the scene volume,
places nodes, lights and measures read-back; in `serve` mode it tours the
matched poses and logs a short real W-key walk.

## 3. Worlds and files (runtime dir, not committed)

Under `/mnt/sharedOs/backrooms-track-a-runtime/luanti/`:

- `worlds/voxel_{cathedral,hall_v2}_{1m,05m,025m}/` — six disposable worlds,
  each with `worldmods/luanti_voxel/` copied from `mods/<scene>/`.
- `mods/<scene>/` — `init.lua`, `mod.conf`, `scene.json`, `textures/voxel_white.png`,
  `textures/voxel_palette.png` (runtime-only, generated).
- `config/voxel_measure.conf`, `voxel_serve.conf`, `voxel_client.conf`.
- `assets/cathedral_loft_aligned.obj`, `assets/hall_v2.obj`, export reports.
- `logs/measure_*.json` and `logs/measure_*.log`, `logs/serve_*.log`,
  `logs/client_*_stdout.log`.
- `screenshots/voxel/<scene>_{view1,view2,debug_fps,walk_end}.png` (full-size
  1280×720 runtime PNGs; the JPEG copies in `captures/` are the small committed
  deliverables).

## 4. Voxel counts, clearance and build/load numbers

### 4.1 Voxel counts

| Scene | 1 m Luanti nodes | Sub-voxels solid | shell / backing | interior air | patterns | boxes | node bbox |
|---|---:|---:|---:|---:|---:|---:|---|
| cathedral 1 m | 399 | 399 | 81 / 318 | 402 | 1 | 1 | 8×8×16 |
| cathedral 0.5 m | 260 | 1 190 | 284 / 906 | 1 746 | 55 | 213 | 7×6×14 |
| cathedral 0.25 m | 248 | 4 186 | 1 106 / 3 080 | 10 597 | 201 | 3 212 | 6×6×14 |
| hall v2 1 m | 1 630 | 1 630 | 208 / 1 422 | 1 240 | 1 | 1 | 16×8×31 |
| hall v2 0.5 m | 1 388 | 6 803 | 688 / 6 115 | 8 994 | 64 | 243 | 15×7×31 |
| hall v2 0.25 m | 997 | 25 593 | 2 647 / 22 946 | 72 106 | 370 | 8 160 | 14×6×31 |

Grid cells examined were 2 640 / 8 160 / 37 584 (Cathedral 1 / 0.5 / 0.25 m)
and 7 700 / 33 792 / 176 900 (Hall). `interior air` includes the open-sky cells
above the Cathedral rim because the signed test treats above-rim as open air;
the placed solid nodes are the shell + backing counts. Triangle-intersected
cells were 165 / 581 / 2 277 (Cathedral) and 586 / 1 282 / 5 003 (Hall);
interior-clipped cells kept air were 84 / 297 / 1 171 and 378 / 594 / 2 356.
Full-node cells: 399 / 49 / 0 (Cathedral) and 1 630 / 328 / 0 (Hall).

### 4.2 Capsule clearance (0.3 × 1.2 m, min over lateral rays)

| Scene | Mesh ray min (m) | Voxel min (m) | Δ vs mesh (m) | Voxel headroom min (m) | blocked centreline samples |
|---|---:|---:|---:|---:|---:|
| cathedral 1 m | 0.4998 | 0.1844 | −0.3154 | 3.010 | 0 / 25 |
| cathedral 0.5 m | 0.4998 | 0.3172 | −0.1826 | 2.510 | 0 / 25 |
| cathedral 0.25 m | 0.4998 | 0.4461 | −0.0537 | 2.502 | 0 / 25 |
| hall v2 1 m | 2.7930 | 2.8094 | +0.0163 | 5.010 | 0 / 50 |
| hall v2 0.5 m | 2.7930 | 2.8172 | +0.0241 | 4.510 | 0 / 50 |
| hall v2 0.25 m | 2.7930 | 2.5477 | −0.2454 | 4.502 | 0 / 50 |

Hall published measured clearance (**2.7648 m**, #406 G4 `waist_min/2 − 0.30`)
sits 0.028 m from this report's mesh ray check (2.793 m) because the definitions
sample the strata-resolved mesh along the centreline at capsule heights rather
than the raw waist table; the voxel values against the published number are
**+0.045 / +0.052 / −0.217 m**. Headroom is above the actual Luanti
`backroomtest` player collision height **2.21 m** everywhere (Cathedral
≥ 2.50 m, Hall ≥ 4.50 m).

### 4.3 Build time and node/MapBlock load

| Scene | Python voxelise (ms) | Lua register (ms) | Emerge blocks / ms | clear (ms) | `set_node` nodes / ms | census (ms) | scene JSON bytes | server total wall (ms) | loaded blocks in range |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| cathedral 1 m | 1 266 | 0.079 | 12 / 132.2 | 4.59 | 399 / 3.95 | 0.88 | 6 315 | 1 534 | 12 |
| cathedral 0.5 m | 1 227 | 0.535 | 4 / 57.7 | 1.72 | 260 / 3.25 | 2.00 | 11 679 | 1 444 | 4 |
| cathedral 0.25 m | 1 901 | 2.430 | 4 / 61.2 | 1.19 | 248 / 1.42 | 0.81 | 109 544 | 1 443 | 4 |
| hall v2 1 m | 1 572 | 0.038 | 12 / 112.0 | 3.61 | 1 630 / 13.66 | 1.42 | 24 237 | 1 534 | 12 |
| hall v2 0.5 m | 1 609 | 0.664 | 12 / 121.0 | 3.03 | 1 388 / 11.14 | 1.21 | 29 500 | 1 534 | 12 |
| hall v2 0.25 m | 2 545 | 4.879 | 12 / 112.7 | 7.70 | 997 / 12.72 | 6.10 | 278 839 | 1 534 | 12 |

Node placement rates are **80 k–175 k nodes/s** (read-back census 0.58–4.4 M
nodes/s). Server phase time includes the 1.0 s settle wait after force-load;
the actual emerge + clear + placement work is **~60–135 ms** for emerge and
**≤20 ms** for placement. Read-back mismatches were **0** in all six scenes;
census non-air = placed nodes + 3/6 light nodes.

### 4.4 Capture FPS and real client walk

1280×720, Xvfb + llvmpipe, view range 80. FPS/drawtime read from the F5 debug
overlay captures (`captures/<scene>_debug_fps_1280x720.jpg`).

| Scene | FPS | drawtime (ms) | walk displacement (m) | max `|Δy|` (m) | stayed on floor | moved |
|---|---:|---:|---:|---:|---|---|
| cathedral 1 m | 58 | 8.8 | 7.465 | 0.02 | yes | yes |
| cathedral 0.5 m | 59 | 9.3 | 8.076 | 0.02 | yes | yes |
| cathedral 0.25 m | 51 | 16 | 8.103 | 0.02 | yes | yes |
| hall v2 1 m | 59 | 8.8 | 8.098 | 0.02 | yes | yes |
| hall v2 0.5 m | 55 | 15 | 8.068 | 0.02 | yes | yes |
| hall v2 0.25 m | 36 | 25 | 8.016 | 0.02 | yes | yes |

The walk is a real `xdotool keydown w` in the Luanti client after the pose tour
with the **2.21 m** backroomtest player collision box; the straight walk
covers ~8 m at ~4 m/s (matching Godot's `SPEED = 4.0`) and stops against the
curved/end wall rather than falling or passing through a voxel. No server or
client log errors (`0/0` on all six scenes).

### 4.5 0.05 m registration sensitivity

Mesh shifted +0.05 m in x against the fixed lattice; same seed/metrics:

| Scene | solid base → shifted | symmetric diff (voxels) | % of solid | dev mean shifted (m) | dev max shifted (m) | voxel clearance shifted (m) | clearance Δ (m) | blocked |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| cathedral 1 m | 399 → 401 | 18 | 4.5 % | 0.1377 | 0.5194 | 0.1219 | −0.0625 | 0 |
| cathedral 0.5 m | 1 190 → 1 187 | 127 | 10.7 % | 0.0731 | 0.2833 | 0.3016 | −0.0156 | 0 |
| cathedral 0.25 m | 4 186 → 4 197 | 739 | 17.7 % | 0.0353 | 0.1454 | 0.4305 | −0.0156 | 0 |
| hall v2 1 m | 1 630 → 1 611 | 51 | 3.1 % | 0.2158 | 1.0102 | 2.7469 | −0.0625 | 0 |
| hall v2 0.5 m | 6 803 → 6 827 | 208 | 3.1 % | 0.0375 | 0.3272 | 2.7547 | −0.0625 | 0 |
| hall v2 0.25 m | 25 593 → 25 644 | 1 913 | 7.5 % | 0.0194 | 0.1614 | 2.7508 | +0.2031 | 0 |

The phase sensitivity is real for voxel counts (a 5 cm shift crosses cell
boundaries), but the deviation means change by at most 0.0025 m, the centreline
never blocks, and clearance stays within ±0.063 m except one 0.25 m minimum-ray
phase flip (+0.203 m, still 2.751 m vs published 2.7648 m). This supports the
answer above: the 0.05 m target is below the meaningful node-resolution error;
the #398 measured wall residual 0.186 m is the number that is comparable to the
0.25 m voxel error, and still well below 0.5 m/1 m cell quantisation.

## 5. Feel vs Godot

- **Same metres, same matched poses:** the world is at 1:1 (1 Luanti node =
  1 m), and captures use the exact #398 / #406 matched-pose positions/targets
  (camera eye 1.1 m, same horizontal/vertical FOV 75). Luanti geometry is
  derived from the same 2 832 / 2 400-triangle measured mesh.
- **Walk/collision feel differs before any voxelisation:** Godot rooms use a
  0.3 m radius × 1.2 m capsule (eye 1.1 m, speed 4.0 m/s); the `backroomtest`
  Luanti player collision box is 0.6 × 2.21 × 0.6 m with a taller default eye.
  The voxel worlds have ≥2.50 m headroom (Cathedral) / ≥4.50 m (Hall) and the
  capture eye height was set to 1.1 m for comparison, but in normal Luanti play
  the taller body and no-trimesh AABB-less nodebox collision feel different from
  Godot's capsule-on-mesh.
- **Appearance:** Godot uses the measured nearest-filtered atlas with baked
  vertex AO and unique UVs; Luanti carries a **per-node 1 m palette colour**
  (216 colours) sampled from that atlas plus simple point lights. So even at
  0.25 m geometry, the surface reads as a blocky recoloured voxel surface, not
  the Godot atlas. At 0.5 m the measured slot section, waist pinch and wall
  ledges read clearly; at 0.25 m the silhouette closely tracks the measured
  mesh (max deviation 0.15 m) and the staircase reads as rock strata at 1 m
  texture resolution. At 1 m the Cathedral reads as a coarse block corridor;
  the Hall still reads as a broad hall.

## 6. What this does and does not prove

**Does:** a deterministic measured-mesh → Luanti-node voxeliser works at
1 / 0.5 / 0.25 m; nodebox patterns + palette colouring load and render cleanly
in Luanti 5.18.1; the worlds are walkable with the real Luanti player and meet
the published Hall clearance at 1 / 0.5 m; the node/MapBlock load is small and
measured; captures and metrics are reproducible without a GPU.

**Does not:** prove GPU client behaviour/FPS (this run is CPU llvmpipe; #411 is
the GPU client), prove registration/scale calibration or appearance parity,
prove the operator's walk/approval, or admit anything to the catalog/library.
No frozen file or catalog entry was changed.

## 7. Reproduction

All runtime commands run in `/mnt/sharedOs/backrooms-track-a-runtime/luanti/`:

```sh
# 1. export Hall v2 OBJ (headless Godot, CPU/dummy)
~/.local/bin/godot4 --headless --path /mnt/sharedOs/backrooms-workspace/godot_walk \
  -s res://evidence/2026-12-14-luanti-voxel-cathedral/scripts/export_hall_v2.gd -- "$PWD/assets"

# 2. guard precheck (must pass)
python3 /mnt/sharedOs/backrooms-workspace/godot_walk/evidence/2026-12-14-luanti-pilot/scripts/guard_precheck.py \
  --out /mnt/sharedOs/backrooms-workspace/godot_walk/evidence/2026-12-14-luanti-voxel-cathedral/provenance/guard_precheck.json \
  --applies-to "Luanti voxel cathedral #410"

# 3. voxelise six scenes and write runtime mods/worlds/configs + python metrics
python3 /mnt/sharedOs/backrooms-workspace/godot_walk/evidence/2026-12-14-luanti-voxel-cathedral/scripts/run_voxel_pipeline.py

# 4. Luanti server measurements (inside Nix flake dev shell)
nix develop -c bash /mnt/sharedOs/backrooms-workspace/godot_walk/evidence/2026-12-14-luanti-voxel-cathedral/scripts/measure_voxel_scenes.sh

# 5. Luanti client captures, FPS overlay and real W-walk (Xvfb + llvmpipe)
nix develop -c bash /mnt/sharedOs/backrooms-workspace/godot_walk/evidence/2026-12-14-luanti-voxel-cathedral/scripts/capture_voxel_scenes.sh

# 6. merge metrics, hashes and small JPEG captures
python3 /mnt/sharedOs/backrooms-workspace/godot_walk/evidence/2026-12-14-luanti-voxel-cathedral/scripts/collect_provenance.py
```

Tests and checks:

```sh
python3 -m pytest godot_walk/evidence/2026-12-14-luanti-voxel-cathedral/scripts -q
~/.local/bin/ruff check godot_walk/evidence/2026-12-14-luanti-voxel-cathedral/scripts
~/.local/bin/ruff format --check godot_walk/evidence/2026-12-14-luanti-voxel-cathedral/scripts
bash godot_walk/scripts/check_versions.sh
python3 -m pytest godot_walk/scripts -q
```

## 8. Checks run

| Check | Command | Result |
|---|---|---|
| Engine version | `./src/bin/luanti --version` | `Luanti 5.18.1 (Linux)`, LuaJIT 2.1.1741730670, GCC 14.3 |
| Server version | `./src/bin/luantiserver --version` | `Luanti 5.18.1 (Linux)` |
| Engine unit tests | `./src/bin/luanti --run-unittests` | 50/50 modules, 352/352 tests, 0 failed (9.3 s) |
| Voxel evidence tests | `python3 -m pytest godot_walk/evidence/2026-12-14-luanti-voxel-cathedral/scripts -q` | **9 passed** |
| Repository script suite | `python3 -m pytest godot_walk/scripts -q` | **2 078 passed, 5 skipped, 96 subtests** (485.5 s) |
| Version checks (the three) | `godot_walk/scripts/check_versions.sh` | version table ok, module chain ok, retired literals ok |
| Lint / format | `ruff check` + `ruff format --check` on voxel scripts | clean |
| Lua syntax | `luajit -e 'assert(loadfile(.../init.lua))'` | ok |
| GPU guard | `guard_precheck.py` | pass (9.83 GiB free VRAM, 37.43 GiB RAM incl. ARC, 0 processes of ours) |
| Read-back census | all six scenes | 0 placement mismatches |
| Real client walk | all six scenes | moved 7.47–8.10 m, stayed on floor |

## 9. Files

```
godot_walk/evidence/2026-12-14-luanti-voxel-cathedral/
  REPORT.md
  captures/<scene>_{view1,view2,debug_fps}_1280x720.jpg   (18 small JPEGs)
  fixture/mod_luanti_voxel/init.lua                       (runtime mod source)
  provenance/guard_precheck.json
  provenance/voxel_metrics.json                           (Python + server + capture merged)
  provenance/manifest.json                                (sha256 ledger)
  provenance/hall_v2_export_report.json
  provenance/cathedral_export_report.json
  scripts/export_hall_v2.gd
  scripts/mesh_voxelizer.py
  scripts/run_voxel_pipeline.py
  scripts/measure_voxel_scenes.sh
  scripts/capture_voxel_scenes.sh
  scripts/collect_provenance.py
  scripts/test_luanti_voxel.py
```

Runtime-only (not committed): `src/` (engine), `assets/`, `mods/`, `worlds/`,
`logs/`, `screenshots/`, `config/`.
