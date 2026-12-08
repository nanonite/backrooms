extends SceneTree

## Render a named list of camera poses for #373's matched A/B comparison.
##
## The two existing capture scripts answer different questions. #352's
## `capture_staged_scene.gd` derives four views from a splat contract, so two
## routes render comparable frames but neither frame is a chosen viewpoint.
## #355's `capture_walking_path.gd` walks a polyline, so it interpolates poses
## between waypoints. #373 needs explicit, independent poses shared by the
## library room and two saved splat passes: spawn, reverse look, a lateral wall
## approach, a corner and a doorway. This script takes that list verbatim and
## renders one PNG per pose.
##
## The pose JSON is::
##
##   {
##     "width": 960, "height": 540, "fov": 75.0,
##     "poses": [
##       {"name": "spawn", "eye": [x, y, z], "look_at": [x, y, z],
##        "description": "..."},
##       ...
##     ]
##   }
##
## `--camera=free` creates a camera at each eye; `--camera=player` uses the
## scene's own Player/Head/Camera3D, so the library room's PSX materials and any
## other in-scene camera settings are part of the capture exactly as they are
## during play.
##
## `--shell=<glb>` adds the generated collision shell as a translucent x-ray
## overlay at the `GeneratedCollision` node's transform, so barriers that are
## invisible in the splat render (walls, floor edges, an unrendered pocket) are
## visible in the same frame. The shell is never added to the collision itself
## and nothing here edits a scene.
##
## Usage::
##
##   godot4 --path godot_walk --rendering-driver vulkan --resolution 960x540 \
##     --script res://scripts/capture_named_poses.gd -- \
##     --scene=res://.../room.tscn \
##     --poses=/abs/poses.json \
##     --out=/abs/captures \
##     --camera=player
##
## Writes `<out>/<pose>.png` and `<out>/capture_manifest.json` with each PNG's
## SHA-256, the camera transform, the engine/GPU identity and the renderer's
## video-memory monitor.

const SETTLE_FRAMES := 20
const SHELL_COLOUR := Color(0.95, 0.55, 0.15, 0.18)

var _scene_path := ""
var _poses_path := ""
var _out_dir := ""
var _camera_mode := "free"
var _shell_path := ""
var _hide_splat := false


func _initialize() -> void:
	_parse_arguments()
	if _scene_path.is_empty() or _poses_path.is_empty() or _out_dir.is_empty():
		printerr("FAIL: pass --scene= --poses= --out= after --")
		quit(2)
		return
	if not _camera_mode in ["free", "player"]:
		printerr("FAIL: --camera must be free or player")
		quit(2)
		return
	call_deferred("_run")


func _parse_arguments() -> void:
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--scene="):
			_scene_path = argument.trim_prefix("--scene=")
		elif argument.begins_with("--poses="):
			_poses_path = argument.trim_prefix("--poses=")
		elif argument.begins_with("--out="):
			_out_dir = argument.trim_prefix("--out=")
		elif argument.begins_with("--camera="):
			_camera_mode = argument.trim_prefix("--camera=")
		elif argument.begins_with("--shell="):
			_shell_path = argument.trim_prefix("--shell=")
		elif argument == "--hide-splat":
			_hide_splat = true


func _run() -> void:
	var plan := _read_json(_poses_path)
	if plan.is_empty():
		printerr("FAIL: cannot read %s" % _poses_path)
		quit(2)
		return
	var poses: Array = plan.get("poses", [])
	if poses.is_empty():
		printerr("FAIL: %s has no poses" % _poses_path)
		quit(2)
		return
	var resolution := Vector2i(int(plan.get("width", 960)), int(plan.get("height", 540)))
	var fov := float(plan.get("fov", 75.0))
	var scene: PackedScene = load(_scene_path)
	if scene == null:
		printerr("FAIL: cannot load %s" % _scene_path)
		quit(2)
		return

	# Render into a fixed-size SubViewport so a window manager cannot change the
	# capture resolution; the PNG's size is part of the comparison contract.
	var viewport := SubViewport.new()
	viewport.name = "NamedPoseViewport"
	viewport.size = resolution
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	viewport.render_target_clear_mode = SubViewport.CLEAR_MODE_ALWAYS
	root.add_child(viewport)
	await process_frame

	var instance: Node = scene.instantiate()
	viewport.add_child(instance)
	await process_frame
	_hide_overlays(instance)
	if _hide_splat:
		var splat := instance.find_child("CorridorSplatNode", true, false)
		if splat is VisualInstance3D:
			(splat as VisualInstance3D).visible = false
	_add_shell(instance)

	var camera := _camera(instance)
	if camera == null:
		printerr("FAIL: could not obtain a camera from %s" % _scene_path)
		quit(2)
		return
	camera.fov = fov
	camera.near = 0.05
	camera.far = 500.0
	camera.current = true

	DirAccess.make_dir_recursive_absolute(_out_dir)
	var captures: Array[Dictionary] = []
	for pose: Dictionary in poses:
		var eye := _to_vector(pose.get("eye", [0, 0, 0]))
		var target := _to_vector(pose.get("look_at", [0, 0, 1]))
		_set_camera(instance, camera, eye, target)
		for _frame in SETTLE_FRAMES:
			await process_frame
		var image: Image = viewport.get_texture().get_image()
		var name := String(pose.get("name", "pose"))
		var path := "%s/%s.png" % [_out_dir, name]
		var error := image.save_png(path)
		var transform := camera.global_transform
		captures.append({
			"name": name,
			"path": path,
			"description": String(pose.get("description", "")),
			"eye": [eye.x, eye.y, eye.z],
			"look_at": [target.x, target.y, target.z],
			"transform": _transform_array(transform),
			"sha256": _sha256_file(path) if error == OK else "",
			"bytes": _file_size(path) if error == OK else 0,
			"save_error": error,
		})
		print("captured %s -> %s" % [name, path])

	var receipt := {
		"scene": _scene_path,
		"poses": _poses_path,
		"camera_mode": _camera_mode,
		"shell_glb": _shell_path,
		"hide_splat": _hide_splat,
		"engine_version": Engine.get_version_info()["string"],
		"rendering_driver": RenderingServer.get_video_adapter_name(),
		"rendering_api": RenderingServer.get_video_adapter_api_version(),
		"resolution": [resolution.x, resolution.y],
		"fov": fov,
		"video_memory_bytes": int(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED)),
		"splat_count": _splat_count(instance),
		"captures": captures,
	}
	_write_json("%s/capture_manifest.json" % _out_dir, receipt)
	quit(0)


func _camera(instance: Node) -> Camera3D:
	if _camera_mode == "player":
		var player := instance.find_child("Player", true, false)
		if player == null:
			return null
		player.set_physics_process(false)
		player.set_process_unhandled_input(false)
		var head := player.get_node_or_null("Head")
		if head != null:
			(head as Node3D).rotation = Vector3.ZERO
		return player.find_child("Camera3D", true, false) as Camera3D
	var camera := Camera3D.new()
	camera.name = "NamedPoseCamera"
	(instance as Node).add_child(camera)
	return camera


func _set_camera(instance: Node, camera: Camera3D, eye: Vector3, target: Vector3) -> void:
	var transform := _look_at(eye, target)
	if _camera_mode != "player":
		camera.global_transform = transform
		return
	var player := instance.find_child("Player", true, false) as CharacterBody3D
	if player == null:
		return
	# The caller supplies the eye; the player origin is one head offset lower.
	var head := player.get_node("Head") as Node3D
	var eye_offset := camera.global_position.y - player.global_position.y
	player.global_transform = Transform3D(Basis(), Vector3(eye.x, eye.y - eye_offset, eye.z))
	head.rotation = Vector3.ZERO
	camera.global_transform = transform


func _add_shell(instance: Node) -> void:
	if _shell_path.is_empty():
		return
	var packed := load(_shell_path) as PackedScene
	if packed == null:
		printerr("FAIL: cannot load collision shell %s" % _shell_path)
		return
	var source := instance.find_child("GeneratedCollision", true, false) as Node3D
	var holder := Node3D.new()
	holder.name = "CollisionShellOverlay"
	instance.add_child(holder)
	if source != null:
		holder.global_transform = source.global_transform
	holder.add_child(packed.instantiate())
	_apply_shell_material(holder)


func _apply_shell_material(node: Node) -> void:
	for child in node.get_children():
		if child is MeshInstance3D:
			var material := StandardMaterial3D.new()
			material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
			material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			material.albedo_color = SHELL_COLOUR
			material.cull_mode = BaseMaterial3D.CULL_DISABLED
			material.no_depth_test = true
			material.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
			material.disable_receive_shadows = true
			material.disable_ambient_light = true
			material.render_priority = 1
			(child as MeshInstance3D).material_override = material
		_apply_shell_material(child)


func _hide_overlays(instance: Node) -> void:
	## Both scenes carry the production player's live-position HUD. A capture is
	## compared view-for-view, so the overlay is hidden rather than baked in.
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


func _look_at(from: Vector3, to: Vector3) -> Transform3D:
	if from.is_equal_approx(to):
		to = from + Vector3(0.0, 0.0, 1.0)
	var transform := Transform3D(Basis(), from)
	return transform.looking_at(to, Vector3.UP)


func _transform_array(transform: Transform3D) -> Array:
	var basis := transform.basis
	return [
		basis.x.x, basis.x.y, basis.x.z,
		basis.y.x, basis.y.y, basis.y.z,
		basis.z.x, basis.z.y, basis.z.z,
		transform.origin.x, transform.origin.y, transform.origin.z,
	]


func _splat_count(instance: Node) -> int:
	var node := instance.find_child("CorridorSplatNode", true, false)
	if node == null:
		return 0
	var gaussian: Variant = node.get("gaussian")
	if gaussian == null:
		return 0
	return int(gaussian.get("point_count"))


func _to_vector(value: Array) -> Vector3:
	return Vector3(float(value[0]), float(value[1]), float(value[2]))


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


func _file_size(path: String) -> int:
	var file := FileAccess.open(path, FileAccess.READ)
	return 0 if file == null else int(file.get_length())
