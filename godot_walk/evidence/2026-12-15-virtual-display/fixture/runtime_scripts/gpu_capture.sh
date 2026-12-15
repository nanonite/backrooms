#!/usr/bin/env bash
# #411 GPU client capture and measurement, updated for #414 virtual displays.
# Run inside the flake dev shell: nix develop -c ./gpu_capture.sh <tag> <mode>
#   mode: gpu | gpu_uncapped | llvmpipe
# Runtime dir only; one Luanti client process of ours at a time.
#
# #414: every run goes through the runtime virtual-display helper.  The GPU
# modes use SDL offscreen + NVIDIA EGL surfaceless (no X server, no operator
# display); the llvmpipe control uses a private Xvfb >= :90.  The helper runs
# the #346 guard before starting and never touches DISPLAY=:1.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SELF="$(readlink -f "${BASH_SOURCE[0]}")"
cd "$HERE"
TAG="${1:?usage: gpu_capture.sh <tag> <gpu|gpu_uncapped|llvmpipe>}"
MODE="${2:?usage: gpu_capture.sh <tag> <gpu|gpu_uncapped|llvmpipe>}"
PORT=31009
VD_HELPER="${VIRTUAL_DISPLAY_HELPER:-$HERE/../virtual-display/virtual_display.sh}"

case "$MODE" in
  gpu) CONF=config/gpu_client.conf; SHOT_DIR=screenshots/gpu ;;
  gpu_uncapped) CONF=config/gpu_client_uncapped.conf; SHOT_DIR=screenshots/gpu_uncapped ;;
  llvmpipe) CONF=config/llvmpipe_client.conf; SHOT_DIR=screenshots/llvmpipe ;;
  *) echo "unknown mode $MODE" >&2; exit 2 ;;
esac

mkdir -p "$SHOT_DIR" logs

if [ "${VIRTUAL_DISPLAY_ACTIVE:-0}" != "1" ]; then
  [ -x "$VD_HELPER" ] || { echo "virtual-display helper missing: $VD_HELPER" >&2; exit 127; }
  if [ "$MODE" = "llvmpipe" ]; then
    VD_BACKEND=xvfb
  else
    VD_BACKEND=offscreen-egl
  fi
  exec "$VD_HELPER" --backend "$VD_BACKEND" --resolution 1280x720 \
    --guard-out "logs/guard_${TAG}.json" \
    --record "logs/virtual_display_${TAG}.json" \
    --log-dir logs -- "$SELF" "$@"
fi

rm -f "$SHOT_DIR"/*
# Add per-run measurement settings without editing the checked fixture configs.
CLIENT_CONF="logs/${TAG}_client.conf"
grep -v -E '^(profiler_print_interval|show_debug) =' "$CONF" > "$CLIENT_CONF"
printf '\nshow_debug = true\nprofiler_print_interval = 1\n' >> "$CLIENT_CONF"

SERVER_PID=""
CLIENT_PID=""

cleanup() {
  if [ -n "$CLIENT_PID" ] && kill -0 "$CLIENT_PID" 2>/dev/null; then
    kill "$CLIENT_PID" 2>/dev/null || true
    wait "$CLIENT_PID" 2>/dev/null || true
  fi
  if [ -n "$SERVER_PID" ] && kill -0 "$SERVER_PID" 2>/dev/null; then
    kill "$SERVER_PID" 2>/dev/null || true
    wait "$SERVER_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT

./src/bin/luantiserver --config config/pilot_serve.conf --world worlds/pilot \
  --gameid backroomtest --logfile "logs/${TAG}_server.log" \
  < /dev/null > "logs/${TAG}_server_stdout.log" 2>&1 &
SERVER_PID=$!
sleep 5

if [ "$MODE" != "llvmpipe" ]; then
  nvidia-smi --query-gpu=name,memory.total,memory.used,memory.free \
    --format=csv,noheader,nounits > "logs/${TAG}_vram_before.txt"
  nvidia-smi --query-compute-apps=pid,process_name,used_memory \
    --format=csv,noheader > "logs/${TAG}_gpu_procs_before.txt" || true
fi

./src/bin/luanti --config "$CLIENT_CONF" --go --address 127.0.0.1 --port "$PORT" \
  --name pilot --password pilot --verbose > "logs/${TAG}_client.log" 2>&1 &
CLIENT_PID=$!

# Same tour timing as #409: join ~5-6 s, lattice at server +25 s, probe at +50 s.
sleep 30
sleep 22

if [ "$MODE" != "llvmpipe" ]; then
  nvidia-smi --query-gpu=name,memory.total,memory.used,memory.free \
    --format=csv,noheader,nounits > "logs/${TAG}_vram_during.txt"
  nvidia-smi --query-compute-apps=pid,process_name,used_memory \
    --format=csv,noheader > "logs/${TAG}_gpu_procs_during.txt" || true
  nvidia-smi pmon -c 1 > "logs/${TAG}_pmon_during.txt" 2>&1 || true
  grep -E 'libGLX_nvidia|libnvidia|libEGL_nvidia|libGLX\.so|libGL\.so' \
    "/proc/${CLIENT_PID}/maps" | awk '{print $6}' | sort -u \
    > "logs/${TAG}_client_gpu_maps.txt" || true
fi

grep -E 'VmHWM|VmRSS|VmPeak' "/proc/${CLIENT_PID}/status" \
  > "logs/${TAG}_client_rss.txt" || true
grep -E 'Irrlicht: (Using renderer|Renderer):' "logs/${TAG}_client.log" \
  > "logs/${TAG}_renderer.txt" || true
grep -E 'Game::updateFrame\(\): update frame' "logs/${TAG}_client.log" \
  > "logs/${TAG}_fps_samples.txt" || true

if [ -n "${DISPLAY:-}" ] && command -v xwininfo >/dev/null 2>&1; then
  xwininfo -root -tree > "logs/${TAG}_window_tree.txt" 2>&1 || true
  WIN="$(xdotool search --onlyvisible --class '^luanti$' 2>/dev/null | tail -1 || true)"
  if [ -z "$WIN" ]; then
    WIN="$(xdotool search --class luanti 2>/dev/null | tail -1 || true)"
  fi
  echo "window=$WIN" > "logs/${TAG}_capture_notes.txt"
  if [ -n "$WIN" ]; then
    xdotool windowfocus --sync "$WIN" >> "logs/${TAG}_capture_notes.txt" 2>&1 || true
    sleep 1
    # Clean mesh-probe view screenshot.
    xdotool key --clearmodifiers F12 >> "logs/${TAG}_capture_notes.txt" 2>&1 || true
    sleep 2
    # Show debug overlay (FPS / drawtime / jitter) and save it.
    xdotool key --clearmodifiers F5 >> "logs/${TAG}_capture_notes.txt" 2>&1 || true
    sleep 2
    xdotool key --clearmodifiers F12 >> "logs/${TAG}_capture_notes.txt" 2>&1 || true
    sleep 3
  else
    echo "no luanti window found" > "logs/${TAG}_capture_notes.txt"
  fi
else
  printf 'backend=%s display=none offscreen: no X window or key injection; FPS from profiler log\n' \
    "${VIRTUAL_DISPLAY_BACKEND:-unknown}" > "logs/${TAG}_capture_notes.txt"
fi

grep -E 'VmHWM|VmRSS|VmPeak' "/proc/${CLIENT_PID}/status" \
  > "logs/${TAG}_client_rss_after.txt" || true

kill "$CLIENT_PID" 2>/dev/null || true
wait "$CLIENT_PID" 2>/dev/null || true
CLIENT_PID=""
sleep 2

if [ "$MODE" != "llvmpipe" ]; then
  nvidia-smi --query-gpu=name,memory.total,memory.used,memory.free \
    --format=csv,noheader,nounits > "logs/${TAG}_vram_after.txt"
  nvidia-smi --query-compute-apps=pid,process_name,used_memory \
    --format=csv,noheader > "logs/${TAG}_gpu_procs_after.txt" || true
fi

kill "$SERVER_PID" 2>/dev/null || true
wait "$SERVER_PID" 2>/dev/null || true
SERVER_PID=""

ls -l "$SHOT_DIR"
