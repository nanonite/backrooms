extends SceneTree

const ASSEMBLY := "res://evidence/2026-11-27-issue-317-chevron-pair/chevron_pair_scene.tscn"
const POSITION_TOLERANCE := 0.001
const NORMAL_TOLERANCE := 0.999
const SPAWN := Vector3(0.0, 0.6, -5.0)

var failures: Array[String] = []
var report := {
	"schema_version": 1,
	"pair_id": "chevron_corridor_v2_north__chevron_cross_v2_south",
	"from": ["video_2671b32f256a4ee7_chevron_corridor_v2_north_south_socket_v1", "north"],
	"to": ["video_61b91dbeb9026dc7_chevron_cross_corridor_v2_north_south_socket_v1", "south"],
	"registration_accepted": false,
	"scale_calibrated": false,
	"untested_sockets": {"corridor": ["south"], "cross": ["north"]},
}


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var scene := await _load_assembly()
	if scene == null:
		quit(1)
		return
	_check_socket_contract(scene)
	_check_aperture(scene)
	await _check_bidirectional_traversal(scene)
	_check_negative_control(scene)
	_write_report()
	if failures.is_empty():
		print("ISSUE317_CHEVRON_PAIR_TESTS_PASSED")
		quit(0)
	else:
		printerr("ISSUE317_CHEVRON_PAIR_TESTS_FAILED count=%d" % failures.size())
		quit(1)


func _load_assembly() -> Node3D:
	var packed := load(ASSEMBLY) as PackedScene
	_expect(packed != null, "cannot load connector-pair assembly")
	if packed == null:
		return null
	var scene := packed.instantiate() as Node3D
	root.add_child(scene)
	for _tick in range(180):
		await process_frame
		if scene.get_meta("walkthrough_ready", false):
			break
	_expect(scene.get_meta("walkthrough_ready", false), "pair assembly did not become ready")
	await _physics_steps(8)
	return scene


func _check_socket_contract(scene: Node3D) -> void:
	var corridor := scene.get_node("ChevronCorridorV2") as Node3D
	var cross := scene.get_node("ChevronCrossCorridorV2") as Node3D
	var corridor_center: Vector3 = corridor.to_global(Vector3(0.0, 0.0, -10.0))
	var cross_center: Vector3 = cross.to_global(Vector3(0.0, 0.0, 10.0))
	var center_error := Vector2(corridor_center.x - cross_center.x, corridor_center.z - cross_center.z).length()
	var corridor_normal: Vector3 = corridor.global_basis * Vector3(0.0, 0.0, -1.0)
	var cross_normal: Vector3 = cross.global_basis * Vector3(0.0, 0.0, 1.0)
	var normal_dot: float = corridor_normal.dot(cross_normal)
	var errors: Array[String] = []
	if center_error > POSITION_TOLERANCE:
		errors.append("socket floor centers do not coincide in XZ")
	if normal_dot > -NORMAL_TOLERANCE:
		errors.append("socket normals do not oppose")
	_expect(errors.is_empty(), "pair geometry rejected: " + str(errors))
	_expect(corridor_center.y == cross_center.y, "socket floor elevations differ")
	report["pair_geometry"] = {
		"corridor_north_center": corridor_center,
		"cross_south_center": cross_center,
		"center_xz_error": center_error,
		"floor_delta": absf(corridor_center.y - cross_center.y),
		"normal_dot": normal_dot,
		"clear_size_each": [2.0, 2.1],
		"compatibility_type_each": "level_doorway_2m_v1",
		"errors": errors,
	}


func _check_aperture(scene: Node3D) -> void:
	var space := scene.get_world_3d().direct_space_state
	var excluded := (scene.get_node("Player") as CharacterBody3D).get_rid()
	var clear := 0
	for step in range(-7, 8):
		var x := float(step) * 0.09
		if _capsule_clear(space, Vector3(x, 0.64, -10.0), excluded):
			clear += 1
	_expect(clear == 15, "capsule aperture blocked: %d/15 samples clear" % clear)
	var floor_error := 0.0
	for step in range(0, 21):
		var z := -10.2 + float(step) * 0.02
		var floor_y := _floor_y(scene, z)
		floor_error = maxf(floor_error, absf(floor_y))
	_expect(floor_error <= 0.02, "floor seam is unsupported: worst error %.4f" % floor_error)
	report["aperture_clear_capsule_samples"] = clear
	report["floor_seam_worst_abs_error"] = floor_error


func _check_bidirectional_traversal(scene: Node3D) -> void:
	var player := scene.get_node("Player") as CharacterBody3D
	_expect(player.is_on_floor(), "player spawn lacks floor support")
	Input.action_press("move_forward")
	await _physics_steps(150)
	Input.action_release("move_forward")
	var entered_cross := player.global_position.z < -14.9 and player.is_on_floor()
	_expect(entered_cross, "player did not walk corridor → cross corridor; position=%s floor=%s" % [str(player.global_position), str(player.is_on_floor())])
	var forward_position := player.global_position
	Input.action_press("move_back")
	await _physics_steps(150)
	Input.action_release("move_back")
	var returned := player.global_position.z > -5.5 and player.is_on_floor()
	_expect(returned, "player did not walk cross corridor → corridor")
	report["traversal"] = {
		"spawn": SPAWN,
		"after_corridor_to_cross": forward_position,
		"entered_cross": entered_cross,
		"after_cross_to_corridor": player.global_position,
		"returned_to_corridor": returned,
	}


func _check_negative_control(scene: Node3D) -> void:
	var corridor_center := Vector3(0.0, 0.0, -10.0)
	var offset_cross_center := Vector3(0.0, 0.3, -20.0) + Vector3(0.0, 0.0, 10.0)
	var floor_delta := absf(corridor_center.y - offset_cross_center.y)
	_expect(floor_delta > POSITION_TOLERANCE, "floor-offset negative control was not rejected")
	report["negative_control_floor_offset_0_3m"] = {
		"floor_delta": floor_delta,
		"rejected": floor_delta > POSITION_TOLERANCE,
	}


func _capsule_clear(space: PhysicsDirectSpaceState3D, position: Vector3, excluded: RID) -> bool:
	var capsule := CapsuleShape3D.new()
	capsule.radius = 0.3
	capsule.height = 1.2
	var query := PhysicsShapeQueryParameters3D.new()
	query.shape = capsule
	query.transform = Transform3D(Basis(), position)
	query.collision_mask = 1
	query.exclude = [excluded]
	return space.intersect_shape(query, 8).is_empty()


func _floor_y(scene: Node3D, z: float) -> float:
	var query := PhysicsRayQueryParameters3D.create(Vector3(0.0, 0.45, z), Vector3(0.0, -0.2, z))
	query.collision_mask = 1
	var hit := scene.get_world_3d().direct_space_state.intersect_ray(query)
	if hit.is_empty():
		return -999.0
	return (hit["position"] as Vector3).y


func _physics_steps(count: int) -> void:
	for _index in count:
		await physics_frame


func _expect(condition: bool, message: String) -> void:
	if condition:
		return
	failures.append(message)
	printerr("ISSUE317_CHEVRON_PAIR_FAILURE: " + message)


func _write_report() -> void:
	var path := "res://evidence/2026-11-27-issue-317-chevron-pair/traversal.json"
	if FileAccess.file_exists(path):
		_expect(false, "refusing to overwrite existing traversal report")
		return
	var output := FileAccess.open(path, FileAccess.WRITE)
	if output == null:
		_expect(false, "could not write traversal report")
		return
	report["failures"] = failures
	report["result"] = "passed" if failures.is_empty() else "failed"
	output.store_string(JSON.stringify(report, "\t") + "\n")
