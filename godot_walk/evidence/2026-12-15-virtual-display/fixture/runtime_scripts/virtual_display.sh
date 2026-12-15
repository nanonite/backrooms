#!/usr/bin/env bash
# #414 single virtual-display helper.
#
# Starts an isolated private display (or a headless offscreen EGL context) and
# runs one command inside it.  It never reads, selects, exports or connects to
# the operator's display (:1 / :0): the caller's DISPLAY is discarded, the
# child gets only a private high-numbered Xvfb display or no DISPLAY at all.
#
# Backends:
#   xvfb          private Xvfb on a free high display (>= :90), Mesa llvmpipe
#                 GL/EGL; Godot Vulkan still works through the private Xvfb
#                 display and picks the NVIDIA ICD (GPU guard enforced).
#   offscreen-egl SDL2/3 offscreen video driver + NVIDIA EGL surfaceless
#                 (no X server, no window); the working Luanti GPU path.
#
# Option (a), a non-root headless NVIDIA Xorg, was evaluated and is rejected
# by the host's Xorg.wrap ("Only console users are allowed to run the X
# server"); it needs root or a system Xwrapper.config change, so it is not
# implemented here.  The CPU fallback is xvfb + Mesa llvmpipe.
#
# #346 guard: guard_precheck.py runs before every backend and aborts on failure
# (free VRAM >= 8 GiB, RAM including reclaimable ARC >= 32 GiB, <= 1 own GPU
# process).  The guard is never overridden.
#
# Usage:
#   virtual_display.sh [--backend xvfb|offscreen-egl] [--resolution WxH]
#                      [--display-number N] [--guard-out FILE]
#                      [--record FILE] [--log-dir DIR] -- COMMAND [ARGS...]
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUNTIME_ROOT="$(cd "$HERE/.." && pwd)"
LUANTI_DIR="${LUANTI_DIR:-$RUNTIME_ROOT/luanti}"
GUARD_SCRIPT="${GUARD_PRECHECK:-$LUANTI_DIR/guard_precheck.py}"
BACKEND="${VIRTUAL_DISPLAY_BACKEND:-xvfb}"
RESOLUTION="${VIRTUAL_DISPLAY_RESOLUTION:-1280x720}"
DISPLAY_NUMBER=""
GUARD_OUT=""
RECORD=""
LOG_DIR="${VIRTUAL_DISPLAY_LOG_DIR:-$HERE/logs}"
NVIDIA_EGL_VENDOR="/usr/share/glvnd/egl_vendor.d/10_nvidia.json"
GPU_LIBS="${VIRTUAL_DISPLAY_GPU_LIBS:-$LUANTI_DIR/host-glvnd-libs:$LUANTI_DIR/host-x11-libs:/usr/local/cuda-12.4/lib64}"

XVFB_PID=""
XVFB_DISPLAY=""
XVFB_AUTH=""
TMP_DIR=""
STARTED_AT=""
FINISHED_AT=""
EXIT_STATUS=0
GUARD_STATUS="not-run"

die() {
  printf 'virtual-display: ERROR: %s\n' "$*" >&2
  exit 2
}

usage() {
  sed -n '/^# Usage:/,/^set -euo pipefail/p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//' | sed '$d'
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --backend) [ "$#" -ge 2 ] || die "--backend needs a value"; BACKEND="$2"; shift 2 ;;
    --backend=*) BACKEND="${1#*=}"; shift ;;
    --resolution) [ "$#" -ge 2 ] || die "--resolution needs a value"; RESOLUTION="$2"; shift 2 ;;
    --resolution=*) RESOLUTION="${1#*=}"; shift ;;
    --display-number) [ "$#" -ge 2 ] || die "--display-number needs a value"; DISPLAY_NUMBER="$2"; shift 2 ;;
    --display-number=*) DISPLAY_NUMBER="${1#*=}"; shift ;;
    --guard-out) [ "$#" -ge 2 ] || die "--guard-out needs a value"; GUARD_OUT="$2"; shift 2 ;;
    --guard-out=*) GUARD_OUT="${1#*=}"; shift ;;
    --record) [ "$#" -ge 2 ] || die "--record needs a value"; RECORD="$2"; shift 2 ;;
    --record=*) RECORD="${1#*=}"; shift ;;
    --log-dir) [ "$#" -ge 2 ] || die "--log-dir needs a value"; LOG_DIR="$2"; shift 2 ;;
    --log-dir=*) LOG_DIR="${1#*=}"; shift ;;
    --help|-h) usage; exit 0 ;;
    --) shift; break ;;
    -*) die "unknown option $1" ;;
    *) break ;;
  esac
done

[ "$#" -gt 0 ] || die "no command given (use -- COMMAND [ARGS...])"

case "$RESOLUTION" in
  [0-9]*x[0-9]*) ;;
  *) die "resolution must be WIDTHxHEIGHT, got '$RESOLUTION'" ;;
esac

# Refuse to select the operator's display or any low display number.
if [ -n "$DISPLAY_NUMBER" ]; then
  case "$DISPLAY_NUMBER" in
    :*) DISPLAY_NUMBER="${DISPLAY_NUMBER#:}" ;;
  esac
  case "$DISPLAY_NUMBER" in
    ''|*[!0-9]*) die "display number must be numeric: '$DISPLAY_NUMBER'" ;;
  esac
  if [ "$DISPLAY_NUMBER" -lt 90 ]; then
    die "refusing display :$DISPLAY_NUMBER; only private displays >= :90 are allowed"
  fi
fi

mkdir -p "$LOG_DIR"
LOG_DIR="$(cd "$LOG_DIR" && pwd)"
if [ -z "$GUARD_OUT" ]; then
  GUARD_OUT="$LOG_DIR/guard_$$.json"
fi
mkdir -p "$(dirname "$GUARD_OUT")"

# #346 guard: mandatory for every backend; never override.
[ -f "$GUARD_SCRIPT" ] || die "guard precheck not found: $GUARD_SCRIPT"
STARTED_AT="$(python3 -c 'import datetime; print(datetime.datetime.now(datetime.timezone.utc).isoformat())')"
set +e
python3 "$GUARD_SCRIPT" --out "$GUARD_OUT" --applies-to "virtual-display #414 ($BACKEND)"
GUARD_RC=$?
set -e
if [ "$GUARD_RC" -ne 0 ]; then
  GUARD_STATUS="failed"
  printf 'virtual-display: ERROR: #346 guard failed; stopping without starting %s (record: %s)\n' "$BACKEND" "$GUARD_OUT" >&2
  exit 1
fi
GUARD_STATUS="ok"

write_record() {
  FINISHED_AT="$(python3 -c 'import datetime; print(datetime.datetime.now(datetime.timezone.utc).isoformat())')"
  [ -n "$RECORD" ] || return 0
  mkdir -p "$(dirname "$RECORD")"
  VD_RECORD_BACKEND="$BACKEND" \
  VD_RECORD_DISPLAY="${XVFB_DISPLAY:-}" \
  VD_RECORD_RESOLUTION="$RESOLUTION" \
  VD_RECORD_XVFB_PID="${XVFB_PID:-}" \
  VD_RECORD_GUARD="$GUARD_OUT" \
  VD_RECORD_GUARD_STATUS="$GUARD_STATUS" \
  VD_RECORD_STARTED="$STARTED_AT" \
  VD_RECORD_FINISHED="$FINISHED_AT" \
  VD_RECORD_EXIT="$EXIT_STATUS" \
  VD_RECORD_COMMAND="$*" \
  python3 - "$RECORD" <<'PY'
import json, os, sys
payload = {
    "issue": 414,
    "backend": os.environ["VD_RECORD_BACKEND"],
    "display": os.environ["VD_RECORD_DISPLAY"] or None,
    "resolution": os.environ["VD_RECORD_RESOLUTION"],
    "xvfb_pid": int(os.environ["VD_RECORD_XVFB_PID"]) if os.environ["VD_RECORD_XVFB_PID"] else None,
    "guard_out": os.environ["VD_RECORD_GUARD"],
    "guard_status": os.environ["VD_RECORD_GUARD_STATUS"],
    "started_at": os.environ["VD_RECORD_STARTED"],
    "finished_at": os.environ["VD_RECORD_FINISHED"],
    "exit_code": int(os.environ["VD_RECORD_EXIT"]),
    "command": os.environ["VD_RECORD_COMMAND"],
}
with open(sys.argv[1], "w", encoding="utf-8") as handle:
    json.dump(payload, handle, indent=2, sort_keys=True)
    handle.write("\n")
PY
}

cleanup() {
  if [ -n "$XVFB_PID" ] && kill -0 "$XVFB_PID" 2>/dev/null; then
    kill "$XVFB_PID" 2>/dev/null || true
    wait "$XVFB_PID" 2>/dev/null || true
  fi
  XVFB_PID=""
  if [ -n "$TMP_DIR" ] && [ -d "$TMP_DIR" ]; then
    rm -rf -- "$TMP_DIR"
  fi
  TMP_DIR=""
}

on_signal() {
  EXIT_STATUS=130
  exit 130
}

trap cleanup EXIT
trap on_signal INT TERM

# Discard any operator display environment before setting up our own.
unset DISPLAY XAUTHORITY WAYLAND_DISPLAY || true
unset LIBGL_ALWAYS_SOFTWARE GALLIUM_DRIVER SDL_VIDEO_X11_FORCE_EGL || true
unset __GLX_VENDOR_LIBRARY_NAME __EGL_VENDOR_LIBRARY_FILENAMES EGL_PLATFORM || true
unset SDL_VIDEODRIVER || true

prepend_gpu_libs() {
  local added="" entry
  local old="${LD_LIBRARY_PATH:-}"
  local IFS=:
  for entry in $GPU_LIBS; do
    if [ -d "$entry" ]; then
      added="${added:+$added:}$entry"
    fi
  done
  unset IFS
  if [ -n "$added" ]; then
    LD_LIBRARY_PATH="${added}${old:+:$old}"
  else
    LD_LIBRARY_PATH="$old"
  fi
  export LD_LIBRARY_PATH
}

start_xvfb() {
  local width="${RESOLUTION%x*}"
  local height="${RESOLUTION#*x}"
  command -v Xvfb >/dev/null 2>&1 || die "Xvfb not found on PATH"
  TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/virtual-display.XXXXXX")"
  XVFB_AUTH="$TMP_DIR/xauthority"
  local cookie
  cookie="$(od -An -N16 -tx1 /dev/urandom | tr -d ' \n')"
  if ! command -v xauth >/dev/null 2>&1; then
    XVFB_AUTH=""
  fi

  local attempt n
  for attempt in 1 2 3 4 5; do
    if [ -z "$DISPLAY_NUMBER" ]; then
      for n in $(seq 90 199); do
        if [ ! -e "/tmp/.X${n}-lock" ] && [ ! -e "/tmp/.X11-unix/X${n}" ]; then
          DISPLAY_NUMBER="$n"
          break
        fi
      done
    fi
    [ -n "$DISPLAY_NUMBER" ] || die "no free private display number in :90-:199"
    if [ -n "$XVFB_AUTH" ]; then
      xauth -f "$XVFB_AUTH" add ":$DISPLAY_NUMBER" . "$cookie" >/dev/null 2>&1 \
        || die "xauth failed to create private authorization"
    fi
    local auth_args=()
    if [ -n "$XVFB_AUTH" ]; then
      auth_args=(-auth "$XVFB_AUTH")
    fi
    /usr/bin/Xvfb ":$DISPLAY_NUMBER" -screen 0 "${width}x${height}x24" \
      +extension GLX +extension RANDR +render -nolisten tcp "${auth_args[@]}" \
      > "$LOG_DIR/xvfb-${DISPLAY_NUMBER}.log" 2>&1 &
    XVFB_PID=$!
    XVFB_DISPLAY=":$DISPLAY_NUMBER"

    local ready=0 tick
    for tick in $(seq 1 50); do
      if ! kill -0 "$XVFB_PID" 2>/dev/null; then
        break
      fi
      if [ -S "/tmp/.X11-unix/X${DISPLAY_NUMBER}" ]; then
        if DISPLAY="$XVFB_DISPLAY" XAUTHORITY="${XVFB_AUTH:-/dev/null}" \
          xdpyinfo >/dev/null 2>&1; then
          ready=1
          break
        fi
      fi
      sleep 0.1
    done
    if [ "$ready" -eq 1 ]; then
      return 0
    fi
    if kill -0 "$XVFB_PID" 2>/dev/null; then
      kill "$XVFB_PID" 2>/dev/null || true
      wait "$XVFB_PID" 2>/dev/null || true
    fi
    XVFB_PID=""
    XVFB_DISPLAY=""
    die "private Xvfb failed to start on :$DISPLAY_NUMBER (see $LOG_DIR/xvfb-${DISPLAY_NUMBER}.log)"
  done
  die "could not start private Xvfb on a free display"
}

case "$BACKEND" in
  xvfb)
    start_xvfb
    export DISPLAY="$XVFB_DISPLAY"
    if [ -n "$XVFB_AUTH" ]; then
      export XAUTHORITY="$XVFB_AUTH"
    fi
    # CPU fallback GL/EGL on Xvfb; Vulkan uses the NVIDIA ICD by default.
    export LIBGL_ALWAYS_SOFTWARE=1
    export GALLIUM_DRIVER=llvmpipe
    export SDL_VIDEO_X11_FORCE_EGL=1
    MESA_VENDOR=""
    for candidate in /nix/store/*-mesa-25*/share/glvnd/egl_vendor.d/50_mesa.json \
                     /usr/share/glvnd/egl_vendor.d/50_mesa.json; do
      if [ -f "$candidate" ]; then
        MESA_VENDOR="$candidate"
        break
      fi
    done
    if [ -n "$MESA_VENDOR" ]; then
      export __EGL_VENDOR_LIBRARY_FILENAMES="$MESA_VENDOR"
    fi
    ;;
  offscreen-egl)
    if [ -n "$DISPLAY_NUMBER" ]; then
      die "offscreen-egl starts no X display; do not pass --display-number"
    fi
    [ -f "$NVIDIA_EGL_VENDOR" ] || die "NVIDIA EGL vendor file not found: $NVIDIA_EGL_VENDOR"
    prepend_gpu_libs
    export __GLX_VENDOR_LIBRARY_NAME=nvidia
    export __EGL_VENDOR_LIBRARY_FILENAMES="$NVIDIA_EGL_VENDOR"
    export EGL_PLATFORM=surfaceless
    export SDL_VIDEODRIVER=offscreen
    ;;
  xorg|nvidia-xorg)
    die "headless non-root NVIDIA Xorg was evaluated and rejected (Xorg.wrap requires a console user/root); use xvfb or offscreen-egl"
    ;;
  *)
    die "unknown backend '$BACKEND' (expected xvfb or offscreen-egl)"
    ;;
esac

export VIRTUAL_DISPLAY_ACTIVE=1
export VIRTUAL_DISPLAY_BACKEND="$BACKEND"
export VIRTUAL_DISPLAY_GUARD_RECORD="$GUARD_OUT"
if [ -n "${XVFB_DISPLAY:-}" ]; then
  printf 'virtual-display: backend=%s display=%s guard=ok record=%s\n' "$BACKEND" "$XVFB_DISPLAY" "$GUARD_OUT" >&2
else
  printf 'virtual-display: backend=%s display=none guard=ok record=%s\n' "$BACKEND" "$GUARD_OUT" >&2
fi

set +e
"$@"
EXIT_STATUS=$?
set -e
write_record "$@"
exit "$EXIT_STATUS"
