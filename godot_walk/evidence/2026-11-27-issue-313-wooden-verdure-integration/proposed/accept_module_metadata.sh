#!/usr/bin/env bash
# Issue #313: operator acceptance of poetics for the wooden-verdure hall
# socket variant (D5). NOT RUN by any worker.
#
# Every value comes from the environment. This script chooses nothing. It
# refuses to invoke the runner until all values are set and APPLY=1 is given,
# so a stray run cannot accept placeholder poetics.
#
# Required:
#   FORM_ROLE=ground|figure
#   RARITY_TIER=0..3
#   APOLLONIAN=0..1
#   DIONYSIAN=0..1
#   STYLE_TAGS=comma,separated,unique,tags
#   SURFACE_SALIENCE=text
#   REASON=text
# Optional:
#   UNIQUE_DETAILS=newline-separated "<frame path>::<text>"
#                  (a figure needs at least one; a ground may have none)
#   APPLY=1        actually run the accept command
#
# The review page is METADATA_SIGN_OFF.md beside this script's parent folder.
# Run from anywhere: the cd below fixes the repository root.
set -euo pipefail

cd "$(dirname "$0")/../../../.."

SOURCE_ID=video-c9115d943f6c3fe4
ROOM_ID=wooden-verdure-hall-v2-north-south-socket

: "${FORM_ROLE:?set FORM_ROLE to ground or figure}"
: "${RARITY_TIER:?set RARITY_TIER to 0..3}"
: "${APOLLONIAN:?set APOLLONIAN to 0..1}"
: "${DIONYSIAN:?set DIONYSIAN to 0..1}"
: "${STYLE_TAGS:?set STYLE_TAGS to comma-separated tags}"
: "${SURFACE_SALIENCE:?set SURFACE_SALIENCE}"
: "${REASON:?set REASON}"

command=(
  python3 godot_walk/scripts/source_ingestion_runner.py accept-module-metadata
  "$SOURCE_ID"
  --room-id "$ROOM_ID"
  --form-role "$FORM_ROLE"
  --rarity-tier "$RARITY_TIER"
  --apollonian "$APOLLONIAN"
  --dionysian "$DIONYSIAN"
)

IFS=',' read -r -a style_tags <<<"$STYLE_TAGS"
for tag in "${style_tags[@]}"; do
  if [ -z "${tag// /}" ]; then
    echo "refusing: empty style tag in STYLE_TAGS" >&2
    exit 2
  fi
  command+=(--style-tag "$tag")
done

if [ -n "${UNIQUE_DETAILS:-}" ]; then
  while IFS= read -r detail; do
    [ -n "$detail" ] || continue
    command+=(--unique-detail "$detail")
  done <<<"$UNIQUE_DETAILS"
fi

command+=(--surface-salience "$SURFACE_SALIENCE" --reason "$REASON")

printf '%q ' "${command[@]}"
printf '\n'

if [ "${APPLY:-0}" != "1" ]; then
  echo "not run: inspect the command, then set APPLY=1" >&2
  exit 0
fi

"${command[@]}"
