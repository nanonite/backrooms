#!/usr/bin/env bash
# Issue #413: capture the textured 0.5 m voxel scenes on the virtual display.
#
# Every run goes through the committed #414 wrapper
#   godot_walk/scripts/virtual_display.sh
# which starts a private Xvfb (llvmpipe CPU control) or SDL offscreen + NVIDIA
# EGL surfaceless (GPU), enforces the #346 guard, and never touches the operator display.
# Offscreen has no X window, so F1/F5/F12/W keys are injected through the small
# SDL_PollEvent LD_PRELOAD shim in fixture/sdl_keyinject.c (same-process only).
# Run inside the runtime flake dev shell:
#   cd /mnt/sharedOs/backrooms-track-a-runtime/luanti
#   nix develop -c bash <evidence>/scripts/capture_textured_gpu.sh <tag> <gpu|gpu_uncapped|llvmpipe>
set -euo pipefail

RUNTIME="${RUNTIME:-/mnt/sharedOs/backrooms-track-a-runtime/luanti}"
EVIDENCE="${EVIDENCE:-/mnt/sharedOs/backrooms-workspace/godot_walk/evidence/2026-12-14-luanti-textured-voxel}"
TAG="${1:?usage: capture_textured_gpu.sh <tag> <gpu|gpu_uncapped|llvmpipe>}"
MODE="${2:?usage: capture_textured_gpu.sh <tag> <gpu|gpu_uncapped|llvmpipe>}"
WRAPPER="${VIRTUAL_DISPLAY_WRAPPER:-/mnt/sharedOs/backrooms-workspace/godot_walk/scripts/virtual_display.sh}"
SCENES="${SCENES:-cathedral_05m hall_v2_05m}"
PORT=31012
cd "$RUNTIME"
mkdir -p logs screenshots

case "$MODE" in
  gpu) FPS_MAX=60 ;;
  gpu_uncapped) FPS_MAX=1000 ;;
  llvmpipe) FPS_MAX=60 ;;
  *) echo "unknown mode $MODE" >&2; exit 2 ;;
esac

if [ "${VIRTUAL_DISPLAY_ACTIVE:-0}" != "1" ]; then
  [ -x "$WRAPPER" ] || { echo "virtual-display wrapper missing: $WRAPPER" >&2; exit 127; }
  if [ "$MODE" = "llvmpipe" ]; then
    VD_BACKEND=xvfb
  else
    VD_BACKEND=offscreen-egl
  fi
  exec "$WRAPPER" --backend "$VD_BACKEND" --resolution 1280x720 \
    --guard-out "logs/guard_textured_${TAG}.json" \
    --record "logs/virtual_display_textured_${TAG}.json" \
    --log-dir logs -- "$0" "$@"
fi

SHIM_SRC="$EVIDENCE/fixture/sdl_keyinject.c"
SHIM_SO="$RUNTIME/logs/sdl_keyinject.so"
if [ ! -f "$SHIM_SO" ] || [ "$SHIM_SRC" -nt "$SHIM_SO" ]; then
  cc -shared -fPIC -O2 -o "$SHIM_SO" "$SHIM_SRC" \
    $(pkg-config --cflags sdl2 2>/dev/null || pkg-config --cflags SDL2) -ldl
fi

wait_for_log() {
  local logfile="$1"
  local pattern="$2"
  local seconds="$3"
  local deadline=$((SECONDS + seconds))
  while (( SECONDS < deadline )); do
    if [[ -f "$logfile" ]] && grep -q "$pattern" "$logfile"; then
      return 0
    fi
    sleep 0.2
  done
  echo "timeout waiting for '$pattern' in $logfile" >&2
  tail -20 "$logfile" >&2 || true
  return 1
}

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
  CLIENT_PID=""
  SERVER_PID=""
}
trap cleanup EXIT

send_keys() {
  local cmd="$1"
  rm -f "$CTRL/ack"
  printf '%s\n' "$cmd" > "$CTRL/request"
  for _ in $(seq 1 100); do
    if [ -f "$CTRL/ack" ]; then
      return 0
    fi
    sleep 0.02
  done
  echo "key injection ack timeout: $cmd" >&2
  return 1
}

capture_shot() {
  local label="$1"
  local shot_dir="$2"
  local tsv="$3"
  local before_count after_count latest
  before_count=$(find "$shot_dir" -maxdepth 1 -name '*.png' | wc -l)
  send_keys "tap F12"
  for _ in $(seq 1 60); do
    after_count=$(find "$shot_dir" -maxdepth 1 -name '*.png' | wc -l)
    if (( after_count > before_count )); then
      break
    fi
    sleep 0.2
  done
  sleep 0.3
  if (( after_count <= before_count )); then
    latest="MISSING"
    CAPTURE_FAILURES=$((CAPTURE_FAILURES + 1))
  else
    latest="$(ls -t "$shot_dir"/*.png 2>/dev/null | head -1 || true)"
  fi
  printf '%s\t%s\t%s\n' "$label" "${latest:-MISSING}" "$(date +%s.%N)" >> "$tsv"
}

CAPTURE_FAILURES=0

for scene in $SCENES; do
  case "$scene" in
    cathedral_05m) VIEWS="spawn_up_corridor west_wall_strata bend_mid bend_exit" ;;
    hall_v2_05m) VIEWS="spawn_up_hall walk_01_forward east_wall_detail hall_exit" ;;
    *) echo "unknown scene $scene" >&2; exit 2 ;;
  esac
  world="worlds/voxel_textured_${scene}"
  shot_dir="screenshots/textured_${TAG}/${scene}"
  client_conf="logs/textured_${TAG}_${scene}_client.conf"
  client_log="logs/textured_${TAG}_${scene}_client.log"
  server_log="logs/textured_${TAG}_${scene}_server.log"
  tsv="logs/textured_${TAG}_${scene}_views.tsv"
  CTRL="logs/textured_ctrl_${TAG}_${scene}"
  mkdir -p "$shot_dir"
  rm -f "$shot_dir"/*.png "$client_log" "$server_log" "${server_log%.log}_stdout.log" "$tsv"
  rm -rf "$CTRL"
  mkdir -p "$CTRL"

  sed \
    -e "s#screenshot_path = .*#screenshot_path = ${RUNTIME}/${shot_dir}#" \
    -e "s#screenshots_path = .*#screenshots_path = ${RUNTIME}/${shot_dir}#" \
    -e "s#^fps_max = .*#fps_max = ${FPS_MAX}#" \
    config/textured_client.conf > "$client_conf"
  grep -v -E '^(profiler_print_interval|show_debug) =' "$client_conf" > "${client_conf}.tmp"
  printf '\nprofiler_print_interval = 1\n' >> "${client_conf}.tmp"
  mv "${client_conf}.tmp" "$client_conf"

  ./src/bin/luantiserver --config config/textured_serve.conf --world "$world" \
    --gameid backroomtest --logfile "$server_log" < /dev/null \
    > "${server_log%.log}_stdout.log" 2>&1 &
  SERVER_PID=$!
  wait_for_log "$server_log" "\[textured:serve\] ready" 60

  if [ "$MODE" != "llvmpipe" ]; then
    nvidia-smi --query-gpu=name,memory.total,memory.used,memory.free \
      --format=csv,noheader,nounits > "logs/textured_${TAG}_${scene}_vram_before.txt"
    nvidia-smi --query-compute-apps=pid,process_name,used_memory \
      --format=csv,noheader > "logs/textured_${TAG}_${scene}_gpu_procs_before.txt" || true
  fi

  LD_PRELOAD="$SHIM_SO" VD_KEYINJECT_DIR="$CTRL" \
    ./src/bin/luanti --config "$client_conf" --go --address 127.0.0.1 --port "$PORT" \
    --name texvox --password texvox --verbose > "$client_log" 2>&1 &
  CLIENT_PID=$!

  wait_for_log "$server_log" "\[textured:join\] player" 60
  sleep 2.0
  send_keys "tap F1"
  send_keys "tap F2"
  sleep 0.5

  view_index=0
  for view_id in $VIEWS; do
    view_index=$((view_index + 1))
    wait_for_log "$server_log" "\[textured:view\] start id=${view_id} " 60
    sleep 1.3
    capture_shot "$view_id" "$shot_dir" "$tsv"
    if (( view_index == 1 )); then
      send_keys "tap F5"
      sleep 1.6
      capture_shot "${view_id}_debug_fps" "$shot_dir" "$tsv"
      # Without the debug privilege toggleDebug cycles 0 -> 1 -> 2 -> 0:
      # two more taps return the overlay to off for the remaining views.
      send_keys "tap F5"
      sleep 0.25
      send_keys "tap F5"
      sleep 0.3
    fi
    if (( view_index == 2 )) && [ "$MODE" != "llvmpipe" ]; then
      nvidia-smi --query-gpu=name,memory.total,memory.used,memory.free \
        --format=csv,noheader,nounits > "logs/textured_${TAG}_${scene}_vram_during.txt"
      nvidia-smi --query-compute-apps=pid,process_name,used_memory \
        --format=csv,noheader > "logs/textured_${TAG}_${scene}_gpu_procs_during.txt" || true
      nvidia-smi pmon -c 1 > "logs/textured_${TAG}_${scene}_pmon_during.txt" 2>&1 || true
      grep -E 'libGLX_nvidia|libnvidia|libEGL_nvidia|libGLX\.so|libGL\.so' \
        "/proc/${CLIENT_PID}/maps" | awk '{print $6}' | sort -u \
        > "logs/textured_${TAG}_${scene}_client_gpu_maps.txt" || true
      grep -E 'VmHWM|VmRSS|VmPeak' "/proc/${CLIENT_PID}/status" \
        > "logs/textured_${TAG}_${scene}_client_rss.txt" || true
    fi
  done

  wait_for_log "$server_log" "\[textured:walk\] start" 30
  sleep 0.3
  send_keys "down W"
  sleep 2.0
  send_keys "up W"
  wait_for_log "$server_log" "\[textured:walk\] t=6.0 " 30 || true
  sleep 0.5
  capture_shot "walk_end" "$shot_dir" "$tsv"
  grep -E 'VmHWM|VmRSS|VmPeak' "/proc/${CLIENT_PID}/status" \
    > "logs/textured_${TAG}_${scene}_client_rss_after.txt" || true
  grep -E 'Irrlicht: (Using renderer|Renderer):' "$client_log" \
    > "logs/textured_${TAG}_${scene}_renderer.txt" || true
  grep -E 'Game::updateFrame\(\): update frame' "$client_log" \
    > "logs/textured_${TAG}_${scene}_fps_samples.txt" || true

  kill "$CLIENT_PID" 2>/dev/null || true
  wait "$CLIENT_PID" 2>/dev/null || true
  CLIENT_PID=""
  sleep 2
  if [ "$MODE" != "llvmpipe" ]; then
    nvidia-smi --query-gpu=name,memory.total,memory.used,memory.free \
      --format=csv,noheader,nounits > "logs/textured_${TAG}_${scene}_vram_after.txt"
    nvidia-smi --query-compute-apps=pid,process_name,used_memory \
      --format=csv,noheader > "logs/textured_${TAG}_${scene}_gpu_procs_after.txt" || true
  fi
  kill "$SERVER_PID" 2>/dev/null || true
  wait "$SERVER_PID" 2>/dev/null || true
  SERVER_PID=""

  echo "== $scene ($MODE) captured"
  cat "$tsv" || true
done

if (( CAPTURE_FAILURES > 0 )); then
  echo "capture failures: $CAPTURE_FAILURES" >&2
  exit 1
fi
