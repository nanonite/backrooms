#!/usr/bin/env bash
# Operator walk launcher for the #419 Godot PSX atmosphere demo.
#
# Run this yourself on your own desktop; agents must never run it (the agent
# capture path is virtual_display.sh + capture_atmosphere_demo.sh).  It uses
# the caller's own display and requires explicit OPERATOR_WINDOW=1 opt-in.
#
#   OPERATOR_WINDOW=1 bash godot_walk/evidence/2026-12-16-atmosphere-demo-godot/scene/operator_walk.sh
#
# Controls: WASD + mouse look, F toggles the camera flashlight, R resets to
# spawn, Esc releases the mouse.  The scene is the same convergent funnel
# section as #418 (entry with north/east/south exits, lanes A/B/C, cross-links,
# rest alcoves, merge m1 and the lit threshold niche).
set -euo pipefail

if [ "${OPERATOR_WINDOW:-0}" != "1" ]; then
  echo "refusing: run yourself on your desktop with OPERATOR_WINDOW=1" >&2
  exit 2
fi

REPO="${REPO:-/mnt/sharedOs/backrooms-workspace}"
SCENE="res://evidence/2026-12-16-atmosphere-demo-godot/scene/atmosphere_demo_godot.tscn"

cd "$REPO"
exec godot4 --path godot_walk --rendering-driver vulkan --resolution 1280x720 "$SCENE" "$@"
