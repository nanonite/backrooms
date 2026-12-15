#!/usr/bin/env bash
# Issue #412 maze client, updated for #414 virtual displays.
# Starts the CPU maze server and one Luanti client through the runtime
# virtual-display helper (SDL offscreen + NVIDIA EGL surfaceless by default;
# MAZE_VD_BACKEND=xvfb selects the private Xvfb llvmpipe fallback).  No window
# is opened on the operator's display; the caller's DISPLAY is discarded.
# Run inside nix develop:
#   cd /mnt/sharedOs/backrooms-track-a-runtime/luanti
#   nix develop -c ./maze_walk.sh
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SELF="$(readlink -f "${BASH_SOURCE[0]}")"
cd "$HERE"
VD_HELPER="${VIRTUAL_DISPLAY_HELPER:-$HERE/../virtual-display/virtual_display.sh}"
BACKEND="${MAZE_VD_BACKEND:-offscreen-egl}"

mkdir -p logs screenshots/maze_operator

if [ ! -e host-glvnd-libs/libGLX.so.0 ] || [ ! -e host-x11-libs/libX11.so.6 ]; then
  ./prepare_host_libs.sh
fi

if [ "${VIRTUAL_DISPLAY_ACTIVE:-0}" != "1" ]; then
  [ -x "$VD_HELPER" ] || { echo "virtual-display helper missing: $VD_HELPER" >&2; exit 127; }
  exec "$VD_HELPER" --backend "$BACKEND" --resolution 1280x720 \
    --guard-out logs/operator_guard.json \
    --record logs/virtual_display_maze_walk.json \
    --log-dir logs -- "$SELF" "$@"
fi

SERVER_PID=""
cleanup() {
  if [ -n "$SERVER_PID" ] && kill -0 "$SERVER_PID" 2>/dev/null; then
    kill "$SERVER_PID" 2>/dev/null || true
    wait "$SERVER_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT

./src/bin/luantiserver --config config/maze_operator.conf --world worlds/maze \
  --gameid backroomtest --logfile logs/operator_server.log \
  < /dev/null > logs/operator_server_stdout.log 2>&1 &
SERVER_PID=$!

for _ in $(seq 1 60); do
  if grep -q "\[maze:place\]" logs/operator_server.log 2>/dev/null; then
    break
  fi
  sleep 0.5
done

./src/bin/luanti --config config/maze_client_operator.conf --go \
  --address 127.0.0.1 --port 31011 --name operator --password operator --verbose
