#!/usr/bin/env bash
# #409 P1 capture: serve the pilot world, join with a client on a headless X
# display and take screenshots with the client's own F12 key.
#
# #414: the capture runs through the runtime virtual-display helper in xvfb
# mode (private Xvfb >= :90 + Mesa llvmpipe CPU fallback).  No window can
# appear on the operator's display; the helper discards the caller's DISPLAY
# and enforces the #346 guard before starting.
#
# Run inside the flake dev shell (nix develop -c ./capture.sh).
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SELF="$(readlink -f "${BASH_SOURCE[0]}")"
cd "$HERE"
VD_HELPER="${VIRTUAL_DISPLAY_HELPER:-$HERE/../virtual-display/virtual_display.sh}"

mkdir -p screenshots logs
if [ "${VIRTUAL_DISPLAY_ACTIVE:-0}" != "1" ]; then
  [ -x "$VD_HELPER" ] || { echo "virtual-display helper missing: $VD_HELPER" >&2; exit 127; }
  exec "$VD_HELPER" --backend xvfb --resolution 1280x720 \
    --guard-out logs/guard_capture.json \
    --record logs/virtual_display_capture.json \
    --log-dir logs -- "$SELF" "$@"
fi

rm -f screenshots/luanti_*.png logs/serve.log logs/serve_stdout.log logs/client_stdout.log logs/capture_notes.txt

sed '/^pilot.mode = /d' config/pilot.conf > config/pilot_serve.conf
printf 'pilot.mode = serve\n' >> config/pilot_serve.conf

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
  --gameid backroomtest --logfile logs/serve.log \
  < /dev/null > logs/serve_stdout.log 2>&1 &
SERVER_PID=$!
sleep 6

nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits > logs/vram_before_client.txt || true

./src/bin/luanti --config config/client.conf --go --address 127.0.0.1 --port 31009 \
  --name pilot --password pilot > logs/client_stdout.log 2>&1 &
CLIENT_PID=$!

sleep 15
xwininfo -root -tree > logs/capture_notes.txt 2>&1 || true
xdotool mousemove 640 360 || true
sleep 2
# The serve-mode tour moves the player: spawn (+15 s capture), lattice (+30 s),
# mesh probe (+55 s). F12 is the client screenshot key; the root capture does
# not depend on key delivery.
import -window root screenshots/luanti_root_spawn.png || true
sleep 15
import -window root screenshots/luanti_root_lattice.png || true
xdotool key F12 || true
sleep 25
import -window root screenshots/luanti_root_mesh.png || true
xdotool key F5 || true
sleep 7
import -window root screenshots/luanti_root_mesh_debug.png || true
xdotool key F12 || true
sleep 4

nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits > logs/vram_after_client.txt || true

kill "$CLIENT_PID" 2>/dev/null || true
wait "$CLIENT_PID" 2>/dev/null || true
CLIENT_PID=""
kill "$SERVER_PID" 2>/dev/null || true
wait "$SERVER_PID" 2>/dev/null || true
SERVER_PID=""

ls -l screenshots/
