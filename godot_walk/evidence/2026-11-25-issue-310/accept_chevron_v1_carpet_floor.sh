#!/usr/bin/env bash
# Issue #310: OPTIONAL normalisation of the three chevron v1 accepted records.
#
# NOT RUN. The worker prepared this script and executed no accept command.
#
# This script is an alternative to the three commands marked "chevron v1" in
# accept_source_carry_over.sh. It copies the same accepted values but replaces
# the style tag `carpet` with `carpet_floor`, so the whole chevron family uses
# the same floor tag as the kit modules.
#
# Run ONE of these two scripts for these three rooms, never both: accept
# refuses to overwrite an accepted record.
#
# The catalog version of record is 0.12.0; the current library
# index is godot_walk/room_catalog/library_index/godot_psx_room_kit-0.12.0.json.
#
# Run from the repository root (or leave the cd below in place).
set -euo pipefail

cd "$(dirname "$0")/../../.."

# video_102caf53423018b7_chevron_corridor_v1  (accepted record: godot_walk/source_library/sources/video-102caf53423018b7/rooms/chevron-corridor-v1/module_poetics_v2.0.11.0.json)
python3 godot_walk/scripts/source_ingestion_runner.py accept-module-metadata video-102caf53423018b7 --room-id chevron-corridor-v1 \
  --form-role ground \
  --rarity-tier 1 \
  --apollonian 0.85 \
  --dionysian 0.2 \
  --style-tag backrooms_corridor \
  --style-tag carpet_floor \
  --style-tag chevron_wall \
  --unique-detail 'godot_walk/source_library/sources/video-102caf53423018b7/frames/issue175-quarter-s-a/frame_0007.png::Chevron wallpaper, square pillar and ceiling lights over yellow carpet' \
  --surface-salience 'Repeating chevron wallpaper along a carpeted corridor' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/source_library/sources/video-102caf53423018b7/rooms/chevron-corridor-v1/module_poetics_v2.0.11.0.json for catalog 0.12.0 (#310); only the style tag carpet is corrected to carpet_floor.'

# video_2671b32f256a4ee7_chevron_corridor_v1  (accepted record: godot_walk/source_library/sources/video-2671b32f256a4ee7/rooms/chevron-corridor-v1/module_poetics_v2.0.11.0.json)
python3 godot_walk/scripts/source_ingestion_runner.py accept-module-metadata video-2671b32f256a4ee7 --room-id chevron-corridor-v1 \
  --form-role ground \
  --rarity-tier 1 \
  --apollonian 0.85 \
  --dionysian 0.2 \
  --style-tag backrooms_corridor \
  --style-tag carpet_floor \
  --style-tag chevron_wall \
  --unique-detail 'godot_walk/source_library/sources/video-2671b32f256a4ee7/frames/issue176-quarter-s-a/frame_0007.png::Chevron wallpaper, square pillar and ceiling lights over yellow carpet' \
  --surface-salience 'Same chevron language different corridor geometry' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/source_library/sources/video-2671b32f256a4ee7/rooms/chevron-corridor-v1/module_poetics_v2.0.11.0.json for catalog 0.12.0 (#310); only the style tag carpet is corrected to carpet_floor.'

# video_61b91dbeb9026dc7_chevron_cross_corridor_v1  (accepted record: godot_walk/source_library/sources/video-61b91dbeb9026dc7/rooms/chevron-cross-corridor-v1/module_poetics_v2.0.11.0.json)
python3 godot_walk/scripts/source_ingestion_runner.py accept-module-metadata video-61b91dbeb9026dc7 --room-id chevron-cross-corridor-v1 \
  --form-role figure \
  --rarity-tier 2 \
  --apollonian 0.8 \
  --dionysian 0.25 \
  --style-tag backrooms_corridor \
  --style-tag carpet_floor \
  --style-tag chevron_wall \
  --unique-detail 'godot_walk/source_library/sources/video-61b91dbeb9026dc7/frames/issue177-quarter-s-a/frame_0007.png::Chevron wallpaper, square pillar and ceiling lights over yellow carpet' \
  --surface-salience 'A four-way crossing in chevron wallpaper' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/source_library/sources/video-61b91dbeb9026dc7/rooms/chevron-cross-corridor-v1/module_poetics_v2.0.11.0.json for catalog 0.12.0 (#310); only the style tag carpet is corrected to carpet_floor.'
