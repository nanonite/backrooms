extends "res://source_library/sources/video-c9115d943f6c3fe4/rooms/wooden-verdure-hall-v1/room.gd"

## Issue #313 operator-approved two-socket through variant of the accepted #171
## wooden-verdure-hall-v1 room. The operator walked this exact scene on
## 2026-11-27 and approved it with the wooden-to-chevron-v2 connector pair
## (issue 313 comment 733). The accepted room is untouched: this script extends
## it and overrides only the four perimeter boundaries. Ceiling, windows,
## chairs, far light panel, materials and PSX profile are inherited exactly as
## accepted.
##
## The two openings are AUTHORED, not observed. The bright far rectangle on the
## north wall is a source observation only and stays a closed wall; the north
## doorway is offset 3.5 m west of it so the accepted panel geometry is kept
## intact. The catalog and pair decision records are authoritative for tested
## status; registration_accepted and scale_calibrated stay false.

const SOCKET_HALF_WIDTH := 1.0
const SOCKET_CLEAR_HEIGHT := 2.1
const SOCKET_FLOOR_Y := 0.0
const SOCKET_APPROACH_M := 1.2
const SOCKET_COMPATIBILITY := "level_doorway_2m_v1"
const WALL_THICKNESS := 0.3
const SOCKET_CENTER_X := -3.5
const NORTH_WALL_Z := -ROOM_HALF_DEPTH - WALL_THICKNESS * 0.5
const SOUTH_WALL_Z := ROOM_HALF_DEPTH + WALL_THICKNESS * 0.5
const FAR_PANEL_CENTER := Vector3(0.0, 2.6, -ROOM_HALF_DEPTH + 0.012)
const FAR_PANEL_SIZE := Vector3(1.4, 1.9, 0.025)


func _set_candidate_metadata() -> void:
	super._set_candidate_metadata()
	set_meta("room_id", "wooden_verdure_hall_v2_north_south_socket")
	set_meta("candidate_status", "operator_approved_socket_variant")
	set_meta("operator_approved", false)
	set_meta("registration_accepted", false)
	set_meta("scale_calibrated", false)
	set_meta("variant_of", "wooden_verdure_hall_v1")
	set_meta("variant_scope", "operator_approved_admission_issue_313")
	set_meta("socket_design_status", "operator_approved_2026_11_27")
	set_meta("authored_sockets", [_north_socket(), _south_socket()])
	set_meta("connector_open_ids", ["north", "south"])
	set_meta("socket_test_status", "untested")
	set_meta("observed_opening_claimed", false)


func _build_boundaries() -> void:
	_add_wall(
		"WestBoundary",
		Vector3(-ROOM_HALF_WIDTH - 0.15, ROOM_HEIGHT * 0.5, 0.0),
		Vector3(WALL_THICKNESS, ROOM_HEIGHT, ROOM_HALF_DEPTH * 2.0 + WALL_THICKNESS)
	)
	_add_wall(
		"EastBoundary",
		Vector3(ROOM_HALF_WIDTH + 0.15, ROOM_HEIGHT * 0.5, 0.0),
		Vector3(WALL_THICKNESS, ROOM_HEIGHT, ROOM_HALF_DEPTH * 2.0 + WALL_THICKNESS)
	)
	_build_opening_wall("North", NORTH_WALL_Z)
	_build_opening_wall("South", SOUTH_WALL_Z)
	_add_box("FarLightPanel", FAR_PANEL_CENTER, FAR_PANEL_SIZE, materials.far_panel, "AuthoredVisuals")


func _build_opening_wall(label: String, wall_z: float) -> void:
	var outer_x := ROOM_HALF_WIDTH + WALL_THICKNESS * 0.5
	var opening_west := SOCKET_CENTER_X - SOCKET_HALF_WIDTH
	var opening_east := SOCKET_CENTER_X + SOCKET_HALF_WIDTH
	var west_length := opening_west + outer_x
	var west_center := (-outer_x + opening_west) * 0.5
	var east_length := outer_x - opening_east
	var east_center := (opening_east + outer_x) * 0.5
	_add_wall(
		label + "BoundaryWest",
		Vector3(west_center, ROOM_HEIGHT * 0.5, wall_z),
		Vector3(west_length, ROOM_HEIGHT, WALL_THICKNESS)
	)
	_add_wall(
		label + "BoundaryEast",
		Vector3(east_center, ROOM_HEIGHT * 0.5, wall_z),
		Vector3(east_length, ROOM_HEIGHT, WALL_THICKNESS)
	)
	var header_height := ROOM_HEIGHT - SOCKET_CLEAR_HEIGHT
	_add_wall(
		label + "SocketHeader",
		Vector3(SOCKET_CENTER_X, SOCKET_CLEAR_HEIGHT + header_height * 0.5, wall_z),
		Vector3(SOCKET_HALF_WIDTH * 2.0, header_height, WALL_THICKNESS)
	)


func _north_socket() -> Dictionary:
	return _socket("north", Vector3(SOCKET_CENTER_X, SOCKET_FLOOR_Y, -ROOM_HALF_DEPTH), Vector3(0.0, 0.0, -1.0))


func _south_socket() -> Dictionary:
	return _socket("south", Vector3(SOCKET_CENTER_X, SOCKET_FLOOR_Y, ROOM_HALF_DEPTH), Vector3(0.0, 0.0, 1.0))


func _socket(id: String, center: Vector3, normal: Vector3) -> Dictionary:
	return {
		"id": id,
		"local_floor_center": [center.x, center.y, center.z],
		"outward_normal": [normal.x, normal.y, normal.z],
		"clear_size_m": [SOCKET_HALF_WIDTH * 2.0, SOCKET_CLEAR_HEIGHT],
		"floor_elevation_m": SOCKET_FLOOR_Y,
		"approach_clearance_m": SOCKET_APPROACH_M,
		"compatibility_type": SOCKET_COMPATIBILITY,
		"circulation_role": "through",
		"test_status": "untested",
		"closure_behavior": "Authored open doorway with matching collider returns and header; no source-video connectivity is claimed.",
	}
