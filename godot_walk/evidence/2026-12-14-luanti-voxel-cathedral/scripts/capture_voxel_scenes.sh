#!/usr/bin/env bash
# Issue #410: capture the voxel worlds at 1280x720 on Xvfb + Mesa llvmpipe.
# Run inside the runtime flake dev shell:
#   cd /mnt/sharedOs/backrooms-track-a-runtime/luanti
#   nix develop -c bash /mnt/sharedOs/backrooms-workspace/godot_walk/evidence/2026-12-14-luanti-voxel-cathedral/scripts/capture_voxel_scenes.sh
# No GPU device is used; VRAM is sampled before/after to prove it.
set -euo pipefail

RUNTIME="${RUNTIME:-/mnt/sharedOs/backrooms-track-a-runtime/luanti}"
SCENES="${SCENES:-cathedral_1m cathedral_05m cathedral_025m hall_v2_1m hall_v2_05m hall_v2_025m}"
DISPLAY_NUMBER="${DISPLAY_NUMBER:-:158}"
cd "$RUNTIME"
mkdir -p screenshots/voxel logs

MESA_DIR="$(ls -d /nix/store/*-mesa-25*/ | head -1)"
export SDL_VIDEO_X11_FORCE_EGL=1
export __EGL_VENDOR_LIBRARY_FILENAMES="$MESA_DIR/share/glvnd/egl_vendor.d/50_mesa.json"
export LIBGL_ALWAYS_SOFTWARE=1
export GALLIUM_DRIVER=llvmpipe

/usr/bin/Xvfb "$DISPLAY_NUMBER" -screen 0 1280x720x24 +extension GLX +render \
  -nolisten tcp > logs/voxel_xvfb.log 2>&1 &
XVFB_PID=$!
sleep 3
export DISPLAY="$DISPLAY_NUMBER"

nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits > logs/voxel_vram_before.txt || true

wait_for_log() {
  local logfile="$1"
  local pattern="$2"
  local seconds="$3"
  local deadline=$((SECONDS + seconds))
  while (( SECONDS < deadline )); do
    if [[ -f "$logfile" ]] && grep -q "$pattern" "$logfile"; then
      return 0
    fi
    sleep 0.5
  done
  echo "timeout waiting for '$pattern' in $logfile" >&2
  return 1
}

focus_game() {
  xdotool mousemove 640 360 2>/dev/null || true
  local window
  window="$(xdotool search --class luanti 2>/dev/null | head -1 || true)"
  if [[ -n "$window" ]]; then
    xdotool windowfocus "$window" 2>/dev/null || true
  fi
}

cleanup_scene() {
  if [[ -n "${CLIENT_PID:-}" ]]; then
    kill "$CLIENT_PID" 2>/dev/null || true
  fi
  if [[ -n "${SERVER_PID:-}" ]]; then
    kill "$SERVER_PID" 2>/dev/null || true
  fi
  pkill -f "worlds/voxel_${CURRENT_SCENE}" 2>/dev/null || true
  sleep 2
}

for scene in $SCENES; do
  CURRENT_SCENE="$scene"
  CLIENT_PID=""
  SERVER_PID=""
  world="worlds/voxel_$scene"
  serve_log="logs/serve_${scene}.log"
  client_log="logs/client_${scene}_stdout.log"
  rm -f "$serve_log" "logs/serve_${scene}_stdout.log" "$client_log"
  rm -f "screenshots/voxel/${scene}"*.png

  ./src/bin/luantiserver --config config/voxel_serve.conf \
    --world "$world" --gameid backroomtest --logfile "$serve_log" \
    < /dev/null > "logs/serve_${scene}_stdout.log" 2>&1 &
  SERVER_PID=$!
  wait_for_log "$serve_log" "\[voxel:serve\] ready" 45

  ./src/bin/luanti --config config/voxel_client.conf --go \
    --address 127.0.0.1 --port 31010 --name voxel --password voxel \
    > "$client_log" 2>&1 &
  CLIENT_PID=$!

  # Hide the HUD/hand/chat for a clean geometry capture (F1); F5 debug still
  # draws its own text independently of the HUD flag.
  wait_for_log "$serve_log" "\[voxel:join\] player" 45
  sleep 2
  focus_game
  xdotool key F1 || true
  xdotool key F2 || true
  sleep 0.5

  # View 1 (clean).
  wait_for_log "$serve_log" "\[voxel:view\] start id=.* index=1" 45
  sleep 3
  focus_game
  sleep 0.5
  import -window root "screenshots/voxel/${scene}_view1.png"

  # View 2 (clean), then F5 for the single basic debug overlay with FPS.
  wait_for_log "$serve_log" "\[voxel:view\] start id=.* index=2" 30
  sleep 3
  focus_game
  sleep 0.5
  import -window root "screenshots/voxel/${scene}_view2.png"
  xdotool key F5 || true
  sleep 1.5
  import -window root "screenshots/voxel/${scene}_debug_fps.png"
  xdotool key F5 || true

  # Short real walk (hold W) after the tour; the mod logs positions.
  wait_for_log "$serve_log" "\[voxel:walk\] start" 30
  sleep 0.2
  focus_game
  xdotool keydown w || true
  sleep 2.0
  xdotool keyup w || true
  sleep 5.5
  import -window root "screenshots/voxel/${scene}_walk_end.png"

  cleanup_scene
  echo "== $scene captured"
  grep -E "\[voxel:serve\]|\[voxel:view\]|\[voxel:walk\]" "$serve_log" | tail -22
done

nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits > logs/voxel_vram_after.txt || true
kill "$XVFB_PID" 2>/dev/null || true
ls -l screenshots/voxel/
