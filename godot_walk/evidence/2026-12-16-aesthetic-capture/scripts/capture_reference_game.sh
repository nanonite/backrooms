#!/usr/bin/env bash
# #417 reference-game capture on the private #414 virtual display.
#
# NEVER run directly on the operator display.  Run through the committed
# wrapper, which discards DISPLAY, enforces the #346 guard and provides a
# private Xvfb >= :90:
#
#   godot_walk/scripts/virtual_display.sh --backend xvfb --resolution 1280x720 \
#     --guard-out <evidence>/provenance/guard_fugue.json \
#     --record <evidence>/provenance/virtual_display_fugue.json \
#     --log-dir <runtime>/logs -- \
#     godot_walk/evidence/2026-12-16-aesthetic-capture/scripts/capture_reference_game.sh \
#     <runtime-out-dir> <duration-seconds>
#
# Records the private X display with ffmpeg x11grab (runtime only, never
# committed), drives the game with xdotool on that private display, and writes
# logs, metadata and an input log beside the recording.  Game binaries stay
# read-only and runtime-only; no frame or asset is copied into the repository.
set -u

OUT="${1:?usage: capture_reference_game.sh <runtime-out-dir> <duration-seconds>}"
DURATION="${2:?usage: capture_reference_game.sh <runtime-out-dir> <duration-seconds>}"
REF_ROOT="${REFERENCE_GAME_ROOT:-/mnt/sharedOs/backrooms-track-a-runtime/reference-games}"
GAME_KEY="${REFERENCE_GAME_KEY:-fugue-in-void}"
FPS="${REFERENCE_CAPTURE_FPS:-10}"
RESOLUTION="${VIRTUAL_DISPLAY_RESOLUTION:-1280x720}"

case "$GAME_KEY" in
  fugue-in-void)
    GAME_DIR="$REF_ROOT/fugue-in-void/game/Fugue in Void (Linux)"
    BIN="./Fugue in Void.x86_64"
    CONFIG_TITLE="Fugue in Void Configuration"
    GAME_TITLE="^Fugue in Void$"
    ;;
  brutalism-prelude-on-stone)
    GAME_DIR="$REF_ROOT/brutalism-prelude-on-stone/game/BPOS-linux"
    BIN="./Brutalism_Prelude_on_Stone.x86"
    CONFIG_TITLE="Brutalism.*Configuration"
    GAME_TITLE="Brutalism"
    ;;
  *)
    echo "unknown REFERENCE_GAME_KEY=$GAME_KEY" >&2
    exit 2
    ;;
esac

if [ -z "${DISPLAY:-}" ] || [ "${VIRTUAL_DISPLAY_ACTIVE:-0}" != "1" ]; then
  echo "refusing: run only through godot_walk/scripts/virtual_display.sh" >&2
  exit 2
fi

mkdir -p "$OUT"
cd "$GAME_DIR" || exit 2
echo "private display=$DISPLAY game=$GAME_KEY resolution=$RESOLUTION fps=$FPS duration=$DURATION" | tee "$OUT/capture_meta.txt"
date -u +%Y-%m-%dT%H:%M:%SZ >> "$OUT/capture_meta.txt"

# Old Unity builds on this host are not marked executable in the unpacked copy;
# start them through the dynamic loader instead of chmod'ing the game folder.
if [ -x "$BIN" ]; then
  LAUNCH=("$BIN")
else
  if file -b "$BIN" | grep -q "32-bit"; then
    LAUNCH=(/lib/ld-linux.so.2 "$BIN")
  else
    LAUNCH=(/lib64/ld-linux-x86-64.so.2 "$BIN")
  fi
fi

ffmpeg -y -loglevel error -f x11grab -framerate "$FPS" \
  -video_size "$RESOLUTION" -i "$DISPLAY" -t "$DURATION" \
  -c:v libx264 -preset ultrafast -crf 22 -pix_fmt yuv420p \
  "$OUT/session.mp4" > "$OUT/ffmpeg.log" 2>&1 &
FF_PID=$!

"${LAUNCH[@]}" -screen-width "${RESOLUTION%x*}" -screen-height "${RESOLUTION#*x}" \
  -screen-fullscreen 0 -logFile "$OUT/game.log" > "$OUT/stdout.log" 2>&1 &
GAME_PID=$!

cleanup() {
  if kill -0 "$GAME_PID" 2>/dev/null; then
    kill "$GAME_PID" 2>/dev/null || true
    wait "$GAME_PID" 2>/dev/null || true
  fi
  if kill -0 "$FF_PID" 2>/dev/null; then
    wait "$FF_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT

for _ in $(seq 1 80); do
  CONFIG_WIN="$(xdotool search --name "$CONFIG_TITLE" 2>/dev/null | head -1)"
  [ -n "$CONFIG_WIN" ] && break
  sleep 0.5
done
if [ -n "${CONFIG_WIN:-}" ]; then
  # The GTK Unity configuration dialog is taller than 720 px; shrink it so its
  # OK button is inside the private screen, then accept the defaults.
  xdotool windowsize "$CONFIG_WIN" 600 680
  sleep 1
  eval "$(xdotool getwindowgeometry --shell "$CONFIG_WIN")"
  xdotool mousemove $((X + 504)) $((Y + 659)) click 1
  echo "config_dialog_clicked=$CONFIG_WIN" >> "$OUT/capture_meta.txt"
fi

for _ in $(seq 1 240); do
  GAME_WIN="$(xdotool search --name "$GAME_TITLE" 2>/dev/null | head -1)"
  if [ -n "$GAME_WIN" ]; then break; fi
  sleep 0.5
done
echo "game_window=${GAME_WIN:-none}" >> "$OUT/capture_meta.txt"
STARTED=$SECONDS
sleep 2
if [ -n "${GAME_WIN:-}" ]; then
  xdotool windowfocus "$GAME_WIN" 2>/dev/null || true
  xdotool mousemove 640 360 2>/dev/null || true
fi

# Scripted play: W held for long walking stretches, periodic E/space/click
# interactions, gradual look sweeps with mouse and arrow keys.  Inputs sent
# during the long intro are ignored by the game; they start moving as soon as
# control is handed over.
step=0
while [ $((SECONDS - STARTED)) -lt "$DURATION" ]; do
  remaining=$((DURATION - (SECONDS - STARTED)))
  [ "$remaining" -le 0 ] && break
  slice=$((remaining < 20 ? remaining : 20))
  xdotool keydown w 2>/dev/null || true
  echo "$(date -u +%H:%M:%S) step=$step keydown w" >> "$OUT/input_log.txt"
  # Break the forward hold into 2 s slices with a gentle look sweep.
  for _ in $(seq 1 $((slice / 2))); do
    sleep 2
    [ $((SECONDS - STARTED)) -ge "$DURATION" ] && break
    dx=$(( (step % 2 == 0) ? 45 : -30 ))
    xdotool mousemove_relative -- "$dx" 0 2>/dev/null || true
  done
  xdotool keyup w 2>/dev/null || true
  [ $((SECONDS - STARTED)) -ge "$DURATION" ] && break
  xdotool key e 2>/dev/null || true
  xdotool key space 2>/dev/null || true
  xdotool click 1 2>/dev/null || true
  # Arrow-key turn as a fallback for engines that do not map relative mouse.
  if [ $((step % 3)) -eq 1 ]; then
    xdotool key --repeat 8 Right 2>/dev/null || true
  elif [ $((step % 3)) -eq 2 ]; then
    xdotool key --repeat 8 Left 2>/dev/null || true
  fi
  echo "$(date -u +%H:%M:%S) step=$step interact e/space/click" >> "$OUT/input_log.txt"
  step=$((step + 1))
  sleep 1
done

echo "capture_elapsed=$((SECONDS - STARTED))s steps=$step" >> "$OUT/capture_meta.txt"
cleanup
trap - EXIT
wait "$FF_PID" 2>/dev/null || true
ffprobe -v error -show_entries format=duration -show_entries stream=width,height,nb_frames,avg_frame_rate -of json "$OUT/session.mp4" > "$OUT/video_probe.json" 2>&1 || true
echo "CAPTURE_COMPLETE $OUT" >> "$OUT/capture_meta.txt"
