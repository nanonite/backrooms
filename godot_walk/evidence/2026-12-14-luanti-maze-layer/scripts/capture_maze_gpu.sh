#!/usr/bin/env bash
# Issue #412: capture the maze tour on the GPU client through the #414
# virtual-display wrapper (never on the operator display).
#
# GPU modes use SDL offscreen + NVIDIA EGL surfaceless (no X window) and inject
# F1/F5/F12/W through the same-process SDL_PollEvent LD_PRELOAD shim in
# fixture/sdl_keyinject.c.  `llvmpipe` uses the private Xvfb CPU fallback.
# Run inside the runtime flake dev shell:
#   cd /mnt/sharedOs/backrooms-track-a-runtime/luanti
#   nix develop -c bash <evidence>/scripts/capture_maze_gpu.sh <tag> <gpu|gpu_uncapped|llvmpipe>
# Runtime dir only; one Luanti client process of ours at a time. The #414
# helper enforces the #346 guard before starting and never touches the operator display.
set -euo pipefail

RUNTIME="${RUNTIME:-/mnt/sharedOs/backrooms-track-a-runtime/luanti}"
EVIDENCE="${EVIDENCE:-/mnt/sharedOs/backrooms-workspace/godot_walk/evidence/2026-12-14-luanti-maze-layer}"
TAG="${1:?usage: capture_maze_gpu.sh <tag> <gpu|gpu_uncapped|llvmpipe>}"
MODE="${2:?usage: capture_maze_gpu.sh <tag> <gpu|gpu_uncapped|llvmpipe>}"
WRAPPER="${VIRTUAL_DISPLAY_WRAPPER:-/mnt/sharedOs/backrooms-workspace/godot_walk/scripts/virtual_display.sh}"
PORT=31011
cd "$RUNTIME"
mkdir -p logs screenshots

case "$MODE" in
  gpu)
    CONF=config/maze_client_gpu.conf
    SHOT_DIR=screenshots/maze_gpu
    ;;
  gpu_uncapped)
    CONF=config/maze_client_gpu_uncapped.conf
    SHOT_DIR=screenshots/maze_gpu_uncapped
    ;;
  llvmpipe)
    CONF=config/maze_client_gpu.conf
    SHOT_DIR=screenshots/maze_llvmpipe
    mkdir -p "$SHOT_DIR"
    sed "s#screenshots/maze_gpu#screenshots/maze_llvmpipe#g" config/maze_client_gpu.conf \
      > "logs/maze_client_${TAG}.conf"
    CONF="logs/maze_client_${TAG}.conf"
    ;;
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
    --guard-out "logs/guard_maze_${TAG}.json" \
    --record "logs/virtual_display_maze_${TAG}.json" \
    --log-dir logs -- "$0" "$@"
fi

SHIM_SRC="$EVIDENCE/fixture/sdl_keyinject.c"
SHIM_SO="$RUNTIME/logs/sdl_keyinject_412.so"
if [ ! -f "$SHIM_SO" ] || [ "$SHIM_SRC" -nt "$SHIM_SO" ]; then
  cc -shared -fPIC -O2 -o "$SHIM_SO" "$SHIM_SRC" \
    $(pkg-config --cflags sdl2 2>/dev/null || pkg-config --cflags SDL2) -ldl
fi

SERVER_LOG="logs/maze_${TAG}_server.log"
CLIENT_LOG="logs/maze_${TAG}_client.log"
CTRL="logs/maze_ctrl_${TAG}"
mkdir -p "$SHOT_DIR"
rm -f "$SHOT_DIR"/* "$SERVER_LOG" "${SERVER_LOG%.log}_stdout.log" "$CLIENT_LOG"
rm -f logs/maze_${TAG}_views.tsv
rm -rf "$CTRL"
mkdir -p "$CTRL"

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

CAPTURE_FAILURES=0

capture_shot() {
  local label="$1"
  local before_count after_count latest
  before_count=$(find "$SHOT_DIR" -maxdepth 1 -name '*.png' | wc -l)
  send_keys "tap F12"
  for _ in $(seq 1 50); do
    after_count=$(find "$SHOT_DIR" -maxdepth 1 -name '*.png' | wc -l)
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
    latest="$(ls -t "$SHOT_DIR"/*.png 2>/dev/null | head -1 || true)"
  fi
  printf '%s\t%s\t%s\n' "$label" "${latest:-MISSING}" "$(date +%s.%N)" >> logs/maze_${TAG}_views.tsv
}

./src/bin/luantiserver --config config/maze_serve.conf --world worlds/maze \
  --gameid backroomtest --logfile "$SERVER_LOG" < /dev/null \
  > "logs/maze_${TAG}_server_stdout.log" 2>&1 &
SERVER_PID=$!
wait_for_log "$SERVER_LOG" "\[maze:place\]" 40

if [ "$MODE" != "llvmpipe" ]; then
  nvidia-smi --query-gpu=name,memory.total,memory.used,memory.free \
    --format=csv,noheader,nounits > "logs/maze_${TAG}_vram_before.txt"
  nvidia-smi --query-compute-apps=pid,process_name,used_memory \
    --format=csv,noheader > "logs/maze_${TAG}_gpu_procs_before.txt" || true
fi

LD_PRELOAD="$SHIM_SO" VD_KEYINJECT_DIR="$CTRL" \
  ./src/bin/luanti --config "$CONF" --go --address 127.0.0.1 --port "$PORT" \
  --name maze --password maze --verbose > "$CLIENT_LOG" 2>&1 &
CLIENT_PID=$!

wait_for_log "$SERVER_LOG" "\[maze:view\] id=cathedral_spawn ready" 60
sleep 1.0
send_keys "tap F1"
send_keys "tap F2"
sleep 1.0

handle_view() {
  local view_id="$1"
  wait_for_log "$SERVER_LOG" "\[maze:view\] id=${view_id} ready" 60
  sleep 1.2
  capture_shot "$view_id"
  if [[ "$view_id" == "maze_room" ]]; then
    sleep 0.4
    send_keys "tap F5"
    sleep 2.0
    capture_shot "maze_room_debug"
    # toggleDebug cycles 0 -> 1 -> 2 -> 0 without debug privilege.
    send_keys "tap F5"
    sleep 0.25
    send_keys "tap F5"
    sleep 0.2
  fi
}

for view_id in cathedral_spawn door_closed door_open walk_start hall_v2 maze_room level1_gallery level1_vault; do
  if [[ "$view_id" == "walk_start" ]]; then
    wait_for_log "$SERVER_LOG" "\[maze:view\] id=walk_start ready" 60
    sleep 0.5
    send_keys "down W"
    sleep 2.0
    send_keys "up W"
    sleep 0.4
    continue
  fi
  handle_view "$view_id"
  if [[ "$view_id" == "hall_v2" && "$MODE" != "llvmpipe" ]]; then
    nvidia-smi --query-gpu=name,memory.total,memory.used,memory.free \
      --format=csv,noheader,nounits > "logs/maze_${TAG}_vram_during.txt"
    nvidia-smi --query-compute-apps=pid,process_name,used_memory \
      --format=csv,noheader > "logs/maze_${TAG}_gpu_procs_during.txt" || true
    nvidia-smi pmon -c 1 > "logs/maze_${TAG}_pmon_during.txt" 2>&1 || true
    grep -E 'libGLX_nvidia|libnvidia|libEGL_nvidia|libGLX\.so|libGL\.so' \
      "/proc/${CLIENT_PID}/maps" | awk '{print $6}' | sort -u \
      > "logs/maze_${TAG}_client_gpu_maps.txt" || true
    grep -E 'VmHWM|VmRSS|VmPeak' "/proc/${CLIENT_PID}/status" \
      > "logs/maze_${TAG}_client_rss.txt" || true
  fi
done

if [ -n "${DISPLAY:-}" ] && command -v xwininfo >/dev/null 2>&1; then
  xwininfo -root -tree > "logs/maze_${TAG}_window_tree.txt" 2>&1 || true
fi
wait_for_log "$SERVER_LOG" "\[maze:tour\] done" 40 || true
grep -E 'VmHWM|VmRSS|VmPeak' "/proc/${CLIENT_PID}/status" \
  > "logs/maze_${TAG}_client_rss_after.txt" || true

kill "$CLIENT_PID" 2>/dev/null || true
wait "$CLIENT_PID" 2>/dev/null || true
CLIENT_PID=""
sleep 2

if [ "$MODE" != "llvmpipe" ]; then
  nvidia-smi --query-gpu=name,memory.total,memory.used,memory.free \
    --format=csv,noheader,nounits > "logs/maze_${TAG}_vram_after.txt"
  nvidia-smi --query-compute-apps=pid,process_name,used_memory \
    --format=csv,noheader > "logs/maze_${TAG}_gpu_procs_after.txt" || true
fi

kill "$SERVER_PID" 2>/dev/null || true
wait "$SERVER_PID" 2>/dev/null || true
SERVER_PID=""

if [[ -f worlds/maze/maze_metrics.json ]]; then
  cp worlds/maze/maze_metrics.json "logs/maze_${TAG}_metrics.json"
fi

echo "== captured screenshots"
ls -l "$SHOT_DIR"
echo "== view mapping"
cat logs/maze_${TAG}_views.tsv || true
if (( CAPTURE_FAILURES > 0 )); then
  echo "capture failures: $CAPTURE_FAILURES" >&2
  exit 1
fi
