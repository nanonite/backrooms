#!/usr/bin/env bash
# Issue #418: capture the Luanti atmosphere demo section on the private display.
#
# Never runs on the operator display. Invoke through the committed wrapper:
#   godot_walk/scripts/virtual_display.sh --backend offscreen-egl \
#     --resolution 1280x720 --guard-out <guard.json> --record <record.json> \
#     --log-dir <runtime>/logs -- bash <this-script> <tag>
# The wrapper discards DISPLAY, enforces the #346 guard and supplies SDL
# offscreen + NVIDIA EGL surfaceless. F1/F2/F12/W keys are injected in-process
# by the same-process SDL_PollEvent shim, since offscreen has no X window.
set -euo pipefail

TAG="${1:?usage: capture_atmosphere_demo.sh <tag>}"
RUNTIME="${RUNTIME:-/mnt/sharedOs/backrooms-track-a-runtime/luanti}"
REPO="${REPO:-/mnt/sharedOs/backrooms-workspace}"
EVIDENCE="${EVIDENCE:-$REPO/godot_walk/evidence/2026-12-16-atmosphere-demo-luanti}"
PORT=31014

if [ "${VIRTUAL_DISPLAY_ACTIVE:-0}" != "1" ]; then
  echo "refusing: run only through godot_walk/scripts/virtual_display.sh" >&2
  exit 2
fi

cd "$RUNTIME"
mkdir -p logs "screenshots/atmosphere_capture/$TAG"
SHOT_DIR="$RUNTIME/screenshots/atmosphere_capture/$TAG"
rm -f "$SHOT_DIR"/*.png
CLIENT_CONF="logs/atmosphere_capture_${TAG}_client.conf"
SERVER_LOG="logs/atmosphere_capture_${TAG}_server.log"
CLIENT_LOG="logs/atmosphere_capture_${TAG}_client.log"
TSV="logs/atmosphere_capture_${TAG}_views.tsv"
CTRL="logs/atmosphere_ctrl_${TAG}"
WORLD="worlds/atmosphere_demo_luanti"
rm -rf "$CTRL"
mkdir -p "$CTRL"
rm -f "$CLIENT_LOG" "$SERVER_LOG" "${SERVER_LOG%.log}_stdout.log" "$TSV"
rm -f "$WORLD/map.sqlite" "$WORLD/map_meta.txt" "$WORLD/force_loaded.txt" \
  "$WORLD/env_meta.txt" "$WORLD/mod_storage.sqlite" "$WORLD/auth.sqlite" \
  "$WORLD/players.sqlite" "$WORLD/atmosphere_metrics.json"

sed -e "s#^screenshot_path = .*#screenshot_path = ${SHOT_DIR}#" \
    -e "s#^screenshots_path = .*#screenshots_path = ${SHOT_DIR}#" \
    config/atmosphere_client.conf > "$CLIENT_CONF"

SHIM_SRC="$EVIDENCE/fixture/sdl_keyinject.c"
SHIM_SO="$RUNTIME/logs/atmosphere_sdl_keyinject.so"
if [ ! -f "$SHIM_SO" ] || [ "$SHIM_SRC" -nt "$SHIM_SO" ]; then
  SDL_CFLAGS="$(pkg-config --cflags sdl2 2>/dev/null || pkg-config --cflags SDL2 2>/dev/null || true)"
  if [ -z "$SDL_CFLAGS" ]; then
    SDL_HEADER="$(find /nix/store -maxdepth 5 -path '*sdl2*-dev/include/SDL2/SDL.h' 2>/dev/null | head -1 || true)"
    if [ -n "$SDL_HEADER" ]; then
      SDL_CFLAGS="-I$(dirname "$SDL_HEADER")"
    fi
  fi
  cc -shared -fPIC -O2 $SDL_CFLAGS -o "$SHIM_SO" "$SHIM_SRC" -ldl
fi

wait_for_log() {
  local logfile="$1" pattern="$2" seconds="$3"
  local deadline=$((SECONDS + seconds))
  while (( SECONDS < deadline )); do
    if [[ -f "$logfile" ]] && grep -q "$pattern" "$logfile"; then
      return 0
    fi
    sleep 0.2
  done
  echo "timeout waiting for '$pattern' in $logfile" >&2
  tail -30 "$logfile" >&2 || true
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
}
trap cleanup EXIT

send_keys() {
  local cmd="$1"
  rm -f "$CTRL/ack"
  printf '%s\n' "$cmd" > "$CTRL/request"
  for _ in $(seq 1 120); do
    if [ -f "$CTRL/ack" ]; then
      return 0
    fi
    sleep 0.02
  done
  echo "key injection ack timeout: $cmd" >&2
  return 1
}

CAPTURE_FAILURES=0
capture_shot() {
  local label="$1"
  local before_count after_count latest
  before_count=$(find "$SHOT_DIR" -maxdepth 1 -name '*.png' | wc -l)
  send_keys "tap F12"
  for _ in $(seq 1 80); do
    after_count=$(find "$SHOT_DIR" -maxdepth 1 -name '*.png' | wc -l)
    if (( after_count > before_count )); then
      break
    fi
    sleep 0.2
  done
  sleep 0.25
  if (( after_count <= before_count )); then
    latest="MISSING"
    CAPTURE_FAILURES=$((CAPTURE_FAILURES + 1))
  else
    latest="$(ls -t "$SHOT_DIR"/*.png 2>/dev/null | head -1 || true)"
  fi
  printf '%s\t%s\t%s\n' "$label" "${latest:-MISSING}" "$(date +%s.%N)" >> "$TSV"
  echo "captured $label -> ${latest:-MISSING}"
}

./src/bin/luantiserver --config config/atmosphere_serve.conf --world "$WORLD" \
  --gameid backroomtest --logfile "$SERVER_LOG" < /dev/null \
  > "${SERVER_LOG%.log}_stdout.log" 2>&1 &
SERVER_PID=$!
wait_for_log "$SERVER_LOG" "\[atmo:serve\] ready" 90

nvidia-smi --query-gpu=name,memory.total,memory.used,memory.free \
  --format=csv,noheader,nounits > "logs/atmosphere_${TAG}_vram_before.txt" 2>/dev/null || true
nvidia-smi --query-compute-apps=pid,process_name,used_memory \
  --format=csv,noheader > "logs/atmosphere_${TAG}_gpu_procs_before.txt" 2>/dev/null || true

LD_PRELOAD="$SHIM_SO" VD_KEYINJECT_DIR="$CTRL" \
  ./src/bin/luanti --config "$CLIENT_CONF" --go --address 127.0.0.1 --port "$PORT" \
  --name atmo --password atmo --verbose > "$CLIENT_LOG" 2>&1 &
CLIENT_PID=$!

wait_for_log "$SERVER_LOG" "\[atmo:join\] player" 60
sleep 0.25
send_keys "tap F1"
send_keys "tap F2"

VIEWS="spawn_entry entry_look_north entry_look_south lane_a_dim crosslink_ab landmark_b lane_c_loop rest_alcove_c lane_c_east merge_m1 merge_look_back"
for view_id in $VIEWS; do
  wait_for_log "$SERVER_LOG" "\[atmo:view\] start id=${view_id} " 45
  sleep 1.2
  capture_shot "$view_id"
  if [ "$view_id" = "landmark_b" ]; then
    nvidia-smi --query-gpu=name,memory.total,memory.used,memory.free \
      --format=csv,noheader,nounits > "logs/atmosphere_${TAG}_vram_during.txt" 2>/dev/null || true
    nvidia-smi --query-compute-apps=pid,process_name,used_memory \
      --format=csv,noheader > "logs/atmosphere_${TAG}_gpu_procs_during.txt" 2>/dev/null || true
    grep -E 'VmHWM|VmRSS|VmPeak' "/proc/${CLIENT_PID}/status" \
      > "logs/atmosphere_${TAG}_client_rss.txt" 2>/dev/null || true
  fi
done

wait_for_log "$SERVER_LOG" "\[atmo:walk\] start" 30
sleep 0.3
send_keys "down W"
sleep 2.6
send_keys "up W"
wait_for_log "$SERVER_LOG" "\[atmo:walk\] done" 20 || true
sleep 0.35
capture_shot "walk_end"

grep -E 'VmHWM|VmRSS|VmPeak' "/proc/${CLIENT_PID}/status" \
  > "logs/atmosphere_${TAG}_client_rss_after.txt" 2>/dev/null || true
grep -E 'Irrlicht: (Using renderer|Renderer):' "$CLIENT_LOG" \
  > "logs/atmosphere_${TAG}_renderer.txt" 2>/dev/null || true
cp "$WORLD/atmosphere_metrics.json" "logs/atmosphere_capture_${TAG}_server_metrics.json" 2>/dev/null || true
nvidia-smi --query-gpu=name,memory.total,memory.used,memory.free \
  --format=csv,noheader,nounits > "logs/atmosphere_${TAG}_vram_after.txt" 2>/dev/null || true

if (( CAPTURE_FAILURES > 0 )); then
  echo "capture failures: ${CAPTURE_FAILURES}" >&2
  exit 1
fi
echo "== atmosphere demo capture $TAG complete ($SHOT_DIR)"
