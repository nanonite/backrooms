# #414 — Virtual display helper: no agent window on the operator display

Date: 2026-12-15. Attempt 1/20. **Non-commercial research only.**

Status: **delivered and verified.** Every agent GUI/render/capture path now runs on a private virtual display (or headless offscreen EGL); the operator's `DISPLAY=:1` and GDM Xorg were never targeted or touched, no window appeared on `:1`, and the #346 guard passed for every run without override. No frozen file, catalog entry, library room, `scripts/player.gd`, `project.godot`, `room_catalog/MATERIAL_LANGUAGE.md` or `CLAUDE.md` was edited. No git add/commit was performed (per operator direction); the working tree is ready for review.

## Verdict

- **One helper, committed wrapper.** The single helper is `/mnt/sharedOs/backrooms-track-a-runtime/virtual-display/virtual_display.sh` (copy in `fixture/runtime_scripts/`); the committed small wrapper is `godot_walk/scripts/virtual_display.sh`. The helper works in two backends:
  - `xvfb`: starts a private Xvfb on a free high display (`>= :90`, auto-picked; `:90` used here), with private `xauth` credentials, `-nolisten tcp`, Mesa llvmpipe GL/EGL for the CPU fallback, and the NVIDIA Vulkan ICD available for Godot/other Vulkan clients.
  - `offscreen-egl`: starts no X server at all; uses SDL offscreen video driver + NVIDIA EGL surfaceless (`__EGL_VENDOR_LIBRARY_FILENAMES=/usr/share/glvnd/egl_vendor.d/10_nvidia.json`, `EGL_PLATFORM=surfaceless`). This is the working Luanti GPU path.
  - The helper always discards the caller's `DISPLAY`/`XAUTHORITY`/`WAYLAND_DISPLAY`, refuses any display `< :90` (so `:0` and `:1` are rejected), runs the #346 guard before starting any backend, and aborts non-zero if the guard fails or if a requested `xorg` backend is used.
- **Options evaluated in order (numbers recorded in `provenance/metrics.json`):**
  1. **(a) non-root headless NVIDIA Xorg on `:99` (UseDisplayDevice none + virtual screen): REJECTED — needs root.** `/usr/bin/Xorg :99 -config ... -novtswitch -sharevts ...` as uid 1000 (`goya`, not a console tty) exited **1** immediately:
     `/usr/lib/xorg/Xorg.wrap: Only console users are allowed to run the X server`
     because `/etc/X11/Xwrapper.config` has `allowed_users=console`. It requires root or a system Xwrapper config change, and could affect the main session if forced, so it was not worked around (`provenance/option_a_xorg_nonroot.txt`). No `:99` lock/socket was created.
  2. **(b) SDL2/3 offscreen video driver + NVIDIA EGL surfaceless: SELECTED for the Luanti GPU path.** No X display, no window. Renderer in Luanti log: `Irrlicht: Using renderer: 4.6.0 NVIDIA 595.112.07`, `Irrlicht: Renderer: NVIDIA GeForce RTX 4070 Ti/PCIe/SSE2`. Client maps `libEGL_nvidia.so.595.112.07`, `libGLX_nvidia.so.595.112.07`, `libnvidia-glcore…`; `nvidia-smi pmon` shows `luanti` as a G graphics process.
  3. **(c) Xvfb + Mesa llvmpipe: RECORDED CPU fallback.** Private Xvfb `:90` (1280×720) → `Irrlicht: Using renderer: 4.5 (Compatibility Profile) Mesa 25.2.6`, `Renderer: llvmpipe (LLVM 21.1.7, 256 bits)`.
- **FPS vs #411 59 / 999 baseline.** Luanti FPS is read from the client's own profiler (`profiler_print_interval = 1` → `Game::updateFrame()` frame count per 1 s interval, recorded in `logs/*_fps_samples.txt`):
  | Run | Renderer | #411 baseline FPS | Measured FPS (steady median; range) | VRAM used before→during→after |
  |---|---|---:|---|---|
  | GPU capped (`fps_max=60`) | NVIDIA RTX 4070 Ti / 595.112.07 | **59** | **60** (58–60) | 2490→2677→2490 MiB (+187 MiB) |
  | GPU uncapped (`fps_max=1000`) | NVIDIA RTX 4070 Ti / 595.112.07 | **999** | **997** (991–999; max 999) | 2490→2665→2490 MiB (+175 MiB) |
  | llvmpipe control (`fps_max=60`) | llvmpipe (LLVM 21.1.7) | **57** | full-run median **52.0** (range 34–59); last-10 median **50.5**; last-4 median **57.0** (n=50) | n/a (CPU) |
  The capped and uncapped GPU runs match the #411 overlay results (59 at the 60 Hz cap, 999 at the 1000 FPS test cap); no GPU regression from the offscreen virtual-display path. The fresh llvmpipe control in this run was noisy and **does not match** the #411 57 FPS reading on a full-run/last-10 basis (52.0 / 50.5; only the last 4 samples are 57–58), so no CPU-baseline parity is claimed here; its role is the recorded CPU fallback path (renderer string and private-display isolation verified).
- **Godot on the virtual display.** `godot4 4.6.3.stable.official.7d41c59c4` in `xvfb` backend on private `:90`, Vulkan: `Vulkan 1.4.329 - Forward+ - Using Device #0: NVIDIA - NVIDIA GeForce RTX 4070 Ti`; wrote six 1280×720 screenshots (`player_pov.png` 705 799 bytes, 159 285 unique colours). Headless checks use `--headless`; OpenGL fallback on Xvfb is Mesa llvmpipe. `godot_walk/tools/shoot.sh` and the Godot capture scripts were updated to route through the helper; direct `shoot.sh` verification succeeded for both Vulkan (NVIDIA) and opengl3 fallback.
- **No window on `:1`.** `DISPLAY=:1 xwininfo -root -tree` (read-only query) before the first GUI run and after all runs produced **byte-identical** output: sha256 `f3c00cb143df05c255c39bda9c343cdba2fce0f2c29a73203d3ee1b956b22f8c`, 297 lines / 16 664 bytes, **0** `luanti`/`godot` window matches both times (`provenance/xwininfo_summary.json`; full logs runtime-only). Private Xvfb trees show Luanti only on the helper's `:90`.
- **#346 guard passed on every run, never overridden.** Guard records in `provenance/guard_*.json`: free VRAM **9.49–9.56 GiB >= 8 GiB**; RAM available incl. reclaimable ZFS ARC **43.4–45.5 GiB >= 32 GiB**; own GPU processes **0** before launch and at most **1** Luanti client during; operator `solidcraft` processes recorded only and untouched; operator Xorg pid 5260 untouched. No guard was bypassed.
- **Regression check.** `godot_walk/scripts/test_virtual_display_guard.py` scans live agent scripts (`godot_walk/scripts`, `godot_walk/tools`, `scripts`, `environment`; `.py/.sh/.bash/.gd`, excluding evidence/caches) and fails on `DISPLAY=:1`, `${DISPLAY:-:1}`, `env["DISPLAY"] = ":1"`, `display` defaults of `":1"`, and argparse `default=":1"`. It also checks the wrapper is executable and delegates its arguments.

## Changes

- **Runtime helper**: `/mnt/sharedOs/backrooms-track-a-runtime/virtual-display/virtual_display.sh` (new; copied to `fixture/runtime_scripts/virtual_display.sh`) — backend selection, high-display auto-pick, private xauth, mandatory guard, env sanitisation (no caller DISPLAY), only-own-pid Xvfb cleanup, optional JSON run record.
- **Committed wrapper**: `godot_walk/scripts/virtual_display.sh` — executable small wrapper delegating to the runtime helper (`VIRTUAL_DISPLAY_HELPER` override).
- **Runtime scripts updated to use the helper** (copies in `fixture/runtime_scripts/`):
  - `gpu_capture.sh`: re-execs under `offscreen-egl` for `gpu`/`gpu_uncapped`, under `xvfb` for `llvmpipe`; writes temp config with `profiler_print_interval=1`/`show_debug=true`; skips X-only `xdotool` shots when offscreen and records FPS samples/renderer; kills only its own client/server pids.
  - `capture.sh`: re-execs under helper `xvfb`; removed manual Xvfb/llvmpipe env; server started directly and killed by pid (removed `pkill`).
  - `maze_walk.sh`: re-execs under helper (default `offscreen-egl`; `MAZE_VD_BACKEND=xvfb` selects private Xvfb); removed `DISPLAY="${DISPLAY:-:1}"`, overlay/DISPLAY exports and duplicate guard; own-pid cleanup. Note: the default is now headless offscreen, so it no longer presents an interactive window on the operator screen (by design); operator manual walks on a physical session are outside agent scripts.
- **Godot capture instructions/scripts**:
  - `godot_walk/scripts/parity_capture.py`: GPU captures wrap in helper `xvfb` by default; explicit `--display` rejected unless private `>= :90`; `DEFAULT_DISPLAY` and argparse defaults in `carry_splat_to_godot.py`, `build_parity_walk.py`, `build_mesh_polish_walk.py`, `build_blender_splat_cleanup_walk.py` changed from `":1"` to no display/helper; `splat_carry_steps.capture` wraps with helper.
  - `psx_design_review_execution.py`, `run_hunyuan_psx_round1.py`, `run_hunyuan_psx_round2.py`, `issue276_capture_audio.py`: GPU commands wrap through helper `xvfb`; headless paths strip display env; no longer require the desktop DISPLAY.
  - `run_psx_design_round.py`, `run_psx_design_round_5.py`, `godot_walk/design_variants/README.md`, `capture_walk_envelope.gd` doc/command text now show the wrapper instead of `DISPLAY=:1`.
  - `scripts/splat_pipeline/bounded_psx_evidence.py`: capture wraps through helper; removes `env["DISPLAY"] = ":1"`.
  - `godot_walk/tools/shoot.sh`, `verify_corridor_splat.sh`, `verify_gdgs_demo.sh`: capture runs through helper `xvfb`; removed real-desktop-DISPLAY requirement/reject-xvfb logic.
- **CLAUDE.md proposal only**: `proposed_CLAUDE.md.diff` contains the proposed render-capture/virtual-display note (including the godot-mcp warning); **CLAUDE.md was not edited** (awaits operator approval).
- **Evidence** (`godot_walk/evidence/2026-12-15-virtual-display/`): `REPORT.md`, `proposed_CLAUDE.md.diff`, `fixture/runtime_scripts/*` (helper + updated runtime scripts), `provenance/metrics.json`, `provenance/manifest.json`, guard records, option (a) log, renderer/FPS/godot excerpts, xwininfo summary. No large screenshots/logs committed (full-size PNGs and logs stay in runtime dirs).

## Verification commands and results

| Check | Command / location | Result |
|---|---|---|
| Option (a) probe | `Xorg :99 -config ... -novtswitch -sharevts` as uid 1000 | exit 1; `Xorg.wrap: Only console users are allowed to run the X server`; no `:99` lock |
| Luanti GPU capped | `cd /mnt/sharedOs/backrooms-track-a-runtime/luanti && nix develop -c ./gpu_capture.sh gpu60 gpu` | exit 0; NVIDIA renderer; 60 FPS median (58–60); guard ok; VRAM +187 MiB |
| Luanti GPU uncapped | `... ./gpu_capture.sh gpu1000 gpu_uncapped` | exit 0; NVIDIA renderer; 997 FPS median (991–999); guard ok; VRAM +175 MiB |
| Luanti CPU fallback | `... ./gpu_capture.sh llvmpipe60 llvmpipe` | exit 0; llvmpipe LLVM 21.1.7; full-run median 52.0 FPS, last-10 median 50.5, last-4 median 57.0 (range 34–59, n=50; does not claim #411 57 parity); guard ok; private `:90` only |
| Luanti capture script | `... ./capture.sh` | exit 0; 4 root + 2 F12 screenshots produced on private `:90`; guard ok; no leftover processes |
| Maze client script smoke | `timeout 25s nix develop -c ./maze_walk.sh` | rendered via offscreen NVIDIA (`Renderer: NVIDIA GeForce RTX 4070 Ti/PCIe/SSE2`); terminated cleanly; no leftover server/client/Xvfb |
| Godot Vulkan capture | `godot_walk/scripts/virtual_display.sh --backend xvfb --resolution 1280x720 -- godot4 --path godot_walk --rendering-driver vulkan --resolution 1280x720 --script res://scripts/screenshot_scene.gd -- res://scenes/corridor.tscn res://screenshots_vd_verify` | exit 0; `Vulkan 1.4.329 - Forward+ - Using Device #0: NVIDIA - NVIDIA GeForce RTX 4070 Ti`; 6 nonblank 1280×720 PNGs; guard ok |
| Godot shoot wrapper | `SHOT_RESOLUTION=320x180 SHOT_OUTPUT_DIR=res://screenshots_vd_test godot_walk/tools/shoot.sh res://scenes/corridor.tscn` | exit 0; Vulkan NVIDIA log then opengl3 llvmpipe fallback; private `:90` |
| No window on `:1` | `DISPLAY=:1 xwininfo -root -tree` before/after | identical sha256, 0 luanti/godot windows |
| Regression test | `python3 -m pytest godot_walk/scripts/test_virtual_display_guard.py -q` | 3 passed |
| Targeted tests | `pytest` parity/splat-carry/psx/resources/issue276/issue280/hunyuan schema/build tests | 57 passed, 8 subtests passed |
| Three version checks | `godot_walk/scripts/check_versions.sh` | version table: ok; module chain: ok; retired literals: ok |
| Full script suite | `python3 -m pytest godot_walk/scripts -q` | **2081 passed, 5 skipped, 96 subtests passed** (471.02 s) |
| Ruff on new/changed helper modules | `ruff check ...` | clean on new/changed helper code (pre-existing unrelated warnings remain in untouched legacy files) |
| Frozen files / operator processes | git diff + process table | no frozen file changed; `CLAUDE.md` unchanged; Xorg pid 5260 and all `solidcraft` pids untouched; no leftover `luanti`/`luantiserver`/`Xvfb`/`godot4` |

## Limitations

- Option (a) headless non-root NVIDIA Xorg is blocked by the workstation's `Xwrapper.config` (`allowed_users=console`); the helper therefore does not implement it and reports the reason if requested. Godot Vulkan reaches NVIDIA through the private Xvfb display; Luanti GL uses offscreen EGL for GPU and Xvfb+llvmpipe for the recorded CPU fallback.
- Luanti offscreen mode has no X window, so F12/F5 key injection/screenshots are unavailable there; FPS is read from the client profiler log (`updateFrame` frame count per second). Xvfb backend still supports X11 key injection for screenshots. The CPU llvmpipe control run was noisy (full-run median 52.0 FPS, last-10 median 50.5, last-4 median 57.0, range 34–59) and is not claimed to reproduce #411's 57 FPS reading.
- `maze_walk.sh` is now non-interactive by default (headless offscreen), because an interactive window on `:1` is forbidden for agent scripts.
