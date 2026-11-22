extends SceneTree

# Supplementary paired-capture harness for issue 288 operator visual review.
# The frozen issue-273 harness only captures steep upward views; this sibling
# harness adds eye-height, near-horizontal west-wall poses. The exact same
# poses are used for the v2 baseline and the v3 variant; only --scene differs.
# Camera settings come from the hash-pinned player.tscn, as in issue 273.

const DEFAULT_SCENE := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v3/room.tscn"
const VIEWS := [
	{"id": "west_wall_eye_level", "position": Vector3(-1.0, 0.6, -2.0), "target": Vector3(-4.0, 0.6, -1.0)},
	{"id": "west_wall_eye_slight_up", "position": Vector3(-1.0, 0.6, -2.0), "target": Vector3(-4.0, 1.6, 0.0)},
	{"id": "west_wall_eye_grazing", "position": Vector3(0.6, 0.6, -4.5), "target": Vector3(-4.0, 1.4, 1.0)},
]
const WALK_PATH := []

var scene_path := DEFAULT_SCENE
var output_path := ""
var views_written: Array[Dictionary] = []


func _initialize() -> void:
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--scene="):
			scene_path = argument.trim_prefix("--scene=")
		elif argument.begins_with("--out="):
			output_path = argument.trim_prefix("--out=")
	if output_path.is_empty():
		printerr("An --out= path is required")
		quit(2)
		return
	call_deferred("_capture")


func _capture() -> void:
	var absolute_output := ProjectSettings.globalize_path(output_path)
	if DirAccess.dir_exists_absolute(absolute_output) or FileAccess.file_exists(absolute_output):
		printerr("Refusing to overwrite capture output: ", output_path)
		quit(2)
		return
	var packed := load(scene_path) as PackedScene
	if packed == null:
		printerr("Could not load candidate room scene: ", scene_path)
		quit(1)
		return
	var room := packed.instantiate() as Node3D
	root.add_child(room)
	var player := room.get_node("Player") as CharacterBody3D
	var camera := room.get_node("Player/Head/Camera3D") as Camera3D
	player.set_physics_process(false)
	DirAccess.make_dir_recursive_absolute(absolute_output)
	await _settle()
	for view: Dictionary in VIEWS:
		await _capture_view(player, camera, view, absolute_output)
	_write_manifest(absolute_output, camera)
	print("ISSUE_288_EYE_HEIGHT_CAPTURES_READY: ", output_path)
	quit(0)


func _settle() -> void:
	for _frame in 120:
		await process_frame


func _capture_view(player: CharacterBody3D, camera: Camera3D, view: Dictionary, absolute_output: String) -> void:
	player.global_position = view["position"]
	camera.look_at(view["target"], Vector3.UP)
	for _frame in 18:
		await process_frame
	# Re-orient after the transform settles, as in the issue-273 harness.
	camera.look_at(view["target"], Vector3.UP)
	await process_frame
	var image := root.get_texture().get_image()
	if image.is_empty():
		push_error("Capture viewport was empty for %s" % view["id"])
		return
	var error := image.save_png(absolute_output.path_join("%s.png" % view["id"]))
	if error != OK:
		push_error("Could not save capture %s (error %d)" % [view["id"], error])
		return
	views_written.append({
		"id": view["id"],
		"path": output_path.path_join("%s.png" % view["id"]),
		"position": _vector(view["position"]),
		"target": _vector(view["target"]),
		"width": image.get_width(),
		"height": image.get_height(),
	})


func _vector(value: Vector3) -> Array[float]:
	return [value.x, value.y, value.z]


func _write_manifest(absolute_output: String, camera: Camera3D) -> void:
	var manifest := {
		"scene": scene_path,
		"renderer": "Godot Forward+ Vulkan with the project PSX compositor",
		"panorama_role": "camera-centered background visual; no spatial parallax",
		"camera": {"fov_degrees": camera.fov, "near": camera.near, "far": camera.far, "basis": "Player/Head/Camera3D from the hash-pinned player.tscn"},
		"registration_accepted": false,
		"scale_calibrated": false,
		"views": views_written,
		"walk_path": [],
	}
	var file := FileAccess.open(absolute_output.path_join("eye_height_capture_manifest.json"), FileAccess.WRITE)
	if file == null:
		push_error("Could not write eye-height capture manifest")
		return
	file.store_string(JSON.stringify(manifest, "\t") + "\n")
