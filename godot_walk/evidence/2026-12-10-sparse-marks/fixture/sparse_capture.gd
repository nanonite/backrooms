extends SceneTree

# Deterministic matched-capture harness for issue 393.
#
# The pose list is read from the room's own geometry spec, and every arm copies
# the base room's spec verbatim, so the three arms cannot drift by one pose or
# one camera field.  The optional --poses= filter restricts a run to the poses
# named in the #389 note (a short, walking and grazing view).  The eye height,
# camera (hash-pinned player.tscn) and PSX compositor come from the room scene,
# not from this harness.

const WALK_FRACTIONS := [0.1, 0.45, 0.65, 0.9]
const WALK_IDS := ["walk_00_entry", "walk_01_mid", "walk_02_turn", "walk_03_exit"]
const EYE_HEIGHT_M := 1.10

var scene_path := ""
var spec_path := ""
var output_path := ""
var pose_filter: Array[String] = []
var tag := ""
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
		elif argument.begins_with("--poses="):
			for value in argument.trim_prefix("--poses=").split(",", false):
				pose_filter.append(value.strip_edges())
		elif argument.begins_with("--tag="):
			tag = argument.trim_prefix("--tag=")
	if scene_path.is_empty() or spec_path.is_empty() or output_path.is_empty():
		printerr("--scene= --spec= and --out= are required")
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
	var seen: Dictionary = {}
	for view: Dictionary in spec["matched_poses"]:
		var view_id := String(view["id"])
		if not pose_filter.is_empty() and not pose_filter.has(view_id):
			continue
		var pose := _pose_from_spec(view)
		seen[view_id] = true
		await _capture_view(player, camera, pose, absolute_output)
	for index in WALK_FRACTIONS.size():
		var walk_id: String = WALK_IDS[index]
		if seen.has(walk_id):
			continue
		if not pose_filter.is_empty() and not pose_filter.has(walk_id):
			continue
		var pose := _walk_pose(float(WALK_FRACTIONS[index]), walk_id)
		await _capture_view(player, camera, pose, absolute_output)
	_write_manifest(absolute_output, camera)
	print("ISSUE_393_SPARSE_CAPTURES_READY: ", output_path)
	quit(0)


func _pose_from_spec(view: Dictionary) -> Dictionary:
	var position: Array = view["position"]
	var target: Array = view["target"]
	return {
		"id": String(view["id"]),
		"position": Vector3(float(position[0]), float(position[1]), float(position[2])),
		"target": Vector3(float(target[0]), float(target[1]), float(target[2])),
	}


func _walk_pose(fraction: float, view_id: String) -> Dictionary:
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
	var start: Array = _station_position(lower)
	var finish: Array = _station_position(upper)
	var x := lerpf(float(start[0]), float(finish[0]), ratio)
	var z := lerpf(float(start[1]), float(finish[1]), ratio)
	var heading := lerp_angle(float(lower["heading_radians"]), float(upper["heading_radians"]), ratio)
	var direction := Vector3(sin(heading), 0.0, cos(heading))
	var position := Vector3(x, 0.6, z)
	return {
		"id": view_id,
		"position": position,
		"target": position + direction * 6.0 + Vector3(0.0, 0.6, 0.0),
	}


func _station_position(station: Dictionary) -> Array:
	if station.has("path_position_m"):
		return station["path_position_m"] as Array
	return station["position"] as Array


func _settle() -> void:
	for _frame in 120:
		await process_frame


func _capture_view(player: CharacterBody3D, camera: Camera3D, pose: Dictionary, absolute_output: String) -> void:
	player.global_position = pose["position"]
	camera.look_at(pose["target"], Vector3.UP)
	for _frame in 18:
		await process_frame
	camera.look_at(pose["target"], Vector3.UP)
	await process_frame
	var image := root.get_texture().get_image()
	if image.is_empty():
		push_error("Capture viewport was empty for %s" % String(pose["id"]))
		return
	var error := image.save_png(absolute_output.path_join("%s.png" % String(pose["id"])))
	if error != OK:
		push_error("Could not save capture %s (error %d)" % [pose["id"], error])
		return
	views_written.append(
		{
			"id": String(pose["id"]),
			"path": output_path.path_join("%s.png" % String(pose["id"])),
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
		"schema_version": 1,
		"task": "#393",
		"tag": tag,
		"scene": scene_path,
		"renderer": "Godot Forward+ Vulkan with the project PSX compositor",
		"camera": {
			"fov_degrees": camera.fov,
			"near": camera.near,
			"far": camera.far,
			"basis": "Player/Head/Camera3D from the hash-pinned player.tscn",
			"eye_height_m": EYE_HEIGHT_M,
		},
		"geometry_spec": spec_path,
		"geometry_spec_sha256": FileAccess.get_sha256(spec_path),
		"pose_filter": pose_filter,
		"registration_accepted": false,
		"scale_calibrated": false,
		"views": views_written,
	}
	var file := FileAccess.open(absolute_output.path_join("capture_manifest.json"), FileAccess.WRITE)
	if file == null:
		push_error("Could not write capture manifest")
		return
	file.store_string(JSON.stringify(manifest, "\t") + "\n")
