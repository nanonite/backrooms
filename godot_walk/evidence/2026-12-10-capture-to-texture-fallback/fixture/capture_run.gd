extends SceneTree

# Deterministic matched-capture harness for issue 394 (capture-to-texture
# fallback). It reuses the #386 nine-pose protocol byte-for-byte: the five
# matched poses and four walk fractions are read from the candidate spec, the
# eye height is 1.10 m and the scene is rendered through the project PSX
# compositor. Only --scene/--spec/--out change between arms.

const DEFAULT_SCENE := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/room.tscn"
const DEFAULT_SPEC := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/geometry_spec.json"
const WALK_FRACTIONS := [0.1, 0.45, 0.65, 0.9]
const WALK_IDS := ["walk_00_entry", "walk_01_mid", "walk_02_turn", "walk_03_exit"]

var scene_path := DEFAULT_SCENE
var spec_path := DEFAULT_SPEC
var output_path := ""
var spec: Dictionary = {}
var views_written: Array[Dictionary] = []
var walk_written: Array[Dictionary] = []


func _initialize() -> void:
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--scene="):
			scene_path = argument.trim_prefix("--scene=")
		elif argument.begins_with("--spec="):
			spec_path = argument.trim_prefix("--spec=")
		elif argument.begins_with("--out="):
			output_path = argument.trim_prefix("--out=")
	if output_path.is_empty():
		printerr("An --out= path is required")
		quit(2)
		return
	spec = _load_spec()
	if spec.is_empty():
		quit(3)
		return
	call_deferred("_capture")


func _load_spec() -> Dictionary:
	var file := FileAccess.open(spec_path, FileAccess.READ)
	if file == null:
		printerr("Could not read geometry spec: ", spec_path)
		return {}
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	file.close()
	if not parsed is Dictionary:
		printerr("Could not parse geometry spec: ", spec_path)
		return {}
	return parsed as Dictionary


func _capture() -> void:
	var absolute_output := ProjectSettings.globalize_path(output_path)
	if DirAccess.dir_exists_absolute(absolute_output) or FileAccess.file_exists(absolute_output):
		printerr("Refusing to overwrite capture output: ", output_path)
		quit(2)
		return
	var packed := load(scene_path) as PackedScene
	if packed == null:
		printerr("Could not load room scene: ", scene_path)
		quit(1)
		return
	var room := packed.instantiate() as Node3D
	root.add_child(room)
	var player := room.get_node("Player") as CharacterBody3D
	var camera := room.get_node("Player/Head/Camera3D") as Camera3D
	player.set_physics_process(false)
	DirAccess.make_dir_recursive_absolute(absolute_output)
	await _settle()
	for view: Dictionary in spec["matched_poses"]:
		await _capture_view(player, camera, view["id"], _pose_from_spec(view), absolute_output, views_written)
	for index in WALK_FRACTIONS.size():
		var pose := _walk_pose(float(WALK_FRACTIONS[index]))
		await _capture_view(player, camera, WALK_IDS[index], pose, absolute_output, walk_written)
	_write_manifest(absolute_output, camera)
	print("ISSUE_394_CAPTURE_RUN_READY: ", output_path)
	quit(0)


func _pose_from_spec(view: Dictionary) -> Dictionary:
	var position: Array = view["position"]
	var target: Array = view["target"]
	return {
		"id": view["id"],
		"position": Vector3(float(position[0]), float(position[1]), float(position[2])),
		"target": Vector3(float(target[0]), float(target[1]), float(target[2])),
	}


func _walk_pose(fraction: float) -> Dictionary:
	var stations: Array = spec["stations"]
	var length := float((spec["authored_path"] as Dictionary)["length_m"])
	var distance := length * fraction
	var lower: Dictionary = stations[0]
	var upper: Dictionary = stations[stations.size() - 1]
	for index in stations.size() - 1:
		var first: Dictionary = stations[index]
		var second: Dictionary = stations[index + 1]
		if float(first["arc_length_m"]) <= distance and distance <= float(second["arc_length_m"]):
			lower = first
			upper = second
			break
	var span := maxf(float(upper["arc_length_m"]) - float(lower["arc_length_m"]), 1e-6)
	var ratio := clampf((distance - float(lower["arc_length_m"])) / span, 0.0, 1.0)
	var start: Array = lower["position"]
	var finish: Array = upper["position"]
	var x := lerpf(float(start[0]), float(finish[0]), ratio)
	var z := lerpf(float(start[1]), float(finish[1]), ratio)
	var heading := lerp_angle(float(lower["heading_radians"]), float(upper["heading_radians"]), ratio)
	var direction := Vector3(sin(heading), 0.0, cos(heading))
	var position := Vector3(x, 0.6, z)
	return {
		"id": "",
		"position": position,
		"target": position + direction * 6.0 + Vector3(0.0, 0.6, 0.0),
	}


func _settle() -> void:
	for _frame in 120:
		await process_frame


func _capture_view(player: CharacterBody3D, camera: Camera3D, view_id: String, pose: Dictionary, absolute_output: String, target: Array[Dictionary]) -> void:
	player.global_position = pose["position"]
	camera.look_at(pose["target"], Vector3.UP)
	for _frame in 18:
		await process_frame
	camera.look_at(pose["target"], Vector3.UP)
	await process_frame
	var image := root.get_texture().get_image()
	if image.is_empty():
		push_error("Capture viewport was empty for %s" % view_id)
		return
	var error := image.save_png(absolute_output.path_join("%s.png" % view_id))
	if error != OK:
		push_error("Could not save capture %s (error %d)" % [view_id, error])
		return
	target.append(
		{
			"id": view_id,
			"path": output_path.path_join("%s.png" % view_id),
			"position": _vector(pose["position"]),
			"target": _vector(pose["target"]),
			"width": image.get_width(),
			"height": image.get_height(),
		}
	)


func _vector(value: Vector3) -> Array[float]:
	return [value.x, value.y, value.z]


func _write_manifest(absolute_output: String, camera: Camera3D) -> void:
	var manifest := {
		"scene": scene_path,
		"renderer": "Godot Forward+ Vulkan with the project PSX compositor",
		"panorama_role": "camera-centered background visual; no spatial parallax",
		"camera": {
			"fov_degrees": camera.fov,
			"near": camera.near,
			"far": camera.far,
			"basis": "Player/Head/Camera3D from the hash-pinned player.tscn",
			"eye_height_m": 1.10,
		},
		"geometry_spec": spec_path,
		"geometry_spec_sha256": FileAccess.get_sha256(spec_path),
		"registration_accepted": false,
		"scale_calibrated": false,
		"views": views_written,
		"walk_path": walk_written,
	}
	var file := FileAccess.open(absolute_output.path_join("capture_manifest.json"), FileAccess.WRITE)
	if file == null:
		push_error("Could not write capture manifest")
		return
	file.store_string(JSON.stringify(manifest, "\t") + "\n")
