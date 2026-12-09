extends SceneTree

# Headless mechanical acceptance for the measured slot-canyon candidate.
# It proves the authored cross-sections match the recorded profile, the
# collision lane is walkable at every station, the upper narrowing is
# visual-only, the corridor is open to the sky, and the boundary/floor negative
# controls can detect a missing collider. It does not judge appearance.

const SCENE := preload("res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/room.tscn")
const SPEC_PATH := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/geometry_spec.json"
const SPAWN := Vector3(0.0, 0.6, -7.0)
const CAPSULE_RADIUS := 0.3
const CAPSULE_HEIGHT := 1.2
const WAIST_RAY_HEIGHT := 1.0
const UPPER_RAY_HEIGHT := 2.0
const EPSILON := 0.001

var _failed := false
var _spec: Dictionary = {}


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	_spec = _load_spec()
	_assert(not _spec.is_empty(), "geometry spec could not be loaded")
	if _spec.is_empty():
		quit(1)
		return
	_check_spec()
	var room := SCENE.instantiate() as Node3D
	root.add_child(room)
	await _physics_steps(20)
	var player := room.get_node("Player") as CharacterBody3D
	_assert(player != null, "player was not spawned")
	_assert(player.is_on_floor(), "player did not settle onto the authored floor")
	_check_metadata(room)
	_check_capsule_lane(room)
	_check_width_probes(room)
	_check_all_station_walls(room)
	_check_upper_band_is_visual_only(room)
	_check_open_sky(room)
	_check_floor_negative(room, player)
	_check_wall_negative(room)
	await _check_station_walk(room, player)
	await _check_forward_walk(player)
	_check_reset(room, player)
	if _failed:
		quit(1)
		return
	print("SLOT_CANYON_MEASURED_TESTS_PASSED")
	quit(0)


func _load_spec() -> Dictionary:
	var file := FileAccess.open(SPEC_PATH, FileAccess.READ)
	if file == null:
		return {}
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	file.close()
	if not parsed is Dictionary:
		return {}
	return parsed as Dictionary


func _check_spec() -> void:
	var stations: Array = _spec["stations"]
	var summary: Dictionary = _spec["summary"]
	var path: Dictionary = _spec["authored_path"]
	_assert(stations.size() == 20, "station count is not the recorded 20")
	_assert(absf(float(path["sinuosity"]) - 1.282) <= 0.03, "authored sinuosity is outside the recorded tolerance")
	_assert(absf(float(summary["waist_median_m"]) - 3.50) <= 0.05, "waist median is outside the recorded value")
	_assert(absf(float(summary["upper_median_m"]) - 1.40) <= 0.05, "upper median is outside the recorded value")
	_assert(float(summary["authored_wall_height_min_m"]) >= 3.6, "authored wall height is below the visible lower bound")
	_assert(float(path["minimum_nonadjacent_centre_distance_m"]) > 3.5, "corridor centreline self-intersects")
	for station: Dictionary in stations:
		_assert(
			float(station["upper_width_m"]) < float(station["waist_width_m"]),
			"upper band is not narrower than the waist band at station %d" % int(station["index"]),
		)


func _check_metadata(room: Node3D) -> void:
	_assert(not room.get_meta("registration_accepted"), "registration flag must stay false")
	_assert(not room.get_meta("scale_calibrated"), "scale flag must stay false")
	_assert(not room.get_meta("operator_approved"), "operator approval must stay false")
	_assert(room.get_meta("open_sky"), "room is not declared open-sky")
	_assert(room.get_meta("ceiling") == "none", "room declares a ceiling")
	_assert(room.get_node("PanoramaEnvironment") != null, "panorama environment is missing")
	_assert(room.get_node_or_null("Ceiling") == null, "a ceiling node exists")


func _check_capsule_lane(room: Node3D) -> void:
	var stations: Array = _spec["stations"]
	var shape := CapsuleShape3D.new()
	shape.radius = CAPSULE_RADIUS
	shape.height = CAPSULE_HEIGHT
	var space := room.get_world_3d().direct_space_state
	var player := room.get_node("Player") as CharacterBody3D
	for station: Dictionary in stations:
		var position := _station_position(station)
		var query := PhysicsShapeQueryParameters3D.new()
		query.shape = shape
		query.transform = Transform3D(Basis.IDENTITY, Vector3(position.x, 0.61, position.z))
		query.collision_mask = 1
		query.exclude = [player.get_rid()]
		var overlaps := space.intersect_shape(query, 8)
		_assert(
			overlaps.is_empty(),
			"player capsule overlaps a collider at station %d" % int(station["index"]),
		)


func _check_width_probes(room: Node3D) -> void:
	var stations: Array = _spec["stations"]
	for index in [0, 10, stations.size() - 1]:
		var station: Dictionary = stations[index]
		var position := _station_position(station)
		var heading := float(station["heading_radians"])
		var normal := Vector3(cos(heading), 0.0, -sin(heading))
		var half_waist := float(station["waist_width_m"]) / 2.0
		for side: float in [-1.0, 1.0]:
			var start := Vector3(position.x, WAIST_RAY_HEIGHT, position.z)
			var end := start + normal * side * (half_waist + 2.0)
			var hit := _ray_hit(room, start, end)
			_assert(not hit.is_empty(), "waist ray missed a wall at station %d" % index)
			if not hit.is_empty():
				var distance := start.distance_to(hit["position"])
				_assert(
					absf(distance - half_waist) <= 0.4,
					"waist ray distance %.2f differs from half-width %.2f at station %d" % [distance, half_waist, index],
				)


func _check_all_station_walls(room: Node3D) -> void:
	var stations: Array = _spec["stations"]
	for station: Dictionary in stations:
		var position := _station_position(station)
		var heading := float(station["heading_radians"])
		var normal := Vector3(cos(heading), 0.0, -sin(heading))
		var half_waist := float(station["waist_width_m"]) / 2.0
		for side: float in [-1.0, 1.0]:
			for height in [0.3, 0.8, 1.2]:
				var start := Vector3(position.x, height, position.z)
				var end := start + normal * side * (half_waist + 1.2)
				_assert(
					not _ray_hit(room, start, end).is_empty(),
					"waist wall gap at station %d height %.1f" % [int(station["index"]), height],
				)


func _check_upper_band_is_visual_only(room: Node3D) -> void:
	var stations: Array = _spec["stations"]
	for index in [0, 10, stations.size() - 1]:
		var station: Dictionary = stations[index]
		var position := _station_position(station)
		var heading := float(station["heading_radians"])
		var normal := Vector3(cos(heading), 0.0, -sin(heading))
		var reach := float(station["waist_width_m"]) / 2.0 + 0.2
		for side: float in [-1.0, 1.0]:
			var start := Vector3(position.x, UPPER_RAY_HEIGHT, position.z)
			var end := start + normal * side * reach
			_assert(
				_ray_hit(room, start, end).is_empty(),
				"upper band has collision at station %d" % index,
			)


func _check_open_sky(room: Node3D) -> void:
	var stations: Array = _spec["stations"]
	for index in [0, 10, stations.size() - 1]:
		var position := _station_position(stations[index])
		var start := Vector3(position.x, WAIST_RAY_HEIGHT, position.z)
		var end := Vector3(position.x, 12.0, position.z)
		_assert(_ray_hit(room, start, end).is_empty(), "sky ray hit a ceiling at station %d" % index)


func _check_floor_negative(room: Node3D, player: CharacterBody3D) -> void:
	var floor_body := room.get_node("AuthoredBoundaries/FloorSegment00Collision") as StaticBody3D
	_assert(floor_body != null, "floor collision body is missing")
	var start := Vector3(SPAWN.x, 3.0, SPAWN.z)
	var end := Vector3(SPAWN.x, -1.0, SPAWN.z)
	_assert(not _ray_hit(room, start, end).is_empty(), "floor ray missed before the negative control")
	floor_body.collision_layer = 0
	_assert(_ray_hit(room, start, end).is_empty(), "missing-floor negative control unexpectedly hit")
	floor_body.collision_layer = 1
	_assert(not _ray_hit(room, start, end).is_empty(), "floor ray did not recover after reset")
	player.global_position = SPAWN


func _check_wall_negative(room: Node3D) -> void:
	var wall := room.get_node("AuthoredBoundaries/WallLower00R") as StaticBody3D
	_assert(wall != null, "lower wall collision body is missing")
	var position := _station_position((_spec["stations"] as Array)[0])
	var start := Vector3(position.x, WAIST_RAY_HEIGHT, position.z)
	var end := start + Vector3(3.0, 0.0, 0.0)
	var hit := _ray_hit(room, start, end)
	_assert(not hit.is_empty(), "wall ray missed before the negative control")
	wall.collision_layer = 0
	_assert(_ray_hit(room, start, end).is_empty(), "missing-wall negative control did not detect an open boundary")
	wall.collision_layer = 1
	_assert(not _ray_hit(room, start, end).is_empty(), "wall ray did not recover after reset")


func _check_station_walk(room: Node3D, player: CharacterBody3D) -> void:
	var stations: Array = _spec["stations"]
	for station: Dictionary in stations:
		var position := _station_position(station)
		player.global_position = Vector3(position.x, 0.6, position.z)
		player.velocity = Vector3.ZERO
		await _physics_steps(4)
		_assert(player.is_on_floor(), "teleported player lost floor support at station %d" % int(station["index"]))
	player.global_position = SPAWN
	player.velocity = Vector3.ZERO
	await _physics_steps(5)


func _check_forward_walk(player: CharacterBody3D) -> void:
	var stations: Array = _spec["stations"]
	var first: Dictionary = stations[0]
	var heading := float(first["heading_radians"])
	var direction := Vector3(sin(heading), 0.0, cos(heading))
	var start := player.global_position
	player.rotation.y = heading + PI
	Input.action_press("move_forward")
	await _physics_steps(50)
	Input.action_release("move_forward")
	var travelled := player.global_position - start
	_assert(player.is_on_floor(), "player lost the floor during the forward walk")
	_assert(travelled.dot(direction) > 1.5, "player did not walk forward through the slot")
	_assert(absf(travelled.length()) < 6.0, "player travelled implausibly far")


func _check_reset(room: Node3D, player: CharacterBody3D) -> void:
	player.global_position = Vector3(3.0, 0.6, 0.0)
	var event := InputEventKey.new()
	event.pressed = true
	event.keycode = KEY_R
	room.call("_unhandled_key_input", event)
	_assert(player.global_position.distance_to(SPAWN) < 0.01, "R reset did not return to the safe spawn")


func _station_position(station: Dictionary) -> Vector3:
	var position: Array = station["position"]
	return Vector3(float(position[0]), 0.0, float(position[1]))


func _ray_hit(room: Node3D, start: Vector3, end: Vector3) -> Dictionary:
	var query := PhysicsRayQueryParameters3D.create(start, end)
	var player := room.get_node_or_null("Player")
	if player != null:
		query.exclude = [player.get_rid()]
	return room.get_world_3d().direct_space_state.intersect_ray(query)


func _physics_steps(count: int) -> void:
	for _index in count:
		await physics_frame


func _assert(condition: bool, message: String) -> void:
	if condition:
		return
	_failed = true
	printerr("SLOT_CANYON_MEASURED_TEST_FAILURE: ", message)
