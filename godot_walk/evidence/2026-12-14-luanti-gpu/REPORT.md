# #411 — Luanti GPU client: GLX on the system X server (replace llvmpipe capture)

Date: 2026-12-14. Attempt 1/20. **Non-commercial research only.**

Status: **the Nix-built Luanti 5.18.1 client now renders with the NVIDIA GPU on the
system X server `DISPLAY=:1`; renderer, FPS and VRAM were measured against the
llvmpipe baseline.** No system install, no repository flake edit, no frozen file
touched, no catalog entry, and no operator process (`solidcraft`) touched. The
engine source/build, worlds, full-size screenshots and full logs stay in
`/mnt/sharedOs/backrooms-track-a-runtime/luanti/`; only small metrics, manifests,
hashes, scripts, configs and JPEG crops/captures are under this evidence
directory.

## Verdict

- **Fixed the one-process GL path.** The Nix engine's default GL stack cannot
  create a GLX visual on `DISPLAY=:1` (`glxinfo -B`: `Error: couldn't find RGB
  GLX visual or fbconfig`). Putting the host NVIDIA 595.112.07 driver libs and
  host glvnd 1.7.0 in `LD_LIBRARY_PATH` was not enough by itself; adding the
  host X11/XCB libs (`libX11`, `libXext`, `libxcb`, `libXau`, `libXdmcp`,
  `libbsd`, `libmd`) as a second symlink overlay resolved the visual. Both
  overlays live in the runtime dir (`host-glvnd-libs/`, `host-x11-libs/`,
  rebuilt by `prepare_host_libs.sh`) and contain symlinks only — **no host libc
  in `LD_LIBRARY_PATH`, no system install, no Nix wrapper dependency**.
- **Renderer confirmed NVIDIA in three independent places.**
  - `glxinfo -B` under the Nix shell + overlays: `OpenGL vendor string: NVIDIA
    Corporation`, `OpenGL renderer string: NVIDIA GeForce RTX 4070 Ti/PCIe/SSE2`,
    `OpenGL core profile version string: 4.6.0 NVIDIA 595.112.07`.
  - `eglinfo -B` surfaceless EGL with
    `__EGL_VENDOR_LIBRARY_FILENAMES=/usr/share/glvnd/egl_vendor.d/10_nvidia.json`:
    `EGL vendor string: NVIDIA`, same RTX 4070 Ti renderer. (The EGL X11 platform
    itself still prints `eglInitialize failed` here; the client uses the working
    GLX path, so EGL X11 was not needed.)
  - Luanti's own log and window title: `Irrlicht: Using renderer: 4.6.0 NVIDIA
    595.112.07`, `Irrlicht: Renderer: NVIDIA GeForce RTX 4070 Ti/PCIe/SSE2`,
    window `"Luanti 5.18.1 [Multiplayer] [4.6.0 NVIDIA 595.112.07]"`. The client
    process maps `libGLX_nvidia.so.595.112.07`, `libGL.so.1.7.0`,
    `libnvidia-glcore.so.595.112.07`, `libnvidia-glsi.so.595.112.07`,
    `libnvidia-gpucomp.so.595.112.07`, `libnvidia-tls.so.595.112.07`; `nvidia-smi
    pmon` lists the `luanti` process as a G (graphics) GPU process.
- **FPS: GPU hits the config cap with 0.0 ms draw time; uncapped it is ~1000 FPS.**

  | Run (1280×720, same world/scene, seed 409, view range 80) | Renderer | FPS | drawtime | dtime jitter | Client peak RSS |
  |---|---|---:|---:|---:|---:|
  | #409 baseline (reported) | llvmpipe (LLVM 20.1.2), Mesa 25.2.6 | **52** | 18 ms | 135.2 % | 440 228 KiB |
  | #411 llvmpipe control (fresh, same script/timing) | llvmpipe (LLVM 21.1.7), Mesa 25.2.6 | **57** | 16 ms | 622.0 % | 427 392 KiB |
  | #411 GPU, same `fps_max = 60` config as #409 | NVIDIA RTX 4070 Ti / 595.112.07 | **59** | **0.0 ms** | 573.9 % | 336 428 KiB |
  | #411 GPU, `fps_max = 1000` uncapped test | NVIDIA RTX 4070 Ti / 595.112.07 | **999** | **0.0 ms** | 6 283.3 % | 323 160 KiB |

  The 59 and 999 numbers are read from the client's own F5 debug overlay
  (captures below), not asserted: the capped run is pinned at the 60 Hz config
  limit, and the uncapped run is still pinned at the 1 000 FPS test cap, so the
  GPU rate is at least ~1 000 FPS for this scene. The fresh CPU control run
  reproduces the #409 llvmpipe baseline closely (57 vs 52 FPS, 16 vs 18 ms).
- **VRAM: the GPU client uses ~190–202 MiB; the CPU baseline used 0 MiB.**

  | Run | VRAM before | VRAM during client | VRAM after exit | Delta during |
  |---|---:|---:|---:|---:|
  | #409 llvmpipe baseline | 2 197 MiB | 2 197 MiB | 2 197 MiB | **0 MiB** |
  | #411 GPU capped | 2 224 MiB | 2 426 MiB | 2 229 MiB | **+202 MiB** |
  | #411 GPU uncapped | 2 223 MiB | 2 412 MiB | 2 229 MiB | **+189 MiB** |

  The ~5–6 MiB difference after exit is operator-session drift; the two
  `solidcraft` processes (238 and 200 MiB) stayed present and untouched
  throughout. The client's own GPU memory is released on exit.
- **#346 guard passed and was never overridden.** Before each GPU run
  (`provenance/guard_precheck.json`, and per-run `guard_gpu60.json` /
  `guard_gpu1000.json` copied in runtime logs): free VRAM **9.82 GiB ≥ 8 GiB**,
  host RAM available incl. reclaimable ZFS ARC **46.5 GiB ≥ 32 GiB**, GPU
  processes of ours **0** before launch, **1** Luanti client at a time. No test
  was started if the guard failed; it did not fail. Operator processes were
  recorded only.

## 1. Root cause and fix

The #409 report noted that the Nix X server had no GLX module and Nix GL had no
matching GLX visual on `DISPLAY=:1`. The host X server itself does export GLX
(`xdpyinfo`: `GLX`, `NV-GLX`) and the host `/usr/bin/glxinfo -B` on `DISPLAY=:1`
already showed the NVIDIA RTX 4070 Ti.

Why the Nix binary failed:

1. The Nix engine is linked against Nix `libglvnd-1.7.0`, SDL2-compat and Nix
   Mesa/glvnd config; that stack has no NVIDIA GLX vendor library mapping.
   Running the flake's `glxinfo -B` on `DISPLAY=:1` returns
   `Error: couldn't find RGB GLX visual or fbconfig` (`glxinfo_nix_default.txt`).
2. Adding only host glvnd + host NVIDIA 595.112.07 libs (`libGL`, `libGLX`,
   `libGLdispatch`, `libOpenGL`, `libGLX_nvidia.so.0`, `libEGL_nvidia.so.0`,
   `libGLES*_nvidia`, `libnvidia-*`) still gave no GLX visual inside the Nix
   process.
3. Adding host X11/XCB libs as a second overlay (`libX11.so.6`, `libXext.so.6`,
   `libxcb.so.1`, `libXau.so.6`, `libXdmcp.so.6`, `libbsd.so.0`, `libmd.so.0`)
   made the same Nix `glxinfo -B` report NVIDIA direct rendering, and the
   Luanti client started with the NVIDIA renderer.

The working environment (inside `nix develop`):

```sh
./prepare_host_libs.sh   # creates host-glvnd-libs/ and host-x11-libs/ symlink overlays
export LD_LIBRARY_PATH="$PWD/host-glvnd-libs:$PWD/host-x11-libs:/usr/local/cuda-12.4/lib64"
export DISPLAY=:1
export __GLX_VENDOR_LIBRARY_NAME=nvidia
unset LIBGL_ALWAYS_SOFTWARE GALLIUM_DRIVER SDL_VIDEO_X11_FORCE_EGL __EGL_VENDOR_LIBRARY_FILENAMES
./src/bin/luanti --config config/gpu_client.conf --go --address 127.0.0.1 --port 31009 \
  --name pilot --password pilot --verbose
```

Host glvnd and Nix glvnd are the same release (1.7.0); the overlay deliberately
does not contain host `libc.so.6` or other host runtime libs, so the Nix binary
keeps its Nix glibc and libraries. The EGL path works headless/surfaceless with
NVIDIA's vendor file (`eglinfo_nix_overlay.txt`), but the X11 EGL platform fails
to initialise on this host, so GLX is the chosen path for the visible client.
No `nixGL`/`nixVulkan` wrapper or system package was needed.

## 2. Capture method and guard

All runs use the existing runtime world `worlds/pilot` in `pilot.mode = serve`
(port 31009, seed 409), the #409 client timing (join ~5 s, lattice at server
+25 s, mesh-probe view at server +50 s), and `config/client.conf` settings except
for the per-run screenshot directory and `fps_max` in the uncapped run. The
desktop `DISPLAY=:1` is 1920×1080 under GNOME/mutter; the Luanti window is
1280×720. The CPU control run uses an isolated `Xvfb :158` at 1280×720 with the
#409 Mesa llvmpipe environment.

`runtime/gpu_capture.sh` (copied to `fixture/runtime/`) does, per run:

1. runs `guard_precheck.py` for GPU modes and aborts non-zero on failure;
2. serves the pilot world with `luantiserver` (CPU, one process);
3. starts one Luanti client, waits for the mesh-probe view, then focuses the
   Luanti window with `xdotool`, sends F12 (clean capture), F5 (debug overlay),
   F12 (debug capture), which the client writes to its screenshot directory;
4. records `nvidia-smi` VRAM/compute-process/pmon samples, `/proc/<pid>/status`
   RSS, `/proc/<pid>/maps` GPU libraries, and the X window tree/title;
5. kills only its own client/server (and its own Xvfb for the CPU control).

Guard record (`2026-12-14`):

| Check | Floor | GPL capped run (`gpu60`) | GPU uncapped run (`gpu1000`) | Result |
|---|---|---:|---:|---|
| Free VRAM (RTX 4070 Ti, 12 282 MiB total) | ≥ 8 GiB | **9.822 GiB** | **9.823 GiB** | pass |
| Host RAM available incl. reclaimable ZFS ARC | ≥ 32 GiB | **46.521 GiB** | **46.517 GiB** | pass |
| GPU processes of ours | ≤ 1 | **0** at precheck, 1 client during | **0** at precheck, 1 client during | pass |
| Operator processes touched | none | 12 `solidcraft` processes recorded, untouched | same | pass |

Initial guard precheck also passed (`provenance/guard_precheck.json`: free VRAM
9.823 GiB, RAM 46.887 GiB, 0 own GPU processes). No guard was overridden or
bypassed.

## 3. Measurements

Both GPU runs use the same scene, camera and timing as the #409 debug capture
(debug overlay position `(280.0, 1.5, 266.0)`, yaw `90.0° West -X`, seed 409).
The client debug overlay provides FPS/drawtime/jitter; `extract_gpu_metrics.py`
reads the top overlay strip with ImageMagick + Tesseract and writes
`provenance/gpu_client_metrics.json`.

| Run | Screenshot dir (runtime) | FPS | drawtime | jitter | Peak RSS | VRAM delta |
|---|---|---:|---:|---:|---:|---:|
| GPU capped (`fps_max = 60`) | `screenshots/gpu/` | 59 | 0.0 ms | 573.9 % | 329 MiB | +202 MiB |
| GPU uncapped (`fps_max = 1000`) | `screenshots/gpu_uncapped/` | 999 | 0.0 ms | 6 283.3 % | 316 MiB | +189 MiB |
| llvmpipe control | `screenshots/llvmpipe/` | 57 | 16 ms | 622.0 % | 417 MiB | n/a (CPU) |

The GPU client window title in both runs is
`Luanti 5.18.1 [Multiplayer] [4.6.0 NVIDIA 595.112.07]` at 1280×720; the
llvmpipe control title is `[4.5 (Compatibility Profile) Mesa 25.2.6]` at
1280×720 with renderer `llvmpipe (LLVM 21.1.7, 256 bits)`. The debug-overlay
crop `captures/fps_overlay_llvmpipe_gpu_capped_gpu_uncapped_crop.jpg` stacks the
three overlays (llvmpipe 57 FPS / 16 ms, GPU capped 59 FPS / 0.0 ms, GPU
uncapped 999 FPS / 0.0 ms).

Limitations: the GPU client ran on the operator's real 1920×1080 X session as a
1280×720 window (no isolated GPU X server), so compositor overhead is included
in the GPU number; the CPU control was fresh on Xvfb. FPS in the capped runs is
limited by `fps_max = 60`; the uncapped run is still capped at the 1 000 FPS
test limit, so only a lower bound (~1 000 FPS) is measured, not the ultimate GPU
ceiling. Neither run exercises a heavier scene than the #409 pilot mesh probe.

## 4. Checks run

| Check | Command | Result |
|---|---|---|
| Engine client version | `./src/bin/luanti --version` | `Luanti 5.18.1 (Linux)`, LuaJIT 2.1.1741730670 |
| Engine server version | `./src/bin/luantiserver --version` | `Luanti 5.18.1 (Linux)` |
| Engine unit tests | `./src/bin/luanti --run-unittests` | **352 / 352 tests, 0 / 50 modules failed** (9.1 s) |
| GPU evidence tests | `python3 -m pytest godot_walk/evidence/2026-12-14-luanti-gpu/scripts -q` | **5 passed** |
| #409 pilot evidence tests | `python3 -m pytest godot_walk/evidence/2026-12-14-luanti-pilot/scripts -q` | **13 passed** |
| Version checks (the three) | `godot_walk/scripts/check_versions.sh` | **version table ok, module chain ok, retired literals ok** |
| Lint/format (new scripts) | `ruff check` + `ruff format --check godot_walk/evidence/2026-12-14-luanti-gpu/scripts` | clean |
| Repository script suite | `python3 -m pytest godot_walk/scripts -q` | **2 078 passed, 5 skipped, 96 subtests passed** (7 m 29 s) |

## 5. Reproduction

All runtime commands run in `/mnt/sharedOs/backrooms-track-a-runtime/luanti/`:

```sh
./prepare_host_libs.sh
nix develop -c ./gpu_capture.sh gpu60 gpu            # GPU, fps_max=60
nix develop -c ./gpu_capture.sh gpu1000 gpu_uncapped # GPU, fps_max=1000
nix develop -c ./gpu_capture.sh llvmpipe60 llvmpipe  # CPU control, Xvfb :158
```

Renderer probes and evidence extraction:

```sh
# Nix glxinfo with overlays (inside nix develop)
LD_LIBRARY_PATH="$PWD/host-glvnd-libs:$PWD/host-x11-libs:/usr/local/cuda-12.4/lib64" \
  DISPLAY=:1 __GLX_VENDOR_LIBRARY_NAME=nvidia glxinfo -B

python3 godot_walk/evidence/2026-12-14-luanti-gpu/scripts/guard_precheck.py \
  --out godot_walk/evidence/2026-12-14-luanti-gpu/provenance/guard_precheck.json
python3 godot_walk/evidence/2026-12-14-luanti-gpu/scripts/extract_gpu_metrics.py \
  --runtime /mnt/sharedOs/backrooms-track-a-runtime/luanti \
  --out godot_walk/evidence/2026-12-14-luanti-gpu/provenance/gpu_client_metrics.json
python3 godot_walk/evidence/2026-12-14-luanti-gpu/scripts/build_gpu_manifest.py \
  --runtime /mnt/sharedOs/backrooms-track-a-runtime/luanti \
  --evidence godot_walk/evidence/2026-12-14-luanti-gpu
python3 -m pytest godot_walk/evidence/2026-12-14-luanti-gpu/scripts -q
```

## 6. Files

```
godot_walk/evidence/2026-12-14-luanti-gpu/
  REPORT.md
  captures/
    fps_overlay_llvmpipe_gpu_capped_gpu_uncapped_crop.jpg
    gpu_debug_overlay_crop.png
    gpu_mesh_probe_1280x720.jpg
    gpu_mesh_probe_debug_1280x720.jpg
    gpu_uncapped_mesh_probe_debug_1280x720.jpg
    llvmpipe_control_mesh_probe_debug_1280x720.jpg
  fixture/runtime/
    build-engine.sh, capture.sh, flake.nix, flake.lock
    gpu_capture.sh, prepare_host_libs.sh, guard_precheck.py
    config/{gpu_client.conf,gpu_client_uncapped.conf,llvmpipe_client.conf,pilot_serve.conf}
  provenance/
    eglinfo_nix_overlay.txt, eglinfo_system_display1.txt
    glxinfo_nix_default.txt, glxinfo_nix_overlay.txt, glxinfo_system_display1.txt
    gpu_client_metrics.json
    guard_precheck.json
    manifest.json
  scripts/
    build_gpu_manifest.py, extract_gpu_metrics.py, guard_precheck.py, test_gpu_evidence.py
```

Runtime-only (not committed): `src/` (engine/binary), `games/backroomtest/`,
`worlds/pilot/`, `host-glvnd-libs/`, `host-x11-libs/`, full-size raw PNG
screenshots in `screenshots/{gpu,gpu_uncapped,llvmpipe}/`, full logs in `logs/`.
