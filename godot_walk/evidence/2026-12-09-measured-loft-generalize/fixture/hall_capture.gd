extends SceneTree

# Deterministic matched-capture harness for the #383 second-source comparison.
# The same 1.10 m eye, the pinned player camera, the project PSX compositor and
# the same pose-list format are used for the hall loft, the source's existing
# room and the canyon loft; only --scene and --spec change.  Each spec carries
# its own matched pose list, so a candidate's captures cannot drift from its
# documented views.

const DEFAULT_SCENE := "res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1/room.tscn"
const DEFAULT_SPEC := "res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1/geometry_spec.json"

var scene_path := DEFAULT_SCENE
var spec_path := DEFAULT_SPEC
var output_path := ""
var spec: Dictionary = {}
var views_written: Array[Dictionary] = []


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
		await _capture_view(player, camera, view["id"], _pose_from_spec(view), absolute_output)
	_write_manifest(absolute_output, camera)
	print("ISSUE_383_MATCHED_CAPTURES_READY: ", output_path)
	quit(0)


func _pose_from_spec(view: Dictionary) -> Dictionary:
	var position: Array = view["position"]
	var target: Array = view["target"]
	return {
		"id": view["id"],
		"position": Vector3(float(position[0]), float(position[1]), float(position[2])),
		"target": Vector3(float(target[0]), float(target[1]), float(target[2])),
	}


func _settle() -> void:
	for _frame in 120:
		await process_frame


func _capture_view(player: CharacterBody3D, camera: Camera3D, view_id: String, pose: Dictionary, absolute_output: String) -> void:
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
	views_written.append(
		{
			"id": view_id,
			"path": output_path.path_join("%s.png" % view_id),
			"position": _vector(pose["position"]),
			"target": _vector(pose["target"]),
			"width": image.get_width(),
			"height": image.get_height(),
			"sha256": FileAccess.get_sha256(absolute_output.path_join("%s.png" % view_id)),
		}
	)


func _vector(value: Vector3) -> Array[float]:
	return [value.x, value.y, value.z]


func _write_manifest(absolute_output: String, camera: Camera3D) -> void:
	var manifest := {
		"schema_version": 1,
		"task": "#383",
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
		"pose_ids": spec["matched_poses"].map(func(view: Dictionary) -> String: return String(view["id"])),
		"registration_accepted": false,
		"scale_calibrated": false,
		"views": views_written,
	}
	var file := FileAccess.open(absolute_output.path_join("capture_manifest.json"), FileAccess.WRITE)
	if file == null:
		push_error("Could not write capture manifest")
		return
	file.store_string(JSON.stringify(manifest, "\t") + "\n")
