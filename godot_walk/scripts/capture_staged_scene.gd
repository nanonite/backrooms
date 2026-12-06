extends SceneTree

## Generic render capture for a splat-derived Godot scene (#352).
##
## The corridor capture scripts name their own scenes and poses. This one takes
## a staged scene plus its alignment manifest and renders a small fixed view set
## derived from the contract's camera path, so the same views exist for every
## route and two routes can be compared pixel-for-pixel in layout.
##
## Usage::
##
##   godot4 --path godot_walk --rendering-driver vulkan --resolution 960x540 \
##     --script res://scripts/capture_staged_scene.gd -- \
##     --scene=res://assets/<scene>/<scene>.tscn \
##     --manifest=res://assets/<scene>/alignment_manifest.json \
##     --out=/abs/path/captures
##
## Writes `<out>/<view>.png` and `<out>/capture_manifest.json` carrying each
## PNG's SHA-256, the engine/GPU identity, the measured frame rate and the
## renderer's video-memory monitor.

const SETTLE_FRAMES := 20
## Frames used for the frame-rate sample after the scene has settled.
const TIMING_FRAMES := 120

var _scene_path := ""
var _manifest_path := ""
var _out_dir := ""


func _initialize() -> void:
	_parse_arguments()
	if _scene_path.is_empty() or _manifest_path.is_empty() or _out_dir.is_empty():
		printerr("FAIL: pass --scene= --manifest= --out= after --")
		quit(2)
		return
	call_deferred("_run")


func _parse_arguments() -> void:
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--scene="):
			_scene_path = argument.trim_prefix("--scene=")
		elif argument.begins_with("--manifest="):
			_manifest_path = argument.trim_prefix("--manifest=")
		elif argument.begins_with("--out="):
			_out_dir = argument.trim_prefix("--out=")


func _run() -> void:
	var manifest := _read_json(_manifest_path)
	if manifest.is_empty():
		printerr("FAIL: cannot read %s" % _manifest_path)
		quit(2)
		return
	var scene: PackedScene = load(_scene_path)
	if scene == null:
		printerr("FAIL: cannot load %s" % _scene_path)
		quit(2)
		return
	var instance: Node = scene.instantiate()
	root.add_child(instance)
	await process_frame
	_hide_overlays(instance)

	var camera := Camera3D.new()
	camera.name = "CaptureCamera"
	camera.fov = 70.0
	camera.far = 500.0
	root.add_child(camera)
	camera.current = true

	DirAccess.make_dir_recursive_absolute(_out_dir)
	var views := _views(manifest)
	var captures: Array[Dictionary] = []
	for view: Dictionary in views:
		camera.global_transform = view["transform"]
		for _frame in SETTLE_FRAMES:
			await process_frame
		var image: Image = root.get_viewport().get_texture().get_image()
		var path := "%s/%s.png" % [_out_dir, String(view["name"])]
		var error := image.save_png(path)
		captures.append({
			"view": view["name"],
			"path": path,
			"description": view["description"],
			"sha256": _sha256_file(path) if error == OK else "",
			"bytes": _file_size(path) if error == OK else 0,
			"save_error": error,
		})
		print("captured %s -> %s" % [view["name"], path])

	var frames_per_second := await _measure_frame_rate(camera, views[0]["transform"])
	var receipt := {
		"scene": _scene_path,
		"manifest": _manifest_path,
		"engine_version": Engine.get_version_info()["string"],
		"rendering_driver": RenderingServer.get_video_adapter_name(),
		"rendering_api": RenderingServer.get_video_adapter_api_version(),
		"resolution": [root.get_viewport().get_visible_rect().size.x, root.get_viewport().get_visible_rect().size.y],
		"frames_per_second": frames_per_second,
		"video_memory_bytes": int(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED)),
		"splat_count": _splat_count(instance),
		"captures": captures,
	}
	_write_json("%s/capture_manifest.json" % _out_dir, receipt)
	quit(0)


func _hide_overlays(instance: Node) -> void:
	## The staged scene instance carries the production player, whose HUD prints
	## the live position. A capture is compared view-for-view across routes, so
	## the overlay is hidden rather than baked into every frame.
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


func _views(manifest: Dictionary) -> Array[Dictionary]:
	## Deterministic views from the contract: the camera path's two ends, its
	## middle at eye height, and a raised overview. No view depends on a route's
	## own poses beyond the contract, so two routes render comparable frames.
	var contract_cameras: Dictionary = manifest.get("cameras", {})
	var low: Array = contract_cameras.get("world_min", [-1.0, 0.0, -1.0])
	var high: Array = contract_cameras.get("world_max", [1.0, 2.0, 1.0])
	var start := Vector3(float(low[0]), float(low[1]), float(low[2]))
	var end := Vector3(float(high[0]), float(high[1]), float(high[2]))
	var centre := (start + end) * 0.5
	var collider: Dictionary = manifest.get("collider", {})
	var floor_y := float(collider.get("floor_height", centre.y - 1.4))
	var eye := centre
	eye.y = maxf(centre.y, floor_y + 1.5)
	return [
		{
			"name": "path_start",
			"description": "eye height, looking from the first contract camera toward the path centre",
			"transform": _look_at(Vector3(start.x, eye.y, start.z), centre),
		},
		{
			"name": "path_end",
			"description": "eye height, looking from the last contract camera back toward the path centre",
			"transform": _look_at(Vector3(end.x, eye.y, end.z), centre),
		},
		{
			"name": "path_centre",
			"description": "the contract's camera-path centre at eye height, looking along +x",
			"transform": _look_at(eye, eye + Vector3(1.0, 0.0, 0.0)),
		},
		{
			"name": "overview",
			"description": "4 m above the path centre, looking down at the room",
			"transform": _look_at(centre + Vector3(0.0, 4.0, 0.0), centre),
		},
	]


func _look_at(from: Vector3, to: Vector3) -> Transform3D:
	if from.is_equal_approx(to):
		to = from + Vector3(0.0, 0.0, 1.0)
	var transform := Transform3D(Basis(), from)
	transform = transform.looking_at(to, Vector3.UP)
	return transform


func _measure_frame_rate(camera: Camera3D, transform: Transform3D) -> float:
	camera.global_transform = transform
	for _frame in SETTLE_FRAMES:
		await process_frame
	var started := Time.get_ticks_usec()
	for _frame in TIMING_FRAMES:
		await process_frame
	var elapsed := float(Time.get_ticks_usec() - started) / 1_000_000.0
	if elapsed <= 0.0:
		return 0.0
	return snappedf(float(TIMING_FRAMES) / elapsed, 0.1)


func _splat_count(instance: Node) -> int:
	var node := instance.get_node_or_null("CorridorSplatNode")
	if node == null:
		return 0
	var gaussian: Variant = node.get("gaussian")
	if gaussian == null:
		return 0
	return int(gaussian.get("point_count"))


func _sha256_file(path: String) -> String:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return ""
	var context := HashingContext.new()
	context.start(HashingContext.HASH_SHA256)
	while not file.eof_reached():
		context.update(file.get_buffer(1 << 20))
	file.close()
	return context.finish().hex_encode()


func _file_size(path: String) -> int:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return 0
	var size := file.get_length()
	file.close()
	return size


func _read_json(path: String) -> Dictionary:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return {}
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	file.close()
	return parsed if parsed is Dictionary else {}


func _write_json(path: String, payload: Dictionary) -> void:
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		printerr("could not write %s (error %d)" % [path, FileAccess.get_open_error()])
		return
	file.store_string(JSON.stringify(payload, "  ") + "\n")
	file.close()
