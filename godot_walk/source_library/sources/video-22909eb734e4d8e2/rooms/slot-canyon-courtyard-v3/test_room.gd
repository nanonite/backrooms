extends SceneTree

# Headless mechanical acceptance for the v3 wall-relief variant.
# The v2 baseline scene is instantiated beside the variant so the complete
# collider signature, envelope, spawn and obstacle count are compared, as the
# v2 harness does. The v3 harness adds assertions on the profile-derived
# WestWall relief strips: recorded-vs-engine positions, per-axis displacement
# bounds, the visual envelope and the asserted walk lane.

const VARIANT_SCENE := preload("res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v3/room.tscn")
const BASELINE_SCENE := preload("res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v2/room.tscn")
const PROFILE_PATH := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v3/wall_relief_profile_v3.json"
const SPAWN := Vector3(0.0, 0.6, -7.0)
const BOUNDARY_NAMES := [
	"SouthWall", "LowerEastWall", "BendSouthWall",
	"FarEastWall", "NorthWall", "WestWall",
]
const V2_RELIEF_COUNT := 23
const PROFILE_STRIP_COUNT := 8
const DISPLACEMENT_EPSILON := 0.001

var _failed := false


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var variant := VARIANT_SCENE.instantiate() as Node3D
	root.add_child(variant)
	var profile := _load_profile()
	await _physics_steps(12)
	var player := variant.get_node("Player") as CharacterBody3D
	_assert(player.is_on_floor(), "variant player did not settle onto the authored floor")
	_assert(_ray_hits(variant, Vector3(0.0, 3.0, -5.0), Vector3(0.0, -1.0, -5.0)), "floor ray missed")
	_assert(_ray_hits(variant, Vector3(0.0, 1.0, 6.0), Vector3(0.0, 1.0, 10.0)), "north boundary ray missed")
	_assert(_ray_hits(variant, Vector3(-1.8, 0.3, -5.0), Vector3(-1.8, 0.3, -2.0)), "rock obstacle ray missed")

	var baseline := BASELINE_SCENE.instantiate() as Node3D
	root.add_child(baseline)
	await _physics_steps(2)
	var baseline_data := {
		"collision": _collision_signature(baseline),
		"envelope": baseline.get_meta("walk_envelope"),
		"spawn": baseline.get_meta("safe_spawn"),
		"floor_y": baseline.get_meta("walk_floor_y"),
		"visual_count": _visual_names(baseline).size(),
		"obstacle_count": baseline.get_node("AuthoredObstacles").get_child_count(),
	}
	# Both rooms would otherwise share one physics world and keep baseline
	# colliders alive during the variant's negative-control ray checks.
	root.remove_child(baseline)
	baseline.queue_free()
	await _physics_steps(12)

	_check_unchanged_contract(variant, baseline_data)
	_check_visual_only_relief(variant, baseline_data, profile)
	_check_wall_relief_strips(variant, profile)
	await _walk_and_backtrack(player, variant)
	_check_floor_negative(variant)
	_check_boundary_negative(variant)
	_check_reset(variant, player)

	if not _failed:
		print("SLOT_CANYON_V3_TESTS_PASSED")
		quit(0)
	else:
		quit(1)


func _load_profile() -> Dictionary:
	var file := FileAccess.open(PROFILE_PATH, FileAccess.READ)
	_assert(file != null, "wall relief profile is not readable: " + PROFILE_PATH)
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	file.close()
	_assert(parsed != null, "wall relief profile could not be parsed: " + PROFILE_PATH)
	return parsed as Dictionary


func _check_unchanged_contract(variant: Node3D, baseline: Dictionary) -> void:
	_assert(variant.get_meta("walk_envelope") == baseline["envelope"], "declared walk envelope changed")
	_assert(variant.get_meta("safe_spawn") == baseline["spawn"], "safe spawn changed")
	_assert(variant.get_meta("walk_floor_y") == baseline["floor_y"], "floor elevation changed")
	_assert(_collision_signature(variant) == baseline["collision"], "collidable body set changed between v2 and v3")
	_assert(variant.get_node("AuthoredObstacles").get_child_count() == baseline["obstacle_count"], "new collidable obstacle added")
	_assert(not variant.get_meta("registration_accepted") and not variant.get_meta("scale_calibrated"), "calibration flags must stay false")


func _check_visual_only_relief(variant: Node3D, baseline: Dictionary, profile: Dictionary) -> void:
	var relief_count := variant.get_meta("visual_relief_node_count") as int
	_assert(relief_count == V2_RELIEF_COUNT + PROFILE_STRIP_COUNT, "v3 relief node count does not match the baseline plus profile strips")
	_assert(relief_count == V2_RELIEF_COUNT + profile["strips"].size(), "declared relief count differs from the recorded profile")
	_assert(variant.get_meta("visual_relief_visual_only"), "relief is not declared visual-only")
	var added := _visual_names(variant).size() - int(baseline["visual_count"])
	_assert(added == profile["strips"].size(), "relief visual nodes were not added as declared")
	_assert(_count_strip_nodes(variant) == PROFILE_STRIP_COUNT, "profile strip node count differs from the profile")
	for child in variant.get_node("AuthoredObstacles").get_children():
		_assert(not String(child.name).begins_with("Relief") and not String(child.name).begins_with("WestWallReliefStrip"), "relief leaked into the obstacle collider group")
	for child in variant.get_node("AuthoredVisuals").get_children():
		if String(child.name).begins_with("Relief") or String(child.name).begins_with("WestWallReliefStrip"):
			_assert(child.get_child_count() == 0, "relief visual carries a collider child")


func _count_strip_nodes(variant: Node3D) -> int:
	var count := 0
	for child in variant.get_node("AuthoredVisuals").get_children():
		if String(child.name).begins_with("WestWallReliefStrip"):
			count += 1
	return count


func _check_wall_relief_strips(variant: Node3D, profile: Dictionary) -> void:
	var parameters := profile["parameters"] as Dictionary
	var bound := float(parameters["displacement_bound_per_axis"])
	var wall_family := profile["wall_family"] as Dictionary
	var face_x := float(wall_family["interior_face_x"])
	var mid_y := float(wall_family["wall_mid_y"])
	var size := Vector3(float(parameters["strip_size_xyz"][0]), float(parameters["strip_size_xyz"][1]), float(parameters["strip_size_xyz"][2]))
	var half := size / 2.0
	var envelope_min := Vector3(-4.3, -0.24, -10.3)
	var envelope_max := Vector3(11.3, 7.2, 8.3)
	var lane_min := Vector3(-3.6, 0.2, -7.9)
	var lane_max := Vector3(1.5, 2.0, -6.2)
	var relief := variant.get_node("AuthoredVisuals")
	for strip: Dictionary in profile["strips"]:
		var node := relief.get_node(strip["name"] as String) as MeshInstance3D
		_assert(node != null, "wall relief strip missing: " + strip["name"])
		var baseline_point := Vector3(face_x, mid_y, float(strip["z"]))
		var offset := node.global_position - baseline_point
		_assert(absf(offset.x) <= bound + DISPLACEMENT_EPSILON, "strip X offset outside the declared bound: " + strip["name"])
		_assert(absf(offset.y) <= bound + DISPLACEMENT_EPSILON, "strip Y offset outside the declared bound: " + strip["name"])
		_assert(absf(offset.z) <= bound + DISPLACEMENT_EPSILON, "strip Z offset outside the declared bound: " + strip["name"])
		var center := node.global_position
		var seat_inset := float(parameters["seat_inset"])
		_assert(center.x - half.x <= face_x - seat_inset + DISPLACEMENT_EPSILON, "strip back face is not seated in the wall: " + strip["name"])
		_assert(center.x - half.x >= envelope_min.x - DISPLACEMENT_EPSILON and center.x + half.x <= envelope_max.x + DISPLACEMENT_EPSILON, "strip outside the visual envelope on X: " + strip["name"])
		_assert(center.y - half.y >= envelope_min.y - DISPLACEMENT_EPSILON and center.y + half.y <= envelope_max.y + DISPLACEMENT_EPSILON, "strip outside the visual envelope on Y: " + strip["name"])
		_assert(center.z - half.z >= envelope_min.z - DISPLACEMENT_EPSILON and center.z + half.z <= envelope_max.z + DISPLACEMENT_EPSILON, "strip outside the visual envelope on Z: " + strip["name"])
		_assert(not _intersects_lane(center, half, lane_min, lane_max), "strip intrudes into the asserted walk lane: " + strip["name"])
		var recorded := Vector3(float(strip["position"][0]), float(strip["position"][1]), float(strip["position"][2]))
		_assert((node.global_position - recorded).length() <= DISPLACEMENT_EPSILON, "engine strip position deviates from the recorded profile: " + strip["name"])


func _intersects_lane(center: Vector3, half: Vector3, lane_min: Vector3, lane_max: Vector3) -> bool:
	return not (
		center.x + half.x < lane_min.x
		or center.x - half.x > lane_max.x
		or center.y + half.y < lane_min.y
		or center.y - half.y > lane_max.y
		or center.z + half.z < lane_min.z
		or center.z - half.z > lane_max.z
	)


func _collision_signature(room: Node3D) -> Dictionary:
	var result := {}
	for group_name in ["AuthoredBoundaries", "AuthoredObstacles"]:
		var group := room.get_node(group_name)
		var entries := {}
		for child in group.get_children():
			if not child is StaticBody3D:
				continue
			var shape := child.get_node("Collision") as CollisionShape3D
			var size := Vector3.ZERO
			if shape != null and shape.shape is BoxShape3D:
				size = (shape.shape as BoxShape3D).size
			entries[child.name] = "%s|%s" % [str(child.position), str(size)]
		result[group_name] = entries
	return result


func _visual_names(room: Node3D) -> Dictionary:
	var result := {}
	for child in room.get_node("AuthoredVisuals").get_children():
		if child is MeshInstance3D:
			result[child.name] = str((child as MeshInstance3D).mesh)
	return result


func _walk_and_backtrack(player: CharacterBody3D, room: Node3D) -> void:
	var start := player.global_position
	Input.action_press("move_right")
	await _physics_steps(55)
	Input.action_release("move_right")
	_assert(player.global_position.x > start.x + 1.5, "player did not walk across the courtyard")
	_assert(player.is_on_floor(), "player lost floor support during traversal")
	Input.action_press("move_left")
	await _physics_steps(55)
	Input.action_release("move_left")
	_assert(absf(player.global_position.x - start.x) < 0.8, "player could not backtrack to the spawn lane")
	_assert(_inside_room(player.global_position), "walked player crossed an exposed boundary")


func _check_floor_negative(room: Node3D) -> void:
	var floor_body := room.get_node("AuthoredBoundaries/MainFloorCollision") as StaticBody3D
	floor_body.collision_layer = 0
	_assert(not _ray_hits(room, Vector3(0.0, 3.0, -5.0), Vector3(0.0, -1.0, -5.0)), "missing-floor negative control unexpectedly hit")
	floor_body.collision_layer = 1
	_assert(_ray_hits(room, Vector3(0.0, 3.0, -5.0), Vector3(0.0, -1.0, -5.0)), "floor ray did not recover after reset")


func _check_boundary_negative(room: Node3D) -> void:
	var north := room.get_node("AuthoredBoundaries/NorthWall") as StaticBody3D
	var probe_start := Vector3(0.0, 1.0, 6.0)
	var probe_end := Vector3(0.0, 1.0, 10.0)
	_assert(_ray_hits(room, probe_start, probe_end), "north boundary absent before negative control")
	north.collision_layer = 0
	_assert(not _ray_hits(room, probe_start, probe_end), "escape negative control did not detect an open boundary")
	north.collision_layer = 1
	_assert(_ray_hits(room, probe_start, probe_end), "boundary ray did not recover after reset")
	var walls: Array[StaticBody3D] = []
	for name in BOUNDARY_NAMES:
		var wall := room.get_node("AuthoredBoundaries/%s" % name) as StaticBody3D
		walls.append(wall)
		wall.collision_layer = 0
	_assert(not _ray_hits(room, probe_start, probe_end), "missing-boundary negative control did not detect all walls removed")
	for wall in walls:
		wall.collision_layer = 1
	_assert(_ray_hits(room, probe_start, probe_end), "boundary rays did not recover after restoring all walls")


func _check_reset(room: Node3D, player: CharacterBody3D) -> void:
	player.global_position = Vector3(0.0, -5.0, 0.0)
	var event := InputEventKey.new()
	event.pressed = true
	event.keycode = KEY_R
	room.call("_unhandled_key_input", event)
	_assert(player.global_position.distance_to(SPAWN) < 0.01, "R reset did not return to safe spawn")


func _ray_hits(room: Node3D, start: Vector3, end: Vector3) -> bool:
	var query := PhysicsRayQueryParameters3D.create(start, end)
	return not room.get_world_3d().direct_space_state.intersect_ray(query).is_empty()


func _inside_room(position: Vector3) -> bool:
	return position.x > -3.8 and position.x < 10.8 and position.z > -9.8 and position.z < 7.8


func _physics_steps(count: int) -> void:
	for _index in count:
		await physics_frame


func _assert(condition: bool, message: String) -> void:
	if condition:
		return
	_failed = true
	printerr("SLOT_CANYON_V3_TEST_FAILURE: ", message)
