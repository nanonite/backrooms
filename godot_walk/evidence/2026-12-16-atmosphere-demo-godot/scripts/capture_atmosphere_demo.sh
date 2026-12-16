#!/usr/bin/env bash
# Issue #419: capture the Godot PSX atmosphere demo on the private display.
#
# Never runs on the operator display. Invoke through the committed wrapper:
#   godot_walk/scripts/virtual_display.sh --backend xvfb --resolution 1280x720 \
#     --guard-out <guard.json> --record <record.json> --log-dir <dir> -- \
#     bash capture_atmosphere_demo.sh <tag> <runtime_out_dir>
# Godot uses Vulkan on the private Xvfb display, enforced by the wrapper's #346
# guard. Audio is routed through the Dummy driver for deterministic capture;
# the Godot audio buses and streams still initialize and update.
set -euo pipefail

TAG="${1:?usage: capture_atmosphere_demo.sh <tag> <runtime_out_dir>}"
OUT_DIR="${2:?usage: capture_atmosphere_demo.sh <tag> <runtime_out_dir>}"
REPO="${REPO:-/mnt/sharedOs/backrooms-workspace}"
EVIDENCE="${EVIDENCE:-$REPO/godot_walk/evidence/2026-12-16-atmosphere-demo-godot}"

if [ "${VIRTUAL_DISPLAY_ACTIVE:-0}" != "1" ]; then
  echo "refusing: run only through godot_walk/scripts/virtual_display.sh" >&2
  exit 2
fi

mkdir -p "$OUT_DIR"
cd "$REPO"
godot4 --path godot_walk --rendering-driver vulkan --resolution 1280x720 \
  --audio-driver Dummy --disable-vsync \
  --script "res://evidence/2026-12-16-atmosphere-demo-godot/scripts/capture_atmosphere_demo_godot.gd" \
  -- "--tag=${TAG}" "--out=${OUT_DIR}"
echo "== atmosphere godot capture ${TAG} complete (${OUT_DIR})"
