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

# One exception: chevron v2
# (video-102caf53423018b7 / chevron-corridor-v2-north-south-socket) takes the
# style tag `carpet_floor` in place of `carpet`. That correction is the reason
# for this bump. Every other value stays unchanged.
#
# The three chevron v1 rooms keep `carpet` here. To normalise them too, run
# accept_chevron_v1_carpet_floor.sh INSTEAD of the three commands marked
# "chevron v1" below. Do not run both for the same room: accept refuses to
# overwrite an accepted record.
#
# Run from the repository root (or leave the cd below in place).

# No carry-over for these indexed source rooms: they have no accepted
# record yet, so the operator has no values to copy. Their refreshed
# 0.12.0 drafts stay unaccepted until a first accept.
#   video_2671b32f256a4ee7_chevron_corridor_v2_north_south_socket_v1  (video-2671b32f256a4ee7 / chevron-corridor-v2-north-south-socket)
#   video_61b91dbeb9026dc7_chevron_cross_corridor_v2_north_south_socket_v1  (video-61b91dbeb9026dc7 / chevron-cross-corridor-v2-north-south-socket)
set -euo pipefail

cd "$(dirname "$0")/../../.."
# video_102caf53423018b7_chevron_corridor_v1  (accepted record: godot_walk/source_library/sources/video-102caf53423018b7/rooms/chevron-corridor-v1/module_poetics_v2.0.11.0.json)  # chevron v1

python3 godot_walk/scripts/source_ingestion_runner.py accept-module-metadata video-102caf53423018b7 --room-id chevron-corridor-v1 \
  --form-role ground \
  --rarity-tier 1 \
  --apollonian 0.85 \
  --dionysian 0.2 \
  --style-tag backrooms_corridor \
  --style-tag carpet \
  --style-tag chevron_wall \
  --unique-detail 'godot_walk/source_library/sources/video-102caf53423018b7/frames/issue175-quarter-s-a/frame_0007.png::Chevron wallpaper, square pillar and ceiling lights over yellow carpet' \
  --surface-salience 'Repeating chevron wallpaper along a carpeted corridor' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/source_library/sources/video-102caf53423018b7/rooms/chevron-corridor-v1/module_poetics_v2.0.11.0.json unchanged for catalog 0.12.0 (#310); no new poetics decision.'

# video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1  (accepted record: godot_walk/source_library/sources/video-102caf53423018b7/rooms/chevron-corridor-v2-north-south-socket/module_poetics_v2.0.11.0.json)
  # style tag corrected: carpet -> carpet_floor
python3 godot_walk/scripts/source_ingestion_runner.py accept-module-metadata video-102caf53423018b7 --room-id chevron-corridor-v2-north-south-socket \
  --form-role ground \
  --rarity-tier 1 \
  --apollonian 0.85 \
  --dionysian 0.2 \
  --style-tag backrooms_corridor \
  --style-tag carpet_floor \
  --style-tag chevron_wall \
  --unique-detail 'godot_walk/source_library/sources/video-102caf53423018b7/frames/issue175-quarter-s-a/frame_0007.png::Chevron wallpaper, square pillar and ceiling lights over yellow carpet' \
  --surface-salience 'Repeating chevron wallpaper along a carpeted corridor' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/source_library/sources/video-102caf53423018b7/rooms/chevron-corridor-v2-north-south-socket/module_poetics_v2.0.11.0.json for catalog 0.12.0 (#310); only the style tag carpet is corrected to carpet_floor.'

# video_22909eb734e4d8e2_slot_canyon_courtyard_v1  (accepted record: godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v1/module_poetics_v2.0.11.0.json)
python3 godot_walk/scripts/source_ingestion_runner.py accept-module-metadata video-22909eb734e4d8e2 --room-id slot-canyon-courtyard-v1 \
  --form-role figure \
  --rarity-tier 3 \
  --apollonian 0.3 \
  --dionysian 0.6 \
  --style-tag open_sky \
  --style-tag rock_strata \
  --style-tag sandy_floor \
  --style-tag slot_glow \
  --unique-detail 'godot_walk/source_library/sources/video-22909eb734e4d8e2/frames/issue172-2s-a/frame_0060.png::Glowing orange slot between dark layered rock walls onto a sandy floor' \
  --surface-salience 'A narrow sunlit slot between layered rock walls opening into a sandy courtyard' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v1/module_poetics_v2.0.11.0.json unchanged for catalog 0.12.0 (#310); no new poetics decision.'

# video_2671b32f256a4ee7_chevron_corridor_v1  (accepted record: godot_walk/source_library/sources/video-2671b32f256a4ee7/rooms/chevron-corridor-v1/module_poetics_v2.0.11.0.json)  # chevron v1

python3 godot_walk/scripts/source_ingestion_runner.py accept-module-metadata video-2671b32f256a4ee7 --room-id chevron-corridor-v1 \
  --form-role ground \
  --rarity-tier 1 \
  --apollonian 0.85 \
  --dionysian 0.2 \
  --style-tag backrooms_corridor \
  --style-tag carpet \
  --style-tag chevron_wall \
  --unique-detail 'godot_walk/source_library/sources/video-2671b32f256a4ee7/frames/issue176-quarter-s-a/frame_0007.png::Chevron wallpaper, square pillar and ceiling lights over yellow carpet' \
  --surface-salience 'Same chevron language different corridor geometry' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/source_library/sources/video-2671b32f256a4ee7/rooms/chevron-corridor-v1/module_poetics_v2.0.11.0.json unchanged for catalog 0.12.0 (#310); no new poetics decision.'

# video_61b91dbeb9026dc7_chevron_cross_corridor_v1  (accepted record: godot_walk/source_library/sources/video-61b91dbeb9026dc7/rooms/chevron-cross-corridor-v1/module_poetics_v2.0.11.0.json)  # chevron v1

python3 godot_walk/scripts/source_ingestion_runner.py accept-module-metadata video-61b91dbeb9026dc7 --room-id chevron-cross-corridor-v1 \
  --form-role figure \
  --rarity-tier 2 \
  --apollonian 0.8 \
  --dionysian 0.25 \
  --style-tag backrooms_corridor \
  --style-tag carpet \
  --style-tag chevron_wall \
  --unique-detail 'godot_walk/source_library/sources/video-61b91dbeb9026dc7/frames/issue177-quarter-s-a/frame_0007.png::Chevron wallpaper, square pillar and ceiling lights over yellow carpet' \
  --surface-salience 'A four-way crossing in chevron wallpaper' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/source_library/sources/video-61b91dbeb9026dc7/rooms/chevron-cross-corridor-v1/module_poetics_v2.0.11.0.json unchanged for catalog 0.12.0 (#310); no new poetics decision.'

# video_b9161c467ed2d30a_bill_viola_single_room_v1  (accepted record: godot_walk/source_library/sources/video-b9161c467ed2d30a/rooms/bill-viola-single-room-v1/module_poetics_v2.0.11.0.json)
python3 godot_walk/scripts/source_ingestion_runner.py accept-module-metadata video-b9161c467ed2d30a --room-id bill-viola-single-room-v1 \
  --form-role figure \
  --rarity-tier 3 \
  --apollonian 0.8 \
  --dionysian 0.1 \
  --style-tag bare_walls \
  --style-tag dark_carpet \
  --style-tag domestic_room \
  --style-tag dresser_vignette \
  --style-tag warm_lamp \
  --unique-detail 'godot_walk/source_library/sources/video-b9161c467ed2d30a/frames/issue169-seed-91s/frame_2730.png::Dresser holding a table lamp, a small CRT showing a face, and a vase of flowers' \
  --surface-salience 'A lone dark dresser with a lit lamp and a small glowing TV against a bare beige wall.' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/source_library/sources/video-b9161c467ed2d30a/rooms/bill-viola-single-room-v1/module_poetics_v2.0.11.0.json unchanged for catalog 0.12.0 (#310); no new poetics decision.'

# video_ccf9722164a0bdc8_debris_window_rock_room_v1  (accepted record: godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms/debris-window-rock-room-v1/module_poetics_v2.0.11.0.json)
python3 godot_walk/scripts/source_ingestion_runner.py accept-module-metadata video-ccf9722164a0bdc8 --room-id debris-window-rock-room-v1 \
  --form-role figure \
  --rarity-tier 3 \
  --apollonian 0.55 \
  --dionysian 0.85 \
  --style-tag ceiling_beam_grid \
  --style-tag plaster_walls \
  --style-tag rock_field \
  --style-tag window_strip \
  --unique-detail 'godot_walk/source_library/sources/video-ccf9722164a0bdc8/frames/issue168-seed-152s/frame_4560.png::High strip of factory windows along one wall over a floor piled with debris' \
  --surface-salience 'A floor buried in rounded rocks under a grid of dark ceiling beams.' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms/debris-window-rock-room-v1/module_poetics_v2.0.11.0.json unchanged for catalog 0.12.0 (#310); no new poetics decision.'

# video_ccf9722164a0bdc8_debris_window_rock_north_socket_v1  (accepted record: godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms/debris-window-rock-room-v2-north-socket/module_poetics_v2.0.11.0.json)
python3 godot_walk/scripts/source_ingestion_runner.py accept-module-metadata video-ccf9722164a0bdc8 --room-id debris-window-rock-room-v2-north-socket \
  --form-role figure \
  --rarity-tier 2 \
  --apollonian 0.55 \
  --dionysian 0.85 \
  --style-tag ceiling_beam_grid \
  --style-tag plaster_walls \
  --style-tag rock_field \
  --style-tag window_strip \
  --unique-detail 'godot_walk/source_library/sources/video-ccf9722164a0bdc8/frames/issue168-seed-152s/frame_4560.png::High strip of factory windows along one wall over a floor piled with debris' \
  --surface-salience 'A floor buried in rounded rocks under a grid of dark ceiling beams.' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms/debris-window-rock-room-v2-north-socket/module_poetics_v2.0.11.0.json unchanged for catalog 0.12.0 (#310); no new poetics decision.'

# godot_gopro_industrial_hall_frame1097_v1  (accepted record: godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-panorama-v3/module_poetics_v2.0.11.0.json)
python3 godot_walk/scripts/source_ingestion_runner.py accept-module-metadata video-ccf9722164a0bdc8 --room-id industrial-hall-panorama-v3 \
  --form-role figure \
  --rarity-tier 2 \
  --apollonian 0.7 \
  --dionysian 0.35 \
  --style-tag clerestory_windows \
  --style-tag concrete_grey \
  --style-tag industrial_hall \
  --style-tag support_column_rows \
  --unique-detail 'godot_walk/source_library/sources/video-ccf9722164a0bdc8/frames/seed-check-36s/frame_1097.png::Bright strip of high factory windows along the far wall, above a wet concrete floor' \
  --surface-salience 'Rows of tall, thin support columns under a high grey roof, with a bright band of factory windows on the far wall.' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-panorama-v3/module_poetics_v2.0.11.0.json unchanged for catalog 0.12.0 (#310); no new poetics decision.'

# godot_gopro_industrial_hall_south_socket_v1  (accepted record: godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-panorama-v4-south-socket/module_poetics_v2.0.11.0.json)
python3 godot_walk/scripts/source_ingestion_runner.py accept-module-metadata video-ccf9722164a0bdc8 --room-id industrial-hall-panorama-v4-south-socket \
  --form-role figure \
  --rarity-tier 2 \
  --apollonian 0.7 \
  --dionysian 0.35 \
  --style-tag clerestory_windows \
  --style-tag concrete_grey \
  --style-tag industrial_hall \
  --style-tag support_column_rows \
  --unique-detail 'godot_walk/source_library/sources/video-ccf9722164a0bdc8/frames/seed-check-36s/frame_1097.png::Bright strip of high factory windows along the far wall, above a wet concrete floor' \
  --surface-salience 'Rows of tall, thin support columns under a high grey roof, with a bright band of factory windows on the far wall.' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-panorama-v4-south-socket/module_poetics_v2.0.11.0.json unchanged for catalog 0.12.0 (#310); no new poetics decision.'

# video_d857abe7a94da9d1_nested_light_corridor_v1  (accepted record: godot_walk/source_library/sources/video-d857abe7a94da9d1/rooms/nested-light-corridor-v1/module_poetics_v2.0.11.0.json)
python3 godot_walk/scripts/source_ingestion_runner.py accept-module-metadata video-d857abe7a94da9d1 --room-id nested-light-corridor-v1 \
  --form-role figure \
  --rarity-tier 3 \
  --apollonian 0.9 \
  --dionysian 0.15 \
  --style-tag cold_light \
  --style-tag corridor \
  --style-tag glass_facade \
  --style-tag teal_ribbed_panels \
  --unique-detail 'godot_walk/source_library/sources/video-d857abe7a94da9d1/frames/issue173-10s-a/frame_0241.png::Pale teal vertical ribbed wall panels with dark seams' \
  --surface-salience 'Cold teal vertical panels and glass receding in a narrow corridor' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/source_library/sources/video-d857abe7a94da9d1/rooms/nested-light-corridor-v1/module_poetics_v2.0.11.0.json unchanged for catalog 0.12.0 (#310); no new poetics decision.'

# video_d857abe7a94da9d1_nested_light_corridor_v2_north_south_socket_v1  (accepted record: godot_walk/source_library/sources/video-d857abe7a94da9d1/rooms/nested-light-corridor-v2-north-south-socket/module_poetics_v2.0.11.0.json)
python3 godot_walk/scripts/source_ingestion_runner.py accept-module-metadata video-d857abe7a94da9d1 --room-id nested-light-corridor-v2-north-south-socket \
  --form-role figure \
  --rarity-tier 3 \
  --apollonian 0.9 \
  --dionysian 0.15 \
  --style-tag cold_light \
  --style-tag corridor \
  --style-tag glass_facade \
  --style-tag teal_ribbed_panels \
  --unique-detail 'godot_walk/source_library/sources/video-d857abe7a94da9d1/frames/issue173-10s-a/frame_0241.png::Pale teal vertical ribbed wall panels with dark seams' \
  --surface-salience 'Cold teal vertical panels and glass receding in a narrow corridor' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/source_library/sources/video-d857abe7a94da9d1/rooms/nested-light-corridor-v2-north-south-socket/module_poetics_v2.0.11.0.json unchanged for catalog 0.12.0 (#310); no new poetics decision.'

# video_d92fc1fa764aa3a2_snow_garden_courtyard_v2  (accepted record: godot_walk/source_library/sources/video-d92fc1fa764aa3a2/rooms/snow-garden-courtyard-v2/module_poetics_v2.0.11.0.json)
python3 godot_walk/scripts/source_ingestion_runner.py accept-module-metadata video-d92fc1fa764aa3a2 --room-id snow-garden-courtyard-v2 \
  --form-role figure \
  --rarity-tier 2 \
  --apollonian 0.4 \
  --dionysian 0.4 \
  --style-tag autumn_trees \
  --style-tag garden \
  --style-tag open_sky \
  --style-tag statue \
  --unique-detail 'godot_walk/source_library/sources/video-d92fc1fa764aa3a2/frames/issue174-5s-b/frame_2249.png::Angel statue against autumn trees and blue sky' \
  --surface-salience 'A walled outdoor garden under open sky, built from the statue-and-trees footage' \
  --reason 'Carry over the operator-confirmed poetics from godot_walk/source_library/sources/video-d92fc1fa764aa3a2/rooms/snow-garden-courtyard-v2/module_poetics_v2.0.11.0.json unchanged for catalog 0.12.0 (#310); no new poetics decision.'

