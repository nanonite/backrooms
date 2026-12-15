#!/usr/bin/env bash
# Committed wrapper for the #414 virtual-display helper.
#
# Every agent GUI/render/capture command runs through this wrapper so no
# window can appear on the operator's display.  The actual helper lives in the
# runtime directory required by the issue:
#   /mnt/sharedOs/backrooms-track-a-runtime/virtual-display/virtual_display.sh
#
# Usage:
#   godot_walk/scripts/virtual_display.sh [--backend xvfb|offscreen-egl]
#       [--resolution WxH] [--guard-out FILE] [--record FILE]
#       [--log-dir DIR] -- COMMAND [ARGS...]
set -euo pipefail

HELPER="${VIRTUAL_DISPLAY_HELPER:-/mnt/sharedOs/backrooms-track-a-runtime/virtual-display/virtual_display.sh}"

if [ ! -x "$HELPER" ]; then
  echo "ERROR: virtual-display helper not found or not executable: $HELPER" >&2
  echo "Set VIRTUAL_DISPLAY_HELPER or restore the runtime helper." >&2
  exit 127
fi

exec "$HELPER" "$@"
