extends SceneTree

## Render a walking-baseline frame sequence along a world-space path (#355).
##
## The #352 capture renders four fixed views derived from a splat contract. That
## is enough to compare routes, but it gives a reconstruction almost no camera
## translation. This capture instead moves one camera along a real polyline
## through the accepted corridor, saving every frame of the walk so a pose
## estimator sees genuine forward baseline with heavy overlap.
##
## The path is supplied as JSON so the geometry stays in the Python driver and
## this script performs only deterministic rendering:
##
##   {
##     "resolution": [1920, 1080],
##     "fov": 70.0,
##     "frames": 90,
##     "waypoints": [
##       {"position": [x, y, z], "look_at": [x, y, z]},
##       ...
##     ]
##   }
##
## Usage::
##
##   godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 \
##     --script res://scripts/capture_walking_path.gd -- \
##     --scene=res://scenes/corridor.tscn \
##     --path-json=/abs/walk.json \
##     --out=/abs/frames
##
## Writes `<out>/frame_0000.png` ... and `<out>/frames_manifest.json` with each
## frame's SHA-256, camera transform and the engine/GPU identity.

const SETTLE_FRAMES := 3

var _scene_path := ""
var _path_json := ""
var _out_dir := ""


func _initialize() -> void:
	_parse_arguments()
	if _scene_path.is_empty() or _path_json.is_empty() or _out_dir.is_empty():
		printerr("FAIL: pass --scene= --path-json= --out= after --")
		quit(2)
		return
	call_deferred("_run")


func _parse_arguments() -> void:
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--scene="):
			_scene_path = argument.trim_prefix("--scene=")
		elif argument.begins_with("--path-json="):
			_path_json = argument.trim_prefix("--path-json=")
		elif argument.begins_with("--out="):
			_out_dir = argument.trim_prefix("--out=")


func _run() -> void:
	var plan := _read_json(_path_json)
	if plan.is_empty():
		printerr("FAIL: cannot read %s" % _path_json)
		quit(2)
		return
	var waypoints: Array = plan.get("waypoints", [])
	if waypoints.size() < 2:
		printerr("FAIL: need at least two waypoints")
		quit(2)
		return
	# The window manager can shrink the client area below --resolution, so the
	# frames render into a fixed-size SubViewport instead of the window. The
	# frame set's resolution is part of the provenance contract.
	var resolution: Array = plan.get("resolution", [1920, 1080])
	var viewport := SubViewport.new()
	viewport.name = "WalkingCaptureViewport"
	viewport.size = Vector2i(int(resolution[0]), int(resolution[1]))
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	viewport.render_target_clear_mode = SubViewport.CLEAR_MODE_ALWAYS
	root.add_child(viewport)
	await process_frame
	var scene: PackedScene = load(_scene_path)
	if scene == null:
		printerr("FAIL: cannot load %s" % _scene_path)
		quit(2)
		return
	var instance: Node = scene.instantiate()
	viewport.add_child(instance)
	await process_frame
	_hide_overlays(instance)

	var camera := Camera3D.new()
	camera.name = "WalkingCaptureCamera"
	camera.fov = float(plan.get("fov", 70.0))
	camera.near = 0.05
	camera.far = 500.0
	viewport.add_child(camera)
	camera.current = true

	DirAccess.make_dir_recursive_absolute(_out_dir)
	var samples := _sample_path(waypoints, int(plan.get("frames", 90)))
	var captures: Array[Dictionary] = []
	for index in range(samples.size()):
		var sample: Dictionary = samples[index]
		camera.global_transform = _look_at(sample["position"], sample["look_at"])
		for _frame in SETTLE_FRAMES:
			await process_frame
		var image: Image = viewport.get_texture().get_image()
		var path := "%s/frame_%04d.png" % [_out_dir, index]
		var error := image.save_png(path)
		captures.append({
			"index": index,
			"file": path.get_file(),
			"path": path,
			"position": [sample["position"].x, sample["position"].y, sample["position"].z],
			"look_at": [sample["look_at"].x, sample["look_at"].y, sample["look_at"].z],
			"sha256": _sha256_file(path) if error == OK else "",
			"save_error": error,
		})
		if index % 15 == 0:
			print("captured %d/%d %s" % [index + 1, samples.size(), path])

	var receipt := {
		"scene": _scene_path,
		"path_json": _path_json,
		"engine_version": Engine.get_version_info()["string"],
		"rendering_driver": RenderingServer.get_video_adapter_name(),
		"rendering_api": RenderingServer.get_video_adapter_api_version(),
		"resolution": [
			viewport.size.x,
			viewport.size.y,
		],
		"frames": captures.size(),
		"captures": captures,
	}
	_write_json("%s/frames_manifest.json" % _out_dir, receipt)
	print("OK: rendered %d frames to %s" % [captures.size(), _out_dir])
	quit(0)


func _hide_overlays(instance: Node) -> void:
	## The production scenes print a live-position HUD and carry a player camera.
	## Both would leak into every frame and bias a pose estimator, so they are
	## hidden rather than baked in.
	for node in _all_nodes(instance):
		if node is CanvasLayer:
			(node as CanvasLayer).visible = false
		elif node is Control:
			(node as Control).visible = false


func _all_nodes(node: Node) -> Array[Node]:
	var nodes: Array[Node] = [node]
	for child in node.get_children():
		nodes.append_array(_all_nodes(child))
	return nodes


func _sample_path(waypoints: Array, frame_count: int) -> Array[Dictionary]:
	## Walk the polyline at constant arc-length spacing, looking along the tangent
	## between the current and next waypoint's look target.
	var positions: Array[Vector3] = []
	var targets: Array[Vector3] = []
	for waypoint: Dictionary in waypoints:
		positions.append(_to_vector(waypoint.get("position", [0, 0, 0])))
		targets.append(_to_vector(waypoint.get("look_at", [0, 0, 1])))
	var lengths: Array[float] = [0.0]
	var total := 0.0
	for index in range(1, positions.size()):
		total += positions[index].distance_to(positions[index - 1])
		lengths.append(total)
	var samples: Array[Dictionary] = []
	for frame in range(max(frame_count, 2)):
		var distance := 0.0 if frame_count <= 1 else total * float(frame) / float(frame_count - 1)
		samples.append(_sample_at(positions, targets, lengths, distance))
	return samples


func _sample_at(
	positions: Array[Vector3],
	targets: Array[Vector3],
	lengths: Array[float],
	distance: float,
) -> Dictionary:
	var segment := lengths.size() - 2
	for index in range(1, lengths.size()):
		if distance <= lengths[index]:
			segment = index - 1
			break
	var start: float = lengths[segment]
	var end: float = lengths[segment + 1]
	var span := end - start
	var t := 0.0 if span <= 0.0 else clampf((distance - start) / span, 0.0, 1.0)
	return {
		"position": positions[segment].lerp(positions[segment + 1], t),
		"look_at": targets[segment].lerp(targets[segment + 1], t),
	}


func _to_vector(value: Array) -> Vector3:
	return Vector3(float(value[0]), float(value[1]), float(value[2]))


func _look_at(from: Vector3, to: Vector3) -> Transform3D:
	if from.is_equal_approx(to):
		to = from + Vector3(0.0, 0.0, 1.0)
	var transform := Transform3D(Basis(), from)
	return transform.looking_at(to, Vector3.UP)


func _read_json(path: String) -> Dictionary:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return {}
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	return parsed if parsed is Dictionary else {}


func _write_json(path: String, payload: Dictionary) -> void:
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		printerr("FAIL: cannot write %s" % path)
		return
	file.store_string(JSON.stringify(payload, "\t"))


func _sha256_file(path: String) -> String:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return ""
	var context := HashingContext.new()
	if context.start(HashingContext.HASH_SHA256) != OK:
		return ""
	while file.get_position() < file.get_length():
		context.update(file.get_buffer(65536))
	return context.finish().hex_encode()
