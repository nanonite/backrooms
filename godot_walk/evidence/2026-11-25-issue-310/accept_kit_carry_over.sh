#!/usr/bin/env bash
# Issue #310: carry-over accept commands for catalog 0.12.0.
#
# NOT RUN. The worker prepared this script and executed no accept command.
# The drafts were refreshed against catalog 0.12.0 by
# `python3 godot_walk/scripts/source_ingestion_runner.py refresh-module-metadata`
# and `python3 godot_walk/scripts/module_poetics.py refresh-kit`.
#
# Every poetics value below is copied unchanged from the module's current
# accepted record (the 0.11.0 record named beside each command). The only new
# value is --reason. Review the supersession chain in the ledger and
# godot_walk/room_catalog/module_poetics/decisions.jsonl before you run this.
#
# The catalog version of record is 0.12.0; the current library index is
# godot_walk/room_catalog/library_index/godot_psx_room_kit-0.12.0.json.

# Run from the repository root (or leave the cd below in place). The same six
# commands appear in godot_walk/evidence/2026-11-25-issue-309/ but bound to the
# 0.11.0 index; do not run the old file.
set -euo pipefail

cd "$(dirname "$0")/../../.."
# godot_early_pocket_pass_through_v1  (accepted record: godot_walk/room_catalog/module_poetics/godot_early_pocket_pass_through_v1-v1.0.11.0.accepted.json)
python3 godot_walk/scripts/module_poetics.py accept-kit --index godot_walk/room_catalog/library_index/godot_psx_room_kit-0.12.0.json --module-id godot_early_pocket_pass_through_v1 \
  --form-role ground \
  --rarity-tier 0 \
  --apollonian 0.8 \
  --dionysian 0.1 \
  --style-tag backrooms_yellow \
  --style-tag carpet_floor \
  --style-tag grid_and_lamps \
  --style-tag wallpaper \
  --surface-salience 'Plain yellow wallpaper and carpet under a dark olive ceiling grid.' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/room_catalog/module_poetics/godot_early_pocket_pass_through_v1-v1.0.11.0.accepted.json unchanged for catalog 0.12.0 (#310); no new poetics decision.'

# godot_early_pocket_single_west_v1  (accepted record: godot_walk/room_catalog/module_poetics/godot_early_pocket_single_west_v1-v1.0.11.0.accepted.json)
python3 godot_walk/scripts/module_poetics.py accept-kit --index godot_walk/room_catalog/library_index/godot_psx_room_kit-0.12.0.json --module-id godot_early_pocket_single_west_v1 \
  --form-role ground \
  --rarity-tier 0 \
  --apollonian 0.8 \
  --dionysian 0.1 \
  --style-tag backrooms_yellow \
  --style-tag carpet_floor \
  --style-tag grid_and_lamps \
  --style-tag wallpaper \
  --surface-salience 'Plain yellow wallpaper and carpet under a dark olive ceiling grid.' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/room_catalog/module_poetics/godot_early_pocket_single_west_v1-v1.0.11.0.accepted.json unchanged for catalog 0.12.0 (#310); no new poetics decision.'

# godot_early_pocket_three_way_v1  (accepted record: godot_walk/room_catalog/module_poetics/godot_early_pocket_three_way_v1-v1.0.11.0.accepted.json)
python3 godot_walk/scripts/module_poetics.py accept-kit --index godot_walk/room_catalog/library_index/godot_psx_room_kit-0.12.0.json --module-id godot_early_pocket_three_way_v1 \
  --form-role ground \
  --rarity-tier 1 \
  --apollonian 0.8 \
  --dionysian 0.1 \
  --style-tag backrooms_yellow \
  --style-tag carpet_floor \
  --style-tag grid_and_lamps \
  --style-tag wallpaper \
  --surface-salience 'Plain yellow wallpaper and carpet under a dark olive ceiling grid.' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/room_catalog/module_poetics/godot_early_pocket_three_way_v1-v1.0.11.0.accepted.json unchanged for catalog 0.12.0 (#310); no new poetics decision.'

# godot_later_bay_column_bounded_v1  (accepted record: godot_walk/room_catalog/module_poetics/godot_later_bay_column_bounded_v1-v1.0.11.0.accepted.json)
python3 godot_walk/scripts/module_poetics.py accept-kit --index godot_walk/room_catalog/library_index/godot_psx_room_kit-0.12.0.json --module-id godot_later_bay_column_bounded_v1 \
  --form-role ground \
  --rarity-tier 1 \
  --apollonian 0.6 \
  --dionysian 0.25 \
  --style-tag backrooms_yellow \
  --style-tag carpet_floor \
  --style-tag column_faces \
  --style-tag wallpaper \
  --surface-salience 'Two textured square columns standing in an irregular yellow-wallpapered room.' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/room_catalog/module_poetics/godot_later_bay_column_bounded_v1-v1.0.11.0.accepted.json unchanged for catalog 0.12.0 (#310); no new poetics decision.'

# godot_source_textured_large_room_hall_end_v1  (accepted record: godot_walk/room_catalog/module_poetics/godot_source_textured_large_room_hall_end_v1-v1.0.11.0.accepted.json)
python3 godot_walk/scripts/module_poetics.py accept-kit --index godot_walk/room_catalog/library_index/godot_psx_room_kit-0.12.0.json --module-id godot_source_textured_large_room_hall_end_v1 \
  --form-role ground \
  --rarity-tier 1 \
  --apollonian 0.75 \
  --dionysian 0.2 \
  --style-tag backrooms_yellow \
  --style-tag carpet_floor \
  --style-tag column_faces \
  --style-tag grid_and_lamps \
  --style-tag wallpaper \
  --surface-salience 'A wide yellow room with a central column, fluorescent ceiling panels and a hallway leading off.' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/room_catalog/module_poetics/godot_source_textured_large_room_hall_end_v1-v1.0.11.0.accepted.json unchanged for catalog 0.12.0 (#310); no new poetics decision.'

# godot_source_textured_large_room_v1  (accepted record: godot_walk/room_catalog/module_poetics/godot_source_textured_large_room_v1-v1.0.11.0.accepted.json)
python3 godot_walk/scripts/module_poetics.py accept-kit --index godot_walk/room_catalog/library_index/godot_psx_room_kit-0.12.0.json --module-id godot_source_textured_large_room_v1 \
  --form-role ground \
  --rarity-tier 1 \
  --apollonian 0.75 \
  --dionysian 0.2 \
  --style-tag backrooms_yellow \
  --style-tag carpet_floor \
  --style-tag column_faces \
  --style-tag grid_and_lamps \
  --style-tag wallpaper \
  --surface-salience 'A wide yellow room with a central column, fluorescent ceiling panels and a hallway leading off.' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/room_catalog/module_poetics/godot_source_textured_large_room_v1-v1.0.11.0.accepted.json unchanged for catalog 0.12.0 (#310); no new poetics decision.'

