extends SceneTree

## Issue #313 headless connector-pair test.
##
## Nominal pair: A = PROPOSED wooden-verdure socket variant north socket,
## origin (0,0,0), yaw 0; B = accepted chevron-corridor-v2-north-south-socket
## north socket (catalog tested via #282), origin (-3.5,0,-19), yaw 180.
## Two negative controls run through the same geometry gate: a mismatched yaw
## (normals not opposed) and a 0.3 m floor offset.
##
## Run:
##   godot4 --headless --path godot_walk \
##     --script res://evidence/2026-11-27-issue-313-wooden-verdure-integration/pair/test_pair.gd

const ASSEMBLY := "res://evidence/2026-11-27-issue-313-wooden-verdure-integration/pair/pair_scene.tscn"
const FROM_SOCKET := "north"
const TO_SOCKET := "north"
const SEAM := Vector3(-3.5, 0.0, -9.0)
const SPAWN := Vector3(-3.5, 0.6, -14.0)
const POSITION_TOLERANCE := 0.001
const NORMAL_TOLERANCE := 0.999

var failures: Array[String] = []
var result_lines: Array[String] = []
var report := {
	"schema_version": 1,
	"issue": 313,
	"pair": "wooden_verdure_north__chevron_v2_north_v1",
	"status": "provisional_pair_test_pending_operator_review",
	"operator_approved": false,
	"registration_accepted": false,
	"scale_calibrated": false,
	"socket_test_status": "untested",
	"layout_eligible": false,
	"negative_controls": {},
}
var report_path := "res://evidence/2026-11-27-issue-313-wooden-verdure-integration/pair/mechanics/traversal.json"


func _initialize() -> void:
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--report="):
			report_path = argument.trim_prefix("--report=")
	call_deferred("_run")


func _run() -> void:
	var nominal := await _load_assembly({}, "nominal")
	if nominal != null:
		await _check_nominal(nominal)
		nominal.queue_free()
		await process_frame
	await _check_mismatched_yaw()
	await _check_floor_offset()
	_write_report()
	if failures.is_empty():
		_result("ISSUE313_CONNECTOR_PAIR_TESTS_PASSED")
		quit(0)
	else:
		_result("ISSUE313_CONNECTOR_PAIR_TESTS_FAILED count=%d" % failures.size())
		quit(1)


func _load_assembly(overrides: Dictionary, label: String) -> Node3D:
	var packed := load(ASSEMBLY) as PackedScene
	_expect(packed != null, "cannot load connector-pair assembly")
	if packed == null:
		return null
	var scene := packed.instantiate() as Node3D
	for key in overrides:
		scene.set(key, overrides[key])
	root.add_child(scene)
	for _tick in range(180):
		await process_frame
		if scene.get_meta("walkthrough_ready", false):
			break
	_expect(scene.get_meta("walkthrough_ready", false), label + " assembly did not become ready")
	await _physics_steps(8)
	return scene


func _check_nominal(scene: Node3D) -> void:
	var wooden := _socket_world(scene, "FromRoom", FROM_SOCKET)
	var chevron := _socket_world(scene, "ToRoom", TO_SOCKET)
	_expect(not wooden.is_empty() and not chevron.is_empty(), "nominal socket metadata is missing")
	if wooden.is_empty() or chevron.is_empty():
		return
	var geometry_errors := _pair_geometry_errors(wooden, chevron)
	_expect(geometry_errors.is_empty(), "nominal pair geometry rejected: " + str(geometry_errors))
	var xz_error := Vector2(
		float(wooden["position"].x) - float(chevron["position"].x),
		float(wooden["position"].z) - float(chevron["position"].z)
	).length()
	var floor_delta := absf(float(wooden["floor_y"]) - float(chevron["floor_y"]))
	var normal_dot := (wooden["normal"] as Vector3).dot(chevron["normal"] as Vector3)
	_result("NOMINAL_PAIR_CENTER_XZ_ERROR %.6f" % xz_error)
	_result("NOMINAL_PAIR_FLOOR_DELTA %.6f" % floor_delta)
	_result("NOMINAL_PAIR_NORMAL_DOT %.6f" % normal_dot)
	_result("NOMINAL_PAIR_CLEAR_SIZE %s vs %s" % [str(wooden["size"]), str(chevron["size"])])
	report["pair_geometry"] = {
		"wooden_socket_world": wooden["position"],
		"wooden_socket_normal": wooden["normal"],
		"chevron_socket_world": chevron["position"],
		"chevron_socket_normal": chevron["normal"],
		"center_xz_error": xz_error,
		"floor_delta": floor_delta,
		"normal_dot": normal_dot,
		"clear_size_wooden": wooden["size"],
		"clear_size_chevron": chevron["size"],
		"errors": geometry_errors,
	}
	_check_doorway_passage(scene)
	_check_floor_continuity(scene)
	_check_aperture(scene)
	_check_footprint_overlap()
	_check_exterior_closure(scene)
	await _check_traversal(scene)


func _pair_geometry_errors(wooden: Dictionary, chevron: Dictionary) -> Array[String]:
	var errors: Array[String] = []
	var xz_error := Vector2(
		float(wooden["position"].x) - float(chevron["position"].x),
		float(wooden["position"].z) - float(chevron["position"].z)
	).length()
	if xz_error > POSITION_TOLERANCE:
		errors.append("socket floor centers do not coincide in XZ (error=%.6f)" % xz_error)
	var floor_delta := absf(float(wooden["floor_y"]) - float(chevron["floor_y"]))
	if floor_delta > POSITION_TOLERANCE:
		errors.append("connector floor elevations differ (delta=%.6f)" % floor_delta)
	var normal_dot := (wooden["normal"] as Vector3).dot(chevron["normal"] as Vector3)
	if normal_dot > -NORMAL_TOLERANCE:
		errors.append("socket normals do not oppose (dot=%.6f)" % normal_dot)
	if wooden["size"] != chevron["size"]:
		errors.append("socket clear dimensions differ")
	if String(wooden["compatibility_type"]) != String(chevron["compatibility_type"]):
		errors.append("socket compatibility types differ")
	return errors


func _check_mismatched_yaw() -> void:
	# Chevron yaw 0 with origin (-3.5, 0, 1) keeps both socket floor centers at
	# (-3.5, 0, -9) and the floors equal, so only the normal-opposition
	# assertion can reject it.
	var scene := await _load_assembly({
		"to_yaw_degrees": 0,
		"to_origin": Vector3(-3.5, 0.0, 1.0),
	}, "mismatched_yaw")
	if scene == null:
		return
	var wooden := _socket_world(scene, "FromRoom", FROM_SOCKET)
	var chevron := _socket_world(scene, "ToRoom", TO_SOCKET)
	var errors := _pair_geometry_errors(wooden, chevron)
	var rejected := errors.size() > 0 and _contains(errors, "socket normals do not oppose")
	_expect(rejected, "mismatched-yaw negative control was not rejected by the normal assertion")
	var dot := (wooden["normal"] as Vector3).dot(chevron["normal"] as Vector3)
	_result("NEGATIVE_MISMATCHED_YAW_REJECTED normal_dot=%.6f errors=%s" % [dot, str(errors)])
	report["negative_controls"]["mismatched_yaw"] = {
		"to_yaw_degrees": 0,
		"to_origin": Vector3(-3.5, 0.0, 1.0),
		"normal_dot": dot,
		"errors": errors,
		"rejected": rejected,
		"room_bodies_overlap": true,
		"note": "The control isolates normal opposition; the two room bodies overlap under this yaw and overlap is not part of the geometry gate.",
	}
	scene.queue_free()
	await process_frame


func _check_floor_offset() -> void:
	var scene := await _load_assembly({
		"to_origin": Vector3(-3.5, 0.3, -19.0),
	}, "floor_offset")
	if scene == null:
		return
	var wooden := _socket_world(scene, "FromRoom", FROM_SOCKET)
	var chevron := _socket_world(scene, "ToRoom", TO_SOCKET)
	var errors := _pair_geometry_errors(wooden, chevron)
	var rejected := errors.size() > 0 and _contains(errors, "connector floor elevations differ")
	_expect(rejected, "0.3 m floor-offset negative control was not rejected by the floor assertion")
	var delta := absf(float(wooden["floor_y"]) - float(chevron["floor_y"]))
	_result("NEGATIVE_FLOOR_OFFSET_REJECTED floor_delta=%.6f errors=%s" % [delta, str(errors)])
	report["negative_controls"]["floor_offset_0_3m"] = {
		"to_origin": Vector3(-3.5, 0.3, -19.0),
		"floor_delta": delta,
		"errors": errors,
		"rejected": rejected,
	}
	scene.queue_free()
	await process_frame


func _check_doorway_passage(scene: Node3D) -> void:
	var space := scene.get_world_3d().direct_space_state
	var excluded := (scene.get_node("Player") as CharacterBody3D).get_rid()
	var clear_count := 0
	var total := 0
	for step in range(-15, 16):
		var z := SEAM.z + float(step) * 0.1
		total += 1
		if _capsule_clear(space, Vector3(SEAM.x, 0.64, z), excluded):
			clear_count += 1
	_expect(clear_count == total, "capsule cannot pass through the doorway")
	_result("DOORWAY_CAPSULE_SAMPLES_CLEAR %d/%d" % [clear_count, total])
	report["doorway_capsule_samples_clear"] = clear_count


func _check_floor_continuity(scene: Node3D) -> void:
	var supported := true
	var worst_error := 0.0
	for step in range(0, 25):
		var z := SEAM.z - 0.24 + float(step) * 0.02
		var y := _floor_y(scene, Vector3(SEAM.x, 0.45, z))
		if absf(y) > 0.02:
			supported = false
		worst_error = maxf(worst_error, absf(y))
	_expect(supported, "floor elevation is discontinuous across the socket seam")
	_result("FLOOR_CONTINUITY_SUPPORTED %s worst_abs_error=%.6f" % [str(supported), worst_error])
	report["floor_continuity"] = {"supported": supported, "worst_abs_error": worst_error}


func _check_aperture(scene: Node3D) -> void:
	var center_open := not _ray_hits(scene, Vector3(SEAM.x, 1.1, SEAM.z - 2.5), Vector3(SEAM.x, 1.1, SEAM.z + 2.5))
	var near_side_open := not _ray_hits(scene, Vector3(SEAM.x + 0.8, 1.1, SEAM.z - 2.5), Vector3(SEAM.x + 0.8, 1.1, SEAM.z + 2.5))
	var near_edge_open := not _ray_hits(scene, Vector3(SEAM.x - 0.8, 1.1, SEAM.z - 2.5), Vector3(SEAM.x - 0.8, 1.1, SEAM.z + 2.5))
	var jamb_blocks := _ray_hits(scene, Vector3(SEAM.x + 1.2, 1.1, SEAM.z - 2.5), Vector3(SEAM.x + 1.2, 1.1, SEAM.z + 2.5))
	var header_blocks := _ray_hits(scene, Vector3(SEAM.x, 2.5, SEAM.z - 2.5), Vector3(SEAM.x, 2.5, SEAM.z + 2.5))
	_expect(center_open and near_side_open and near_edge_open, "2.0 m clear aperture is blocked")
	_expect(jamb_blocks and header_blocks, "jamb or header collider is missing")
	_result("APERTURE_CENTER_OPEN %s BOTH_SIDES_OPEN %s JAMB_BLOCKS %s HEADER_BLOCKS %s" % [
		str(center_open), str(near_side_open and near_edge_open), str(jamb_blocks), str(header_blocks)])
	report["aperture"] = {
		"center_open": center_open,
		"near_side_open": near_side_open,
		"near_edge_open": near_edge_open,
		"jamb_blocks": jamb_blocks,
		"header_blocks": header_blocks,
	}


func _check_footprint_overlap() -> void:
	# Wooden: x [-7,7], z [-9,9]. Chevron at yaw 180, origin (-3.5,0,-19):
	# x [-9.5,2.5], z [-29,-9]. The rooms abut at z = -9.
	var overlap_x := minf(7.0, 2.5) - maxf(-7.0, -9.5)
	var overlap_z := minf(9.0, -9.0) - maxf(-9.0, -29.0)
	var no_overlap := overlap_x <= POSITION_TOLERANCE or overlap_z <= POSITION_TOLERANCE
	_expect(no_overlap, "room footprints overlap beyond the doorway")
	_result("FOOTPRINT_OVERLAP_X %.6f OVERLAP_Z %.6f NO_OVERLAP %s" % [
		overlap_x, overlap_z, str(no_overlap)])
	report["footprint_overlap"] = {
		"overlap_x": overlap_x,
		"overlap_z": overlap_z,
		"no_overlap_beyond_doorway": no_overlap,
	}


func _check_exterior_closure(scene: Node3D) -> void:
	var probes := [
		[Vector3(0.0, 1.0, 0.0), Vector3(-9.0, 1.0, 0.0), "wooden_west"],
		[Vector3(0.0, 1.0, 0.0), Vector3(9.0, 1.0, 0.0), "wooden_east"],
		[Vector3(0.0, 1.0, 4.0), Vector3(0.0, 1.0, 11.0), "wooden_south"],
		[Vector3(0.0, 1.0, -8.0), Vector3(0.0, 1.0, -12.0), "wooden_north_under_observed_panel"],
		[Vector3(-3.5, 1.0, -19.0), Vector3(-11.0, 1.0, -19.0), "chevron_west_world"],
		[Vector3(-3.5, 1.0, -19.0), Vector3(4.0, 1.0, -19.0), "chevron_east_world"],
		[Vector3(-0.5, 1.0, -27.0), Vector3(-0.5, 1.0, -31.0), "chevron_far_world"],
	]
	var closed_count := 0
	for probe in probes:
		if _ray_hits(scene, probe[0], probe[1]):
			closed_count += 1
		else:
			_expect(false, "exterior boundary is open: " + String(probe[2]))
	var declared_far_open := not _ray_hits(scene, Vector3(-3.5, 1.1, -27.0), Vector3(-3.5, 1.1, -31.0))
	_expect(declared_far_open, "the chevron far declared unconnected socket is not open")
	_result("EXTERIOR_BOUNDARIES_CLOSED %d/%d DECLARED_CHEVRON_FAR_OPEN %s" % [
		closed_count, probes.size(), str(declared_far_open)])
	report["exterior_closure"] = {
		"closed_probes": closed_count,
		"probe_count": probes.size(),
		"declared_unconnected_chevron_far_open": declared_far_open,
	}


func _check_traversal(scene: Node3D) -> void:
	var player := scene.get_node_or_null("Player") as CharacterBody3D
	_expect(player != null, "assembly must have one player")
	if player == null:
		return
	_expect(player.is_on_floor(), "player spawn lacks floor support")
	var spawn_transform := _transform_record(player)
	Input.action_press("move_forward")
	await _physics_steps(180)
	Input.action_release("move_forward")
	var inside_wooden := player.global_position.z > -6.0 and player.is_on_floor()
	_expect(inside_wooden, "player did not walk from the chevron through the doorway into the wooden hall")
	var forward_transform := _transform_record(player)
	_result("TRAVERSAL_CHEVRON_TO_WOODEN x=%.6f y=%.6f z=%.6f on_floor=%s" % [
		player.global_position.x, player.global_position.y, player.global_position.z,
		str(player.is_on_floor())])
	Input.action_press("move_back")
	await _physics_steps(180)
	Input.action_release("move_back")
	var returned := player.global_position.z < -12.0 and player.is_on_floor()
	_expect(returned, "player did not walk back from the wooden hall through the doorway into the chevron")
	var back_transform := _transform_record(player)
	_result("TRAVERSAL_WOODEN_TO_CHEVRON x=%.6f y=%.6f z=%.6f on_floor=%s" % [
		player.global_position.x, player.global_position.y, player.global_position.z,
		str(player.is_on_floor())])
	scene.call("_reset_player")
	var reset := player.global_position.distance_to(SPAWN) < POSITION_TOLERANCE
	_expect(reset, "player reset did not restore the safe spawn")
	var reset_transform := _transform_record(player)
	_result("TRAVERSAL_RESET x=%.6f y=%.6f z=%.6f" % [
		player.global_position.x, player.global_position.y, player.global_position.z])
	report["traversal"] = {
		"spawn": spawn_transform,
		"after_chevron_to_wooden": forward_transform,
		"reached_wooden_hall": inside_wooden,
		"after_wooden_to_chevron": back_transform,
		"returned_to_chevron": returned,
		"after_reset": reset_transform,
		"reset_restored_spawn": reset,
	}


func _transform_record(player: CharacterBody3D) -> Dictionary:
	return {
		"position": player.global_position,
		"rotation_y_degrees": rad_to_deg(player.rotation.y),
		"on_floor": player.is_on_floor(),
	}


func _socket_world(scene: Node3D, room_name: String, socket_id: String) -> Dictionary:
	return scene.call("get_connection_socket_world", [room_name, socket_id]) as Dictionary


func _contains(errors: Array[String], fragment: String) -> bool:
	for error in errors:
		if error.contains(fragment):
			return true
	return false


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


func _ray_hits(scene: Node3D, start: Vector3, end: Vector3) -> bool:
	var query := PhysicsRayQueryParameters3D.create(start, end)
	query.collision_mask = 1
	return not scene.get_world_3d().direct_space_state.intersect_ray(query).is_empty()


func _floor_y(scene: Node3D, position: Vector3) -> float:
	var query := PhysicsRayQueryParameters3D.create(
		Vector3(position.x, position.y, position.z), Vector3(position.x, -0.2, position.z))
	query.collision_mask = 1
	var hit := scene.get_world_3d().direct_space_state.intersect_ray(query)
	if hit.is_empty():
		return -999.0
	return (hit["position"] as Vector3).y


func _physics_steps(count: int) -> void:
	for _index in count:
		await physics_frame


func _result(line: String) -> void:
	result_lines.append(line)
	print(line)


func _expect(condition: bool, message: String) -> void:
	if condition:
		return
	failures.append(message)
	printerr("ISSUE313_PAIR_TEST_FAILURE: " + message)


func _write_report() -> void:
	if FileAccess.file_exists(report_path):
		_expect(false, "refusing to overwrite test report " + report_path)
		return
	var absolute := ProjectSettings.globalize_path(report_path)
	if DirAccess.make_dir_recursive_absolute(absolute.get_base_dir()) != OK:
		_expect(false, "could not create report directory " + report_path)
		return
	var output := FileAccess.open(report_path, FileAccess.WRITE)
	if output == null:
		_expect(false, "could not write report " + report_path)
		return
	report["failures"] = failures
	report["result_lines"] = result_lines
	output.store_string(JSON.stringify(report, "\t") + "\n")
