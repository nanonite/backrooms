extends SceneTree

## Headless standalone checks for the operator-approved #313 socket variant.
## The accepted #171 room is loaded only through the variant's inheritance
## chain; no accepted file is edited. Run:
##   godot4 --headless --path godot_walk \
##     --script res://source_library/sources/video-c9115d943f6c3fe4/rooms/wooden-verdure-hall-v2-north-south-socket/test_room.gd

const ROOM_SCENE := preload("res://source_library/sources/video-c9115d943f6c3fe4/rooms/wooden-verdure-hall-v2-north-south-socket/room.tscn")
const SPAWN := Vector3(0.0, 0.6, 6.6)
const SOCKET_X := -3.5
const DOORWAY_SOUTH_Z := 9.0
const DOORWAY_NORTH_Z := -9.0
const OPENING_WEST_X := -4.5
const OPENING_EAST_X := -2.5
const RESULT_PATH := "res://source_library/sources/video-c9115d943f6c3fe4/rooms/wooden-verdure-hall-v2-north-south-socket/standalone_test_receipt.json"

var _failed := false
var _result_lines: Array[String] = []
var _report := {
	"schema_version": 1,
	"issue": 313,
	"stage": "admitted_socket_variant_standalone",
	"socket_design_status": "operator_approved_2026_11_27",
	"socket_test_status": "untested",
	"operator_approved": false,
	"registration_accepted": false,
	"scale_calibrated": false,
	"checks": {},
}


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var room := ROOM_SCENE.instantiate() as Node3D
	root.add_child(room)
	await _physics_steps(12)
	var player := room.get_node("Player") as CharacterBody3D
	_assert(player.is_on_floor(), "player did not settle onto the authored floor")
	_assert(_ray_hits(room, Vector3(0.0, 3.0, 0.0), Vector3(0.0, -1.0, 0.0)), "floor ray missed")
	_check_accepted_evidence_preserved(room)
	_check_socket_openings(room)
	_check_observed_panel_stays_closed(room)
	_check_closed_boundaries(room)
	await _walk_through_opening(player, Vector3(SOCKET_X, 0.6, -7.0), "move_forward", true)
	await _walk_through_opening(player, Vector3(SOCKET_X, 0.6, 7.0), "move_back", false)
	await _walk_inside(player)
	_check_negative_controls(room)
	_check_reset(player)
	_write_report()
	if not _failed:
		_result("ISSUE313_WOODEN_VERDURE_SOCKET_VARIANT_TESTS_PASSED")
		quit(0)
	else:
		quit(1)


func _check_accepted_evidence_preserved(room: Node3D) -> void:
	_assert(room.get_meta("variant_of") == "wooden_verdure_hall_v1", "variant does not declare the accepted room as parent")
	_assert(room.get_meta("operator_approved") == false, "scene meta must not claim an approval the decision record owns")
	_assert(room.get_meta("registration_accepted") == false, "registration_accepted must stay false")
	_assert(room.get_meta("scale_calibrated") == false, "scale_calibrated must stay false")
	_assert(room.get_meta("observed_opening_claimed") == false, "variant must not claim an observed opening")
	_assert(room.get_node("AuthoredVisuals/FarLightPanel") != null, "accepted far light panel was not preserved")
	var windows := room.get_node("AuthoredVisuals").get_children().filter(
		func(node: Node) -> bool: return String(node.name).begins_with("WindowPanel")
	)
	_assert(windows.size() == 6, "six accepted window panels are not preserved")
	_assert(room.get_node("AuthoredObstacles").get_child_count() == 2, "two accepted chair colliders are not preserved")
	var sockets: Array = room.get_meta("authored_sockets")
	_assert(sockets.size() == 2, "two authored sockets are not declared")
	_assert(room.get_meta("socket_test_status") == "untested", "sockets must start untested")
	_result("ACCEPTED_EVIDENCE_PRESERVED windows=6 chairs=2 far_panel=true sockets=2")


func _check_socket_openings(room: Node3D) -> void:
	_assert(_ray_clear(room, Vector3(SOCKET_X, 1.0, -8.0), Vector3(SOCKET_X, 1.0, -12.0)), "north doorway is blocked below the header")
	_assert(_ray_clear(room, Vector3(SOCKET_X, 1.0, 8.0), Vector3(SOCKET_X, 1.0, 12.0)), "south doorway is blocked below the header")
	_assert(_ray_hits(room, Vector3(SOCKET_X, 3.0, -8.0), Vector3(SOCKET_X, 3.0, -12.0)), "north socket header collider is missing")
	_assert(_ray_hits(room, Vector3(SOCKET_X, 3.0, 8.0), Vector3(SOCKET_X, 3.0, 12.0)), "south socket header collider is missing")
	_assert(_ray_clear(room, Vector3(OPENING_WEST_X + 0.2, 1.0, -8.0), Vector3(OPENING_WEST_X + 0.2, 1.0, -12.0)), "north doorway inner edge is blocked")
	_assert(_ray_clear(room, Vector3(OPENING_EAST_X - 0.2, 1.0, 8.0), Vector3(OPENING_EAST_X - 0.2, 1.0, 12.0)), "south doorway inner edge is blocked")
	_assert(_ray_hits(room, Vector3(OPENING_WEST_X - 0.2, 1.0, -8.0), Vector3(OPENING_WEST_X - 0.2, 1.0, -12.0)), "north west jamb collider is missing")
	_assert(_ray_hits(room, Vector3(OPENING_EAST_X + 0.2, 1.0, -8.0), Vector3(OPENING_EAST_X + 0.2, 1.0, -12.0)), "north east jamb collider is missing")
	_result("SOCKET_APERTURE north_open=true south_open=true header_blocks=true jamb_blocks=true clear=2.0x2.1")


func _check_observed_panel_stays_closed(room: Node3D) -> void:
	# The bright far rectangle is a source observation, not a doorway. The
	# north wall behind it must stay closed at both walking and panel heights.
	_assert(_ray_hits(room, Vector3(0.0, 1.0, -8.0), Vector3(0.0, 1.0, -12.0)), "north wall under the observed panel is open")
	_assert(_ray_hits(room, Vector3(0.0, 2.6, -8.0), Vector3(0.0, 2.6, -12.0)), "north wall behind the observed panel is open")
	_result("OBSERVED_PANEL_WALL_CLOSED true")


func _check_closed_boundaries(room: Node3D) -> void:
	_assert(_ray_hits(room, Vector3(-4.0, 1.0, 0.0), Vector3(-9.0, 1.0, 0.0)), "west boundary is not closed")
	_assert(_ray_hits(room, Vector3(4.0, 1.0, 0.0), Vector3(9.0, 1.0, 0.0)), "east boundary is not closed")
	_assert(_ray_hits(room, Vector3(0.0, 1.0, 4.0), Vector3(0.0, 1.0, 11.0)), "south boundary away from the doorway is not closed")
	_assert(_ray_hits(room, Vector3(4.8, 2.0, -6.0), Vector3(4.8, 0.0, -6.0)), "accepted chair obstacle ray missed")
	_result("CLOSED_PERIMETER west=true east=true south=true chair_collision=true")


func _walk_through_opening(player: CharacterBody3D, start: Vector3, action: String, exits_north: bool) -> void:
	player.global_position = start
	player.velocity = Vector3.ZERO
	player.rotation = Vector3.ZERO
	await _physics_steps(2)
	_assert(player.is_on_floor(), "walk start lacks floor support")
	Input.action_press(action)
	await _physics_steps(70)
	Input.action_release(action)
	var crossed := player.global_position.z < DOORWAY_NORTH_Z - 0.6 if exits_north else player.global_position.z > DOORWAY_SOUTH_Z + 0.6
	_assert(crossed, "player could not walk through the %s authored doorway" % ("north" if exits_north else "south"))
	_result(
		"WALK_%s_THROUGH x=%.3f z=%.3f crossed=%s" % [
			"NORTH" if exits_north else "SOUTH",
			player.global_position.x,
			player.global_position.z,
			str(crossed),
		]
	)


func _walk_inside(player: CharacterBody3D) -> void:
	player.global_position = SPAWN
	player.velocity = Vector3.ZERO
	player.rotation = Vector3.ZERO
	await _physics_steps(2)
	var start := player.global_position
	Input.action_press("move_right")
	await _physics_steps(55)
	Input.action_release("move_right")
	_assert(player.global_position.x > start.x + 2.2, "player did not walk across the room")
	_assert(player.is_on_floor(), "player lost floor support during the inside walk")
	_assert(player.global_position.x < 6.8 and absf(player.global_position.z) < 8.8, "inside walk crossed a closed boundary")
	Input.action_press("move_left")
	await _physics_steps(55)
	Input.action_release("move_left")
	_assert(absf(player.global_position.x - start.x) < 0.8, "player could not backtrack")
	_result("WALK_INSIDE_AND_BACK x=%.3f z=%.3f on_floor=%s" % [
		player.global_position.x, player.global_position.z, str(player.is_on_floor())])


func _check_negative_controls(room: Node3D) -> void:
	var floor_body := room.get_node("AuthoredBoundaries/WalkableFloor") as StaticBody3D
	floor_body.collision_layer = 0
	_assert(not _ray_hits(room, Vector3(0.0, 3.0, 0.0), Vector3(0.0, -1.0, 0.0)), "missing-floor negative control unexpectedly hit")
	floor_body.collision_layer = 1
	var wall := room.get_node("AuthoredBoundaries/WestBoundary") as StaticBody3D
	wall.collision_layer = 0
	_assert(not _ray_hits(room, Vector3(-4.0, 1.0, 0.0), Vector3(-9.0, 1.0, 0.0)), "open-boundary negative control unexpectedly hit")
	wall.collision_layer = 1
	_result("NEGATIVE_FLOOR_AND_BOUNDARY_REJECTED true")


func _check_reset(player: CharacterBody3D) -> void:
	player.global_position = Vector3(0.0, -5.0, 0.0)
	var event := InputEventKey.new()
	event.pressed = true
	event.keycode = KEY_R
	player.get_parent().call("_unhandled_key_input", event)
	_assert(player.global_position.distance_to(SPAWN) < 0.01, "R reset did not return to safe spawn")
	_result("SAFE_SPAWN_RESET true")


func _ray_hits(room: Node3D, start: Vector3, end: Vector3) -> bool:
	var query := PhysicsRayQueryParameters3D.create(start, end)
	query.collision_mask = 1
	return not room.get_world_3d().direct_space_state.intersect_ray(query).is_empty()


func _ray_clear(room: Node3D, start: Vector3, end: Vector3) -> bool:
	return not _ray_hits(room, start, end)


func _physics_steps(count: int) -> void:
	for _index in count:
		await physics_frame


func _assert(condition: bool, message: String) -> void:
	if condition:
		return
	_failed = true
	printerr("ISSUE313_SOCKET_VARIANT_TEST_FAILURE: ", message)


func _result(line: String) -> void:
	_result_lines.append(line)
	print(line)


func _write_report() -> void:
	var absolute := ProjectSettings.globalize_path(RESULT_PATH)
	if DirAccess.make_dir_recursive_absolute(absolute.get_base_dir()) != OK:
		return
	var output := FileAccess.open(RESULT_PATH, FileAccess.WRITE)
	if output == null:
		return
	_report["result_lines"] = _result_lines
	_report["failures"] = _failed
	_report["passed"] = not _failed
	output.store_string(JSON.stringify(_report, "\t") + "\n")
