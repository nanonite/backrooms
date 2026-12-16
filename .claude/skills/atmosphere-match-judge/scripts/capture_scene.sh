#!/usr/bin/env bash
# Capture a demo scene for atmosphere-match-judge on a private virtual display.
#
# This is the ONLY capture entry point of the skill. It delegates to the
# committed #414 wrapper godot_walk/scripts/virtual_display.sh, which discards
# the caller's display, runs the numeric #346 guard and supplies a private
# Xvfb (>= :90) or offscreen EGL context. It never targets the operator display
# and never overrides, bypasses or edits the guard.
#
# Usage:
#   capture_scene.sh --backend xvfb|offscreen-egl --resolution WxH \
#       --guard-out FILE --record FILE --log-dir DIR --frames-out DIR \
#       -- CAPTURE_COMMAND [ARGS...]
#
# The capture command must write its own rendered frames (PNG/JPG) into the
# directory exported as ATMOSPHERE_JUDGE_FRAMES_OUT (also given as
# --frames-out). If the guard refuses, the wrapper records the refusal and
# exits non-zero; wait and re-check a few times, keep each refusal record, then
# stop and report rather than overriding.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../../.." && pwd)"
WRAPPER="$REPO_ROOT/godot_walk/scripts/virtual_display.sh"

BACKEND="xvfb"
RESOLUTION="1280x720"
GUARD_OUT=""
RECORD=""
LOG_DIR=""
FRAMES_OUT=""

usage() {
  sed -n '/^# Usage:/,/^# The capture command/p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

die() {
  printf 'capture_scene: ERROR: %s\n' "$*" >&2
  exit 2
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --backend) [ "$#" -ge 2 ] || die "--backend needs a value"; BACKEND="$2"; shift 2 ;;
    --backend=*) BACKEND="${1#*=}"; shift ;;
    --resolution) [ "$#" -ge 2 ] || die "--resolution needs a value"; RESOLUTION="$2"; shift 2 ;;
    --resolution=*) RESOLUTION="${1#*=}"; shift ;;
    --guard-out) [ "$#" -ge 2 ] || die "--guard-out needs a value"; GUARD_OUT="$2"; shift 2 ;;
    --guard-out=*) GUARD_OUT="${1#*=}"; shift ;;
    --record) [ "$#" -ge 2 ] || die "--record needs a value"; RECORD="$2"; shift 2 ;;
    --record=*) RECORD="${1#*=}"; shift ;;
    --log-dir) [ "$#" -ge 2 ] || die "--log-dir needs a value"; LOG_DIR="$2"; shift 2 ;;
    --log-dir=*) LOG_DIR="${1#*=}"; shift ;;
    --frames-out) [ "$#" -ge 2 ] || die "--frames-out needs a value"; FRAMES_OUT="$2"; shift 2 ;;
    --frames-out=*) FRAMES_OUT="${1#*=}"; shift ;;
    --help|-h) usage; exit 0 ;;
    --) shift; break ;;
    -*) die "unknown option $1" ;;
    *) break ;;
  esac
done

[ "$#" -gt 0 ] || die "no capture command given (use -- CAPTURE_COMMAND [ARGS...])"
[ -n "$GUARD_OUT" ] || die "--guard-out FILE is required (guard record kept per run)"
[ -n "$RECORD" ] || die "--record FILE is required (virtual-display record kept per run)"
[ -n "$LOG_DIR" ] || die "--log-dir DIR is required"
[ -n "$FRAMES_OUT" ] || die "--frames-out DIR is required"
[ "$BACKEND" = "xvfb" ] || [ "$BACKEND" = "offscreen-egl" ] \
  || die "--backend must be xvfb or offscreen-egl"
[ -x "$WRAPPER" ] || die "virtual-display wrapper not executable: $WRAPPER"

if [ "${OPERATOR_WINDOW:-0}" = "1" ]; then
  die "agent capture must not use OPERATOR_WINDOW=1; that path is for the operator"
fi

for arg in "$@"; do
  case "$arg" in
    *"DISPLAY"*":1"*) die "refusing capture command containing an operator display argument" ;;
  esac
done

mkdir -p "$FRAMES_OUT" "$LOG_DIR"
export ATMOSPHERE_JUDGE_FRAMES_OUT="$FRAMES_OUT"

# The committed wrapper discards inherited display variables itself; unset
# them here as well so no capture command can accidentally see an ambient one.
unset DISPLAY XAUTHORITY WAYLAND_DISPLAY

set +e
"$WRAPPER" --backend "$BACKEND" --resolution "$RESOLUTION" \
  --guard-out "$GUARD_OUT" --record "$RECORD" --log-dir "$LOG_DIR" \
  -- "$@"
rc=$?
set -e
if [ "$rc" -ne 0 ]; then
  printf 'capture_scene: wrapper exited %s (guard/display records kept)\n' "$rc" >&2
  exit "$rc"
fi

frame_count="$(find "$FRAMES_OUT" -maxdepth 1 -type f \
  \( -name '*.png' -o -name '*.jpg' -o -name '*.jpeg' -o -name '*.webp' \) | wc -l)"
if [ "$frame_count" -eq 0 ]; then
  printf 'capture_scene: ERROR: no PNG/JPG frames found in %s\n' "$FRAMES_OUT" >&2
  exit 3
fi
printf 'capture_scene: captured %s frames into %s\n' "$frame_count" "$FRAMES_OUT"
