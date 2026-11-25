#!/usr/bin/env bash
# Issue #309: carry-over accept-kit commands for the six authored kit modules.
#
# NOT RUN. The worker prepared this script and executed no accept-kit command.
# The kit drafts were refreshed against catalog 0.11.0 by
# `python3 godot_walk/scripts/module_poetics.py refresh-kit ...`.
#
# Every poetics value below is copied unchanged from the module's current
# accepted kit record in godot_walk/room_catalog/module_poetics/. The only new
# value is --reason. Review `content_changed` in
# godot_walk/room_catalog/module_poetics/decisions.jsonl before you run this.
# The single content change is godot_source_textured_large_room_v1: the #282 pair
# made its hall_end socket tested, so its derived eligibility flips to true.
#
# Run from the repository root (or leave the cd below in place).
cd "$(dirname "$0")/../../.."

python3 godot_walk/scripts/module_poetics.py accept-kit \
  --index godot_walk/room_catalog/library_index/godot_psx_room_kit-0.11.0.json \
  --module-id godot_early_pocket_pass_through_v1 \
  --form-role ground \
  --rarity-tier 0 \
  --apollonian 0.8 \
  --dionysian 0.1 \
  --style-tag backrooms_yellow \
  --style-tag carpet_floor \
  --style-tag grid_and_lamps \
  --style-tag wallpaper \
  --surface-salience 'Plain yellow wallpaper and carpet under a dark olive ceiling grid.' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/room_catalog/module_poetics/godot_early_pocket_pass_through_v1-v1.accepted.json unchanged for catalog 0.11.0 (#309); no new poetics decision.'

python3 godot_walk/scripts/module_poetics.py accept-kit \
  --index godot_walk/room_catalog/library_index/godot_psx_room_kit-0.11.0.json \
  --module-id godot_early_pocket_single_west_v1 \
  --form-role ground \
  --rarity-tier 0 \
  --apollonian 0.8 \
  --dionysian 0.1 \
  --style-tag backrooms_yellow \
  --style-tag carpet_floor \
  --style-tag grid_and_lamps \
  --style-tag wallpaper \
  --surface-salience 'Plain yellow wallpaper and carpet under a dark olive ceiling grid.' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/room_catalog/module_poetics/godot_early_pocket_single_west_v1-v1.accepted.json unchanged for catalog 0.11.0 (#309); no new poetics decision.'

python3 godot_walk/scripts/module_poetics.py accept-kit \
  --index godot_walk/room_catalog/library_index/godot_psx_room_kit-0.11.0.json \
  --module-id godot_early_pocket_three_way_v1 \
  --form-role ground \
  --rarity-tier 1 \
  --apollonian 0.8 \
  --dionysian 0.1 \
  --style-tag backrooms_yellow \
  --style-tag carpet_floor \
  --style-tag grid_and_lamps \
  --style-tag wallpaper \
  --surface-salience 'Plain yellow wallpaper and carpet under a dark olive ceiling grid.' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/room_catalog/module_poetics/godot_early_pocket_three_way_v1-v1.accepted.json unchanged for catalog 0.11.0 (#309); no new poetics decision.'

python3 godot_walk/scripts/module_poetics.py accept-kit \
  --index godot_walk/room_catalog/library_index/godot_psx_room_kit-0.11.0.json \
  --module-id godot_later_bay_column_bounded_v1 \
  --form-role ground \
  --rarity-tier 1 \
  --apollonian 0.6 \
  --dionysian 0.25 \
  --style-tag backrooms_yellow \
  --style-tag carpet_floor \
  --style-tag column_faces \
  --style-tag wallpaper \
  --surface-salience 'Two textured square columns standing in an irregular yellow-wallpapered room.' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/room_catalog/module_poetics/godot_later_bay_column_bounded_v1-v1.accepted.json unchanged for catalog 0.11.0 (#309); no new poetics decision.'

python3 godot_walk/scripts/module_poetics.py accept-kit \
  --index godot_walk/room_catalog/library_index/godot_psx_room_kit-0.11.0.json \
  --module-id godot_source_textured_large_room_hall_end_v1 \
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
  --reason 'Carry over the operator-confirmed poetics from godot_walk/room_catalog/module_poetics/godot_source_textured_large_room_hall_end_v1-v1.accepted.json unchanged for catalog 0.11.0 (#309); no new poetics decision.'

python3 godot_walk/scripts/module_poetics.py accept-kit \
  --index godot_walk/room_catalog/library_index/godot_psx_room_kit-0.11.0.json \
  --module-id godot_source_textured_large_room_v1 \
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
  --reason 'Carry over the operator-confirmed poetics from godot_walk/room_catalog/module_poetics/godot_source_textured_large_room_v1-v1.accepted.json unchanged for catalog 0.11.0 (#309); no new poetics decision.'
