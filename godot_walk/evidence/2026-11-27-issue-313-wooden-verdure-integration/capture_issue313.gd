extends SceneTree

## Guarded-review capture script for issue #313. Run only through
## run_capture_guarded.py with DISPLAY=:1 (Vulkan); --headless is not usable
## for captures. It renders the proposed socket variant alone and then the
## wooden-verdure <-> chevron-v2 pair assembly. No accepted room or catalog
## file is touched.

const VARIANT_SCENE := "res://evidence/2026-11-27-issue-313-wooden-verdure-integration/socket_variant/room.tscn"
const PAIR_SCENE := "res://evidence/2026-11-27-issue-313-wooden-verdure-integration/pair/pair_scene.tscn"

var output_path := "res://evidence/2026-11-27-issue-313-wooden-verdure-integration/captures"
var frame_profile: Dictionary = {}


func _initialize() -> void:
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--out="):
			output_path = argument.trim_prefix("--out=")
	call_deferred("_capture")


func _capture() -> void:
	var output_absolute := ProjectSettings.globalize_path(output_path)
	if DirAccess.make_dir_recursive_absolute(output_absolute) != OK:
		_quit_with_error("Could not create output directory " + output_path)
		return
	var camera := _review_camera()
	root.add_child(camera)
	camera.current = true

	var variant := await _load_scene(VARIANT_SCENE)
	if variant == null:
		return
	_hide_player_hud(variant)
	await _settle()
	var variant_views := _variant_definitions()
	frame_profile = await _measure_frame_profile(camera, variant_views[0])
	if not await _save_all(camera, variant_views):
		return
	_write_manifest("socket_variant", VARIANT_SCENE, variant, variant_views)
	variant.queue_free()
	await process_frame

	var pair := await _load_scene(PAIR_SCENE)
	if pair == null:
		return
	_hide_player_hud(pair)
	await _settle()
	var pair_views := _pair_definitions()
	if not await _save_all(camera, pair_views):
		return
	_write_manifest("pair", PAIR_SCENE, pair, pair_views)
	quit(0)


func _load_scene(path: String) -> Node3D:
	var packed := load(path) as PackedScene
	if packed == null:
		_quit_with_error("Could not load " + path)
		return null
	var scene := packed.instantiate() as Node3D
	root.add_child(scene)
	for _tick in range(180):
		await process_frame
		if scene.get_meta("walkthrough_ready", true):
			return scene
	return scene


func _settle() -> void:
	for _tick in range(30):
		await process_frame


func _hide_player_hud(scene: Node3D) -> void:
	var player := scene.get_node_or_null("Player")
	if player == null:
		return
	for layer: CanvasLayer in player.find_children("*", "CanvasLayer", true, false):
		layer.visible = false


func _review_camera() -> Camera3D:
	var camera := Camera3D.new()
	camera.name = "Issue313ReviewCamera"
	camera.fov = 72.0
	camera.near = 0.05
	camera.far = 120.0
	return camera


func _variant_definitions() -> Array[Dictionary]:
	return [
		{"name": "variant_north_doorway.png", "position": Vector3(-2.0, 1.6, 3.2), "target": Vector3(-3.5, 1.3, -9.0)},
		{"name": "variant_south_doorway.png", "position": Vector3(-2.0, 1.6, -3.2), "target": Vector3(-3.5, 1.3, 9.0)},
		{"name": "variant_hall_from_spawn.png", "position": Vector3(0.0, 1.7, 7.6), "target": Vector3(-3.0, 1.2, -6.0)},
	]


func _pair_definitions() -> Array[Dictionary]:
	return [
		{"name": "pair_from_chevron_to_wooden.png", "position": Vector3(-3.5, 1.5, -13.5), "target": Vector3(-3.5, 1.2, -4.0)},
		{"name": "pair_from_wooden_to_chevron.png", "position": Vector3(-3.5, 1.5, -3.0), "target": Vector3(-3.5, 1.2, -13.0)},
		{"name": "pair_doorway_side.png", "position": Vector3(-0.6, 1.5, -8.6), "target": Vector3(-3.5, 1.2, -9.0)},
	]


func _measure_frame_profile(camera: Camera3D, capture: Dictionary) -> Dictionary:
	camera.global_position = capture["position"]
	camera.look_at(capture["target"], Vector3.UP)
	for _warmup in range(120):
		await process_frame
	var intervals: Array[float] = []
	var total_usec := 0.0
	for _sample in range(300):
		var started_usec := Time.get_ticks_usec()
		await process_frame
		var interval_usec := float(Time.get_ticks_usec() - started_usec)
		intervals.append(interval_usec / 1000.0)
		total_usec += interval_usec
	intervals.sort()
	return {
		"warmup_frames": 120,
		"measured_frames": intervals.size(),
		"mean_frame_ms": total_usec / float(intervals.size()) / 1000.0,
		"p95_frame_ms": intervals[int(ceil(float(intervals.size()) * 0.95)) - 1],
		"p99_frame_ms": intervals[int(ceil(float(intervals.size()) * 0.99)) - 1],
	}


func _save_all(camera: Camera3D, captures: Array[Dictionary]) -> bool:
	for capture: Dictionary in captures:
		if not await _save_capture(camera, String(capture["name"]), capture["position"], capture["target"]):
			return false
	return true


func _save_capture(camera: Camera3D, name: String, position: Vector3, target: Vector3) -> bool:
	var destination := output_path.path_join(name)
	if FileAccess.file_exists(destination):
		_quit_with_error("Refusing to overwrite " + destination)
		return false
	camera.global_position = position
	camera.look_at(target, Vector3.UP)
	await process_frame
	await RenderingServer.frame_post_draw
	var image := root.get_viewport().get_texture().get_image()
	var absolute := ProjectSettings.globalize_path(destination)
	if image.save_png(absolute) != OK:
		_quit_with_error("Could not save " + destination)
		return false
	print("ISSUE313_CAPTURE ", destination, " size=", image.get_width(), "x", image.get_height())
	return true


func _write_manifest(label: String, scene_path: String, scene: Node3D, captures: Array[Dictionary]) -> void:
	var path := output_path.path_join("capture_manifest_" + label + ".json")
	if FileAccess.file_exists(path):
		_quit_with_error("Refusing to overwrite " + path)
		return
	var views: Array[Dictionary] = []
	for capture: Dictionary in captures:
		views.append({
			"path": capture["name"],
			"camera_position": capture["position"],
			"look_at": capture["target"],
		})
	var manifest := {
		"scene": scene_path,
		"engine": Engine.get_version_info()["string"],
		"frame_profile": frame_profile,
		"views": views,
		"placement": {
			"from_origin": scene.get_meta("from_origin", null),
			"from_yaw_degrees": scene.get_meta("from_yaw_degrees", null),
			"to_origin": scene.get_meta("to_origin", null),
			"to_yaw_degrees": scene.get_meta("to_yaw_degrees", null),
		},
		"registration_accepted": false,
		"scale_calibrated": false,
		"socket_test_status": "untested",
		"operator_approved": false,
	}
	var output := FileAccess.open(path, FileAccess.WRITE)
	if output == null:
		_quit_with_error("Could not write " + path)
		return
	output.store_string(JSON.stringify(manifest, "\t") + "\n")


func _quit_with_error(message: String) -> void:
	printerr("ISSUE313_CAPTURE_ERROR: " + message)
	quit(1)
