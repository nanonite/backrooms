#!/usr/bin/env bash
# #417 Luanti node-tile palette before/after capture on the private display.
#
# Run only through the committed #414 wrapper (private Xvfb, never the
# operator display):
#   godot_walk/scripts/virtual_display.sh --backend xvfb --resolution 1280x720 \
#     --guard-out <evidence>/provenance/guard_luanti_<label>.json \
#     --record <evidence>/provenance/virtual_display_luanti_<label>.json \
#     --log-dir <runtime>/logs -- \
#     godot_walk/evidence/2026-12-16-aesthetic-capture/scripts/capture_luanti_palette.sh \
#     <before|after> <posix-profile-json> <runtime-work-dir>
set -u

LABEL="${1:?usage: capture_luanti_palette.sh <before|after> <profile-json> <runtime-work-dir>}"
PROFILE="${2:?usage: capture_luanti_palette.sh <before|after> <profile-json> <runtime-work-dir>}"
WORK="${3:?usage: capture_luanti_palette.sh <before|after> <profile-json> <runtime-work-dir>}"
RUNTIME="${LUANTI_RUNTIME:-/mnt/sharedOs/backrooms-track-a-runtime/luanti}"
REPO="/mnt/sharedOs/backrooms-workspace"
PORT=31010

if [ -z "${DISPLAY:-}" ] || [ "${VIRTUAL_DISPLAY_ACTIVE:-0}" != "1" ]; then
  echo "refusing: run only through godot_walk/scripts/virtual_display.sh" >&2
  exit 2
fi
case "$LABEL" in before|after) ;; *) echo "label must be before or after" >&2; exit 2 ;; esac

mkdir -p "$WORK/shots_$LABEL" "$WORK/logs"
cd "$RUNTIME" || exit 2
WORLD="worlds/aesthetic_capture_${LABEL}"
rm -rf "$RUNTIME/$WORLD"
cp -a "$RUNTIME/worlds/voxel_hall_v2_1m" "$RUNTIME/$WORLD"
if [ "$LABEL" = "after" ]; then
  python3 "$REPO/godot_walk/scripts/aesthetic_luanti_palette.py" \
    --profile "$PROFILE" \
    --palette "$RUNTIME/mods/hall_v2_1m/textures/voxel_palette.png" \
    --out-png "$WORK/filtered_voxel_palette.png" \
    --out-json "$WORK/palette_mapping.json" || exit 2
  cp "$WORK/filtered_voxel_palette.png" \
    "$RUNTIME/$WORLD/worldmods/luanti_voxel/textures/voxel_palette.png"
fi

CONF="$WORK/logs/${LABEL}_client.conf"
sed -e "s#^screenshot_path = .*#screenshot_path = ${WORK}/shots_${LABEL}#" \
    -e "s#^screenshots_path = .*#screenshots_path = ${WORK}/shots_${LABEL}#" \
    config/voxel_client.conf > "$CONF"
SERVER_LOG="$WORK/logs/${LABEL}_server.log"
CLIENT_LOG="$WORK/logs/${LABEL}_client.log"
SERVER_PID=""
CLIENT_PID=""
cleanup() {
  [ -n "$CLIENT_PID" ] && kill "$CLIENT_PID" 2>/dev/null || true
  [ -n "$SERVER_PID" ] && kill "$SERVER_PID" 2>/dev/null || true
  sleep 0.5
  [ -n "$CLIENT_PID" ] && wait "$CLIENT_PID" 2>/dev/null || true
  [ -n "$SERVER_PID" ] && wait "$SERVER_PID" 2>/dev/null || true
}
trap cleanup EXIT

./src/bin/luantiserver --config config/voxel_serve.conf --world "$WORLD" \
  --gameid backroomtest --logfile "$SERVER_LOG" < /dev/null \
  > "$WORK/logs/${LABEL}_server_stdout.log" 2>&1 &
SERVER_PID=$!
for _ in $(seq 1 120); do
  grep -q "\[voxel:serve\] ready" "$SERVER_LOG" 2>/dev/null && break
  sleep 0.25
done

./src/bin/luanti --config "$CONF" --go --address 127.0.0.1 --port "$PORT" \
  --name voxel --password voxel --verbose > "$CLIENT_LOG" 2>&1 &
CLIENT_PID=$!
for _ in $(seq 1 240); do
  grep -q "\[voxel:join\] player" "$SERVER_LOG" 2>/dev/null && break
  sleep 0.25
done
sleep 1.5
xdotool mousemove 640 360 2>/dev/null || true

capture_pose() {
  local view_id="$1" output="$2"
  for _ in $(seq 1 160); do
    grep -q "\[voxel:view\] start id=${view_id} " "$SERVER_LOG" 2>/dev/null && break
    sleep 0.2
  done
  sleep 1.4
  ffmpeg -y -loglevel error -f x11grab -video_size 1280x720 -i "$DISPLAY" \
    -frames:v 1 "$output"
  echo "captured $view_id -> $output" >> "$WORK/logs/${LABEL}_capture_meta.txt"
}

capture_pose "spawn_up_hall" "$WORK/shots_${LABEL}/spawn_up_hall.png"
capture_pose "walk_01_forward" "$WORK/shots_${LABEL}/walk_01_forward.png"

grep -E 'Irrlicht: (Using renderer|Renderer):' "$CLIENT_LOG" \
  > "$WORK/logs/${LABEL}_renderer.txt" 2>/dev/null || true
ls -l "$WORK/shots_${LABEL}"
